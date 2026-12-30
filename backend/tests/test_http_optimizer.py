"""Batch 3: JSON gzip, ETag/304 on destination detail and boundary, and crowd-validity-bounded max-age."""

from __future__ import annotations

import gzip
from datetime import UTC, datetime, timedelta

from app.core import httpcache
from app.domains.crowds.models import CrowdCondition
from app.domains.discovery.router import detail_cache_control
from tests import factories as f
from tests.conftest import sign_in

COLA = (15.0469, 73.9750)
GZ = {"accept-encoding": "gzip"}
ID = {"accept-encoding": "identity"}


async def _raw(client, url, **kw):  # noqa: ANN001, ANN003, ANN202
    r = await client.get(url, **kw)
    return r, r.headers.get("content-encoding")


async def test_large_json_is_gzipped_small_is_not(client, session):
    for i in range(30):
        await f.destination(session, f"Gzip Beach {i}", COLA[0] + 0.001 * i, COLA[1])
    url = "/api/v1/destinations"
    params = {"lat": COLA[0], "lon": COLA[1], "radius_m": 20000, "limit": 30}
    big, enc = await _raw(client, url, params=params, headers=GZ)
    plain, enc2 = await _raw(client, url, params=params, headers=ID)
    assert enc == "gzip" and enc2 is None and big.json()["items"] == plain.json()["items"]
    assert "Accept-Encoding" in big.headers["vary"]
    small, enc3 = await _raw(client, "/api/v1/destinations/00000000-0000-0000-0000-000000000000", headers=GZ)
    assert small.status_code == 404 and enc3 is None


async def test_gzip_level_and_threshold():
    assert httpcache.LEVEL == 1 and httpcache.MIN_SIZE == 1024
    body = b'{"a": "' + b"x" * 5000 + b'"}'
    assert len(gzip.compress(body, httpcache.LEVEL)) < len(body) / 10


async def test_detail_etag_and_304(client, session):
    did = await f.destination(session, "Etag Beach", *COLA)
    r1 = await client.get(f"/api/v1/destinations/{did}", headers=ID)
    etag = r1.headers["etag"]
    assert etag.startswith('W/"') and r1.headers["cache-control"].startswith("private, max-age=")
    assert "must-revalidate" in r1.headers["cache-control"] and "Authorization" in r1.headers["vary"]
    r2 = await client.get(f"/api/v1/destinations/{did}", headers={**GZ, "if-none-match": etag})
    assert r2.status_code == 304 and r2.content == b"" and r2.headers["etag"] == etag
    r3 = await client.get(f"/api/v1/destinations/{did}", headers={"if-none-match": 'W/"other"'})
    assert r3.status_code == 200


async def test_signed_in_detail_is_private_and_has_its_own_etag(client, session):
    did = await f.destination(session, "Wish Beach", *COLA)
    anon = await client.get(f"/api/v1/destinations/{did}")
    user = await sign_in(client, "etag-user")
    r = await client.put(f"/api/v1/wishlist/{did}", headers=user["headers"])
    assert r.status_code in (200, 201), r.text
    mine = await client.get(f"/api/v1/destinations/{did}", headers=user["headers"])
    assert mine.json()["in_wishlist"] is True and mine.headers["etag"] != anon.headers["etag"]
    assert mine.headers["cache-control"].startswith("private")


async def test_max_age_never_outlives_crowd_validity(client, session):
    did = await f.destination(session, "Crowd Beach", *COLA)
    now = datetime.now(UTC)
    session.add(
        CrowdCondition(
            destination_id=did,
            status="observed",
            level="low",
            basis="rova_contributor_sample",
            confidence="medium",
            as_of=now,
            valid_until=now + timedelta(seconds=90),
        )
    )
    await session.commit()
    r = await client.get(f"/api/v1/destinations/{did}")
    assert r.json()["crowd"]["status"] == "observed"
    age = int(r.headers["cache-control"].split("max-age=")[1].split(",")[0])
    assert 0 < age <= 90


async def test_expired_crowd_gives_no_cache():
    from types import SimpleNamespace

    now = datetime.now(UTC)
    crowd = SimpleNamespace(valid_until=now - timedelta(seconds=1), typical=None)
    d = SimpleNamespace(crowd=crowd, related=[])
    assert detail_cache_control(d, now) == "private, no-cache"
    assert detail_cache_control(SimpleNamespace(crowd=None, related=[]), now) == "private, max-age=300, must-revalidate"


async def test_boundary_is_publicly_cacheable(client, session):
    did = await f.destination(session, "Boundary Beach", *COLA)
    r = await client.get(f"/api/v1/destinations/{did}/boundary")
    assert r.headers["cache-control"] == "public, max-age=3600" and r.headers["etag"].startswith('W/"')


async def test_non_json_and_precompressed_responses_pass_through(client, session):
    """Geofence cells compress themselves (strong ETag kept); non-JSON bodies are never touched."""
    r = await client.get("/api/v1/geofences", params={"cell": "g1:1054:2539"}, headers=GZ)
    assert r.status_code == 200 and r.headers.get("content-encoding") == "gzip"
    assert r.headers["etag"].startswith('W/"')  # set by the route itself, as before
    r = await client.get("/healthz", headers=GZ)
    assert r.headers.get("content-encoding") is None
