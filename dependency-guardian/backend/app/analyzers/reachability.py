"""All-nodes transitive reachability counts via SCC condensation + bitset propagation.

Running a BFS from every node is O(V (V + E)). Instead:
  1. Tarjan SCC (custom, O(V + E)) collapses cycles, giving a DAG of components.
  2. Components are processed in topological order; each component's reachable set is the bitwise OR
     (Python big-int used as a bitset) of its neighbours' sets plus their own members: O(E * V / w).
The result is exactly the set a per-node BFS would return, which the test-suite verifies.

``direction='reverse'`` yields transitive DEPENDENTS (who is hurt if v fails); ``'forward'`` yields
transitive DEPENDENCIES.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

from ..algorithms import Graph, strongly_connected_components


def reachability_bitsets(graph: Graph, direction: str = "reverse") -> Tuple[Dict[str, int], Dict[str, int]]:
    """Returns (bits_of_node, reach_bits). ``reach_bits[v]`` has bit ``bits_of_node[u]`` set iff u is
    reachable from v (v excluded unless v lies on a cycle through itself)."""
    ids = graph.node_ids()
    bit = {nid: 1 << i for i, nid in enumerate(ids)}
    comps = strongly_connected_components(graph)       # dependencies-first order (sinks first)
    comp_of: Dict[str, int] = {}
    for ci, comp in enumerate(comps):
        for n in comp:
            comp_of[n] = ci
    members_bits = [sum(bit[n] for n in comp) for comp in comps]
    cyclic = [len(c) > 1 or graph.has_edge(c[0], c[0]) for c in comps]
    comp_reach: List[int] = [0] * len(comps)           # bits reachable from the component (own members excluded)

    # forward: process sinks first (comps order); reverse: process sources first (reversed order)
    order = range(len(comps)) if direction == "forward" else range(len(comps) - 1, -1, -1)
    for ci in order:
        acc = 0
        for n in comps[ci]:
            node = graph.get_node(n)
            edges = node.out_edges if direction == "forward" else node.in_edges
            for e in edges:
                other = e.target if direction == "forward" else e.source
                oc = comp_of[other]
                if oc != ci:
                    acc |= comp_reach[oc] | members_bits[oc]
        comp_reach[ci] = acc
    reach: Dict[str, int] = {}
    for ci, comp in enumerate(comps):
        for n in comp:
            # inside a multi-node cycle every member (v included) is reachable from v; a lone self-loop
            # makes v reach itself; an acyclic singleton reaches only what lies outside its component
            if len(comp) > 1:
                own = members_bits[ci]
            elif cyclic[ci]:
                own = bit[n]
            else:
                own = 0
            reach[n] = comp_reach[ci] | own
    return bit, reach


def reach_counts(graph: Graph, direction: str, mask_ids: List[str]) -> Dict[str, int]:
    """Number of reachable nodes restricted to ``mask_ids`` (v itself never counted)."""
    bit, reach = reachability_bitsets(graph, direction)
    mask = 0
    for n in mask_ids:
        mask |= bit[n]
    return {n: (reach[n] & mask & ~bit[n]).bit_count() for n in graph.node_ids()}
