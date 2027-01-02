"""Unified location authorization (supersedes the separate crowd-contribution consent, 2026-12-17)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from tests import factories as f
from tests.conftest import authorize_location, sign_in

COLA = (15.0469, 73.9750)
URL = "/api/v1/me/location-authorization"


def fix(minutes_ago: float = 1) -> dict:
    return {
        "observations": [
            {
                "lat": COLA[0],
                "lon": COLA[1],
                "accuracy_m": 15,
                "observed_at": (datetime.now(UTC) - timedelta(minutes=minutes_ago)).isoformat(),
            }
        ]
    }


async def test_location_grant_enables_crowd_contribution_without_any_other_consent(client, session):
    await f.destination(session, "Cola", *COLA)
    u = await sign_in(client, "loc1")
    st = (await client.get(URL, headers=u["headers"])).json()
    assert st == {
        "status": "not_granted",
        "disclosure_version": None,
        "required_disclosure_version": "test-location-v1",
        "purposes": ["nearby_discovery", "crowd_intelligence"],
        "crowd_contribution_active": False,
        "updated_at": None,
        "adult_confirmed": False,
        "consent_generation": 1,
    }
    r = await client.post("/api/v1/crowds/observations", json=fix(), headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
    assert await f.raw(session, "select count(*) from sensitive.crowd_observations") == [(0,)]

    st = await authorize_location(client, u)  # the single permission interaction; no other consent granted
    assert st["status"] == "granted" and st["crowd_contribution_active"] is True
    me = (await client.get("/api/v1/me", headers=u["headers"])).json()
    assert me["location_authorization"]["status"] == "granted"
    assert {c["purpose"] for c in me["consents"]} == {"community_sharing", "crowd_alerts", "push_notifications"}
    r = await client.post("/api/v1/crowds/observations", json=fix(), headers=u["headers"])
    assert r.status_code == 200 and r.json() == {"accepted": 1, "discarded": 0}


async def test_no_separate_contribution_toggle_exists(client):
    u = await sign_in(client, "loc2")
    for purpose in ("location_contribution", "location"):
        r = await client.put(
            f"/api/v1/me/consents/{purpose}", json={"granted": True, "policy_version": "x"}, headers=u["headers"]
        )
        assert r.status_code == 422, purpose
    from app.main import app

    text = str(app.openapi())
    assert "location_contribution" not in text


async def test_outdated_or_unconfigured_disclosure_cannot_authorize(client, monkeypatch):
    u = await sign_in(client, "loc3")
    r = await client.put(
        URL, json={"granted": True, "disclosure_version": "old-general-location"}, headers=u["headers"]
    )
    assert r.status_code == 422 and r.json()["code"] == "disclosure_version_outdated"
    monkeypatch.setattr(get_settings(), "location_disclosure_version", None)  # live without owner-approved text
    r = await client.put(URL, json={"granted": True, "disclosure_version": "test-location-v1"}, headers=u["headers"])
    assert r.status_code == 503 and r.json()["code"] == "location_disclosure_not_configured"
    assert (await client.get(URL, headers=u["headers"])).json()["required_disclosure_version"] is None


async def test_disclosure_change_requires_reauthorization(client, session, monkeypatch):
    await f.destination(session, "Cola", *COLA)
    u = await sign_in(client, "loc4")
    await authorize_location(client, u)
    monkeypatch.setattr(get_settings(), "location_disclosure_version", "test-location-v2")
    st = (await client.get(URL, headers=u["headers"])).json()
    assert st["status"] == "reauthorization_required" and st["crowd_contribution_active"] is False
    r = await client.post("/api/v1/crowds/observations", json=fix(), headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
    await authorize_location(client, u, version="test-location-v2")
    assert (await client.post("/api/v1/crowds/observations", json=fix(), headers=u["headers"])).status_code == 200


async def test_revocation_stops_acceptance_purges_raw_and_is_audited(client, session):
    await f.destination(session, "Cola", *COLA)
    u, other = await sign_in(client, "loc5"), await sign_in(client, "loc6")
    for x in (u, other):
        await authorize_location(client, x)
        assert (await client.post("/api/v1/crowds/observations", json=fix(), headers=x["headers"])).status_code == 200
    assert await f.raw(session, "select count(*) from sensitive.crowd_observations") == [(2,)]
    st = await authorize_location(client, u, granted=False)
    assert st["status"] == "revoked" and st["crowd_contribution_active"] is False
    assert await f.raw(session, "select count(*) from sensitive.crowd_observations") == [(1,)]  # only the other user
    r = await client.post("/api/v1/crowds/observations", json=fix(0.5), headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "location_authorization_required"
    audit = await f.raw(
        session,
        "select details->>'granted' from audit_events where action = "
        "'location_authorization.updated' and actor_id = :i order by id",
        i=u["user"]["id"],
    )
    assert audit == [("true",), ("false",)]
    # revoking needs no current disclosure version (any value accepted)
    r = await client.put(URL, json={"granted": False, "disclosure_version": "anything"}, headers=u["headers"])
    assert r.status_code == 200


async def test_privacy_protections_unchanged(client, session):
    """Authorized contributions are still minimised, deduplicated and cohort-suppressed."""
    from app.domains.crowds import engine

    d = await f.destination(session, "Cola", *COLA)
    users = [await sign_in(client, f"k{i}") for i in range(4)]
    for x in users:
        await authorize_location(client, x)
        await client.post("/api/v1/crowds/observations", json=fix(), headers=x["headers"])
        await client.post("/api/v1/crowds/observations", json=fix(), headers=x["headers"])  # duplicate window
    assert await f.raw(session, "select count(*) from sensitive.crowd_observations") == [(4,)]
    cols = {
        c[0]
        for c in await f.raw(
            session,
            "select column_name from information_schema.columns where "
            "table_schema='sensitive' and table_name='crowd_observations'",
        )
    }
    assert cols.isdisjoint({"lat", "lon", "location", "user_id"})
    ws = (await f.raw(session, "select distinct window_start from sensitive.crowd_observations"))[0][0]
    await engine.aggregate_window(session, ws)
    await session.commit()
    assert await f.raw(session, "select contributor_count, suppressed from crowd_aggregates") == [
        (None, True)
    ]  # 4 < k=5
    c = (await client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    assert c["status"] == "unavailable"
