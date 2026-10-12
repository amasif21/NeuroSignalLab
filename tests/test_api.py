from importlib.metadata import version
import logging
from uuid import UUID

from fastapi import HTTPException
from fastapi.testclient import TestClient
import pytest

from neurosignal_lab.api.app import create_app
from neurosignal_lab.config import Settings


@pytest.fixture
def app(tmp_path):
    return create_app(Settings(workspace=tmp_path / "workspace"))


def assert_error(response, status, code):
    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    error = response.json()["error"]
    assert set(error) == {"code", "message", "request_id"}
    assert error["code"] == code
    assert error["request_id"] == response.headers["x-request-id"]
    assert UUID(error["request_id"]).version == 4


def test_health_and_lifespan(app, caplog):
    with caplog.at_level(logging.INFO, logger="neurosignal_lab.api"):
        with TestClient(app, base_url="http://127.0.0.1") as client:
            response = client.get("/api/v1/health")
        assert response.json() == {
            "status": "ok", "name": "NeuroSignal Lab", "version": version("neurosignal-lab")
        }
        assert response.status_code == 200
        assert "NeuroSignal Lab starting" in caplog.text
        assert "NeuroSignal Lab stopped" in caplog.text
        assert response.headers["x-request-id"] in caplog.text


def test_request_ids_are_generated_and_unique(app):
    with TestClient(app, base_url="http://127.0.0.1") as client:
        first = client.get("/api/v1/health", headers={"X-Request-ID": "untrusted-value"})
        second = client.get("/api/v1/health")
    first_id = first.headers["x-request-id"]
    assert UUID(first_id).version == 4
    assert first_id != second.headers["x-request-id"]


def test_only_current_capability_is_documented(app):
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
    assert set(response.json()["paths"]) == {
        "/api/v1/health", "/api/v1/recordings", "/api/v1/recordings/{recording_id}",
        "/api/v1/dataset-versions/{version_id}",
        "/api/v1/recordings/{recording_id}/waveform",
        "/api/v1/recordings/{recording_id}/analysis",
        "/api/v1/experiments", "/api/v1/experiments/{experiment_id}",
    }
    assert response.json()["info"]["version"] == version("neurosignal-lab")


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/api/v1/signals", "/missing"])
def test_unimplemented_routes_return_safe_404(app, path):
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert_error(client.get(path), 404, "http_404")


def test_wrong_method_preserves_allow_header(app):
    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.post("/api/v1/health")
    assert_error(response, 405, "http_405")
    assert "GET" in response.headers["allow"]


def test_validation_errors_do_not_echo_inputs(app):
    # Test-only route; the shipped API does not expose failure/testing endpoints.
    @app.get("/test/validate")
    def validate(count: int):
        return {"count": count}

    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/test/validate", params={"count": "private-value"})
    assert_error(response, 422, "invalid_request")
    assert "private-value" not in response.text


def test_http_exception_details_are_not_exposed(app):
    @app.get("/test/http-error")
    def fail():
        raise HTTPException(status_code=400, detail="private-value")

    with TestClient(app, base_url="http://127.0.0.1") as client:
        response = client.get("/test/http-error")
    assert_error(response, 400, "http_400")
    assert "private-value" not in response.text


def test_unexpected_error_logs_one_safe_outcome_without_a_traceback(app, caplog):
    @app.get("/test/crash")
    def fail():
        raise RuntimeError("private-internal-detail")

    with caplog.at_level(logging.ERROR, logger="neurosignal_lab.api"):
        with TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False) as client:
            response = client.get("/test/crash")
    assert_error(response, 500, "internal_error")
    assert "private-internal-detail" not in response.text
    assert "Traceback" not in response.text
    assert response.headers["x-request-id"] in caplog.text
    outcomes = [record for record in caplog.records
                if response.headers["x-request-id"] in record.getMessage()]
    assert len(outcomes) == 1
    assert "method=GET status=500" in outcomes[0].getMessage()
    assert outcomes[0].exc_info is None
    assert "private-internal-detail" not in caplog.text
    assert app.debug is False


@pytest.mark.parametrize("host", ["127.0.0.1", "127.0.0.1:8000", "localhost", "localhost:8123"])
def test_supported_hosts_are_accepted(app, host):
    with TestClient(app, base_url="http://127.0.0.1") as client:
        assert client.get("/api/v1/health", headers={"Host": host}).status_code == 200


@pytest.mark.parametrize("host", [
    "untrusted.example", "localhost.evil.example", "evil.localhost", "www.localhost",
    "192.168.1.10", "0.0.0.0", "[::1]", "testserver", "",
])
def test_other_hosts_are_rejected_with_a_correlated_outcome(app, caplog, host):
    with caplog.at_level(logging.INFO, logger="neurosignal_lab.api"):
        with TestClient(app, base_url="http://127.0.0.1") as client:
            response = client.get("/api/v1/health", headers={"Host": host})
    assert response.status_code == 400
    # TrustedHostMiddleware rejects before routing, using its standard safe text.
    assert response.text == "Invalid host header"
    request_id = response.headers["x-request-id"]
    assert UUID(request_id).version == 4
    assert f"request_id={request_id} method=GET status=400" in caplog.text


def test_request_logs_do_not_include_path_query_or_body(app, caplog):
    with caplog.at_level(logging.INFO, logger="neurosignal_lab.api"):
        with TestClient(app, base_url="http://127.0.0.1") as client:
            client.post("/private-path?token=private-query", json={"value": "private-body"})
    assert "private-path" not in caplog.text
    assert "private-query" not in caplog.text
    assert "private-body" not in caplog.text


def test_factory_isolated_and_does_not_create_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    first, second = create_app(), create_app()
    assert first is not second
    assert first.state is not second.state
    assert list(tmp_path.iterdir()) == []
