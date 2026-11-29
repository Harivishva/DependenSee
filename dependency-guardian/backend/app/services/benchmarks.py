"""Algorithm Laboratory: deterministic datasets + repeated, timed runs of the custom DSA engine.

Measured wall-clock time on one machine is empirical; the theoretical complexity is a bound on growth.
Both are reported side by side and the 'growth' column compares the measured time ratio between
successive input sizes with the ratio the stated complexity would predict - they are expected to differ
(constant factors, caches, interpreter overhead), which is the point of the exercise.
"""
from __future__ import annotations

import math
import statistics
import time
import tracemalloc
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..algorithms import (Graph, HashTable, SORTERS, SortStats, binary_search, bfs, detect_cycles, dfs,
                          dfs_recursive, kosaraju_scc, linear_search, strongly_connected_components)
from ..core.errors import Invalid
from ..simulators.propagation import simulate_failure

MAX_RUNTIME_SECONDS = 25.0
MAX_GRAPH_NODES = 20000
MAX_SORT_SIZE = 100000
INSERTION_CAP = 5000
RECURSIVE_DFS_CAP = 900


class LCG:
    """Deterministic pseudo-random source (same sequence on every machine / run)."""

    def __init__(self, seed: int) -> None:
        self.s = seed & 0x7FFFFFFF

    def next(self, n: int) -> int:
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return (self.s >> 8) % n


def make_graph(n: int, avg_out_degree: float, seed: int, back_edge_fraction: float = 0.0) -> Graph:
    """Deterministic graph: edges only go from lower to higher index (a DAG) except for the requested
    fraction of back edges which create cycles."""
    rnd = LCG(seed)
    g = Graph()
    for i in range(n):
        g.add_node(f"n{i}")
    target_edges = int(n * avg_out_degree)
    attempts = 0
    while g.edge_count < target_edges and attempts < target_edges * 6 + 10 and n > 1:
        attempts += 1
        a, b = rnd.next(n), rnd.next(n)
        if a == b:
            continue
        if a > b:
            if (rnd.next(1000) / 1000.0) >= back_edge_fraction:
                a, b = b, a
        g.add_edge(f"n{a}", f"n{b}")
    return g


def make_array(n: int, pattern: str, seed: int) -> List[int]:
    rnd = LCG(seed)
    if pattern == "sorted":
        return list(range(n))
    if pattern == "reversed":
        return list(range(n, 0, -1))
    if pattern == "few_unique":
        return [rnd.next(10) for _ in range(n)]
    return [rnd.next(n * 10 + 1) for _ in range(n)]


# ----------------------------------------------------------------------------- catalog
CATALOG: Dict[str, Dict[str, Any]] = {
    "traversal": {"title": "Graph traversal", "input": "graph (nodes n, edges ~ n x density)", "algorithms": {
        "bfs": {"label": "BFS (queue)", "time": "O(V + E)", "space": "O(V)", "growth": "linear"},
        "dfs_iterative": {"label": "DFS iterative (stack)", "time": "O(V + E)", "space": "O(V)", "growth": "linear"},
        "dfs_recursive": {"label": "DFS recursive", "time": "O(V + E)", "space": "O(V) call stack", "growth": "linear"}}},
    "cycles": {"title": "Cycle detection & SCC", "input": "graph with back edges", "algorithms": {
        "dfs_cycle_detection": {"label": "DFS back-edge detection", "time": "O(V + E)", "space": "O(V)", "growth": "linear"},
        "tarjan_scc": {"label": "Tarjan SCC", "time": "O(V + E)", "space": "O(V)", "growth": "linear"},
        "kosaraju_scc": {"label": "Kosaraju SCC", "time": "O(V + E)", "space": "O(V + E)", "growth": "linear"}}},
    "propagation": {"title": "Failure propagation", "input": "graph; one failed node", "algorithms": {
        "failure_propagation": {"label": "Reverse BFS propagation", "time": "O(V + E)", "space": "O(V)", "growth": "linear"}}},
    "sorting": {"title": "Sorting", "input": "array of n integers", "algorithms": {
        "insertion": {"label": "Insertion sort", "time": "best O(n), avg/worst O(n^2)", "space": "O(1)", "growth": "quadratic"},
        "merge": {"label": "Merge sort", "time": "O(n log n)", "space": "O(n)", "growth": "nlogn"},
        "quick": {"label": "Quick sort (median of three)", "time": "avg O(n log n), worst O(n^2)", "space": "O(log n)", "growth": "nlogn"},
        "heap": {"label": "Heap sort", "time": "O(n log n)", "space": "O(1) extra", "growth": "nlogn"},
        "python_sorted": {"label": "Python sorted() (reference, not custom)", "time": "O(n log n)", "space": "O(n)", "growth": "nlogn"}}},
    "hashtable": {"title": "Hash table", "input": "n string keys", "algorithms": {
        "custom_insert": {"label": "Custom insert n keys", "time": "avg O(1) each => O(n)", "space": "O(n)", "growth": "linear"},
        "custom_search": {"label": "Custom search n keys", "time": "avg O(1) each => O(n)", "space": "O(1)", "growth": "linear"},
        "custom_delete": {"label": "Custom delete n keys", "time": "avg O(1) each => O(n)", "space": "O(1)", "growth": "linear"},
        "dict_insert": {"label": "Python dict insert (reference)", "time": "avg O(1) each => O(n)", "space": "O(n)", "growth": "linear"}}},
    "searching": {"title": "Searching", "input": "sorted array; n/10 lookups", "algorithms": {
        "linear_search": {"label": "Linear search", "time": "O(n) per lookup", "space": "O(1)", "growth": "linear_x_queries"},
        "binary_search": {"label": "Binary search", "time": "O(log n) per lookup", "space": "O(1)", "growth": "log_x_queries"}}},
}


def catalog() -> Dict[str, Any]:
    return {"suites": [{"id": k, "title": v["title"], "input": v["input"],
                        "algorithms": [{"id": a, **meta} for a, meta in v["algorithms"].items()]}
                       for k, v in CATALOG.items()],
            "limits": {"max_graph_nodes": MAX_GRAPH_NODES, "max_sort_size": MAX_SORT_SIZE,
                       "insertion_sort_cap": INSERTION_CAP, "recursive_dfs_cap": RECURSIVE_DFS_CAP,
                       "max_runtime_seconds": MAX_RUNTIME_SECONDS},
            "patterns": ["random", "sorted", "reversed", "few_unique"],
            "note": "Measured times are machine-dependent; complexity classes describe growth, not absolute speed."}


# ----------------------------------------------------------------------------- runners
def _prepare(suite: str, algo: str, n: int, density: float, seed: int, pattern: str,
             back_fraction: float) -> Tuple[Callable[[], Dict[str, Any]], Dict[str, Any]]:
    """Return (callable that performs one timed run and returns op counts, descriptor of the input)."""
    if suite in ("traversal", "cycles", "propagation"):
        bf = back_fraction if suite == "cycles" else 0.0
        g = make_graph(n, density, seed, bf)
        info = {"nodes": g.node_count, "edges": g.edge_count}
        if algo == "bfs":
            return (lambda: _ops(bfs(g, ["n0"]).stats)), info
        if algo == "dfs_iterative":
            return (lambda: _ops(dfs(g, ["n0"]).stats)), info
        if algo == "dfs_recursive":
            return (lambda: _ops(dfs_recursive(g, ["n0"]).stats)), info
        if algo == "dfs_cycle_detection":
            return (lambda: _cycle_ops(detect_cycles(g))), info
        if algo == "tarjan_scc":
            return (lambda: {"components": len(strongly_connected_components(g))}), info
        if algo == "kosaraju_scc":
            return (lambda: {"components": len(kosaraju_scc(g))}), info
        if algo == "failure_propagation":
            fail = f"n{n - 1}"
            return (lambda: {k: v for k, v in simulate_failure(g, [fail])["stats"].items()}), info
    if suite == "sorting":
        data = make_array(n, pattern, seed)
        info = {"input_size": n, "pattern": pattern}
        if algo == "python_sorted":
            return (lambda: (sorted(data), {})[1]), info

        def run_sort() -> Dict[str, Any]:
            st = SortStats()
            SORTERS[algo](data, stats=st)
            return {"comparisons": st.comparisons, "swaps": st.swaps}
        return run_sort, info
    if suite == "hashtable":
        keys = [f"pkg-{i}-{LCG(seed + i).next(100000)}" for i in range(n)]
        info = {"input_size": n}
        if algo == "custom_insert":
            def run() -> Dict[str, Any]:
                h = HashTable()
                for k in keys:
                    h.insert(k, 1)
                return {"collisions": h.collisions, "longest_chain": h.longest_chain(), "load_factor": round(h.load_factor, 3)}
            return run, info
        if algo == "dict_insert":
            def run_d() -> Dict[str, Any]:
                d = {}
                for k in keys:
                    d[k] = 1
                return {}
            return run_d, info
        prefilled = HashTable()
        for k in keys:
            prefilled.insert(k, 1)
        if algo == "custom_search":
            return (lambda: {"found": sum(1 for k in keys if prefilled.search(k) is not None)}), info

        def run_delete() -> Dict[str, Any]:           # delete on a fresh copy each run
            h = HashTable()
            for k in keys:
                h.insert(k, 1)
            return {"deleted": sum(1 for k in keys if h.delete(k))}
        return run_delete, info
    if suite == "searching":
        arr = list(range(n))
        rnd = LCG(seed)
        targets = [rnd.next(n * 2) for _ in range(max(n // 10, 1))]
        info = {"input_size": n, "lookups": len(targets)}
        fn = linear_search if algo == "linear_search" else binary_search
        return (lambda: {"found": sum(1 for t in targets if fn(arr, t) >= 0)}), info
    raise Invalid(f"unknown algorithm '{algo}' for suite '{suite}'")


def _ops(stats: Any) -> Dict[str, Any]:
    return {"nodes_processed": stats.nodes_processed, "edges_examined": stats.edges_examined}


def _cycle_ops(rep: Any) -> Dict[str, Any]:
    return {"nodes_processed": rep.nodes_processed, "edges_examined": rep.edges_examined, "cycles_found": len(rep.cycles)}


def _predicted_ratio(kind: str, n1: int, n2: int) -> float:
    if kind == "quadratic":
        return (n2 / n1) ** 2
    if kind == "nlogn":
        return (n2 * math.log2(max(n2, 2))) / (n1 * math.log2(max(n1, 2)))
    if kind == "linear_x_queries":
        return (n2 / n1) ** 2          # n/10 lookups x O(n) each
    if kind == "log_x_queries":
        return (n2 * math.log2(max(n2, 2))) / (n1 * math.log2(max(n1, 2)))
    return n2 / n1


def run_benchmarks(suite: str, algorithms: Optional[List[str]], sizes: List[int], *, density: float = 3.0,
                   repeats: int = 5, seed: int = 42, pattern: str = "random",
                   back_edge_fraction: float = 0.05, measure_memory: bool = True) -> Dict[str, Any]:
    if suite not in CATALOG:
        raise Invalid(f"unknown suite '{suite}'", {"suites": list(CATALOG)})
    meta = CATALOG[suite]["algorithms"]
    algos = algorithms or list(meta)
    for a in algos:
        if a not in meta:
            raise Invalid(f"unknown algorithm '{a}' for suite '{suite}'", {"available": list(meta)})
    if not sizes or len(sizes) > 8:
        raise Invalid("provide between 1 and 8 input sizes")
    if not 1 <= repeats <= 30:
        raise Invalid("repeats must be between 1 and 30")
    if not 0.1 <= density <= 20:
        raise Invalid("density (average out-degree) must be between 0.1 and 20")
    graph_suite = suite in ("traversal", "cycles", "propagation")
    limit = MAX_GRAPH_NODES if graph_suite else MAX_SORT_SIZE
    sizes = sorted(set(int(s) for s in sizes))
    if sizes[0] < 2 or sizes[-1] > limit:
        raise Invalid(f"sizes must be between 2 and {limit} for this suite")
    t_start = time.perf_counter()
    rows: List[Dict[str, Any]] = []
    truncated = False
    for algo in algos:
        previous: Optional[Dict[str, Any]] = None
        for n in sizes:
            row: Dict[str, Any] = {"algorithm": algo, "label": meta[algo]["label"], "size": n,
                                   "time_complexity": meta[algo]["time"], "space_complexity": meta[algo]["space"]}
            if algo == "insertion" and n > INSERTION_CAP:
                row.update(skipped=f"insertion sort skipped above n={INSERTION_CAP} (O(n^2))")
                rows.append(row)
                continue
            if algo == "dfs_recursive" and n > RECURSIVE_DFS_CAP:
                row.update(skipped=f"recursive DFS skipped above n={RECURSIVE_DFS_CAP} to avoid recursion limits "
                                   "(iterative DFS covers larger graphs)")
                rows.append(row)
                continue
            if time.perf_counter() - t_start > MAX_RUNTIME_SECONDS:
                truncated = True
                row.update(skipped="time budget exhausted")
                rows.append(row)
                continue
            try:
                fn, info = _prepare(suite, algo, n, density, seed, pattern, back_edge_fraction)
                ops = fn()                                       # warm-up run, also provides op counts
                samples: List[float] = []
                for _ in range(repeats):
                    t0 = time.perf_counter_ns()
                    fn()
                    samples.append((time.perf_counter_ns() - t0) / 1e6)
                peak_kb = None
                if measure_memory:
                    tracemalloc.start()
                    fn()
                    peak_kb = round(tracemalloc.get_traced_memory()[1] / 1024, 1)
                    tracemalloc.stop()
            except RecursionError:
                row.update(skipped="recursion limit reached")
                rows.append(row)
                continue
            mean = statistics.fmean(samples)
            row.update(info)
            row.update({"runs": repeats, "min_ms": round(min(samples), 4), "median_ms": round(statistics.median(samples), 4),
                        "mean_ms": round(mean, 4), "max_ms": round(max(samples), 4),
                        "stdev_ms": round(statistics.pstdev(samples), 4) if repeats > 1 else 0.0,
                        "peak_memory_kb": peak_kb, "operations": ops})
            if previous and previous["median_ms"] > 0:
                measured = row["median_ms"] / previous["median_ms"]
                predicted = _predicted_ratio(meta[algo]["growth"], previous["size"], n)
                row["growth"] = {"from_size": previous["size"], "measured_ratio": round(measured, 2),
                                 "predicted_ratio": round(predicted, 2)}
            previous = row
            rows.append(row)
    return {"suite": suite, "seed": seed, "pattern": pattern if suite == "sorting" else None,
            "density": density if graph_suite else None, "repeats": repeats, "sizes": sizes,
            "deterministic_inputs": True, "truncated": truncated,
            "elapsed_seconds": round(time.perf_counter() - t_start, 2), "rows": rows,
            "notes": ["Inputs are generated from a fixed linear-congruential sequence, so every run on every machine "
                      "uses identical data. Timings vary with hardware and load.",
                      "'predicted_ratio' is the time growth the stated complexity implies between consecutive "
                      "sizes; 'measured_ratio' is the observed median-time growth. Small inputs are dominated by "
                      "constant overhead, so ratios converge only for larger n.",
                      "peak_memory_kb is the tracemalloc peak of one extra run (Python-level allocations only)."]}
