from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core import metrics
from app.core.bodylimit import BodyLimitMiddleware
from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker
from app.core.errors import install_error_handlers
from app.core.httpcache import ResponseOptimizer
from app.core.middleware import RequestContextMiddleware, configure_logging
from app.core.recovery import RecoveryGateMiddleware
from app.domains.admin.router import router as admin_router
from app.domains.auth.demo import router as demo_router
from app.domains.auth.router import router as auth_router
from app.domains.billing.router import router as billing_router
from app.domains.creators.catalogue import admin_router as reward_admin_router
from app.domains.creators.router import router as creators_router
from app.domains.crowds.router import drain_late_fetches
from app.domains.crowds.router import router as crowds_router
from app.domains.discovery.local_awareness import router as local_awareness_router
from app.domains.discovery.router import router as discovery_router
from app.domains.engagement.router import router as engagement_router
from app.domains.maps.router import router as maps_router
from app.domains.media.router import router as media_router
from app.domains.notifications.router import router as notifications_router
from app.domains.support.router import router as support_router
from app.domains.users.recovery import router as recovery_router
from app.domains.users.router import router as users_router

API_PREFIX = "/api/v1"
CONTRACT_VERSION = "0.16.0"

DESCRIPTION = """
ROVA backend API. Conventions (docs/backend/API_ROUTES.md):

* JSON; UUID ids; UTC ISO 8601 timestamps; WGS84 lat/lon; money as integer minor units + ISO 4217 currency.
* Cursor pagination via opaque `cursor` / `next_cursor`.
* `Authorization: Bearer <access token>` from `/auth/google` or `/auth/refresh`.
* Accounts are for adults (18+). The first `/auth/google` sign-in needs `registration` (date of birth and the
  Terms and Privacy versions shown, from `GET /auth/policies`).
* `POST /me/delete` deactivates at once; `/auth/account/restore` restores within 30 days, then data is deleted.
* Errors: `{code, message, request_id, field_errors}`.
* Retried mutations accept `Idempotency-Key`.
* Crowd data is `observed | estimated | predicted | unavailable`; unavailable never means quiet.
* A saved place or footprint whose destination is withdrawn or deactivated stays listed with a historical summary
  and `destination_available: false`; that destination's own pages return 404.
* Every response carries `X-ROVA-Mode: demo|live`. Demo-only operations return 404 `demo_mode_disabled` in live.
"""


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    from app.core.config_check import enforce_startup
    from app.core.mode import ensure_mode

    enforce_startup(get_settings(), "api")  # a production API refuses to start on a fatal configuration problem
    async with get_sessionmaker()() as session:
        await ensure_mode(session)  # refuses to start on a demo/live mismatch or demo artefacts in live
    interval = get_settings().metrics_interval_seconds
    emitter = asyncio.create_task(metrics.emit_forever(interval)) if interval > 0 else None
    yield
    if emitter is not None:
        emitter.cancel()
    await drain_late_fetches()  # let started provider calls record their outcome
    await dispose_engine()


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)
    app = FastAPI(
        title="ROVA API",
        version=CONTRACT_VERSION,
        description=DESCRIPTION,
        lifespan=lifespan,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None if s.is_production else "/docs",
        redoc_url=None,
        servers=[{"url": "/", "description": "Same origin"}],
    )
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(ResponseOptimizer)  # JSON gzip + ETag/304 (app/core/httpcache.py)
    app.add_middleware(BodyLimitMiddleware, api_max_bytes=s.api_max_body_bytes, media_max_bytes=s.media_max_bytes)
    if s.cors_allow_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=s.cors_allow_origins,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        )
    app.add_middleware(RecoveryGateMiddleware)  # added last = outermost: nothing runs while restoring
    install_error_handlers(app)
    for r in (
        demo_router,
        auth_router,
        users_router,
        recovery_router,
        discovery_router,
        local_awareness_router,
        crowds_router,
        maps_router,
        engagement_router,
        media_router,
        notifications_router,
        support_router,
        billing_router,
        creators_router,
        reward_admin_router,
        admin_router,
    ):
        app.include_router(r, prefix=API_PREFIX)

    @app.get("/healthz", include_in_schema=False)
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    async def readyz() -> JSONResponse:
        try:
            async with get_sessionmaker()() as session:
                rev = await session.scalar(text("select version_num from alembic_version"))
            return JSONResponse({"status": "ready", "migration": rev, "mode": s.mode})
        except Exception:  # noqa: BLE001
            return JSONResponse({"status": "not_ready"}, status_code=503)

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        from fastapi.openapi.utils import get_openapi

        schema = get_openapi(
            title=app.title, version=app.version, description=app.description, routes=app.routes, servers=app.servers
        )
        schema["info"]["x-contract-owner"] = "Kiro Cloud (backend/)"
        schema["info"]["contact"] = {"name": "ROVA backend"}
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
