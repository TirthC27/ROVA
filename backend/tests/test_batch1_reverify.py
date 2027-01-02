"""Batch 1 re-verification of earlier corrections: FINDING-1000, 1010, 1011, 2507, 4506 and 4511.

Existing coverage that is not repeated here: test_cursor_validation (bad cursors), besttime/test_demand_auth
(anonymous demand), test_forwarded_headers (proxy trust), test_db_outage (timeouts, pool)."""

from __future__ import annotations

import logging
import logging.config
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest
import uvicorn
import yaml
from fastapi.routing import APIRoute
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.core import db
from app.core.config import get_settings
from app.core.deps import optional_user
from app.core.middleware import JsonFormatter, configure_logging
from app.domains.creators.models import ReferralAttribution
from app.domains.crowds.besttime.models import BestTimeInflight, BestTimeUsage
from app.domains.discovery import service as discovery_service
from app.domains.engagement.models import Footprint, WishlistItem
from app.domains.notifications.models import Notification
from app.main import app
from tests import factories as f
from tests.besttime.test_service import _dest, fake  # noqa: F401  (fixture)
from tests.conftest import google_token, sign_in
from tests.test_billing_creators import _approved_creator, _publish_terms

ROOT = Path(__file__).resolve().parents[2]
COLA = (15.0469, 73.9750)


# --- FINDING-1000: every cursor can be followed to the end ------------------------------------------------------

# Seven rows with repeated timestamps, so that pages split inside a tie and the id tiebreak is exercised.
STAMPS = [datetime(2026, 12, 1, 10, 0, tzinfo=UTC) + timedelta(minutes=m) for m in (0, 1, 1, 1, 2, 2, 3)]


async def _walk(client, path: str, headers: dict, key, params: dict | None = None) -> list:  # noqa: ANN001
    seen, cursor, pages = [], None, 0
    while True:
        q = {"limit": 2, **(params or {}), **({"cursor": cursor} if cursor else {})}
        r = await client.get(path, params=q, headers=headers)
        assert r.status_code == 200, r.text
        seen += [key(i) for i in r.json()["items"]]
        cursor, pages = r.json()["next_cursor"], pages + 1
        assert pages <= len(STAMPS), "the cursor never terminates"
        if cursor is None:
            assert pages == 4
            return seen


async def _saved_and_visited(session, user_id: uuid.UUID) -> tuple[set[str], set[str]]:  # noqa: ANN001
    places, prints = set(), set()
    for i, at in enumerate(STAMPS):
        d = await f.destination(session, f"Page {i}", COLA[0] + 0.01 * i, COLA[1])
        fp = Footprint(
            id=uuid.uuid4(),
            user_id=user_id,
            destination_id=d,
            visited_at=at,
            location_verified=False,
            visibility="private",
            experience_tags=[],
            created_at=at,
        )
        session.add_all([WishlistItem(user_id=user_id, destination_id=d, updated_at=at), fp])
        places.add(str(d))
        prints.add(str(fp.id))
    await session.commit()
    return places, prints


async def test_wishlist_and_footprint_cursors_reach_every_record_once(client, session):
    user = await sign_in(client, "pager")
    places, prints = await _saved_and_visited(session, uuid.UUID(user["user"]["id"]))
    for path, key, expected, params in (
        ("/api/v1/wishlist", lambda i: i["destination_id"], places, None),
        ("/api/v1/wishlist", lambda i: i["destination_id"], places, {"since": "2026-11-01T00:00:00Z"}),
        ("/api/v1/footprints", lambda i: i["id"], prints, None),
    ):
        seen = await _walk(client, path, user["headers"], key, params)
        assert len(seen) == len(expected) and set(seen) == expected, (path, params)
        assert (await client.get(path, params={"limit": 2})).status_code == 401


async def test_notification_cursor_reaches_every_record_once(client, session):
    user = await sign_in(client, "pager-notes")
    notes = [
        Notification(
            id=uuid.uuid4(),
            user_id=uuid.UUID(user["user"]["id"]),
            type="support",
            title=f"TEST {i}",
            body="TEST",
            created_at=at,
        )
        for i, at in enumerate(STAMPS)
    ]
    session.add_all(notes)
    await session.commit()
    seen = await _walk(client, "/api/v1/notifications", user["headers"], lambda i: i["id"])
    assert len(seen) == len(notes) and set(seen) == {str(n.id) for n in notes}
    assert (await client.get("/api/v1/notifications", params={"limit": 2})).status_code == 401


async def test_creator_referral_cursor_reaches_every_record_once(client, session):
    await _publish_terms(session)
    creator, me = await _approved_creator(client, session, "pagecreator")
    creator_id = await session.scalar(
        text("select id from creators where referral_code = :c"), {"c": me["creator"]["referral_code"]}
    )
    for at in STAMPS:
        fan = uuid.uuid4()
        await f.raw(session, "insert into users (id) values (:u)", u=fan)
        # Distinct timestamps identify the rows (items are anonymous); ties are kept.
        session.add(ReferralAttribution(creator_id=creator_id, referred_user_id=fan, status="joined", attributed_at=at))
    await session.commit()
    seen = await _walk(client, "/api/v1/creators/referrals", creator["headers"], lambda i: i["attributed_at"])
    assert [datetime.fromisoformat(s) for s in seen] == sorted(STAMPS, reverse=True)
    assert (await client.get("/api/v1/creators/referrals", params={"limit": 2})).status_code == 401


# --- FINDING-1010: a rejected request never pays ----------------------------------------------------------------

PAID = ("/api/v1/crowds/conditions", "/api/v1/crowds/typical-week", "/api/v1/quiet-nearby")


async def test_rejected_credentials_cause_no_paid_operation(client, session, fake):  # noqa: ANN001, F811
    did = await _dest(session)
    gone = await sign_in(client, "signed-out")
    assert (await client.post("/api/v1/auth/logout", headers=gone["headers"])).status_code == 204
    suspended = await sign_in(client, "suspended")
    await f.raw(session, "update users set status = 'suspended' where id = :u", u=suspended["user"]["id"])
    await session.commit()
    client.headers.pop("Authorization")
    for path in PAID:
        for headers, status in (
            ({"Authorization": "Bearer not-a-token"}, 401),
            (gone["headers"], 401),
            (suspended["headers"], 403),
        ):
            r = await client.get(path, params={"destination_id": str(did), "fetch": "demand"}, headers=headers)
            assert r.status_code == status, (path, r.text)
    assert fake.calls == []
    await session.rollback()
    for model in (BestTimeUsage, BestTimeInflight):
        assert await session.scalar(select(func.count()).select_from(model)) == 0


# --- FINDING-1011: the sign-in limit cannot be sidestepped with a forged header ---------------------------------


async def test_forged_forwarded_for_does_not_reset_the_sign_in_limit(monkeypatch):
    monkeypatch.setenv("FORWARDED_ALLOW_IPS", "")  # the container image default
    config = uvicorn.Config(app, log_config=None, lifespan="off")
    config.load()
    transport = httpx.ASGITransport(app=config.loaded_app, client=("203.0.113.9", 40000))
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        got = [
            (
                await c.post(
                    "/api/v1/auth/google",
                    json={"id_token": "x" * 32},
                    headers={"X-Forwarded-For": f"198.51.100.{i}"},
                )
            ).status_code
            for i in range(22)
        ]
        assert 429 not in got[:20] and got[20:] == [429, 429]
        assert (await c.post("/api/v1/auth/google", json={"id_token": google_token("x")})).status_code == 429


# --- FINDING-2507: optional sign-in in the contract matches the routes ------------------------------------------


def _dependencies(dependant):  # noqa: ANN001, ANN202
    for d in dependant.dependencies:
        yield d.call
        yield from _dependencies(d)


def _routes(routes) -> list[APIRoute]:  # noqa: ANN001
    out = []
    for r in routes:
        if isinstance(r, APIRoute):
            out.append(r)
        elif hasattr(r, "original_router"):  # included routers kept as a tree by newer FastAPI
            out += _routes(r.original_router.routes)
    return out


def test_optional_sign_in_operations_are_declared_optional_and_no_others():
    doc = yaml.safe_load((ROOT / "contracts" / "openapi.yaml").read_text())
    declared = {
        op["operationId"]
        for ops in doc["paths"].values()
        for op in ops.values()
        if {} in op.get("security", []) and {"BearerAuth": []} in op["security"]
    }
    routed = {r.operation_id for r in _routes(app.routes) if optional_user in set(_dependencies(r.dependant))}
    assert len(routed) >= 10, sorted(routed)
    assert declared == routed


@pytest.mark.parametrize("path", ["/api/v1/explore?lat=15&lon=73", "/api/v1/destinations/{d}", "/api/v1/plans"])
async def test_optional_routes_serve_anonymous_and_reject_a_bad_token(client, session, path):
    url = path.replace("{d}", str(await f.destination(session, "Open", *COLA)))
    assert (await client.get(url)).status_code == 200
    assert (await client.get(url, headers={"Authorization": "Bearer nope"})).status_code == 401


# --- FINDING-4506: error logs carry no bound values or row contents ---------------------------------------------

PRIVATE = ("private-review-text", "private-title", "15.55501")


@pytest.mark.parametrize(
    "statement",
    [
        # PostgreSQL's DETAIL quotes the whole failing row (not-null, check) or the key values (unique).
        "insert into data_sources (key, name, kind, license_name, attribution_text) values (:a, :b, 'x', :c, 'x')",
        "insert into data_sources (id, key, name, kind, license_name, attribution_text) values "
        "(gen_random_uuid(), 'k', :b, 'not-a-kind', :c, :a)",
        "insert into data_sources (id, key, name, kind, license_name, attribution_text) values "
        "(gen_random_uuid(), :a, :b, 'destinations', :c, 'x'), (gen_random_uuid(), :a, :b, 'destinations', :c, 'x')",
    ],
    ids=["not-null", "check", "unique"],
)
async def test_an_unhandled_database_error_logs_no_user_values(monkeypatch, caplog, statement):
    async def broken(session, *args, **kwargs):  # noqa: ANN001, ANN002, ANN003
        await session.execute(text(statement), dict(zip("abc", PRIVATE, strict=True)))

    monkeypatch.setattr(discovery_service, "nearby", broken)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    with caplog.at_level(logging.WARNING):
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            r = await c.get("/api/v1/destinations", params={"lat": COLA[0], "lon": COLA[1]})
    assert r.status_code == 500 and r.json()["code"] == "internal_error"
    [record] = [x for x in caplog.records if x.name == "rova.errors"]
    line = JsonFormatter().format(record)
    assert "IntegrityError" in line and r.json()["request_id"] in line  # still diagnosable
    for value in PRIVATE:
        assert value not in line and value not in r.text, value


async def test_the_server_log_of_a_database_error_carries_no_row_values(session, capsys):
    """The application re-raises unhandled errors and uvicorn logs them again; that line must be redacted too."""
    root, server = logging.getLogger(), logging.getLogger("uvicorn")
    saved = (root.handlers[:], root.level, server.handlers[:], server.propagate)
    try:
        logging.config.dictConfig(uvicorn.config.LOGGING_CONFIG)  # what the container command does first
        configure_logging("WARNING")
        try:
            await session.execute(
                text("insert into data_sources (key, name, kind) values (:a, :b, 'x')"),
                {"a": PRIVATE[0], "b": PRIVATE[1]},
            )
        except IntegrityError:
            logging.getLogger("uvicorn.error").exception("Exception in ASGI application")
        out = capsys.readouterr()
    finally:
        root.handlers[:], server.handlers[:], server.propagate = saved[0], saved[2], saved[3]
        root.setLevel(saved[1])
    printed = out.out + out.err
    assert "Exception in ASGI application" in printed and "IntegrityError" in printed
    for value in PRIVATE[:2]:
        assert value not in printed, value


# --- FINDING-4511: an unreachable database is a retryable 503 ---------------------------------------------------


async def test_unreachable_database_answers_503_on_signed_in_and_public_reads(client, session, monkeypatch):
    user = await sign_in(client, "outage")
    did = await f.destination(session, "Outage", *COLA)
    # Only this process's engine is pointed at a closed port; no database is stopped.
    await db.dispose_engine()
    monkeypatch.setattr(get_settings(), "database_url", "postgresql+asyncpg://rova:rova@127.0.0.1:1/rova")
    try:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
            for url, headers in (
                ("/api/v1/me", user["headers"]),
                (f"/api/v1/destinations/{did}", {}),
                ("/api/v1/explore?lat=15&lon=73", {}),
            ):
                r = await c.get(url, headers=headers)
                assert r.status_code == 503, (url, r.text)
                assert r.json()["code"] == "database_unavailable"
                assert r.headers["retry-after"] == "5" and r.headers["x-request-id"] == r.json()["request_id"]
    finally:
        await db.dispose_engine()
        monkeypatch.undo()
