"""FINDING-7005: executable contract 0.16.0 evidence for the Android owner.

Every file in tests/fixtures/android_contract_0_16_0/ is a response of the real application (routers, Pydantic
models, FastAPI serialization, ETag/gzip middleware) over disposable synthetic TEST data. Values that differ between
runs (ids, timestamps, cursors) are replaced by fixed ones in order of first appearance, tokens and e-mail addresses
by placeholders, and creator referral codes are fixed; nothing else is edited. The 0.15.0 and 0.14.0 directories are
the frozen evidence of the previous versions: 0.16.0 differs from 0.15.0 only in the files listed in
`CHANGED_SINCE_0_15_0`, and 0.15.0 files 01-11 differ from 0.14.0 only in the referral statistics.

Regenerate after changing any serialized response, from backend/:
    ROVA_REGEN_FIXTURES=1 python -m pytest -q tests/test_batch1_contract_fixtures.py
Without the variable the test fails if the application no longer produces the committed files."""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from app.core import httpcache, ratelimit
from app.core.db import set_clock
from app.domains.creators import service as creator_service
from app.domains.notifications.models import Notification
from tests import factories as f
from tests.conftest import REGISTRATION, authorize_location, consent, google_token, sign_in
from tests.test_billing_creators import _approved_creator, _publish_terms
from tests.test_geofences import venue

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "fixtures" / "android_contract_0_16_0"
PREVIOUS = OUT.with_name("android_contract_0_15_0")
OLDEST = OUT.with_name("android_contract_0_14_0")
# 0.16.0 against 0.15.0: the contract checksum, PR #23's Quiet Nearby "nearby" reason text ("km from here/from
# <origin> in a straight line"), and `destination_available` on wishlist entries and footprints.
CHANGED_SINCE_0_15_0 = {
    "manifest",
    "01_quiet_nearby_with_primary_photo",
    "02_quiet_nearby_without_photo",
    "10a_wishlist_page1",
    "10a_wishlist_page2",
    "10b_footprints_page1",
    "10b_footprints_page2",
}
PLACEHOLDERS = {
    "access_token": "synthetic-access-token",
    "refresh_token": "synthetic-refresh-token",
    "id_token": "synthetic-google-id-token",
    "email": "synthetic@rova.invalid",
    "contact_email": "synthetic@rova.invalid",
}
GENERATOR = "ROVA_REGEN_FIXTURES=1 python -m pytest -q tests/test_batch1_contract_fixtures.py"
RID = {"X-Request-ID": "fixture-request-0001"}
# Far apart, so each scenario has its own neighbourhood.
COLA, REMOTE, FORT = (15.0469, 73.9750), (11.0000, 76.0000), (15.5550, 73.7500)

_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})")


class Normalizer:
    def __init__(self) -> None:
        self.ids: dict[str, str] = {}
        self.stamps: dict[datetime, datetime] = {}

    def _id(self, m: re.Match) -> str:
        return self.ids.setdefault(m[0], f"00000000-0000-4000-8000-{len(self.ids) + 1:012d}")

    def _stamp(self, m: re.Match) -> str:
        real = datetime.fromisoformat(m[0])
        fake = self.stamps.setdefault(real, datetime(2027, 1, 1, tzinfo=UTC) + timedelta(minutes=5 * len(self.stamps)))
        text = fake.strftime("%Y-%m-%dT%H:%M:%S") + (".000000" if m[1] else "")
        return text + ("Z" if m[2] == "Z" else "+00:00")

    def __call__(self, value: Any, key: str = "") -> Any:
        if isinstance(value, dict):
            out = {k: self(v, k) for k, v in value.items()}
            if "recovery_deadline" in out and "requested_at" in out:  # keep the real 30-day relation readable
                deadline = datetime.fromisoformat(out["requested_at"]) + timedelta(days=30)
                fraction = ".000000" if "." in out["requested_at"] else ""
                out["recovery_deadline"] = deadline.strftime("%Y-%m-%dT%H:%M:%S") + fraction + "Z"
            return out
        if isinstance(value, list):
            return [self(v, key) for v in value]
        if not isinstance(value, str):
            return value
        if key in PLACEHOLDERS:
            return PLACEHOLDERS[key]
        if key in ("next_cursor", "cursor"):  # base64url JSON holding a timestamp and an id
            try:
                inner = json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))
            except (ValueError, binascii.Error):
                return value
            raw = json.dumps(self(inner), separators=(",", ":")).encode()
            return base64.urlsafe_b64encode(raw).decode().rstrip("=")
        return _STAMP.sub(self._stamp, _UUID.sub(self._id, value))


class Recorder:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client, self.norm, self.docs = client, Normalizer(), {}

    async def __call__(
        self,
        name: str,
        op: str,
        url: str,
        *,
        status: int = 200,
        user: dict | None = None,
        params: dict | None = None,
        body: dict | None = None,
        headers: dict | None = None,
    ) -> httpx.Response:
        method = op.split()[0]
        sent = {**RID, **(headers or {}), **(user["headers"] if user else {})}
        r = await self.client.request(method, url, params=params, json=body, headers=sent)
        assert r.status_code == status, f"{name}: {r.status_code} {r.text}"
        payload = r.json() if r.content else None
        kept = {k: r.headers[k] for k in ("content-type", "cache-control", "etag", "retry-after") if k in r.headers}
        self.docs[name] = {
            "synthetic": True,
            "op": op,
            "request": {
                "path": self.norm(url),
                "params": self.norm(params),
                "headers": self.norm({k: v for k, v in (headers or {}).items()}),
                "authenticated": user is not None,
                "body": self.norm(body),
            },
            "status": status,
            "headers": kept,
            "body": self.norm(payload),
        }
        return r

    def etag_of_normalized(self, name: str) -> str:
        """The weak ETag the server would send for the normalized body (the recorded one hashed the real ids)."""
        body = json.dumps(self.docs[name]["body"], ensure_ascii=False, separators=(",", ":")).encode()
        return httpcache.weak_etag(body)


async def _conditional(rec: Recorder, name: str, not_modified: str, op: str, url: str) -> None:
    """Record a cacheable read and its 304, checking the real validators before they are normalized."""
    first = await rec(name, op, url, headers={"Accept-Encoding": "identity"})
    etag = first.headers["etag"]
    assert etag == httpcache.weak_etag(first.content) and etag.startswith('W/"')
    again = await rec(not_modified, op, url, status=304, headers={"If-None-Match": etag})
    assert again.content == b"" and "content-type" not in again.headers
    assert again.headers["etag"] == etag and again.headers["cache-control"] == first.headers["cache-control"]
    zipped = await rec.client.get(url, headers={**RID, "Accept-Encoding": "gzip"})
    assert zipped.json() == first.json() and zipped.headers["etag"] == etag
    assert "accept-encoding" in zipped.headers["vary"].lower()
    assert zipped.headers.get("content-encoding") == ("gzip" if len(first.content) >= httpcache.MIN_SIZE else None)
    stable = rec.etag_of_normalized(name)
    rec.docs[name]["headers"]["etag"] = stable
    rec.docs[not_modified]["headers"]["etag"] = stable
    rec.docs[not_modified]["request"]["headers"]["If-None-Match"] = stable


async def generate(client: httpx.AsyncClient, session) -> dict[str, dict]:  # noqa: ANN001
    rec = Recorder(client)

    # 1-3: Quiet Nearby with a credited photo, without one, and with no alternatives.
    origin = await f.destination(session, "Origin Beach", *COLA)
    photo = await f.destination(session, "Photo Beach", COLA[0] + 0.01, COLA[1], photo=True)
    bare_origin = await f.destination(session, "Bare Origin", 13.0, 74.8)
    await f.destination(session, "Bare Beach", 13.01, 74.8)
    alone = await f.destination(session, "Remote Hill", *REMOTE, category="beach")
    qn = "GET /api/v1/quiet-nearby"
    r = await rec(
        "01_quiet_nearby_with_primary_photo", qn, "/api/v1/quiet-nearby", params={"destination_id": str(origin)}
    )
    [alt] = r.json()["alternatives"]
    assert alt["primary_photo"]["url"] == alt["primary_photo_url"]  # legacy field kept beside the object
    r = await rec(
        "02_quiet_nearby_without_photo", qn, "/api/v1/quiet-nearby", params={"destination_id": str(bare_origin)}
    )
    [alt] = r.json()["alternatives"]
    assert alt["primary_photo"] is None and alt["primary_photo_url"] is None
    r = await rec("03_quiet_nearby_empty", qn, "/api/v1/quiet-nearby", params={"destination_id": str(alone)})
    assert r.json()["alternatives"] == []

    # 4-6: destination detail and boundary, each with its conditional request.
    await _conditional(
        rec,
        "04_destination_detail",
        "05_destination_detail_304",
        "GET /api/v1/destinations/{destination_id}",
        f"/api/v1/destinations/{photo}",
    )
    fort = await venue(session, "Fort Venue", *FORT, category="beach")
    await _conditional(
        rec,
        "06_destination_boundary",
        "06b_destination_boundary_304",
        "GET /api/v1/destinations/{destination_id}/boundary",
        f"/api/v1/destinations/{fort}/boundary",
    )

    # 9 then 7-8: consent lifecycle around presence events.
    user = await sign_in(client, "fixture-presence", name=None)
    auth_url, auth_op = "/api/v1/me/location-authorization", "PUT /api/v1/me/location-authorization"
    grant = {"granted": True, "disclosure_version": "test-location-v1", "age_18_or_over": True}
    r = await rec("09a_location_grant", auth_op, auth_url, user=user, body=grant)
    first_generation = r.json()["consent_generation"]
    [(version,)] = await f.raw(
        session, "select left(md5(ST_AsBinary(boundary)), 16) from destinations where id = :id", id=fort
    )
    window = datetime.fromtimestamp(int(datetime.now(UTC).timestamp()) // 300 * 300, UTC)
    event = {
        "venue_id": str(fort),
        "event_id": str(uuid.uuid4()),
        "boundary_version": version,
        "event_type": "confirmed_presence",
        "observation_window": window.isoformat(),
        "accuracy_band": "high",
        "consent_generation": first_generation,
    }
    presence_url, presence_op = "/api/v1/crowds/presence", "POST /api/v1/crowds/presence"
    r = await rec("07_presence_accepted", presence_op, presence_url, user=user, body=event)
    assert r.json()["status"] == "accepted"
    r = await rec(
        "09b_location_withdrawal",
        auth_op,
        auth_url,
        user=user,
        body={"granted": False, "disclosure_version": "test-location-v1"},
    )
    assert r.json()["consent_generation"] == first_generation + 1
    await rec(
        "11c_error_presence_not_authorized",
        presence_op,
        presence_url,
        status=403,
        user=user,
        body={**event, "event_id": str(uuid.uuid4())},
    )
    r = await rec("09c_location_regrant", auth_op, auth_url, user=user, body=grant)
    assert r.json()["consent_generation"] == first_generation + 1
    await rec("09d_location_status", "GET /api/v1/me/location-authorization", auth_url, user=user)
    r = await rec(
        "08_presence_stale_generation",
        presence_op,
        presence_url,
        user=user,
        body={**event, "event_id": str(uuid.uuid4())},
    )
    assert r.json()["status"] == "stale" and r.json()["consent_generation"] == first_generation + 1
    missing = {k: v for k, v in event.items() if k != "consent_generation"}
    r = await rec(
        "08b_presence_stale_missing_generation",
        presence_op,
        presence_url,
        user=user,
        body={**missing, "event_id": str(uuid.uuid4())},
    )
    assert r.json()["status"] == "stale"

    # 10: paginated lists, two pages where the client follows a cursor.
    walker = await sign_in(client, "fixture-pages", name="TEST Walker")
    saved = [await f.destination(session, f"Saved {i}", 12.0 + i, 75.0) for i in range(3)]
    for d in saved:
        assert (await client.put(f"/api/v1/wishlist/{d}", headers=walker["headers"])).status_code == 200
    for i, d in enumerate(saved):
        await authorize_location(client, walker)
        await consent(client, walker, "community_sharing")
        made = await client.post(
            "/api/v1/footprints",
            json={
                "destination_id": str(d),
                "current_lat": 12.0 + i,
                "current_lon": 75.0,
                "accuracy_m": 20,
                "observed_at": datetime.now(UTC).isoformat(),
                "review": f"TEST review {i}",
            },
            headers={**walker["headers"], "Idempotency-Key": f"fixture-footprint-{i}-{uuid.uuid4()}"},
        )
        assert made.status_code == 201, made.text
    for i in range(3):
        session.add(
            Notification(
                user_id=uuid.UUID(walker["user"]["id"]),
                type="support",
                title=f"TEST notification {i}",
                body="TEST body",
                created_at=datetime(2026, 12, 1, 10, i, tzinfo=UTC),
            )
        )
    await session.commit()
    await _publish_terms(session)
    creator, me = await _approved_creator(client, session, "fixturecreator")
    for i in range(3):
        fan = await sign_in(client, f"fixture-fan-{i}")
        made = await client.post(
            "/api/v1/creators/referrals", json={"code": me["creator"]["referral_code"]}, headers=fan["headers"]
        )
        assert made.status_code in (200, 201), made.text

    for prefix, path, user_ in (
        ("10a_wishlist", "/api/v1/wishlist", walker),
        ("10b_footprints", "/api/v1/footprints", walker),
        ("10c_notifications", "/api/v1/notifications", walker),
        ("10d_referrals", "/api/v1/creators/referrals", creator),
    ):
        r = await rec(f"{prefix}_page1", f"GET {path}", path, user=user_, params={"limit": 2})
        cursor = r.json()["next_cursor"]
        assert cursor, prefix
        r = await rec(f"{prefix}_page2", f"GET {path}", path, user=user_, params={"limit": 2, "cursor": cursor})
        assert r.json()["next_cursor"] is None and len(r.json()["items"]) == 1, prefix

    # 11: the error envelope.
    await rec("11a_error_unauthorized", "GET /api/v1/me", "/api/v1/me", status=401)
    await rec(
        "11b_error_not_found",
        "GET /api/v1/destinations/{destination_id}",
        f"/api/v1/destinations/{uuid.uuid4()}",
        status=404,
    )
    await rec(
        "11d_error_validation",
        "GET /api/v1/quiet-nearby",
        "/api/v1/quiet-nearby",
        status=422,
        params={"destination_id": "not-a-uuid"},
    )
    await rec(
        "11e_error_invalid_cursor",
        "GET /api/v1/wishlist",
        "/api/v1/wishlist",
        status=400,
        user=walker,
        params={"cursor": "not-a-cursor"},
    )

    await _generate_batch2(rec, session, creator)
    await _generate_0_16_0(rec, session)

    contract = yaml.safe_load((ROOT / "contracts" / "openapi.yaml").read_text())
    rec.docs["manifest"] = {
        "synthetic": True,
        "contract_version": contract["info"]["version"],
        "contract_sha256": (ROOT / "contracts" / "openapi.sha256").read_text().split()[0],
        "generator": GENERATOR,
        "fixtures": sorted(rec.docs),
    }
    return rec.docs


async def _generate_batch2(rec: Recorder, session, creator: dict) -> None:  # noqa: ANN001
    """12-15: registration, account deletion and recovery, creator handles and referrals (0.15.0)."""
    ratelimit.reset_memory_store()  # the scenarios above already used part of the per-address sign-in limit
    google_op, google_url = "POST /api/v1/auth/google", "/api/v1/auth/google"
    [(code,)] = await f.raw(session, "select referral_code from creators where user_id = :u", u=creator["user"]["id"])

    def sign_up(sub: str, **registration) -> dict:
        return {"id_token": google_token(sub), "registration": {**REGISTRATION, **registration}}

    async def headers_of(r: httpx.Response) -> dict:
        return {"user": r.json()["user"], "headers": {"Authorization": f"Bearer {r.json()['access_token']}"}}

    await rec("12a_sign_up_policies", "GET /api/v1/auth/policies", "/api/v1/auth/policies")
    for name, status, body in (
        ("12b_error_registration_required", 422, {"id_token": google_token("fixture-new")}),
        ("12c_error_age_requirement_not_met", 403, sign_up("fixture-new", date_of_birth="2020-01-01")),
        ("12d_error_date_of_birth_invalid", 422, sign_up("fixture-new", date_of_birth="1990-02-30")),
        ("12e_error_terms_version_outdated", 422, sign_up("fixture-new", terms_version="test-terms-v0")),
    ):
        await rec(name, google_op, google_url, status=status, body=body)
    r = await rec(
        "12f_registration_with_referral",
        google_op,
        google_url,
        body=sign_up("fixture-new", referral={"install_code": code}),
    )
    assert r.json()["referral"] == {"status": "attributed"}
    new = await headers_of(r)
    await rec("12g_registration_status", "GET /api/v1/auth/registration", "/api/v1/auth/registration", user=new)
    r = await rec(
        "12h_registration_referral_conflict",
        google_op,
        google_url,
        body=sign_up("fixture-conflict", referral={"manual_code": "ROVA-OTHER2", "install_code": code}),
    )
    assert r.json()["referral"] == {"status": "conflict"}
    undecided = await headers_of(r)

    apply_op, apply_url = "POST /api/v1/creators/referrals", "/api/v1/creators/referrals"
    await rec(
        "15a_referral_invalid_code",
        apply_op,
        apply_url,
        status=404,
        user=undecided,
        body={"code": "ROVA-OTHER2", "source": "manual"},
    )
    chosen = {"code": code, "source": "install"}
    await rec("15b_referral_applied", apply_op, apply_url, status=201, user=undecided, body=chosen)
    await rec("15c_referral_already_applied", apply_op, apply_url, status=409, user=undecided, body=chosen)

    applications = "/api/v1/creators/applications"
    application = {
        "full_name": "TEST Applicant",
        "contact_email": "applicant@example.com",
        "audience_range": "1k_10k",
        "accepted_terms_version": "2026-12",
    }
    await rec(
        "14a_error_application_without_handle",
        f"POST {applications}",
        applications,
        status=422,
        user=new,
        body=application,
    )
    r = await rec(
        "14b_application_instagram_only",
        f"POST {applications}",
        applications,
        status=201,
        user=new,
        body={**application, "instagram_handle": "@Test.Applicant"},
    )
    url = f"{applications}/{r.json()['id']}"
    await rec(
        "14c_application_handle_added",
        f"PATCH {applications}/{{application_id}}",
        url,
        user=new,
        body={"x_handle": "test_applicant"},
    )

    delete_op, delete_url = "POST /api/v1/me/delete", "/api/v1/me/delete"
    restore_op, restore_url = "POST /api/v1/auth/account/restore", "/api/v1/auth/account/restore"

    def restore(sub: str) -> dict:
        return {"id_token": google_token(sub), "confirm": "RESTORE"}

    await rec("13a_delete_account", delete_op, delete_url, user=new, body={"confirm": "DELETE"})
    await rec(
        "13b_error_account_pending_deletion",
        google_op,
        google_url,
        status=403,
        body={"id_token": google_token("fixture-new")},
    )
    await rec("13c_restore_account", restore_op, restore_url, body=restore("fixture-new"))
    set_clock(lambda: datetime.now(UTC) - timedelta(days=31))
    r = await rec.client.post(delete_url, json={"confirm": "DELETE"}, headers=undecided["headers"])
    set_clock(None)
    assert r.status_code == 200, r.text
    await rec(
        "13d_error_recovery_expired",
        restore_op,
        restore_url,
        status=403,
        body=restore("fixture-conflict"),
    )
    await rec("13e_error_account_not_found", restore_op, restore_url, status=404, body=restore("fixture-nobody"))


async def _generate_0_16_0(rec: Recorder, session) -> None:  # noqa: ANN001
    """16: a saved place and a footprint whose destination was deactivated with no replacement, and its removal."""
    ratelimit.reset_memory_store()
    user = await sign_in(rec.client, "fixture-history", name="TEST Historian")
    closed = await f.destination(session, "Closed Cove", 14.0, 75.5, photo=True)
    assert (await rec.client.put(f"/api/v1/wishlist/{closed}", headers=user["headers"])).status_code == 200
    await authorize_location(rec.client, user)
    made = await rec.client.post(
        "/api/v1/footprints",
        json={
            "destination_id": str(closed),
            "current_lat": 14.0,
            "current_lon": 75.5,
            "accuracy_m": 20,
            "observed_at": datetime.now(UTC).isoformat(),
            "review": "TEST review",
        },
        headers={**user["headers"], "Idempotency-Key": f"fixture-history-{uuid.uuid4()}"},
    )
    assert made.status_code == 201, made.text
    await f.raw(session, "update destinations set status = 'inactive' where id = :id", id=closed)
    await session.commit()
    r = await rec("16a_wishlist_unavailable_destination", "GET /api/v1/wishlist", "/api/v1/wishlist", user=user)
    [entry] = r.json()["items"]
    assert entry["saved"] and entry["destination_available"] is False and entry["destination"]["primary_photo"] is None
    r = await rec("16b_footprints_unavailable_destination", "GET /api/v1/footprints", "/api/v1/footprints", user=user)
    [fp] = r.json()["items"]
    assert fp["destination_available"] is False and fp["destination"]["crowd"] is None
    await rec(
        "16c_wishlist_remove_unavailable_destination",
        "DELETE /api/v1/wishlist/{destination_id}",
        f"/api/v1/wishlist/{closed}",
        status=204,
        user=user,
    )
    r = await rec.client.get("/api/v1/wishlist", headers=user["headers"])
    assert r.json()["items"] == []


def render(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


async def test_fixtures_match_the_application(client, session, monkeypatch):
    codes = (f"ROVA-SYNTH{n}" for n in range(2, 10))
    monkeypatch.setattr(creator_service, "new_referral_code", lambda: next(codes))
    docs = await generate(client, session)
    if os.environ.get("ROVA_REGEN_FIXTURES") == "1":
        OUT.mkdir(parents=True, exist_ok=True)
        for old in OUT.glob("*.json"):
            old.unlink()
        for name, doc in docs.items():
            (OUT / f"{name}.json").write_text(render(doc))
    assert {p.stem for p in OUT.glob("*.json")} == set(docs), f"regenerate: {GENERATOR}"
    for name, doc in docs.items():
        assert (OUT / f"{name}.json").read_text() == render(doc), f"{name} changed; regenerate: {GENERATOR}"


def test_fixtures_carry_no_credentials_or_real_contact_data():
    text = "".join(p.read_text() for p in sorted(OUT.glob("*.json")))
    assert text, "fixtures missing"
    assert not re.search(r"eyJ[\w-]+\.[\w-]+\.[\w-]+", text), "JWT"
    for needle in ("Bearer ", "@example", "@gmail"):
        assert needle not in text, needle
    for key, value in re.findall(r'"(access_token|refresh_token|id_token)": "([^"]*)"', text):
        assert value == PLACEHOLDERS[key], key


def test_unrelated_0_15_0_responses_are_unchanged():
    previous = list(PREVIOUS.glob("*.json"))
    assert previous, "0.15.0 fixtures missing"
    for old in previous:
        if old.stem not in CHANGED_SINCE_0_15_0:
            assert (OUT / old.name).read_text() == old.read_text(), old.stem


def test_unrelated_0_14_0_responses_are_unchanged():
    """The frozen 0.15.0 evidence against 0.14.0, as when 0.15.0 was published."""
    changed = {"manifest", "10d_referrals_page1", "10d_referrals_page2"}  # referral_link and random codes
    for old in OLDEST.glob("*.json"):
        if old.stem not in changed:
            assert (PREVIOUS / old.name).read_text() == old.read_text(), old.stem


@pytest.mark.parametrize(
    ("schema", "required", "nullable"),
    [("QuietAlternative", ["primary_photo_url", "primary_photo"], ["primary_photo_url", "primary_photo"])],
)
def test_contract_keeps_the_legacy_photo_url_beside_the_new_object(schema, required, nullable):
    doc = yaml.safe_load((ROOT / "contracts" / "openapi.yaml").read_text())
    props = doc["components"]["schemas"][schema]["properties"]
    for name in required:
        assert name in props, name
    for name in nullable:
        assert {"type": "null"} in props[name]["anyOf"], name
