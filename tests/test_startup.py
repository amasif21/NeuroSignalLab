"""Verify the installed package and real server, without external networking."""

from contextlib import contextmanager
from importlib.metadata import version
import json
import os
import socket
import subprocess
import sys
import time
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest


def clean_environment():
    return {
        key: value for key, value in os.environ.items()
        if not key.startswith("NEUROSIGNAL_") and key != "PYTHONPATH"
    }


def process_options():
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


@contextmanager
def running_server(tmp_path, arguments=None):
    """Retry only bind conflicts; retain diagnostics for every attempt."""
    for attempt in range(3):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = clean_environment()
        env["NEUROSIGNAL_PORT"] = str(port)
        url = f"http://127.0.0.1:{port}"
        log_path = tmp_path / f"server-{attempt}.log"
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen(
                [sys.executable, *(arguments or ["-m", "neurosignal_lab"])],
                cwd=tmp_path, env=env, stdout=log, stderr=log, **process_options(),
            )
            try:
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    logs = log_path.read_text(encoding="utf-8")
                    if process.poll() is not None:
                        # POSIX EADDRINUSE / Windows WSAEADDRINUSE. Do not hide other failures.
                        conflict = any(message in logs.lower() for message in (
                            "address already in use", "only one usage of each socket address",
                        ))
                        if conflict and attempt < 2:
                            break
                        pytest.fail(f"Server exited before startup:\n{logs}")
                    if f"Uvicorn running on {url} " in logs:
                        # Wait for our child to bind before querying; another process
                        # that wins the port-selection race must not satisfy this test.
                        yield url, log_path
                        return
                    time.sleep(0.1)
                else:
                    pytest.fail(f"Server did not start within 20 seconds:\n{logs}")
            finally:
                # Process cleanup only; this does not claim to test Ctrl+C shutdown.
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)


@pytest.mark.integration
def test_real_server_starts_from_outside_repository(tmp_path):
    opener = build_opener(ProxyHandler({}))
    with running_server(tmp_path) as (url, log_path):
        with opener.open(f"{url}/api/v1/health", timeout=3) as response:
            body = json.load(response)
            request_id = response.headers["X-Request-ID"]
        assert body == {
            "status": "ok", "name": "NeuroSignal Lab", "version": version("neurosignal-lab"),
        }
        with pytest.raises(HTTPError) as caught:
            opener.open(Request(f"{url}/api/v1/health", headers={"Host": "untrusted.example"}), timeout=3)
        with caught.value as response:
            assert response.code == 400
            assert response.read() == b"Invalid host header"
    logs = log_path.read_text(encoding="utf-8")
    assert "NeuroSignal Lab starting" in logs
    assert request_id in logs
    assert not (tmp_path / "workspace").exists()


@pytest.mark.integration
def test_real_server_owns_the_traceback_and_preserves_request_correlation(tmp_path):
    # Add a failure route only in this subprocess's test app. The actual launcher,
    # logging configuration, middleware, error handlers, and Uvicorn are unchanged.
    script = """
import neurosignal_lab.api.app as api
from neurosignal_lab.cli import main
original_factory = api.create_app
def test_factory():
    app = original_factory()
    @app.get('/test/crash')
    async def crash():
        raise RuntimeError('diagnostic-test-failure')
    return app
api.create_app = test_factory
main()
"""
    opener = build_opener(ProxyHandler({}))
    with running_server(tmp_path, ["-c", script]) as (url, log_path):
        with pytest.raises(HTTPError) as caught:
            opener.open(f"{url}/test/crash", timeout=3)
        with caught.value as response:
            assert response.code == 500
            body = json.load(response)
            request_id = response.headers["X-Request-ID"]
        assert body["error"]["code"] == "internal_error"
        assert body["error"]["request_id"] == request_id
        assert "diagnostic-test-failure" not in json.dumps(body)
        note = f"NeuroSignal Lab request_id={request_id}"
        # The response may arrive before Uvicorn has finished writing its diagnostic.
        deadline = time.monotonic() + 5
        while note not in log_path.read_text(encoding="utf-8"):
            if time.monotonic() >= deadline:
                pytest.fail(log_path.read_text(encoding="utf-8"))
            time.sleep(0.05)
    logs = log_path.read_text(encoding="utf-8")
    assert logs.count(f"HTTP request_id={request_id} method=GET status=500") == 1
    assert logs.count("Exception in ASGI application") == 1
    assert logs.count("RuntimeError: diagnostic-test-failure") == 1
    assert logs.count("Traceback (most recent call last)") == 1
    assert logs.count(note) == 1


@pytest.mark.integration
def test_invalid_configuration_fails_before_server_start(tmp_path):
    env = clean_environment()
    env["NEUROSIGNAL_PORT"] = "private-invalid-value"
    result = subprocess.run(
        [sys.executable, "-m", "neurosignal_lab"], cwd=tmp_path, env=env,
        capture_output=True, text=True, timeout=10, **process_options(),
    )
    assert result.returncode == 2
    assert "Configuration error" in result.stderr
    assert "NEUROSIGNAL_PORT" in result.stderr
    assert "Traceback" not in result.stderr
    assert "private-invalid-value" not in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_installed_console_entry_point():
    from importlib.metadata import distribution

    entries = distribution("neurosignal-lab").entry_points
    entry = next(item for item in entries if item.name == "neurosignal-lab")
    assert entry.group == "console_scripts"
    assert callable(entry.load())
