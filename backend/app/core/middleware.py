"""Request ID, structured access logging and security headers (pure ASGI, no body buffering)."""

from __future__ import annotations

import json
import logging
import re
import sys
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core import metrics

_RID_OK = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
access_log = logging.getLogger("rova.access")


class JsonFormatter(logging.Formatter):
    REDACT_KEYS = {
        "authorization",
        "id_token",
        "refresh_token",
        "purchase_token",
        "token",
        "lat",
        "lon",
        "latitude",
        "longitude",
        "email",
    }

    def format(self, record: logging.LogRecord) -> str:
        data = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        for k, v in record.__dict__.items():
            if k in ("request_id", "method", "path", "status", "duration_ms", "job", "job_id", "error_code", "metrics"):
                data[k] = v
        if record.exc_info:
            data["exc"] = self.formatException(record.exc_info)
        return json.dumps(data, default=str)


def configure_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    logging.getLogger("uvicorn.access").disabled = True


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        from app.core.config import get_settings

        self.app = app
        self.mode = get_settings().mode.encode()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        incoming = headers.get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if _RID_OK.match(incoming) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = rid
        start = time.perf_counter()
        status_holder = {"status": 500}

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                status_holder["status"] = message["status"]
                h = list(message.get("headers") or [])
                h += [
                    (b"x-request-id", rid.encode()),
                    (b"x-rova-mode", self.mode),
                    (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer"),
                    (b"x-frame-options", b"DENY"),
                ]
                message["headers"] = h
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            ms = (time.perf_counter() - start) * 1000
            route = scope.get("route")
            # Route template, never the raw path: bounded cardinality and no ids in metric keys.
            metrics.registry.request(
                scope.get("method", ""), getattr(route, "path", "unmatched"), status_holder["status"], ms
            )
            # Path only (no query string): queries may carry coordinates.
            access_log.info(
                "request",
                extra={
                    "request_id": rid,
                    "method": scope.get("method"),
                    "path": scope.get("path"),
                    "status": status_holder["status"],
                    "duration_ms": round(ms, 1),
                },
            )
