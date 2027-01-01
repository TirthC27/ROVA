"""Demo/live separation, demo seed behaviour and photo uploads."""

from __future__ import annotations

import io
import uuid

import pytest
from PIL import Image

from app.core.config import get_settings
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.test_batch2_deletion import finish_deletion

COLA = (15.0469, 73.9750)


@pytest.fixture
def demo_mode(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "mode", "demo")
    monkeypatch.setattr(s, "media_auto_approve", False)
    yield s


async def test_live_mode_disables_demo_paths(client, session):
    env = (await client.get("/api/v1/environment")).json()
    assert env["mode"] == "live" and env["simulated_data"] is False and env["demo_accounts"] == []
    r = await client.post("/api/v1/auth/demo", json={"account": "traveller"})
    assert r.status_code == 404 and r.json()["code"] == "demo_mode_disabled"
    u = await sign_in(client, "live-user")
    r = await client.post(
        "/api/v1/billing/verify",
        headers=u["headers"],
        json={
            "provider": "demo",
            "kind": "subscription",
            "product_id": "demo.plus_monthly_in",
            "purchase_token": "demo:" + "0" * 64 + ":demo.plus_monthly_in:1:abcdef",
        },
    )
    assert r.status_code == 403 and r.json()["code"] == "demo_provider_disabled"
    assert r.headers["x-rova-mode"] == "live"


def test_demo_mode_forbidden_in_production(monkeypatch):
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError):
        Settings(mode="demo", environment="production")
    with pytest.raises(ValidationError):  # demo location disclosure must never authorize in live
        Settings(mode="live", location_disclosure_version="DEMO-LOCATION-DISCLOSURE-v1")
    assert Settings(mode="live", location_disclosure_version=None).required_location_disclosure is None
    assert Settings(mode="demo", location_disclosure_version=None).required_location_disclosure.startswith("DEMO")


async def test_mode_stamp_and_live_leak_guard(session, monkeypatch):
    from app.core.mode import ModeMismatch, demo_artefacts, ensure_mode

    assert await ensure_mode(session) == "live"
    monkeypatch.setattr(get_settings(), "mode", "demo")
    with pytest.raises(ModeMismatch, match="stamped 'live'"):
        await ensure_mode(session)
    await session.rollback()
    monkeypatch.setattr(get_settings(), "mode", "live")
    await f.raw(
        session,
        "insert into data_sources (id, key, name, kind, license_name, attribution_text, is_simulated)"
        " values (gen_random_uuid(), 'x-demo', 'x', 'community', 'x', 'x', true)",
    )
    await session.commit()
    assert (await demo_artefacts(session))["simulated_data_sources"] == 1
    with pytest.raises(ModeMismatch, match="demo artefacts"):
        await ensure_mode(session)


async def test_demo_seed_end_to_end(client, session, demo_mode):
    from app.demo.seed import seed

    summary = await seed(session)
    assert summary["destinations"] >= 100 and summary["photos"] >= 50
    assert summary["prediction_models"].get("ready", 0) > 0

    r = await client.post("/api/v1/auth/demo", json={"account": "traveller"})
    assert r.status_code == 200, r.text
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    env = (await client.get("/api/v1/environment")).json()
    assert env["simulated_data"] and {a["key"] for a in env["demo_accounts"]} >= {"traveller", "plus", "creator"}

    ex = (await client.get("/api/v1/explore", params={"lat": COLA[0], "lon": COLA[1]}, headers=h)).json()
    names = [i["name"] for s in ex["sections"] for i in s["items"]]
    assert "Cola Beach" in names
    cola_id = next(i["id"] for s in ex["sections"] for i in s["items"] if i["name"] == "Cola Beach")
    det = (await client.get(f"/api/v1/destinations/{cola_id}")).json()
    assert det["provenance"]["source_name"] == "Wikidata"
    conds = (await client.get("/api/v1/crowds/conditions", params={"bbox": "73.66,14.74,74.35,15.81"})).json()
    available = [c for c in conds["items"] if c["status"] != "unavailable"]
    assert available and all(c["basis"] == "simulated" for c in available)
    assert any(c["status"] == "unavailable" for c in conds["items"])  # honest gaps remain in demo
    qn = (await client.get("/api/v1/quiet-nearby", params={"lat": COLA[0], "lon": COLA[1]}, headers=h)).json()
    assert qn["alternatives"]
    # unified location flow in demo: seeded accounts are authorized under the demo disclosure; newcomer is not.
    # A fixed test coordinate exercises ingestion; no live tracking is needed.
    loc = (await client.get("/api/v1/me/location-authorization", headers=h)).json()
    assert loc["status"] == "granted" and loc["required_disclosure_version"] == "test-location-v1"
    from datetime import UTC, datetime

    obs = {
        "observations": [
            {"lat": COLA[0], "lon": COLA[1], "accuracy_m": 10, "observed_at": datetime.now(UTC).isoformat()}
        ]
    }
    assert (await client.post("/api/v1/crowds/observations", json=obs, headers=h)).status_code == 200
    rn = (await client.post("/api/v1/auth/demo", json={"account": "newcomer"})).json()
    nh = {"Authorization": f"Bearer {rn['access_token']}"}
    assert (await client.get("/api/v1/me/location-authorization", headers=nh)).json()["status"] == "not_granted"
    assert (await client.post("/api/v1/crowds/observations", json=obs, headers=nh)).status_code == 403
    la = (await client.get("/api/v1/local-awareness", params={"lat": 15.27, "lon": 73.96, "radius_m": 50000})).json()
    assert any(i["title"] == "Taxi overcharge" for i in la["items"])
    assert (await client.get("/api/v1/wishlist", headers=h)).json()["items"]
    assert (await client.get("/api/v1/notifications", headers=h)).json()["unread_count"] >= 2

    # creator progress: 26 paid monthly referrals; Trip Pass referrals do not count toward 2,500
    rc = (await client.post("/api/v1/auth/demo", json={"account": "creator"})).json()
    rw = (
        await client.get("/api/v1/creators/rewards", headers={"Authorization": f"Bearer {rc['access_token']}"})
    ).json()
    assert rw["active_paying_subscribers"] == 26 and rw["points_balance"] >= 260

    # simulated purchase flow: Trip Pass 5 days via the demo provider, then a declined payment
    plans = (await client.get("/api/v1/plans", params={"market": "IN"}, headers=h)).json()
    acct = plans["billing_account_id"]
    trip = next(p for p in plans["plans"] if p["code"] == "trip_pass_in")
    assert trip["purchasable"] and trip["provider_products"][0]["provider"] == "demo"
    tok = f"demo:{acct}:demo.trip_pass_in_day:5:checkout01"
    v = await client.post(
        "/api/v1/billing/verify",
        headers=h,
        json={"provider": "demo", "kind": "trip_pass", "product_id": "demo.trip_pass_in_day", "purchase_token": tok},
    )
    assert v.status_code == 200 and v.json()["entitlements"]["tier"] == "plus"
    assert v.json()["entitlements"]["simulated"] is True
    bad = await client.post(
        "/api/v1/billing/verify",
        headers=h,
        json={
            "provider": "demo",
            "kind": "subscription",
            "product_id": "demo.plus_monthly_in",
            "purchase_token": f"demo:{acct}:demo.plus_monthly_in:1:failcard01",
        },
    )
    assert bad.status_code == 422 and bad.json()["code"] == "purchase_not_found"
    for qty, code in ((0, 422), (2, 422), (14, 200)):  # customisable duration; minimum 3 days
        r = await client.post(
            "/api/v1/billing/verify",
            headers=h,
            json={
                "provider": "demo",
                "kind": "trip_pass",
                "product_id": "demo.trip_pass_in_day",
                "purchase_token": f"demo:{acct}:demo.trip_pass_in_day:{qty}:qty{qty}check",
            },
        )
        assert r.status_code == code, (qty, r.text)
    pr = (await client.get("/api/v1/crowds/predictions", params={"destination_id": det["id"]}, headers=h)).json()
    assert pr["status"] in ("predicted", "unavailable")


async def test_demo_reset_keeps_and_restores_reward_catalogue(client, session, demo_mode):
    """Regression: `seed --reset` used to truncate reward_catalogue (reference data from migration 0006)."""
    from app.demo.seed import REWARD_CATALOGUE, reset

    query = (
        "select code, title, price, conditions, enabled, stock, per_user, policy, hotel_offer"
        " from reward_catalogue order by price"
    )
    migrated = await f.raw(session, query)
    assert migrated == [(*row, None, "append", None) for row in REWARD_CATALOGUE]  # seed copy matches migration
    # demo usage changes operational fields and leaves an order that references a catalogue row
    await f.raw(
        session,
        "update reward_catalogue set enabled = true, stock = 7, per_user = 2, policy = 'inactive_only',"
        " hotel_offer = '{\"property\": \"x\"}', price = 999 where code in ('bag', 'hotel')",
    )
    await session.commit()
    await sign_in(client, "reward-user")
    await f.raw(
        session,
        "insert into reward_orders (id, user_id, code, price, request_key, request_hash, status)"
        " select gen_random_uuid(), id, 'bag', 999, gen_random_uuid(), 'h', 'requested' from users limit 1",
    )
    await session.commit()

    await reset(session)
    await session.commit()

    assert await f.raw(session, query) == migrated
    assert await f.raw(session, "select count(*) from reward_orders") == [(0,)]
    user = await sign_in(client, "after-reset")
    items = (await client.get("/api/v1/creators/rewards/catalogue", headers=user["headers"])).json()["items"]
    expected = [("plus", 1500), ("bag", 5000), ("book", 10000), ("hotel", 20000)]
    assert [(i["code"], i["price"]) for i in items] == expected


async def test_seed_refuses_non_demo_targets(monkeypatch):
    from app.demo.seed import SeedRefused, _check_target

    with pytest.raises(SeedRefused):
        _check_target(False)  # live mode
    monkeypatch.setattr(get_settings(), "mode", "demo")
    with pytest.raises(SeedRefused, match="must contain 'demo'"):
        _check_target(False)


def _jpeg_with_gps() -> bytes:
    img = Image.new("RGB", (800, 600), (30, 120, 200))
    exif = Image.Exif()
    exif[0x010F] = "TestCam"  # Make
    exif[0x8825] = {1: "N", 2: (15.0, 2.0, 49.0), 3: "E", 4: (73.0, 58.0, 30.0)}  # GPSInfo
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


async def test_photo_upload_strips_exif_and_moderation(client, session):
    raw = _jpeg_with_gps()
    assert Image.open(io.BytesIO(raw)).getexif().get(0x8825)
    owner, other = await sign_in(client, "ph1"), await sign_in(client, "ph2")
    r = await client.post(
        "/api/v1/media",
        headers=owner["headers"],
        data={"purpose": "footprint"},
        files={"file": ("x.jpg", raw, "image/jpeg")},
    )
    assert r.status_code == 201, r.text
    m = r.json()
    assert m["status"] == "pending_review" and m["url"]
    path = m["url"].removeprefix("http://test")
    own = await client.get(path, headers=owner["headers"])
    assert own.status_code == 200
    stored = Image.open(io.BytesIO(own.content))
    assert not stored.getexif() and "exif" not in stored.info  # all metadata gone
    assert (await client.get(path, headers=other["headers"])).status_code == 404  # pending: owner only
    assert (await client.get(path)).status_code == 404

    bad = await client.post(
        "/api/v1/media",
        headers=owner["headers"],
        data={"purpose": "footprint"},
        files={"file": ("x.jpg", b"GIF89a not really", "image/jpeg")},
    )
    assert bad.status_code == 415

    d = await f.destination(session, "Cola", *COLA)
    await consent(client, owner, "community_sharing")
    from datetime import UTC, datetime

    fp = await client.post(
        "/api/v1/footprints",
        headers=owner["headers"],
        json={
            "destination_id": str(d),
            "current_lat": COLA[0],
            "current_lon": COLA[1],
            "accuracy_m": 10,
            "observed_at": datetime.now(UTC).isoformat(),
            "share_with_community": True,
            "photo_upload_id": m["id"],
        },
    )
    assert fp.status_code == 201 and fp.json()["photo_url"]
    feed = (
        await client.get(
            "/api/v1/footprints/community", params={"lat": COLA[0], "lon": COLA[1]}, headers=other["headers"]
        )
    ).json()
    assert feed["items"][0]["photo_url"] is None  # not yet approved
    stolen = await client.post(
        "/api/v1/footprints",
        headers=other["headers"],
        json={
            "destination_id": str(d),
            "current_lat": COLA[0],
            "current_lon": COLA[1],
            "accuracy_m": 10,
            "observed_at": datetime.now(UTC).isoformat(),
            "photo_upload_id": m["id"],
        },
    )
    assert stolen.status_code == 404

    admin = await sign_in(client, "ph-admin")
    await f.make_role(session, admin["user"]["id"], "reviewer")
    assert (
        await client.post(
            f"/api/v1/internal/admin/media/{m['id']}", json={"action": "approve"}, headers=admin["headers"]
        )
    ).status_code == 200
    feed = (await client.get("/api/v1/footprints/community", params={"lat": COLA[0], "lon": COLA[1]})).json()
    assert feed["items"][0]["photo_url"]
    assert (await client.get(path)).status_code == 200  # approved: public

    # reporting the photo hides it immediately pending review
    assert (
        await client.post(
            f"/api/v1/footprints/{fp.json()['id']}/flags",
            json={"reason": "inappropriate_photo"},
            headers=other["headers"],
        )
    ).status_code == 204
    assert (await client.get(path)).status_code == 404
    assert (await f.raw(session, "select status from media_uploads"))[0][0] == "pending_review"

    # account deletion removes photo rows and files
    from app.core.storage import local_path

    key = (await f.raw(session, "select storage_key from media_uploads"))[0][0]
    assert local_path(key).exists()
    assert (
        await client.post("/api/v1/me/delete", json={"confirm": "DELETE"}, headers=owner["headers"])
    ).status_code == 200
    await finish_deletion()
    assert not local_path(key).exists()
    assert await f.raw(session, "select count(*) from media_uploads") == [(0,)]
    _ = uuid


async def test_local_photo_author_visibility_and_legacy_sticker(client, session):
    owner = await sign_in(client, "tip-photo")
    await consent(client, owner, "community_sharing")
    headers = owner["headers"]
    upload = await client.post(
        "/api/v1/media",
        headers=headers,
        data={"purpose": "local_awareness"},
        files={"file": ("tip.jpg", _jpeg_with_gps(), "image/jpeg")},
    )
    assert upload.status_code == 201
    post = {
        "category": "transport",
        "title": "Bus stop",
        "body": "The bus stops near the market.",
        "location_label": "Margao",
        "lat": 15.274,
        "lon": 73.959,
        "current_lat": 15.274,
        "current_lon": 73.959,
        "current_accuracy_m": 20,
        "photo_upload_id": upload.json()["id"],
    }
    created = await client.post("/api/v1/local-awareness", json=post, headers=headers)
    assert created.status_code == 201, created.text
    assert created.json()["photo_url"] and created.json()["sticker_id"] is None
    params = {"lat": post["lat"], "lon": post["lon"]}
    public = await client.get("/api/v1/local-awareness", params=params)
    assert public.json()["items"][0]["photo_url"] is None
    own = await client.get("/api/v1/local-awareness", params=params, headers=headers)
    assert own.json()["items"][0]["photo_url"] == created.json()["photo_url"]
