"""FINDING-7005: executable contract 0.14.0 evidence for the Android owner.

Every file in tests/fixtures/android_contract_0_14_0/ is a response of the real application (routers, Pydantic
models, FastAPI serialization, ETag/gzip middleware) over disposable synthetic TEST data. Values that differ between
runs (ids, timestamps, cursors) are replaced by fixed ones in order of first appearance; nothing else is edited.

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

from app.core import httpcache
from app.domains.notifications.models import Notification
from tests import factories as f
from tests.conftest import authorize_location, consent, sign_in
from tests.test_billing_creators import _approved_creator, _publish_terms
from tests.test_geofences import venue

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).parent / "fixtures" / "android_contract_0_14_0"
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
            return {k: self(v, k) for k, v in value.items()}
        if isinstance(value, list):
            return [self(v, key) for v in value]
        if not isinstance(value, str):
            return value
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

    contract = yaml.safe_load((ROOT / "contracts" / "openapi.yaml").read_text())
    rec.docs["manifest"] = {
        "synthetic": True,
        "contract_version": contract["info"]["version"],
        "contract_sha256": (ROOT / "contracts" / "openapi.sha256").read_text().split()[0],
        "generator": GENERATOR,
        "fixtures": sorted(rec.docs),
    }
    return rec.docs


def render(doc: dict) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


async def test_fixtures_match_the_application(client, session):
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
    for needle in ("Bearer ", "access_token", "refresh_token", "@example", "@gmail"):
        assert needle not in text, needle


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
