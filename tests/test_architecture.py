"""Small import guardrails, including future scientific modules when they arrive."""

import ast
from importlib.util import resolve_name
from pathlib import Path
import subprocess
import sys

import neurosignal_lab
import pytest

PACKAGE = Path(neurosignal_lab.__file__).parent
SCIENCE = {"domain", "ingestion", "datasets", "processing", "spectral", "features", "samples", "ml"}
WEB = {"fastapi", "starlette", "pydantic", "uvicorn"}
DATABASE = {"sqlite3", "sqlalchemy", "sqlmodel"}


def imported_modules(source, relative):
    package = ".".join(("neurosignal_lab", *relative.parts[:-1]))
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level:
                module = resolve_name("." * node.level + module, package)
            yield module
            yield from (f"{module}.{alias.name}" for alias in node.names)


def dependency_allowed(relative, module):
    """Rules for layers, not exemptions based on a file's basename."""
    parts = module.split(".")
    external = parts[0]
    local = parts[1] if external == "neurosignal_lab" and len(parts) > 1 else None
    layer = relative.parts[0].removesuffix(".py")
    if relative.as_posix() in {"__init__.py", "config.py", "logging_config.py"}:
        return external in sys.stdlib_module_names
    if relative == Path("cli.py"):
        return True
    if external in WEB and layer != "api":
        return False
    if external in DATABASE and layer != "storage":
        return False
    if local == "api" and layer != "api":
        return False
    if local == "cli" and relative != Path("__main__.py"):
        return False
    if layer in SCIENCE and local in {"storage", "services", "experiments", "__main__"}:
        return False
    if layer == "storage" and local in {"services", "experiments", "__main__"}:
        return False
    if layer == "ingestion" and local == "datasets":
        return False
    if layer == "api" and local in {"storage", "ingestion", "datasets"}:
        return False
    return True


def test_repository_dependencies_respect_layers():
    for path in PACKAGE.rglob("*.py"):
        relative = path.relative_to(PACKAGE)
        for module in imported_modules(path.read_text(encoding="utf-8"), relative):
            assert dependency_allowed(relative, module), (relative, module)


@pytest.mark.parametrize(("path", "source"), [
    ("storage/recordings.py", "import sqlite3"),
    ("api/app.py", "from fastapi import FastAPI\nfrom starlette.requests import Request"),
    ("api/app.py", "from pydantic import BaseModel"),
    ("processing/filter.py", "import numpy\nfrom scipy import signal"),
    ("services/importing.py", "from neurosignal_lab.storage import recordings"),
    ("cli.py", "import uvicorn\nfrom neurosignal_lab.api.app import create_app"),
    ("__main__.py", "from neurosignal_lab.cli import main"),
    ("ingestion/edf.py", "import mne\nfrom neurosignal_lab.domain import Channel"),
    ("datasets/eegmmidb.py", "from neurosignal_lab.domain import DatasetIdentity"),
    ("api/app.py", "from neurosignal_lab.services import RecordingService"),
])
def test_permitted_dependencies(path, source):
    relative = Path(path)
    assert all(dependency_allowed(relative, module)
               for module in imported_modules(source, relative))


@pytest.mark.parametrize(("path", "source"), [
    ("processing/filter.py", "from fastapi import Request"),
    ("features/power.py", "from starlette.requests import Request"),
    ("ml/train.py", "import sqlite3"),
    ("domain.py", "from pydantic import BaseModel"),
    ("ingestion/edf.py", "from neurosignal_lab.storage import recordings"),
    ("datasets/eegmmidb.py", "from .. import api"),
    ("processing/filter.py", "from ..storage.recordings import RecordingRow"),
    ("features/power.py", "from ..api.schemas import RequestSchema"),
    ("ml/train.py", "from neurosignal_lab.services import training"),
    ("ml/train.py", "from neurosignal_lab.experiments import runner"),
    ("storage/recordings.py", "from fastapi import HTTPException"),
    ("api/app.py", "import sqlite3"),
    ("services/importing.py", "from fastapi import HTTPException"),
    ("processing/cli.py", "import uvicorn"),
    ("storage/cli.py", "from neurosignal_lab.api.app import create_app"),
    ("features/power.py", "from ..cli import main"),
    ("features/power.py", "from ..__main__ import main"),
    ("ingestion/edf.py", "from neurosignal_lab.datasets.eegmmidb import interpret"),
    ("api/app.py", "from neurosignal_lab.ingestion.edf import inspect_edf"),
    ("api/app.py", "from neurosignal_lab.storage import Catalog"),
])
def test_forbidden_dependencies(path, source):
    # Parse snippets in memory; no hypothetical application modules are created.
    relative = Path(path)
    assert any(not dependency_allowed(relative, module)
               for module in imported_modules(source, relative))


def test_foundations_import_without_third_party_packages(tmp_path):
    # -S omits site packages, so editable-install discovery is unavailable here.
    # This explicit path is only for this dependency-isolation probe, not pytest.
    probe = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "import neurosignal_lab; "
        "from neurosignal_lab.config import Settings; "
        "import neurosignal_lab.logging_config; "
        "assert Settings.from_env({}).port == 8000"
    )
    result = subprocess.run(
        [sys.executable, "-S", "-c", probe, str(PACKAGE.parent)],
        cwd=tmp_path, capture_output=True, text=True, timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert list(tmp_path.iterdir()) == []
