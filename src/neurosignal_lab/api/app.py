"""Local metadata, bounded analysis and result API; imports/training use the CLI."""

from contextlib import asynccontextmanager
from importlib.metadata import version
import logging
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse

from neurosignal_lab.api.errors import register_error_handlers
from neurosignal_lab.config import Settings
from neurosignal_lab.domain import IngestionError, ReadLimits, ScientificError
from neurosignal_lab.services import RecordingService

logger = logging.getLogger("neurosignal_lab.api")


class HealthResponse(BaseModel):
    status: Literal["ok"]
    name: Literal["NeuroSignal Lab"]
    version: str


class ProcessingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid",allow_inf_nan=False)
    low_hz: float | None = None
    high_hz: float | None = None
    order: int = Field(4,ge=1,le=8)
    notch_hz: float | None = None
    notch_q: float = Field(30,gt=0)
    target_hz: float | None = Field(None,gt=0,le=1024)
    reference: Literal["as_recorded","common_average"] = "as_recorded"


class WelchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    segment_samples: int = Field(160,ge=2,le=4096)
    overlap_samples: int = Field(80,ge=0,le=4095)
    detrend: bool = True


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid",allow_inf_nan=False)
    channels: list[int] = Field(min_length=1,max_length=16)
    start: float = Field(ge=0)
    stop: float = Field(gt=0)
    processing: ProcessingRequest = Field(default_factory=ProcessingRequest)
    welch: WelchRequest = Field(default_factory=WelchRequest)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("NeuroSignal Lab starting")
    yield
    logger.info("NeuroSignal Lab stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create a fresh application without changing logging or writing files."""
    app_version = version("neurosignal-lab")
    settings = settings or Settings.from_env()
    service = RecordingService(settings.workspace, ReadLimits(
        file_bytes=settings.max_file_bytes, decoded_bytes=settings.max_decoded_bytes))
    app = FastAPI(
        title="NeuroSignal Lab",
        version=app_version,
        description=(
            "Local educational and research recording catalog and bounded source waveform explorer. "
            "Explicit local CLI commands import EDF files and execute the frozen case study. "
            "Educational research software; no clinical or online inference claim."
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
        if request.method in {"POST","PUT","PATCH","DELETE"} and request.url.path.endswith("/analysis"):
            from neurosignal_lab.api.errors import error_response
            expected_origin=f"{request.url.scheme}://{request.url.netloc}"
            if (request.headers.get("origin")!=expected_origin
                    or request.headers.get("x-neurosignal-request")!="1"
                    or request.headers.get("content-type","").split(";",1)[0].strip()!="application/json"):
                response=error_response(request,403,"origin_rejected","Local same-origin JSON requests are required.")
            elif not request.headers.get("content-length","").isdigit():
                response=error_response(request,411,"length_required","A bounded JSON request length is required.")
            elif int(request.headers["content-length"])>8192:
                response=error_response(request,413,"request_too_large","Analysis request exceeds the byte budget.")
            else:
                response=await call_next(request)
        else:
            response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        response.headers["Cache-Control"] = "no-store"
        logger.info(
            "HTTP request_id=%s method=%s status=%s",
            request.state.request_id, request.method, response.status_code,
        )
        return response

    register_error_handlers(app)

    @app.get("/", include_in_schema=False)
    def explorer():
        return FileResponse(Path(__file__).parent / "static" / "index.html")

    @app.get("/assets/{name}", include_in_schema=False)
    def asset(name: str):
        if name not in {"app.js", "style.css"}:
            raise HTTPException(404)
        return FileResponse(Path(__file__).parent / "static" / name)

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

    @app.get("/api/v1/recordings/{recording_id}/waveform")
    def waveform(recording_id: str, channels: list[int] = Query(..., min_length=1, max_length=16),
                 start: float = Query(..., ge=0, allow_inf_nan=False),
                 stop: float = Query(..., gt=0, allow_inf_nan=False)) -> dict:
        try:
            result = service.waveform(recording_id, channels, start, stop)
        except IngestionError:
            raise HTTPException(422) from None
        if result is None:
            raise HTTPException(404)
        return result

    @app.post("/api/v1/recordings/{recording_id}/analysis")
    def analysis(recording_id: str, request: AnalysisRequest) -> dict:
        try:
            result=service.analysis(recording_id,request.channels,request.start,request.stop,
                                    request.processing.model_dump(),request.welch.model_dump())
        except (IngestionError,ScientificError):
            raise HTTPException(422) from None
        if result is None:
            raise HTTPException(404)
        return result

    @app.get("/api/v1/experiments")
    def experiments() -> list[dict]:
        return service.list_experiments()

    @app.get("/api/v1/experiments/{experiment_id}")
    def experiment(experiment_id: str) -> dict:
        result=service.get_experiment(experiment_id)
        if result is None:
            raise HTTPException(404)
        return result

    return app
