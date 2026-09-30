"""Read-only metadata API. Imports remain an explicit local CLI capability."""

from contextlib import asynccontextmanager
from importlib.metadata import version
import logging
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from neurosignal_lab.api.errors import register_error_handlers
from neurosignal_lab.config import Settings
from neurosignal_lab.services import RecordingService

logger = logging.getLogger("neurosignal_lab.api")


class HealthResponse(BaseModel):
    status: Literal["ok"]
    name: Literal["NeuroSignal Lab"]
    version: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("NeuroSignal Lab starting (Phase 2)")
    yield
    logger.info("NeuroSignal Lab stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create a fresh application without changing logging or writing files."""
    app_version = version("neurosignal-lab")
    service = RecordingService((settings or Settings.from_env()).workspace)
    app = FastAPI(
        title="NeuroSignal Lab",
        version=app_version,
        description=(
            "Local educational and research recording metadata catalog. "
            "EDF imports use the local CLI. No waveform or model analysis is implemented."
        ),
        debug=False,
        lifespan=lifespan,
        # Default interactive docs load remote CDN assets. Keep the application offline.
        docs_url=None,
        redoc_url=None,
    )
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["127.0.0.1", "localhost"],
        www_redirect=False,
    )

    @app.middleware("http")
    async def identify_request(request: Request, call_next):
        request.state.request_id = uuid4().hex
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        logger.info(
            "HTTP request_id=%s method=%s status=%s",
            request.state.request_id, request.method, response.status_code,
        )
        return response

    register_error_handlers(app)

    @app.get("/api/v1/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        """Report API liveness, not dataset validity or scientific readiness."""
        return HealthResponse(status="ok", name="NeuroSignal Lab", version=app_version)

    @app.get("/api/v1/recordings")
    def recordings(limit: int = Query(100, ge=1, le=100), offset: int = Query(0, ge=0)) -> list[dict]:
        return service.list_recordings(limit, offset)

    @app.get("/api/v1/recordings/{recording_id}")
    def recording(recording_id: str) -> dict:
        result = service.get_recording(recording_id)
        if result is None:
            raise HTTPException(404)
        return result

    @app.get("/api/v1/dataset-versions/{version_id}")
    def dataset_version(version_id: str) -> dict:
        result = service.get_version(version_id)
        if result is None:
            raise HTTPException(404)
        return result

    return app
