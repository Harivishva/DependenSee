"""Cycle analysis: DFS back-edge cycles, SCCs, bounded cycle enumeration and review suggestions.

Suggestions are candidates for MANUAL architectural review only - nothing is modified. Edges are
ranked by (a) how many enumerated cycles contain them (more = breaking it removes more cycles) and
(b) how 'soft' the dependency type is (dev/optional/peer are easier to break than runtime).
"""
from __future__ import annotations

from typing import Any, Dict, List

from ..algorithms import (cyclic_components, detect_cycles, enumerate_simple_cycles, merge_sort,
                          strongly_connected_components)
from ..services.project_graph import ProjectGraph

SOFTNESS = {"dev": 0, "optional": 1, "peer": 2, "build": 3, "runtime": 4}


def analyze_cycles(pg: ProjectGraph, max_cycles: int = 200) -> Dict[str, Any]:
    if "cycles" in pg.cache:
        return pg.cache["cycles"]
    g = pg.graph
    report = detect_cycles(g)
    all_sccs = strongly_connected_components(g)
    cyclic = cyclic_components(g)
    simple, truncated = enumerate_simple_cycles(g, max_cycles=max_cycles)

    def label(nid: str) -> str:
        a = g.get_node(nid).attrs
        return f"{a['name']}@{a['version']}" if a["version"] else a["name"]

    def describe(cycle: List[str]) -> Dict[str, Any]:
        nodes = cycle[:-1]
        edges = [{"source": cycle[i], "target": cycle[i + 1], "dep_type": g.get_edge(cycle[i], cycle[i + 1]).dep_type}
                 for i in range(len(cycle) - 1)]
        return {"path": cycle, "path_labels": [label(n) for n in cycle], "length": len(nodes), "edges": edges,
                "display": " -> ".join(label(n) for n in cycle)}

    cycles = [describe(c) for c in simple] or [describe(c) for c in report.cycles]
    scc_rows = []
    for comp in cyclic:
        scc_rows.append({"size": len(comp), "members": comp, "labels": [label(n) for n in comp],
                         "cycle_count": sum(1 for c in cycles if c["path"][0] in set(comp))})
    in_cycle = {n for comp in cyclic for n in comp}

    # edge ranking for manual review
    counts: Dict[tuple, int] = {}
    for c in cycles:
        for e in c["edges"]:
            counts[(e["source"], e["target"])] = counts.get((e["source"], e["target"]), 0) + 1
    suggestions = []
    back = set(report.back_edges)
    for (s, t), n in counts.items():
        etype = g.get_edge(s, t).dep_type
        suggestions.append({"source": s, "target": t, "source_label": label(s), "target_label": label(t),
                            "dep_type": etype, "cycles_containing_edge": n, "dfs_back_edge": (s, t) in back,
                            "reason": ("appears in %d cycle(s); %s dependency is a comparatively cheap edge to "
                                       "restructure" % (n, etype)) if SOFTNESS[etype] < 4 else
                                      ("appears in %d cycle(s); runtime dependency - review the module "
                                       "boundary (extract shared code or invert the dependency)" % n)})
    suggestions = merge_sort(suggestions, key=lambda r: (-r["cycles_containing_edge"], SOFTNESS[r["dep_type"]],
                                                         r["source_label"], r["target_label"]))
    result = {
        "has_cycles": bool(cyclic),
        "cycle_count": len(cycles),
        "cycle_count_truncated": truncated,
        "dfs_back_edge_count": len(report.back_edges),
        "cycles": cycles,
        "cycle_lengths": sorted({c["length"] for c in cycles}),
        "strongly_connected_components": scc_rows,
        "total_scc_count": len(all_sccs),
        "packages_in_cycles": sorted(in_cycle),
        "suggested_edges_for_review": suggestions[:25],
        "stats": {"nodes_processed": report.nodes_processed, "edges_examined": report.edges_examined},
        "notes": [
            "Every package on any cycle belongs to a strongly connected component of size >= 2 (or has a "
            "self-loop); the SCC list is therefore the exact set of cycle participants.",
            "Cycle paths are enumerated up to a cap of %d; when truncated, the SCCs remain exact." % max_cycles,
            "Suggested edges are review candidates only. DependenSee never modifies project files.",
        ],
    }
    pg.cache["cycles"] = result
    return result
