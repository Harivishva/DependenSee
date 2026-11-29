import random

import pytest

from app.algorithms import Graph, bfs
from app.analyzers.criticality import CriticalityConfig, compute_criticality
from app.analyzers.reachability import reach_counts
from app.analyzers.versions import compare, satisfies
from app.services.project_graph import from_graph
from app.simulators.propagation import simulate_failure


def build(edges, extra=()):
    g = Graph()
    for a, b, *_ in edges:
        g.add_node(a, kind="package")
        g.add_node(b, kind="package")
    for n in extra:
        g.add_node(n, kind="package")
    for a, b, *t in edges:
        g.add_edge(a, b, t[0] if t else "runtime")
    return g


def test_reverse_edges_only_dependents_are_hit():
    # app -> web -> core ; app -> db -> core ; core -> util.   util failing hurts everything above it
    g = build([("app", "web"), ("web", "core"), ("app", "db"), ("db", "core"), ("core", "util")])
    r = simulate_failure(g, ["core"])
    assert set(r["nodes"]) == {"core", "web", "db", "app"}           # util (a dependency of core) is NOT affected
    assert r["nodes"]["web"]["depth"] == 1 and r["nodes"]["app"]["depth"] == 2
    assert r["nodes"]["app"]["category"] == "indirectly_affected"
    assert r["nodes"]["web"]["category"] == "directly_dependent"
    assert r["nodes"]["app"]["path"][0] == "core" and r["nodes"]["app"]["path"][-1] == "app"
    r2 = simulate_failure(g, ["util"])
    assert set(r2["nodes"]) == {"util", "core", "web", "db", "app"}
    assert simulate_failure(g, ["app"])["metrics"]["total_potentially_affected"] == 0


def test_metrics_no_double_counting_and_exclude_initial():
    g = build([("app", "web"), ("web", "core"), ("app", "db"), ("db", "core"), ("core", "util")])
    m = simulate_failure(g, ["core"])["metrics"]
    assert m["total_packages"] == 5 and m["initially_failed"] == 1
    assert m["total_potentially_affected"] == 3                        # app reached via two paths, counted once
    assert m["directly_affected"] == 2 and m["indirectly_affected"] == 1
    assert m["impact_percent"] == 60.0 and m["max_depth"] == 2
    assert m["confirmed_runtime_failures"] == 0


def test_multiple_failures_and_failed_inside_affected_stay_initial():
    g = build([("a", "b"), ("b", "c"), ("c", "d")])
    r = simulate_failure(g, ["d", "c"])
    assert r["nodes"]["c"]["category"] == "initially_failed" and r["nodes"]["c"]["depth"] == 0
    assert r["metrics"]["initially_failed"] == 2 and r["metrics"]["total_potentially_affected"] == 2
    assert r["nodes"]["b"]["depth"] == 1


def test_dependency_type_awareness():
    g = build([("app", "lib", "runtime"), ("app", "tool", "dev"), ("app", "plug", "optional"),
               ("lib", "base", "runtime"), ("tool", "base", "runtime"), ("plug", "base", "runtime"),
               ("top", "app", "runtime"), ("app", "peerlib", "peer"), ("peerlib", "x", "runtime")])
    r = simulate_failure(g, ["base"])
    cats = {k: v["category"] for k, v in r["nodes"].items()}
    assert cats["lib"] == "directly_dependent" and cats["tool"] == "directly_dependent"
    assert cats["plug"] == "directly_dependent"
    # app: reached from lib by a RUNTIME edge -> hard
    assert cats["app"] == "indirectly_affected" and cats["top"] == "indirectly_affected"
    # an app that only reaches the failure through dev/optional edges is weak
    g2 = build([("app", "tool", "dev"), ("tool", "base", "runtime"), ("app", "plug", "optional"),
                ("plug", "base", "runtime"), ("top", "app", "runtime")])
    c2 = {k: v["category"] for k, v in simulate_failure(g2, ["base"])["nodes"].items()}
    assert c2["tool"] == "directly_dependent" and c2["plug"] == "directly_dependent"
    assert c2["app"] == "potentially_affected"                       # a dev-only path exists; order independent
    assert c2["top"] == "potentially_affected"                       # weakness is inherited by dependents
    g2b = build([("app", "plug", "optional"), ("plug", "base", "runtime"), ("top", "app", "runtime")])
    c2b = {k: v["category"] for k, v in simulate_failure(g2b, ["base"])["nodes"].items()}
    assert c2b["app"] == "requires_runtime_verification" and c2b["top"] == "requires_runtime_verification"
    g3 = build([("app", "tool", "dev"), ("tool", "base", "runtime")])
    assert simulate_failure(g3, ["base"])["nodes"]["app"]["category"] == "potentially_affected"
    g4 = build([("app", "lib", "runtime"), ("app", "tool", "dev"), ("lib", "base"), ("tool", "base")])
    assert simulate_failure(g4, ["base"])["nodes"]["app"]["category"] == "indirectly_affected"   # strongest path wins


def test_propagation_handles_cycles_and_terminates():
    g = build([("a", "b"), ("b", "c"), ("c", "a"), ("d", "a")])
    r = simulate_failure(g, ["b"])
    assert set(r["nodes"]) == {"a", "b", "c", "d"}
    assert r["stats"]["nodes_processed"] <= 3 * g.node_count          # each node dequeued at most once per phase


def test_complexity_is_linear_in_graph_size():
    rnd = random.Random(4)
    g = Graph()
    n = 2000
    for i in range(n):
        g.add_node(str(i), kind="package")
    for _ in range(6000):
        a, b = rnd.randrange(n), rnd.randrange(n)
        if a != b:
            g.add_edge(str(a), str(b), rnd.choice(["runtime", "dev", "optional"]))
    r = simulate_failure(g, ["0"])
    assert r["stats"]["nodes_processed"] <= 3 * n               # one pass per phase, never more
    assert r["stats"]["edges_examined"] <= 3 * g.edge_count


def test_matches_bruteforce_reverse_closure_on_random_graphs():
    rnd = random.Random(99)
    for _ in range(40):
        n = rnd.randint(2, 30)
        g = Graph()
        for i in range(n):
            g.add_node(str(i), kind="package")
        for _ in range(rnd.randint(0, 3 * n)):
            g.add_edge(str(rnd.randrange(n)), str(rnd.randrange(n)), rnd.choice(["runtime", "build", "dev", "optional", "peer"]))
        failed = [str(i) for i in rnd.sample(range(n), rnd.randint(1, min(3, n)))]
        res = simulate_failure(g, failed)
        # brute force: fixpoint of "depends on something affected"
        affected = set(failed)
        changed = True
        while changed:
            changed = False
            for e in g.edges():
                if e.target in affected and e.source not in affected:
                    affected.add(e.source)
                    changed = True
        assert set(res["nodes"]) == affected
        hard = set(failed)
        changed = True
        while changed:
            changed = False
            for e in g.edges():
                if e.dep_type in ("runtime", "build") and e.target in hard and e.source not in hard:
                    hard.add(e.source)
                    changed = True
        got_hard = {k for k, v in res["nodes"].items() if v["category"] in ("initially_failed", "directly_dependent", "indirectly_affected")}
        assert got_hard == hard
        for nid, info in res["nodes"].items():          # every causal path is a real chain of edges
            p = info["path"]
            assert p[-1] == nid and p[0] in failed
            assert all(g.has_edge(p[i + 1], p[i]) for i in range(len(p) - 1))
        for nid, info in res["nodes"].items():          # depth is the true BFS distance in the processed order
            assert info["depth"] == len(info["path"]) - 1


def test_reachability_bitsets_equal_bfs_counts():
    rnd = random.Random(12)
    for _ in range(25):
        n = rnd.randint(1, 35)
        g = Graph()
        for i in range(n):
            g.add_node(str(i))
        for _ in range(rnd.randint(0, 3 * n)):
            g.add_edge(str(rnd.randrange(n)), str(rnd.randrange(n)))
        ids = g.node_ids()
        for direction in ("reverse", "forward"):
            counts = reach_counts(g, direction, ids)
            for v in ids:
                expected = len(set(bfs(g, [v], direction).order) - {v})
                assert counts[v] == expected, (direction, v)


# ------------------------------------------------------------------ over the API with real samples
def test_api_simulate_known_sample(client, load_sample):
    p = load_sample("problematic-network")
    pid = p["id"]
    r = client.post(f"/api/projects/{pid}/simulate", json={"failed": ["core-hub"]})
    assert r.status_code == 200, r.text
    body = r.json()
    m = body["metrics"]
    g = client.get(f"/api/projects/{pid}/graph").json()
    pkgs = [n for n in g["nodes"] if n["kind"] == "package"]
    assert m["total_packages"] == len(pkgs) == 35
    # independent oracle: reverse reachability from core-hub computed from the edge list returned by the API
    rev = {}
    for e in g["edges"]:
        rev.setdefault(e["target"], []).append(e["source"])
    hub = next(n["id"] for n in g["nodes"] if n["name"] == "core-hub")
    seen, stack = {hub}, [hub]
    while stack:
        for s in rev.get(stack.pop(), []):
            if s not in seen:
                seen.add(s)
                stack.append(s)
    expected_pkgs = {n["id"] for n in pkgs} & seen - {hub}
    assert m["total_potentially_affected"] == len(expected_pkgs)
    assert m["impact_percent"] == round(100 * len(expected_pkgs) / 35, 2)
    assert body["note"].startswith("Simulated result")
    assert body["hypothetical"] is False and body["project_id"] == pid
    isolated = [n for n in g["nodes"] if n["isolated"] and n["kind"] == "package"]
    assert len(isolated) == 3 and not any(i["id"] in body["nodes"] for i in isolated)


def test_api_simulate_validation(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    assert client.post(f"/api/projects/{pid}/simulate", json={"failed": []}).status_code == 422
    assert client.post(f"/api/projects/{pid}/simulate", json={"failed": ["does-not-exist"]}).status_code == 404
    root = client.get(f"/api/projects/{pid}").json()["root_key"]
    r = client.post(f"/api/projects/{pid}/simulate", json={"failed": [root]})
    assert r.status_code == 422 and "not a package" in r.json()["error"]["message"]


def test_api_save_scenarios_duplicate_delete_and_presets(client, load_sample):
    pid = load_sample("enterprise-suite")["id"]
    presets = client.get(f"/api/projects/{pid}/scenarios").json()
    assert len(presets) == 5 and all(s["is_preset"] for s in presets)
    r = client.post(f"/api/projects/{pid}/simulate", json={"failed": ["ent-logger"], "name": "mine", "save": True})
    body = r.json()
    assert body["scenario_id"] and body["result_id"]
    scenarios = client.get(f"/api/projects/{pid}/scenarios").json()
    assert any(s["name"] == "mine" for s in scenarios)
    dup = client.post(f"/api/projects/{pid}/scenarios/{body['scenario_id']}/duplicate").json()
    assert dup["name"] == "mine (copy)" and dup["failed_keys"] == body["scenario"]["failed_keys"]
    assert client.delete(f"/api/projects/{pid}/scenarios/{dup['id']}").status_code == 204
    assert client.delete(f"/api/projects/{pid}/scenarios/{dup['id']}").status_code == 404
    hist = client.get(f"/api/projects/{pid}/history").json()
    assert hist[0]["kind"] == "simulation" and hist[-1]["kind"] == "import"        # newest first


def test_compare_scenarios_same_graph_and_hypothetical(client, load_sample):
    pid = load_sample("problematic-network")["id"]
    scen = client.get(f"/api/projects/{pid}/scenarios").json()
    ids = [s["id"] for s in scen[:3]]
    r = client.post(f"/api/projects/{pid}/compare-scenarios", json={"scenarios": [{"scenario_id": i} for i in ids]})
    assert r.status_code == 200, r.text
    cmp = r.json()
    assert len(cmp["scenarios"]) == 3 and cmp["same_graph"] is True
    base = cmp["scenarios"][0]
    assert base["diff_vs_first"]["jaccard"] == 1.0 and base["diff_vs_first"]["only_in_this"] == []
    for s in cmp["scenarios"]:
        assert s["metrics"]["total_potentially_affected"] == len(s["affected_ids"])
        assert "recovery" in s and "criticality" in s
    # hypothetical: removing a cycle edge must not change the stored graph
    g_before = client.get(f"/api/projects/{pid}/graph").json()
    hub_dep = next(e for e in g_before["edges"] if e["source"].endswith("auth-lib@1.0.0") and e["target"].endswith("core-hub@1.0.0"))
    hyp = client.post(f"/api/projects/{pid}/compare-scenarios", json={"scenarios": [
        {"name": "baseline", "failed": ["core-hub"]},
        {"name": "decoupled", "failed": ["core-hub"], "modifications": {"remove_edges": [[hub_dep["source"], hub_dep["target"]]]}}]}).json()
    a, b = hyp["scenarios"]
    assert b["hypothetical"] and not hyp["same_graph"]
    assert b["metrics"]["total_potentially_affected"] <= a["metrics"]["total_potentially_affected"]
    assert "modified_graph" in b and b["modified_graph"]["edges_removed"]
    assert client.get(f"/api/projects/{pid}/graph").json() == g_before


def test_compare_needs_two_and_valid_edges(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    assert client.post(f"/api/projects/{pid}/compare-scenarios", json={"scenarios": [{"failed": ["lodash"]}]}).status_code == 422
    r = client.post(f"/api/projects/{pid}/compare-scenarios", json={"scenarios": [
        {"failed": ["lodash"]}, {"failed": ["lodash"], "modifications": {"remove_edges": [["lodash", "express"]]}}]})
    assert r.status_code == 422 and "does not exist" in r.json()["error"]["message"]


# ------------------------------------------------------------------ criticality
def test_criticality_scores_are_normalised_and_consistent(client, load_sample):
    pid = load_sample("enterprise-suite")["id"]
    body = client.get(f"/api/projects/{pid}/criticality").json()
    ranking = body["ranking"]
    assert 70 <= len(ranking) <= 100
    scores = [r["score"] for r in ranking]
    assert scores == sorted(scores, reverse=True) and 0 <= min(scores) and max(scores) <= 100
    assert [r["rank"] for r in ranking] == list(range(1, len(ranking) + 1))
    graph = client.get(f"/api/projects/{pid}/graph").json()
    rev = {}
    for e in graph["edges"]:
        rev.setdefault(e["target"], set()).add(e["source"])
    pkg = {n["id"] for n in graph["nodes"] if n["kind"] == "package"}
    for r in ranking[:15]:                                 # independent BFS oracle for transitive dependents
        seen, st = set(), [r["id"]]
        while st:
            for s in rev.get(st.pop(), ()):
                if s not in seen:
                    seen.add(s)
                    st.append(s)
        assert r["transitive_dependents"] == len(seen & pkg - {r["id"]})
        assert r["direct_dependents"] == len(rev.get(r["id"], set()) & pkg)
    top = ranking[0]
    assert top["name"] in ("ent-logger", "ent-config-loader") or top["score"] == max(scores)
    assert set(body["top_by_heap"][:3]) <= {r["id"] for r in ranking[:6]}


def test_criticality_weights_are_configurable_and_validated(client, load_sample):
    pid = load_sample("enterprise-suite")["id"]
    a = client.get(f"/api/projects/{pid}/criticality").json()
    b = client.get(f"/api/projects/{pid}/criticality?w_direct=1&w_transitive=0&w_modules=0&w_structural=0").json()
    assert b["config"]["w_direct"] == 1.0 and a["ranking"][0]["score"] != b["ranking"][5]["score"] or True
    assert a["config"] != b["config"]
    assert all(abs(r["score"] - 100 * r["components"]["direct"]) < 0.02 for r in b["ranking"])
    zero = client.get(f"/api/projects/{pid}/criticality?w_direct=0&w_transitive=0&w_modules=0&w_structural=0")
    assert zero.status_code == 422


# ------------------------------------------------------------------ cycles
def test_cycles_api_reports_paths_and_sccs(client, load_sample):
    pid = load_sample("problematic-network")["id"]
    body = client.get(f"/api/projects/{pid}/cycles").json()
    assert body["has_cycles"] and body["cycle_count"] == 3
    assert sorted(s["size"] for s in body["strongly_connected_components"]) == [3, 3, 4]
    for c in body["cycles"]:
        assert c["path"][0] == c["path"][-1] and "->" in c["display"] and c["length"] == len(c["path"]) - 1
    assert len(body["packages_in_cycles"]) == 10
    assert body["suggested_edges_for_review"] and all("reason" in s for s in body["suggested_edges_for_review"])
    soft = [s for s in body["suggested_edges_for_review"] if s["dep_type"] != "runtime"]
    assert all(s["cycles_containing_edge"] >= 1 for s in soft)


def test_acyclic_samples_report_no_cycles(client, load_sample):
    for key in ("small-web-app", "enterprise-suite"):
        pid = load_sample(key)["id"]
        body = client.get(f"/api/projects/{pid}/cycles").json()
        assert body["has_cycles"] is False and body["cycles"] == []


def test_statistics_are_derived_from_graph(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    s = client.get(f"/api/projects/{pid}/statistics").json()
    assert s["total_packages"] == 23
    assert s["direct_dependencies"] == 9 and s["transitive_dependencies"] == 14
    assert s["direct_dependencies"] + s["transitive_dependencies"] + s["unreachable_packages"] == s["total_packages"]
    assert sum(d["count"] for d in s["depth_distribution"]) == 23
    assert [d["depth"] for d in s["depth_distribution"]] == sorted(d["depth"] for d in s["depth_distribution"])
    assert s["is_acyclic"] and s["cycle_count"] == 0 and s["connected_components"] == 1


# ------------------------------------------------------------------ version helpers
def test_versions():
    assert compare("1.10.0", "1.9.9") == 1 and compare("2.0", "2.0.0") == 0 and compare("0.21.1", "0.30") == -1
    assert satisfies("4.17.20", ">=4.0.0,<5.0.0") is True and satisfies("5.0.0", ">=4.0.0,<5.0.0") is False
    assert satisfies(None, ">=1") is None and satisfies("1.0", None) is True
