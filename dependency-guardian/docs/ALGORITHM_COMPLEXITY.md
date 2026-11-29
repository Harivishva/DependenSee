# Algorithm complexity reference

V = nodes, E = edges, n = items, k = output size, h = tree height, d = degree. "avg" assumes a good hash / random input.

## Data structures

| Structure | Operation | Best | Average | Worst | Space |
|---|---|---|---|---|---|
| Stack (linked) | push / pop / peek / is_empty | O(1) | O(1) | O(1) | O(n) |
| Queue (linked) | enqueue / dequeue / front / is_empty | O(1) | O(1) | O(1) | O(n) |
| Doubly linked list | append / prepend / pop front/back / remove(node) | O(1) | O(1) | O(1) | O(n) |
| | find by predicate | O(1) | O(n) | O(n) | |
| Hash table (separate chaining, resize at 0.75) | insert / search / update / delete | O(1) | O(1) | O(n) (all keys collide) | O(n + m) |
| Binary heap | push / pop | O(1) | O(log n) | O(log n) | O(n) |
| | peek / is_empty | O(1) | O(1) | O(1) | |
| | heapify (build) | O(n) | O(n) | O(n) | |
| | top-k (size-k heap) | O(n) | O(n log k) | O(n log k) | O(k) |
| Binary search tree (unbalanced) | insert / search / delete | O(log n)\* | O(log n) | O(n) (sorted input → chain) | O(n) |
| | traversals (pre/in/post) | O(n) | O(n) | O(n) | O(h) recursion, O(h) iterative stack |
| Graph (adjacency lists + hash index) | add node / add edge / has_edge | O(1) | O(1) | O(1) | O(V + E) |
| | remove edge | O(d) | O(d) | O(d) | |
| | remove node | O(d_in + d_out) | | | |
| | copy | O(V + E) | | | |

\* best case for a balanced shape.

## Sorting and searching

| Algorithm | Best | Average | Worst | Space | Stable |
|---|---|---|---|---|---|
| Insertion sort | O(n) | O(n²) | O(n²) | O(1) | yes |
| Merge sort (recursive, top-down) | O(n log n) | O(n log n) | O(n log n) | O(n) | yes |
| Quick sort (median-of-three, smaller side first, insertion cut-off) | O(n log n) | O(n log n) | O(n²) | O(log n) | no |
| Heap sort | O(n log n) | O(n log n) | O(n log n) | O(1) extra | no |
| Linear search | O(1) | O(n) | O(n) | O(1) | – |
| Binary search / lower_bound (sorted input) | O(1) | O(log n) | O(log n) | O(1) | – |

## Graph algorithms

| Algorithm | Time | Space | Input assumptions / notes |
|---|---|---|---|
| BFS (queue) | O(V + E) | O(V) | multi-source; hop distance and parent |
| DFS iterative (stack) | O(V + E) | O(V) | no recursion limit |
| DFS recursive | O(V + E) | O(V) call stack | fails on very deep graphs; teaching/Lab only |
| **Failure propagation** (reverse BFS, 3 phases) | O(V + E) (≤ 3 passes) | O(V) | traverses `in_edges` only; records order, depth, causal path |
| Cycle detection (3-colour DFS) | O(V + E) | O(V) | one back-edge cycle per back edge (+ O(depth) to rebuild a path) |
| Tarjan SCC (iterative) | O(V + E) | O(V) | exact set of cycle participants |
| Kosaraju SCC | O(V + E) | O(V + E) | uses the reverse adjacency; cross-checks Tarjan |
| Simple-cycle enumeration | exponential worst case | O(V) | capped (200 cycles, length ≤ 12), reports truncation |
| Topological sort (Kahn / DFS) | O(V + E) | O(V) | reports leftover nodes when cyclic |
| Dijkstra (binary heap) | O((V + E) log V) | O(V) | non-negative weights; path-cost model runtime/build 1, peer 1.5, optional/dev 2 |
| Kruskal (union-find, path compression + rank) | O(E log E) | O(V) | undirected projection → minimum spanning forest |
| Prim (heap) | O(E log V) | O(V + E) | undirected projection |
| Articulation points (Tarjan low-link, iterative) | O(V + E) | O(V) | undirected projection |
| All-nodes reachability (SCC + bitsets) | O(V + E) + O(E·V/w) | O(V²/w) | w = machine word size |
| Criticality | reachability + O(V log V) sort | O(V²/w) | merge-sort ranking |

## Measured vs theoretical

The Algorithm Laboratory (`/lab`) runs these on deterministic inputs (fixed seed LCG) with repeats, and shows min / median /
mean / σ time, peak Python allocation (tracemalloc), operation counters (nodes processed, edges examined, comparisons,
swaps, collisions) and, per size step, the **measured** time ratio next to the ratio the stated complexity **predicts**.
They differ at small n because constant factors and interpreter overhead dominate; wall-clock time is machine dependent
and is never presented as a substitute for the asymptotic bound.
