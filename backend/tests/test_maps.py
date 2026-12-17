from __future__ import annotations

import hashlib
import os
import uuid
from datetime import UTC, datetime, timedelta

from tests import factories as f
from tests.conftest import STORAGE, sign_in

BOUNDARY = {"type": "Polygon", "coordinates": [[[73.9, 14.9], [74.2, 14.9], [74.2, 15.4], [73.9, 15.4], [73.9, 14.9]]]}


async def _admin(client, session):
    a = await sign_in(client, "admin-maps")
    await f.make_role(session, a["user"]["id"])
    return a


async def _package(client, session, kind="basemap_2d", publish=True):
    admin = await _admin(client, session)
    h = admin["headers"]
    await client.post(
        "/api/v1/internal/admin/data-sources",
        headers=h,
        json={
            "key": "test-osm",
            "name": "TEST OSM extract",
            "kind": "maps",
            "license_name": "ODbL-1.0",
            "license_url": "https://opendatacommons.org/licenses/odbl/",
            "attribution_text": "© OpenStreetMap contributors",
        },
    )
    r = await client.post(
        "/api/v1/internal/admin/maps/regions",
        headers=h,
        json={
            "slug": "test-south-goa",
            "name": "TEST South Goa",
            "kind": "district",
            "country_code": "IN",
            "bounds": [73.9, 14.9, 74.2, 15.4],
            "boundary_geojson": BOUNDARY,
            "boundary_quality": "osm",
            "boundary_source_key": "test-osm",
        },
    )
    assert r.status_code == 200, r.text
    region_id = r.json()["id"]
    payload = os.urandom(200_000)  # TEST bytes standing in for a PMTiles archive
    key = f"test/{uuid.uuid4()}.pmtiles"
    (STORAGE / key).parent.mkdir(parents=True, exist_ok=True)
    (STORAGE / key).write_bytes(payload)
    r = await client.post(
        "/api/v1/internal/admin/maps/packages",
        headers=h,
        json={
            "region_id": region_id,
            "kind": kind,
            "version": 1,
            "tile_type": "mvt" if kind == "basemap_2d" else "webp",
            "tile_encoding": None if kind == "basemap_2d" else "terrarium",
            "min_zoom": 0,
            "max_zoom": 14,
            "data_source_key": "test-osm",
            "assets": [{"role": "tiles", "storage_key": key, "content_type": "application/vnd.pmtiles"}],
        },
    )
    assert r.status_code == 200, r.text
    if publish:
        assert (
            await client.post(f"/api/v1/internal/admin/maps/packages/{r.json()['id']}/publish", headers=h)
        ).status_code == 200
    return region_id, payload


async def test_region_search_and_boundary(client, session):
    region_id, _ = await _package(client, session)
    r = (await client.get("/api/v1/maps/regions", params={"q": "south goa"})).json()
    assert [x["id"] for x in r["items"]] == [region_id]
    assert r["items"][0]["packages"][0]["size_bytes"] == 200_000
    d = (await client.get(f"/api/v1/maps/regions/{region_id}")).json()
    assert d["boundary"]["type"] == "MultiPolygon" and d["boundary_attribution"] == "© OpenStreetMap contributors"
    assert d["bounds"] == {"min_lon": 73.9, "min_lat": 14.9, "max_lon": 74.2, "max_lat": 15.4}
    assert (await client.get("/api/v1/maps/regions", params={"bbox": "70,10,71,11"})).json()["items"] == []


async def test_manifest_checksum_and_resumable_download(client, session):
    region_id, payload = await _package(client, session)
    u = await sign_in(client, "maps-user")
    assert (await client.get(f"/api/v1/maps/regions/{region_id}/manifest")).status_code == 401
    m = (await client.get(f"/api/v1/maps/regions/{region_id}/manifest", headers=u["headers"])).json()
    assert m["format"] == "pmtiles" and m["entitlement"] == "free"
    assert m["offline_policy"] == {
        "works_offline": True,
        "requires_network": False,
        "entitlement_check": "none",
        "offline_routing": False,
    }
    asset = m["assets"][0]
    assert asset["sha256"] == hashlib.sha256(payload).hexdigest() and asset["size_bytes"] == len(payload)
    path = asset["url"].removeprefix("http://test")
    first = await client.get(path, headers={"Range": "bytes=0-99999"})
    assert first.status_code == 206 and len(first.content) == 100_000
    rest = await client.get(path, headers={"Range": "bytes=100000-"})
    assert rest.status_code == 206
    assert hashlib.sha256(first.content + rest.content).hexdigest() == asset["sha256"]
    tampered = path[:-3] + ("aaa" if not path.endswith("aaa") else "bbb")
    assert (await client.get(tampered)).status_code == 403


async def test_download_token_expiry_and_traversal(client, session):
    from app.core import storage
    from app.core.errors import ApiError

    token, _ = storage.local_token("test/x.pmtiles", -10)
    r = await client.get(f"/api/v1/maps/files/{token}")
    assert r.status_code == 403 and r.json()["code"] == "download_link_expired"
    for bad in ("../etc/passwd", "a/../../b", "/abs"):
        try:
            storage.validate_key(bad)
            raise AssertionError(bad)
        except ApiError:
            pass


async def test_terrain_is_plus_only(client, session):
    from app.core.db import utcnow
    from app.domains.billing.models import Entitlement

    region_id, _ = await _package(client, session, kind="terrain_3d")
    u = await sign_in(client, "terrain")
    r = await client.get("/api/v1/maps/terrain/manifest", params={"region_id": region_id}, headers=u["headers"])
    assert r.status_code == 403 and r.json()["code"] == "plus_required"
    session.add(
        Entitlement(
            user_id=uuid.UUID(u["user"]["id"]),
            source="admin_grant",
            status="active",
            is_paid=False,
            starts_at=utcnow() - timedelta(minutes=1),
            ends_at=utcnow() + timedelta(days=1),
        )
    )
    await session.commit()
    r = (
        await client.get("/api/v1/maps/terrain/manifest", params={"region_id": region_id}, headers=u["headers"])
    ).json()
    assert r["availability"] == "available" and r["manifest"]["tile_encoding"] == "terrarium"
    assert r["manifest"]["offline_policy"]["entitlement_check"] == "offline_entitlement_proof"


async def test_unpublished_package_not_listed(client, session):
    region_id, _ = await _package(client, session, publish=False)
    assert (await client.get("/api/v1/maps/regions", params={"q": "south goa"})).json()["items"] == []
    u = await sign_in(client, "unpub")
    r = await client.get(f"/api/v1/maps/regions/{region_id}/manifest", headers=u["headers"])
    assert r.status_code == 404 and r.json()["code"] == "package_not_available"


def test_s3_presign_matches_aws_reference_vector():
    """AWS SigV4 documentation example (examplebucket/test.txt, 2013-05-24, 86400 s)."""
    from app.core.storage import s3_presign

    url = s3_presign(
        "test.txt",
        86400,
        now=datetime(2013, 5, 24, tzinfo=UTC),
        access_key="AKIAIOSFODNN7EXAMPLE",
        secret_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        region="us-east-1",
        endpoint="https://examplebucket.s3.amazonaws.com",
        bucket="examplebucket",
    )
    assert url.endswith("X-Amz-Signature=aeeed9bbccd4d02ee5c0109b86d86835f995330da4c265957d157751f604d404")
