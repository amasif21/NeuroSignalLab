from pathlib import Path
import shutil
import subprocess

import pytest


def test_generated_and_private_paths_are_ignored():
    root = Path(__file__).resolve().parents[1]
    if not shutil.which("git") or not (root / ".git").exists():
        pytest.skip("Git checkout required for repository hygiene check")
    paths = [
        "workspace/recordings/S001R04.edf", "workspace/anything.csv",
        "recordings/source.txt", "artifacts/result.json", "temp/data.bin",
        "sample.EDF", "sample.edf.event", "results.npz", "model.joblib",
        "local.sqlite", "local.sqlite-wal", "local.sqlite-shm", "local.db-journal",
        ".env", ".env.local", "private.env", "secrets/token.txt", "private.key",
        ".venv/pyvenv.cfg", ".venv-test/pyvenv.cfg", ".pytest_cache/state",
        "src/neurosignal_lab/__pycache__/config.cpython-311.pyc",
        "build/output", "dist/package.whl", ".dist/local", "server.log",
    ]
    result = subprocess.run(
        ["git", "check-ignore", "--no-index", "--stdin", "-z"], cwd=root,
        input="\0".join(paths).encode() + b"\0", capture_output=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert set(result.stdout.decode().rstrip("\0").split("\0")) == set(paths)
