# DSA implementation

All core data structures and algorithms live in `backend/app/algorithms/` and are written from scratch.
The package imports no graph library. Python `dict`/`set`/`list` are used only for ordinary bookkeeping (visited sets,
result assembly) and never in place of a structure being demonstrated. Complexities are in
[ALGORITHM_COMPLEXITY.md](ALGORITHM_COMPLEXITY.md); the syllabus mapping is in [DSA_SYLLABUS_MAPPING.md](DSA_SYLLABUS_MAPPING.md).

| Module | Contents | Where it is used in the product |
|---|---|---|
| `stack.py` | linked-list `Stack` (push, pop, peek, is_empty) | iterative DFS, cycle detection, Tarjan SCC, articulation points, BST height |
| `queue.py` | linked-list `Queue` (enqueue, dequeue, front, is_empty) | BFS, **failure propagation**, Kahn topological sort |
| `linked_list.py` | `DoublyLinkedList` (append/prepend/remove O(1), bounded length, newest-first walk) | analysis / simulation event history |
| `hash_table.py` | separate-chaining `HashTable` (insert, search, update, delete; FNV-1a; resize at load 0.75) | node lookup and edge index in `Graph`, package-name index |
| `heap.py` | `BinaryHeap` min/max, `top_k` | Dijkstra priority queue, Prim, top-k selection (criticality cross-check) |
| `bst.py` | `BinarySearchTree` (insert, search, delete, inorder/preorder/postorder, iterative inorder) | dependency-depth distribution (read in order) |
| `sorting.py` | insertion, merge, quick (median-of-three), heap sort, with comparison/swap counters | merge sort ranks criticality, cycle suggestions, vulnerabilities; all four in the Lab |
| `searching.py` | linear, binary, `lower_bound` | prefix package search over the sorted name index |
| `graph.py` | `Graph`: forward + reverse adjacency, add/remove node/edge, copy-with-removed-edges, statistics helpers | the whole application |
| `traversal.py` | BFS, iterative DFS, recursive DFS, hop paths, reachability | explorer paths, inspector, simulation helpers, Lab |
| `cycles.py` | DFS (3-colour) cycle detection with path reconstruction, Tarjan SCC (iterative), Kosaraju SCC, bounded simple-cycle enumeration | Cycle Detection page, statistics, criticality, reachability |
| `paths.py` | Kahn + DFS topological sort, Dijkstra, Kruskal (union-find) and Prim MST, articulation points | acyclicity test, depth and path cost, connected components, single-point-of-failure heuristic |

## Design notes

* **Direction.** `A -> B` = A depends on B. `Graph.out_edges` are dependencies, `Graph.in_edges` dependents. Propagation
  uses `in_edges` only.
* **Deep graphs.** Every graph algorithm used by the product is iterative with an explicit `Stack`/`Queue`; the recursive
  DFS and recursive merge sort exist for teaching and the Lab (recursive DFS is capped at 900 nodes there). A test runs
  DFS, cycle detection and SCC on a 6,000-node chain without hitting the recursion limit.
* **Parallel edges** are merged (strongest type wins), so traversals never examine duplicates.
* **Reachability for all nodes** (`analyzers/reachability.py`): Tarjan SCC condenses the graph, then each component's
  reachable set is the big-integer bitwise OR of its neighbours' sets – O(E·V/w) instead of V BFS runs. Tests assert
  equality with per-node BFS on random graphs, in both directions.
* **Sorting stability.** Insertion and merge sort are stable; ranking sorts use total-order keys (score, tie-breakers,
  name, id) so output is deterministic regardless.
* **MST / articulation points** run on an undirected projection (parallel and anti-parallel edges collapsed to the
  cheapest). Direction and dependency type are ignored by design; the UI and docs say so.
* **Not claimed as product features:** Prim's MST, Kosaraju, insertion/quick/heap sort, recursive DFS and the recursive
  BST traversals are implemented and unit-tested, and several are exercised in the Algorithm Laboratory, but they are not
  part of the analysis workflows (their assumptions do not add anything there).

## Verification

`backend/app/tests/test_structures.py` and `test_graph_algorithms.py` (45 tests) cover every structure and algorithm,
including randomised cross-checks: sorters vs Python's `sorted`, Tarjan vs Kosaraju, Kruskal vs Prim, DFS iterative vs
recursive, articulation points vs brute-force vertex removal, bitset reachability vs BFS, propagation vs a
fix-point oracle (`test_simulation.py`).
