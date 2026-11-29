"""Directed graph with forward and reverse adjacency lists.

CONVENTION (used everywhere in DependenSee):  A -> B  means  "A depends on B".
  * forward adjacency  (``out_edges``): the dependencies of a package
  * reverse adjacency  (``in_edges``) : the dependents of a package

Node lookup and edge-existence checks use the custom :class:`HashTable`.
Complexities (V nodes, E edges, d = degree of the touched node):
  add_node O(1) | add_edge O(1) | has_edge O(1) | remove_edge O(d)
  remove_node O(d_in + d_out) edge work | neighbours O(d) | copy O(V + E)
Space O(V + E).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, Iterator, List, Optional, Tuple

from .hash_table import HashTable


@dataclass
class Edge:
    source: str
    target: str
    dep_type: str = "runtime"          # runtime | dev | optional | peer | build
    weight: float = 1.0
    attrs: Dict[str, Any] = field(default_factory=dict)


class Node:
    __slots__ = ("id", "attrs", "out_edges", "in_edges")

    def __init__(self, node_id: str, attrs: Optional[Dict[str, Any]] = None) -> None:
        self.id = node_id
        self.attrs: Dict[str, Any] = attrs or {}
        self.out_edges: List[Edge] = []   # forward adjacency list
        self.in_edges: List[Edge] = []    # reverse adjacency list


def _edge_key(a: str, b: str) -> str:
    return a + "\x00" + b


class Graph:
    def __init__(self) -> None:
        self._nodes: HashTable[str, Node] = HashTable()
        self._edges: HashTable[str, Edge] = HashTable()
        self._order: List[str] = []   # insertion order -> deterministic iteration
        self._removed = 0             # tombstones in _order (lazy compaction)

    # -- nodes ---------------------------------------------------------------
    def add_node(self, node_id: str, **attrs: Any) -> Node:
        existing = self._nodes.search(node_id)
        if existing is not None:
            existing.attrs.update(attrs)
            return existing
        node = Node(node_id, dict(attrs))
        self._nodes.insert(node_id, node)
        self._order.append(node_id)
        return node

    def has_node(self, node_id: str) -> bool:
        return self._nodes.contains(node_id)

    def get_node(self, node_id: str) -> Node:
        node = self._nodes.search(node_id)
        if node is None:
            raise KeyError(f"unknown node: {node_id}")
        return node

    def remove_node(self, node_id: str) -> bool:
        node = self._nodes.search(node_id)
        if node is None:
            return False
        for e in list(node.out_edges):
            self.remove_edge(e.source, e.target)
        for e in list(node.in_edges):
            self.remove_edge(e.source, e.target)
        self._nodes.delete(node_id)
        self._removed += 1
        if self._removed > 32 and self._removed > len(self._order) // 2:
            self._order = [n for n in self._order if self._nodes.contains(n)]
            self._removed = 0
        return True

    def nodes(self) -> Iterator[Node]:
        for nid in self._order:
            node = self._nodes.search(nid)
            if node is not None:
                yield node

    def node_ids(self) -> List[str]:
        return [n.id for n in self.nodes()]

    # -- edges ---------------------------------------------------------------
    def add_edge(self, source: str, target: str, dep_type: str = "runtime", weight: float = 1.0,
                 **attrs: Any) -> Edge:
        """Add ``source -> target`` (source depends on target). Parallel edges are merged: the
        existing edge is returned unchanged so BFS/DFS never examine duplicates."""
        src, dst = self.get_node(source), self.get_node(target)
        existing = self._edges.search(_edge_key(source, target))
        if existing is not None:
            return existing
        edge = Edge(source, target, dep_type, weight, dict(attrs))
        src.out_edges.append(edge)
        dst.in_edges.append(edge)
        self._edges.insert(_edge_key(source, target), edge)
        return edge

    def has_edge(self, source: str, target: str) -> bool:
        return self._edges.contains(_edge_key(source, target))

    def get_edge(self, source: str, target: str) -> Optional[Edge]:
        return self._edges.search(_edge_key(source, target))

    def remove_edge(self, source: str, target: str) -> bool:
        edge = self._edges.search(_edge_key(source, target))
        if edge is None:
            return False
        self._edges.delete(_edge_key(source, target))
        src, dst = self.get_node(source), self.get_node(target)
        src.out_edges = [e for e in src.out_edges if e is not edge]
        dst.in_edges = [e for e in dst.in_edges if e is not edge]
        return True

    def edges(self) -> Iterator[Edge]:
        for node in self.nodes():
            yield from node.out_edges

    # -- adjacency views -----------------------------------------------------
    def dependencies(self, node_id: str) -> List[str]:
        """Forward adjacency: what ``node_id`` depends on."""
        return [e.target for e in self.get_node(node_id).out_edges]

    def dependents(self, node_id: str) -> List[str]:
        """Reverse adjacency: what depends on ``node_id``."""
        return [e.source for e in self.get_node(node_id).in_edges]

    def out_degree(self, node_id: str) -> int:
        return len(self.get_node(node_id).out_edges)

    def in_degree(self, node_id: str) -> int:
        return len(self.get_node(node_id).in_edges)

    # -- statistics ----------------------------------------------------------
    @property
    def node_count(self) -> int:
        return len(self._nodes)

    @property
    def edge_count(self) -> int:
        return len(self._edges)

    def density(self) -> float:
        """Directed density E / (V (V-1)); 0 for graphs with fewer than 2 nodes."""
        v = self.node_count
        return 0.0 if v < 2 else self.edge_count / (v * (v - 1))

    def isolated_nodes(self) -> List[str]:
        return [n.id for n in self.nodes() if not n.out_edges and not n.in_edges]

    def roots(self) -> List[str]:
        """Nodes nobody depends on (in-degree 0)."""
        return [n.id for n in self.nodes() if not n.in_edges]

    def leaves(self) -> List[str]:
        """Nodes with no dependencies (out-degree 0)."""
        return [n.id for n in self.nodes() if not n.out_edges]

    # -- copies --------------------------------------------------------------
    def copy(self, skip_edges: Optional[Iterable[Tuple[str, str]]] = None) -> "Graph":
        """Deep structural copy, optionally omitting edges (hypothetical scenarios never
        mutate the original graph)."""
        skip = HashTable()
        for a, b in skip_edges or ():
            skip.insert(_edge_key(a, b), True)
        g = Graph()
        for n in self.nodes():
            g.add_node(n.id, **n.attrs)
        for e in self.edges():
            if not skip.contains(_edge_key(e.source, e.target)):
                g.add_edge(e.source, e.target, e.dep_type, e.weight, **e.attrs)
        return g

    def undirected_neighbors(self, node_id: str) -> List[str]:
        node = self.get_node(node_id)
        return [e.target for e in node.out_edges] + [e.source for e in node.in_edges]
