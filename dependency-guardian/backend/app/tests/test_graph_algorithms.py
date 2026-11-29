import random

import pytest

from app.algorithms import (Graph, articulation_points, bfs, cyclic_components, detect_cycles, dfs,
                            dfs_recursive, dijkstra, enumerate_simple_cycles, kosaraju_scc, kruskal_mst,
                            prim_mst, reachable, shortest_hop_path, strongly_connected_components,
                            topological_sort, topological_sort_dfs)


def make(edges, extra_nodes=()):
    g = Graph()
    for a, b in edges:
        g.add_node(a)
        g.add_node(b)
    for n in extra_nodes:
        g.add_node(n)
    for a, b in edges:
        g.add_edge(a, b)
    return g


# ---------------------------------------------------------------- graph
def test_forward_and_reverse_adjacency_are_consistent():
    g = make([("app", "web"), ("app", "db"), ("web", "core"), ("db", "core")])
    assert sorted(g.dependencies("app")) == ["db", "web"]
    assert sorted(g.dependents("core")) == ["db", "web"]      # A -> B: core's dependents are web & db
    assert g.dependents("app") == [] and g.dependencies("core") == []
    assert g.node_count == 4 and g.edge_count == 4
    for e in g.edges():                                         # every edge is in both lists
        assert e in g.get_node(e.source).out_edges and e in g.get_node(e.target).in_edges


def test_graph_mutation():
    g = make([("a", "b"), ("b", "c"), ("a", "c")])
    assert g.has_edge("a", "b")
    assert g.add_edge("a", "b") is g.get_edge("a", "b") and g.edge_count == 3    # no parallel edges
    assert g.remove_edge("a", "b") and not g.has_edge("a", "b") and g.edge_count == 2
    assert g.dependents("b") == []
    assert g.remove_node("c")
    assert g.edge_count == 0 and not g.has_node("c") and g.dependencies("b") == []
    assert not g.remove_node("zzz")
    with pytest.raises(KeyError):
        g.add_edge("a", "missing")


def test_graph_stats_and_copy_do_not_alias():
    g = make([("a", "b")], extra_nodes=["lonely"])
    assert g.isolated_nodes() == ["lonely"]
    assert g.roots() == ["a", "lonely"] and g.leaves() == ["b", "lonely"]
    assert g.density() == pytest.approx(1 / 6)
    c = g.copy()
    c.remove_node("a")
    assert g.has_node("a") and g.edge_count == 1
    c2 = g.copy(skip_edges=[("a", "b")])
    assert c2.edge_count == 0 and g.edge_count == 1


# ---------------------------------------------------------------- traversals
def test_bfs_depth_and_reverse_direction():
    g = make([("app", "web"), ("web", "core"), ("app", "core"), ("core", "leaf")])
    fwd = bfs(g, ["app"])
    assert fwd.depth == {"app": 0, "web": 1, "core": 1, "leaf": 2}
    rev = bfs(g, ["leaf"], "reverse")
    assert rev.depth == {"leaf": 0, "core": 1, "web": 2, "app": 2}
    assert rev.stats.nodes_processed == 4
    assert rev.stats.edges_examined == sum(g.in_degree(n) for n in rev.order)


def test_dfs_iterative_matches_recursive_orders():
    rnd = random.Random(3)
    g = Graph()
    for i in range(80):
        g.add_node(f"n{i}")
    for _ in range(200):
        a, b = rnd.randrange(80), rnd.randrange(80)
        if a != b:
            g.add_edge(f"n{a}", f"n{b}")
    it, rec = dfs(g), dfs_recursive(g)
    assert it.preorder == rec.preorder
    assert it.postorder == rec.postorder
    assert it.stats.nodes_processed == rec.stats.nodes_processed == 80


def test_dfs_handles_very_deep_graph_without_recursion_error():
    g = Graph()
    n = 6000
    for i in range(n):
        g.add_node(str(i))
    for i in range(n - 1):
        g.add_edge(str(i), str(i + 1))
    assert len(dfs(g, ["0"]).preorder) == n
    assert detect_cycles(g).cycles == []
    assert len(strongly_connected_components(g)) == n


def test_shortest_hop_path_and_reachable():
    g = make([("a", "b"), ("b", "c"), ("a", "c"), ("c", "d")])
    assert shortest_hop_path(g, "a", "d") == ["a", "c", "d"]
    assert shortest_hop_path(g, "d", "a") is None
    assert shortest_hop_path(g, "d", "a", "reverse") == ["d", "c", "a"]
    assert reachable(g, "b") == ["c", "d"]


# ---------------------------------------------------------------- cycles / SCC
def test_detects_simple_cycle_with_path():
    g = make([("A", "B"), ("B", "C"), ("C", "A"), ("C", "D")])
    rep = detect_cycles(g)
    assert rep.cycles == [["A", "B", "C", "A"]]
    assert rep.back_edges == [("C", "A")]
    assert cyclic_components(g) == [["A", "B", "C"]]


def test_dag_has_no_cycles_and_self_loop_is_a_cycle():
    assert not detect_cycles(make([("a", "b"), ("a", "c"), ("b", "c")])).has_cycle
    g = make([("a", "a"), ("a", "b")])
    assert detect_cycles(g).cycles == [["a", "a"]]
    assert cyclic_components(g) == [["a"]]


def test_multiple_cycles_and_enumeration():
    g = make([("A", "B"), ("B", "A"), ("B", "C"), ("C", "D"), ("D", "B"), ("X", "Y"), ("Y", "X")])
    comps = sorted(sorted(c) for c in cyclic_components(g))
    assert comps == [["A", "B", "C", "D"], ["X", "Y"]]
    cycles, truncated = enumerate_simple_cycles(g)
    normalized = sorted(tuple(c[:-1]) for c in cycles)
    assert not truncated and len(cycles) == 3
    assert ("X", "Y") in normalized and ("A", "B") in normalized
    assert all(c[0] == c[-1] for c in cycles)
    for c in cycles:                                   # every reported path is a real path
        assert all(g.has_edge(c[i], c[i + 1]) for i in range(len(c) - 1))


def test_enumeration_is_capped():
    g = Graph()
    for i in range(7):
        g.add_node(str(i))
    for i in range(7):
        for j in range(7):
            if i != j:
                g.add_edge(str(i), str(j))
    cycles, truncated = enumerate_simple_cycles(g, max_cycles=25)
    assert truncated and len(cycles) == 25


def test_tarjan_matches_kosaraju_on_random_graphs():
    rnd = random.Random(11)
    for trial in range(25):
        n = rnd.randint(1, 40)
        g = Graph()
        for i in range(n):
            g.add_node(str(i))
        for _ in range(rnd.randint(0, 3 * n)):
            g.add_edge(str(rnd.randrange(n)), str(rnd.randrange(n)))
        t = sorted(sorted(c) for c in strongly_connected_components(g))
        k = sorted(sorted(c) for c in kosaraju_scc(g))
        assert t == k
        assert sum(len(c) for c in t) == n


def test_scc_partition_known_graph():
    g = make([("1", "2"), ("2", "3"), ("3", "1"), ("3", "4"), ("4", "5"), ("5", "4"), ("6", "5")])
    comps = sorted(sorted(c) for c in strongly_connected_components(g))
    assert comps == [["1", "2", "3"], ["4", "5"], ["6"]]


# ---------------------------------------------------------------- topo / dijkstra / mst / AP
def test_topological_sort_orders_dependents_first():
    g = make([("app", "web"), ("app", "db"), ("web", "core"), ("db", "core"), ("core", "util")])
    for fn in (topological_sort, topological_sort_dfs):
        r = fn(g)
        assert r.ok and len(r.order) == 5
        pos = {n: i for i, n in enumerate(r.order)}
        assert all(pos[e.source] < pos[e.target] for e in g.edges())


def test_topological_sort_reports_cycle_remainder():
    g = make([("a", "b"), ("b", "c"), ("c", "b"), ("c", "d")])
    r = topological_sort(g)
    assert not r.ok and sorted(r.remaining) == ["b", "c", "d"] and r.order == ["a"]


def test_dijkstra_weighted_shortest_path():
    g = Graph()
    for n in "abcde":
        g.add_node(n)
    g.add_edge("a", "b", weight=4)
    g.add_edge("a", "c", weight=1)
    g.add_edge("c", "b", weight=2)
    g.add_edge("b", "d", weight=1)
    r = dijkstra(g, "a")
    assert r.dist == {"a": 0, "c": 1, "b": 3, "d": 4}
    assert r.path_to("d") == ["a", "c", "b", "d"] and r.path_to("e") is None
    rr = dijkstra(g, "d", direction="reverse")
    assert rr.dist["a"] == 4


def test_dijkstra_rejects_negative_weights():
    g = make([("a", "b")])
    g.get_edge("a", "b").weight = -1
    with pytest.raises(ValueError):
        dijkstra(g, "a")


def test_mst_kruskal_and_prim_agree_on_weight():
    rnd = random.Random(5)
    g = Graph()
    for i in range(30):
        g.add_node(str(i))
    for i in range(1, 30):                      # connected backbone
        g.add_edge(str(rnd.randrange(i)), str(i), weight=rnd.randint(1, 20))
    for _ in range(60):
        a, b = rnd.randrange(30), rnd.randrange(30)
        if a != b:
            g.add_edge(str(a), str(b), weight=rnd.randint(1, 20))
    k, kc = kruskal_mst(g)
    p, pc = prim_mst(g)
    assert kc == pc == 1 and len(k) == len(p) == 29
    assert sum(w for *_, w in k) == sum(w for *_, w in p)


def test_mst_forest_counts_components():
    g = make([("a", "b"), ("c", "d")], extra_nodes=["z"])
    k, comps = kruskal_mst(g)
    assert comps == 3 and len(k) == 2
    assert prim_mst(g)[1] == 3


def test_articulation_points():
    # a - b - c, with c - d - e and c - e cycle: b and c are cut vertices
    g = make([("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("c", "e")])
    assert articulation_points(g) == ["b", "c"]
    assert articulation_points(make([("a", "b"), ("b", "c"), ("c", "a")])) == []
    assert articulation_points(g, exclude={"b"}) == []        # c-d-e is a triangle once b is ignored
    assert articulation_points(g, exclude={"e"}) == ["b", "c"]


def test_articulation_points_match_bruteforce():
    rnd = random.Random(21)
    for _ in range(15):
        n = rnd.randint(3, 14)
        g = Graph()
        for i in range(n):
            g.add_node(str(i))
        for _ in range(rnd.randint(n - 1, 2 * n)):
            a, b = rnd.randrange(n), rnd.randrange(n)
            if a != b:
                g.add_edge(str(a), str(b))
        base = kruskal_mst(g)[1]
        brute = []
        for v in g.node_ids():
            h = g.copy()
            h.remove_node(v)
            # removing a non-isolated vertex raises the component count iff it is a cut vertex
            deg = len(set(g.undirected_neighbors(v)) - {v})
            if deg and kruskal_mst(h)[1] > base:
                brute.append(v)
        assert sorted(articulation_points(g)) == sorted(brute)
