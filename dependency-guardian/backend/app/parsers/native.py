"""DependenSee native graph format (``*.dg-graph.json``).

Used by the bundled sample projects and for exporting/importing an already-normalised graph:

{
  "format": "dependensee-graph/1",
  "name": "...", "description": "...", "synthetic": true,
  "root": "app",
  "packages": [{"id": "app", "name": "app", "version": "1.0.0", "ecosystem": "npm", "kind": "application"}, ...],
  "edges": [{"from": "app", "to": "web", "type": "runtime"}, ...]
}
"""
from __future__ import annotations

import json

from .model import DEP_TYPES, ParsedPackage, ParsedProject, ParseError

FORMAT = "dependensee-graph/1"
SUPPORTED_FORMATS = {FORMAT, "dependency-guardian-graph/1"}  # accept legacy format for backward compat


def parse_native(text: str, filename: str = "graph.dg-graph.json") -> ParsedProject:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError(f"invalid JSON at line {exc.lineno}: {exc.msg}", filename) from None
    if not isinstance(data, dict) or data.get("format") not in SUPPORTED_FORMATS:
        raise ParseError(f"missing or unsupported 'format' (expected '{FORMAT}')", filename)
    pkgs, edges = data.get("packages"), data.get("edges")
    if not isinstance(pkgs, list) or not isinstance(edges, list):
        raise ParseError("'packages' and 'edges' must be arrays", filename)
    root = data.get("root")
    proj = ParsedProject(name=str(data.get("name") or "graph"), root_key="", sources=[filename],
                         synthetic=bool(data.get("synthetic")), description=str(data.get("description") or ""))
    for i, p in enumerate(pkgs):
        if not isinstance(p, dict) or "id" not in p:
            raise ParseError(f"packages[{i}] needs an 'id'", filename)
        pid = str(p["id"])
        proj.add_package(ParsedPackage(
            key=pid, name=str(p.get("name") or pid), version=(str(p["version"]) if p.get("version") else None),
            constraint=None, ecosystem=str(p.get("ecosystem") or "npm"),
            resolution=str(p.get("resolution") or ("resolved" if p.get("version") else "declared")),
            kind=str(p.get("kind") or ("application" if pid == root else "package"))))
    if root not in proj.packages:
        raise ParseError("'root' must reference one of the packages", filename)
    proj.root_key = root
    for i, e in enumerate(edges):
        if not isinstance(e, dict) or e.get("from") not in proj.packages or e.get("to") not in proj.packages:
            raise ParseError(f"edges[{i}] must reference known package ids via 'from' and 'to'", filename)
        t = str(e.get("type") or "runtime")
        if t not in DEP_TYPES:
            raise ParseError(f"edges[{i}] has unknown type '{t}' (allowed: {', '.join(DEP_TYPES)})", filename)
        proj.add_edge(str(e["from"]), str(e["to"]), t, None, str(e.get("relation") or "resolved"))
    if proj.synthetic:
        proj.warn("SYNTHETIC DATA: package names/relationships in this project are fabricated for demonstration; "
                  "no vulnerability scan is performed against it.")
    return proj
