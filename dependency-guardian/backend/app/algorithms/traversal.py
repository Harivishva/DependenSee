"""Graph traversals: BFS, iterative DFS, recursive DFS, hop paths, reachability.

``direction='forward'`` follows A -> B (dependencies); ``'reverse'`` follows B <- A
(dependents). All traversals report ``TraversalStats`` (nodes processed, edges
examined) so the Algorithm Laboratory can show operation counts.

BFS               time O(V + E)   space O(V)   (custom Queue frontier)
DFS iterative     time O(V + E)   space O(V)   (custom Stack, no recursion limit)
DFS recursive     time O(V + E)   space O(V)   call stack depth up to V - use only on small graphs
shortest_hop_path time O(V + E)   space O(V)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from .graph import Edge, Graph
from .queue import Queue
from .stack import Stack

EdgeFilter = Callable[[Edge], bool]


@dataclass
class TraversalStats:
    nodes_processed: int = 0
    edges_examined: int = 0


@dataclass
class BFSResult:
    order: List[str] = field(default_factory=list)
    depth: Dict[str, int] = field(default_factory=dict)
    parent: Dict[str, Optional[str]] = field(default_factory=dict)
    stats: TraversalStats = field(default_factory=TraversalStats)


def _adj(graph: Graph, node_id: str, direction: str) -> List[Tuple[str, Edge]]:
    node = graph.get_node(node_id)
    if direction == "forward":
        return [(e.target, e) for e in node.out_edges]
    if direction == "reverse":
        return [(e.source, e) for e in node.in_edges]
    raise ValueError("direction must be 'forward' or 'reverse'")


def bfs(graph: Graph, sources: Iterable[str], direction: str = "forward",
        edge_filter: Optional[EdgeFilter] = None) -> BFSResult:
    """Multi-source breadth-first search. ``depth`` is the hop distance from the nearest source."""
    res = BFSResult()
    queue: Queue[str] = Queue()
    for s in sources:
        if s not in res.depth:
            graph.get_node(s)  # raises KeyError for unknown ids
            res.depth[s] = 0
            res.parent[s] = None
            queue.enqueue(s)
    while not queue.is_empty():
        u = queue.dequeue()
        res.order.append(u)
        res.stats.nodes_processed += 1
        for v, edge in _adj(graph, u, direction):
            res.stats.edges_examined += 1
            if edge_filter is not None and not edge_filter(edge):
                continue
            if v not in res.depth:
                res.depth[v] = res.depth[u] + 1
                res.parent[v] = u
                queue.enqueue(v)
    return res


@dataclass
class DFSResult:
    preorder: List[str] = field(default_factory=list)
    postorder: List[str] = field(default_factory=list)
    parent: Dict[str, Optional[str]] = field(default_factory=dict)
    stats: TraversalStats = field(default_factory=TraversalStats)


def dfs(graph: Graph, sources: Optional[Iterable[str]] = None, direction: str = "forward",
        edge_filter: Optional[EdgeFilter] = None) -> DFSResult:
    """Iterative DFS using the custom Stack. With ``sources=None`` every node is a start candidate
    (a full DFS forest)."""
    res = DFSResult()
    starts = list(sources) if sources is not None else graph.node_ids()
    visited = set()
    for s in starts:
        if s in visited:
            continue
        graph.get_node(s)
        visited.add(s)
        res.parent[s] = None
        res.preorder.append(s)
        res.stats.nodes_processed += 1
        stack: Stack[Tuple[str, List[Tuple[str, Edge]], int]] = Stack()
        stack.push((s, _adj(graph, s, direction), 0))
        while not stack.is_empty():
            u, adj, i = stack.pop()
            advanced = False
            while i < len(adj):
                v, edge = adj[i]
                i += 1
                res.stats.edges_examined += 1
                if edge_filter is not None and not edge_filter(edge):
                    continue
                if v not in visited:
                    visited.add(v)
                    res.parent[v] = u
                    res.preorder.append(v)
                    res.stats.nodes_processed += 1
                    stack.push((u, adj, i))
                    stack.push((v, _adj(graph, v, direction), 0))
                    advanced = True
                    break
            if not advanced:
                res.postorder.append(u)
    return res


def dfs_recursive(graph: Graph, sources: Optional[Iterable[str]] = None,
                  direction: str = "forward") -> DFSResult:
    """Textbook recursive DFS (for teaching/benchmarks). Raises RecursionError on very deep graphs;
    use :func:`dfs` for arbitrary inputs."""
    res = DFSResult()
    visited = set()

    def visit(u: str, par: Optional[str]) -> None:
        visited.add(u)
        res.parent[u] = par
        res.preorder.append(u)
        res.stats.nodes_processed += 1
        for v, _ in _adj(graph, u, direction):
            res.stats.edges_examined += 1
            if v not in visited:
                visit(v, u)
        res.postorder.append(u)

    for s in (list(sources) if sources is not None else graph.node_ids()):
        if s not in visited:
            visit(s, None)
    return res


def reachable(graph: Graph, source: str, direction: str = "forward",
              edge_filter: Optional[EdgeFilter] = None) -> List[str]:
    """All nodes reachable from ``source`` (excluding it), in BFS order."""
    res = bfs(graph, [source], direction, edge_filter)
    return [n for n in res.order if n != source]


def shortest_hop_path(graph: Graph, source: str, target: str, direction: str = "forward") -> Optional[List[str]]:
    """Fewest-edge path source -> ... -> target following ``direction``; None if unreachable."""
    res = bfs(graph, [source], direction)
    if target not in res.depth:
        return None
    path = [target]
    while res.parent[path[-1]] is not None:
        path.append(res.parent[path[-1]])
    path.reverse()
    return path


def depths_from(graph: Graph, source: str) -> Dict[str, int]:
    """Minimum dependency depth of every node reachable from ``source`` (the application root)."""
    return bfs(graph, [source], "forward").depth
