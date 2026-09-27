"""Minimal API composition; no scientific or persistence capabilities yet."""

from contextlib import asynccontextmanager
from importlib.metadata import version
import logging
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, Request
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from neurosignal_lab.api.errors import register_error_handlers

logger = logging.getLogger("neurosignal_lab.api")


class HealthResponse(BaseModel):
    status: Literal["ok"]
    name: Literal["NeuroSignal Lab"]
    version: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("NeuroSignal Lab starting (Phase 1)")
    yield
    logger.info("NeuroSignal Lab stopped")


def create_app() -> FastAPI:
    """Create a fresh application without changing logging or writing files."""
    app_version = version("neurosignal-lab")
    app = FastAPI(
        title="NeuroSignal Lab",
        version=app_version,
        description=(
            "Phase 1 foundation for local educational and research analysis. "
            "No EEG analysis is implemented."
        ),
        debug=False,
        lifespan=lifespan,
        # Default interactive docs load remote CDN assets. Keep Phase 1 offline.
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

    return app
