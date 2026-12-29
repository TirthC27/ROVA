"""Standardized error envelope: {code, message, request_id, field_errors}."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DisconnectionError as SQLAlchemyDisconnectionError
from sqlalchemy.exc import InterfaceError as SQLAlchemyInterfaceError
from sqlalchemy.exc import OperationalError as SQLAlchemyOperationalError
from sqlalchemy.exc import TimeoutError as SQLAlchemyPoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core import metrics

log = logging.getLogger("rova.errors")


class FieldError(BaseModel):
    field: str
    code: str
    message: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str
    field_errors: list[FieldError] | None = None


class ApiError(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        message: str,
        field_errors: list[FieldError] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.field_errors = field_errors
        self.headers = headers


def not_found(what: str = "resource") -> ApiError:
    return ApiError(404, "not_found", f"The requested {what} was not found.")


def unauthorized(code: str = "unauthorized", message: str = "Authentication required.") -> ApiError:
    return ApiError(401, code, message, headers={"WWW-Authenticate": "Bearer"})


def forbidden(code: str = "forbidden", message: str = "You do not have access to this resource.") -> ApiError:
    return ApiError(403, code, message)


def plus_required() -> ApiError:
    return ApiError(403, "plus_required", "This feature requires an active ROVA Plus entitlement.")


def not_configured(dependency: str) -> ApiError:
    return ApiError(
        503,
        f"{dependency}_not_configured",
        f"The {dependency.replace('_', ' ')} dependency is not configured on this server.",
    )


def conflict(code: str, message: str) -> ApiError:
    return ApiError(409, code, message)


def _rid(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def _body(request: Request, code: str, message: str, fields: list[FieldError] | None = None) -> dict[str, Any]:
    return ErrorResponse(code=code, message=message, request_id=_rid(request), field_errors=fields).model_dump()


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            _body(request, exc.code, exc.message, exc.field_errors), status_code=exc.status, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        fields = []
        for e in exc.errors():
            loc = ".".join(str(p) for p in e.get("loc", ()) if p not in ("body", "query", "path", "header"))
            fields.append(
                FieldError(
                    field=loc or "request",
                    code=str(e.get("type", "invalid")),
                    message=str(e.get("msg", "Invalid value")),
                )
            )
        return JSONResponse(_body(request, "validation_failed", "Request validation failed.", fields), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed", 401: "unauthorized"}.get(exc.status_code, "http_error")
        return JSONResponse(_body(request, code, str(exc.detail)), status_code=exc.status_code)

    @app.exception_handler(SQLAlchemyOperationalError)
    @app.exception_handler(SQLAlchemyInterfaceError)
    @app.exception_handler(SQLAlchemyDisconnectionError)
    async def _database(request: Request, exc: Exception) -> JSONResponse:
        # Database unavailable or stalled: a retryable 503 that closes the connection (Sprint 4.5 E-05).
        log.error("database_unavailable", extra={"request_id": _rid(request), "error_class": type(exc).__name__})
        metrics.registry.inc("database_unavailable")
        return JSONResponse(
            _body(request, "database_unavailable", "The service is temporarily unavailable. Try again shortly."),
            status_code=503,
            headers={"Retry-After": "5", "Connection": "close"},
        )

    @app.exception_handler(SQLAlchemyPoolTimeout)
    async def _pool_exhausted(request: Request, exc: Exception) -> JSONResponse:
        # Every pooled connection stayed busy for ROVA_DB_POOL_TIMEOUT_SECONDS (P0-4): shed load with a short,
        # retryable 503 instead of queueing until the client times out. The database itself is healthy.
        log.warning("db_pool_exhausted", extra={"request_id": _rid(request), "error_class": type(exc).__name__})
        metrics.registry.inc("service_busy")
        return JSONResponse(
            _body(request, "service_busy", "The service is busy. Try again shortly."),
            status_code=503,
            headers={"Retry-After": "2"},
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled_error", extra={"request_id": _rid(request)})
        return JSONResponse(_body(request, "internal_error", "An unexpected error occurred."), status_code=500)
