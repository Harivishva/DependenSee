"""Schema, migration and integrity checks."""
import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.database import models as m
from app.database import session as dbsession
from app.parsers.ingest import ingest_files
from app.services.project_graph import save_parsed_project

BACKEND = Path(__file__).resolve().parents[2]


def test_expected_tables_and_indexes(db):
    insp = inspect(dbsession.get_engine())
    assert set(insp.get_table_names()) >= {"projects", "packages", "dependency_edges", "simulation_scenarios",
                                           "simulation_results", "vulnerability_findings", "recovery_recommendations",
                                           "analysis_history", "generated_reports"}
    idx = {i["name"] for i in insp.get_indexes("packages")}
    assert "ix_packages_project_name" in idx and "ix_packages_project_id" in idx
    fks = {fk["referred_table"] for fk in insp.get_foreign_keys("dependency_edges")}
    assert fks == {"projects", "packages"}


def test_cascade_delete_removes_everything(client, load_sample, db):
    pid = load_sample("small-web-app")["id"]
    client.post(f"/api/projects/{pid}/simulate", json={"failed": ["lodash"], "save": True})
    client.post(f"/api/projects/{pid}/reports", json={"format": "json"})
    assert client.delete(f"/api/projects/{pid}").status_code == 204
    assert client.get(f"/api/projects/{pid}").status_code == 404
    s = dbsession.SessionFactory()
    try:
        for model in (m.Package, m.DependencyEdge, m.SimulationScenario, m.SimulationResult, m.GeneratedReport,
                      m.AnalysisHistory):
            assert s.scalars(select(model)).first() is None, model.__name__
    finally:
        s.close()


def test_foreign_keys_enforced_on_sqlite(db):
    db.add(m.Package(project_id=999, key="x", name="x", ecosystem="npm"))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()


def test_import_is_atomic_on_failure(db):
    parsed = ingest_files([("package.json", b'{"name":"ok","dependencies":{"a":"1.0.0"}}')], "ok")
    parsed.edges[0].source = "missing-package-key"          # corrupt the model => KeyError mid-transaction
    with pytest.raises(KeyError):
        save_parsed_project(db, parsed, name="broken", source_type="upload")
    assert db.scalars(select(m.Project)).first() is None and db.scalars(select(m.Package)).first() is None


def test_alembic_upgrade_and_downgrade_on_fresh_database(tmp_path):
    env = {**os.environ, "DEPENDENSEE_DATABASE_URL": f"sqlite:///{(tmp_path / 'm.db').as_posix()}"}
    run = lambda *a: subprocess.run([sys.executable, "-m", "alembic", *a], cwd=BACKEND, env=env,
                                    capture_output=True, text=True, timeout=120)
    up = run("upgrade", "head")
    assert up.returncode == 0, up.stderr
    check = run("current")
    assert "0001" in (check.stdout + check.stderr)
    assert run("downgrade", "base").returncode == 0
