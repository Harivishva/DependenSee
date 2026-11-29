"""Graph statistics. Every number is computed from the stored graph (see docs/METRICS.md).

Definitions
  total packages         nodes with kind == 'package' (application root and module nodes excluded)
  direct dependencies    packages that the application or a module depends on directly
  transitive             packages reachable from the application but not direct
  max depth              longest of the shortest dependency paths from the application (hop count,
                         application -> module edges are free)
  density                E / (V (V - 1)) over ALL nodes of the directed graph
  components             connected components of the undirected projection (Kruskal spanning forest)
"""
from __future__ import annotations

from typing import Any, Dict

from ..algorithms import BinarySearchTree, kruskal_mst, lower_bound, topological_sort
from ..services.project_graph import ProjectGraph
from .cycle_report import analyze_cycles


def compute_statistics(pg: ProjectGraph) -> Dict[str, Any]:
    if "statistics" in pg.cache:
        return pg.cache["statistics"]
    g = pg.graph
    pkgs = pg.package_ids
    app_kinds = ("application", "module")
    direct = [p for p in pkgs if any(g.get_node(e.source).attrs["kind"] in app_kinds for e in g.get_node(p).in_edges)]
    direct_set = set(direct)
    reachable = [p for p in pkgs if p in pg.depth]
    transitive = [p for p in reachable if p not in direct_set]
    unreachable = [p for p in pkgs if p not in pg.depth]

    depth_tree: BinarySearchTree[int, int] = BinarySearchTree()
    for p in reachable:
        d = pg.depth[p]
        depth_tree.insert(d, (depth_tree.search(d) or 0) + 1)
    depth_distribution = [{"depth": d, "count": c} for d, c in depth_tree.inorder()]   # ordered by the BST

    eco: Dict[str, int] = {}
    for p in pkgs:
        e = g.get_node(p).attrs["ecosystem"]
        eco[e] = eco.get(e, 0) + 1
    edge_types: Dict[str, int] = {}
    relations: Dict[str, int] = {}
    for e in g.edges():
        edge_types[e.dep_type] = edge_types.get(e.dep_type, 0) + 1
        rel = e.attrs.get("relation", "declared")
        relations[rel] = relations.get(rel, 0) + 1
    resolution: Dict[str, int] = {}
    for p in pkgs:
        r = g.get_node(p).attrs["resolution"]
        resolution[r] = resolution.get(r, 0) + 1

    isolated = [n for n in g.isolated_nodes() if g.get_node(n).attrs["kind"] == "package"]
    forest, components = kruskal_mst(g)
    cycles = analyze_cycles(pg)
    topo = topological_sort(g)
    in_deg = [len({e.source for e in g.get_node(p).in_edges}) for p in pkgs]
    out_deg = [len({e.target for e in g.get_node(p).out_edges}) for p in pkgs]
    result = {
        "total_packages": len(pkgs),
        "total_nodes": g.node_count,
        "total_edges": g.edge_count,
        "direct_dependencies": len(direct),
        "transitive_dependencies": len(transitive),
        "unreachable_packages": len(unreachable),
        "max_depth": max((pg.depth[p] for p in reachable), default=0),
        "average_depth": round(sum(pg.depth[p] for p in reachable) / len(reachable), 2) if reachable else 0.0,
        "depth_distribution": depth_distribution,
        "ecosystem_distribution": [{"ecosystem": k, "count": v} for k, v in sorted(eco.items())],
        "edge_type_distribution": [{"type": k, "count": v} for k, v in sorted(edge_types.items())],
        "relation_distribution": [{"relation": k, "count": v} for k, v in sorted(relations.items())],
        "resolution_distribution": [{"resolution": k, "count": v} for k, v in sorted(resolution.items())],
        "density": round(g.density(), 6),
        "isolated_packages": [{"id": n, **{k: g.get_node(n).attrs[k] for k in ("name", "version")}} for n in isolated],
        "connected_components": components,
        "cycle_count": cycles["cycle_count"],
        "cyclic_component_count": len(cycles["strongly_connected_components"]),
        "packages_in_cycles": len(cycles["packages_in_cycles"]),
        "is_acyclic": topo.ok,
        "max_dependents": max(in_deg, default=0),
        "max_dependencies": max(out_deg, default=0),
        "average_dependencies": round(sum(out_deg) / len(out_deg), 2) if out_deg else 0.0,
    }
    pg.cache["statistics"] = result
    return result


def search_packages(pg: ProjectGraph, query: str, limit: int = 25) -> list:
    """Case-insensitive package search. Prefix matches come first, found by binary search (lower_bound) over the
    merge-sorted name index in O(log n + k); remaining substring matches follow from a linear scan."""
    q = query.strip().lower()
    out: list = []
    if not q:
        return out
    seen = set()

    def add(name: str) -> None:
        for nid in pg.name_index.search(name) or []:
            if nid not in seen and len(out) < limit:
                seen.add(nid)
                a = pg.graph.get_node(nid).attrs
                out.append({"id": nid, "name": a["name"], "version": a["version"], "ecosystem": a["ecosystem"]})

    i = lower_bound(pg.sorted_lower, q, key=lambda t: t[0])
    while i < len(pg.sorted_lower) and pg.sorted_lower[i][0].startswith(q) and len(out) < limit:
        add(pg.sorted_lower[i][1])
        i += 1
    if len(out) < limit:
        for low, name in pg.sorted_lower:
            if q in low:
                add(name)
    return out
