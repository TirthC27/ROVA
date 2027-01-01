from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import insert

from app.core.db import utcnow
from app.domains.crowds import engine
from app.domains.crowds.models import CrowdAggregate, CrowdObservation
from tests import factories as f
from tests.conftest import authorize_location, consent, sign_in

COLA = (15.0469, 73.9750)
AGONDA = (15.0419, 73.9867)
PALOLEM = (15.0100, 74.0232)


def obs(lat: float, lon: float, minutes_ago: float = 1, acc: float = 15) -> dict:
    t = datetime.now(UTC) - timedelta(minutes=minutes_ago)
    return {"lat": lat, "lon": lon, "accuracy_m": acc, "observed_at": t.isoformat()}


async def test_observations_require_consent_and_store_no_coordinates(client, session):
    d = await f.destination(session, "Cola", *COLA)
    u = await sign_in(client, "c1")
    r = await client.post("/api/v1/crowds/observations", json={"observations": [obs(*COLA)]}, headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
    await authorize_location(client, u)
    first = obs(*COLA)
    duplicate = {**first, "accuracy_m": 30}  # same fix time => same window regardless of wall-clock boundaries
    batch = {
        "observations": [
            first,
            duplicate,
            obs(18.0, 72.0),
            obs(*COLA, acc=150),
            obs(*COLA, minutes_ago=30),
        ]
    }
    r = await client.post("/api/v1/crowds/observations", json=batch, headers=u["headers"])
    assert r.status_code == 422  # accuracy > 100 rejected by schema
    batch["observations"].pop(3)
    r = await client.post("/api/v1/crowds/observations", json=batch, headers=u["headers"])
    assert r.status_code == 200, r.text
    # 1 counted; 1 duplicate in same window; 1 not near any destination; 1 too old
    assert r.json() == {"accepted": 1, "discarded": 3}
    cols = await f.raw(
        session,
        "select column_name from information_schema.columns "
        "where table_schema='sensitive' and table_name='crowd_observations'",
    )
    names = {c[0] for c in cols}
    assert names.isdisjoint({"lat", "lon", "location", "user_id", "geom"})
    rows = await f.raw(session, "select destination_id from sensitive.crowd_observations")
    assert rows == [(d,)]


async def _contributors(session, dest_id: uuid.UUID, n: int, window: datetime) -> None:
    for _ in range(n):
        await session.execute(
            insert(CrowdObservation).values(
                destination_id=dest_id, window_start=window, contributor_hash=uuid.uuid4().bytes * 2, accuracy_m=10
            )
        )
    await session.commit()


async def _history(session, dest_id: uuid.UUID, counts: list[int | None], end: datetime) -> None:
    for i, c in enumerate(counts):
        await session.execute(
            insert(CrowdAggregate).values(
                destination_id=dest_id,
                window_start=end - timedelta(minutes=15 * (i + 1)),
                window_minutes=15,
                contributor_count=c,
                suppressed=c is None,
                level=None,
            )
        )
    await session.commit()


async def test_small_cohorts_are_suppressed_and_unavailable(client, session):
    d = await f.destination(session, "Cola", *COLA)
    w = engine.window_floor(utcnow(), 15) - timedelta(minutes=15)
    await _history(session, d, [10] * 20, w)
    await _contributors(session, d, 9, w)  # below k=10
    await engine.aggregate_window(session, w)
    await engine.refresh_conditions(session)
    await session.commit()
    agg = await f.raw(
        session, "select contributor_count, suppressed, level from crowd_aggregates where window_start=:w", w=w
    )
    assert agg == [(None, True, None)]
    c = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    assert c["status"] == "unavailable" and c["level"] is None and c["reason"] == "insufficient_sample"
    assert c["estimated_visitors"] is None


async def test_level_is_relative_to_own_baseline(client, session):
    d = await f.destination(session, "Cola", *COLA)
    w = engine.window_floor(utcnow(), 15) - timedelta(minutes=15)
    await _history(session, d, [None] * 5 + [11, 12, 13, 14, 15, 30, 35, 40, 45, 50, 55, 60], w)
    await _contributors(session, d, 11, w)
    await engine.aggregate_window(session, w)
    await engine.refresh_conditions(session)
    await session.commit()
    c = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    assert c["status"] == "estimated" and c["level"] == "low" and c["basis"] == "rova_contributor_sample"
    assert c["estimated_visitors"] is None, "never extrapolate visitors from a contributor sample"
    assert c["confidence"] == "low" and c["valid_until"]


async def test_insufficient_history_is_unavailable(client, session):
    d = await f.destination(session, "New", *COLA)
    w = engine.window_floor(utcnow(), 15) - timedelta(minutes=15)
    await _contributors(session, d, 30, w)
    await engine.aggregate_window(session, w)
    await engine.refresh_conditions(session)
    await session.commit()
    c = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    assert c["status"] == "unavailable" and c["reason"] == "insufficient_history"


async def test_authorized_source_is_observed_and_stale_becomes_unavailable(client, session):
    from app.core.models import ServiceApiKey
    from app.core.security import sha256

    d = await f.destination(session, "Fort", *COLA, category="fort")
    src = await f.source(session, "test-gate-counts", "crowd")
    session.add(
        ServiceApiKey(name="gate", key_hash=sha256("svc-key-123456"), scopes=["ingest:crowd"], data_source_id=src)
    )
    await session.commit()
    now = datetime.now(UTC)
    body = {
        "readings": [
            {
                "destination_id": str(d),
                "observed_at": now.isoformat(),
                "valid_for_minutes": 30,
                "visitor_count": 900,
                "capacity": 1000,
            }
        ]
    }
    assert (await client.post("/api/v1/ingest/crowd-readings", json=body)).status_code == 401
    r = await client.post("/api/v1/ingest/crowd-readings", json=body, headers={"X-Service-Key": "svc-key-123456"})
    assert r.json() == {"accepted": 1, "discarded": 0}
    await engine.refresh_conditions(session)
    await session.commit()
    c = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    assert c["status"] == "observed" and c["level"] == "high" and c["estimated_visitors"] == 900
    await f.raw(session, "update crowd_conditions set valid_until = now() - interval '1 minute'")
    await session.commit()
    c = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    assert c["status"] == "unavailable" and c["reason"] == "stale"


async def test_heatmap_exposes_only_venue_aggregates(client, session):
    d = await f.destination(session, "Cola", *COLA)
    await f.raw(
        session,
        "insert into crowd_conditions (destination_id, status, level, basis, confidence, as_of, "
        "valid_until) values (:d, 'estimated', 'moderate', 'rova_contributor_sample', 'low', now(), "
        "now() + interval '30 minutes')",
        d=d,
    )
    await session.commit()
    r = await client.get("/api/v1/crowds/heatmap", params={"bbox": "73.9,15.0,74.1,15.1"})
    cells = r.json()["cells"]
    assert len(cells) == 1 and set(cells[0]) == {"destination_id", "location", "level", "status", "confidence"}
    assert "contributor" not in json.dumps(r.json())


async def _set_condition(session, d, level: str | None) -> None:
    if level is None:
        return
    await f.raw(
        session,
        "insert into crowd_conditions (destination_id, status, level, basis, confidence, as_of, "
        "valid_until) values (:d, 'estimated', :l, 'rova_contributor_sample', 'medium', now(), "
        "now() + interval '30 minutes')",
        d=d,
        l=level,
    )
    await session.commit()


async def test_quiet_nearby_verified_and_unverified(client, session):
    origin = await f.destination(session, "Busy", *COLA)
    quieter = await f.destination(session, "Quieter", *AGONDA)
    busier = await f.destination(session, "Same", *PALOLEM)
    unknown = await f.destination(session, "Unknown", COLA[0] + 0.02, COLA[1])
    await _set_condition(session, origin, "moderate")
    await _set_condition(session, quieter, "low")
    await _set_condition(session, busier, "high")
    r = await client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin)})
    assert r.status_code == 200, r.text
    body = r.json()
    alts = {a["destination_id"]: a for a in body["alternatives"]}
    assert str(busier) not in alts, "never recommend a busier place"
    # Contributor levels are relative to each venue's own history: low now, never "quieter than" (FINDING-1004).
    assert alts[str(quieter)]["verification"] == "verified_low"
    texts = [r["text"] for r in alts[str(quieter)]["reasons"] if r["code"] == "less_crowded"]
    assert texts == ["Low compared with this place's own usual level (estimate from ROVA participants)"]
    assert all(a["verification"] != "verified_quieter" for a in body["alternatives"])
    assert alts[str(unknown)]["verification"] == "unverified"
    assert alts[str(unknown)]["crowd"]["status"] == "unavailable"
    assert {r["code"] for r in alts[str(unknown)]["reasons"]} >= {"unverified_crowd"}
    assert "less_crowded" not in {r["code"] for r in alts[str(unknown)]["reasons"]}
    assert body["alternatives"][0]["destination_id"] == str(quieter)
    assert body["availability"] == "available"


async def test_quiet_nearby_without_evidence_is_unverified_only(client, session):
    await f.destination(session, "A", *COLA)
    await f.destination(session, "B", *AGONDA)
    r = (await client.get("/api/v1/quiet-nearby", params={"lat": COLA[0], "lon": COLA[1]})).json()
    assert r["availability"] == "unverified_only"
    assert all(a["verification"] == "unverified" for a in r["alternatives"])


async def test_quiet_nearby_excludes_closed_places(client, session):
    origin = await f.destination(session, "O", *COLA)
    await f.destination(
        session, "Closed", *AGONDA, hours=[{"day": d, "open": "00:00", "close": "00:01"} for d in range(7)]
    )
    r = (await client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin)})).json()
    assert r["availability"] == "no_candidates"


async def test_crowd_alerts_opt_in_dedupe_and_throttle(client, session):
    d = await f.destination(session, "Cola", *COLA)
    u = await sign_in(client, "alerts")
    r = await client.post(
        "/api/v1/crowd-alerts", json={"destination_id": str(d), "trigger_level": "low"}, headers=u["headers"]
    )
    assert r.status_code == 403
    await consent(client, u, "crowd_alerts")
    r = await client.post(
        "/api/v1/crowd-alerts", json={"destination_id": str(d), "trigger_level": "low"}, headers=u["headers"]
    )
    assert r.status_code == 201
    await _set_condition(session, d, "low")
    assert await engine.evaluate_alerts(session) == 1
    await session.commit()
    assert await engine.evaluate_alerts(session) == 0  # throttled
    await session.commit()
    inbox = (await client.get("/api/v1/notifications", headers=u["headers"])).json()
    assert inbox["unread_count"] == 1 and inbox["items"][0]["type"] == "crowd_alert"
    assert inbox["items"][0]["deep_link"] == f"rova://destinations/{d}"
    # revoking consent deletes subscriptions
    await consent(client, u, "crowd_alerts", granted=False)
    assert (await client.get("/api/v1/crowd-alerts", headers=u["headers"])).json() == []


async def test_retention_purge(session):
    d = await f.destination(session, "Cola", *COLA)
    w = engine.window_floor(utcnow(), 15)
    await _contributors(session, d, 3, w)
    await f.raw(session, "update sensitive.crowd_observations set received_at = now() - interval '3 days'")
    await session.commit()
    assert await engine.purge_observations(session) == 3


async def test_predictions_require_validated_history(client, session):
    from app.domains.billing.models import Entitlement

    d = await f.destination(session, "Cola", *COLA, tz="UTC")
    u = await sign_in(client, "plus")
    assert (
        await client.get("/api/v1/crowds/predictions", params={"destination_id": str(d)}, headers=u["headers"])
    ).status_code == 403
    session.add(
        Entitlement(
            user_id=uuid.UUID(u["user"]["id"]),
            source="admin_grant",
            status="active",
            is_paid=False,
            starts_at=utcnow() - timedelta(minutes=1),
            ends_at=utcnow() + timedelta(days=1),
        )
    )
    await session.commit()
    r = (await client.get("/api/v1/crowds/predictions", params={"destination_id": str(d)}, headers=u["headers"])).json()
    assert r["status"] == "unavailable" and r["reason"] == "insufficient_history" and r["windows"] == []

    # 10 weeks of hourly history with a strong daily pattern (TEST data): busy 11-15h, quiet otherwise
    now = utcnow().replace(minute=0, second=0, microsecond=0)
    rows = []
    for h in range(24 * 7 * 10):
        t = now - timedelta(hours=h + 1)
        lvl = "high" if 11 <= t.hour <= 15 else "low"
        rows.append(
            {
                "destination_id": d,
                "window_start": t,
                "window_minutes": 15,
                "contributor_count": 10,
                "suppressed": False,
                "level": lvl,
            }
        )
    await session.execute(insert(CrowdAggregate), rows)
    await session.commit()
    res = await engine.train_destination(session, d)
    await session.commit()
    assert res.status == "ready" and res.holdout_accuracy == 1.0 and res.holdout_accuracy > res.baseline_accuracy
    r = (
        await client.get(
            "/api/v1/crowds/predictions", params={"destination_id": str(d), "day": "tomorrow"}, headers=u["headers"]
        )
    ).json()
    assert r["status"] == "predicted" and len(r["windows"]) > 0
    assert r["best_time"]["level"] == "low"
    assert all((w["level"] == "high") == (11 <= int(w["window_start"][11:13]) <= 15) for w in r["windows"])


async def test_prediction_fails_validation_on_noise(session):
    import random

    d = await f.destination(session, "Noise", *COLA, tz="UTC")
    rng = random.Random(7)
    now = utcnow().replace(minute=0, second=0, microsecond=0)
    rows = [
        {
            "destination_id": d,
            "window_start": now - timedelta(hours=h + 1),
            "window_minutes": 15,
            "contributor_count": 10,
            "suppressed": False,
            "level": rng.choice(["low", "moderate", "high"]),
        }
        for h in range(24 * 7 * 10)
    ]
    await session.execute(insert(CrowdAggregate), rows)
    await session.commit()
    res = await engine.train_destination(session, d)
    assert res.status == "failed_validation"
