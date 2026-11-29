"""OSV.dev vulnerability intelligence.

Only package coordinates are sent to OSV: {"package": {"name", "ecosystem"}, "version"} - never source
code, file paths or project names. Scanning that fails, times out, is rate limited or is skipped is
reported as such and is NEVER interpreted as 'no vulnerabilities'.
"""
from __future__ import annotations

import math
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..algorithms import merge_sort, shortest_hop_path
from ..analyzers.criticality import compute_criticality
from ..analyzers.versions import compare
from ..core.config import get_settings
from ..database import models as m
from .project_graph import ProjectGraph

OSV_ECOSYSTEMS = {"npm": "npm", "pypi": "PyPI", "maven": "Maven"}
SEVERITY_ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"]


class OsvError(Exception):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind           # timeout | rate_limited | http_error | network | invalid_response
        self.message = message


# ----------------------------------------------------------------------------- CVSS v3
_AV = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}
_AC = {"L": 0.77, "H": 0.44}
_UI = {"N": 0.85, "R": 0.62}
_CIA = {"H": 0.56, "L": 0.22, "N": 0.0}


def _roundup(x: float) -> float:
    i = round(x * 100000)
    return i / 100000.0 if i % 10000 == 0 else (math.floor(i / 10000) + 1) / 10.0


def cvss3_score(vector: str) -> Optional[float]:
    if not vector.startswith("CVSS:3"):
        return None
    try:
        m_ = dict(p.split(":") for p in vector.split("/")[1:])
        scope_changed = m_["S"] == "C"
        pr = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[m_["PR"]]
        iss = 1 - (1 - _CIA[m_["C"]]) * (1 - _CIA[m_["I"]]) * (1 - _CIA[m_["A"]])
        impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
        expl = 8.22 * _AV[m_["AV"]] * _AC[m_["AC"]] * pr * _UI[m_["UI"]]
        if impact <= 0:
            return 0.0
        return _roundup(min((impact + expl) * (1.08 if scope_changed else 1.0), 10))
    except (KeyError, ValueError):
        return None


def severity_from_score(score: Optional[float]) -> str:
    if score is None:
        return "UNKNOWN"
    return "CRITICAL" if score >= 9 else "HIGH" if score >= 7 else "MEDIUM" if score >= 4 else "LOW" if score > 0 else "UNKNOWN"


# ----------------------------------------------------------------------------- client
class OsvClient:
    def __init__(self, base_url: Optional[str] = None, timeout: Optional[float] = None,
                 transport: Optional[httpx.BaseTransport] = None) -> None:
        s = get_settings()
        self.base = (base_url or s.osv_url).rstrip("/")
        self.client = httpx.Client(timeout=timeout or s.osv_timeout_seconds, transport=transport,
                                   headers={"User-Agent": "dependensee/1.0"})

    def _request(self, method: str, url: str, **kw: Any) -> Any:
        for attempt in (1, 2):
            try:
                resp = self.client.request(method, url, **kw)
            except httpx.TimeoutException:
                raise OsvError("timeout", "OSV.dev did not respond in time") from None
            except httpx.HTTPError as exc:
                raise OsvError("network", f"could not reach OSV.dev ({type(exc).__name__})") from None
            if resp.status_code == 429:
                if attempt == 1:
                    import time
                    time.sleep(min(float(resp.headers.get("Retry-After", "1") or 1), 3))
                    continue
                raise OsvError("rate_limited", "OSV.dev rate limit reached; try again later")
            if resp.status_code >= 400:
                raise OsvError("http_error", f"OSV.dev returned HTTP {resp.status_code}")
            try:
                return resp.json()
            except ValueError:
                raise OsvError("invalid_response", "OSV.dev returned an unreadable response") from None
        raise OsvError("http_error", "unreachable")

    def query_batch(self, coords: List[Tuple[str, str, str]]) -> List[List[str]]:
        """coords: (name, osv_ecosystem, version) -> list of vulnerability ids per coordinate."""
        out: List[List[str]] = []
        for i in range(0, len(coords), 500):
            chunk = coords[i:i + 500]
            body = {"queries": [{"package": {"name": n, "ecosystem": e}, "version": v} for n, e, v in chunk]}
            data = self._request("POST", f"{self.base}/v1/querybatch", json=body)
            results = data.get("results")
            if not isinstance(results, list) or len(results) != len(chunk):
                raise OsvError("invalid_response", "OSV.dev returned an unexpected batch shape")
            out.extend([[v["id"] for v in (r.get("vulns") or []) if "id" in v] for r in results])
        return out

    def get_vuln(self, vuln_id: str) -> Dict[str, Any]:
        return self._request("GET", f"{self.base}/v1/vulns/{vuln_id}")

    def close(self) -> None:
        self.client.close()


def parse_vuln(v: Dict[str, Any], name: str, osv_eco: str) -> Dict[str, Any]:
    score, sev = None, None
    for s in v.get("severity") or []:
        if str(s.get("type", "")).startswith("CVSS_V3"):
            score = cvss3_score(str(s.get("score", "")))
            break
    db_sev = str((v.get("database_specific") or {}).get("severity") or "").upper()
    if db_sev in ("CRITICAL", "HIGH", "MODERATE", "MEDIUM", "LOW"):
        sev = "MEDIUM" if db_sev == "MODERATE" else db_sev
    if sev is None:
        sev = severity_from_score(score)
    fixed: List[str] = []
    for aff in v.get("affected") or []:
        pkg = aff.get("package") or {}
        if pkg.get("name", "").lower() == name.lower() and pkg.get("ecosystem") == osv_eco:
            for r in aff.get("ranges") or []:
                for ev in r.get("events") or []:
                    if "fixed" in ev and ev["fixed"] not in fixed:
                        fixed.append(ev["fixed"])
    refs = [r["url"] for r in (v.get("references") or []) if isinstance(r, dict) and r.get("url")]
    return {"vuln_id": v.get("id", "UNKNOWN"), "aliases": v.get("aliases") or [], "summary": v.get("summary") or "",
            "details": (v.get("details") or "")[:4000], "severity": sev, "cvss_score": score,
            "fixed_versions": fixed, "references": refs[:12], "published": v.get("published")}


# ----------------------------------------------------------------------------- scan orchestration
def _eligible(pg: ProjectGraph) -> Tuple[List[str], Dict[str, str]]:
    ok: List[str] = []
    skipped: Dict[str, str] = {}
    for pid in pg.package_ids:
        a = pg.graph.get_node(pid).attrs
        if a["ecosystem"] not in OSV_ECOSYSTEMS:
            skipped[pid] = "unsupported_ecosystem"
        elif not a["version"] or a["resolution"] != "resolved":
            skipped[pid] = "version_unresolved"
        else:
            ok.append(pid)
    return ok, skipped


def latest_scan(db: Session, project_id: int) -> Optional[m.AnalysisHistory]:
    return db.scalars(select(m.AnalysisHistory).where(m.AnalysisHistory.project_id == project_id,
                                                      m.AnalysisHistory.kind == "vulnerability_scan")
                      .order_by(m.AnalysisHistory.id.desc()).limit(1)).first()


def scan_project(db: Session, pg: ProjectGraph, *, offline: bool = False, force: bool = False,
                 client: Optional[OsvClient] = None) -> Dict[str, Any]:
    """Run (or reuse) a scan. Returns the same report shape as :func:`vulnerability_report`."""
    settings = get_settings()
    pid = pg.project["id"]
    if not pg.project["scannable"]:
        return vulnerability_report(db, pg, status="not_scanned_synthetic",
                                    message="This project uses synthetic data; it is never sent to OSV.dev and "
                                            "no vulnerability findings exist for it.")
    offline = offline or settings.offline_mode
    last = latest_scan(db, pid)
    fresh = bool(last and last.details.get("status") == "complete" and
                 datetime.now(timezone.utc) - last.created_at.replace(tzinfo=last.created_at.tzinfo or timezone.utc)
                 < timedelta(hours=settings.osv_cache_ttl_hours))
    if offline:
        if last and last.details.get("status") in ("complete", "partial"):
            return vulnerability_report(db, pg, status="offline_cached",
                                        message="Offline mode: showing results from the last scan. They may be outdated.")
        return vulnerability_report(db, pg, status="offline_no_cache",
                                    message="Offline mode and no previous scan exists. Nothing was checked - this is "
                                            "NOT evidence that the packages are free of vulnerabilities.")
    if fresh and not force:
        return vulnerability_report(db, pg, status="cached", message="Showing the cached scan (still within the "
                                                                     "cache lifetime). Use rescan to refresh.")
    eligible, skipped = _eligible(pg)
    own_client = client is None
    client = client or OsvClient()
    try:
        coords = []
        for pkg in eligible:
            a = pg.graph.get_node(pkg).attrs
            coords.append((a["name"], OSV_ECOSYSTEMS[a["ecosystem"]], a["version"]))
        id_lists = client.query_batch(coords) if coords else []
        unique = sorted({v for lst in id_lists for v in lst})
        details: Dict[str, Dict[str, Any]] = {}
        failures: List[str] = []

        def fetch(vid: str) -> Tuple[str, Optional[Dict[str, Any]]]:
            try:
                return vid, client.get_vuln(vid)
            except OsvError as exc:
                failures.append(f"{vid}: {exc.message}")
                return vid, None

        with ThreadPoolExecutor(max_workers=8) as pool:
            for vid, body in pool.map(fetch, unique):
                if body is not None:
                    details[vid] = body
    except OsvError as exc:
        return vulnerability_report(db, pg, status="error_stale_cache" if last else "error_no_cache",
                                    message=f"Scan failed ({exc.kind}): {exc.message}. "
                                            + ("Showing the previous scan, which may be outdated."
                                               if last else "Nothing was checked - this is NOT evidence that the "
                                                            "packages are free of vulnerabilities."),
                                    error=exc.kind)
    finally:
        if own_client:
            client.close()

    now = datetime.now(timezone.utc)
    status = "partial" if failures else "complete"
    db.execute(delete(m.VulnerabilityFinding).where(m.VulnerabilityFinding.project_id == pid))
    pkg_rows = {p.key: p.id for p in db.scalars(select(m.Package).where(m.Package.project_id == pid)).all()}
    count = 0
    for pkg, ids in zip(eligible, id_lists):
        a = pg.graph.get_node(pkg).attrs
        for vid in ids:
            body = details.get(vid)
            parsed = parse_vuln(body, a["name"], OSV_ECOSYSTEMS[a["ecosystem"]]) if body else {
                "vuln_id": vid, "aliases": [], "summary": "(details could not be retrieved)", "details": "",
                "severity": "UNKNOWN", "cvss_score": None, "fixed_versions": [], "references": [], "published": None}
            db.add(m.VulnerabilityFinding(project_id=pid, package_id=pkg_rows[pkg], scanned_at=now,
                                          source="OSV.dev", **parsed))
            count += 1
    db.add(m.AnalysisHistory(project_id=pid, kind="vulnerability_scan",
                             summary=f"OSV scan {status}: {count} finding(s) across {len(eligible)} package(s)",
                             details={"status": status, "scanned": len(eligible), "skipped": skipped,
                                      "findings": count, "failures": failures[:20], "source": "OSV.dev",
                                      "scanned_at": now.isoformat()}))
    db.commit()
    return vulnerability_report(db, pg, status=status,
                                message=("Scan complete." if status == "complete" else
                                         f"Scan partially complete: details for {len(failures)} advisory(ies) could not be retrieved."))


def _update_hint(current: Optional[str], fixed: List[str]) -> Optional[str]:
    if not fixed:
        return None
    higher = [f for f in fixed if current is None or compare(f, current) > 0]
    if not higher:
        return None
    best = merge_sort(higher, key=lambda x: tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.\-+]", x)))[0]
    return f"Upgrade to {best} or later (earliest fixed release listed by the advisory)."


def vulnerability_report(db: Session, pg: ProjectGraph, *, status: str = "stored", message: str = "",
                         error: Optional[str] = None) -> Dict[str, Any]:
    pid = pg.project["id"]
    last = latest_scan(db, pid)
    rows = db.scalars(select(m.VulnerabilityFinding).where(m.VulnerabilityFinding.project_id == pid)).all()
    id_to_key = {p.id: p.key for p in db.scalars(select(m.Package).where(m.Package.project_id == pid)).all()}
    crit = compute_criticality(pg)
    trans = {r["id"]: r["transitive_dependents"] for r in crit["ranking"]}
    n_pkgs = max(len(pg.package_ids), 1)
    findings: List[Dict[str, Any]] = []
    by_pkg: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        key = id_to_key.get(r.package_id)
        if key is None or not pg.graph.has_node(key):
            continue
        a = pg.graph.get_node(key).attrs
        path = shortest_hop_path(pg.graph, pg.root_key, key)
        item = {"package_id": key, "package": a["name"], "version": a["version"], "ecosystem": a["ecosystem"],
                "vuln_id": r.vuln_id, "aliases": r.aliases, "summary": r.summary, "details": r.details,
                "severity": r.severity, "cvss_score": r.cvss_score, "fixed_versions": r.fixed_versions,
                "references": r.references, "published": r.published, "source": r.source,
                "scanned_at": r.scanned_at.isoformat() if r.scanned_at else None,
                "direct_dependency": pg.depth.get(key) == 1,
                "introduced_via": [pg.graph.get_node(n).attrs["name"] for n in (path or [])],
                "dependents_exposed": trans.get(key, 0),
                "impact_percent": round(100 * trans.get(key, 0) / n_pkgs, 2),
                "recommendation": _update_hint(a["version"], r.fixed_versions)}
        findings.append(item)
        by_pkg.setdefault(key, []).append(item)
    findings = merge_sort(findings, key=lambda f: (SEVERITY_ORDER.index(f["severity"]), -(f["cvss_score"] or 0), f["package"]))
    sev_counts = {s: 0 for s in SEVERITY_ORDER}
    for f in findings:
        sev_counts[f["severity"]] += 1
    d = last.details if last else {}
    skipped = d.get("skipped", {})
    return {
        "status": status, "message": message, "error": error,
        "source": "OSV.dev", "scanned_at": d.get("scanned_at"), "scan_status": d.get("status"),
        "offline_capable": True, "synthetic_project": not pg.project["scannable"],
        "packages_scanned": d.get("scanned", 0), "packages_skipped": len(skipped),
        "skipped_reasons": {"version_unresolved": sum(1 for v in skipped.values() if v == "version_unresolved"),
                            "unsupported_ecosystem": sum(1 for v in skipped.values() if v == "unsupported_ecosystem")},
        "skipped_packages": [{"id": k, "reason": v} for k, v in list(skipped.items())[:200]],
        "failures": d.get("failures", []),
        "finding_count": len(findings), "vulnerable_package_count": len(by_pkg),
        "severity_distribution": [{"severity": s, "count": sev_counts[s]} for s in SEVERITY_ORDER],
        "findings": findings,
        "packages": [{"package_id": k, "package": v[0]["package"], "version": v[0]["version"], "count": len(v),
                      "worst_severity": min((x["severity"] for x in v), key=SEVERITY_ORDER.index)}
                     for k, v in by_pkg.items()],
        "disclaimer": "A package with no finding is not proven safe: it may be unscanned (see skipped packages), "
                      "the scan may be stale or incomplete, and OSV only lists published advisories.",
    }
