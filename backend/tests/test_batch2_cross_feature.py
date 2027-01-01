"""Rules that span the Batch 2 lanes (spec section 18): eligibility, deletion and recovery, creator handles,
referrals and permissions, exercised through the API."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from app.domains.creators import service as creators
from tests import factories as f
from tests.conftest import REGISTRATION, consent, google_token, sign_in
from tests.test_batch2_deletion import (
    COLA,
    author,
    community_ids,
    count,
    finish_deletion,
    footprint,
    request_deletion,
    restore,
    upload,
)
from tests.test_batch2_referrals import REFERRALS, _paid_purchase, make_creator
from tests.test_geofences import venue
from tests.test_presence import URL as PRESENCE_URL
from tests.test_presence import adult, clock, counts, event, post, version_of  # noqa: F401

GOOGLE = "/api/v1/auth/google"
APPLICATIONS = "/api/v1/creators/applications"
AUTHORIZATION = "/api/v1/me/location-authorization"
APPLY = {
    "full_name": "Synthetic Applicant",
    "contact_email": "applicant@example.com",
    "audience_range": "1k_10k",
    "accepted_terms_version": "2026-12",
}


async def publish_creator_terms(session) -> None:
    await f.raw(session, "update creator_programme set terms_version='2026-12', terms_url='https://example.com/t'")
    await session.commit()


async def register(client, sub: str, **registration):  # noqa: ANN201
    body = {"id_token": google_token(sub), "registration": {**REGISTRATION, **registration}}
    return await client.post(GOOGLE, json=body)


async def restored(client, sub: str) -> dict:
    r = await restore(client, sub)
    assert r.status_code == 200, r.text
    body = r.json()
    body["headers"] = {"Authorization": f"Bearer {body['access_token']}"}
    return body


async def test_underage_registration_gets_no_referral_benefit_or_account(client, session):
    _, code = await make_creator(session)
    users = await count(session, "users")
    child = (datetime.now(UTC) - timedelta(days=365 * 15)).date().isoformat()
    for codes in ({"manual_code": code}, {"install_code": code}, {"manual_code": "??"}):
        r = await register(client, "minor", date_of_birth=child, referral=codes)
        assert (r.status_code, r.json()["code"]) == (403, "age_requirement_not_met"), r.text
    assert await count(session, "users") == users
    for table in ("referral_attributions", "account_eligibility", "auth_sessions", "points_ledger"):
        assert await count(session, table) == 0, table


async def test_invalid_referral_input_cannot_bypass_eligibility(client, session):
    for codes in ({"manual_code": "not a code"}, {"manual_code": "ROVA-NOBODY", "selected": "install"}):
        r = await client.post(GOOGLE, json={"id_token": google_token("nodob"), "registration": {"referral": codes}})
        assert (r.status_code, r.json()["code"]) == (422, "date_of_birth_required"), r.text
    assert await count(session, "users") == 0
    r = await register(client, "nodob", referral={"manual_code": "ROVA-NOBODY"})  # invalid code, eligible adult
    assert r.status_code == 200 and r.json()["referral"] == {"status": "invalid_code"}, r.text


async def test_registration_grants_no_consent_or_permission(client, session):
    _, code = await make_creator(session)
    r = await register(client, "fresh", referral={"install_code": code})
    assert r.status_code == 200 and r.json()["referral"] == {"status": "attributed"}, r.text
    me = r.json()["user"]
    assert not any(c["granted"] for c in me["consents"])
    assert me["location_authorization"]["status"] == "not_granted"
    assert await count(session, "user_consents") == 0
    assert await count(session, "policy_records", "document = 'terms' and action = 'accepted'") == 1
    assert await count(session, "policy_records", "document = 'privacy' and action = 'presented'") == 1


async def test_pending_deletion_account_cannot_apply_or_be_approved_as_creator(client, session):
    await publish_creator_terms(session)
    u = await sign_in(client, "applicant")
    r = await client.post(APPLICATIONS, json={**APPLY, "x_handle": "synthetic"}, headers=u["headers"])
    assert r.status_code == 201, r.text
    application = r.json()["id"]
    admin = await sign_in(client, "reviewer")
    await f.raw(session, "insert into user_roles (user_id, role) values (:u, 'admin')", u=admin["user"]["id"])
    await session.commit()
    await request_deletion(client, u, days_ago=1)

    r = await client.post(APPLICATIONS, json={**APPLY, "x_handle": "again"}, headers=u["headers"])
    assert r.status_code == 401  # the session is gone, and sign-in issues none
    assert (await client.post(GOOGLE, json={"id_token": google_token("applicant")})).status_code == 403
    approve = f"/api/v1/internal/admin/creators/applications/{application}/approve"
    r = await client.post(approve, json={}, headers=admin["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion"), r.text
    assert await count(session, "creators") == 0 and await count(session, "entitlements") == 0

    await restored(client, "applicant")
    assert (await client.post(approve, json={}, headers=admin["headers"])).status_code == 200


async def test_partial_creator_update_cannot_remove_the_last_handle(client, session):
    await publish_creator_terms(session)
    u = await sign_in(client, "handles")
    r = await client.post(APPLICATIONS, json={**APPLY, "instagram_handle": "synthetic"}, headers=u["headers"])
    url = f"{APPLICATIONS}/{r.json()['id']}"
    for body in ({"instagram_handle": None}, {"instagram_handle": "  "}, {"instagram_handle": "", "x_handle": ""}):
        assert (await client.patch(url, json=body, headers=u["headers"])).status_code == 422, body
    assert await count(session, "creator_applications", "instagram_handle = 'synthetic'") == 1


async def test_restore_gives_no_second_referral_benefit_and_no_location_permission(client, session, clock):  # noqa: F811
    _, code = await make_creator(session)
    _, other = await make_creator(session)
    d = await venue(session)
    u = await adult(client, "comeback")
    r = await client.post(REFERRALS, json={"code": code}, headers=u["headers"])
    assert r.status_code == 201, r.text
    generation = (await client.get(AUTHORIZATION, headers=u["headers"])).json()["consent_generation"]
    body = event(d, await version_of(session, d), clock.window(), consent_generation=generation)
    assert (await post(client, u, body))["status"] == "accepted"

    await request_deletion(client, u, days_ago=1)
    assert await counts(session) == (0, 0)  # presence purged at the request
    r = await client.post(PRESENCE_URL, json={**body, "event_id": str(uuid.uuid4())}, headers=u["headers"])
    assert r.status_code == 401 and await counts(session) == (0, 0)

    back = await restored(client, "comeback")
    r = await client.post(REFERRALS, json={"code": other}, headers=back["headers"])
    assert (r.status_code, r.json()["code"]) == (409, "referral_already_applied")
    assert await count(session, "referral_attributions") == 1 and await count(session, "points_ledger") == 0
    auth = (await client.get(AUTHORIZATION, headers=back["headers"])).json()
    assert auth["status"] == "revoked" and auth["consent_generation"] > generation
    r = await client.post(PRESENCE_URL, json={**body, "event_id": str(uuid.uuid4())}, headers=back["headers"])
    assert r.status_code == 403 and await counts(session) == (0, 0)
    # granting again is the user's own action; an event queued before the withdrawal still does not count
    r = await client.put(
        AUTHORIZATION,
        json={"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True},
        headers=back["headers"],
    )
    assert r.status_code == 200, r.text
    assert (await post(client, back, {**body, "event_id": str(uuid.uuid4())}))["status"] == "stale"


async def test_sign_out_and_deletion_do_not_expose_private_photos(client, session, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "media_auto_approve", True)
    d = await f.destination(session, "Synthetic Beach", *COLA)
    first = await author(client, "owner")
    media_id, url = await upload(client, first)
    await footprint(client, first, d, photo=media_id, share=False)
    assert (await client.get(url, headers=first["headers"])).status_code == 200
    assert (await client.post("/api/v1/auth/logout", headers=first["headers"])).status_code == 204
    assert (await client.get(url, headers=first["headers"])).status_code == 401
    second = await sign_in(client, "next-on-device")
    assert (await client.get(url, headers=second["headers"])).status_code == 404
    assert (await client.get(url)).status_code == 404
    assert (await client.get("/api/v1/footprints", headers=second["headers"])).json()["items"] == []
    again = await sign_in(client, "owner")
    await request_deletion(client, again, days_ago=1)
    back = await restored(client, "owner")
    assert (await client.get(url, headers=back["headers"])).status_code == 200
    assert (await client.get(url, headers=second["headers"])).status_code == 404  # still private


async def test_permanently_deleted_account_cannot_be_restored(client, session):
    await publish_creator_terms(session)
    creator, code = await make_creator(session)
    d = await f.destination(session, "Synthetic Beach", *COLA)
    r = await register(client, "gone", referral={"manual_code": code})
    assert r.status_code == 200, r.text
    u = {**r.json(), "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}
    await consent(client, u, "community_sharing")
    r = await client.post(APPLICATIONS, json={**APPLY, "x_handle": "synthetic"}, headers=u["headers"])
    assert r.status_code == 201, r.text
    await footprint(client, u, d)
    await request_deletion(client, u, days_ago=1)
    await finish_deletion()

    r = await restore(client, "gone")
    assert (r.status_code, r.json()["code"]) == (404, "account_not_found")
    for table, column in (
        ("users", "id"),
        ("account_eligibility", "user_id"),
        ("policy_records", "user_id"),
        ("referral_attributions", "referred_user_id"),
        ("creator_applications", "user_id"),
        ("footprints", "user_id"),
    ):
        assert await count(session, table, f"{column} = :u", u=u["user"]["id"]) == 0, table
    assert await count(session, "users", "id = :u", u=creator) == 1  # the referrer is untouched
    assert await community_ids(client, d) == []
    # signing in afterwards is a new registration, with every check again
    r = await client.post(GOOGLE, json={"id_token": google_token("gone")})
    assert (r.status_code, r.json()["code"]) == (422, "registration_required")


async def test_permanent_cleanup_of_a_creator_keeps_the_referred_account(client, session):
    creator = await sign_in(client, "creator-leaves")
    uid = uuid.UUID(creator["user"]["id"])
    application = uuid.uuid4()
    await f.raw(
        session,
        "insert into creator_applications (id, user_id, full_name, contact_email, x_handle, audience_range,"
        " terms_version, status) values (:a, :u, 'C', 'c@example.test', 'h', 'under_1k', 't', 'approved')",
        a=application,
        u=uid,
    )
    code = creators.new_referral_code()
    await f.raw(
        session,
        "insert into creators (id, user_id, application_id, referral_code) values (gen_random_uuid(), :u, :a, :c)",
        u=uid,
        a=application,
        c=code,
    )
    await session.commit()
    r = await register(client, "referred", referral={"manual_code": code})
    assert r.json()["referral"] == {"status": "attributed"}, r.text
    await request_deletion(client, creator, days_ago=1)
    await finish_deletion()
    assert await count(session, "creators") == 0 and await count(session, "referral_attributions") == 0
    assert await count(session, "users") == 1 and await count(session, "account_eligibility") == 1


async def test_recovery_keeps_a_suspension_and_reports_unresolved_eligibility(client, session):
    u = await sign_in(client, "suspended")
    uid = u["user"]["id"]
    await request_deletion(client, u, days_ago=1)
    # suspended before the request, as the record remembers; and an account from before the 18+ check
    await f.raw(session, "update account_deletions set previous_status = 'suspended'")
    await f.raw(session, "delete from account_eligibility")
    await session.commit()
    back = await restored(client, "suspended")
    assert back["registration_required"] is True
    r = await client.get("/api/v1/me", headers=back["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_suspended")
    assert await count(session, "users", "id = :u and status = 'suspended'", u=uid) == 1


async def test_referred_account_pending_deletion_is_not_a_paying_subscriber(client, session):
    owner, code = await make_creator(session)
    r = await register(client, "subscriber", referral={"manual_code": code})
    uid = r.json()["user"]["id"]
    await f.raw(session, "update referral_attributions set status = 'converted'")
    await f.raw(
        session,
        "insert into entitlements (id, user_id, source, status, is_paid, starts_at, purchase_id)"
        " values (gen_random_uuid(), :u, 'subscription', 'active', true, now() - interval '1 day', :p)",
        u=uid,
        p=(await _paid_purchase(session, uuid.UUID(uid))).id,
    )
    await session.commit()
    creator_id = (await f.raw(session, "select id from creators where user_id = :u", u=owner))[0][0]
    assert await creators.active_paying_subscribers(session, creator_id) == 1
    await f.raw(session, "update users set status = 'pending_deletion' where id = :u", u=uid)
    assert await creators.active_paying_subscribers(session, creator_id) == 0


async def test_export_includes_the_new_records(client, session):
    _, code = await make_creator(session)
    r = await register(client, "export", referral={"install_code": code})
    headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
    data = (await client.get("/api/v1/me/export", headers=headers)).json()["data"]
    assert data["age_eligibility"][0]["minimum_age"] == 18
    assert {(p["document"], p["action"]) for p in data["policy_records"]} == {
        ("terms", "accepted"),
        ("privacy", "presented"),
    }
    assert data["referral"][0]["source"] == "install"
    assert "1990-01-01" not in str(data)
