"""ASGI apps for the Sprint 4.5 end-to-end harness. Never deployed. Started by `sprint4_5_harness.py`.

`app`       the real ROVA application, plus test-only routes under `/__test__/`: mint a synthetic Google ID token
            (the JWKS is generated in this process), shift the presence clock, change selected runtime settings,
            reset per-process limits and report refused outbound connections.
`provider`  a mock BestTime HTTP server. The real BestTime client calls it over loopback, so its HTTP error
            handling is exercised. No data comes from BestTime.

Both processes refuse every non-loopback connection (audit hook) and count the attempts. Run uvicorn with
`--loop asyncio`: uvloop connects without raising the audit event.
"""

from __future__ import annotations

import asyncio
import copy
import json
import os
import sys
import time
import uuid
import zlib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

LOOPBACK = {"127.0.0.1", "::1", "localhost"}
BLOCKED: list[str] = []


def _guard(event: str, args: tuple) -> None:
    if event == "socket.connect":
        address = args[1]
        host = address[0] if isinstance(address, tuple) else None
    elif event == "socket.getaddrinfo":
        host = args[0]
    else:
        return
    if isinstance(host, bytes):
        host = host.decode("latin-1")
    if host and host not in LOOPBACK:
        BLOCKED.append(host)
        raise OSError("sprint4_5 harness: outbound connection refused")


sys.addaudithook(_guard)

import jwt  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402


async def _body(receive) -> bytes:  # noqa: ANN001
    data = b""
    while True:
        message = await receive()
        data += message.get("body", b"")
        if not message.get("more_body"):
            return data


async def _reply(send, status: int, payload: Any, headers: list | None = None) -> None:  # noqa: ANN001
    body = json.dumps(payload).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status,
            "headers": [(b"content-type", b"application/json"), *(headers or [])],
        }
    )
    await send({"type": "http.response.body", "body": body})


# --- ROVA application -----------------------------------------------------------------------------------------------

KID = "sprint45-synthetic-kid"
# Runtime settings the journeys may change. Nothing outside this list can be set.
SETTABLE = {
    "besttime_forecast_daily_limit",
    "besttime_quiet_nearby_protected_share",
    "besttime_forecast_monthly_limit",
    "besttime_total_monthly_limit",
    "besttime_ip_hourly_triggers",
    "besttime_user_daily_triggers",
    "presence_public_enabled",
    "access_token_ttl_seconds",
    "rate_limit_enabled",
}
_state: dict[str, Any] = {"clock_offset": 0}


def _build_rova():  # noqa: ANN202
    from app.core import ratelimit
    from app.core.config import get_settings
    from app.domains.auth import google
    from app.domains.crowds import presence
    from app.domains.crowds.besttime import service
    from app.main import app as rova_app

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    class SyntheticJwks(google.JwksCache):
        def __init__(self) -> None:
            super().__init__("test://jwks")
            public = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
            self._key = jwt.PyJWK.from_dict({**public, "kid": KID, "alg": "RS256"})

        async def get(self, kid: str) -> jwt.PyJWK:
            from app.core.errors import unauthorized

            if kid != KID:
                raise unauthorized("invalid_id_token", "unknown kid")
            return self._key

    google.set_jwks(SyntheticJwks())
    # Sprint 4.5 E-06/clock fix: one controlled test clock for every module that reads time through
    # app.core.db.utcnow (BestTime credit windows, live freshness, cooldowns, presence). Production code is unchanged;
    # this runs only in the harness process. The offset is set by POST /__test__/clock.
    import app.core.db as db_module

    def _sim_utcnow() -> datetime:
        return datetime.now(UTC) + timedelta(seconds=_state["clock_offset"])

    original = db_module.utcnow
    for name, module in list(sys.modules.items()):
        if not name.startswith("app") or module is None:
            continue
        if getattr(module, "utcnow", None) is original:
            module.utcnow = _sim_utcnow
    presence.utcnow = _sim_utcnow

    def id_token(sub: str) -> str:
        now = int(time.time())
        claims = {
            "iss": "https://accounts.google.com",
            "aud": get_settings().google_oauth_client_ids[0],
            "sub": sub,
            "iat": now,
            "exp": now + 3600,
            "email": f"{sub}@example.test",
            "email_verified": True,
            "jti": uuid.uuid4().hex,
        }
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": KID})

    async def control(scope, receive, send) -> None:  # noqa: ANN001
        name = scope["path"].removeprefix("/__test__/")
        data = json.loads(await _body(receive) or b"{}")
        if name == "id_token":
            await _reply(send, 200, {"id_token": id_token(data["sub"])})
        elif name == "clock":
            _state["clock_offset"] = int(data["offset_seconds"])
            await _reply(send, 200, {"server_time": presence.utcnow().isoformat()})
        elif name == "settings":
            settings = get_settings()
            before = {}
            for field, value in data.items():
                if field not in SETTABLE:
                    await _reply(send, 400, {"error": "setting not allowed"})
                    return
                before[field] = getattr(settings, field)
                setattr(settings, field, value)
            await _reply(send, 200, {"previous": before})
        elif name == "reset":
            ratelimit.reset_memory_store()
            service.reset_state()
            _state["clock_offset"] = 0
            await _reply(send, 200, {})
        elif name == "egress":
            await _reply(send, 200, {"refused": len(BLOCKED), "hosts": sorted(set(BLOCKED))})
        else:
            await _reply(send, 404, {})

    async def asgi(scope, receive, send) -> None:  # noqa: ANN001
        if scope["type"] == "http" and scope["path"].startswith("/__test__/"):
            await control(scope, receive, send)
        else:
            await rova_app(scope, receive, send)

    return asgi


# --- Mock BestTime provider -----------------------------------------------------------------------------------------

FIXTURES = BACKEND / "tests" / "besttime" / "fixtures"
MODES = ("ok", "unavailable", "timeout", "rate_limited", "server_error", "malformed")


def _build_provider():  # noqa: ANN202
    week = json.loads((FIXTURES / "forecast_ok.json").read_text())
    live = json.loads((FIXTURES / "live_ok.json").read_text())
    calls: list[dict] = []
    config: dict[str, Any] = {}
    venues: dict[str, dict] = {}  # venue_id -> venue_info
    by_query: dict[str, str] = {}

    def reset() -> None:
        config.clear()
        config.update(forecast="ok", live="ok", delay=0.02, unsupported=[], hang=6.0)

    reset()

    async def lookup(name: str, address: str) -> tuple[float, float, str]:
        """Coordinates and time zone of the catalogue venue the query was built from."""
        import asyncpg

        conn = await asyncpg.connect(os.environ["SPRINT45_DSN"])
        try:
            rows = await conn.fetch(
                "select d.timezone tz, ST_Y(d.location::geometry) lat, ST_X(d.location::geometry) lon, "
                "p.name place from destinations d left join places p on p.id = d.place_id "
                "where d.name = $1 and d.status = 'active'",
                name,
            )
        finally:
            await conn.close()
        for row in rows:
            if row["place"] and row["place"] in address:
                return row["lat"], row["lon"], row["tz"] or "Asia/Kolkata"
        if rows:
            return rows[0]["lat"], rows[0]["lon"], rows[0]["tz"] or "Asia/Kolkata"
        return 15.492, 73.774, "Asia/Kolkata"

    def week_body(info: dict) -> dict:
        body = copy.deepcopy(week)
        body["venue_info"] = {**info, **config.get("info", {})}  # field overrides for failure tests
        for day in body["analysis"]:  # open every hour, so results do not depend on the wall clock
            day["day_raw"] = [50] * 24
            day.pop("hour_analysis", None)
        return body

    def live_body(info: dict) -> dict:
        body = copy.deepcopy(live)
        local = datetime.now(ZoneInfo(info["venue_timezone"]))
        body["venue_info"] = {
            **info,
            "venue_open": "Open",
            "venue_current_localtime": local.strftime("%A %Y-%m-%d %I:%M%p"),
        }
        body["analysis"].update(hour_start=local.hour, hour_end=(local.hour + 1) % 24)
        body["analysis"]["venue_live_busyness"] = 20 + zlib.crc32(info["venue_id"].encode()) % 70
        return body

    async def asgi(scope, receive, send) -> None:  # noqa: ANN001
        if scope["type"] == "lifespan":
            while True:
                message = await receive()
                await send({"type": message["type"] + ".complete"})
                if message["type"] == "lifespan.shutdown":
                    return
        path, query = scope["path"], {k: v[0] for k, v in parse_qs(scope["query_string"].decode()).items()}
        if path == "/__control__":
            data = json.loads(await _body(receive) or b"{}")
            if data.pop("reset", False):
                reset()
                calls.clear()
            if data.pop("clear_calls", False):
                calls.clear()
            config.update(data)
            await _reply(send, 200, {"calls": calls, "config": config, "refused_egress": len(BLOCKED)})
            return
        op = "live" if path.endswith("/forecasts/live") else "forecast" if path.endswith("/forecasts") else "other"
        mode = config.get(op, "ok")
        name = query.get("venue_name") or venues.get(query.get("venue_id", ""), {}).get("venue_name")
        calls.append({"op": op, "mode": mode, "venue": name, "at": datetime.now(UTC).isoformat()})
        await asyncio.sleep(config["delay"])
        if mode == "timeout":
            await asyncio.sleep(config["hang"])
        if mode == "rate_limited":
            await _reply(send, 429, {"status": "Error"}, [(b"retry-after", b"60")])
        elif mode == "server_error":
            await _reply(send, 503, {"status": "Error"})
        elif mode == "malformed":
            await _reply(send, 200, {"status": "OK"})
        elif op == "forecast":
            if "venue_name" in query:
                key = f"{query['venue_name']}|{query['venue_address']}"
                venue_id = by_query.get(key)
                if venue_id is None:
                    lat, lon, tz = await lookup(query["venue_name"], query["venue_address"])
                    venue_id = by_query[key] = f"ven_SYN_{zlib.crc32(key.encode()):08x}"
                    venues[venue_id] = {
                        "venue_id": venue_id,
                        "venue_name": query["venue_name"],
                        "venue_address": query["venue_address"],
                        "venue_lat": lat,
                        "venue_lon": lon,
                        "venue_timezone": tz,
                        "venue_type": "OTHER",
                        "venue_types": [],
                    }
            else:
                venue_id = query.get("venue_id", "")
            info = venues.get(venue_id)
            if mode == "unavailable" or name in config["unsupported"] or info is None:
                await _reply(
                    send,
                    404,
                    {
                        "status": "Error",
                        "venue_info": info,
                        "resolution_info": {"code": "forecast_unavailable"},
                    },
                )
            else:
                await _reply(send, 200, week_body(info))
        elif op == "live" and query.get("venue_id") in venues:
            body = live_body(venues[query["venue_id"]])
            if mode == "unavailable":
                body["analysis"]["venue_live_busyness_available"] = False
                body["analysis"].pop("venue_live_busyness")
            await _reply(send, 200, body)
        else:
            await _reply(send, 404, {"status": "Error"})

    return asgi


def __getattr__(name: str) -> Any:  # build only the app uvicorn asks for
    if name == "app":
        return _build_rova()
    if name == "provider":
        return _build_provider()
    raise AttributeError(name)
