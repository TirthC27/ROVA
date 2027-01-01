"""Creator social handles (FINDING-7003): at least one of Instagram or X, on submission and on every update."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy.exc import IntegrityError

from tests import factories as f
from tests.conftest import sign_in

URL = "/api/v1/creators/applications"
BASE = {
    "full_name": "Handle Test",
    "contact_email": "handles@example.com",
    "audience_range": "1k_10k",
    "accepted_terms_version": "2026-12",
}
REQUIRED = "At least one social profile is required."
RESPONSE_FIELDS = {
    "id",
    "status",
    "full_name",
    "instagram_handle",
    "x_handle",
    "audience_range",
    "submitted_at",
    "reviewed_at",
}


@pytest.fixture(autouse=True)
async def terms(clean_db, session):
    await f.raw(session, "update creator_programme set terms_version='2026-12', terms_url='https://example.com/t'")
    await session.commit()


async def _apply(client, user, **handles):
    return await client.post(URL, json={**BASE, **handles}, headers=user["headers"])


async def _patch(client, user, app_id, body):
    return await client.patch(f"{URL}/{app_id}", json=body, headers=user["headers"])


async def _stored(client, user):
    row = (await client.get(URL, headers=user["headers"])).json()[0]
    return row["instagram_handle"], row["x_handle"]


def _fields(response) -> list[str]:
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["code"] == "validation_failed" and body["request_id"]
    return [e["field"] for e in body["field_errors"]]


@pytest.mark.parametrize(
    ("handles", "expected"),
    [
        ({"instagram_handle": "asha.travels"}, ("asha.travels", None)),
        ({"instagram_handle": "asha", "x_handle": None}, ("asha", None)),
        ({"x_handle": "asha_x"}, (None, "asha_x")),
        ({"instagram_handle": "@Asha", "x_handle": "@Asha"}, ("asha", "asha")),
        ({"instagram_handle": "  @asha  ", "x_handle": "   "}, ("asha", None)),
        ({"instagram_handle": "", "x_handle": "\tasha_x\n"}, (None, "asha_x")),
        ({"instagram_handle": "https://www.instagram.com/Asha.T/"}, ("asha.t", None)),
        ({"instagram_handle": "https://instagram.com/" + "a" * 30}, ("a" * 30, None)),
        ({"x_handle": "https://x.com/asha_x"}, (None, "asha_x")),
        ({"x_handle": "https://www.twitter.com/" + "b" * 15 + "/"}, (None, "b" * 15)),
    ],
)
async def test_valid_submission(client, handles, expected):
    u = await sign_in(client, "h-valid")
    r = await _apply(client, u, **handles)
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) == RESPONSE_FIELDS and body["status"] == "pending"
    assert (body["instagram_handle"], body["x_handle"]) == expected
    assert await _stored(client, u) == expected


@pytest.mark.parametrize(
    "handles",
    [
        {},
        {"instagram_handle": None, "x_handle": None},
        {"instagram_handle": "", "x_handle": ""},
        {"instagram_handle": "   ", "x_handle": "\t\n"},
    ],
)
async def test_neither_handle_is_rejected(client, handles):
    u = await sign_in(client, "h-none")
    r = await _apply(client, u, **handles)
    assert _fields(r) == ["request"]
    assert REQUIRED in r.json()["field_errors"][0]["message"]
    assert (await client.get(URL, headers=u["headers"])).json() == []


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("instagram_handle", "@"),
        ("instagram_handle", "@@asha"),
        ("instagram_handle", "asha travels"),
        ("instagram_handle", "asha-travels"),
        ("instagram_handle", "ashá"),
        ("instagram_handle", ".asha"),
        ("instagram_handle", "asha."),
        ("instagram_handle", "as..ha"),
        ("instagram_handle", "a" * 31),
        ("instagram_handle", "https://instagram.com/" + "a" * 31),
        ("instagram_handle", "https://instagram.com/"),
        ("instagram_handle", "https://instagram.com/p/abc123"),
        ("instagram_handle", "https://instagram.com/asha?igsh=1"),
        ("instagram_handle", "http://instagram.com/asha"),
        ("instagram_handle", "instagram.com/asha"),
        ("instagram_handle", "https://x.com/asha"),
        ("instagram_handle", "https://instagram.com.evil.example/asha"),
        ("x_handle", "asha.x"),
        ("x_handle", "a" * 16),
        ("x_handle", "https://instagram.com/asha"),
        ("x_handle", "https://example.com/asha"),
        ("x_handle", 12),
    ],
)
async def test_one_valid_handle_does_not_excuse_a_malformed_one(client, field, value):
    u = await sign_in(client, "h-bad")
    other = "x_handle" if field == "instagram_handle" else "instagram_handle"
    assert _fields(await _apply(client, u, **{field: value, other: "valid_one"})) == [field]
    assert (await client.get(URL, headers=u["headers"])).json() == []


async def test_add_replace_and_remove_handles(client):
    u = await sign_in(client, "h-update")
    app_id = (await _apply(client, u, instagram_handle="first")).json()["id"]

    r = await _patch(client, u, app_id, {"x_handle": " @Second "})
    assert r.status_code == 200, r.text
    assert set(r.json()) == RESPONSE_FIELDS and r.json()["status"] == "pending"
    assert (r.json()["instagram_handle"], r.json()["x_handle"]) == ("first", "second")

    r = await _patch(client, u, app_id, {"instagram_handle": "https://instagram.com/third/"})
    assert (r.json()["instagram_handle"], r.json()["x_handle"]) == ("third", "second")

    r = await _patch(client, u, app_id, {"instagram_handle": None})
    assert (r.json()["instagram_handle"], r.json()["x_handle"]) == (None, "second")

    r = await _patch(client, u, app_id, {"instagram_handle": "fourth", "x_handle": ""})
    assert (r.json()["instagram_handle"], r.json()["x_handle"]) == ("fourth", None)

    assert (await _patch(client, u, app_id, {})).status_code == 200
    assert await _stored(client, u) == ("fourth", None)


async def test_update_cannot_remove_the_final_handle_or_add_a_malformed_one(client):
    u = await sign_in(client, "h-final")
    app_id = (await _apply(client, u, x_handle="only_one")).json()["id"]
    for body in ({"x_handle": None}, {"x_handle": "  "}, {"instagram_handle": "", "x_handle": None}):
        r = await _patch(client, u, app_id, body)
        assert _fields(r) == ["request"]
        assert REQUIRED in r.json()["field_errors"][0]["message"]
    assert _fields(await _patch(client, u, app_id, {"instagram_handle": "bad handle"})) == ["instagram_handle"]
    assert _fields(await _patch(client, u, app_id, {"x_handle": None, "instagram_handle": "a..b"})) == [
        "instagram_handle"
    ]
    assert await _stored(client, u) == (None, "only_one")


async def test_stored_handle_from_the_old_rules_cannot_become_the_only_unchecked_one(client, session):
    u = await sign_in(client, "h-legacy")
    app_id = (await _apply(client, u, instagram_handle="good")).json()["id"]
    await f.raw(session, "update creator_applications set x_handle='old.style'")
    await session.commit()
    assert await _stored(client, u) == ("good", "old.style")  # reading does not rewrite existing rows
    assert _fields(await _patch(client, u, app_id, {"instagram_handle": None})) == ["x_handle"]
    r = await _patch(client, u, app_id, {"x_handle": None})
    assert r.status_code == 200 and (r.json()["instagram_handle"], r.json()["x_handle"]) == ("good", None)


async def test_concurrent_removals_leave_one_handle(client):
    u = await sign_in(client, "h-race")
    app_id = (await _apply(client, u, instagram_handle="ig", x_handle="xx")).json()["id"]
    results = await asyncio.gather(
        _patch(client, u, app_id, {"instagram_handle": None}), _patch(client, u, app_id, {"x_handle": None})
    )
    assert sorted(r.status_code for r in results) == [200, 422], [r.text for r in results]
    assert (await _stored(client, u)).count(None) == 1


async def test_only_the_owner_updates_and_only_while_pending(client):
    u = await sign_in(client, "h-owner")
    app_id = (await _apply(client, u, instagram_handle="mine")).json()["id"]
    other = await sign_in(client, "h-other")
    assert (await _patch(client, other, app_id, {"instagram_handle": "theirs"})).status_code == 404
    assert (await client.patch(f"{URL}/{app_id}", json={"x_handle": "anon"})).status_code == 401
    assert (await client.post(f"{URL}/{app_id}/withdraw", headers=u["headers"])).status_code == 200
    r = await _patch(client, u, app_id, {"instagram_handle": "later"})
    assert r.status_code == 409 and r.json()["code"] == "application_not_pending"
    assert await _stored(client, u) == ("mine", None)


async def test_approved_application_is_not_editable_and_submission_does_not_approve(client, session):
    u = await sign_in(client, "h-approved")
    app_id = (await _apply(client, u, x_handle="creator_x")).json()["id"]
    me = (await client.get("/api/v1/creators/me", headers=u["headers"])).json()
    assert me["application_status"] == "pending" and me["creator"] is None
    admin = await sign_in(client, "h-admin")
    await f.make_role(session, admin["user"]["id"], "reviewer")
    r = await client.post(
        f"/api/v1/internal/admin/creators/applications/{app_id}/approve", json={}, headers=admin["headers"]
    )
    assert r.status_code == 200, r.text
    r = await _patch(client, u, app_id, {"instagram_handle": "swapped"})
    assert r.status_code == 409 and r.json()["code"] == "application_not_pending"
    assert await _stored(client, u) == (None, "creator_x")


async def test_pending_deletion_account_cannot_apply_or_update(client, session):
    u = await sign_in(client, "h-deleting")
    app_id = (await _apply(client, u, instagram_handle="kept")).json()["id"]
    await f.raw(session, "update users set status='pending_deletion'")
    await session.commit()
    for r in (await _patch(client, u, app_id, {"x_handle": "new"}), await _apply(client, u, x_handle="new")):
        assert r.status_code == 403 and r.json()["code"] == "account_pending_deletion"
    assert await f.raw(session, "select instagram_handle, x_handle from creator_applications") == [("kept", None)]


async def test_database_still_requires_a_handle(client, session):
    u = await sign_in(client, "h-db")
    await _apply(client, u, instagram_handle="db")
    with pytest.raises(IntegrityError, match="one_social"):
        await f.raw(session, "update creator_applications set instagram_handle=null")
    await session.rollback()


async def test_openapi_states_the_cross_field_rule():
    from app.main import app

    schema = app.openapi()["components"]["schemas"]["ApplicationCreate"]
    assert [branch["required"] for branch in schema["anyOf"]] == [["instagram_handle"], ["x_handle"]]
    assert "At least one of" in schema["description"]
    assert not {"instagram_handle", "x_handle"} & set(schema["required"])
