"""Evidence-based recovery analysis.

Replacement candidates come ONLY from the curated dataset (app/data/alternatives.json); names are
never matched by similarity. Every candidate carries its evidence text and a label:

  verified_compatible    curated mapping with documented migration path / compatibility layer, and the
                         failed package's version is inside the mapping's tested range
  potential_alternative  functional overlap (curated) but unverified, or verified for other versions only
  compatibility_unknown  verified mapping exists but the failed package's version is unknown
                         (declared-only dependency), so the version check cannot be done
  incompatible           different ecosystem, or the candidate is itself failed / depends on the failed package

Migration complexity points (documented, deterministic; not a time estimate):
  api compatibility    drop-in 1 | adapter 2 | partial 3 | rewrite 4
  dependents           <= 2 direct dependents +0 | 3-9 +1 | >= 10 +2
  failed package in a dependency cycle  +1
  candidate already present in the project graph  -1 (minimum total 1)
  total <= 2 low | 3-4 medium | >= 5 high
Nothing is installed or modified: the output is a plan for developer review.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..algorithms import merge_sort
from ..services.project_graph import ProjectGraph
from ..simulators.propagation import simulate_failure
from .cycle_report import analyze_cycles
from .versions import satisfies

DATA = Path(__file__).resolve().parent.parent / "data" / "alternatives.json"
LABEL_RANK = {"verified_compatible": 0, "potential_alternative": 1, "compatibility_unknown": 2, "incompatible": 3}
API_POINTS = {"drop-in": 1, "adapter": 2, "partial": 3, "rewrite": 4}
REGISTRY_URL = {"npm": "https://www.npmjs.com/package/{n}", "pypi": "https://pypi.org/project/{n}/",
                "maven": "https://mvnrepository.com/artifact/{g}/{a}"}


@lru_cache
def load_dataset() -> Dict[str, Any]:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    data.pop("_comment", None)
    return data


def lookup(ecosystem: str, name: str) -> Optional[Dict[str, Any]]:
    return load_dataset().get(ecosystem, {}).get(name.lower())


def _reference(eco: str, name: str, builtin: bool) -> Optional[str]:
    if builtin:
        return None
    if eco == "maven" and ":" in name:
        g, a = name.split(":", 1)
        return REGISTRY_URL["maven"].format(g=g, a=a)
    return REGISTRY_URL.get(eco, "").format(n=name) or None


def _complexity(api: str, dependents: int, in_cycle: bool, present: bool) -> Dict[str, Any]:
    pts = API_POINTS.get(api, 4)
    parts = [f"API compatibility '{api}': {pts}"]
    if dependents >= 10:
        pts += 2
        parts.append(f"{dependents} direct dependents: +2")
    elif dependents >= 3:
        pts += 1
        parts.append(f"{dependents} direct dependents: +1")
    if in_cycle:
        pts += 1
        parts.append("failed package sits in a dependency cycle: +1")
    if present:
        pts = max(1, pts - 1)
        parts.append("candidate already present in the project graph: -1")
    return {"points": pts, "level": "low" if pts <= 2 else "medium" if pts <= 4 else "high", "rules_applied": parts}


def recovery_for(pg: ProjectGraph, failed_ref: str) -> Dict[str, Any]:
    failed_id = pg.resolve(failed_ref)
    g = pg.graph
    attrs = g.get_node(failed_id).attrs
    name, eco, version = attrs["name"], attrs["ecosystem"], attrs["version"]
    sim = simulate_failure(g, [failed_id], root_key=pg.root_key)
    affected_ids = [n for n, s in sim["nodes"].items() if s["category"] != "initially_failed" and s["kind"] == "package"]
    affected_names = {g.get_node(n).attrs["name"].lower() for n in affected_ids}
    direct_dependents = sorted({g.get_node(e.source).attrs["name"] for e in g.get_node(failed_id).in_edges
                                if g.get_node(e.source).attrs["kind"] == "package"})
    in_cycle = failed_id in set(analyze_cycles(pg)["packages_in_cycles"])
    present_names = {pg.graph.get_node(p).attrs["name"].lower(): p for p in pg.package_ids}
    entry = lookup(eco, name)
    base = {"failed_id": failed_id, "name": name, "version": version, "ecosystem": eco,
            "affected_packages": len(affected_ids), "direct_dependents": direct_dependents,
            "in_dependency_cycle": in_cycle}
    if entry is None:
        return {**base, "functionality": None, "candidates": [], "verified_count": 0, "best": None,
                "message": f"No curated alternatives are recorded for {name} ({eco}). No replacement can be "
                           "recommended on evidence; review the package's maintenance status manually.",
                "plan": _plan(base, None, [])}
    candidates: List[Dict[str, Any]] = []
    for alt in entry["alternatives"]:
        alt_name, builtin = alt["name"], bool(alt.get("builtin"))
        present_id = present_names.get(alt_name.lower())
        reasons: List[str] = []
        if alt_name.lower() in affected_names:
            label = "incompatible"
            reasons.append("candidate depends on the failed package, so it would fail too")
        elif present_id is not None and present_id == failed_id:
            label = "incompatible"
            reasons.append("candidate is the failed package")
        elif alt.get("verified"):
            check = satisfies(version, alt.get("from_versions"))
            if check is True:
                label = "verified_compatible"
                reasons.append(f"mapping verified for {name} versions {alt.get('from_versions') or 'any'}")
            elif check is None:
                label = "compatibility_unknown"
                reasons.append(f"installed version of {name} is unknown (declared constraint only), so the "
                               f"mapping's tested range {alt.get('from_versions')} cannot be checked")
            else:
                label = "potential_alternative"
                reasons.append(f"mapping verified only for {name} {alt.get('from_versions')}; installed "
                               f"version is {version}")
        else:
            label = "potential_alternative"
            reasons.append("functional overlap only - no documented compatibility layer or migration guide")
        cx = _complexity(alt.get("api_compat", "rewrite"), len(direct_dependents), in_cycle, present_id is not None)
        candidates.append({
            "name": alt_name, "builtin": builtin, "label": label, "api_compat": alt.get("api_compat", "rewrite"),
            "verified_mapping": bool(alt.get("verified")), "evidence": alt.get("evidence", ""),
            "tested_range": alt.get("from_versions"), "reasons": reasons,
            "already_in_project": present_id is not None, "migration_complexity": cx,
            "reference": _reference(eco, alt_name, builtin)})
    candidates = merge_sort(candidates, key=lambda c: (LABEL_RANK[c["label"]], c["migration_complexity"]["points"], c["name"]))
    verified = [c for c in candidates if c["label"] == "verified_compatible"]
    return {**base, "functionality": entry["functionality"], "candidates": candidates,
            "verified_count": len(verified), "best": verified[0] if verified else None,
            "message": (f"{len(verified)} verified-compatible candidate(s) found." if verified else
                        "No verified-compatible candidate exists for this package/version. Candidates below are "
                        "unverified or need manual compatibility checks."),
            "plan": _plan(base, verified[0] if verified else (candidates[0] if candidates else None), candidates)}


def _plan(base: Dict[str, Any], pick: Optional[Dict[str, Any]], candidates: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    n = base["name"]
    steps = [{"title": "Confirm the failure scope",
              "detail": f"{base['affected_packages']} package(s) depend on {n} directly or indirectly. "
                        "Reproduce the failure and check runtime impact - the graph shows structure, not behaviour."}]
    steps.append({"title": "Contain",
                  "detail": f"Pin or vendor the last known-good {n} version, or disable the affected feature, while "
                            "a replacement is evaluated."})
    if pick is None:
        steps.append({"title": "No evidence-based replacement",
                      "detail": "Nothing in the curated dataset applies. Consider forking, vendoring, or "
                                "writing a minimal in-house implementation after review."})
    else:
        kind = "Evaluate" if pick["label"] != "verified_compatible" else "Trial"
        steps.append({"title": f"{kind} {pick['name']}",
                      "detail": f"{pick['evidence']} Migration complexity: {pick['migration_complexity']['level']} "
                                f"({pick['migration_complexity']['points']} pts)."})
        if base["direct_dependents"]:
            steps.append({"title": "Update direct dependents",
                          "detail": "Review: " + ", ".join(base["direct_dependents"][:8]) +
                                    ("..." if len(base["direct_dependents"]) > 8 else "") + "."})
    steps.append({"title": "Test and roll out",
                  "detail": "Run the full test suite and a staged rollout. DependenSee never edits "
                            "manifests or installs packages - apply changes yourself."})
    return steps


def project_recovery(pg: ProjectGraph, failed_refs: Optional[List[str]] = None, limit: int = 12) -> Dict[str, Any]:
    """Recovery analysis for the given failed packages, or (when none given) for every package of the
    project that has curated alternatives, most critical first."""
    from .criticality import compute_criticality

    if failed_refs:
        ids = [pg.resolve(r) for r in failed_refs]
        covered_note = None
    else:
        crit = compute_criticality(pg)
        ids = []
        for row in crit["ranking"]:
            if lookup(row["ecosystem"], row["name"]) is not None:
                ids.append(row["id"])
        covered_note = (f"{len(ids)} of {len(pg.package_ids)} packages have curated alternatives; the remaining "
                        f"{len(pg.package_ids) - len(ids)} have no recorded alternative.")
        ids = ids[:limit]
    return {"results": [recovery_for(pg, i) for i in ids], "coverage_note": covered_note,
            "dataset": {"source": "app/data/alternatives.json", "disclaimer":
                        "Curated mappings are guidance with cited evidence, not a compatibility guarantee."}}


def aggregate_complexity(pg: ProjectGraph, failed_ids: List[str]) -> Dict[str, Any]:
    """Scenario-level recovery estimate: the cheapest verified path per failed package."""
    per = []
    for fid in failed_ids:
        r = recovery_for(pg, fid)
        best = r["best"]
        per.append({"id": fid, "name": r["name"], "has_verified_candidate": best is not None,
                    "points": best["migration_complexity"]["points"] if best else None,
                    "level": best["migration_complexity"]["level"] if best else "no verified candidate",
                    "candidate": best["name"] if best else None})
    pts = [p["points"] for p in per if p["points"] is not None]
    return {"per_package": per, "total_points": sum(pts),
            "covered": len(pts), "uncovered": len(per) - len(pts),
            "level": ("unknown" if not pts else "low" if sum(pts) <= 2 else "medium" if sum(pts) <= 4 else "high")}
