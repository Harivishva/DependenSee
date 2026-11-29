"""REST API. Routes only validate input and delegate to services/analyzers (no business logic here)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..algorithms import bfs, dijkstra, shortest_hop_path
from ..analyzers.criticality import CriticalityConfig, compute_criticality
from ..analyzers.cycle_report import analyze_cycles
from ..analyzers.recovery import project_recovery
from ..analyzers.statistics import compute_statistics, search_packages
from ..core.config import get_settings
from ..core.errors import AppError, Invalid
from ..database import models as m
from ..database.session import get_db
from ..parsers.ingest import MAX_TOTAL_BYTES, ingest_upload
from ..parsers.model import ParseError
from ..schemas.api import (BenchmarkRequest, CompareRequest, ErrorOut, GraphEdge, GraphNode, GraphOut, ProjectOut,
                           ReportRequest, ScenarioCreate, ScenarioUpdate, SimulateRequest, VulnScanRequest)
from ..services import benchmarks, reports, samples, simulation, vulnerabilities
from ..services.project_graph import (ProjectGraph, get_project, get_project_graph, invalidate, project_dict,
                                      save_parsed_project)

router = APIRouter(prefix="/api", responses={404: {"model": ErrorOut}, 422: {"model": ErrorOut}})


def pg_dep(project_id: int, db: Session = Depends(get_db)) -> ProjectGraph:
    return get_project_graph(db, project_id)


# --------------------------------------------------------------------------- health / samples
@router.get("/health", tags=["system"])
def health() -> Dict[str, Any]:
    s = get_settings()
    return {"status": "ok", "app": s.app_name, "version": s.version, "offline_mode_default": s.offline_mode}


@router.get("/samples", tags=["projects"])
def list_samples() -> List[Dict[str, Any]]:
    return samples.list_samples()


@router.post("/samples/{key}/load", response_model=ProjectOut, status_code=201, tags=["projects"])
def load_sample(key: str, db: Session = Depends(get_db)):
    return project_dict(samples.load_sample(db, key))


# --------------------------------------------------------------------------- projects
@router.post("/projects/upload", response_model=ProjectOut, status_code=201, tags=["projects"],
             summary="Upload manifests or a ZIP archive")
async def upload_project(files: List[UploadFile] = File(...), name: Optional[str] = Form(default=None),
                         db: Session = Depends(get_db)):
    if not files or len(files) > 40:
        raise Invalid("upload between 1 and 40 files")
    if db.scalar(select(func.count()).select_from(m.Project)) >= get_settings().max_projects:
        raise Invalid("project limit reached; delete a project first")
    payload, total = [], 0
    for f in files:
        data = await f.read(MAX_TOTAL_BYTES + 1)         # bounded read: never trust Content-Length
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise Invalid(f"upload exceeds {MAX_TOTAL_BYTES // (1024 * 1024)} MB")
        payload.append((f.filename or "upload", data))
    clean = (name or "").strip()[:100] or _default_name(payload)
    try:
        parsed = ingest_upload(payload, clean)
    except ParseError as exc:
        raise Invalid(str(exc), {"file": exc.file or None}) from None
    return project_dict(save_parsed_project(db, parsed, name=clean, source_type="upload"))


def _default_name(payload: List[tuple]) -> str:
    base = (payload[0][0] or "project").replace("\\", "/").split("/")[-1]
    return base.rsplit(".", 1)[0][:100] or "project"


@router.get("/projects", response_model=List[ProjectOut], tags=["projects"])
def list_projects(db: Session = Depends(get_db)):
    rows = db.scalars(select(m.Project).order_by(m.Project.id.desc())).all()
    return [project_dict(p) for p in rows]


@router.get("/projects/{project_id}", response_model=ProjectOut, tags=["projects"])
def read_project(project_id: int, db: Session = Depends(get_db)):
    return project_dict(get_project(db, project_id))


@router.delete("/projects/{project_id}", status_code=204, tags=["projects"])
def delete_project(project_id: int, db: Session = Depends(get_db)):
    db.delete(get_project(db, project_id))
    db.commit()
    invalidate(project_id)
    return Response(status_code=204)


# --------------------------------------------------------------------------- graph
@router.get("/projects/{project_id}/graph", response_model=GraphOut, tags=["graph"])
def read_graph(project_id: int, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    crit = {r["id"]: r for r in compute_criticality(pg)["ranking"]}
    cyc = set(analyze_cycles(pg)["packages_in_cycles"])
    vuln_counts = dict(db.execute(
        select(m.Package.key, func.count(m.VulnerabilityFinding.id)).join(
            m.VulnerabilityFinding, m.VulnerabilityFinding.package_id == m.Package.id)
        .where(m.VulnerabilityFinding.project_id == project_id).group_by(m.Package.key)).all())
    g = pg.graph
    direct = {e.target for e in g.edges() if g.get_node(e.source).attrs["kind"] in ("application", "module")}
    iso = set(g.isolated_nodes())
    nodes = []
    for n in g.nodes():
        a = n.attrs
        c = crit.get(n.id)
        nodes.append(GraphNode(id=n.id, name=a["name"], version=a["version"], ecosystem=a["ecosystem"], kind=a["kind"],
                               resolution=a["resolution"], constraint=a["constraint"], depth=pg.depth.get(n.id),
                               direct=n.id in direct, criticality=c["score"] if c else 0.0,
                               critical=bool(c and c["critical"]), in_cycle=n.id in cyc, isolated=n.id in iso,
                               vulnerability_count=vuln_counts.get(n.id, 0)))
    edges = [GraphEdge(source=e.source, target=e.target, dep_type=e.dep_type, relation=e.attrs.get("relation", "declared"),
                       constraint=e.attrs.get("constraint")) for e in g.edges()]
    return GraphOut(project_id=project_id, root=pg.root_key, nodes=nodes, edges=edges)


@router.get("/projects/{project_id}/statistics", tags=["analysis"])
def read_statistics(pg: ProjectGraph = Depends(pg_dep)) -> Dict[str, Any]:
    return compute_statistics(pg)


@router.get("/projects/{project_id}/search", tags=["graph"])
def search(q: str = Query(min_length=1, max_length=100), limit: int = Query(25, ge=1, le=100),
           pg: ProjectGraph = Depends(pg_dep)) -> List[Dict[str, Any]]:
    return search_packages(pg, q, limit)


@router.get("/projects/{project_id}/package", tags=["graph"], summary="Inspector data for one package")
def read_package(ref: str = Query(min_length=1, max_length=500), db: Session = Depends(get_db),
                 pg: ProjectGraph = Depends(pg_dep)) -> Dict[str, Any]:
    nid = pg.resolve(ref)
    g = pg.graph
    node = g.get_node(nid)

    def brief(other: str, e) -> Dict[str, Any]:
        return {**pg.node_info(other), "dep_type": e.dep_type, "relation": e.attrs.get("relation", "declared")}

    dependents_all = bfs(g, [nid], "reverse")
    dependencies_all = bfs(g, [nid], "forward")
    crit = next((r for r in compute_criticality(pg)["ranking"] if r["id"] == nid), None)
    vulns = db.scalars(select(m.VulnerabilityFinding).join(m.Package, m.Package.id == m.VulnerabilityFinding.package_id)
                       .where(m.VulnerabilityFinding.project_id == pg.project["id"], m.Package.key == nid)).all()
    path = shortest_hop_path(g, pg.root_key, nid)
    cheapest = dijkstra(g, pg.root_key).path_to(nid)
    return {
        **pg.node_info(nid),
        "direct_dependencies": [brief(e.target, e) for e in node.out_edges],
        "direct_dependents": [brief(e.source, e) for e in node.in_edges],
        "transitive_dependents": [pg.node_info(n) for n in dependents_all.order[1:201] if True],
        "transitive_dependents_count": len([n for n in dependents_all.order[1:] if pg.is_package(n)]),
        "transitive_dependencies_count": len([n for n in dependencies_all.order[1:] if pg.is_package(n)]),
        "criticality": crit,
        "shortest_path_from_root": path, "cheapest_path_from_root": cheapest,
        "vulnerabilities": [{"vuln_id": v.vuln_id, "severity": v.severity, "summary": v.summary,
                             "fixed_versions": v.fixed_versions, "scanned_at": v.scanned_at.isoformat() if v.scanned_at else None}
                            for v in vulns],
    }


@router.get("/projects/{project_id}/paths", tags=["graph"], summary="Dependency path between two packages")
def read_paths(target: str, source: Optional[str] = None, pg: ProjectGraph = Depends(pg_dep)) -> Dict[str, Any]:
    src = pg.resolve(source) if source else pg.root_key
    dst = pg.resolve(target)
    hop = shortest_hop_path(pg.graph, src, dst)
    cost = dijkstra(pg.graph, src)
    return {"source": src, "target": dst, "shortest_hop_path": hop,
            "cheapest_path": cost.path_to(dst), "cheapest_cost": cost.dist.get(dst),
            "cost_model": "runtime/build 1, peer 1.5, optional/dev 2 per edge (Dijkstra, binary heap)",
            "reachable": hop is not None}


# --------------------------------------------------------------------------- analyses
@router.get("/projects/{project_id}/cycles", tags=["analysis"])
def read_cycles(pg: ProjectGraph = Depends(pg_dep)) -> Dict[str, Any]:
    return analyze_cycles(pg)


@router.get("/projects/{project_id}/criticality", tags=["analysis"])
def read_criticality(w_direct: float = Query(0.20, ge=0, le=1), w_transitive: float = Query(0.40, ge=0, le=1),
                     w_modules: float = Query(0.25, ge=0, le=1), w_structural: float = Query(0.15, ge=0, le=1),
                     threshold: float = Query(50.0, ge=0, le=100), pg: ProjectGraph = Depends(pg_dep)) -> Dict[str, Any]:
    if w_direct + w_transitive + w_modules + w_structural <= 0:
        raise Invalid("at least one weight must be greater than zero")
    return compute_criticality(pg, CriticalityConfig(w_direct, w_transitive, w_modules, w_structural, threshold))


@router.get("/projects/{project_id}/overview", tags=["analysis"])
def read_overview(project_id: int, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)) -> Dict[str, Any]:
    stats = compute_statistics(pg)
    crit = compute_criticality(pg)
    vulns = vulnerabilities.vulnerability_report(db, pg, status="stored")
    sims = db.scalars(select(m.AnalysisHistory).where(m.AnalysisHistory.project_id == project_id,
                                                      m.AnalysisHistory.kind == "simulation")
                      .order_by(m.AnalysisHistory.id.desc()).limit(20)).all()
    sim_rows = [{"id": s.id, "summary": s.summary, "created_at": s.created_at.isoformat() if s.created_at else None,
                 **s.details} for s in reversed(sims)]
    last = sim_rows[-1] if sim_rows else None
    return {"statistics": stats, "critical_count": len(crit["critical_ids"]), "top_critical": crit["top"],
            "vulnerabilities": {k: vulns[k] for k in ("status", "scanned_at", "finding_count", "vulnerable_package_count",
                                                       "severity_distribution", "packages_scanned", "packages_skipped",
                                                       "synthetic_project")},
            "simulations": sim_rows, "last_simulation_affected": last["affected"] if last else None,
            "history": simulation.simulation_history(db, project_id, 12)}


@router.get("/projects/{project_id}/history", tags=["analysis"])
def read_history(project_id: int, limit: int = Query(30, ge=1, le=100), db: Session = Depends(get_db)):
    get_project(db, project_id)
    return simulation.simulation_history(db, project_id, limit)


# --------------------------------------------------------------------------- simulation
@router.post("/projects/{project_id}/simulate", tags=["simulation"], summary="Run a what-if failure simulation")
def simulate(body: SimulateRequest, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    return simulation.run_simulation(db, pg, body.failed, name=body.name,
                                     modifications=body.modifications.model_dump() if body.modifications else None,
                                     save=body.save, scenario_id=body.scenario_id)


@router.get("/projects/{project_id}/scenarios", tags=["simulation"])
def read_scenarios(project_id: int, db: Session = Depends(get_db)):
    get_project(db, project_id)
    return simulation.list_scenarios(db, project_id)


@router.post("/projects/{project_id}/scenarios", status_code=201, tags=["simulation"])
def add_scenario(body: ScenarioCreate, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    return simulation.create_scenario(db, pg, body.name, body.failed,
                                      body.modifications.model_dump() if body.modifications else None)


@router.patch("/projects/{project_id}/scenarios/{scenario_id}", tags=["simulation"])
def edit_scenario(scenario_id: int, body: ScenarioUpdate, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    return simulation.update_scenario(db, pg, scenario_id, body.name, body.failed,
                                      body.modifications.model_dump() if body.modifications else None)


@router.post("/projects/{project_id}/scenarios/{scenario_id}/duplicate", status_code=201, tags=["simulation"])
def copy_scenario(project_id: int, scenario_id: int, db: Session = Depends(get_db)):
    return simulation.duplicate_scenario(db, project_id, scenario_id)


@router.delete("/projects/{project_id}/scenarios/{scenario_id}", status_code=204, tags=["simulation"])
def remove_scenario(project_id: int, scenario_id: int, db: Session = Depends(get_db)):
    simulation.delete_scenario(db, project_id, scenario_id)
    return Response(status_code=204)


@router.post("/projects/{project_id}/compare-scenarios", tags=["simulation"])
def compare(body: CompareRequest, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    specs = []
    for s in body.scenarios:
        d = s.model_dump()
        if not d.get("scenario_id") and not d.get("failed"):
            raise Invalid("each compared scenario needs a scenario_id or a list of failed packages")
        specs.append(d)
    return simulation.compare_scenarios(db, pg, specs)


# --------------------------------------------------------------------------- vulnerabilities / recovery
@router.get("/projects/{project_id}/vulnerabilities", tags=["vulnerabilities"])
def read_vulnerabilities(db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    report = vulnerabilities.vulnerability_report(db, pg, status="stored")
    if not report["scanned_at"]:
        report["status"] = "not_scanned" if pg.project["scannable"] else "not_scanned_synthetic"
        report["message"] = ("No scan has been run yet. No vulnerability data exists for this project - this is not "
                             "evidence that it is free of vulnerabilities." if pg.project["scannable"] else
                             "Synthetic project: never sent to OSV.dev.")
    return report


@router.post("/projects/{project_id}/vulnerabilities/scan", tags=["vulnerabilities"])
def scan_vulnerabilities(body: VulnScanRequest, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    report = vulnerabilities.scan_project(db, pg, offline=body.offline, force=body.force)
    return report


@router.get("/projects/{project_id}/recovery", tags=["recovery"])
def read_recovery(failed: Optional[List[str]] = Query(default=None), limit: int = Query(12, ge=1, le=50),
                  db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    result = project_recovery(pg, failed, limit)
    pid = pg.project["id"]
    for r in result["results"]:                           # persist the latest recommendation per failed package
        db.query(m.RecoveryRecommendation).filter_by(project_id=pid, failed_key=r["failed_id"]).delete()
        db.add(m.RecoveryRecommendation(project_id=pid, failed_key=r["failed_id"], payload=r))
    db.commit()
    return result


# --------------------------------------------------------------------------- reports
@router.get("/projects/{project_id}/reports", tags=["reports"])
def read_reports(project_id: int, db: Session = Depends(get_db)):
    get_project(db, project_id)
    return reports.list_reports(db, project_id)


@router.get("/projects/{project_id}/reports/preview", tags=["reports"])
def preview_report(db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    return reports.build_report(db, pg)


@router.post("/projects/{project_id}/reports", status_code=201, tags=["reports"])
def create_report(body: ReportRequest, db: Session = Depends(get_db), pg: ProjectGraph = Depends(pg_dep)):
    r = reports.generate_report(db, pg, body.format)
    return {"id": r.id, "format": r.format, "filename": r.filename, "size": r.size,
            "created_at": r.created_at.isoformat() if r.created_at else None}


@router.get("/projects/{project_id}/reports/{report_id}/download", tags=["reports"])
def download_report(project_id: int, report_id: int, db: Session = Depends(get_db)):
    r = reports.get_report(db, project_id, report_id)
    media = "application/pdf" if r.format == "pdf" else "application/json"
    return Response(content=r.content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{r.filename}"'})


# --------------------------------------------------------------------------- algorithm laboratory
@router.get("/algorithms/benchmarks", tags=["algorithms"])
def benchmark_catalog():
    return benchmarks.catalog()


@router.post("/algorithms/benchmarks/run", tags=["algorithms"])
def run_benchmark(body: BenchmarkRequest):
    return benchmarks.run_benchmarks(body.suite, body.algorithms, body.sizes, density=body.density,
                                     repeats=body.repeats, seed=body.seed, pattern=body.pattern,
                                     back_edge_fraction=body.back_edge_fraction, measure_memory=body.measure_memory)
