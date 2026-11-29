import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.database import session as dbsession
from app.main import create_app
from app.services.project_graph import invalidate

SAMPLES = Path(__file__).resolve().parents[3] / "sample-projects"


@pytest.fixture()
def client():
    dbsession.configure("sqlite://")           # fresh in-memory database per test
    dbsession.init_db()
    invalidate()
    with TestClient(create_app()) as c:
        yield c


@pytest.fixture()
def db():
    dbsession.configure("sqlite://")
    dbsession.init_db()
    invalidate()
    s = dbsession.SessionFactory()
    yield s
    s.close()


@pytest.fixture()
def load_sample(client):
    def _load(key):
        r = client.post(f"/api/samples/{key}/load")
        assert r.status_code == 201, r.text
        return r.json()
    return _load


def sample_bytes(key, filename):
    return (SAMPLES / key / filename).read_bytes()
