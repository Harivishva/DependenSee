import json

import httpx
import pytest

from app.services import benchmarks, samples
from app.services.project_graph import get_project_graph
from app.services.vulnerabilities import (OsvClient, cvss3_score, parse_vuln, scan_project, severity_from_score,
                                          vulnerability_report)

VULN = {
    "id": "GHSA-35jh-r3h4-6jhm", "aliases": ["CVE-2021-23337"], "summary": "Command injection in lodash",
    "details": "lodash template ...", "published": "2021-05-06T16:05:51Z",
    "severity": [{"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H"}],
    "database_specific": {"severity": "HIGH"},
    "references": [{"type": "ADVISORY", "url": "https://example.com/adv"}],
    "affected": [{"package": {"name": "lodash", "ecosystem": "npm"},
                  "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}, {"fixed": "4.17.21"}]}]}]}


def osv_transport(batch_hits, vulns=None, fail=None, calls=None):
    """batch_hits: {(name, version): [ids]}; fail: ('timeout'|429|500)."""
    vulns = vulns or {}

    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append((request.method, request.url.path, request.content.decode() if request.content else ""))
        if fail == "timeout":
            raise httpx.ReadTimeout("slow", request=request)
        if fail == "network":
            raise httpx.ConnectError("down", request=request)
        if isinstance(fail, int):
            return httpx.Response(fail, headers={"Retry-After": "0"})
        if request.url.path == "/v1/querybatch":
            qs = json.loads(request.content)["queries"]
            return httpx.Response(200, json={"results": [
                {"vulns": [{"id": i, "modified": "2024-01-01T00:00:00Z"} for i in batch_hits.get((q["package"]["name"], q["version"]), [])]}
                for q in qs]})
        vid = request.url.path.rsplit("/", 1)[-1]
        if vid in vulns:
            return httpx.Response(200, json=vulns[vid])
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.fixture()
def web(db):
    project = samples.load_sample(db, "small-web-app")
    return get_project_graph(db, project.id)


def test_cvss_calculator_matches_known_scores():
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H") == 9.8
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:H/UI:N/S:U/C:H/I:H/A:H") == 7.2
    assert cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N") == 6.1
    assert cvss3_score("CVSS:3.1/AV:L/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N") == 0.0
    assert cvss3_score("garbage") is None and cvss3_score("CVSS:4.0/AV:N") is None
    assert [severity_from_score(s) for s in (9.8, 7.2, 5.0, 2.0, None)] == ["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]


def test_parse_vuln_extracts_fix_and_severity():
    p = parse_vuln(VULN, "lodash", "npm")
    assert p["severity"] == "HIGH" and p["cvss_score"] == 7.2 and p["fixed_versions"] == ["4.17.21"]
    assert p["references"] == ["https://example.com/adv"] and "CVE-2021-23337" in p["aliases"]
    none = parse_vuln({"id": "X-1"}, "lodash", "npm")
    assert none["severity"] == "UNKNOWN" and none["fixed_versions"] == []


def test_scan_stores_findings_and_traces_exposure(db, web):
    calls = []
    client = OsvClient(transport=osv_transport({("lodash", "4.17.20"): ["GHSA-35jh-r3h4-6jhm"]},
                                               {"GHSA-35jh-r3h4-6jhm": VULN}, calls=calls))
    rep = scan_project(db, web, client=client)
    assert rep["status"] == "complete" and rep["finding_count"] == 1 and rep["source"] == "OSV.dev"
    f = rep["findings"][0]
    assert f["package"] == "lodash" and f["severity"] == "HIGH" and f["fixed_versions"] == ["4.17.21"]
    assert f["direct_dependency"] is True and f["introduced_via"][-1] == "lodash"
    assert f["dependents_exposed"] >= 3 and "4.17.21" in f["recommendation"]
    assert rep["scanned_at"] and rep["packages_scanned"] == 23 and rep["packages_skipped"] == 0
    # only coordinates were sent
    batch = json.loads(calls[0][2])
    assert set(batch["queries"][0].keys()) == {"package", "version"}
    assert set(batch["queries"][0]["package"].keys()) == {"name", "ecosystem"}
    assert all("path" not in c[2] and "Users" not in c[2] for c in calls)
    # second call uses the cache
    cached = scan_project(db, web, client=OsvClient(transport=osv_transport({}, fail="timeout")))
    assert cached["status"] == "cached" and cached["finding_count"] == 1


@pytest.mark.parametrize("fail,kind", [("timeout", "timeout"), ("network", "network"), (429, "rate_limited"), (500, "http_error")])
def test_failed_scan_is_never_reported_as_safe(db, web, fail, kind):
    rep = scan_project(db, web, client=OsvClient(transport=osv_transport({}, fail=fail)))
    assert rep["status"] == "error_no_cache" and rep["error"] == kind
    assert rep["finding_count"] == 0 and rep["scanned_at"] is None
    assert "NOT evidence" in rep["message"] and "not proven safe" in rep["disclaimer"]


def test_error_after_a_good_scan_falls_back_to_stale_results(db, web):
    scan_project(db, web, client=OsvClient(transport=osv_transport({("lodash", "4.17.20"): ["GHSA-35jh-r3h4-6jhm"]},
                                                                   {"GHSA-35jh-r3h4-6jhm": VULN})))
    rep = scan_project(db, web, force=True, client=OsvClient(transport=osv_transport({}, fail="timeout")))
    assert rep["status"] == "error_stale_cache" and rep["finding_count"] == 1 and "outdated" in rep["message"]


def test_offline_mode(db, web):
    rep = scan_project(db, web, offline=True)
    assert rep["status"] == "offline_no_cache" and rep["finding_count"] == 0 and "NOT evidence" in rep["message"]
    scan_project(db, web, client=OsvClient(transport=osv_transport({("lodash", "4.17.20"): ["GHSA-35jh-r3h4-6jhm"]},
                                                                   {"GHSA-35jh-r3h4-6jhm": VULN})))
    off = scan_project(db, web, offline=True)
    assert off["status"] == "offline_cached" and off["finding_count"] == 1


def test_partial_scan_when_advisory_details_fail(db, web):
    rep = scan_project(db, web, client=OsvClient(transport=osv_transport({("lodash", "4.17.20"): ["GHSA-missing"]}, {})))
    assert rep["status"] == "partial" and rep["finding_count"] == 1 and rep["failures"]
    assert rep["findings"][0]["severity"] == "UNKNOWN"


def test_synthetic_projects_are_never_scanned(db):
    project = samples.load_sample(db, "enterprise-suite")
    pg = get_project_graph(db, project.id)
    calls = []
    rep = scan_project(db, pg, client=OsvClient(transport=osv_transport({}, calls=calls)))
    assert rep["status"] == "not_scanned_synthetic" and calls == [] and rep["finding_count"] == 0


def test_unresolved_versions_are_skipped_and_reported(db):
    from app.parsers.ingest import ingest_files
    from app.services.project_graph import save_parsed_project
    parsed = ingest_files([("package.json", b'{"name":"d","dependencies":{"lodash":"^4.0.0"}}')], "d")
    project = save_parsed_project(db, parsed, name="d", source_type="upload")
    pg = get_project_graph(db, project.id)
    calls = []
    rep = scan_project(db, pg, client=OsvClient(transport=osv_transport({}, calls=calls)))
    assert rep["packages_scanned"] == 0 and rep["skipped_reasons"]["version_unresolved"] == 1
    assert calls == []                                   # nothing to send => nothing sent


# ------------------------------------------------------------------ recovery
def test_recovery_is_evidence_based(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    r = client.get(f"/api/projects/{pid}/recovery", params={"failed": ["lodash"]}).json()["results"][0]
    names = {c["name"]: c for c in r["candidates"]}
    assert names["lodash-es"]["label"] == "verified_compatible" and names["lodash-es"]["evidence"]
    assert names["ramda"]["label"] == "potential_alternative" and names["ramda"]["verified_mapping"] is False
    assert r["best"]["name"] in ("lodash-es", "es-toolkit") and r["verified_count"] >= 2
    assert r["candidates"][0]["label"] == "verified_compatible"               # ranked first
    assert any("Update direct dependents" in s["title"] for s in r["plan"])
    assert "never edits" in r["plan"][-1]["detail"]
    for c in r["candidates"]:
        assert c["migration_complexity"]["level"] in ("low", "medium", "high") and c["migration_complexity"]["rules_applied"]


def test_recovery_says_so_when_nothing_is_known(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    r = client.get(f"/api/projects/{pid}/recovery", params={"failed": ["debug"]}).json()["results"][0]
    assert r["candidates"] == [] and r["best"] is None and r["verified_count"] == 0
    assert "No curated alternatives" in r["message"]
    r2 = client.get(f"/api/projects/{pid}/recovery", params={"failed": ["follow-redirects"]}).json()["results"][0]
    assert r2["candidates"] == []
    assert client.get(f"/api/projects/{pid}/recovery", params={"failed": ["unknown-pkg"]}).status_code == 404


def test_recovery_never_matches_by_name_similarity(client, load_sample):
    pid = load_sample("enterprise-suite")["id"]
    r = client.get(f"/api/projects/{pid}/recovery", params={"failed": ["ent-http-client"]}).json()["results"][0]
    assert r["candidates"] == [] and r["best"] is None


def test_recovery_project_wide_default_lists_covered_packages(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    body = client.get(f"/api/projects/{pid}/recovery").json()
    names = [r["name"] for r in body["results"]]
    assert "lodash" in names and "express" in names and "debug" not in names
    assert "have curated alternatives" in body["coverage_note"]


def test_recovery_version_check_and_unknown_version(db):
    from app.analyzers.recovery import recovery_for
    from app.parsers.ingest import ingest_files
    from app.services.project_graph import save_parsed_project
    # declared-only (no lockfile) => lodash version unknown => verified mappings degrade to compatibility_unknown
    parsed = ingest_files([("package.json", b'{"name":"d","dependencies":{"lodash":"^4.0.0","moment":"2.29.4"}}')], "d")
    pg = get_project_graph(db, save_parsed_project(db, parsed, name="d", source_type="upload").id)
    r = recovery_for(pg, "lodash")
    assert {c["label"] for c in r["candidates"] if c["verified_mapping"]} == {"compatibility_unknown"}
    assert r["best"] is None and r["verified_count"] == 0
    m_ = recovery_for(pg, "moment")                                                    # exact pin 2.29.4 in range
    assert next(c for c in m_["candidates"] if c["name"] == "dayjs")["label"] == "verified_compatible"


# ------------------------------------------------------------------ reports
def test_report_json_uses_real_results(client, load_sample):
    pid = load_sample("problematic-network")["id"]
    client.post(f"/api/projects/{pid}/simulate", json={"failed": ["core-hub"], "name": "hub", "save": True})
    r = client.post(f"/api/projects/{pid}/reports", json={"format": "json"})
    assert r.status_code == 201
    rid = r.json()["id"]
    dl = client.get(f"/api/projects/{pid}/reports/{rid}/download")
    assert dl.headers["content-type"] == "application/json" and "attachment" in dl.headers["content-disposition"]
    data = dl.json()
    assert data["cycle_detection"]["cycle_count"] == 3
    assert data["dependency_summary"]["total_packages"] == 35
    assert data["project"]["synthetic_data"] is True
    assert data["simulation_results"][0]["scenario"] == "hub"
    assert data["simulation_results"][0]["metrics"]["total_potentially_affected"] > 0
    assert data["vulnerabilities"]["status"] == "stored" and data["vulnerabilities"]["finding_count"] == 0
    assert len(data["limitations_and_assumptions"]) >= 5 and data["complexity_analysis"]
    assert data["critical_packages"]["top"][0]["rank"] == 1
    listing = client.get(f"/api/projects/{pid}/reports").json()
    assert listing[0]["id"] == rid and listing[0]["size"] > 1000


def test_report_pdf_is_valid(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    rid = client.post(f"/api/projects/{pid}/reports", json={"format": "pdf"}).json()["id"]
    dl = client.get(f"/api/projects/{pid}/reports/{rid}/download")
    assert dl.headers["content-type"] == "application/pdf"
    assert dl.content.startswith(b"%PDF") and dl.content.rstrip().endswith(b"%%EOF") and len(dl.content) > 4000
    assert client.get(f"/api/projects/{pid}/reports/9999/download").status_code == 404
    assert client.post(f"/api/projects/{pid}/reports", json={"format": "docx"}).status_code == 422


def test_report_with_no_simulations_says_so(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    data = client.get(f"/api/projects/{pid}/reports/preview").json()
    assert data["simulation_results"] == "No simulations have been saved for this project."
    assert "No scan has been run" in data["vulnerabilities"]["message"]


# ------------------------------------------------------------------ overview + search + package inspector
def test_overview_values_come_from_backend(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    client.post(f"/api/projects/{pid}/simulate", json={"failed": ["lodash"], "save": True})
    o = client.get(f"/api/projects/{pid}/overview").json()
    assert o["statistics"]["total_packages"] == 23
    assert len(o["simulations"]) == 1 and o["last_simulation_affected"] == o["simulations"][0]["affected"]
    assert o["vulnerabilities"]["status"] == "stored" and o["vulnerabilities"]["finding_count"] == 0


def test_search_and_package_inspector(client, load_sample):
    pid = load_sample("small-web-app")["id"]
    hits = client.get(f"/api/projects/{pid}/search", params={"q": "LOD"}).json()
    assert [h["name"] for h in hits] == ["lodash"]
    # prefix matches (binary search) rank before substring matches; no duplicates; limit respected
    names = [h["name"] for h in client.get(f"/api/projects/{pid}/search", params={"q": "jest"}).json()]
    assert names[:2] == ["jest", "jest-cli"] and len(names) == len(set(names))
    m_hits = [h["name"] for h in client.get(f"/api/projects/{pid}/search", params={"q": "m"}).json()]
    assert m_hits[:3] == ["minimist", "morgan", "ms"] or all(n.startswith("m") for n in m_hits[:3])
    assert m_hits.index("ms") < m_hits.index("jest-cli") if "jest-cli" in m_hits else True   # prefix hits first
    assert "debug" in [h["name"] for h in client.get(f"/api/projects/{pid}/search", params={"q": "bug"}).json()]
    assert len(client.get(f"/api/projects/{pid}/search", params={"q": "e", "limit": 3}).json()) == 3
    assert client.get(f"/api/projects/{pid}/search", params={"q": "zzzzz"}).json() == []
    info = client.get(f"/api/projects/{pid}/package", params={"ref": "lodash"}).json()
    assert info["name"] == "lodash" and info["depth"] == 1
    assert {d["name"] for d in info["direct_dependents"]} >= {"express", "jest-cli", "eslint"}
    assert info["transitive_dependents_count"] == 4 and info["criticality"]["rank"] >= 1   # express, jest-cli, jest, eslint
    assert info["shortest_path_from_root"][-1] == info["id"] and len(info["shortest_path_from_root"]) == 2
    paths = client.get(f"/api/projects/{pid}/paths", params={"target": "ms@2.0.0"}).json()
    assert paths["reachable"] and paths["shortest_hop_path"][-1].endswith("ms@2.0.0")


# ------------------------------------------------------------------ algorithm laboratory
def test_benchmark_catalog_and_run(client):
    cat = client.get("/api/algorithms/benchmarks").json()
    assert {s["id"] for s in cat["suites"]} == {"traversal", "cycles", "propagation", "sorting", "hashtable", "searching"}
    r = client.post("/api/algorithms/benchmarks/run", json={"suite": "sorting", "sizes": [200, 400, 800], "repeats": 3,
                                                           "pattern": "random", "algorithms": ["merge", "quick", "heap", "insertion"]})
    assert r.status_code == 200, r.text
    body = r.json()
    rows = [x for x in body["rows"] if not x.get("skipped")]
    assert len(rows) == 12 and body["deterministic_inputs"] is True
    ins = {x["size"]: x for x in rows if x["algorithm"] == "insertion"}
    mrg = {x["size"]: x for x in rows if x["algorithm"] == "merge"}
    assert ins[800]["operations"]["comparisons"] > 10 * mrg[800]["operations"]["comparisons"] / 4     # O(n^2) vs O(n log n)
    for x in rows:
        assert x["min_ms"] <= x["median_ms"] <= x["max_ms"] and x["runs"] == 3 and x["peak_memory_kb"] is not None
        assert x["time_complexity"] and x["space_complexity"]
    assert any("growth" in x for x in rows)


def test_benchmark_inputs_are_deterministic_and_counts_exact():
    a = benchmarks.make_graph(300, 3, 7, 0.1)
    b = benchmarks.make_graph(300, 3, 7, 0.1)
    assert [(e.source, e.target) for e in a.edges()] == [(e.source, e.target) for e in b.edges()]
    assert benchmarks.make_array(50, "random", 3) == benchmarks.make_array(50, "random", 3)
    r1 = benchmarks.run_benchmarks("traversal", ["bfs", "dfs_iterative"], [500], repeats=2, density=2.5, seed=5)
    r2 = benchmarks.run_benchmarks("traversal", ["bfs", "dfs_iterative"], [500], repeats=2, density=2.5, seed=5)
    assert [x["operations"] for x in r1["rows"]] == [x["operations"] for x in r2["rows"]]
    g = benchmarks.make_graph(500, 2.5, 5)
    bfs_row = r1["rows"][0]
    assert bfs_row["nodes"] == 500 and bfs_row["edges"] == g.edge_count
    assert bfs_row["operations"]["nodes_processed"] <= 500 and bfs_row["operations"]["edges_examined"] <= g.edge_count


def test_benchmark_validation_and_caps(client):
    bad = lambda **kw: client.post("/api/algorithms/benchmarks/run", json={"suite": "sorting", "sizes": [100], **kw})
    assert bad(suite="nope").status_code == 422
    assert bad(repeats=500).status_code == 422
    assert client.post("/api/algorithms/benchmarks/run", json={"suite": "traversal", "sizes": [10 ** 7]}).status_code == 422
    r = client.post("/api/algorithms/benchmarks/run", json={"suite": "sorting", "sizes": [6000], "algorithms": ["insertion"], "repeats": 1})
    assert r.json()["rows"][0]["skipped"].startswith("insertion sort skipped")
    r = client.post("/api/algorithms/benchmarks/run", json={"suite": "traversal", "sizes": [2000], "algorithms": ["dfs_recursive"], "repeats": 1})
    assert "recursive" in r.json()["rows"][0]["skipped"]


def test_cycle_and_propagation_benchmarks_run():
    cyc = benchmarks.run_benchmarks("cycles", None, [300], repeats=2, density=2, back_edge_fraction=0.2)
    assert {r["algorithm"] for r in cyc["rows"]} == {"dfs_cycle_detection", "tarjan_scc", "kosaraju_scc"}
    assert cyc["rows"][0]["operations"]["cycles_found"] > 0
    prop = benchmarks.run_benchmarks("propagation", None, [300, 600], repeats=2)
    assert prop["rows"][0]["operations"]["nodes_processed"] > 0
    ht = benchmarks.run_benchmarks("hashtable", None, [1000], repeats=2)
    assert len(ht["rows"]) == 4
    se = benchmarks.run_benchmarks("searching", None, [1000], repeats=2)
    assert {r["algorithm"] for r in se["rows"]} == {"linear_search", "binary_search"}
