# Phase 1 architecture

## Implemented flow

`python -m neurosignal_lab` (or `neurosignal-lab`) calls `cli.main`:

1. Read and validate operational settings.
2. Configure application/Uvicorn console logging.
3. Construct a fresh FastAPI application.
4. Serve it on loopback with one Uvicorn process.

The API exposes `GET /api/v1/health` and `/openapi.json`. Health returns the installed
distribution version, making package installation part of the runtime contract.
No files, database, workspace directory, or global application are created on import.

## Responsibilities

| File/module | Purpose |
| --- | --- |
| `config.py` | Immutable operational settings and safe configuration errors; standard library only |
| `logging_config.py` | Console logging setup, invoked by the launcher only |
| `cli.py` | Composition boundary that connects settings, logging, API, and server |
| `__main__.py` | Enables the Python module launch command |
| `api/app.py` | Application factory, lifespan logs, request IDs, health response |
| `api/errors.py` | HTTP, validation, and unexpected-error translation |

The factory intentionally does not configure logging: tests and future embedding
callers own their logging setup. The documented launcher supplies operational
settings; directly invoking Uvicorn bypasses the launcher's loopback/settings policy.

## Boundaries

Configuration and logging depend only on the standard library. Web framework types
remain inside `api/`, except for the launcher which starts the web server. Future
scientific modules must not import API/services/storage, FastAPI/Starlette, SQL, or
database models. Storage may import sqlite3; API code may import web dependencies.
Only the root `cli.py` has the launcher exemption. Nested files with the same name
remain subject to their layer's rules. Static checks apply to actual package files;
in-memory source snippets test permitted and forbidden dependencies without creating
placeholder scientific/storage modules. These are guardrails, not proof against
arbitrary dynamic imports or indirect dependency chains.

There is deliberately no scientific core implementation yet. There are no empty
`processing`, `ml`, `services`, or `storage` packages. A standard-library-only
subprocess test also verifies that non-web foundations import without site packages.

## Errors and observability

Every HTTP request receives a server-generated ID. Known HTTP errors use generic
status phrases and retain protocol headers such as `Allow` for 405 responses.
Validation failures return `invalid_request`; unexpected failures return
`internal_error`. Error envelopes contain `code`, `message`, and `request_id`.
No exception details or submitted values are echoed. The application owns request
outcomes: normal responses are logged in middleware, while unexpected failures are
logged as 500 outcomes by the exception handler. Uvicorn owns the traceback after
Starlette re-raises the exception; a Python 3.11 exception note carries the request ID
into that traceback. The application does not emit a second traceback. An embedding
caller using another ASGI server must retain that server's exception diagnostics.
There are no deliberate failure/debug routes in the actual application; tests add
temporary routes to exercise handlers, including through the real launcher/Uvicorn.

Starlette TrustedHostMiddleware accepts only `127.0.0.1` and `localhost`, with an
optional port. Request identification wraps host validation, so rejected hosts still
receive a request ID and outcome log. These early rejections use Starlette's safe
plain-text 400 response rather than the routing layer's JSON error envelope.
There is no wildcard, LAN address, IPv6 listener, or test-only hostname allowance.
Browser-origin policy remains a requirement before state-changing endpoints are
introduced. Host checks do not implement that policy or replace authentication.

The minimal endpoint has no user input to validate. Field-level validation details
and richer domain errors will be designed when actual operations need them.

## Persistence and resources

No Phase 1 behavior needs persistence, so there is no SQLite connection, table,
migration, repository class, or workspace initialization. This follows the approved
requirement to implement only genuinely needed storage foundations. Git exclusions
protect the planned local workspace. File/path/resource policies and measurements
belong to ingestion and later scientific operations, not arbitrary Phase 1 caps.

## Testing strategy

- Configuration defaults, overrides, validation, and no import-time environment reads.
- Real FastAPI requests: health, schema, 404/405, safe 422/500, request IDs, lifecycle.
- A real Uvicorn subprocess: startup, installed package import, host rejection, safe
  failure responses, one correlated traceback, and safe failure for invalid settings.
  Port selection retries only address-in-use failures (three attempts total); tests
  wait for their own child's bind/startup message before making requests. A small
  selection race remains. Process termination is cleanup, not proof of graceful
  shutdown. Lifespan events are separately tested in process.
- Static import boundaries and a no-site-packages import check.
- Git-ignore checks for representative generated/private paths.

## Important concepts

- **Package versus distribution:** import `neurosignal_lab`; install `neurosignal-lab`.
- **Application factory:** `create_app()` builds an independent app for each caller.
- **Composition boundary:** the launcher wires parts together; scientific functions
  will not need to know how a web server is started.
- **Immutable settings:** one validated settings object is used for a launch.
- **Operational versus scientific configuration:** a port/log level changes execution,
  whereas later filtering/splitting settings change scientific meaning and provenance.
- **Integration tests:** the startup test runs the actual server, complementing tests
  that call the API in process.

## Phase boundary

EDF ingestion, dataset interpretation, visualization, processing, spectra, features,
ML, evaluation, tracking, and the final database schema are not implemented. Phase 2
requires the user's separate authorization. See the permanent rules in `AGENTS.md`.
