import json
import os
import subprocess
import sys
import pytest

from fastapi.testclient import TestClient

from neurosignal_lab.api.app import create_app
from neurosignal_lab.config import Settings
from neurosignal_lab.services import RecordingService


def test_readonly_catalog_api_and_no_local_path_access(edf_factory, tmp_path):
    workspace = tmp_path / "workspace"
    service = RecordingService(workspace)
    record = service.import_edf(edf_factory())
    snapshot = service.create_version("sample", [record.recording_id])
    with TestClient(create_app(Settings(workspace=workspace)), base_url="http://127.0.0.1") as client:
        assert client.get("/api/v1/recordings").json()[0]["recording_id"] == record.recording_id
        response = client.get(f"/api/v1/recordings/{record.recording_id}")
        assert response.status_code == 200
        assert response.json()["metadata"]["channels"][0]["original_label"] == "C3"
        assert str(tmp_path) not in response.text
        assert client.get(f"/api/v1/dataset-versions/{snapshot['version_id']}").json() == snapshot
        for path in ["/api/v1/recordings/missing", "/api/v1/dataset-versions/missing", "/api/v1/recordings/..%2Fsecret"]:
            assert client.get(path).status_code == 404
        for query in ["limit=0", "limit=101", "offset=-1", "limit=private"]:
            result = client.get("/api/v1/recordings?" + query)
            assert result.status_code == 422
            assert result.json()["error"]["code"] == "invalid_request"
        for method in ["post", "put", "patch", "delete"]:
            assert getattr(client, method)("/api/v1/recordings").status_code == 405
        assert client.options("/api/v1/recordings", headers={"Origin": "https://untrusted.example",
                             "Access-Control-Request-Method": "POST"}).status_code == 405
        assert client.get("/api/v1/recordings", headers={"Host": "evil.example"}).status_code == 400


def test_cli_import_version_and_safe_failure(edf_factory, tmp_path):
    source = edf_factory()
    env = {k: v for k, v in os.environ.items() if not k.startswith("NEUROSIGNAL_") and k != "PYTHONPATH"}
    env["NEUROSIGNAL_WORKSPACE"] = str(tmp_path / "workspace")

    def run(*args):
        return subprocess.run([sys.executable, "-m", "neurosignal_lab", *args],
                              cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30)
    result = run("import-edf", str(source))
    assert result.returncode == 0, result.stderr
    imported = json.loads(result.stdout)
    result = run("create-version", "development", imported["recording_id"])
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["dataset_name"] == "development"
    result = run("import-edf", str(tmp_path / "missing.edf"))
    assert result.returncode == 2
    assert "Traceback" not in result.stderr


@pytest.mark.parametrize("failure", ["corrupt_catalog", "unsafe_workspace"])
def test_expected_cli_storage_failures_are_safe(edf_factory, tmp_path, failure):
    source = edf_factory()
    workspace = tmp_path / "workspace"
    if failure == "corrupt_catalog":
        workspace.mkdir()
        (workspace / "catalog.sqlite3").write_bytes(b"not a database")
    else:
        outside = tmp_path / "outside"
        outside.mkdir()
        try:
            workspace.symlink_to(outside, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            subprocess.run(["cmd", "/c", "mklink", "/J", str(workspace), str(outside)],
                           capture_output=True, check=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith("NEUROSIGNAL_")}
    env["NEUROSIGNAL_WORKSPACE"] = str(workspace)
    args = [sys.executable, "-m", "neurosignal_lab", "import-edf", str(source)]
    result = subprocess.run(args, env=env, cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 2
    assert "Import/catalog error:" in result.stderr
    assert "Traceback" not in result.stderr
    if failure == "unsafe_workspace":
        assert "links or junctions" in result.stderr
        assert list(outside.iterdir()) == []
    else:
        env["NEUROSIGNAL_LOG_LEVEL"] = "DEBUG"
        debug = subprocess.run(args, env=env, cwd=tmp_path, capture_output=True, text=True, timeout=30)
        assert debug.returncode == 2
        assert debug.stderr.count("Local command failure") == 1
        assert "sqlite3.DatabaseError" in debug.stderr


def test_catalog_failure_keeps_safe_api_error_behavior(tmp_path):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "catalog.sqlite3").write_bytes(b"not a database")
    with TestClient(create_app(Settings(workspace=workspace)), base_url="http://127.0.0.1",
                    raise_server_exceptions=False) as client:
        result = client.get("/api/v1/recordings")
    assert result.status_code == 500
    assert result.json()["error"]["code"] == "internal_error"
    assert result.json()["error"]["request_id"] == result.headers["x-request-id"]
    assert "Traceback" not in result.text and str(tmp_path) not in result.text
