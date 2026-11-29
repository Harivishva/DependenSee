"""JSON and PDF report generation. Every section is read from real analysis results - nothing is
hard-coded except the documented complexity table and limitation statements."""
from __future__ import annotations

import io
import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..analyzers.criticality import compute_criticality
from ..analyzers.cycle_report import analyze_cycles
from ..analyzers.recovery import project_recovery
from ..analyzers.statistics import compute_statistics
from ..core.config import get_settings
from ..core.errors import Invalid, NotFound
from ..database import models as m
from .project_graph import ProjectGraph
from .vulnerabilities import vulnerability_report

COMPLEXITY = [
    {"algorithm": "Failure propagation (reverse BFS)", "time": "O(V + E)", "space": "O(V)", "used_for": "What-if simulator"},
    {"algorithm": "Cycle detection (DFS, 3-colour)", "time": "O(V + E)", "space": "O(V)", "used_for": "Cycle report"},
    {"algorithm": "Tarjan SCC (iterative)", "time": "O(V + E)", "space": "O(V)", "used_for": "Cycle participants"},
    {"algorithm": "Simple-cycle enumeration (bounded)", "time": "exponential worst case; capped", "space": "O(V)", "used_for": "Cycle paths"},
    {"algorithm": "Transitive reachability (SCC + bitsets)", "time": "O(E * V / w)", "space": "O(V^2 / w)", "used_for": "Criticality"},
    {"algorithm": "Merge sort", "time": "O(n log n)", "space": "O(n)", "used_for": "Rankings"},
    {"algorithm": "Heap top-k", "time": "O(n log k)", "space": "O(k)", "used_for": "Top-N selection"},
    {"algorithm": "Dijkstra (binary heap)", "time": "O((V + E) log V)", "space": "O(V)", "used_for": "Dependency depth / path cost"},
    {"algorithm": "Kruskal MST + union-find", "time": "O(E log E)", "space": "O(V)", "used_for": "Connected components"},
    {"algorithm": "Articulation points (undirected projection)", "time": "O(V + E)", "space": "O(V)", "used_for": "Structural bridges"},
    {"algorithm": "Hash table (separate chaining)", "time": "avg O(1) per op", "space": "O(n)", "used_for": "Package lookup"},
    {"algorithm": "Binary search tree", "time": "avg O(log n)", "space": "O(n)", "used_for": "Depth distribution"},
]

LIMITATIONS = [
    "Dependency relationships are only as complete as the uploaded manifests. Without a lockfile only declared "
    "(direct) dependencies are known; transitive dependencies are not guessed.",
    "Failure simulation is structural: 'affected' means 'depends on a failed package' and is not a confirmed runtime failure.",
    "Criticality scores are relative structural heuristics, not failure probabilities, and have not been statistically validated.",
    "Articulation points use an undirected projection and ignore dependency direction and type.",
    "Recovery candidates come from a curated dataset; absence of a candidate means no evidence was available, not that none exists.",
    "Vulnerability data comes from OSV.dev at the scan time shown. A package without findings may be unscanned, "
    "scanned with an unresolved version, or affected by an advisory not yet published.",
    "DependenSee never executes uploaded code, installs packages, or modifies project files.",
]


def build_report(db: Session, pg: ProjectGraph) -> Dict[str, Any]:
    stats = compute_statistics(pg)
    crit = compute_criticality(pg)
    cycles = analyze_cycles(pg)
    vulns = vulnerability_report(db, pg, status="stored")
    rec = project_recovery(pg, None, limit=8)
    pid = pg.project["id"]
    results = db.scalars(select(m.SimulationResult).where(m.SimulationResult.project_id == pid)
                         .order_by(m.SimulationResult.id.desc()).limit(10)).all()
    scen_names = {s.id: s.name for s in db.scalars(select(m.SimulationScenario).where(m.SimulationScenario.project_id == pid)).all()}
    sims = []
    for r in results:
        res = r.result
        sims.append({"scenario": scen_names.get(r.scenario_id, res.get("scenario", {}).get("name")),
                     "run_at": r.created_at.isoformat() if r.created_at else None,
                     "failed": [f["label"] for f in res.get("failed_info", [])], "metrics": res.get("metrics"),
                     "hypothetical": res.get("hypothetical", False)})
    p = pg.project
    return {
        "generator": "DependenSee " + get_settings().version,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "project": {"id": p["id"], "name": p["name"], "source_type": p["source_type"], "ecosystems": p["ecosystems"],
                    "synthetic_data": p["synthetic"], "sources": p["sources"], "import_warnings": p["warnings"],
                    "imported_at": p["created_at"]},
        "dependency_summary": {k: stats[k] for k in ("total_packages", "direct_dependencies", "transitive_dependencies",
                                                      "unreachable_packages", "max_depth", "average_depth")},
        "resolution": {"packages_by_resolution": stats["resolution_distribution"],
                       "edges_by_relation": stats["relation_distribution"],
                       "edges_by_type": stats["edge_type_distribution"]},
        "graph_statistics": {k: stats[k] for k in ("total_nodes", "total_edges", "density", "connected_components",
                                                    "is_acyclic", "max_dependents", "max_dependencies",
                                                    "average_dependencies")} | {"depth_distribution": stats["depth_distribution"],
                                                                                "isolated_packages": stats["isolated_packages"]},
        "cycle_detection": {"has_cycles": cycles["has_cycles"], "cycle_count": cycles["cycle_count"],
                            "truncated": cycles["cycle_count_truncated"],
                            "cycles": [c["display"] for c in cycles["cycles"][:25]],
                            "strongly_connected_components": cycles["strongly_connected_components"],
                            "suggested_edges_for_review": cycles["suggested_edges_for_review"][:10]},
        "critical_packages": {"config": crit["config"], "formula": crit["formula"],
                              "top": [{k: r[k] for k in ("rank", "name", "version", "score", "direct_dependents",
                                                         "transitive_dependents", "modules_affected", "critical",
                                                         "single_point_of_failure")} for r in crit["ranking"][:15]]},
        "vulnerabilities": {k: vulns[k] for k in ("status", "source", "scanned_at", "scan_status", "packages_scanned",
                                                   "packages_skipped", "finding_count", "severity_distribution",
                                                   "disclaimer")} | {
            "findings": [{k: f[k] for k in ("package", "version", "vuln_id", "severity", "cvss_score", "fixed_versions",
                                            "summary", "recommendation")} for f in vulns["findings"][:50]],
            "message": vulns["message"] or ("No scan has been run for this project." if not vulns["scanned_at"] else "")},
        "simulation_results": sims or "No simulations have been saved for this project.",
        "recovery_recommendations": [{"package": r["name"], "version": r["version"], "functionality": r["functionality"],
                                      "verified_candidates": r["verified_count"], "message": r["message"],
                                      "candidates": [{"name": c["name"], "label": c["label"],
                                                      "complexity": c["migration_complexity"]["level"],
                                                      "evidence": c["evidence"]} for c in r["candidates"]]}
                                     for r in rec["results"]],
        "complexity_analysis": COMPLEXITY,
        "limitations_and_assumptions": LIMITATIONS,
    }


def render_json(data: Dict[str, Any]) -> bytes:
    return json.dumps(data, indent=2, default=str).encode("utf-8")


def render_pdf(data: Dict[str, Any]) -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"DependenSee - {data['project']['name']}",
                            author="DependenSee")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], fontSize=18, textColor=colors.HexColor("#191B1F"), spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], fontSize=12, textColor=colors.HexColor("#315EAB"), spaceBefore=12, spaceAfter=4)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=8.5, leading=11.5, textColor=colors.HexColor("#191B1F"))
    small = ParagraphStyle("s", parent=body, fontSize=7.5, leading=10, textColor=colors.HexColor("#777D87"))
    cell = ParagraphStyle("c", parent=body, fontSize=7.5, leading=9.5)
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def table(rows: List[List[Any]], widths: List[float], header: bool = True) -> Table:
        data_rows = [[Paragraph(esc(c), cell) for c in r] for r in rows]
        t = Table(data_rows, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
        style = [("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#E7E9ED")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                 ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
        if header:
            style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F8F9FA")))
        t.setStyle(TableStyle(style))
        return t

    p = data["project"]
    S: List[Any] = [Paragraph("DependenSee - Analysis Report", h1),
                    Paragraph(f"{esc(p['name'])} &nbsp;|&nbsp; generated {esc(data['generated_at'])}", small), Spacer(1, 4)]
    S += [Paragraph("1. Project information", h2), table([
        ["Name", p["name"]], ["Source", p["source_type"]], ["Ecosystem(s)", ", ".join(p["ecosystems"])],
        ["Synthetic data", "Yes - fabricated demonstration data" if p["synthetic_data"] else "No"],
        ["Source files", ", ".join(p["sources"]) or "-"], ["Imported", p["imported_at"] or "-"]], [35, 135], header=False)]
    for w in p["import_warnings"][:8]:
        S.append(Paragraph("&bull; " + esc(w), small))
    ds = data["dependency_summary"]
    S += [Paragraph("2. Dependency summary", h2), table([["Metric", "Value"]] + [[k.replace("_", " "), v] for k, v in ds.items()], [80, 40])]
    gs = data["graph_statistics"]
    S += [Paragraph("3. Graph statistics", h2), table([["Metric", "Value"]] + [[k.replace("_", " "), v] for k, v in gs.items()
                                                                              if not isinstance(v, (list, dict))], [80, 40])]
    cd = data["cycle_detection"]
    S.append(Paragraph("4. Cycle detection", h2))
    if cd["has_cycles"]:
        S.append(Paragraph(f"{cd['cycle_count']} cycle(s) found{' (enumeration capped)' if cd['truncated'] else ''}.", body))
        for c in cd["cycles"][:12]:
            S.append(Paragraph("&bull; " + esc(c), small))
        if cd["suggested_edges_for_review"]:
            S.append(Paragraph("Edges suggested for manual review (nothing is modified automatically):", body))
            S.append(table([["Edge", "Type", "Cycles"]] + [[f"{e['source_label']} -> {e['target_label']}", e["dep_type"],
                                                             e["cycles_containing_edge"]] for e in cd["suggested_edges_for_review"]],
                           [110, 25, 25]))
    else:
        S.append(Paragraph("No circular dependencies were found in this graph.", body))
    S += [Paragraph("5. Critical package ranking", h2),
          Paragraph("Relative structural heuristic (0-100); not a failure probability. " + esc(data["critical_packages"]["formula"]["score"]), small),
          table([["#", "Package", "Score", "Direct", "Transitive", "Modules", "Critical"]] +
                [[r["rank"], f"{r['name']}@{r['version']}" if r["version"] else r["name"], r["score"], r["direct_dependents"],
                  r["transitive_dependents"], r["modules_affected"], "yes" if r["critical"] else ""]
                 for r in data["critical_packages"]["top"]], [8, 70, 18, 18, 22, 18, 16])]
    v = data["vulnerabilities"]
    S += [Paragraph("6. Vulnerability findings", h2),
          Paragraph(esc(f"Source: {v['source']} | status: {v['status']} | scanned at: {v['scanned_at'] or 'never'} | "
                        f"packages scanned: {v['packages_scanned']} | skipped: {v['packages_skipped']}"), small),
          Paragraph(esc(v["disclaimer"]), small)]
    if v["findings"]:
        S.append(table([["Package", "Advisory", "Severity", "Fixed in"]] + [
            [f"{f['package']}@{f['version']}", f["vuln_id"], f["severity"], ", ".join(f["fixed_versions"][:3]) or "-"]
            for f in v["findings"][:30]], [55, 50, 25, 40]))
    else:
        S.append(Paragraph(esc(v["message"] or "No findings recorded."), body))
    S.append(Paragraph("7. Simulation results", h2))
    sims = data["simulation_results"]
    if isinstance(sims, str):
        S.append(Paragraph(esc(sims), body))
    else:
        S.append(table([["Scenario", "Failed", "Affected", "Impact %", "Depth", "Critical"]] + [
            [s["scenario"] or "-", ", ".join(s["failed"]), s["metrics"]["total_potentially_affected"],
             s["metrics"]["impact_percent"], s["metrics"]["max_depth"], s["metrics"]["critical_affected"]] for s in sims],
            [45, 55, 18, 18, 14, 14]))
        S.append(Paragraph("Simulated results; project files are unchanged. 'Affected' = depends on a failed package.", small))
    S.append(Paragraph("8. Recovery recommendations", h2))
    if not data["recovery_recommendations"]:
        S.append(Paragraph("No package in this project has curated alternatives.", body))
    for r in data["recovery_recommendations"]:
        S.append(Paragraph(f"<b>{esc(r['package'])}</b> ({esc(r['functionality'])}) - {esc(r['message'])}", body))
        S.append(table([["Candidate", "Label", "Complexity", "Evidence"]] + [[c["name"], c["label"].replace("_", " "),
                                                                           c["complexity"], c["evidence"]] for c in r["candidates"]],
                       [38, 32, 20, 80]))
    S.append(Paragraph("9. Complexity analysis", h2))
    S.append(table([["Algorithm", "Time", "Space", "Used for"]] + [[c["algorithm"], c["time"], c["space"], c["used_for"]]
                                                                for c in data["complexity_analysis"]], [62, 42, 28, 38]))
    S.append(Paragraph("10. Limitations and assumptions", h2))
    for l in data["limitations_and_assumptions"]:
        S.append(Paragraph("&bull; " + esc(l), body))
    doc.build(S)
    return buf.getvalue()


def generate_report(db: Session, pg: ProjectGraph, fmt: str) -> m.GeneratedReport:
    if fmt not in ("json", "pdf"):
        raise Invalid("format must be 'json' or 'pdf'")
    data = build_report(db, pg)
    content = render_json(data) if fmt == "json" else render_pdf(data)
    safe = "".join(c if c.isalnum() or c in "-_" else "-" for c in pg.project["name"])[:60] or "project"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    row = m.GeneratedReport(project_id=pg.project["id"], format=fmt, filename=f"dependensee-{safe}-{stamp}.{fmt}",
                            content=content, size=len(content))
    db.add(row)
    db.add(m.AnalysisHistory(project_id=pg.project["id"], kind="report", summary=f"Generated {fmt.upper()} report",
                             details={"filename": row.filename, "size": len(content)}))
    db.commit()
    return row


def list_reports(db: Session, project_id: int) -> List[Dict[str, Any]]:
    rows = db.scalars(select(m.GeneratedReport).where(m.GeneratedReport.project_id == project_id)
                      .order_by(m.GeneratedReport.id.desc()).limit(50)).all()
    return [{"id": r.id, "format": r.format, "filename": r.filename, "size": r.size,
             "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]


def get_report(db: Session, project_id: int, report_id: int) -> m.GeneratedReport:
    r = db.get(m.GeneratedReport, report_id)
    if r is None or r.project_id != project_id:
        raise NotFound(f"report {report_id} not found")
    return r
