# DSA syllabus mapping

For each concept: **where** (file), **why it is required**, **how it works here**, **time / space**, **why this choice**.
Only things that are actually implemented are listed; see the last section for what is deliberately not wired into workflows.

## Linear structures

| Concept | Where | Why required | How it works here | Time / Space | Why appropriate |
|---|---|---|---|---|---|
| Stack | `algorithms/stack.py` | DFS needs LIFO; recursion would overflow on deep chains | singly linked nodes, top pointer; iterative DFS / Tarjan keep `(node, next-edge-index)` frames on it | push/pop/peek O(1); O(n) | removes the recursion limit; O(1) with no resizing |
| Queue | `algorithms/queue.py` | BFS needs FIFO | linked nodes with head and tail pointers (tail reset when emptied) | O(1) per op; O(n) | **failure propagation is a BFS**, so hop depth = propagation depth |
| Doubly linked list | `algorithms/linked_list.py` | ordered history with cheap ends | head/tail, `prev`/`next`; `max_length` drops the oldest in O(1); `reversed()` walks back | append/remove O(1); O(n) | simulation/analysis history is append-only and read newest-first |
| Hash table | `algorithms/hash_table.py` | package lookup and edge existence | separate chaining, FNV-1a, doubling resize at load 0.75, collision counters | avg O(1), worst O(n); O(n + m) | O(1) package/edge lookup is what makes graph construction and merging parallel edges linear |

## Non-linear structures

| Concept | Where | Why required | How it works here | Time / Space | Why appropriate |
|---|---|---|---|---|---|
| Binary search tree | `algorithms/bst.py` | ordered index | unbalanced BST with duplicate-overwrite, two-child delete via in-order successor, recursive traversals + iterative in-order | avg O(log n), worst O(n); O(n) | the depth→count distribution has few, mostly consecutive keys; in-order gives the sorted histogram |
| Binary heap | `algorithms/heap.py` | priority queue | array-backed, sift up/down, min/max variants, `top_k` | push/pop O(log n), heapify O(n) | Dijkstra, Prim and top-k need a priority queue |
| Graph (adjacency list) | `algorithms/graph.py` | the model of dependencies | forward + reverse lists; hash-indexed nodes/edges; deep copy with removed edges (hypothetical scenarios) | O(1) add; O(V + E) space | sparse (E ≈ 3V); reverse list makes "who depends on X" O(d) |

## Sorting and searching

| Concept | Where | Why / how | Time / Space | Why appropriate |
|---|---|---|---|---|
| Merge sort (recursive) | `sorting.py` | ranks criticality, vulnerabilities, cycle suggestions, recovery candidates | O(n log n) / O(n), stable | guaranteed bound and stability for multi-key ranking |
| Insertion, Quick, Heap sort | `sorting.py` | compared in the Algorithm Laboratory with comparison/swap counts | see reference | demonstrates best/worst behaviour (sorted, reversed, few-unique inputs) |
| Linear / binary search, lower_bound | `searching.py` | package search: prefix hits by binary search over the sorted lower-case name index | O(n) / O(log n) | prefix queries are range queries on sorted data |

## Graph algorithms

| Concept | Where | Why / how | Time / Space | Why appropriate |
|---|---|---|---|---|
| BFS | `traversal.py` | hop distance, shortest hop path, reachability | O(V + E) / O(V) | unweighted shortest paths |
| **Reverse BFS failure propagation** | `simulators/propagation.py` | the What-If simulator: seeds = failed packages; follows `in_edges`; records order, depth, causal parent and edge type; three phases (hard, dev/peer, optional) | O(V + E) (≤ 3 passes) / O(V) | exact reachability over dependents, each node expanded once |
| DFS (iterative + recursive) | `traversal.py` | forests, finishing order, teaching | O(V + E) | iterative form is used by the product |
| Directed cycle detection | `cycles.py` | white/grey/black DFS; a grey target is a back edge; the path is read from the explicit stack | O(V + E) | detects *and reconstructs* every cycle's path |
| SCC (Tarjan, Kosaraju) | `cycles.py` | exact cycle participants; condensation for reachability | O(V + E) | a node is on a cycle iff its SCC has ≥ 2 nodes (or a self-loop) |
| Topological sort (Kahn, DFS) | `paths.py` | acyclicity test and ordering | O(V + E) | reports the nodes left over when cyclic |
| Dijkstra | `paths.py` | dependency depth (application→module edges weigh 0) and cheapest path with edge-type weights | O((V + E) log V) | non-negative weights, heap-based |
| MST (Kruskal + union-find, Prim) | `paths.py` | minimum spanning forest of the undirected projection; component count | O(E log E) / O(E log V) | union-find also yields connectivity |
| Articulation points | `paths.py` | structural bridges (single-point-of-failure heuristic) | O(V + E) | computed on the undirected projection (stated limitation) |

## Recursion

Recursive DFS (`dfs_recursive`), recursive merge sort, recursive BST traversals (`inorder/preorder/postorder`). Iterative
alternatives exist for graphs (`dfs`, Tarjan, cycle detection) and BSTs (`inorder_iterative`), and tests verify that the
iterative DFS matches the recursive one and survives a 6,000-deep chain.

## Complexity documentation

Per-function docstrings state purpose, assumptions and complexity; [ALGORITHM_COMPLEXITY.md](ALGORITHM_COMPLEXITY.md) gives
best/average/worst/space tables; the Algorithm Laboratory shows measured behaviour next to the theory.

## Implemented and tested but not part of an analysis workflow

Prim's MST, Kosaraju SCC, topological sort by DFS, insertion/quick/heap sort, recursive DFS, linear search and the recursive
BST traversals. They are exercised by unit tests and (where applicable) the Algorithm Laboratory; the product does not
claim a workflow use for them.
