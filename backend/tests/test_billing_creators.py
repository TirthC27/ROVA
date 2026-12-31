from __future__ import annotations

import asyncio
import base64
import json
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from sqlalchemy import text

from app.domains.billing.google_play import ProductState, SubscriptionState, set_play_client
from app.domains.billing.service import billing_account_id
from tests import factories as f
from tests.conftest import pubsub_token, sign_in

SUB_PRODUCT, TRIP_PRODUCT = "rova_plus_monthly", "rova_trip_pass_day"


class FakePlay:
    """TEST-ONLY stand-in for the Google Play Developer API."""

    def __init__(self) -> None:
        self.subs: dict[str, SubscriptionState] = {}
        self.products: dict[str, ProductState] = {}
        self.acked: list[str] = []
        self.consumed: list[str] = []

    async def get_subscription(self, token):
        from app.core.errors import ApiError

        if token not in self.subs:
            raise ApiError(422, "purchase_not_found", "unknown")
        return self.subs[token]

    async def get_product(self, product_id, token):
        return self.products[token]

    async def acknowledge_subscription(self, product_id, token):
        self.acked.append(token)

    async def consume_product(self, product_id, token):
        self.consumed.append(token)


def sub_state(user_id: str, state="SUBSCRIPTION_STATE_ACTIVE", days=30, trial=False, test=False, order="GPA.1"):
    now = datetime.now(UTC)
    return SubscriptionState(
        state=state,
        product_id=SUB_PRODUCT,
        base_plan_id="monthly-in",
        expiry=now + timedelta(days=days),
        start=now - timedelta(minutes=1),
        auto_renewing=True,
        acknowledged=False,
        order_id=order,
        region_code="IN",
        linked_purchase_token=None,
        obfuscated_account_id=billing_account_id(uuid.UUID(user_id)),
        is_test=test,
        is_free_trial=trial,
    )


@pytest.fixture
async def play(session):
    p = FakePlay()
    set_play_client(p)
    await f.raw(
        session,
        "insert into plan_provider_products (id, plan_id, provider, product_id, base_plan_id) "
        "select gen_random_uuid(), id, 'google_play', :p, '' from plans where code='plus_monthly_in'",
        p=SUB_PRODUCT,
    )
    await f.raw(
        session,
        "insert into plan_provider_products (id, plan_id, provider, product_id, base_plan_id) "
        "select gen_random_uuid(), id, 'google_play', :p, '' from plans where code='trip_pass_in'",
        p=TRIP_PRODUCT,
    )
    await session.commit()
    return p


async def verify(client, u, token, kind="subscription", product=SUB_PRODUCT, key=None):
    h = dict(u["headers"])
    if key:
        h["Idempotency-Key"] = key
    return await client.post(
        "/api/v1/billing/verify",
        headers=h,
        json={"provider": "google_play", "kind": kind, "product_id": product, "purchase_token": token},
    )


async def test_plans_catalogue(client):
    r = (await client.get("/api/v1/plans", params={"market": "IN"})).json()
    codes = {p["code"]: p for p in r["plans"]}
    assert codes["plus_monthly_in"]["price"] == {"amount_minor": 49900, "currency": "INR"}
    assert codes["trip_pass_in"]["price"] == {"amount_minor": 10000, "currency": "INR"}
    assert codes["trip_pass_in"]["min_units"] == 3 and codes["trip_pass_in"]["max_units"] is None
    assert all(not p["purchasable"] and p["unavailable_reason"] == "billing_not_configured" for p in r["plans"])
    intl = (await client.get("/api/v1/plans", params={"market": "INTL"})).json()["plans"]
    assert [(p["code"], p["price"]) for p in intl] == [("plus_monthly_intl", {"amount_minor": 500, "currency": "USD"})]


async def test_verify_requires_configuration(client):
    u = await sign_in(client, "b0")
    r = await verify(client, u, "tok-" + "0" * 20)
    assert r.status_code == 503 and r.json()["code"].endswith("_not_configured")


async def test_subscription_grants_plus_and_offline_proof(client, play, ed_key):
    u = await sign_in(client, "b1")
    tok = "tok-" + "1" * 20
    play.subs[tok] = sub_state(u["user"]["id"])
    r = await verify(client, u, tok, key="verify-key-1")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["result"] == "granted" and body["entitlements"]["tier"] == "plus" and play.acked == [tok]
    proof = body["entitlements"]["offline_proof"]
    keys = (await client.get("/api/v1/entitlements/keys")).json()["keys"]
    pub = jwt.PyJWK({**keys[0]})
    claims = jwt.decode(proof, pub, algorithms=["EdDSA"], audience="rova-android-offline")
    assert claims["sub"] == u["user"]["id"] and claims["tier"] == "plus"
    # idempotent retry returns the stored response
    r2 = await verify(client, u, tok, key="verify-key-1")
    assert r2.headers.get("idempotent-replayed") == "true" and r2.json() == body
    gems = await client.get("/api/v1/explore/hidden-gems", params={"lat": 15, "lon": 74}, headers=u["headers"])
    assert gems.status_code == 200


async def test_client_flags_never_grant_and_trial_is_not_paid(client, play, session):
    u = await sign_in(client, "b2")
    tok = "tok-" + "2" * 20
    play.subs[tok] = sub_state(u["user"]["id"], state="SUBSCRIPTION_STATE_PENDING")
    r = await verify(client, u, tok)
    assert r.json()["result"] == "pending" and r.json()["entitlements"]["tier"] == "free"
    play.subs[tok] = sub_state(u["user"]["id"], trial=True)
    r = await verify(client, u, tok)
    assert r.json()["entitlements"]["tier"] == "plus"
    assert await f.raw(session, "select is_paid from purchases") == [(False,)]


async def test_purchase_token_cannot_move_between_accounts(client, play):
    a, b = await sign_in(client, "b3"), await sign_in(client, "b4")
    tok = "tok-" + "3" * 20
    play.subs[tok] = sub_state(a["user"]["id"])
    assert (await verify(client, a, tok)).status_code == 200
    r = await verify(client, b, tok)
    assert r.status_code == 403 and r.json()["code"] == "purchase_account_mismatch"
    play.subs[tok] = replace(play.subs[tok], obfuscated_account_id=billing_account_id(uuid.UUID(b["user"]["id"])))
    r = await verify(client, b, tok)
    assert r.status_code == 409 and r.json()["code"] == "purchase_belongs_to_another_account"


async def test_trip_pass_duration_and_stacking(client, play, session):
    u = await sign_in(client, "b5")
    acct = billing_account_id(uuid.UUID(u["user"]["id"]))
    base = ProductState(
        purchase_state=0,
        consumed=False,
        acknowledged=False,
        order_id="GPA.T1",
        quantity=2,
        region_code="IN",
        purchase_time=datetime.now(UTC),
        obfuscated_account_id=acct,
        is_test=False,
    )
    play.products["trip-" + "a" * 20] = base
    r = await verify(client, u, "trip-" + "a" * 20, kind="trip_pass", product=TRIP_PRODUCT)
    assert r.status_code == 422 and r.json()["code"] == "trip_pass_duration_invalid"
    play.products["trip-" + "b" * 20] = replace(base, quantity=3, order_id="GPA.T2")
    play.products["trip-" + "c" * 20] = replace(base, quantity=4, order_id="GPA.T3")
    assert (await verify(client, u, "trip-" + "b" * 20, kind="trip_pass", product=TRIP_PRODUCT)).json()[
        "result"
    ] == "granted"
    r = (await verify(client, u, "trip-" + "c" * 20, kind="trip_pass", product=TRIP_PRODUCT)).json()
    ents = sorted(r["entitlements"]["entitlements"], key=lambda e: e["starts_at"])
    assert len(ents) == 2 and ents[1]["starts_at"] == ents[0]["ends_at"]  # stacked, not overlapping
    total = datetime.fromisoformat(r["entitlements"]["plus_until"]) - datetime.fromisoformat(ents[0]["starts_at"])
    assert timedelta(days=6, hours=23) < total <= timedelta(days=7, seconds=5)
    assert play.consumed == ["trip-" + "b" * 20, "trip-" + "c" * 20]


def _push(data: dict, message_id: str) -> dict:
    return {
        "subscription": "projects/x/subscriptions/rtdn",
        "message": {"data": base64.b64encode(json.dumps(data).encode()).decode(), "messageId": message_id},
    }


async def test_webhook_rejects_forged_and_handles_replay_and_out_of_order(client, play, session):
    u = await sign_in(client, "b6")
    tok = "tok-" + "6" * 20
    play.subs[tok] = sub_state(u["user"]["id"])
    await verify(client, u, tok)
    url = "/api/v1/billing/webhooks/google_play"
    evt = {
        "version": "1.0",
        "packageName": "app.rova.test",
        "eventTimeMillis": "1",
        "subscriptionNotification": {"notificationType": 13, "purchaseToken": tok, "subscriptionId": SUB_PRODUCT},
    }
    assert (await client.post(url, json=_push(evt, "m1"))).status_code == 401
    forged = pubsub_token(key=rsa.generate_private_key(public_exponent=65537, key_size=2048))
    assert (
        await client.post(url, json=_push(evt, "m1"), headers={"Authorization": f"Bearer {forged}"})
    ).status_code == 401
    wrong_sa = pubsub_token(email="attacker@evil.iam.gserviceaccount.com")
    assert (
        await client.post(url, json=_push(evt, "m1"), headers={"Authorization": f"Bearer {wrong_sa}"})
    ).status_code == 401
    wrong_aud = pubsub_token(aud="https://other")
    assert (
        await client.post(url, json=_push(evt, "m1"), headers={"Authorization": f"Bearer {wrong_aud}"})
    ).status_code == 401
    h = {"Authorization": f"Bearer {pubsub_token()}"}
    other_pkg = {**evt, "packageName": "com.attacker"}
    assert (await client.post(url, json=_push(other_pkg, "m0"), headers=h)).status_code == 400

    # Newer event (expired) arrives first; Play's current state is expired.
    play.subs[tok] = sub_state(u["user"]["id"], state="SUBSCRIPTION_STATE_EXPIRED", days=-1)
    assert (await client.post(url, json=_push({**evt, "eventTimeMillis": "2000"}, "m2"), headers=h)).status_code == 204
    # Older "renewed" event arrives late: state is re-fetched (still expired) => no regression to active.
    assert (await client.post(url, json=_push({**evt, "eventTimeMillis": "1000"}, "m1"), headers=h)).status_code == 204
    assert (await client.get("/api/v1/entitlements", headers=u["headers"])).json()["tier"] == "free"
    # Replay of m1 is ignored even though Play now says active again.
    play.subs[tok] = sub_state(u["user"]["id"])
    assert (await client.post(url, json=_push(evt, "m1"), headers=h)).status_code == 204
    assert (await client.get("/api/v1/entitlements", headers=u["headers"])).json()["tier"] == "free"
    assert await f.raw(session, "select count(*) from billing_events where provider_event_id like 'pubsub:%'") == [(2,)]


async def test_ledgers_are_append_only(session):
    u = uuid.uuid4()
    await f.raw(session, "insert into users (id) values (:u)", u=u)
    await f.raw(
        session,
        "insert into points_ledger (user_id, delta, reason, source_type, source_id, idempotency_key) "
        "values (:u, 1, 'adjustment', 'test', 'x', 'k1')",
        u=u,
    )
    await f.raw(session, "insert into audit_events (actor_type, action) values ('system', 'test')")
    await f.raw(
        session,
        "insert into billing_events (provider, provider_event_id, event_type, result) "
        "values ('google_play', 'e1', 'test', 'ok')",
    )
    await session.commit()
    for stmt in (
        "update points_ledger set delta = 100",
        "delete from points_ledger",
        "update audit_events set action='x'",
        "delete from billing_events",
    ):
        with pytest.raises(Exception, match="append-only"):
            await session.execute(text(stmt))
        await session.rollback()
    with pytest.raises(Exception, match="invalid points reversal"):
        await f.raw(
            session,
            "insert into points_ledger (user_id, delta, reason, source_type, source_id, "
            "idempotency_key, reverses_entry_id) values (:u, -5, 'reversal', 't', 'x', 'k2', 1)",
            u=u,
        )
    await session.rollback()


# --- Creators -------------------------------------------------------------------------------

APP = {
    "full_name": "Tirth Test",
    "contact_email": "tirth@example.com",
    "instagram_handle": "@tirth.travels",
    "x_handle": "@tirth_travels",
    "audience_range": "10k_50k",
    "accepted_terms_version": "2026-12",
}


async def _publish_terms(session):
    await f.raw(session, "update creator_programme set terms_version='2026-12', terms_url='https://example.com/t'")
    await session.commit()


async def test_application_requires_published_terms_and_social(client, session):
    u = await sign_in(client, "c1")
    r = await client.post("/api/v1/creators/applications", json=APP, headers=u["headers"])
    assert r.status_code == 503 and r.json()["code"] == "creator_terms_not_published"
    await _publish_terms(session)
    for key, value in (("x_handle", None), ("x_handle", "https://instagram.com/asha"),
                       ("instagram_handle", "https://x.com/asha"), ("instagram_handle", "a..b")):
        response = await client.post("/api/v1/creators/applications", json={**APP, key: value}, headers=u["headers"])
        assert response.status_code == 422
    bad = {**APP, "instagram_handle": None}
    assert (await client.post("/api/v1/creators/applications", json=bad, headers=u["headers"])).status_code == 422
    r = await client.post("/api/v1/creators/applications", json=APP, headers=u["headers"])
    assert r.status_code == 201 and r.json()["instagram_handle"] == "tirth.travels"
    r = await client.post("/api/v1/creators/applications", json=APP, headers=u["headers"])
    assert r.status_code == 409


async def _approved_creator(client, session, sub: str):
    u = await sign_in(client, sub)
    await client.post("/api/v1/creators/applications", json={**APP, "full_name": sub.title()}, headers=u["headers"])
    admin = await sign_in(client, f"admin-{sub}")
    await f.make_role(session, admin["user"]["id"], "reviewer")
    app_id = (await client.get("/api/v1/creators/applications", headers=u["headers"])).json()[0]["id"]
    r = await client.post(
        f"/api/v1/internal/admin/creators/applications/{app_id}/approve", json={}, headers=admin["headers"]
    )
    assert r.status_code == 200, r.text
    me = (await client.get("/api/v1/creators/me", headers=u["headers"])).json()
    return u, me


async def test_approval_grants_complimentary_plus_and_admin_gate(client, session):
    await _publish_terms(session)
    nobody = await sign_in(client, "c2-plain")
    assert (
        await client.get("/api/v1/internal/admin/creators/applications", headers=nobody["headers"])
    ).status_code == 403
    u, me = await _approved_creator(client, session, "creatorone")
    assert me["creator"]["referral_code"] == "ROVA-CREATORONE" and me["creator"]["plus_included"] is True
    ent = (await client.get("/api/v1/entitlements", headers=u["headers"])).json()
    assert ent["tier"] == "plus" and ent["entitlements"][0]["source"] == "creator_grant"


async def test_creator_capacity_enforced_under_concurrency(client, session):
    from app.core.db import get_sessionmaker
    from app.domains.creators import service

    await _publish_terms(session)
    await f.raw(session, "update creator_programme set capacity = 5")
    reviewer = uuid.uuid4()
    await f.raw(session, "insert into users (id) values (:r)", r=reviewer)
    app_ids = []
    for i in range(8):
        uid = uuid.uuid4()
        await f.raw(session, "insert into users (id) values (:u)", u=uid)
        rows = await f.raw(
            session,
            "insert into creator_applications (id, user_id, full_name, contact_email, "
            "instagram_handle, audience_range, terms_version) values (gen_random_uuid(), :u, "
            ":n, 'x@example.com', 'h', 'under_1k', '2026-12') returning id",
            u=uid,
            n=f"Cap{i}",
        )
        app_ids.append(rows[0][0])
    await session.commit()

    async def approve(app_id):
        async with get_sessionmaker()() as s:
            try:
                await service.approve(s, app_id, reviewer, None, None)
                await s.commit()
                return "ok"
            except Exception as exc:  # noqa: BLE001
                await s.rollback()
                return getattr(exc, "code", type(exc).__name__)

    results = await asyncio.gather(*(approve(a) for a in app_ids))
    assert results.count("ok") == 5, results
    assert results.count("creator_capacity_reached") == 3, results
    assert await f.raw(session, "select count(*) from creators where status='active'") == [(5,)]


async def test_referral_rules_points_and_reversal(client, play, session):
    await _publish_terms(session)
    creator, me = await _approved_creator(client, session, "refcreator")
    code = me["creator"]["referral_code"]
    r = await client.post("/api/v1/creators/referrals", json={"code": code}, headers=creator["headers"])
    assert r.status_code == 422 and r.json()["code"] == "self_referral"
    fan = await sign_in(client, "fan1")
    assert (
        await client.post("/api/v1/creators/referrals", json={"code": "ROVA-NOPE00"}, headers=fan["headers"])
    ).status_code == 404
    assert (
        await client.post("/api/v1/creators/referrals", json={"code": code}, headers=fan["headers"])
    ).status_code == 201
    assert (
        await client.post("/api/v1/creators/referrals", json={"code": code}, headers=fan["headers"])
    ).status_code == 409

    stats = (await client.get("/api/v1/creators/referrals", headers=creator["headers"])).json()
    assert stats["joined"] == 1 and stats["subscribed"] == 0
    assert "user" not in json.dumps(stats["items"])  # anonymous

    # free trial does NOT count as a verified referral
    tok = "tok-" + "f" * 20
    play.subs[tok] = sub_state(fan["user"]["id"], trial=True)
    await verify(client, fan, tok)
    assert (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()["points_balance"] == 0
    # first paid renewal converts
    play.subs[tok] = sub_state(fan["user"]["id"], order="GPA.1..0")
    await verify(client, fan, tok)
    rw = (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()
    assert rw["points_balance"] == 10 and rw["active_paying_subscribers"] == 1 and rw["remaining_to_threshold"] == 2499
    await verify(client, fan, tok)  # re-verify does not double-award
    assert (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()["points_balance"] == 10

    # refund via RTDN voided purchase => reversal entry
    h = {"Authorization": f"Bearer {pubsub_token()}"}
    evt = {
        "packageName": "app.rova.test",
        "eventTimeMillis": "5",
        "voidedPurchaseNotification": {"purchaseToken": tok, "orderId": "GPA.1..0", "productType": 1, "refundType": 1},
    }
    assert (
        await client.post("/api/v1/billing/webhooks/google_play", json=_push(evt, "void-1"), headers=h)
    ).status_code == 204
    rw = (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()
    assert rw["points_balance"] == 0 and rw["active_paying_subscribers"] == 0
    assert [e["reason"] for e in rw["recent_entries"]] == ["reversal", "verified_referral"]
    assert (await client.get("/api/v1/entitlements", headers=fan["headers"])).json()["tier"] == "free"


async def test_footprint_points_for_creators_only_with_reversal(client, session):
    await _publish_terms(session)
    creator, _ = await _approved_creator(client, session, "fpcreator")
    plain = await sign_in(client, "plain-fp")
    d = await f.destination(session, "Cola", 15.0469, 73.9750)
    body = {
        "destination_id": str(d),
        "current_lat": 15.0469,
        "current_lon": 73.9750,
        "accuracy_m": 10,
        "observed_at": datetime.now(UTC).isoformat(),
    }
    fp = (await client.post("/api/v1/footprints", json=body, headers=creator["headers"])).json()
    assert fp["points_awarded"] == 1
    fp2 = (await client.post("/api/v1/footprints", json=body, headers=creator["headers"])).json()
    assert fp2["points_awarded"] == 0  # one point per destination
    assert (await client.post("/api/v1/footprints", json=body, headers=plain["headers"])).json()["points_awarded"] == 0
    assert (await client.delete(f"/api/v1/footprints/{fp['id']}", headers=creator["headers"])).status_code == 204
    rw = (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()
    assert rw["points_balance"] == 0 and len(rw["recent_entries"]) == 2


async def test_reward_eligibility_recorded_for_review_only(client, session, monkeypatch):
    from app.core.config import get_settings
    from app.domains.creators.service import evaluate_rewards

    await _publish_terms(session)
    creator, me = await _approved_creator(client, session, "tripcreator")
    monkeypatch.setattr(get_settings(), "creator_trip_threshold", 2)
    cid = me["creator"]["id"]
    for i in range(2):
        uid = uuid.uuid4()
        await f.raw(session, "insert into users (id) values (:u)", u=uid)
        pid = (
            await f.raw(
                session,
                "insert into purchases (id, user_id, provider, purchase_token, plan_id, product_id,"
                " kind, state, is_paid) select gen_random_uuid(), :u, 'google_play', :t, id, 'p', "
                "'subscription', 'active', true from plans where code='plus_monthly_in' "
                "returning id",
                u=uid,
                t=f"tok-{i}-" + "z" * 20,
            )
        )[0][0]
        await f.raw(
            session,
            "insert into entitlements (id, user_id, source, purchase_id, status, is_paid, starts_at, "
            "ends_at) values (gen_random_uuid(), :u, 'subscription', :p, 'active', true, "
            "now() - interval '1 day', now() + interval '20 days')",
            u=uid,
            p=pid,
        )
        await f.raw(
            session,
            "insert into referral_attributions (id, creator_id, referred_user_id, status, "
            "converting_purchase_id) values (gen_random_uuid(), :c, :u, 'converted', :p)",
            c=cid,
            u=uid,
            p=pid,
        )
    await session.commit()
    assert await evaluate_rewards(session) == 1
    await session.commit()
    assert await evaluate_rewards(session) == 0  # recorded once
    await session.commit()
    rw = (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()
    assert (
        rw["eligibility"]["status"] == "pending_review"
        and rw["eligibility"]["reward"] == "sponsored_international_trip"
    )
    assert "booked" not in json.dumps(rw).lower() or "Nothing is booked" in rw["note"]


async def test_idempotency_concurrent_duplicates(client, session):
    from tests.conftest import consent

    u = await sign_in(client, "idem-c")
    await consent(client, u, "community_sharing")
    post = {
        "category": "food",
        "title": "Thali",
        "body": "Fair prices here.",
        "location_label": "Market",
        "lat": 15.27,
        "lon": 73.95,
        "current_lat": 15.27,
        "current_lon": 73.95,
        "current_accuracy_m": 10,
    }
    h = {**u["headers"], "Idempotency-Key": "concurrent-key-1"}
    results = await asyncio.gather(*(client.post("/api/v1/local-awareness", json=post, headers=h) for _ in range(5)))
    codes = sorted(r.status_code for r in results)
    assert set(codes) <= {201, 409} and codes.count(201) >= 1
    assert await f.raw(session, "select count(*) from local_awareness_reports") == [(1,)]
