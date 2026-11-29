"""Topological sort, Dijkstra, minimum spanning forest, articulation points.

topological_sort (Kahn, custom Queue)  O(V + E) time, O(V) space. Returns dependents-first order
                                        (A before B when A -> B). Fails (returns ok=False plus the
                                        nodes left over) when the graph has a cycle.
topological_sort_dfs                    DFS finishing-order variant, O(V + E).
dijkstra (custom MinHeap)               O((V + E) log V) time, O(V) space. Requires non-negative
                                        weights.
kruskal_mst / prim_mst                  minimum spanning FOREST of the undirected projection.
                                        Kruskal O(E log E) with union-find; Prim O(E log V).
articulation_points                     Tarjan low-link on the UNDIRECTED projection, iterative,
                                        O(V + E). Direction is ignored by design: a node is an
                                        articulation point if removing it disconnects the network,
                                        which says nothing about runtime failure semantics.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Set, Tuple

from .graph import Edge, Graph
from .heap import MinHeap
from .queue import Queue
from .sorting import merge_sort
from .stack import Stack


@dataclass
class TopoResult:
    order: List[str]
    ok: bool
    remaining: List[str] = field(default_factory=list)


def topological_sort(graph: Graph) -> TopoResult:
    indeg = {n.id: len(n.in_edges) for n in graph.nodes()}
    queue: Queue[str] = Queue()
    for nid in graph.node_ids():
        if indeg[nid] == 0:
            queue.enqueue(nid)
    order: List[str] = []
    while not queue.is_empty():
        u = queue.dequeue()
        order.append(u)
        for e in graph.get_node(u).out_edges:
            indeg[e.target] -= 1
            if indeg[e.target] == 0:
                queue.enqueue(e.target)
    remaining = [n for n in graph.node_ids() if indeg[n] > 0]
    return TopoResult(order, ok=not remaining, remaining=remaining)


def topological_sort_dfs(graph: Graph) -> TopoResult:
    from .cycles import detect_cycles
    from .traversal import dfs

    if detect_cycles(graph).has_cycle:
        return topological_sort(graph)
    post = dfs(graph, None, "forward").postorder   # dependencies finish first
    post.reverse()                                  # dependents first
    return TopoResult(post, True)


@dataclass
class DijkstraResult:
    dist: Dict[str, float]
    parent: Dict[str, Optional[str]]
    nodes_processed: int = 0
    edges_examined: int = 0

    def path_to(self, target: str) -> Optional[List[str]]:
        if target not in self.dist:
            return None
        path = [target]
        while self.parent[path[-1]] is not None:
            path.append(self.parent[path[-1]])
        path.reverse()
        return path


def dijkstra(graph: Graph, source: str, weight: Optional[Callable[[Edge], float]] = None,
             direction: str = "forward") -> DijkstraResult:
    graph.get_node(source)
    wf = weight or (lambda e: e.weight)
    dist: Dict[str, float] = {source: 0.0}
    parent: Dict[str, Optional[str]] = {source: None}
    done: Set[str] = set()
    heap = MinHeap(key=lambda t: t[0])
    heap.push((0.0, source))
    res = DijkstraResult(dist, parent)
    while not heap.is_empty():
        d, u = heap.pop()
        if u in done:
            continue
        done.add(u)
        res.nodes_processed += 1
        node = graph.get_node(u)
        edges = node.out_edges if direction == "forward" else node.in_edges
        for e in edges:
            res.edges_examined += 1
            w = wf(e)
            if w < 0:
                raise ValueError("Dijkstra requires non-negative edge weights")
            v = e.target if direction == "forward" else e.source
            nd = d + w
            if v not in dist or nd < dist[v]:
                dist[v] = nd
                parent[v] = u
                heap.push((nd, v))
    return res


class UnionFind:
    def __init__(self, items: List[str]) -> None:
        self.parent = {x: x for x in items}
        self.rank = {x: 0 for x in items}

    def find(self, x: str) -> str:
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:       # path compression
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a: str, b: str) -> bool:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True


def _undirected_edges(graph: Graph, weight: Optional[Callable[[Edge], float]]) -> List[Tuple[float, str, str]]:
    wf = weight or (lambda e: e.weight)
    best: Dict[Tuple[str, str], float] = {}
    for e in graph.edges():
        if e.source == e.target:
            continue
        key = (e.source, e.target) if e.source < e.target else (e.target, e.source)
        w = wf(e)
        if key not in best or w < best[key]:
            best[key] = w
    return [(w, a, b) for (a, b), w in best.items()]


def kruskal_mst(graph: Graph, weight: Optional[Callable[[Edge], float]] = None
                ) -> Tuple[List[Tuple[str, str, float]], int]:
    """Returns (forest edges, number of connected components of the undirected projection)."""
    edges = merge_sort(_undirected_edges(graph, weight), key=lambda t: (t[0], t[1], t[2]))
    uf = UnionFind(graph.node_ids())
    chosen: List[Tuple[str, str, float]] = []
    for w, a, b in edges:
        if uf.union(a, b):
            chosen.append((a, b, w))
    return chosen, graph.node_count - len(chosen)


def prim_mst(graph: Graph, weight: Optional[Callable[[Edge], float]] = None
             ) -> Tuple[List[Tuple[str, str, float]], int]:
    adj: Dict[str, List[Tuple[float, str]]] = {n: [] for n in graph.node_ids()}
    for w, a, b in _undirected_edges(graph, weight):
        adj[a].append((w, b))
        adj[b].append((w, a))
    seen: Set[str] = set()
    chosen: List[Tuple[str, str, float]] = []
    components = 0
    for start in graph.node_ids():
        if start in seen:
            continue
        components += 1
        seen.add(start)
        heap = MinHeap(key=lambda t: t[0])
        for w, v in adj[start]:
            heap.push((w, v, start))
        while not heap.is_empty():
            w, v, frm = heap.pop()
            if v in seen:
                continue
            seen.add(v)
            chosen.append((frm, v, w))
            for w2, x in adj[v]:
                if x not in seen:
                    heap.push((w2, x, v))
    return chosen, components


def articulation_points(graph: Graph, exclude: Optional[Set[str]] = None) -> List[str]:
    """Articulation points of the undirected projection (optionally ignoring ``exclude`` nodes,
    e.g. the synthetic application root)."""
    skip = exclude or set()
    ids = [n for n in graph.node_ids() if n not in skip]
    adj: Dict[str, List[str]] = {}
    for n in ids:
        seen_n: Set[str] = set()
        lst = []
        for m in graph.undirected_neighbors(n):
            if m in skip or m == n or m in seen_n:
                continue
            seen_n.add(m)
            lst.append(m)
        adj[n] = lst
    disc: Dict[str, int] = {}
    low: Dict[str, int] = {}
    points: Set[str] = set()
    timer = 0
    for root in ids:
        if root in disc:
            continue
        root_children = 0
        disc[root] = low[root] = timer
        timer += 1
        stack: Stack[Tuple[str, Optional[str], int]] = Stack()
        stack.push((root, None, 0))
        while not stack.is_empty():
            u, par, i = stack.pop()
            if i < len(adj[u]):
                stack.push((u, par, i + 1))
                v = adj[u][i]
                if v == par:
                    continue
                if v in disc:
                    low[u] = min(low[u], disc[v])
                else:
                    disc[v] = low[v] = timer
                    timer += 1
                    if u == root:
                        root_children += 1
                    stack.push((v, u, 0))
            elif par is not None:
                low[par] = min(low[par], low[u])
                if par != root and low[u] >= disc[par]:
                    points.add(par)
        if root_children > 1:
            points.add(root)
    return [n for n in ids if n in points]
