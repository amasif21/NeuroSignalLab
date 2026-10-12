"""Exercise actual frontend rendering logic without adding browser dependencies."""

from pathlib import Path
import shutil
import subprocess

import pytest


def test_recorded_results_frontend_contracts():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node.js is required for the optional frontend contract test")
    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [node, str(root / "tests/frontend/results.cjs"),
         str(root / "src/neurosignal_lab/api/static/app.js")],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
