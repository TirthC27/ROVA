"""ASGI app for the multi-worker benchmarks: the real ROVA app with a mock BestTime provider. Never deployed.

Started by `multiworker_bench.py` as `uvicorn --app-dir scripts bench_server:app --workers N`. Every worker imports this
module, so each one installs its own mock client; the real client is never constructed.

Environment (set by the launcher):
  BENCH_APP_DIR      backend directory whose `app` is served (lets the same harness run an older commit)
  BENCH_DB_URL       scratch database (name must contain `test` or `bench`)
  BENCH_EVENTS       file that receives one JSON line per mock provider call and per ledger reservation
  BENCH_LIMIT_*      FORECAST_DAILY, FORECAST_MONTHLY, TOTAL_MONTHLY credit limits of the scratch run

Per request it adds the response headers `x-bench-queries` (SQL statements) and `x-bench-pid`, and honours the request
headers `x-bench-id` (copied into the events) and `x-bench-delay-ms` (mock provider latency, default 300).
"""

from __future__ import annotations

import contextvars
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import crowd_benchmark as cb  # noqa: E402

APP_DIR = os.environ["BENCH_APP_DIR"]
sys.path.insert(0, APP_DIR)  # ahead of the directory crowd_benchmark added
cb.check_target(os.environ["BENCH_DB_URL"])
cb.bootstrap_env(os.environ["BENCH_DB_URL"])
import tests.conftest  # noqa: E402, F401  (synthetic test secrets)

_daily = os.environ.get("BENCH_LIMIT_FORECAST_DAILY", "1000000")
_monthly = os.environ.get("BENCH_LIMIT_FORECAST_MONTHLY", "10000000")
os.environ.update(
    {
        "ROVA_BESTTIME_ENABLED": "true",
        "ROVA_BESTTIME_API_KEY_PRIVATE": "pri_" + "a" * 32,  # synthetic
        "ROVA_BESTTIME_API_KEY_PUBLIC": "pub_" + "b" * 32,  # synthetic
        "ROVA_BESTTIME_BASE_URL": "http://127.0.0.1:9",  # unreachable, should the real client ever be built
        "ROVA_BESTTIME_FORECAST_DAILY_LIMIT": _daily,
        "ROVA_BESTTIME_FORECAST_MONTHLY_LIMIT": _monthly,
        "ROVA_BESTTIME_QUERY_DAILY_LIMIT": "0",
        "ROVA_BESTTIME_QUERY_MONTHLY_LIMIT": "0",
        "ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT": os.environ.get("BENCH_LIMIT_TOTAL_MONTHLY", _monthly),
        # Abuse limits raised so that they do not stop the load (they are per process without Redis).
        "ROVA_BESTTIME_USER_DAILY_TRIGGERS": "1000000",
        "ROVA_BESTTIME_IP_HOURLY_TRIGGERS": "1000000",
    }
)

from sqlalchemy import event  # noqa: E402

from app.core.db import get_engine  # noqa: E402
from app.domains.crowds.besttime import credits, service  # noqa: E402
from app.main import app as rova_app  # noqa: E402

REQUEST_ID: contextvars.ContextVar[str] = contextvars.ContextVar("bench_id", default="")
DELAY: contextvars.ContextVar[float] = contextvars.ContextVar("bench_delay", default=0.3)
_events = os.open(os.environ["BENCH_EVENTS"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)


def record(**kw: object) -> None:
    # One small O_APPEND write per line, so lines from several workers do not interleave.
    os.write(_events, (json.dumps({"request": REQUEST_ID.get(), "pid": os.getpid(), **kw}) + "\n").encode())


Base = type(cb.bench_client())


class Mock(Base):
    @property
    def delay(self) -> float:
        return DELAY.get()

    @delay.setter
    def delay(self, value: float) -> None:  # FakeClient.__init__ assigns it
        pass

    async def forecast_new(self, q):  # noqa: ANN001, ANN201
        record(call="forecast_new")
        return await super().forecast_new(q)

    async def forecast_refresh(self, venue_id):  # noqa: ANN001, ANN201
        record(call="forecast_refresh")
        return await super().forecast_refresh(venue_id)

    async def live(self, venue_id, now=None):  # noqa: ANN001, ANN201
        record(call="live")
        return await super().live(venue_id, now)


service.set_client(Mock())

_reserve = credits.reserve


async def _recorded_reserve(*args, **kwargs):  # noqa: ANN002, ANN003, ANN202
    usage_id = await _reserve(*args, **kwargs)
    record(usage_id=usage_id)
    return usage_id


credits.reserve = _recorded_reserve


@event.listens_for(get_engine().sync_engine, "before_cursor_execute")
def _count(conn, cursor, statement, parameters, context, executemany):  # noqa: ANN001, ANN202, ARG001
    box = cb.QUERIES.get()
    if box is not None:
        box[0] += 1


async def app(scope, receive, send):  # noqa: ANN001, ANN201
    if scope["type"] != "http":
        await rova_app(scope, receive, send)
        return
    headers = dict(scope["headers"])
    REQUEST_ID.set(headers.get(b"x-bench-id", b"").decode())
    DELAY.set(float(headers.get(b"x-bench-delay-ms", b"300")) / 1000)
    box = [0]
    cb.QUERIES.set(box)

    async def send_wrapper(message):  # noqa: ANN001, ANN202
        if message["type"] == "http.response.start":
            extra = [(b"x-bench-queries", str(box[0]).encode()), (b"x-bench-pid", str(os.getpid()).encode())]
            message["headers"] = list(message["headers"]) + extra
        await send(message)

    await rova_app(scope, receive, send_wrapper)
