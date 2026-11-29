"""Scenario execution, persistence and comparison. The stored project graph is never mutated:
hypothetical edits are applied to a structural copy."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..algorithms import DoublyLinkedList
from ..analyzers.criticality import compute_criticality
from ..analyzers.recovery import aggregate_complexity
from ..core.errors import Invalid, NotFound
from ..database import models as m
from ..simulators.propagation import METRIC_DEFINITIONS, simulate_failure
from .project_graph import ProjectGraph, from_graph

NOTE = ("Simulated result. This is a structural what-if analysis: the stored project and your manifests are "
        "unchanged, and 'affected' means 'depends on a failed package', not a confirmed runtime failure.")


def _label(pg: ProjectGraph, nid: str) -> str:
    a = pg.graph.get_node(nid).attrs
    return f"{a['name']}@{a['version']}" if a["version"] else a["name"]


def _resolve_all(pg: ProjectGraph, refs: List[str]) -> List[str]:
    out: List[str] = []
    for r in refs:
        rid = pg.resolve(r)
        if not pg.is_package(rid):
            raise Invalid(f"'{r}' is not a package and cannot be failed")
        if rid not in out:
            out.append(rid)
    return out


def _hypothetical(pg: ProjectGraph, modifications: Dict[str, Any]) -> (ProjectGraph, List[str], List[tuple]):
    mitigated = _resolve_all(pg, list(modifications.get("mitigated") or []))
    removed = []
    for pair in modifications.get("remove_edges") or []:
        if len(pair) != 2:
            raise Invalid("remove_edges entries must be [source, target]")
        s, t = pg.resolve(pair[0]), pg.resolve(pair[1])
        if not pg.graph.has_edge(s, t):
            raise Invalid(f"edge {pair[0]} -> {pair[1]} does not exist in this project")
        removed.append((s, t))
    if not removed:
        return pg, mitigated, removed
    return from_graph(pg.project, pg.graph.copy(skip_edges=removed)), mitigated, removed


def run_simulation(db: Session, pg: ProjectGraph, failed_refs: List[str], *, name: Optional[str] = None,
                   modifications: Optional[Dict[str, Any]] = None, save: bool = False,
                   scenario_id: Optional[int] = None) -> Dict[str, Any]:
    if not failed_refs:
        raise Invalid("select at least one package to fail")
    mods = modifications or {}
    failed = _resolve_all(pg, failed_refs)
    hyp, mitigated, removed = _hypothetical(pg, mods)
    effective = [f for f in failed if f not in mitigated]
    crit = compute_criticality(pg)                       # criticality from the ORIGINAL graph for fair comparison
    res = simulate_failure(hyp.graph, effective, root_key=pg.root_key, critical_ids=set(crit["critical_ids"]),
                           entry_ids=pg.entry_ids)
    score = {r["id"]: r["score"] for r in crit["ranking"]}
    res["failed_info"] = [{"id": f, "label": _label(pg, f), "criticality": score.get(f), "mitigated": f in mitigated}
                          for f in failed]
    steps: Dict[int, List[str]] = {}
    for ev in res["sequence"]:
        steps.setdefault(ev["depth"], []).append(ev["id"])
    res["timeline"] = [{"step": d, "packages": ids, "labels": [_label(pg, i) for i in ids]}
                       for d, ids in sorted(steps.items())]
    res["labels"] = {nid: _label(pg, nid) for nid in res["nodes"]}
    res["scenario"] = {"name": name or ("Custom scenario"), "failed_keys": failed,
                       "modifications": {"remove_edges": [list(e) for e in removed], "mitigated": mitigated}}
    res["hypothetical"] = bool(removed or mitigated)
    res["metric_definitions"] = METRIC_DEFINITIONS
    res["note"] = NOTE
    res["project_id"] = pg.project["id"]
    if save:
        scen = db.get(m.SimulationScenario, scenario_id) if scenario_id else None
        if scen is None:
            scen = m.SimulationScenario(project_id=pg.project["id"], name=name or "Custom scenario",
                                        failed_keys=failed, modifications=res["scenario"]["modifications"])
            db.add(scen)
            db.flush()
        row = m.SimulationResult(project_id=pg.project["id"], scenario_id=scen.id, result=res)
        db.add(row)
        db.add(m.AnalysisHistory(project_id=pg.project["id"], kind="simulation",
                                 summary=f"{scen.name}: {res['metrics']['total_potentially_affected']} affected "
                                         f"({res['metrics']['impact_percent']}%)",
                                 details={"scenario_id": scen.id, "failed": failed,
                                          "impact_percent": res["metrics"]["impact_percent"],
                                          "affected": res["metrics"]["total_potentially_affected"]}))
        db.commit()
        res["scenario_id"], res["result_id"] = scen.id, row.id
    return res


# ----------------------------------------------------------------------------- scenario CRUD
def scenario_dict(s: m.SimulationScenario) -> Dict[str, Any]:
    return {"id": s.id, "project_id": s.project_id, "name": s.name, "failed_keys": s.failed_keys,
            "modifications": s.modifications or {}, "is_preset": s.is_preset,
            "created_at": s.created_at.isoformat() if s.created_at else None}


def list_scenarios(db: Session, project_id: int) -> List[Dict[str, Any]]:
    rows = db.scalars(select(m.SimulationScenario).where(m.SimulationScenario.project_id == project_id)
                      .order_by(m.SimulationScenario.is_preset.desc(), m.SimulationScenario.id)).all()
    return [scenario_dict(r) for r in rows]


def create_scenario(db: Session, pg: ProjectGraph, name: str, failed_refs: List[str],
                    modifications: Optional[Dict[str, Any]] = None, preset: bool = False) -> Dict[str, Any]:
    failed = _resolve_all(pg, failed_refs)
    if not failed:
        raise Invalid("a scenario needs at least one failed package")
    _hypothetical(pg, modifications or {})               # validate only
    s = m.SimulationScenario(project_id=pg.project["id"], name=name.strip() or "Scenario", failed_keys=failed,
                             modifications=modifications or {}, is_preset=preset)
    db.add(s)
    db.commit()
    return scenario_dict(s)


def get_scenario(db: Session, project_id: int, scenario_id: int) -> m.SimulationScenario:
    s = db.get(m.SimulationScenario, scenario_id)
    if s is None or s.project_id != project_id:
        raise NotFound(f"scenario {scenario_id} not found")
    return s


def update_scenario(db: Session, pg: ProjectGraph, scenario_id: int, name: Optional[str],
                    failed_refs: Optional[List[str]], modifications: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    s = get_scenario(db, pg.project["id"], scenario_id)
    if name is not None:
        s.name = name.strip() or s.name
    if failed_refs is not None:
        s.failed_keys = _resolve_all(pg, failed_refs)
    if modifications is not None:
        _hypothetical(pg, modifications)
        s.modifications = modifications
    db.commit()
    return scenario_dict(s)


def duplicate_scenario(db: Session, project_id: int, scenario_id: int) -> Dict[str, Any]:
    s = get_scenario(db, project_id, scenario_id)
    copy = m.SimulationScenario(project_id=project_id, name=f"{s.name} (copy)", failed_keys=list(s.failed_keys),
                                modifications=dict(s.modifications or {}), is_preset=False)
    db.add(copy)
    db.commit()
    return scenario_dict(copy)


def delete_scenario(db: Session, project_id: int, scenario_id: int) -> None:
    db.delete(get_scenario(db, project_id, scenario_id))
    db.commit()


# ----------------------------------------------------------------------------- comparison
def compare_scenarios(db: Session, pg: ProjectGraph, specs: List[Dict[str, Any]]) -> Dict[str, Any]:
    if len(specs) < 2:
        raise Invalid("select at least two scenarios to compare")
    if len(specs) > 6:
        raise Invalid("at most 6 scenarios can be compared at once")
    crit = compute_criticality(pg)
    score = {r["id"]: r["score"] for r in crit["ranking"]}
    runs: List[Dict[str, Any]] = []
    for i, spec in enumerate(specs):
        if spec.get("scenario_id"):
            sc = get_scenario(db, pg.project["id"], int(spec["scenario_id"]))
            failed, mods, name = list(sc.failed_keys), dict(sc.modifications or {}), sc.name
        else:
            failed, mods, name = list(spec.get("failed") or []), dict(spec.get("modifications") or {}), \
                spec.get("name") or f"Scenario {chr(65 + i)}"
        res = run_simulation(db, pg, failed, name=name, modifications=mods, save=False)
        affected = [n for n, s in res["nodes"].items() if s["kind"] == "package" and s["category"] != "initially_failed"]
        failed_ids = res["scenario"]["failed_keys"]
        modules = [n for n in list(res["nodes"]) if n in pg.entry_ids]
        row: Dict[str, Any] = {
            "name": name, "failed": failed_ids, "failed_labels": [_label(pg, f) for f in failed_ids],
            "hypothetical": res["hypothetical"], "modifications": res["scenario"]["modifications"],
            "metrics": res["metrics"], "affected_ids": affected,
            "impacted_modules": [{"id": n, "label": _label(pg, n)} for n in modules],
            "criticality": {"max_failed_score": max((score.get(f, 0) for f in failed_ids), default=0),
                            "affected_score_sum": round(sum(score.get(n, 0) for n in affected), 2),
                            "critical_affected": res["metrics"]["critical_affected"]},
            "recovery": aggregate_complexity(pg, failed_ids)}
        mods_removed = res["scenario"]["modifications"]["remove_edges"]
        if mods_removed:
            hyp, _, _ = _hypothetical(pg, mods)
            hc = compute_criticality(hyp)
            row["modified_graph"] = {"critical_count": len(hc["critical_ids"]),
                                     "original_critical_count": len(crit["critical_ids"]),
                                     "max_score": hc["ranking"][0]["score"] if hc["ranking"] else 0,
                                     "original_max_score": crit["ranking"][0]["score"] if crit["ranking"] else 0,
                                     "edges_removed": mods_removed}
        runs.append(row)
    base = set(runs[0]["affected_ids"])
    for r in runs:
        s = set(r["affected_ids"])
        r["diff_vs_first"] = {
            "only_in_this": sorted(s - base), "only_in_first": sorted(base - s), "in_both": len(s & base),
            "jaccard": round(len(s & base) / len(s | base), 4) if (s | base) else 1.0}
    common = set(runs[0]["affected_ids"])
    union: set = set()
    for r in runs:
        common &= set(r["affected_ids"])
        union |= set(r["affected_ids"])
    labels = {n: _label(pg, n) for n in union | {f for r in runs for f in r["failed"]}}
    return {"scenarios": runs, "affected_in_all": sorted(common), "affected_in_any": sorted(union), "labels": labels,
            "same_graph": all(not r["hypothetical"] for r in runs),
            "note": "All scenarios run against the same stored graph snapshot. Scenarios marked hypothetical apply "
                    "edits (removed edges / mitigated packages) to an in-memory copy only; your project files and "
                    "stored data are unchanged."}


# ----------------------------------------------------------------------------- history (doubly linked list)
def simulation_history(db: Session, project_id: int, limit: int = 30) -> List[Dict[str, Any]]:
    """Recent analysis events, newest first, walked via the doubly linked list's ``prev`` links."""
    rows = db.scalars(select(m.AnalysisHistory).where(m.AnalysisHistory.project_id == project_id)
                      .order_by(m.AnalysisHistory.id.desc()).limit(limit)).all()
    log: DoublyLinkedList[Dict[str, Any]] = DoublyLinkedList(max_length=limit)
    for r in reversed(rows):                              # oldest -> newest appended at the tail
        log.append({"id": r.id, "kind": r.kind, "summary": r.summary, "details": r.details,
                    "created_at": r.created_at.isoformat() if r.created_at else None})
    return list(log.reversed())
