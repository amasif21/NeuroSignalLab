# NeuroSignal Lab

A research-oriented EEG signal-processing and machine-learning workbench under
development. **Only Phase 1 (application foundations) exists.** This is educational
and research software, not a clinical diagnostic system or medical device.

## Current capabilities

- Installable Python package and a local FastAPI application.
- A health endpoint and machine-readable OpenAPI schema.
- Validated port/log settings, console logging, request IDs, and safe API errors.
- Automated configuration, API, architecture, and real-server startup tests.

There is no EEG import, database, recording workspace, scientific processing,
visualization, PSD/FFT, features, ML, evaluation, or experiment tracking yet.
The planned first case study is EEGMMIDB left/right fist motor imagery across
unseen participants, pending actual-file validation and methodological approval.

## Development setup (Windows PowerShell)

Use Python 3.11 or newer. Phase 1 is verified on Python 3.11; newer interpreters
are allowed by package metadata but are not claimed to have been tested.
From the repository root:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -c requirements-dev.lock -e ".[dev]"
.\.venv\Scripts\python.exe -m pip check
```

If `py -3.11` is unavailable, use the absolute path to a working Python 3.11+
interpreter. No activation or PowerShell execution-policy change is necessary.
Always use the virtual environment's Python for subsequent commands.

`-e` installs the package in editable mode: edits under `src/` are reflected in
the installed package. `[dev]` adds pytest and HTTPX2 (the current Starlette test-client
dependency). The constraints file records the exact dependency versions verified
for this phase. It is a Windows/Python 3.11 environment snapshot, not a universal
cross-platform lock or a hash-verified supply-chain lock.

The runtime dependencies are FastAPI, Pydantic/Starlette (directly used by the API),
and Uvicorn (the HTTP server). Scientific libraries will be added when used by an
authorized phase. SQLite needs no external package, and no database is created yet.

## Run locally

```powershell
.\.venv\Scripts\python.exe -m neurosignal_lab
```

Alternatively run `.\.venv\Scripts\neurosignal-lab.exe`.
The supported launcher uses one process and binds to `127.0.0.1` only. Stop it with
Ctrl+C. There is no automatic reload, remote binding option, or background job queue.
HTTP hostnames are restricted to `127.0.0.1` and `localhost` (with an optional port).
Other hosts receive Starlette's plain-text 400 response and a request ID header.
This is hostname validation, not authentication or browser-origin validation.
An origin policy must be designed before state-changing endpoints are introduced;
none are implemented in Phase 1.

Open <http://127.0.0.1:8000/api/v1/health> or query it:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Expected body:

```json
{"status":"ok","name":"NeuroSignal Lab","version":"0.1.0"}
```

This reports API liveness only. It does not validate EEG data or claim scientific
readiness. `/openapi.json` describes the API. `/`, `/docs`, and `/redoc` return 404:
there is no frontend yet, and interactive docs are disabled to avoid their default
remote CDN dependencies. API requests require no internet access after installation.

## Operational configuration

| Environment variable | Default | Accepted values |
| --- | --- | --- |
| `NEUROSIGNAL_PORT` | `8000` | Integer 1–65535 |
| `NEUROSIGNAL_LOG_LEVEL` | `INFO` | DEBUG, INFO, WARNING, ERROR, CRITICAL; case insensitive |

```powershell
$env:NEUROSIGNAL_PORT = "8001"
$env:NEUROSIGNAL_LOG_LEVEL = "DEBUG"
.\.venv\Scripts\python.exe -m neurosignal_lab
```

Remove these overrides with `Remove-Item Env:NEUROSIGNAL_PORT` and
`Remove-Item Env:NEUROSIGNAL_LOG_LEVEL` when finished. Settings are read at launch,
not import time. `.env` files are not automatically loaded. Invalid settings stop
startup with an understandable message and exit code 2. If a valid port is occupied,
stop the other process yourself or select another port; the server will not silently
choose a different port.

Logs go to the console (stderr), with local timestamps. Responses carry a generated
`X-Request-ID`; JSON error bodies contain the same ID. Request-outcome logs omit URLs,
query strings, bodies, and client-provided request IDs. The application logs outcomes,
including unexpected 500 errors; Uvicorn owns unexpected-exception tracebacks.
An exception note includes the request ID so the traceback and response can be matched
without logging the traceback twice. Traces never appear in API responses and may contain private values
from future exceptions, so inspect logs before sharing them. DEBUG logging does not
enable FastAPI's traceback responses. No log files are created automatically.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Run this from the repository root after installation. Tests import the installed
package without `PYTHONPATH` overrides. The suite includes a real server subprocess
on an available loopback port; it retries address-in-use startup failures up to two
times and waits for the child server's startup message before making requests. A small
port-selection race remains; repeated contention produces an explicit test failure.
Tests terminate their own processes afterward; that cleanup does not verify graceful
Ctrl+C shutdown. The in-process lifespan test covers application lifecycle events.
The real-server error test verifies a single traceback and correlated 500 outcome.
The suite does not
download datasets, create a project database, or require internet access. pytest
uses temporary directories for subprocess diagnostics and its ordinary cache.

## Architecture and project hygiene

See [the Phase 1 architecture](docs/architecture.md),
[Phase 0 decisions](docs/decisions/phase-0.md), and
[permanent contributor rules](AGENTS.md).

Keep local recordings, artifacts, databases, and temporary data under `workspace/`
when those features arrive. It is ignored, along with environments, caches, database
sidecars, common EEG/numerical files, and private configuration. `.gitignore` cannot
protect already tracked files or secrets in arbitrary filenames: inspect `git status`
and any staged diff before committing. Deliberately adding future test data requires
a small fixture, documented provenance/license, and an explicit ignore-rule exception.

No later phase is authorized merely by completing Phase 1.
