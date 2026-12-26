"""Lightweight application exceptions and consistent HTTP error handlers."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("forensiq.backend")


class BackendError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "bad_request") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class DataNotReadyError(BackendError):
    def __init__(self, message: str = "Analytical data is not ready or failed startup validation.") -> None:
        super().__init__(message, status_code=503, code="data_not_ready")


class ObservationNotFoundError(BackendError):
    def __init__(self, message: str = "Requested observation was not found.") -> None:
        super().__init__(message, status_code=404, code="not_found")


class InvalidQueryError(BackendError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400, code="invalid_query")


class ConflictError(BackendError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=409, code="conflict")


def register_exception_handlers(app: FastAPI) -> None:
    """Register concise JSON error handlers without leaking internal paths or tracebacks."""

    @app.exception_handler(BackendError)
    async def handle_backend_error(_request: Request, exc: BackendError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": exc.code, "message": exc.message}},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Invalid request parameters.",
                    "details": [
                        {"loc": list(err.get("loc", ())), "msg": err.get("msg", "")}
                        for err in exc.errors()
                    ],
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled backend error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "An unexpected internal error occurred."}},
        )
