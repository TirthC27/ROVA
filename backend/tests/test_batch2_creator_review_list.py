"""Admin creator application review list and moderation around account deletion and recovery."""

from __future__ import annotations

import uuid

from tests import factories as f
from tests.conftest import sign_in
from tests.test_batch2_cross_feature import APPLICATIONS, APPLY, publish_creator_terms, restored
from tests.test_batch2_deletion import count, finish_deletion, request_deletion, restore

ADMIN = "/api/v1/internal/admin/creators"


async def applicant(client, sub: str) -> tuple[dict, str]:
    u = await sign_in(client, sub)
    r = await client.post(APPLICATIONS, json={**APPLY, "x_handle": "synthetic"}, headers=u["headers"])
    assert r.status_code == 201, r.text
    return u, r.json()["id"]


async def reviewer(client, session) -> dict:
    u = await sign_in(client, "reviewer")
    await f.make_role(session, u["user"]["id"], "reviewer")
    return u


async def listed(client, admin: dict, **params) -> list[str]:
    r = await client.get(f"{ADMIN}/applications", params=params, headers=admin["headers"])
    assert r.status_code == 200, r.text
    return [a["id"] for a in r.json()]


async def test_review_queue_leaves_out_leaving_applicants_before_applying_the_limit(client, session):
    await publish_creator_terms(session)
    # oldest first, so the excluded applications would otherwise fill the first page
    leaving, leaving_app = await applicant(client, "leaving")
    deleting, deleting_app = await applicant(client, "deleting")
    _, first = await applicant(client, "first")
    _, second = await applicant(client, "second")
    admin = await reviewer(client, session)
    assert await listed(client, admin) == [leaving_app, deleting_app, first, second]

    await request_deletion(client, leaving, days_ago=1)
    await request_deletion(client, deleting, days_ago=1)
    await f.raw(session, "update users set status = 'deleting' where id = :u", u=deleting["user"]["id"])
    await session.commit()

    assert await listed(client, admin) == [first, second]
    assert await listed(client, admin, limit=2) == [first, second]
    assert await listed(client, admin, limit=1) == [first]
    # the records themselves are kept
    assert await count(session, "creator_applications", "status = 'pending'") == 4


async def test_decided_and_withdrawn_applications_stay_listed_during_the_recovery_period(client, session):
    await publish_creator_terms(session)
    admin = await reviewer(client, session)
    approved, approved_app = await applicant(client, "approved")
    rejected, rejected_app = await applicant(client, "rejected")
    withdrawn, withdrawn_app = await applicant(client, "withdrawn")
    for app_id, action in ((approved_app, "approve"), (rejected_app, "reject")):
        r = await client.post(f"{ADMIN}/applications/{app_id}/{action}", json={}, headers=admin["headers"])
        assert r.status_code == 200, r.text
    r = await client.post(f"{APPLICATIONS}/{withdrawn_app}/withdraw", headers=withdrawn["headers"])
    assert r.status_code == 200, r.text
    for u in (approved, rejected, withdrawn):
        await request_deletion(client, u, days_ago=1)

    assert await listed(client, admin, status="approved") == [approved_app]
    assert await listed(client, admin, status="rejected") == [rejected_app]
    assert await listed(client, admin, status="withdrawn") == [withdrawn_app]


async def test_restored_applicant_returns_to_the_queue_under_the_existing_rules(client, session):
    await publish_creator_terms(session)
    admin = await reviewer(client, session)
    u, app_id = await applicant(client, "comeback")
    held, held_app = await applicant(client, "held")
    approve = f"{ADMIN}/applications/{{}}/approve"
    for account in (u, held):
        await request_deletion(client, account, days_ago=1)
    # suspended before the request, as the record remembers
    await f.raw(
        session,
        "update account_deletions set previous_status = 'suspended' where user_id = :u",
        u=held["user"]["id"],
    )
    await session.commit()
    assert await listed(client, admin) == []
    for pending in (app_id, held_app):
        r = await client.post(approve.format(pending), json={}, headers=admin["headers"])
        assert (r.status_code, r.json()["code"]) == (403, "account_pending_deletion"), r.text

    await restored(client, "comeback")
    await restored(client, "held")
    assert await listed(client, admin) == [app_id, held_app]
    r = await client.post(approve.format(held_app), json={}, headers=admin["headers"])
    assert (r.status_code, r.json()["code"]) == (403, "account_suspended"), r.text
    r = await client.post(approve.format(app_id), json={}, headers=admin["headers"])
    assert r.status_code == 200, r.text
    assert await count(session, "creators") == 1


async def test_moderation_cannot_bring_back_a_permanently_deleted_applicant(client, session):
    await publish_creator_terms(session)
    admin = await reviewer(client, session)
    await f.make_role(session, admin["user"]["id"], "admin")
    u, app_id = await applicant(client, "gone")
    r = await client.post(f"{ADMIN}/applications/{app_id}/approve", json={}, headers=admin["headers"])
    assert r.status_code == 200, r.text
    creator_id = r.json()["id"]
    await request_deletion(client, u, days_ago=1)
    await finish_deletion()

    for status in ("pending", "approved", "rejected", "withdrawn"):
        assert await listed(client, admin, status=status) == []
    for url, body in (
        (f"{ADMIN}/applications/{app_id}/approve", {}),
        (f"{ADMIN}/applications/{app_id}/reject", {}),
        (f"{ADMIN}/{creator_id}/end", {"status": "suspended", "reason": "synthetic"}),
    ):
        r = await client.post(url, json=body, headers=admin["headers"])
        assert r.status_code == 404, (url, r.text)
    assert (await restore(client, "gone")).status_code == 404
    gone = uuid.UUID(u["user"]["id"])
    for table, column in (("users", "id"), ("creator_applications", "user_id"), ("creators", "user_id")):
        assert await count(session, table, f"{column} = :u", u=gone) == 0, table
