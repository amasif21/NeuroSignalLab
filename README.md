# NeuroSignal Lab

A research-oriented EEG signal-processing and machine-learning workbench under
development. **Phases 1 and 2 (foundations, EDF ingestion and provenance) exist.** This is educational
and research software, not a clinical diagnostic system or medical device.

## Current capabilities

- Installable Python package and a local FastAPI application.
- A health endpoint and machine-readable OpenAPI schema.
- Validated port/log settings, console logging, request IDs, and safe API errors.
- Automated configuration, API, architecture, and real-server startup tests.
- Local EDF/continuous EDF+ ingestion and source-preserving metadata inspection.
- Separate EEGMMIDB participant/acquisition-run interpretation.
- SHA-256 verification, managed copies, SQLite metadata and immutable selection snapshots.
- Read-only recording/version APIs and an offline six-file audit.

There is no scientific processing, epoch construction,
visualization, PSD/FFT, features, ML, evaluation, or experiment tracking yet.
The planned first case study is EEGMMIDB left/right fist motor imagery across
unseen participants remains provisional. Six files were inspected; full-cohort validation and later methodological approval remain outstanding.

## Development setup (Windows PowerShell)

Use Python 3.11 or newer. This phase is verified on Python 3.11; newer interpreters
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
dependency), and psutil for resource measurements. The constraints file records the exact dependency versions verified
for this phase. It is a Windows/Python 3.11 environment snapshot, not a universal
cross-platform lock or a hash-verified supply-chain lock.

The runtime dependencies are FastAPI, Pydantic/Starlette (directly used by the API),
Uvicorn (the HTTP server), and MNE (EDF reading). MNE brings its required scientific
dependencies, including NumPy/SciPy and matplotlib; no plotting feature is implemented.
SQLite uses the standard library. Keep build isolation enabled: the documented
installation obtains the required build backend independently of an old setuptools
bundled in a new virtual environment.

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
none are implemented in Phase 2. Imports and version creation use the local CLI.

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
| `NEUROSIGNAL_WORKSPACE` | `workspace` relative to launch directory | Trusted local directory; use an absolute path when launching elsewhere |
| `NEUROSIGNAL_MAX_FILE_BYTES` | `16777216` (16 MiB) | Positive integer |
| `NEUROSIGNAL_MAX_DECODED_BYTES` | `134217728` (128 MiB) | Positive integer; array estimate, not a process RAM guarantee |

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
The suite never downloads data or modifies the project catalog. Synthetic EDFs and
test databases use temporary directories. Six optional real-data tests use the
approved local files and explicitly skip when absent. Run without those fixtures
using `python -m pytest -m "not real_data"`; nothing is fetched. The full suite also
covers calibration, annotation timing, malformed files, checksums, persistence,
contained paths, run-aware interpretation, and CLI/API behavior.

## Architecture and project hygiene

See [the current architecture](docs/architecture.md),
[Phase 0 decisions](docs/decisions/phase-0.md), and
[permanent contributor rules](AGENTS.md).

Keep local recordings, artifacts, databases, and temporary data under `workspace/`
as implemented in Phase 2. It is ignored, along with environments, caches, database
sidecars, common EEG/numerical files, and private configuration. `.gitignore` cannot
protect already tracked files or secrets in arbitrary filenames: inspect `git status`
and any staged diff before committing. Deliberately adding future test data requires
a small fixture, documented provenance/license, and an explicit ignore-rule exception.

No later phase is authorized merely by completing Phase 2.


## Import and inspect a recording

The CLI accepts a local source path; the API does not. Sources are never rewritten.
Run from the repository root or set an absolute `NEUROSIGNAL_WORKSPACE` consistently.

```powershell
.\.venv\Scripts\python.exe -m neurosignal_lab import-edf path\to\recording.edf
```

For an already acquired, approved EEGMMIDB recording:

```powershell
.\.venv\Scripts\python.exe -m neurosignal_lab import-edf `
  workspace\recordings\eegmmidb\1.0.0\S001\S001R04.edf `
  --dataset eegmmidb `
  --source-reference https://physionet.org/files/eegmmidb/1.0.0/S001/S001R04.edf `
  --manifest workspace\recordings\eegmmidb\1.0.0\SHA256SUMS.txt `
  --manifest-entry S001/S001R04.edf `
  --manifest-reference https://physionet.org/files/eegmmidb/1.0.0/SHA256SUMS.txt
```

The JSON result contains an import `recording_id`, checksum, metadata, findings and
optional dataset interpretation. Without `--dataset`, generic EDF inspection never
assigns T1/T2 task meanings. Generic imports without a manifest keep `published_sha256`
null. EEGMMIDB interpretation requires the published manifest and a selected entry
matching the canonical participant/run filename. Renaming a file cannot substitute
another participant/run: both the entry and its expected bytes must agree. New import
provenance retains the matched manifest entry exactly, including a leading `./` if present.
The manifest remains a trusted local input, not a cryptographically signed assertion.

Freeze a local dataset selection using the returned import IDs:

```powershell
.\.venv\Scripts\python.exe -m neurosignal_lab create-version "development sample" RECORDING_ID_1 RECORDING_ID_2
```

Start the server and inspect:

- `GET /api/v1/recordings?limit=100&offset=0` — bounded list of IDs/checksums.
- `GET /api/v1/recordings/{recording_id}` — metadata/provenance, including findings.
- `GET /api/v1/dataset-versions/{version_id}` — frozen selection and manifest hash.

There are no upload, source-path, raw-signal, editing or deletion HTTP endpoints.
Reading an empty catalog creates no workspace/database. Imports create storage lazily.

## Reproduce the Phase 2 audit

Only after the six approved files and published manifest are present locally:

```powershell
.\.venv\Scripts\python.exe scripts\audit_eegmmidb.py
```

This verifies all six hashes, imports one recording at a time, freezes a selection,
runs separate-process resource probes and writes `workspace/artifacts/phase2-audit.json`.
It never downloads anything. Each rerun creates new import IDs and a new version;
identical bytes share managed storage. The JSON report is replaced with the latest
audit; archive it yourself if retaining multiple measurement runs.

Real recordings are outside Git. Keep originals, `acquisition.json` and the manifest
under the ignored workspace. See [scientific assumptions and learning notes](docs/phase-2-methodology.md)
and [the six-file audit and attribution](docs/phase-2-audit.md).
