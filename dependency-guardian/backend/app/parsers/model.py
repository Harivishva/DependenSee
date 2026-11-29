"""Ecosystem-independent dependency model produced by every parser.

Vocabulary used across the product
  resolution (per package)
    resolved    exact version known (lockfile entry or exact pin)
    declared    only a version constraint is known (manifest without lockfile)
    inferred    included because of a documented inference, not an explicit declaration
    unresolved  referenced but not found / version cannot be determined
  relation (per edge)
    declared    written in a manifest by a developer
    resolved    taken from a lockfile's resolved tree
    inferred    added by DependenSee (e.g. app root -> top-level lockfile package)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

DEP_TYPES = ("runtime", "build", "peer", "optional", "dev")
_STRENGTH = {t: i for i, t in enumerate(DEP_TYPES)}   # lower = stronger (more likely to break at runtime)


class ParseError(ValueError):
    """Raised for malformed manifests; message is safe to show to users (no server paths)."""

    def __init__(self, message: str, file: str = "") -> None:
        super().__init__(f"{file}: {message}" if file else message)
        self.file = file
        self.detail = message


@dataclass
class ParsedPackage:
    key: str
    name: str
    version: Optional[str]
    constraint: Optional[str]
    ecosystem: str                 # npm | pypi | maven
    resolution: str = "declared"
    kind: str = "package"          # application | module | package


@dataclass
class ParsedEdge:
    source: str
    target: str
    dep_type: str = "runtime"
    constraint: Optional[str] = None
    relation: str = "declared"


@dataclass
class ParsedProject:
    name: str
    root_key: str
    packages: Dict[str, ParsedPackage] = field(default_factory=dict)
    edges: List[ParsedEdge] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    sources: List[str] = field(default_factory=list)
    synthetic: bool = False
    description: str = ""
    _edge_index: Dict[tuple, ParsedEdge] = field(default_factory=dict, repr=False)

    @property
    def ecosystems(self) -> Set[str]:
        return {p.ecosystem for p in self.packages.values() if p.kind != "application"} or \
               {p.ecosystem for p in self.packages.values()}

    def add_package(self, pkg: ParsedPackage) -> ParsedPackage:
        existing = self.packages.get(pkg.key)
        if existing is None:
            self.packages[pkg.key] = pkg
            return pkg
        if existing.resolution != "resolved" and pkg.resolution == "resolved":
            existing.version, existing.resolution = pkg.version, pkg.resolution
        if not existing.constraint and pkg.constraint:
            existing.constraint = pkg.constraint
        return existing

    def add_edge(self, source: str, target: str, dep_type: str = "runtime", constraint: Optional[str] = None,
                 relation: str = "declared") -> None:
        if dep_type not in _STRENGTH:
            dep_type = "runtime"
        k = (source, target)
        existing = self._edge_index.get(k)
        if existing is None:
            e = ParsedEdge(source, target, dep_type, constraint, relation)
            self._edge_index[k] = e
            self.edges.append(e)
        elif _STRENGTH[dep_type] < _STRENGTH[existing.dep_type]:
            existing.dep_type = dep_type          # keep the strongest relationship between a pair
            existing.constraint = constraint or existing.constraint

    def warn(self, message: str) -> None:
        if message not in self.warnings:
            self.warnings.append(message)


def make_key(ecosystem: str, name: str, version: Optional[str]) -> str:
    return f"{ecosystem}:{name}@{version}" if version else f"{ecosystem}:{name}"


def normalize_pypi_name(name: str) -> str:
    """PEP 503 normalisation."""
    import re
    return re.sub(r"[-_.]+", "-", name).lower()
