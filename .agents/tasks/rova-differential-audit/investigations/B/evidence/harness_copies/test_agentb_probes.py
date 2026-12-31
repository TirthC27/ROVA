"""Agent B audit probes (not application tests). Copied into the exported snapshot's tests/ directory under /tmp so
the repository fixtures (real PostGIS, Alembic schema, static JWKS) apply. Each test asserts the EXPECTED behaviour;
a failure is evidence of the defect named in the docstring. Observed values are appended to TMP/B/probe_results.jsonl.
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from tests import factories as f
from tests.conftest import authorize_location, consent, sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "B" / "probe_results.jsonl"
COLA = (15.0469, 73.9750)
AGONDA = (15.0433, 73.9863)
PALOLEM = (15.0100, 74.0232)


def record(probe: str, **data) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as fh:
        fh.write(json.dumps({"probe": probe, **data}, default=str) + "\n")


@pytest.fixture
async def raw_client():
    """Like `client`, but unhandled server errors come back as HTTP 500 instead of raising in the test."""
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def fix(lat=COLA[0], lon=COLA[1], acc=20) -> dict:
    return {
        "current_lat": lat,
        "current_lon": lon,
        "accuracy_m": acc,
        "observed_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
    }


async def _follow(c, url, headers, params=None):
    params = {**(params or {}), "limit": 1}
    first = await c.get(url, params=params, headers=headers)
    assert first.status_code == 200, first.text
    cur = first.json()["next_cursor"]
    assert cur, "expected a next_cursor"
    second = await c.get(url, params={**params, "cursor": cur}, headers=headers)
    record(f"pagination {url}", page1=first.status_code, page2=second.status_code,
           page2_code=second.json().get("code"))
    return second


async def test_p01_wishlist_second_page(raw_client, session):
    """GET /wishlist next_cursor must return page 2."""
    u = await sign_in(raw_client, "p01")
    for i in range(3):
        d = await f.destination(session, f"W{i}", COLA[0] + i * 0.001, COLA[1])
        assert (await raw_client.put(f"/api/v1/wishlist/{d}", headers=u["headers"])).status_code == 200
    r = await _follow(raw_client, "/api/v1/wishlist", u["headers"])
    assert r.status_code == 200, r.text


async def test_p02_my_footprints_second_page(raw_client, session):
    """GET /footprints next_cursor must return page 2."""
    u = await sign_in(raw_client, "p02")
    d = await f.destination(session, "FP", *COLA)
    for _ in range(3):
        r = await raw_client.post("/api/v1/footprints", headers=u["headers"], json={"destination_id": str(d), **fix()})
        assert r.status_code == 201, r.text
    r = await _follow(raw_client, "/api/v1/footprints", u["headers"])
    assert r.status_code == 200, r.text


async def test_p03_notifications_second_page(raw_client, session):
    """GET /notifications next_cursor must return page 2."""
    u = await sign_in(raw_client, "p03")
    for i in range(3):
        await f.raw(
            session,
            "insert into notifications (id, user_id, type, title, body, data, dedupe_key) values "
            "(gen_random_uuid(), :u, 'support', 'T', 'B', '{}'::jsonb, :k)",
            u=uuid.UUID(u["user"]["id"]),
            k=f"k{i}",
        )
    await session.commit()
    r = await _follow(raw_client, "/api/v1/notifications", u["headers"])
    assert r.status_code == 200, r.text


async def test_p04_creator_referrals_second_page(raw_client, session):
    """GET /creators/referrals next_cursor must return page 2."""
    creator = await sign_in(raw_client, "p04c")
    cid = uuid.UUID(creator["user"]["id"])
    app_id, creator_id = uuid.uuid4(), uuid.uuid4()
    await f.raw(
        session,
        "insert into creator_applications (id,user_id,full_name,contact_email,instagram_handle,audience_range,"
        "terms_version,status) values (:a,:u,'TEST C','c@example.test','testc','under_1k','v1','approved')",
        a=app_id, u=cid,
    )
    await f.raw(session, "insert into creators (id,user_id,application_id,referral_code) values (:c,:u,:a,'ROVA-TESTC')",
                c=creator_id, u=cid, a=app_id)
    await session.commit()
    for i in range(3):
        ref = await sign_in(raw_client, f"p04r{i}")
        r = await raw_client.post("/api/v1/creators/referrals", json={"code": "ROVA-TESTC"}, headers=ref["headers"])
        assert r.status_code == 201, r.text
    r = await _follow(raw_client, "/api/v1/creators/referrals", creator["headers"])
    assert r.status_code == 200, r.text


async def test_p05_rewards_ledger_second_page_control(raw_client, session):
    """Control: GET /creators/rewards (integer cursor) returns page 2."""
    u = await sign_in(raw_client, "p05")
    for i in range(3):
        await f.raw(
            session,
            "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key) values "
            "(:u,1,'adjustment','test','x',:k)",
            u=uuid.UUID(u["user"]["id"]), k=f"p05-{i}",
        )
    await session.commit()
    r = await _follow(raw_client, "/api/v1/creators/rewards", u["headers"])
    assert r.status_code == 200, r.text


async def test_p07_footprints_list_after_destination_deactivated(raw_client, session):
    """GET /footprints and /me/export must keep working when a visited destination is later deactivated."""
    u = await sign_in(raw_client, "p07")
    d = await f.destination(session, "Gone", *COLA)
    r = await raw_client.post("/api/v1/footprints", headers=u["headers"], json={"destination_id": str(d), **fix()})
    assert r.status_code == 201, r.text
    await raw_client.put(f"/api/v1/wishlist/{d}", headers=u["headers"])
    await f.raw(session, "update destinations set status='inactive' where id=:d", d=d)
    await session.commit()
    fp = await raw_client.get("/api/v1/footprints", headers=u["headers"])
    wl = await raw_client.get("/api/v1/wishlist", headers=u["headers"])
    record("p07 deactivated destination", footprints_status=fp.status_code, footprints_body=fp.json(),
           wishlist_status=wl.status_code, wishlist_items=wl.json().get("items"))
    assert fp.status_code == 200, fp.text


async def test_p09_quiet_nearby_cross_venue_relative_levels(raw_client, session):
    """Two rova_contributor_sample levels are percentiles of each venue's own history (CROWD_METHODOLOGY.md line 27);
    they must not be compared as 'quieter than your place'."""
    origin = await f.destination(session, "Big busy beach", *COLA)
    other = await f.destination(session, "Small cafe", *AGONDA, category="village")
    for d, lvl, band in ((origin, "moderate", "100+"), (other, "low", "10-24")):
        await f.raw(
            session,
            "insert into crowd_conditions (destination_id,status,level,basis,confidence,sample_size_band,as_of,"
            "valid_until) values (:d,'estimated',:l,'rova_contributor_sample','low',:b,now(),now()+interval '30 min')",
            d=d, l=lvl, b=band,
        )
    await session.commit()
    body = (await raw_client.get("/api/v1/quiet-nearby", params={"destination_id": str(origin)})).json()
    alt = next(a for a in body["alternatives"] if a["destination_id"] == str(other))
    record("p09 cross-venue relative comparison", verification=alt["verification"], reasons=alt["reasons"],
           availability=body["availability"])
    assert alt["verification"] != "verified_quieter"


@pytest.mark.parametrize(
    "path,params,auth",
    [
        ("/api/v1/search", {"q": "goa", "cursor": "eyJ4IjoxfQ"}, False),
        ("/api/v1/search", {"q": "goa", "cursor": "eyJvIjotNX0"}, False),
        ("/api/v1/destinations", {"lat": 15, "lon": 74, "cursor": "eyJkIjoiYWJjIiwiaWQiOiJ4In0"}, False),
        ("/api/v1/footprints/community", {"lat": 15, "lon": 74, "cursor": "eyJvIjoiYWIifQ"}, False),
        ("/api/v1/wishlist", {"cursor": "eyJ4IjoxfQ"}, True),
    ],
)
async def test_p10_malformed_cursor_is_400(raw_client, session, path, params, auth):
    """A syntactically valid base64 JSON cursor with wrong keys/types must give 400 invalid_cursor, not 500."""
    u = await sign_in(raw_client, "p10")
    r = await raw_client.get(path, params=params, headers=u["headers"] if auth else {})
    record(f"p10 malformed cursor {path}", cursor=params["cursor"], status=r.status_code, code=r.json().get("code"),
           has_mode_header="x-rova-mode" in r.headers, has_request_id_header="x-request-id" in r.headers)
    assert r.status_code == 400


async def test_p11_search_pagination_no_duplicates(raw_client, session):
    """Search pages must not repeat or skip results."""
    far = (28.6, 77.2)
    for i in range(4):
        await _named(session, "Palolem Bay", far[0] + i * 0.001, far[1])
    near = await _named(session, "Palolem Beach", *PALOLEM)
    params = {"q": "palolem", "lat": PALOLEM[0], "lon": PALOLEM[1], "type": "destination", "limit": 2}
    seen, cursor = [], None
    for _ in range(6):
        r = (await raw_client.get("/api/v1/search", params={**params, **({"cursor": cursor} if cursor else {})})).json()
        seen += [(i["destination"]["id"], i["destination"]["name"], i["score"]) for i in r["items"]]
        cursor = r["next_cursor"]
        if not cursor:
            break
    ids = [s[0] for s in seen]
    record("p11 search pagination", returned=len(ids), unique=len(set(ids)), total=5,
           nearest_returned=str(near) in ids, sequence=[(n, s) for _, n, s in seen])
    assert len(ids) == len(set(ids)) == 5


async def _named(session, name, lat, lon):
    from app.domains.discovery.models import Destination

    sid = await f.source(session)
    d = Destination(name=name, category="beach", location=f"SRID=4326;POINT({lon} {lat})", country_code="IN",
                    source_id=sid, source_ref=f"test:{uuid.uuid4()}")
    session.add(d)
    await session.commit()
    return d.id


async def test_p14_local_awareness_unknown_destination(raw_client, session):
    """POST /local-awareness with a non-existent destination_id must be a 4xx, not a 500."""
    u = await sign_in(raw_client, "p14")
    await consent(raw_client, u, "community_sharing")
    r = await raw_client.post(
        "/api/v1/local-awareness",
        headers=u["headers"],
        json={"category": "food", "title": "TEST tip", "body": "TEST body", "location_label": "TEST",
              "lat": COLA[0], "lon": COLA[1], "current_lat": COLA[0], "current_lon": COLA[1],
              "current_accuracy_m": 20, "destination_id": str(uuid.uuid4())},
    )
    record("p14 unknown destination_id", status=r.status_code, code=r.json().get("code"))
    assert 400 <= r.status_code < 500


async def test_p15_export_contains_all_personal_data(raw_client, session):
    """GET /me/export should include reward orders (shipping address) and uploaded photos."""
    u = await sign_in(raw_client, "p15")
    data = (await raw_client.get("/api/v1/me/export", headers=u["headers"])).json()["data"]
    record("p15 export keys", keys=sorted(data))
    assert any("reward_order" in k for k in data) and any("media" in k or "photo" in k for k in data)


async def test_p16_refresh_retry_after_lost_response(raw_client, session):
    """Documented single-use rotation: a retried refresh (lost response) revokes the session."""
    u = await sign_in(raw_client, "p16")
    a = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    b = await raw_client.post("/api/v1/auth/refresh", json={"refresh_token": u["refresh_token"]})
    c = await raw_client.get("/api/v1/me", headers={"Authorization": f"Bearer {a.json()['access_token']}"})
    record("p16 refresh retry", first=a.status_code, retry=b.status_code, retry_code=b.json().get("code"),
           new_access_after_retry=c.status_code, new_access_code=c.json().get("code"))
    assert a.status_code == 200 and b.status_code == 401 and c.status_code == 401


async def test_p17_admin_explicit_null_is_4xx(raw_client, session):
    """PATCH /internal/admin/destinations/{id} {"is_hidden_gem": null} and a grant for an unknown user must be 4xx."""
    u = await sign_in(raw_client, "p17")
    await f.make_role(session, u["user"]["id"])
    d = await f.destination(session, "N", *COLA)
    r1 = await raw_client.patch(f"/api/v1/internal/admin/destinations/{d}", headers=u["headers"],
                                json={"is_hidden_gem": None})
    r2 = await raw_client.post("/api/v1/internal/admin/entitlements/grant", headers=u["headers"],
                               json={"user_id": str(uuid.uuid4()), "ends_at": "2099-01-01T00:00:00Z",
                                     "reason": "TEST"})
    record("p17 admin input", null_patch=r1.status_code, unknown_user_grant=r2.status_code)
    assert 400 <= r1.status_code < 500 and 400 <= r2.status_code < 500


async def test_p18_footprint_inside_boundary_is_verified(raw_client, session):
    """A device inside the venue's mapped polygon (600 m from its representative point) should verify."""
    u = await sign_in(raw_client, "p18")
    d = await f.destination(session, "Large park", *COLA, category="park")
    await f.raw(
        session,
        "update destinations set boundary=ST_Multi(ST_MakeEnvelope(73.965,15.037,73.985,15.057,4326))::geography, "
        "boundary_type='mapped', boundary_confidence='high' where id=:d", d=d,
    )
    await session.commit()
    r = await raw_client.post("/api/v1/footprints", headers=u["headers"],
                              json={"destination_id": str(d), **fix(COLA[0] + 0.0054, COLA[1], 10)})
    record("p18 footprint inside polygon", status=r.status_code, location_verified=r.json().get("location_verified"))
    assert r.json()["location_verified"] is True


async def test_p19_demand_fetch_is_anonymous(raw_client, session):
    """Observation only: an anonymous fetch=demand request reaches the (fake) paid provider."""
    from app.domains.crowds.besttime import service as bt
    from app.core.config import get_settings

    calls: list[str] = []

    class Fake:
        async def forecast_new(self, q):
            from app.domains.crowds.besttime.types import BestTimeError

            calls.append("forecast_new")
            raise BestTimeError("server", "fake outage", charged=False)

    s = get_settings()
    d = await f.destination(session, "Anon", *COLA)
    await f.raw(session, "update destinations set locality='Cola', admin_region='Goa' where id=:d", d=d)
    await session.commit()
    old = (s.besttime_enabled, s.besttime_api_key_private, s.besttime_api_key_public)
    from pydantic import SecretStr

    s.besttime_enabled = True
    s.besttime_api_key_private = SecretStr("fake-private")
    s.besttime_api_key_public = SecretStr("fake-public")
    bt.set_client(Fake())
    bt.reset_state()
    try:
        r = await raw_client.get("/api/v1/crowds/conditions", params={"destination_id": str(d), "fetch": "demand"})
    finally:
        s.besttime_enabled, s.besttime_api_key_private, s.besttime_api_key_public = old
        bt.set_client(None)
        bt.reset_state()
    record("p19 anonymous demand fetch", status=r.status_code, fake_provider_calls=calls)
    assert r.status_code == 200 and calls == ["forecast_new"]


async def test_p20_besttime_live_reading_never_fires_alert(raw_client, session):
    """A subscription for 'low' should fire when the destination's published condition is low, including a
    provider_live condition (the only live source available with default live configuration)."""
    from app.domains.crowds import engine

    u = await sign_in(raw_client, "p20")
    await consent(raw_client, u, "crowd_alerts")
    d = await f.destination(session, "Alert", *COLA)
    r = await raw_client.post("/api/v1/crowd-alerts", headers=u["headers"],
                              json={"destination_id": str(d), "trigger_level": "low"})
    assert r.status_code == 201, r.text
    await f.raw(session, "insert into besttime_venues (venue_id, name, live_available, live_level, live_fetched_at, "
                "live_valid_until, live, forecast_status) values ('v_test','TEST',true,'low',now(),"
                "now()+interval '30 min', cast('{\"live_busyness\": 10}' as jsonb), 'ok')")
    await f.raw(session, "insert into besttime_venue_mappings (destination_id, state, besttime_venue_id, attempts) "
                "values (:d,'matched','v_test',1)", d=d)
    await session.commit()
    cond = (await raw_client.get("/api/v1/crowds/conditions", params={"destination_id": str(d)})).json()["items"][0]
    created = await engine.evaluate_alerts(session)
    record("p20 alert from provider_live", published_status=cond["status"], level=cond["level"],
           basis=cond["basis"], alerts_created=created)
    assert cond["level"] == "low" and created == 1


async def test_p21_predictions_without_legacy_observations(raw_client, session):
    """Observation only: presence (the only client contribution path enabled by default) never feeds aggregates."""
    from app.core.config import get_settings

    default_flag = get_settings().model_fields["legacy_coordinate_observations_enabled"].default
    record("p21 legacy observations default", default=default_flag)
    assert default_flag is False


async def test_p22_photo_not_public_after_footprint_deleted_or_unshared(raw_client, session):
    """An approved photo must stop being publicly downloadable once its footprint is made private or deleted."""
    import io

    from PIL import Image

    u = await sign_in(raw_client, "p22")
    await consent(raw_client, u, "community_sharing")
    d = await f.destination(session, "Photo", *COLA)
    buf = io.BytesIO()
    Image.new("RGB", (100, 100), (1, 2, 3)).save(buf, "JPEG")
    m = await raw_client.post("/api/v1/media", headers=u["headers"], data={"purpose": "footprint"},
                              files={"file": ("a.jpg", buf.getvalue(), "image/jpeg")})
    mid = m.json()["id"]
    await f.raw(session, "update media_uploads set status='approved' where id=:i", i=uuid.UUID(mid))
    await session.commit()
    fp = await raw_client.post("/api/v1/footprints", headers=u["headers"],
                               json={"destination_id": str(d), **fix(), "share_with_community": True,
                                     "photo_upload_id": mid})
    assert fp.status_code == 201, fp.text
    await consent(raw_client, u, "community_sharing", False)
    after_revoke = await raw_client.get(f"/api/v1/media/{mid}")
    await raw_client.delete(f"/api/v1/footprints/{fp.json()['id']}", headers=u["headers"])
    after_delete = await raw_client.get(f"/api/v1/media/{mid}")
    record("p22 photo visibility", anonymous_after_revoke=after_revoke.status_code,
           anonymous_after_delete=after_delete.status_code, cache=after_delete.headers.get("cache-control"))
    assert after_revoke.status_code == 404 and after_delete.status_code == 404


async def test_p23_creator_with_referrals_can_delete_account(raw_client, session):
    """Control: account deletion for a creator with referrals and points succeeds."""
    creator = await sign_in(raw_client, "p23c")
    cid = uuid.UUID(creator["user"]["id"])
    app_id, creator_id = uuid.uuid4(), uuid.uuid4()
    await f.raw(session, "insert into creator_applications (id,user_id,full_name,contact_email,instagram_handle,"
                "audience_range,terms_version,status) values (:a,:u,'TEST C','c@example.test','testc','under_1k','v1',"
                "'approved')", a=app_id, u=cid)
    await f.raw(session, "insert into creators (id,user_id,application_id,referral_code) values (:c,:u,:a,'ROVA-TEST2')",
                c=creator_id, u=cid, a=app_id)
    await f.raw(session, "insert into points_ledger (user_id,delta,reason,source_type,source_id,idempotency_key) "
                "values (:u,5,'adjustment','test','x','p23')", u=cid)
    await session.commit()
    ref = await sign_in(raw_client, "p23r")
    await raw_client.post("/api/v1/creators/referrals", json={"code": "ROVA-TEST2"}, headers=ref["headers"])
    r = await raw_client.post("/api/v1/me/delete", headers=creator["headers"], json={"confirm": "DELETE"})
    record("p23 creator delete", status=r.status_code)
    assert r.status_code == 200
