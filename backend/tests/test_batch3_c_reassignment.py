"""Brief §8: user relationships across a confirmed destination merge. Synthetic data; no notification is sent."""

from __future__ import annotations

import asyncio
import uuid
from collections import Counter
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.core.db import get_engine, get_sessionmaker, utcnow
from app.core.models import MediaUpload
from app.domains.crowds import engine
from app.domains.crowds.models import CrowdAlertSubscription
from app.domains.discovery.models import LocalAwarenessReport
from app.domains.discovery.venues import hygiene, review, upsert
from app.domains.engagement import service
from app.domains.engagement.service import ReassignmentCounts, reassign_destination
from app.domains.users.lifecycle import PENDING_DELETION
from tests import factories as f
from tests.conftest import consent, sign_in
from tests.test_crowds import _set_condition
from tests.test_engagement import COLA, fix


async def pair(session) -> tuple[uuid.UUID, uuid.UUID]:  # noqa: ANN001
    old = await f.destination(session, "Duplicate", *COLA)
    new = await f.destination(session, "Survivor", *COLA)
    return old, new


async def decide(session, old, new, state=hygiene.DuplicateState.DUPLICATE) -> None:  # noqa: ANN001
    primary = None if state == hygiene.DuplicateState.DISTINCT else new
    await review.decide_duplicate(session, old, new, state, "QA", primary=primary)
    await session.commit()


async def mark_merged(session, *ids: uuid.UUID) -> None:  # noqa: ANN001
    await f.raw(
        session,
        "update destinations set status='inactive', inactive_reason='merged' where id = any(:i)",
        i=list(ids),
    )
    await session.commit()


async def sweep() -> Counter:
    st: Counter = Counter()
    async with get_engine().begin() as conn:
        await upsert.reassign_merged(conn, st)
    return st


async def snapshot(session) -> dict[str, list]:  # noqa: ANN001
    await session.rollback()
    out = {
        t: await f.raw(session, f"select to_jsonb(x) from {t} x order by to_jsonb(x)::text")  # noqa: S608
        for t in ("footprints", "wishlist_items", "crowd_alert_subscriptions", "local_awareness_reports")
    }
    await session.rollback()
    return out


async def subs(session, user) -> dict[uuid.UUID, CrowdAlertSubscription]:  # noqa: ANN001
    await session.rollback()
    rows = await session.scalars(
        select(CrowdAlertSubscription)
        .where(CrowdAlertSubscription.user_id == uuid.UUID(user["user"]["id"]))
        .execution_options(populate_existing=True)
    )
    out = {s.destination_id: s for s in rows}
    session.expunge_all()
    await session.rollback()
    return out


async def subscribe(client, user, dest: uuid.UUID, level: str = "low") -> str:  # noqa: ANN001
    await consent(client, user, "crowd_alerts")
    body = {"destination_id": str(dest), "trigger_level": level}
    r = await client.post("/api/v1/crowd-alerts", json=body, headers=user["headers"])
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def save(client, user, dest: uuid.UUID) -> None:  # noqa: ANN001
    assert (await client.put(f"/api/v1/wishlist/{dest}", headers=user["headers"])).status_code == 200


async def footprint(client, user, dest: uuid.UUID, **extra) -> dict:  # noqa: ANN001
    body = {"destination_id": str(dest), **fix(), **extra}
    r = await client.post("/api/v1/footprints", json=body, headers=user["headers"])
    assert r.status_code == 201, r.text
    return r.json()


async def post(session, user, dest: uuid.UUID, **extra) -> uuid.UUID:  # noqa: ANN001
    values = {
        "author_user_id": uuid.UUID(user["user"]["id"]),
        "category": "transport",
        "destination_id": dest,
        "location_label": "TEST Old Name",
        "location": f"SRID=4326;POINT({COLA[1]} {COLA[0]})",
        "title": "TEST tip",
        "body": "TEST body",
        "location_verified": True,
        "valid_until": utcnow() + timedelta(days=30),
        **extra,
    }
    report = LocalAwarenessReport(**values)
    session.add(report)
    await session.commit()
    return report.id


async def test_confirmed_merge_moves_all_user_relationships(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await footprint(client, u, old)
    await save(client, u, old)
    await subscribe(client, u, old)
    await post(session, u, old)
    await decide(session, old, new)
    await mark_merged(session, old)

    expected = ReassignmentCounts(footprints=1, wishlist_moved=1, alerts_moved=1, local_awareness_posts=1)
    before = await snapshot(session)
    assert await reassign_destination(session, old, new, dry_run=True) == expected
    assert await snapshot(session) == before
    assert await reassign_destination(session, old, new) == expected
    await session.commit()
    for table in ("footprints", "crowd_alert_subscriptions", "local_awareness_reports"):
        assert await f.raw(session, f"select destination_id from {table}") == [(new,)]  # noqa: S608
    live = await f.raw(session, "select destination_id from wishlist_items where deleted_at is null")
    assert live == [(new,)]


@pytest.mark.parametrize("evidence", ["similar_name", "proximity", "overlapping_boundary", "shared_category"])
@pytest.mark.parametrize("verdict", ["pending", "distinct"])
async def test_unapproved_or_similar_candidate_moves_nothing(client, session, evidence, verdict) -> None:  # noqa: ANN001
    old, new = await pair(session)  # same point, same category
    u = await sign_in(client, "traveller")
    await footprint(client, u, old)
    await save(client, u, old)
    await subscribe(client, u, old)
    await post(session, u, old)
    await hygiene.record_duplicate_candidate(session, old, new, {"kind": "duplicate", "tier": evidence})
    await session.commit()
    if verdict == "distinct":
        await decide(session, old, new, hygiene.DuplicateState.DISTINCT)
    await mark_merged(session, old)  # even the import's own de-duplication mark moves nothing by itself
    before = await snapshot(session)
    assert (await sweep())["merged_with_survivor"] == 0
    assert await snapshot(session) == before


async def test_parent_child_decision_moves_nothing(client, session) -> None:  # noqa: ANN001
    child, parent = await pair(session)
    u = await sign_in(client, "traveller")
    await footprint(client, u, child)
    await subscribe(client, u, child)
    await post(session, u, child)
    await decide(session, child, parent, hygiene.DuplicateState.PARENT_CHILD)
    await mark_merged(session, child)
    before = await snapshot(session)
    assert (await sweep())["merged_with_survivor"] == 0
    assert await snapshot(session) == before


async def test_deactivation_without_survivor_keeps_historical_summary(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await footprint(client, u, old)
    await save(client, u, old)
    await post(session, u, old)
    await decide(session, old, new)
    await f.raw(session, "update destinations set status='inactive', inactive_reason=null where id=:i", i=old)
    await session.commit()
    before = await snapshot(session)
    assert (await sweep())["merged_with_survivor"] == 0
    assert await snapshot(session) == before
    r = await client.get("/api/v1/footprints", headers=u["headers"])
    [item] = r.json()["items"]
    assert item["destination"]["id"] == str(old) and item["destination_available"] is False


async def test_repeated_approved_merge_is_idempotent(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    same, differs = await sign_in(client, "same"), await sign_in(client, "differs")
    for user, level in ((same, "low"), (differs, "high")):
        await footprint(client, user, old)
        await save(client, user, old)
        await subscribe(client, user, old, level)
        await subscribe(client, user, new, "low")
        await post(session, user, old)
    await decide(session, old, new)
    await mark_merged(session, old)
    first = await sweep()
    once = await snapshot(session)
    assert first["reassigned_alerts_deduplicated"] == 1 and first["reassigned_alert_conflicts"] == 1
    second = await sweep()
    assert await snapshot(session) == once
    assert second["reassigned_alert_conflicts"] == 1 and "reassigned_footprints" not in second
    [(n,)] = await f.raw(session, "select count(*) from audit_events where action='destination.alert_conflict'")
    assert n == 1


async def test_conflicting_alert_levels_keep_both_intents_reviewable(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    old_sub = await subscribe(client, u, old, "high")
    await subscribe(client, u, new, "low")
    await decide(session, old, new)
    await mark_merged(session, old)
    assert (await sweep())["reassigned_alert_conflicts"] == 1
    assert {d: s.trigger_level for d, s in (await subs(session, u)).items()} == {old: "high", new: "low"}
    listed = (await client.get("/api/v1/crowd-alerts", headers=u["headers"])).json()
    assert len(listed) == 2  # the user sees both
    await _set_condition(session, old, "high")
    assert await engine.evaluate_alerts(session) == 0  # the held one stays silent
    await session.commit()

    # The user cancels the survivor's alert: the held one must not move in and turn alerts back on.
    survivor = (await subs(session, u))[new]
    assert (await client.delete(f"/api/v1/crowd-alerts/{survivor.id}", headers=u["headers"])).status_code == 204
    assert (await sweep())["reassigned_alert_conflicts"] == 1
    assert {d: str(s.id) for d, s in (await subs(session, u)).items()} == {old: old_sub}


async def test_identical_subscriptions_collapse_without_duplicate_notification(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await subscribe(client, u, old)
    await subscribe(client, u, new)
    await _set_condition(session, old, "low")
    assert await engine.evaluate_alerts(session) == 1  # delivered for the old record only
    await session.commit()
    delivered = (await subs(session, u))[old].last_notified_at
    kept = (await subs(session, u))[new].id
    await decide(session, old, new)
    await mark_merged(session, old)
    assert (await sweep())["reassigned_alerts_deduplicated"] == 1
    after = await subs(session, u)
    assert set(after) == {new} and after[new].id == kept
    assert (after[new].last_notified_at, after[new].last_notified_level) == (delivered, "low")
    await _set_condition(session, new, "low")
    assert await engine.evaluate_alerts(session) == 0  # throttled by the carried delivery state


async def test_previously_delivered_state_preserved(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    ident = await subscribe(client, u, old)
    await _set_condition(session, old, "low")
    assert await engine.evaluate_alerts(session) == 1
    await session.commit()
    before = (await subs(session, u))[old]
    await decide(session, old, new)
    await mark_merged(session, old)
    await sweep()
    after = (await subs(session, u))[new]
    assert (str(after.id), after.last_notified_at, after.last_notified_level, after.created_at) == (
        ident,
        before.last_notified_at,
        "low",
        before.created_at,
    )
    await _set_condition(session, new, "low")
    assert await engine.evaluate_alerts(session) == 0


async def test_subscription_without_alert_consent_stays_silent(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await subscribe(client, u, old)
    await consent(client, u, "crowd_alerts", False)
    consents = await f.raw(session, "select to_jsonb(x) from user_consents x order by 1")
    prefs = await f.raw(session, "select to_jsonb(x) from notification_preferences x order by 1")
    await session.rollback()
    await decide(session, old, new)
    await mark_merged(session, old)
    await sweep()
    await _set_condition(session, new, "low")
    assert await engine.evaluate_alerts(session) == 0
    await session.commit()
    assert await f.raw(session, "select to_jsonb(x) from user_consents x order by 1") == consents
    assert await f.raw(session, "select to_jsonb(x) from notification_preferences x order by 1") == prefs


async def test_pending_deletion_and_revoked_accounts_not_reactivated(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    leaving = await sign_in(client, "leaving")
    await subscribe(client, leaving, old)
    await post(session, leaving, old)
    await f.raw(
        session, "update users set status=:st where id=:i", st=PENDING_DELETION, i=uuid.UUID(leaving["user"]["id"])
    )
    await session.commit()
    users = await f.raw(session, "select to_jsonb(x) from users x order by 1")
    await session.rollback()
    await decide(session, old, new)
    await mark_merged(session, old)
    await sweep()
    assert await f.raw(session, "select to_jsonb(x) from users x order by 1") == users
    feed = await client.get("/api/v1/local-awareness", params={"lat": COLA[0], "lon": COLA[1]})
    assert feed.json()["items"] == []  # still hidden while the account is being deleted


async def test_posts_keep_author_timestamps_media_moderation_expiry_label(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "author")
    upload = MediaUpload(
        owner_user_id=uuid.UUID(u["user"]["id"]),
        purpose="local_awareness",
        storage_key="test/photo.jpg",
        content_type="image/jpeg",
        size_bytes=10,
        width=1,
        height=1,
        sha256="0" * 64,
        status="approved",
    )
    session.add(upload)
    await session.flush()
    for status in ("published", "hidden_pending_review", "removed"):
        await post(session, u, old, status=status, photo_upload_id=upload.id, flag_count=1, upvotes=2)
    await decide(session, old, new)
    await mark_merged(session, old)
    before = (await snapshot(session))["local_awareness_reports"]
    assert (await sweep())["reassigned_local_awareness_posts"] == 3
    after = (await snapshot(session))["local_awareness_reports"]
    strip = lambda rows: sorted((r for (r,) in rows), key=lambda r: r["id"])  # noqa: E731
    assert strip(after) == [{**r, "destination_id": str(new)} for r in strip(before)]


async def test_expired_post_stays_expired(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "author")
    expired = utcnow() - timedelta(days=1)
    await post(session, u, old, valid_until=expired)
    await decide(session, old, new)
    await mark_merged(session, old)
    await sweep()
    assert await f.raw(session, "select destination_id, valid_until from local_awareness_reports") == [(new, expired)]
    feed = await client.get("/api/v1/local-awareness", params={"lat": COLA[0], "lon": COLA[1]})
    assert feed.json()["items"] == []


async def test_failed_merge_rolls_back_every_relationship(client, session, monkeypatch) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await footprint(client, u, old)
    await save(client, u, old)
    await subscribe(client, u, old, "high")
    await subscribe(client, u, new, "low")
    await post(session, u, old)
    await decide(session, old, new)
    await mark_merged(session, old)
    before = await snapshot(session)
    real = service._reassign_alerts

    async def fails(*args):  # noqa: ANN002, ANN202
        await real(*args)
        raise RuntimeError("TEST failure inside the reassignment")

    monkeypatch.setattr(service, "_reassign_alerts", fails)
    with pytest.raises(RuntimeError, match="TEST failure"):
        await sweep()
    assert await snapshot(session) == before
    assert await f.raw(session, "select 1 from audit_events where action='destination.alert_conflict'") == []


async def test_concurrent_writes_during_merge(client, session) -> None:  # noqa: ANN001
    """A subscription to the survivor is being written while the merge runs: the merge waits for it and then
    combines the two, instead of failing on the unique key."""
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await subscribe(client, u, old)
    await decide(session, old, new)
    await mark_merged(session, old)
    async with get_sessionmaker()() as writer:
        writer.add(CrowdAlertSubscription(user_id=uuid.UUID(u["user"]["id"]), destination_id=new, trigger_level="low"))
        await writer.flush()
        merge = asyncio.create_task(sweep())
        done, _ = await asyncio.wait({merge}, timeout=0.5)
        assert not done
        await writer.commit()
    assert (await asyncio.wait_for(merge, 10))["reassigned_alerts_deduplicated"] == 1
    assert set(await subs(session, u)) == {new}


async def test_private_footprints_and_unpublished_survivor_stay_restricted(client, session, monkeypatch) -> None:  # noqa: ANN001
    old, new = await pair(session)
    owner, other = await sign_in(client, "owner"), await sign_in(client, "other")
    await footprint(client, owner, old)
    await post(session, owner, old)
    await decide(session, old, new)
    await mark_merged(session, old)
    await sweep()
    assert (await client.get("/api/v1/footprints/community", params={"destination_id": str(new)})).json()["items"] == []
    assert (await client.get("/api/v1/footprints", headers=other["headers"])).json()["items"] == []
    assert await f.raw(session, "select visibility, moderation_status from footprints") == [("private", "visible")]
    await session.rollback()
    # With the publication filter on, the unpublished survivor is not linked from the moved post.
    from app.domains.discovery import publication

    monkeypatch.setattr(publication, "publication_filter_enabled", lambda: True)
    [item] = (await client.get("/api/v1/local-awareness", params={"lat": COLA[0], "lon": COLA[1]})).json()["items"]
    assert item["destination_id"] is None
    assert (await client.get(f"/api/v1/destinations/{new}")).status_code == 404


async def test_historical_footprints_keep_visit_data(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await footprint(client, u, old, review="low tide", experience_tags=["peaceful"])
    await footprint(client, u, old)
    await decide(session, old, new)
    await mark_merged(session, old)
    before = {r["id"]: r for (r,) in (await snapshot(session))["footprints"]}
    await sweep()
    after = {r["id"]: r for (r,) in (await snapshot(session))["footprints"]}
    assert after == {
        i: {**r, "destination_id": str(new), "updated_at": after[i]["updated_at"]} for i, r in before.items()
    }


async def test_wishlist_saved_on_both_keeps_one(client, session) -> None:  # noqa: ANN001
    old, new = await pair(session)
    u = await sign_in(client, "traveller")
    await save(client, u, old)
    await save(client, u, new)
    await decide(session, old, new)
    await mark_merged(session, old)
    st = await sweep()
    assert st["reassigned_wishlist_merged"] == 1 and "reassigned_wishlist_moved" not in st
    items = (await client.get("/api/v1/wishlist", headers=u["headers"])).json()["items"]
    assert [i["destination_id"] for i in items] == [str(new)]
