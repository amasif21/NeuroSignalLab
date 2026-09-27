"""Safe HTTP error translation. Internal exception details stay in local logs."""

from http import HTTPStatus
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger("neurosignal_lab.api")


def error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = request.state.request_id
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "request_id": request_id}},
        headers={**(headers or {}), "X-Request-ID": request_id},
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        # Do not echo arbitrary exception detail, which may contain private inputs.
        try:
            message = HTTPStatus(exc.status_code).phrase
        except ValueError:
            message = "HTTP request failed"
        return error_response(
            request, exc.status_code, f"http_{exc.status_code}", message, exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(
            request, 422, "invalid_request", "Request parameters did not pass validation."
        )

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        # Starlette re-raises after sending this response. Uvicorn owns the traceback;
        # a Python 3.11 exception note keeps that diagnostic tied to this request.
        exc.add_note(f"NeuroSignal Lab request_id={request.state.request_id}")
        logger.error(
            "HTTP request_id=%s method=%s status=500",
            request.state.request_id, request.method,
        )
        return error_response(
            request, 500, "internal_error",
            "An unexpected error occurred. Consult the local logs using the request ID.",
        )
