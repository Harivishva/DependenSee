"""Scale checks: a 1,000-package graph must import, analyse and simulate in interactive time."""
import json
import time

import pytest

from app.services.benchmarks import LCG


def big_graph(n=1000, avg_deps=3, back_edges=15, seed=7):
    rnd = LCG(seed)
    pkgs = [{"id": "app:big", "name": "big", "version": "1.0.0", "ecosystem": "npm", "kind": "application"}]
    pkgs += [{"id": f"npm:p{i}@1.0.{i % 9}", "name": f"p{i}", "version": f"1.0.{i % 9}", "ecosystem": "npm"} for i in range(n)]
    ids = [p["id"] for p in pkgs[1:]]
    types = ["runtime"] * 6 + ["dev", "optional", "peer", "build"]
    seen, edges = set(), []

    def add(a, b):
        if a != b and (a, b) not in seen:
            seen.add((a, b))
            edges.append({"from": a, "to": b, "type": types[rnd.next(len(types))]})

    for i in range(0, 25):
        edges.append({"from": "app:big", "to": ids[i], "type": "runtime"})
        seen.add(("app:big", ids[i]))
    for i in range(n):
        for _ in range(1 + rnd.next(avg_deps * 2 - 1)):
            j = i + 1 + rnd.next(max(1, min(80, n - i - 1))) if i < n - 1 else i
            if j < n:
                add(ids[i], ids[j])
    for _ in range(back_edges):                       # sprinkle cycles
        a = rnd.next(n)
        add(ids[min(n - 1, a + 1 + rnd.next(20))], ids[a])
    return {"format": "dependensee-graph/1", "name": "big", "synthetic": True, "root": "app:big", "packages": pkgs, "edges": edges}


@pytest.fixture()
def big_project(client):
    data = json.dumps(big_graph()).encode()
    r = client.post("/api/projects/upload", files=[("files", ("big.dg-graph.json", data, "application/json"))], data={"name": "Big"})
    assert r.status_code == 201, r.text
    return r.json()


def timed(client, method, url, **kw):
    t = time.perf_counter()
    r = getattr(client, method)(url, **kw)
    assert r.status_code == 200, r.text
    return time.perf_counter() - t, r.json()


def test_thousand_node_graph_is_interactive(client, big_project):
    pid = big_project["id"]
    assert big_project["package_count"] == 1000
    t_graph, graph = timed(client, "get", f"/api/projects/{pid}/graph")          # first call builds + analyses everything
    assert len(graph["nodes"]) == 1001
    t_stats, stats = timed(client, "get", f"/api/projects/{pid}/statistics")
    t_crit, crit = timed(client, "get", f"/api/projects/{pid}/criticality")
    t_cyc, cyc = timed(client, "get", f"/api/projects/{pid}/cycles")
    t_sim, sim = timed(client, "post", f"/api/projects/{pid}/simulate", json={"failed": [crit["ranking"][0]["id"]]})
    t_sim2, _ = timed(client, "post", f"/api/projects/{pid}/simulate", json={"failed": [crit["ranking"][5]["id"], crit["ranking"][9]["id"]]})
    print(f"\n1000-node timings (s): graph(first)={t_graph:.2f} stats={t_stats:.3f} criticality={t_crit:.3f} "
          f"cycles={t_cyc:.3f} simulate={t_sim:.3f}/{t_sim2:.3f}; edges={len(graph['edges'])}")
    assert t_graph < 12 and t_crit < 3 and t_cyc < 3 and t_stats < 3
    assert t_sim < 2 and t_sim2 < 2
    assert stats["total_packages"] == 1000 and cyc["has_cycles"]
    assert sim["stats"]["nodes_processed"] <= 3 * 1001
    assert sim["metrics"]["total_potentially_affected"] == len([1 for n in sim["nodes"].values() if n["kind"] == "package"]) - 1


def test_repeated_calls_reuse_the_cached_graph(client, big_project):
    pid = big_project["id"]
    timed(client, "get", f"/api/projects/{pid}/criticality")
    t, _ = timed(client, "get", f"/api/projects/{pid}/criticality")
    assert t < 0.5                                                           # served from the analysis cache


def test_rate_limiter_returns_429(monkeypatch):
    from fastapi.testclient import TestClient

    from app.core.config import get_settings
    from app.database import session as dbsession
    from app.main import create_app

    dbsession.configure("sqlite://")
    dbsession.init_db()
    monkeypatch.setattr(get_settings(), "rate_limit_per_minute", 5)
    with TestClient(create_app()) as c:
        codes = [c.get("/api/health").status_code for _ in range(8)]
    assert codes[:5] == [200] * 5 and 429 in codes[5:]
