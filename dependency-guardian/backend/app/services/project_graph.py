"""Persistence <-> in-memory graph bridge, plus an LRU cache so graphs are built once per project."""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..algorithms import Graph, HashTable, dijkstra, merge_sort
from ..core.errors import NotFound
from ..database import models as m
from ..parsers.model import ParsedProject

# Relative "cost" of traversing a dependency edge when finding the cheapest dependency path.
EDGE_WEIGHTS = {"runtime": 1.0, "build": 1.0, "peer": 1.5, "optional": 2.0, "dev": 2.0}
HARD_TYPES = ("runtime", "build")


@dataclass
class ProjectGraph:
    project: Dict[str, Any]
    graph: Graph
    root_key: str
    depth: Dict[str, int]
    entry_ids: Set[str]
    package_ids: List[str]
    name_index: "HashTable[str, List[str]]"
    sorted_names: List[str]
    sorted_lower: List[tuple] = field(default_factory=list)   # (lower-case name, name), merge-sorted for binary search
    cache: Dict[str, Any] = field(default_factory=dict)

    def is_package(self, node_id: str) -> bool:
        return self.graph.get_node(node_id).attrs["kind"] == "package"

    def node_info(self, node_id: str) -> Dict[str, Any]:
        n = self.graph.get_node(node_id)
        a = n.attrs
        return {"id": node_id, "name": a["name"], "version": a["version"], "ecosystem": a["ecosystem"],
                "kind": a["kind"], "resolution": a["resolution"], "constraint": a["constraint"],
                "depth": self.depth.get(node_id)}

    def resolve(self, ref: str) -> str:
        """Accept an exact key, or a bare package name (``name`` or ``name@version``)."""
        if self.graph.has_node(ref):
            return ref
        hits = self.name_index.search(ref)
        if hits:
            return hits[0]
        if "@" in ref[1:]:
            name, _, ver = ref.rpartition("@")
            for key in self.name_index.search(name) or []:
                if self.graph.get_node(key).attrs["version"] == ver:
                    return key
        raise NotFound(f"package '{ref}' not found in this project")


def build_project_graph(project: Dict[str, Any], packages: List[Any], edges: List[Any]) -> ProjectGraph:
    g = Graph()
    key_by_id: Dict[int, str] = {}
    for p in packages:
        key_by_id[p.id] = p.key
        g.add_node(p.key, name=p.name, version=p.version, ecosystem=p.ecosystem, kind=p.kind,
                   resolution=p.resolution, constraint=p.constraint)
    for e in edges:
        g.add_edge(key_by_id[e.source_id], key_by_id[e.target_id], e.dep_type, EDGE_WEIGHTS.get(e.dep_type, 1.0),
                   relation=e.relation, constraint=e.constraint)
    return from_graph(project, g)


def from_graph(project: Dict[str, Any], g: Graph) -> ProjectGraph:
    """Derive depth / entry / name indexes for an already-built graph (also used for hypothetical copies)."""
    root = project["root_key"]
    depth_res = dijkstra(g, root, weight=lambda e: 0.0 if (
        e.source == root and g.get_node(e.target).attrs["kind"] == "module") else 1.0)
    depth = {k: int(v) for k, v in depth_res.dist.items()}
    entry: Set[str] = set()
    for e in g.edges():
        if (g.get_node(e.source).attrs["kind"] in ("application", "module")
                and g.get_node(e.target).attrs["kind"] == "package" and e.dep_type in ("runtime", "build", "peer")):
            entry.add(e.target)
    pkg_ids = [n.id for n in g.nodes() if n.attrs["kind"] == "package"]
    index: HashTable = HashTable()
    for nid in pkg_ids:
        name = g.get_node(nid).attrs["name"]
        lst = index.search(name)
        if lst is None:
            index.insert(name, [nid])
        else:
            lst.append(nid)
    names = merge_sort([n for n, _ in index.items()])
    lowered = merge_sort([(n.lower(), n) for n in names])
    return ProjectGraph(project, g, root, depth, entry, pkg_ids, index, names, lowered)


# --------------------------------------------------------------------------- cache
_CACHE: "OrderedDict[int, ProjectGraph]" = OrderedDict()
_CACHE_MAX = 16


def invalidate(project_id: Optional[int] = None) -> None:
    if project_id is None:
        _CACHE.clear()
    else:
        _CACHE.pop(project_id, None)


def project_dict(p: m.Project) -> Dict[str, Any]:
    return {"id": p.id, "name": p.name, "source_type": p.source_type, "sample_key": p.sample_key,
            "description": p.description, "ecosystems": p.ecosystems, "root_key": p.root_key,
            "synthetic": p.synthetic, "scannable": p.scannable, "warnings": p.warnings, "sources": p.sources,
            "package_count": p.package_count, "edge_count": p.edge_count,
            "created_at": p.created_at.isoformat() if p.created_at else None}


def get_project(db: Session, project_id: int) -> m.Project:
    p = db.get(m.Project, project_id)
    if p is None:
        raise NotFound(f"project {project_id} not found")
    return p


def get_project_graph(db: Session, project_id: int) -> ProjectGraph:
    cached = _CACHE.get(project_id)
    if cached is not None:
        _CACHE.move_to_end(project_id)
        return cached
    project = get_project(db, project_id)
    pkgs = db.scalars(select(m.Package).where(m.Package.project_id == project_id).order_by(m.Package.id)).all()
    edges = db.scalars(select(m.DependencyEdge).where(m.DependencyEdge.project_id == project_id)
                       .order_by(m.DependencyEdge.id)).all()
    pg = build_project_graph(project_dict(project), pkgs, edges)
    _CACHE[project_id] = pg
    while len(_CACHE) > _CACHE_MAX:
        _CACHE.popitem(last=False)
    return pg


def save_parsed_project(db: Session, parsed: ParsedProject, *, name: str, source_type: str,
                        sample_key: Optional[str] = None, description: str = "", scannable: bool = True,
                        extra_warnings: Optional[List[str]] = None) -> m.Project:
    """Persist a parsed project atomically (single transaction; rolled back on any failure)."""
    eco = sorted({p.ecosystem for p in parsed.packages.values()})
    project = m.Project(
        name=name, source_type=source_type, sample_key=sample_key, description=description or parsed.description,
        ecosystems=eco, root_key=parsed.root_key, synthetic=parsed.synthetic, scannable=scannable and not parsed.synthetic,
        warnings=list(parsed.warnings) + list(extra_warnings or []), sources=parsed.sources,
        package_count=sum(1 for p in parsed.packages.values() if p.kind == "package"), edge_count=len(parsed.edges))
    try:
        db.add(project)
        db.flush()
        rows: Dict[str, m.Package] = {}
        for p in parsed.packages.values():
            row = m.Package(project_id=project.id, key=p.key, name=p.name, version=p.version, constraint=p.constraint,
                            ecosystem=p.ecosystem, resolution=p.resolution, kind=p.kind)
            db.add(row)
            rows[p.key] = row
        db.flush()
        for e in parsed.edges:
            db.add(m.DependencyEdge(project_id=project.id, source_id=rows[e.source].id, target_id=rows[e.target].id,
                                    dep_type=e.dep_type, constraint=e.constraint, relation=e.relation))
        db.add(m.AnalysisHistory(project_id=project.id, kind="import",
                                 summary=f"Imported {project.package_count} packages / {project.edge_count} edges",
                                 details={"sources": parsed.sources, "source_type": source_type}))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return project
