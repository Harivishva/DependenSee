def test_health_and_samples(client):
    assert client.get("/api/health").json()["status"] == "ok"
    keys = {s["key"] for s in client.get("/api/samples").json()}
    assert keys == {"small-web-app", "enterprise-suite", "problematic-network"}


def test_load_every_sample_and_read_graph(client, load_sample):
    for key in ("small-web-app", "enterprise-suite", "problematic-network"):
        p = load_sample(key)
        g = client.get(f"/api/projects/{p['id']}/graph").json()
        assert len(g["nodes"]) > 10 and len(g["edges"]) > 10
        assert g["root"] == p["root_key"]
