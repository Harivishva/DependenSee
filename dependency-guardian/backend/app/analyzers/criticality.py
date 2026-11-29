"""Transparent, configurable criticality scoring.

For every PACKAGE node v (the application root and module nodes are not scored):

  direct_dependents        number of packages with an edge  u -> v
  transitive_dependents    number of packages that can reach v (reverse reachability)
  transitive_dependencies  number of packages v can reach (forward reachability)
  modules_affected         application entry packages (runtime/build/peer dependencies declared directly
                           by the application or a module) that are v or transitively depend on v
  structural_raw           transitive_dependents x transitive_dependencies = number of
                           (dependent, dependency) pairs whose connection passes through v

Each raw metric is scaled to [0, 1] by dividing by the maximum over all packages (max-scaling), then:

  score = 100 x ( w_direct*direct' + w_trans*trans' + w_modules*modules' + w_struct*struct' )

with default weights direct 0.20, transitive 0.40, modules 0.25, structural 0.15 (normalised to sum 1).
The score is a RELATIVE structural heuristic - it is NOT a probability of failure and has not been
statistically validated. A package is 'critical' when score >= threshold (default 50).

Derived labels
  single point of failure : articulation point of the undirected projection AND critical (heuristic;
                            direction and dependency types are ignored by the articulation test)
  shared dependency       >= 2 direct package dependents
  hotspot                 critical AND shared
  high impact             transitive_dependents >= 20 % of all packages
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional

from ..algorithms import articulation_points, merge_sort, top_k
from ..services.project_graph import ProjectGraph
from .reachability import reachability_bitsets


@dataclass(frozen=True)
class CriticalityConfig:
    w_direct: float = 0.20
    w_transitive: float = 0.40
    w_modules: float = 0.25
    w_structural: float = 0.15
    threshold: float = 50.0

    def normalised(self) -> "CriticalityConfig":
        total = self.w_direct + self.w_transitive + self.w_modules + self.w_structural
        if total <= 0:
            raise ValueError("at least one weight must be positive")
        return CriticalityConfig(self.w_direct / total, self.w_transitive / total, self.w_modules / total,
                                 self.w_structural / total, self.threshold)

    def key(self) -> str:
        return f"{self.w_direct:.4f}|{self.w_transitive:.4f}|{self.w_modules:.4f}|{self.w_structural:.4f}|{self.threshold}"


FORMULA = {
    "score": "100 x (w_direct*direct' + w_transitive*transitive' + w_modules*modules' + w_structural*structural')",
    "scaling": "each primed metric = raw value / maximum raw value over all packages (0 when the maximum is 0)",
    "metrics": {
        "direct": "number of packages that directly depend on the package",
        "transitive": "number of packages that directly or indirectly depend on the package",
        "modules": "application entry packages that are, or depend on, the package",
        "structural": "transitive dependents x transitive dependencies (pairs routed through the package)",
    },
    "disclaimer": "Relative structural heuristic, not a failure probability and not statistically validated.",
}


def compute_criticality(pg: ProjectGraph, config: Optional[CriticalityConfig] = None) -> Dict[str, Any]:
    cfg = (config or CriticalityConfig()).normalised()
    cache_key = "criticality:" + cfg.key()
    if cache_key in pg.cache:
        return pg.cache[cache_key]
    g = pg.graph
    pkgs = pg.package_ids
    n_pkgs = len(pkgs)
    bit, dependents = reachability_bitsets(g, "reverse")
    _, dependencies = reachability_bitsets(g, "forward")
    pkg_mask = sum(bit[p] for p in pkgs)
    entry_mask = sum(bit[e] for e in pg.entry_ids)

    rows: List[Dict[str, Any]] = []
    for p in pkgs:
        node = g.get_node(p)
        direct = len({e.source for e in node.in_edges if g.get_node(e.source).attrs["kind"] == "package"})
        used_by_app = any(g.get_node(e.source).attrs["kind"] != "package" for e in node.in_edges)
        trans = (dependents[p] & pkg_mask & ~bit[p]).bit_count()
        deps = (dependencies[p] & pkg_mask & ~bit[p]).bit_count()
        modules = (dependents[p] & entry_mask & ~bit[p]).bit_count() + (1 if p in pg.entry_ids else 0)
        rows.append({"id": p, "name": node.attrs["name"], "version": node.attrs["version"],
                     "ecosystem": node.attrs["ecosystem"], "depth": pg.depth.get(p),
                     "direct_dependents": direct, "transitive_dependents": trans,
                     "transitive_dependencies": deps, "modules_affected": modules,
                     "structural_raw": trans * deps, "used_by_application": used_by_app})
    maxima = {k: max((r[k] for r in rows), default=0) for k in
              ("direct_dependents", "transitive_dependents", "modules_affected", "structural_raw")}

    def scaled(r: Dict[str, Any], k: str) -> float:
        return r[k] / maxima[k] if maxima[k] else 0.0

    arts = set(articulation_points(g, exclude={pg.root_key} | {n.id for n in g.nodes() if n.attrs["kind"] != "package"}))
    for r in rows:
        r["components"] = {
            "direct": round(scaled(r, "direct_dependents"), 4),
            "transitive": round(scaled(r, "transitive_dependents"), 4),
            "modules": round(scaled(r, "modules_affected"), 4),
            "structural": round(scaled(r, "structural_raw"), 4),
        }
        c = r["components"]
        r["score"] = round(100 * (cfg.w_direct * c["direct"] + cfg.w_transitive * c["transitive"]
                                  + cfg.w_modules * c["modules"] + cfg.w_structural * c["structural"]), 2)
        r["impact_percent"] = round(100 * r["transitive_dependents"] / n_pkgs, 2) if n_pkgs else 0.0
        r["critical"] = r["score"] >= cfg.threshold
        r["articulation_point"] = r["id"] in arts
        r["shared"] = r["direct_dependents"] >= 2
        r["single_point_of_failure"] = r["articulation_point"] and r["critical"]
        r["hotspot"] = r["critical"] and r["shared"]
        r["high_impact"] = n_pkgs > 0 and r["transitive_dependents"] >= 0.2 * n_pkgs and r["transitive_dependents"] > 0
    # custom merge sort: score desc, then transitive dependents desc, then name asc (stable & deterministic)
    ranked = merge_sort(rows, key=lambda r: (-r["score"], -r["transitive_dependents"], r["name"], r["id"]))
    for i, r in enumerate(ranked, 1):
        r["rank"] = i
    result = {
        "config": asdict(cfg), "formula": FORMULA, "total_packages": n_pkgs,
        "maxima": maxima, "ranking": ranked,
        "top": ranked[:10],
        "top_by_heap": [r["id"] for r in top_k(rows, 10, key=lambda r: (r["score"], r["transitive_dependents"]))],
        "critical_ids": [r["id"] for r in ranked if r["critical"]],
        "single_points_of_failure": [r for r in ranked if r["single_point_of_failure"]],
        "high_impact": [r for r in ranked if r["high_impact"]],
        "shared_dependencies": [r for r in ranked if r["shared"]][:50],
        "hotspots": [r for r in ranked if r["hotspot"]],
        "articulation_note": ("Articulation points are computed on the undirected projection of the package "
                              "graph (application root and modules excluded). They show structural bridges, "
                              "not runtime failure semantics."),
    }
    pg.cache[cache_key] = result
    return result
