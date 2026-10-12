# NeuroSignal Lab

A research-oriented EEG signal-processing and machine-learning workbench under
development. **The local classical-ML MVP and first frozen case study are implemented.** This is educational
and research software, not a clinical diagnostic system or medical device.

## Application Preview

NeuroSignal Lab provides a local research interface for exploring real EEG recordings, applying signal-processing methods, and reviewing reproducible machine-learning experiments.

### EEG Recording Explorer

![NeuroSignal Lab application overview](docs/images/application-overview.png)

*The local workbench supports recording selection, channel inspection, and exploration of verified EEG source data.*

### EEG Waveform Visualization

![Original EEG waveforms](docs/images/waveform-explorer.png)

*Unfiltered EEG voltage signals from three scalp channels, displayed over a selected recording interval.*

### EEG Signal Processing

![Band-pass filtered EEG waveforms](docs/images/frequency-analysis.png)

*Exploratory EEG processing using an 8–30 Hz band-pass filter, demonstrating how selected frequency components can be isolated for analysis.*

### Machine-Learning Results

![NeuroSignal Lab machine-learning results dashboard](docs/images/experiment-results.png)

*Comparison of the dummy baseline and Logistic Regression model using participant-mean balanced accuracy. The model achieved 52.90% during development cross-validation and 58.71% on six reserved participants, compared with a 50.00% baseline. These modest results do not establish clinical reliability.*

## Current capabilities

- Installable Python package and a local FastAPI application.
- A health endpoint and machine-readable OpenAPI schema.
- Validated port/log settings, console logging, request IDs, and safe API errors.
- Automated configuration, API, architecture, and real-server startup tests.
- Local EDF/continuous EDF+ ingestion and source-preserving metadata inspection.
- Separate EEGMMIDB participant/acquisition-run interpretation.
- SHA-256 verification, managed copies, SQLite metadata and immutable selection snapshots.
- A local browser explorer with bounded source waveforms and explicit processing.
- Band-pass/notch filtering, optional common-average reference and antialias resampling.
- Welch PSD, band powers, time statistics, spectral peak and entropy functions.
- Traceable event samples, six log-power features, participant-aware evaluation.
- An immutable primary experiment with baseline, Logistic Regression, coefficients,
  prediction records, comparison views, JSON exports and source-to-prediction replay.
- Separate six-file historical and 90-file cohort audits; tests never download data.

The first case study used **90 recordings from S001–S030**, acquisition runs
04/08/12, with 24 development participants and six reserved final participants.
It retained 1,350 three-second task epochs and six features. Final participant-mean
balanced accuracy was **58.71% for Logistic Regression versus 50.00% for the prior
baseline**; development five-fold grouped CV was 52.90%. This is modest evidence
from six final participants, not full-cohort validation or proof of neural causation.
No tuning or participant movement followed these outcomes.

See the [research report](docs/research-report.md), [frozen evaluation specification](docs/evaluation-specification.md),
[decision review](docs/final-decision-review.md), [interview guide](docs/interview-learning-guide.md)
and [evidence-backed portfolio claims](docs/portfolio-evidence.md).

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
the installed package. The formal case runner expects this editable Git checkout
to capture source code and revision; standalone wheel-only experiment execution
is not a supported packaging claim. `[dev]` adds pytest and HTTPX2 (the current Starlette test-client
dependency), and psutil for resource measurements. The constraints file records the exact dependency versions verified
for this phase. It is a Windows/Python 3.11 environment snapshot, not a universal
cross-platform lock or a hash-verified supply-chain lock.

The runtime dependencies are FastAPI, Pydantic/Starlette (directly used by the API),
Uvicorn (the HTTP server), MNE (EDF reading), NumPy/SciPy (numerical algorithms),
and scikit-learn (pipelines, grouped CV and classical models). The browser uses local
HTML/CSS/JavaScript and SVG; no frontend framework or external CDN is required.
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
This is hostname validation, not authentication. Analysis POST requests also require
an exact same-origin header, a custom request header and bounded JSON content.
Imports, snapshots and formal experiment execution remain explicit local CLI actions.

Open **<http://127.0.0.1:8000/>** for the workbench. The health endpoint is:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health
```

Expected body:

```json
{"status":"ok","name":"NeuroSignal Lab","version":"0.1.0"}
```

This reports API liveness only. It does not validate EEG data or claim scientific
readiness. `/openapi.json` describes the API. `/docs` and `/redoc` return 404:
interactive API docs are disabled to avoid their default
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

Install Node.js on PATH to include the frontend rendering contract test (no npm
packages are needed). Without Node, pytest explicitly skips that test. Check the
browser script's syntax with `node --check src/neurosignal_lab/api/static/app.js`.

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

The completion master prompt authorized the remaining MVP. Consequential scientific
changes still require the user's approval. Nothing has been committed or pushed by
this completion work.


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

There are no upload, source-path, editing, deletion or model-training HTTP endpoints.
Reading an empty catalog creates no workspace/database. Imports create storage lazily.

## Explorer and analysis demo

Select a recording, inspect source metadata and original annotations, choose channels
and a short interval, then select **Inspect window**. Channels use independent
vertical scales with explicit µV ranges. Display reduction retains min/max samples;
its output must not be reused as uniformly sampled scientific data.

Open **Exploratory processing and Welch PSD**, optionally enable band-pass filtering,
set Welch segment/overlap, and calculate. Exported JSON includes source hash, sample
indices, ordered processing, units and parameters. Window processing has different
edge context from the primary full-recording pipeline. The API additionally exposes
explicit notch, reference and resampling settings. Reserved participant waveforms
and exploratory analyses remain blocked, including generic copies of their bytes.

**Recorded case-study executions** compares baseline/model results within each
evaluation stage using metric cards and a shared 0–100% bar-chart scale. Counts
come from saved sample and dataset manifests. Participant-mean balanced accuracy
is explicitly distinguished from ordinary accuracy. Methods, coefficients,
provenance and full JSON are available in collapsed sections, with complete-record
exports. CV and final-test scores are labelled separately. The app supports one immutable
primary protocol, not an unrestricted model-search dashboard.

## Frozen case study and reproduction

The existing local primary result lives in ignored `workspace/experiments/primary/`.
Do not delete/recreate it to tune the original result. Its protocol freezes source
hashes, participants, methodology, code and numerical environment. Replay it with:

```powershell
.\.venv\Scripts\python.exe -m neurosignal_lab case-study reproduce
```

This rebuilds features from original EDF files, checks sample identity and numerical
tolerance, and verifies both CV and final predictions. It does not replace results.
An intentionally changed scientific implementation/environment fails the frozen
protocol check. Use the recorded source snapshot and dependency versions for replay;
`workspace/experiments/primary/source-checkpoint.zip` preserves exact execution
source bytes and line endings, verified against the saved run hashes. Restore it
only into a separate reproduction checkout when needed, preserving the original run.
New outcome-informed methods require a separate exploratory study and user approval.

To recreate the prespecified study in a **new, separate workspace** with the same
verified source tree and manifest, first run the offline cohort audit, then these
explicit stages. These are instructions for a fresh reproduction, not commands to
rerun against the already completed primary directory:

```powershell
.\.venv\Scripts\python.exe scripts/audit_cohort.py --workspace PATH_TO_NEW_WORKSPACE
$env:NEUROSIGNAL_WORKSPACE = "PATH_TO_NEW_WORKSPACE"
.\.venv\Scripts\python.exe -m neurosignal_lab case-study prepare --audit PATH_TO_COMPLETED_AUDIT_JSON
.\.venv\Scripts\python.exe -m neurosignal_lab case-study development
.\.venv\Scripts\python.exe -m neurosignal_lab case-study final
.\.venv\Scripts\python.exe -m neurosignal_lab case-study reproduce
```

`audit_cohort.py` only inspects S001–S030 R04/R08/R12 and creates unique audit reports.
Its optional `--acquire` explicitly downloads only missing allowlisted files, verifying
the pinned published manifest; it is never invoked by tests. Keep acquisition within
the user's authorized scope. No data are bundled in the repository. For fresh-process
resource observations use `scripts/measure_case.py STAGE` instead of the corresponding
case-study command; it runs that stage once and writes unique measurement artifacts.

Current limits: one prespecified binary case, no deep learning, ICA, continuous/online
BCI, independent FFT view, clinical inference, multi-user deployment or general
hyperparameter search. EDF variants/mixed-rate display limitations remain documented
in Phase 2 methodology. Six held-out people cannot establish population reliability.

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
