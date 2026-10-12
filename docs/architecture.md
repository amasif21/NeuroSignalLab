# Current architecture

Updated 2026-10-08. The modular monolith and Phase 2 storage schema are retained.
The historical Phase 2 description below is preserved as a checkpoint record;
its statements about missing later functionality apply to that checkpoint only.

## Completion-stage flow

Local CLI import → generic EDF reader → explicit dataset interpretation → immutable
managed file and metadata catalog. Browser → thin API → RecordingService → bounded
scientific reader/processing. Formal CLI → PrimaryCase → frozen protocol → scientific
processing/samples/features → grouped scikit-learn evaluation → immutable artifacts.

| Current module | Responsibility |
| --- | --- |
| `ingestion/waveform.py` | Generic bounded calibrated signal reads and display-only min/max envelope |
| `processing.py` | Explicit offline reference/notch/band-pass/resampling with operation history |
| `spectral.py` | Welch density, integrated powers, peak and discrete-bin entropy |
| `samples.py` | Run-aware event samples, source indices, stable IDs and all-event exclusion ledger |
| `features.py` | Explicit numeric-only statistics and channel-major log-power features |
| `ml.py` | Participant partitions, leakage checks, training-only pipeline, metrics and coefficients |
| `experiments.py` | One primary protocol's freeze, artifact publication, execution and replay |
| `services.py` | Recording access/import orchestration, exploration guard and bounded result views |
| `api/app.py`, `api/static/` | HTTP validation and local HTML/CSS/JS explorer/result UI |
| `scripts/audit_cohort.py` | Explicit bounded acquisition and structural audit; no model execution |
| `scripts/measure_case.py` | One explicitly requested stage in a fresh measured process |

Scientific modules accept arrays/domain objects and return ordinary results; they
do not import HTTP, SQL or application services. MNE remains behind generic readers;
dataset meaning remains in `datasets/eegmmidb.py`. AST tests enforce current layer
dependencies. `services.py` is broader than ingestion now, but no scientific algorithm
is embedded there. `experiments.py` contains case-specific orchestration; there is no
generic workflow engine, job queue or extra database abstraction.

## Artifact and security additions

`workspace/artifacts/cohort-audits/` contains unique JSON reports and progress journals.
`workspace/experiments/primary/` contains protocol, one development record, one final
access marker, one final record, and two numeric-only NPY feature matrices. Small
run records are JSON; no experiment SQL tables or executable model pickles are needed.
`workspace/artifacts/case-resources/` holds unique measurements and command output.
`docs/evidence/` contains a shareable aggregate research summary, not raw recordings.

The protocol is exclusively published before expanded-cohort model development.
All 24/6 participant assignments, method settings, source hashes, scientific code
hashes and numerical environment are checked on execution. A final-access marker
locks repeat final evaluation even after a crash; recovery requires explicit review.
Reproduction is a labelled replay of unchanged settings, not a new primary result.
Run artifacts include package versions, Git revision/dirty state and source text,
so an uncommitted implementation can still be identified. Hashes detect changes;
they are not signatures or protection against the local owner.

New HTTP routes are GET waveform, GET experiment list/detail and POST bounded
analysis. No HTTP ingestion, training or persistent edit route exists. POST analysis
requires matching scheme/hostname/port Origin, custom header, application/json and
Content-Length <=8192. There are no CORS grants. CSP restricts assets to the app;
untrusted strings use textContent. Raw paths never enter API parameters. Reserved
participant signals are rejected by participant and byte identity before exploration.
Metadata remains visible for structural auditing. The owner can bypass application
guards by reading local files; this is a trusted single-user research environment.

One-recording-at-a-time execution and display budgets bound ordinary work. Threaded
API requests can still multiply resource use; there is no process-isolated hostile
file parser or multi-user admission controller. Measured case-study peaks and current
limits are in `research-report.md`. A process kill can leave an orphan blob/staging
file or incomplete feature artifact. Never delete a final-access marker automatically.

Alternatives, rationale and reversibility: `decisions/completion-architecture.md`.

## Historical Phase 2 architecture

This remains a local modular monolith. The supported launcher binds one Uvicorn
process to 127.0.0.1. No accounts, cloud services, jobs, or frontend were introduced.

## Implemented flow and boundaries

Local CLI import → application service → generic EDF inspection → optional explicit
EEGMMIDB interpretation → managed content file + SQLite metadata.

Read-only HTTP request → API → service → catalog → ordinary JSON metadata.

| Module | Responsibility |
| --- | --- |
| `cli.py`, `__main__.py` | Server launch; explicit local import and snapshot commands |
| `config.py` | Standard-library immutable operational settings; no scientific choices |
| `logging_config.py` | Console logging setup, only at launch |
| `api/app.py`, `api/errors.py` | HTTP validation, read-only routes, host checks, request IDs, safe errors |
| `domain.py` | Frozen dataclasses for channels, annotations, findings, metadata, provenance and dataset identity |
| `ingestion/edf.py` | Generic bounded header/TAL inspection and lazy MNE validation |
| `datasets/eegmmidb.py` | Filename identity and documented candidate-run interpretation |
| `services.py` | Staging, copying, hashing, scientific calls, imports and dataset versions |
| `storage.py` | Contained managed paths and parameterized sqlite3 persistence |
| `scripts/audit_eegmmidb.py` | Explicit offline six-file audit and fresh-process resource probes |

Scientific/data contracts depend on neither HTTP nor SQL. Generic ingestion cannot
import dataset interpretation. API routes cannot directly import ingestion, dataset
interpretation or storage; they call services. Storage does not import services.
Only the actual root `cli.py` may compose web and other layers. AST tests check all
package source plus focused permitted/forbidden examples. These are guardrails, not
proof against intentionally hidden dynamic imports. No future scientific packages,
plugin registries or database model framework were added.

Factories and imports create no files and do not configure logging. Catalog reads
use read-only SQLite connections; absent catalogs return empty lists/404 without
creation. Synchronous catalog routes run in FastAPI's thread pool. Imports are local
synchronous commands, one file at a time; there is no HTTP upload endpoint.

## Minimal persistent model

Three tables, schema `PRAGMA user_version=1`:

- `recordings(id, sha256, document)`: one immutable import document containing provenance,
  metadata, findings and optional dataset interpretation.
- `dataset_versions(id, document)`: a frozen named selection, UTC creation time, schema
  version, member IDs/content hashes and canonical manifest hash.
- `version_recordings(version_id, recording_id)`: membership with foreign keys and a
  unique pair. A version contains many imports; an import can belong to many versions.

No separate mutable Dataset table is needed yet. A dataset name labels a selection;
EEGMMIDB's upstream `source_version=1.0.0` differs from an application snapshot ID.
No experiment, model, metric, epoch or feature tables exist. Small typed metadata is
serialized as JSON; arrays never enter SQLite.

Each import receives a UUID. Re-imports retain separate provenance but share a blob
when SHA-256 hashes match. Filenames/import events differ from byte identity. Future
leakage checks must detect duplicate content across imports; duplicate import IDs
are rejected within a snapshot. Versions never acquire new imports automatically.
Snapshot membership and foreign keys are committed in one transaction.
Initial schema creation and schema-version assignment use a separate atomic
transaction, committed before the first catalog operation. Interrupted initialization
can retry normally; a later failed insert cannot remove the initialized schema.

## Filesystem and failures

```text
workspace/                           # ignored local state
  recordings/eegmmidb/1.0.0/          # approved originals, manifest, acquisition.json
  recordings/managed/<sha256>.edf     # content-addressed managed copies
  temporary/                         # staging, cleaned on normal success/failure
  catalog.sqlite3                    # metadata catalog
  artifacts/phase2-audit.json         # audit, software/code provenance and resources
```

Imports copy the source to staging, verify an optional published checksum, check
that the source has not changed, inspect the staged copy, then publish metadata.
A hard link from completed staging publishes the managed copy without overwriting
an existing target. Removing the staging name leaves the managed file intact.
The original source is never hard-linked or modified. Managed storage must support
hard links (tested on NTFS); unsupported filesystems fail instead of overwriting.
Existing blobs are rehashed before reuse.

Managed components are internally generated. Traversal, absolute components,
symlinks and junctions are rejected. CLI source paths are trusted local-user input;
HTTP never accepts them. SQL parameters prevent IDs becoming query text. The owner-
controlled workspace is not a multi-user security boundary. Concurrent malicious
filesystem replacement is outside this local single-user design.

Immutability is an application contract: there are no update/delete operations, but
the filesystem owner can alter files/SQLite manually. Back up catalog and recordings
together. A crash between file publication and database commit can leave an unreferenced
blob, but cannot commit a reference to an unpublished file in that sequence. A hard
process kill can leave staging files. Automatic garbage collection/recovery and migration
machinery are absent. Budgets are not a guarantee against disk exhaustion.

## HTTP and diagnostics

Routes: `GET /api/v1/health`, `GET /api/v1/recordings`,
`GET /api/v1/recordings/{recording_id}`, `GET /api/v1/dataset-versions/{version_id}`,
and `/openapi.json`. No browser-accessible writes or CORS permission grants exist.
A browser-origin/write-request policy remains required **before** adding write routes.
Host validation alone would not satisfy that requirement.

TrustedHostMiddleware permits only localhost/127.0.0.1 with optional ports. The outer
middleware assigns request IDs and logs outcomes, including rejected hosts. HTTP
errors preserve protocol headers with generic messages; validation gives safe 422
responses. Uvicorn owns unexpected tracebacks; the app logs one 500 outcome. An
exception note correlates the traceback with the response. Traces never appear in
API responses. Outcome logs omit paths, queries and bodies. MNE warnings remain
metadata findings with private staging paths removed.
MNE uses WARNING verbosity so Python warnings reach the collector without INFO
chatter. Expected reader parsing errors preserve their causes; arbitrary programming
errors are not reclassified as malformed recordings. Expected workspace/catalog and
file failures produce safe CLI errors (exit 2). DEBUG logging emits the local exception
chain once for diagnosis. Unexpected defects remain visible. The existing API 500
envelope and Uvicorn traceback ownership are unchanged.

## Verification and phase boundary

Tests combine synthetic binary EDF files, actual MNE reads, real SQLite/filesystem
transactions, CLI subprocesses, HTTP tests, a real Uvicorn server and six optional
local-data checks. No test downloads anything. The real-server test retains Phase 1's
small port-selection race with bounded retry. Process cleanup does not establish
graceful Ctrl+C behavior; lifespan events are tested separately.

See `phase-2-methodology.md` for format limitations, unknowns and resource budgets,
and `phase-2-audit.md` for evidence. No Phase 3+ functionality is implemented.
