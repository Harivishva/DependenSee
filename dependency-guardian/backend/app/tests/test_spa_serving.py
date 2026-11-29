"""The API also serves the built frontend; unknown API paths must still return JSON errors."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.database import session as dbsession
from app.main import create_app


@pytest.fixture()
def spa_client(tmp_path, monkeypatch):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html><body>SPA</body></html>")
    (dist / "favicon.svg").write_text("<svg/>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    (tmp_path / "secret.txt").write_text("top secret")
    monkeypatch.setattr(get_settings(), "frontend_dist", dist)
    dbsession.configure("sqlite://")
    dbsession.init_db()
    with TestClient(create_app()) as c:
        yield c


def test_browser_routes_fall_back_to_index(spa_client):
    for path in ("/", "/explorer", "/simulator", "/some/deep/link"):
        r = spa_client.get(path)
        assert r.status_code == 200 and "SPA" in r.text


def test_static_files_are_served_and_traversal_is_blocked(spa_client):
    assert spa_client.get("/favicon.svg").text == "<svg/>"
    assert spa_client.get("/assets/app.js").status_code == 200
    r = spa_client.get("/..%2Fsecret.txt")
    assert "top secret" not in r.text
    r = spa_client.get("/%2e%2e/secret.txt")
    assert "top secret" not in r.text


def test_api_misses_stay_json(spa_client):
    r = spa_client.get("/api/nope")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    r = spa_client.post("/api/samples/..%2F..%2Fetc/load")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert spa_client.get("/api/health").json()["status"] == "ok"
    assert spa_client.get("/openapi.json").status_code == 200
