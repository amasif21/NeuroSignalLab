# Completion-stage engineering decisions

2026-10-07. The user's completion master prompt authorizes work across remaining
MVP phases, while Level C methodological decisions still require approval. The
original Phase 0 record is retained rather than rewritten.

## Source exploration

Keep the existing service/catalog structure. A new scientific waveform reader
accepts a path and explicit selection/budgets. The service resolves only managed
content hashes, verifies file integrity, and calls the reader. The API translates
validation failures safely. No arbitrary source path is accepted over HTTP.

Alternative: put MNE calls directly into routes. Rejected because it couples
scientific policy to the web framework. A separate generic plugin framework is
unnecessary. Tests exercise source values, the service and HTTP boundary.

Static HTML/CSS/JavaScript are package resources, served without external CDNs.
Browser text uses textContent, not untrusted HTML. A restrictive CSP, no-store
responses and existing host validation apply. The subsequent bounded analysis POST
requires exact same-origin JSON, a custom header and a byte limit, although it does
not persist changes. No persistent browser write or training endpoint exists.

## Scientific functions

Processing, spectral, sample and feature modules accept NumPy arrays and plain
configurations/domain objects. They return arrays, values and explicit histories.
They do not import FastAPI, database rows or persistence. NumPy and SciPy become
direct dependencies because the project now calls them directly; their existing
installed versions already satisfy the requirements.

This is reversible modular separation, not a workflow engine. Array orchestration,
artifact storage and later execution belong outside these scientific functions.
Dependency tests cover the newly implemented sample module as a scientific layer.

## Expanded audit history

The new explicit cohort audit is offline by default and permits acquisition only
with --acquire. It has a fixed prespecified file allowlist, streaming byte bounds,
published checksum checks and non-overwriting publication. It writes unique report
and progress-journal paths. An interrupted scan remains partial, never a successful
cohort claim. It does not import data into the catalog or assign participants.

The old Phase 2 audit's overwrite/history semantics remain unchanged and documented.
No migration, database schema change or cleanup of historical imports was needed.

## Formal execution and integrity (2026-10-08)

Use one small `PrimaryCase` orchestrator and exclusively published filesystem
artifacts. Reuse existing SQLite recording/snapshot tables. Alternative: a full
experiment ORM/schema or an external tracking service. The chosen approach is easier
to audit for one prespecified study, but does not support arbitrary run catalogs or
concurrent training. A separate exploratory-study design is needed before expanding
this interface; never reuse the primary result as a mutable tuning target.

Freeze code hashes and numerical versions alongside methodology and assignment.
Save source text and environment per execution because the user prohibits commits.
Alternative: record only HEAD. That would not identify uncommitted execution code.
Tradeoff: editing frozen scientific modules requires using the archived implementation
for replay; harmless later refactors also invalidate the strict guard. This is
deliberately conservative, not a claim of cryptographic tamper-proofing. Synthetic
lifecycle tests and real source-to-prediction replay verify the workflow.

Publish a final-access marker before reading test signals. A crashed attempt remains
locked and visible. Alternative: automatically retry failures, which risks treating
an already observed result as unseen. No automatic recovery was added. This can be
revisited with an explicit recovery protocol without changing the primary outcome.

Before freeze, strengthen the exploration guard to match reserved content hashes
as well as participant labels; otherwise a generic re-import could bypass it.
Regression coverage exercises both identities through the public API.

NumPy/SciPy are direct dependencies now, and scikit-learn implements the established
algorithms. No pandas, SHAP or frontend framework was added without a present need.
API operations remain synchronous thread-pool work with explicit small bounds.
Persistent jobs, authentication and distributed compute remain outside scope.
