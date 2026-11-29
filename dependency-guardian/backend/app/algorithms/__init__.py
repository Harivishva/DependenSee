"""Custom DSA engine. Nothing in this package imports NetworkX or any graph library."""
from .bst import BinarySearchTree
from .cycles import (CycleReport, cyclic_components, detect_cycles, enumerate_simple_cycles,
                     kosaraju_scc, strongly_connected_components)
from .graph import Edge, Graph, Node
from .hash_table import HashTable
from .heap import BinaryHeap, MaxHeap, MinHeap, top_k
from .linked_list import DoublyLinkedList
from .paths import (articulation_points, dijkstra, kruskal_mst, prim_mst, topological_sort,
                    topological_sort_dfs)
from .queue import Queue
from .searching import binary_search, linear_search, lower_bound
from .sorting import SORTERS, SortStats, heap_sort, insertion_sort, merge_sort, quick_sort
from .stack import Stack
from .traversal import bfs, dfs, dfs_recursive, reachable, shortest_hop_path

__all__ = [
    "BinarySearchTree", "CycleReport", "cyclic_components", "detect_cycles", "enumerate_simple_cycles",
    "kosaraju_scc", "strongly_connected_components", "Edge", "Graph", "Node", "HashTable", "BinaryHeap",
    "MaxHeap", "MinHeap", "top_k", "DoublyLinkedList", "articulation_points", "dijkstra", "kruskal_mst",
    "prim_mst", "topological_sort", "topological_sort_dfs", "Queue", "binary_search", "linear_search",
    "lower_bound", "SORTERS", "SortStats", "heap_sort", "insertion_sort", "merge_sort", "quick_sort",
    "Stack", "bfs", "dfs", "dfs_recursive", "reachable", "shortest_hop_path",
]
