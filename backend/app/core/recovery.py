"""Restricted recovery mode: after a restore, nothing is served until deletion reconciliation has completed.

While the marker written by `python -m app.ops.backup restore` exists (or `ROVA_RECOVERY_RESTRICTED=true`), every
route except `/healthz` answers 503. The worker runs only the deletion cleanup kinds (app/workers/run.py).
Runbook: docs/backend/DISASTER_RECOVERY.md.
"""

from __future__ import annotations

import time
import uuid

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core import metrics
from app.core.config import get_settings
from app.ops import status

CHECK_INTERVAL_SECONDS = 5.0
_cached: tuple[float, bool] | None = None  # (read at, restricted)


def restricted() -> bool:
    """The recovery state, read from disk at most every CHECK_INTERVAL_SECONDS."""
    global _cached
    now = time.monotonic()
    if _cached is None or now - _cached[0] >= CHECK_INTERVAL_SECONDS:
        _cached = (now, status.read_recovery_state(get_settings())["restricted"])
    return _cached[1]


def reset_cache() -> None:
    global _cached
    _cached = None


class RecoveryGateMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/healthz" or not restricted():
            await self.app(scope, receive, send)
            return
        metrics.registry.inc("recovery_gate_rejections")
        request_id = uuid.uuid4().hex
        body: dict[str, object] = (
            {"status": "recovery_restricted"}
            if scope["path"] == "/readyz"
            else {
                "code": "service_in_recovery",
                "message": "The service is being restored. Try again later.",
                "request_id": request_id,
                "field_errors": [],
            }
        )
        headers = {"X-Request-ID": request_id, "X-ROVA-Mode": get_settings().mode, "Cache-Control": "no-store"}
        await JSONResponse(body, status_code=503, headers=headers)(scope, receive, send)
