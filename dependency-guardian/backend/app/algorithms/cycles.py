"""Cycle detection and strongly connected components.

detect_cycles          DFS (white/grey/black) back-edge detection with path reconstruction.
                       time O(V + E), space O(V). Each back edge yields one cycle; this is a
                       valid witness set but not necessarily every simple cycle.
strongly_connected_components (Tarjan, iterative)
                       time O(V + E), space O(V). Every node on any cycle lies in an SCC of size
                       >= 2 (or has a self loop), so SCCs are the complete, exact answer to
                       "which packages participate in cycles".
enumerate_simple_cycles bounded enumeration inside each SCC (cycle count can be exponential, so a
                       cap is enforced and reported as ``truncated``).
kosaraju_scc           alternative SCC algorithm (two DFS passes) used to cross-check Tarjan.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .graph import Edge, Graph
from .stack import Stack


@dataclass
class CycleReport:
    cycles: List[List[str]] = field(default_factory=list)       # each: [a, b, c, a]
    back_edges: List[Tuple[str, str]] = field(default_factory=list)
    nodes_processed: int = 0
    edges_examined: int = 0

    @property
    def has_cycle(self) -> bool:
        return bool(self.cycles)


def detect_cycles(graph: Graph) -> CycleReport:
    WHITE, GREY, BLACK = 0, 1, 2
    color: Dict[str, int] = {}
    report = CycleReport()
    for start in graph.node_ids():
        if color.get(start, WHITE) != WHITE:
            continue
        color[start] = GREY
        report.nodes_processed += 1
        path: Stack[str] = Stack()      # nodes on the current DFS path (grey nodes)
        path.push(start)
        frames: Stack[Tuple[str, int]] = Stack()
        frames.push((start, 0))
        while not frames.is_empty():
            u, i = frames.pop()
            out = graph.get_node(u).out_edges
            if i < len(out):
                frames.push((u, i + 1))
                v = out[i].target
                report.edges_examined += 1
                state = color.get(v, WHITE)
                if state == WHITE:
                    color[v] = GREY
                    report.nodes_processed += 1
                    path.push(v)
                    frames.push((v, 0))
                elif state == GREY:
                    nodes = path.to_list_bottom_up()
                    cycle = nodes[nodes.index(v):] + [v]
                    report.cycles.append(cycle)
                    report.back_edges.append((u, v))
            else:
                color[u] = BLACK
                path.pop()
    return report


def strongly_connected_components(graph: Graph) -> List[List[str]]:
    """Tarjan's algorithm, iterative. Components are returned in reverse topological order of the
    condensation (a component appears before any component that depends on it... i.e. dependencies
    first), each sorted by discovery order."""
    index_of: Dict[str, int] = {}
    low: Dict[str, int] = {}
    on_stack = set()
    scc_stack: Stack[str] = Stack()
    counter = 0
    result: List[List[str]] = []
    for root in graph.node_ids():
        if root in index_of:
            continue
        work: Stack[Tuple[str, int]] = Stack()
        work.push((root, 0))
        while not work.is_empty():
            u, i = work.pop()
            if i == 0:
                index_of[u] = low[u] = counter
                counter += 1
                scc_stack.push(u)
                on_stack.add(u)
            out = graph.get_node(u).out_edges
            recursed = False
            while i < len(out):
                v = out[i].target
                i += 1
                if v not in index_of:
                    work.push((u, i))
                    work.push((v, 0))
                    recursed = True
                    break
                if v in on_stack:
                    low[u] = min(low[u], index_of[v])
            if recursed:
                continue
            if low[u] == index_of[u]:
                comp: List[str] = []
                while True:
                    w = scc_stack.pop()
                    on_stack.discard(w)
                    comp.append(w)
                    if w == u:
                        break
                comp.sort(key=lambda n: index_of[n])
                result.append(comp)
            if not work.is_empty():
                parent = work.peek()[0]
                low[parent] = min(low[parent], low[u])
    return result


def kosaraju_scc(graph: Graph) -> List[List[str]]:
    """Two-pass SCC: finishing order on the graph, then DFS on the transpose (reverse adjacency)."""
    from .traversal import dfs

    order = dfs(graph, None, "forward").postorder
    visited = set()
    comps: List[List[str]] = []
    for node in reversed(order):
        if node in visited:
            continue
        res = dfs(graph, [node], "reverse")
        comp = [n for n in res.preorder if n not in visited]
        visited.update(comp)
        comps.append(comp)
    return comps


def cyclic_components(graph: Graph) -> List[List[str]]:
    """SCCs that actually contain a cycle (size >= 2 or a self-loop)."""
    out = []
    for comp in strongly_connected_components(graph):
        if len(comp) > 1 or graph.has_edge(comp[0], comp[0]):
            out.append(comp)
    return out


def enumerate_simple_cycles(graph: Graph, max_cycles: int = 200, max_length: int = 12
                            ) -> Tuple[List[List[str]], bool]:
    """Enumerate simple cycles inside each cyclic SCC (each cycle reported once, rooted at its
    lowest-ordered node). Returns (cycles, truncated)."""
    cycles: List[List[str]] = []
    truncated = False
    for comp in cyclic_components(graph):
        rank = {n: i for i, n in enumerate(comp)}
        for s in comp:
            if truncated:
                break
            # iterative DFS restricted to nodes with rank >= rank[s]
            path = [s]
            on_path = {s}
            frames: List[int] = [0]
            while frames:
                u = path[-1]
                i = frames[-1]
                out = graph.get_node(u).out_edges
                if i >= len(out):
                    frames.pop()
                    on_path.discard(path.pop())
                    continue
                frames[-1] = i + 1
                v = out[i].target
                if v not in rank or rank[v] < rank[s]:
                    continue
                if v == s:
                    cycles.append(path + [s])
                    if len(cycles) >= max_cycles:
                        truncated = True
                        break
                elif v not in on_path and len(path) < max_length:
                    path.append(v)
                    on_path.add(v)
                    frames.append(0)
    return cycles, truncated
