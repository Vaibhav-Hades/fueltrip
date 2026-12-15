"""Errors are returned as stable codes; the client translates them (no English sentences for users)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

log = logging.getLogger("fueltrip.errors")


class AppError(Exception):
    def __init__(self, code: str, status_code: int = 400, detail: dict | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code
        self.detail = detail or {}


class NotFound(AppError):
    def __init__(self, code: str = "not_found", detail: dict | None = None) -> None:
        super().__init__(code, 404, detail)


class ProviderUnavailable(AppError):
    def __init__(self, provider: str, detail: dict | None = None) -> None:
        super().__init__("provider_unavailable", 503, {"provider": provider, **(detail or {})})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"error": {"code": exc.code, **exc.detail}})

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [".".join(str(p) for p in e.get("loc", [])[1:]) for e in exc.errors()]
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request", "fields": fields}})

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        log.error("unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error"}})
