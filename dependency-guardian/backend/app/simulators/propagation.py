"""Failure propagation (the What-If simulator core).

Convention: A -> B means A depends on B, so when B fails every package that can reach B through
DEPENDENCY edges may be affected. We therefore traverse the REVERSE adjacency (``in_edges``) with a
breadth-first search driven by the custom Queue: O(V + E), forward adjacency is never used.

Dependency-type awareness (two BFS phases, each node/edge examined at most twice => O(V + E)):

  phase 1  follow only 'hard' edges (runtime, build).
           depth 1  -> directly_dependent
           depth >1 -> indirectly_affected
  phase 2a continue from everything already reached through dev / peer edges (and hard edges beyond
           them): package -> potentially_affected
  phase 2b additionally allow optional edges: packages whose every remaining path crosses an optional
           edge -> requires_runtime_verification (the dependency may have a fallback)

Phases run to exhaustion in this order, so a package with ANY all-hard path to a failed package is hard,
else potentially_affected if any dev/peer-only path exists, else requires_runtime_verification - the
label never depends on traversal order. Each phase touches a node/edge at most once, so the total is
still O(V + E) (about 3 passes). Classification is conservative, not a runtime failure proof:
'affected' means 'depends on a failed package', never 'confirmed to crash'.

Each reached package records its causal path (failed package -> ... -> package) taken from the BFS
tree, its depth (hops from the nearest failed package) and a global propagation order.
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Set

from ..algorithms import Graph, Queue
from ..services.project_graph import HARD_TYPES

CATEGORIES = ("initially_failed", "directly_dependent", "indirectly_affected", "potentially_affected",
              "requires_runtime_verification")

METRIC_DEFINITIONS = {
    "total_packages": "Packages in the project (application root and modules excluded).",
    "initially_failed": "Distinct packages the scenario marks as failed.",
    "directly_affected": "Reached packages at depth 1 (they depend directly on a failed package).",
    "indirectly_affected": "Reached packages at depth >= 2.",
    "total_potentially_affected": "Unique reached packages, excluding initially failed ones; a package reached by "
                                  "several paths is counted once.",
    "impact_percent": "total_potentially_affected / total_packages x 100.",
    "max_depth": "Largest hop distance from the nearest failed package to any reached package.",
    "affected_edges": "Dependency edges whose dependency end is failed/affected and whose dependent end is "
                      "affected (every route failure could travel along, not only the BFS tree).",
    "critical_affected": "Reached packages whose criticality score is at or above the critical threshold.",
    "entry_modules_affected": "Application entry packages (declared by the application/modules) that are failed or "
                              "reached.",
    "confirmed_runtime_failures": "Always 0: the simulator performs structural analysis only and cannot confirm "
                                  "runtime behaviour.",
}


def simulate_failure(graph: Graph, failed_ids: Iterable[str], *, root_key: Optional[str] = None,
                     critical_ids: Optional[Set[str]] = None, entry_ids: Optional[Set[str]] = None) -> Dict[str, Any]:
    failed: List[str] = []
    for f in failed_ids:
        graph.get_node(f)                       # KeyError for unknown ids
        if f not in failed:
            failed.append(f)
    kind = lambda nid: graph.get_node(nid).attrs.get("kind", "package")
    state: Dict[str, Dict[str, Any]] = {}
    order: List[str] = []
    stats = {"nodes_processed": 0, "edges_examined": 0}
    queue: Queue[str] = Queue()
    for f in failed:
        state[f] = {"category": "initially_failed", "depth": 0, "via": None, "edge_type": None, "weak": None}
        order.append(f)
        queue.enqueue(f)

    # ---------------- phase 1: hard edges only
    while not queue.is_empty():
        u = queue.dequeue()
        stats["nodes_processed"] += 1
        for e in graph.get_node(u).in_edges:            # reverse adjacency: dependents of u
            stats["edges_examined"] += 1
            if e.dep_type not in HARD_TYPES:
                continue
            v = e.source
            if v in state:
                continue
            d = state[u]["depth"] + 1
            state[v] = {"category": "directly_dependent" if d == 1 else "indirectly_affected", "depth": d,
                        "via": u, "edge_type": e.dep_type, "weak": None}
            order.append(v)
            queue.enqueue(v)

    # ---------------- phase 2a: dev / peer edges, expanding from every node reached so far
    # ---------------- phase 2b: optional edges as well (only reaches packages whose EVERY remaining path
    #                  crosses an optional edge, so the label does not depend on traversal order)
    for allow_optional in (False, True):
        for u in list(order):
            queue.enqueue(u)
        while not queue.is_empty():
            u = queue.dequeue()
            stats["nodes_processed"] += 1
            su = state[u]
            for e in graph.get_node(u).in_edges:
                stats["edges_examined"] += 1
                v = e.source
                if v in state:
                    continue
                hard_edge = e.dep_type in HARD_TYPES
                if e.dep_type == "optional" and not allow_optional:
                    continue
                weak = su["weak"]                        # inherited weakness of the path so far
                if not hard_edge:
                    weak = "optional" if (e.dep_type == "optional" or weak == "optional") else "weak"
                elif weak is None:
                    continue                             # hard edge from a hard node: phase 1 already took it
                d = su["depth"] + 1
                state[v] = {"category": "requires_runtime_verification" if weak == "optional" else "potentially_affected",
                            "depth": d, "via": u, "edge_type": e.dep_type, "weak": weak}
                order.append(v)
                queue.enqueue(v)

    # ---------------- causal paths, metrics
    def causal_path(nid: str) -> List[str]:
        path = [nid]
        while state[path[-1]]["via"] is not None:
            path.append(state[path[-1]]["via"])
        path.reverse()                                   # failed package ... -> nid
        return path

    nodes: Dict[str, Dict[str, Any]] = {}
    sequence: List[Dict[str, Any]] = []
    for i, nid in enumerate(order):
        s = state[nid]
        nodes[nid] = {"category": s["category"], "depth": s["depth"], "order": i, "via": s["via"],
                      "edge_type": s["edge_type"], "path": causal_path(nid), "kind": kind(nid)}
        sequence.append({"order": i, "id": nid, "category": s["category"], "depth": s["depth"], "via": s["via"],
                         "edge_type": s["edge_type"], "kind": kind(nid)})

    pkgs_total = sum(1 for n in graph.nodes() if kind(n.id) == "package")
    reached_pkgs = [n for n in order if kind(n) == "package" and state[n]["category"] != "initially_failed"]
    failed_pkgs = [n for n in failed if kind(n) == "package"]
    affected_set = set(order)
    affected_edges = [{"source": e.source, "target": e.target, "dep_type": e.dep_type,
                       "causal": state.get(e.source, {}).get("via") == e.target}
                      for n in order if state[n]["category"] != "initially_failed"
                      for e in graph.get_node(n).out_edges if e.target in affected_set]
    counts = {c: 0 for c in CATEGORIES}
    for n in order:
        if kind(n) == "package":
            counts[state[n]["category"]] += 1
    crit = critical_ids or set()
    entry = entry_ids or set()
    components_hit = [n for n in order if kind(n) in ("application", "module")]
    metrics = {
        "total_packages": pkgs_total,
        "initially_failed": len(failed_pkgs),
        "directly_affected": sum(1 for n in reached_pkgs if state[n]["depth"] == 1),
        "indirectly_affected": sum(1 for n in reached_pkgs if state[n]["depth"] >= 2),
        "total_potentially_affected": len(reached_pkgs),
        "impact_percent": round(100 * len(reached_pkgs) / pkgs_total, 2) if pkgs_total else 0.0,
        "max_depth": max((state[n]["depth"] for n in reached_pkgs), default=0),
        "affected_paths": len(reached_pkgs),
        "affected_edges": len(affected_edges),
        "critical_affected": sum(1 for n in reached_pkgs if n in crit),
        "entry_modules_affected": sum(1 for n in order if n in entry),
        "category_counts": counts,
        "application_affected": bool(root_key and root_key in state and root_key not in failed),
        "application_category": state[root_key]["category"] if root_key and root_key in state else "unaffected",
        "confirmed_runtime_failures": 0,
    }
    return {"failed": failed, "nodes": nodes, "sequence": sequence, "metrics": metrics,
            "causal_edges": [{"source": nid, "target": s["via"], "dep_type": s["edge_type"]}
                             for nid, s in state.items() if s["via"] is not None],
            "components_affected": components_hit,
            "critical_affected_ids": [n for n in reached_pkgs if n in crit],
            "stats": stats}
