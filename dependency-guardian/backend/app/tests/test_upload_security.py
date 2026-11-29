import io
import json
import stat
import zipfile

import pytest

from app.parsers.ingest import MAX_FILE_BYTES, read_zip_safely
from app.parsers.model import ParseError


def make_zip(entries, symlink=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in entries.items():
            z.writestr(name, data)
        if symlink:
            info = zipfile.ZipInfo(symlink)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, "/etc/passwd")
    return buf.getvalue()


@pytest.mark.parametrize("name", ["../evil.json", "a/../../evil.json", "/abs/package.json", "C:/x/package.json",
                                  "..\\evil\\package.json"])
def test_zip_path_traversal_rejected(name):
    with pytest.raises(ParseError) as exc:
        read_zip_safely(make_zip({name: "{}"}))
    assert "unsafe path" in str(exc.value)


def test_zip_symlink_rejected():
    with pytest.raises(ParseError) as exc:
        read_zip_safely(make_zip({"package.json": "{}"}, symlink="link"))
    assert "symbolic link" in str(exc.value)


def test_zip_executable_content_rejected():
    with pytest.raises(ParseError):
        read_zip_safely(make_zip({"package.json": "{}", "tools/run.exe": "MZ"}))


def test_zip_bomb_rejected_by_ratio():
    with pytest.raises(ParseError) as exc:
        read_zip_safely(make_zip({"package.json": "{}", "big.txt": "0" * (60 * 1024 * 1024)}))
    assert "zip bomb" in str(exc.value) or "uncompressed" in str(exc.value)


def test_zip_oversized_manifest_rejected():
    with pytest.raises(ParseError):
        read_zip_safely(make_zip({"package.json": "x" * (MAX_FILE_BYTES + 10)}))


def test_not_a_zip():
    with pytest.raises(ParseError):
        read_zip_safely(b"not a zip at all")


def test_zip_only_manifests_are_read_and_ignored_dirs_skipped():
    out = read_zip_safely(make_zip({"package.json": "{}", "src/app.js": "alert(1)", "node_modules/x/package.json": "{}"}))
    assert [n for n, _ in out] == ["package.json"]


# ------------------------------------------------------------------ via the HTTP API
def test_api_upload_valid_manifest(client):
    r = client.post("/api/projects/upload", files=[("files", ("package.json", json.dumps(
        {"name": "up", "dependencies": {"left-pad": "^1.3.0"}}), "application/json"))], data={"name": "My Upload"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["name"] == "My Upload" and body["package_count"] == 1 and body["source_type"] == "upload"
    assert body["scannable"] is True


def test_api_upload_errors_are_structured_and_do_not_leak_paths(client):
    r = client.post("/api/projects/upload", files=[("files", ("package.json", "{broken", "application/json"))])
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "invalid_input" and "package.json" in err["message"]
    assert "Users" not in r.text and "Traceback" not in r.text and ".py" not in r.text


def test_api_upload_unsupported_file(client):
    r = client.post("/api/projects/upload", files=[("files", ("notes.txt", "hi", "text/plain"))])
    assert r.status_code == 422 and "Supported" in r.json()["error"]["message"]


def test_api_upload_traversal_zip(client):
    r = client.post("/api/projects/upload", files=[("files", ("x.zip", make_zip({"../../evil/package.json": "{}"}), "application/zip"))])
    assert r.status_code == 422 and "unsafe path" in r.json()["error"]["message"]


def test_api_upload_executable_filename(client):
    r = client.post("/api/projects/upload", files=[("files", ("setup.exe", b"MZ", "application/octet-stream"))])
    assert r.status_code == 422


def test_unknown_project_is_404_with_envelope(client):
    r = client.get("/api/projects/999/graph")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_security_headers_and_cors(client):
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"
    evil = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in evil.headers


def test_sample_key_path_traversal_blocked(client):
    assert client.post("/api/samples/..%2F..%2Fetc/load").status_code == 404
    assert client.post("/api/samples/nope/load").status_code == 404
