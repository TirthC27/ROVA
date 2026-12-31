"""GET /geofences: eligibility, coarse cells, geometry safety, monitoring circles and caching (real PostGIS)."""

from __future__ import annotations

import json
import math
import uuid

from app.core.config import get_settings
from app.domains.discovery import geofences
from tests import factories as f

URL = "/api/v1/geofences"
# Inside cell g1:1055:2537 (lat 15.5..15.6, lon 73.7..73.8).
LAT, LON = 15.5550, 73.7500
CELL = "g1:1055:2537"


def square(lat: float, lon: float, half: float = 0.001) -> str:
    w, e, s, n = lon - half, lon + half, lat - half, lat + half
    return f"(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"


async def venue(
    session,
    name: str = "Venue",
    lat: float = LAT,
    lon: float = LON,
    *,
    polygons: str | None = None,
    boundary_type: str = "mapped",
    confidence: str = "high",
    category: str = "beach",
    eligible: bool = True,
    status: str = "active",
) -> uuid.UUID:
    """A destination with a boundary. `polygons` is MULTIPOLYGON body text; default: a ~220 m square."""
    d = await f.destination(session, name, lat, lon, category)
    boundary = None
    if boundary_type != "none":
        boundary = f"SRID=4326;MULTIPOLYGON({polygons or square(lat, lon)})"
    await f.raw(
        session,
        "update destinations set boundary = ST_GeogFromText(:b), boundary_type = :t, boundary_confidence = :c, "
        "crowd_contribution_eligible = :e, status = :st where id = :id",
        b=boundary,
        t=boundary_type,
        c=None if boundary_type == "none" else confidence,
        e=eligible,
        st=status,
        id=d,
    )
    await session.commit()
    return d


async def cell(client, cell_id: str = CELL) -> dict:
    r = await client.get(URL, params={"cell": cell_id})
    assert r.status_code == 200, r.text
    return r.json()


def ids(body: dict) -> set[str]:
    return {v["venue_id"] for v in body["venues"]}


async def test_cell_delivers_minimized_eligible_venues_only(client, session, monkeypatch):
    mapped = await venue(session, "Mapped")
    medium = await venue(session, "Medium", confidence="medium")
    associated = await venue(session, "Associated", boundary_type="associated", confidence="medium")
    await venue(session, "Associated low", boundary_type="associated", confidence="low")
    await venue(session, "Mapped low", confidence="low")
    await venue(session, "Point only", boundary_type="none")
    await venue(session, "Sensitive or accommodation", eligible=False)
    await venue(session, "Inactive", status="inactive")
    await venue(session, "Oversized", polygons=square(LAT, LON, 0.03))
    await venue(
        session, "Self intersecting", polygons="((73.75 15.55,73.76 15.56,73.76 15.55,73.75 15.56,73.75 15.55))"
    )
    await venue(session, "Other cell", lat=15.65)

    body = await cell(client)
    assert ids(body) == {str(mapped), str(medium)} and body["truncated"] is False and body["cell"] == CELL
    v = next(v for v in body["venues"] if v["venue_id"] == str(mapped))
    assert set(v) == {
        "venue_id",
        "category",
        "location",
        "geometry",
        "boundary_type",
        "boundary_confidence",
        "boundary_version",
        "contribution_eligible",
        "monitoring",
    }
    assert v["contribution_eligible"] is True and v["geometry"]["type"] == "MultiPolygon"
    assert len(v["boundary_version"]) == 16
    assert body["policy"] == {
        "min_dwell_seconds": 240,
        "heartbeat_interval_seconds": 1800,
        "fresh_window_seconds": 1800,
        "expiry_grace_seconds": 900,
        "queue_expiry_seconds": 1800,
        "observation_bucket_seconds": 300,
        "max_accuracy_m": 50,
    }
    assert body["attributions"][0]["source_name"] == "OpenStreetMap"
    assert body["attributions"][0]["license_name"] == "ODbL 1.0"

    s = get_settings()
    monkeypatch.setattr(s, "presence_associated_enabled", True)
    assert ids(await cell(client)) == {str(mapped), str(medium), str(associated)}
    monkeypatch.setattr(s, "presence_disabled_venue_ids", [mapped])
    assert ids(await cell(client)) == {str(medium), str(associated)}
    monkeypatch.setattr(s, "presence_disabled_categories", ["beach"])
    assert ids(await cell(client)) == set()


async def test_geometry_keeps_holes_and_parts_and_simplification_never_expands(client, session):
    holed = (
        f"(({LON - 0.002} {LAT - 0.002},{LON + 0.002} {LAT - 0.002},{LON + 0.002} {LAT + 0.002},"
        f"{LON - 0.002} {LAT + 0.002},{LON - 0.002} {LAT - 0.002}),"
        f"({LON - 0.001} {LAT - 0.001},{LON - 0.001} {LAT + 0.001},{LON + 0.001} {LAT + 0.001},"
        f"{LON + 0.001} {LAT - 0.001},{LON - 0.001} {LAT - 0.001}))"
    )
    multi = await venue(session, "Holed multi", polygons=f"{holed},{square(LAT + 0.01, LON)}")
    # A six-lobed 400-vertex outline: simplification by ~5 m chords across the concave parts, outside the shape.
    pts = []
    for i in range(400):
        a = 2 * math.pi * i / 400
        r = 0.003 * (1 + 0.1 * math.cos(6 * a))
        pts.append(f"{LON + r * math.cos(a):.7f} {LAT + r * math.sin(a):.7f}")
    wavy = await venue(session, "Wavy", polygons=f"(({','.join([*pts, pts[0]])}))")

    venues = {v["venue_id"]: v for v in (await cell(client))["venues"]}
    parts = venues[str(multi)]["geometry"]["coordinates"]
    assert sorted(len(p) for p in parts) == [1, 2]  # two parts, one with its hole

    simplified = venues[str(wavy)]["geometry"]
    assert sum(len(ring) for part in simplified["coordinates"] for ring in part) < 401
    [(covered,)] = await f.raw(
        session,
        # 2e-6 degrees (~0.2 m) allows the 6-decimal GeoJSON rounding; bare simplification overshoots by metres.
        "select ST_Covers(ST_Buffer(boundary::geometry, 0.000002), ST_SetSRID(ST_GeomFromGeoJSON(:g), 4326)) "
        "from destinations where id = :id",
        g=json.dumps(simplified),
        id=wavy,
    )
    assert covered


async def test_monitoring_circle_covers_every_vertex_away_from_the_equator(client, session):
    # At 60 N a degree of longitude is half a degree of latitude: planar "farthest vertex" would be wrong.
    lat, lon = 60.05, 10.05
    polygon = f"(({lon} {lat},{lon + 0.012} {lat},{lon + 0.012} {lat + 0.001},{lon} {lat + 0.008},{lon} {lat}))"
    d = await venue(session, "North", lat + 0.001, lon + 0.001, polygons=polygon)
    tiny = await venue(session, "Tiny", lat, lon + 0.02, polygons=square(lat, lon + 0.02, 0.00005))
    body = await cell(client, "g1:1500:1900")
    venues = {v["venue_id"]: v for v in body["venues"]}
    m = venues[str(d)]["monitoring"]
    [(farthest,)] = await f.raw(
        session,
        "select max(ST_Distance(ST_SetSRID(ST_MakePoint(:x, :y), 4326)::geography, p.geom::geography)) "
        "from destinations d, ST_DumpPoints(d.boundary::geometry) p where d.id = :id",
        x=m["center"]["lon"],
        y=m["center"]["lat"],
        id=d,
    )
    assert farthest + 49 <= m["radius_m"] <= farthest + 52
    assert venues[str(tiny)]["monitoring"]["radius_m"] == 100


async def test_etag_revalidation_and_boundary_version_follow_the_geometry(client, session):
    d = await venue(session)
    r = await client.get(URL, params={"cell": CELL})
    assert r.headers["cache-control"] == "public, max-age=86400"
    etag = r.headers["etag"]
    same = await client.get(URL, params={"cell": CELL}, headers={"If-None-Match": etag})
    assert same.status_code == 304 and same.content == b"" and same.headers["etag"] == etag
    version = r.json()["venues"][0]["boundary_version"]

    await f.raw(
        session,
        "update destinations set boundary = ST_GeogFromText(:b) where id = :id",
        b=f"SRID=4326;MULTIPOLYGON({square(LAT, LON, 0.0011)})",
        id=d,
    )
    await session.commit()
    changed = await client.get(URL, params={"cell": CELL}, headers={"If-None-Match": etag})
    assert changed.status_code == 200 and changed.headers["etag"] != etag
    assert changed.json()["venues"][0]["boundary_version"] != version


async def test_compressed_and_identity_responses_carry_the_same_document(client, session):
    await venue(session, "A")
    await venue(session, "B", lat=LAT + 0.01)
    plain = await client.get(URL, params={"cell": CELL}, headers={"Accept-Encoding": "identity"})
    packed = await client.get(URL, params={"cell": CELL}, headers={"Accept-Encoding": "br, gzip"})
    refused = await client.get(URL, params={"cell": CELL}, headers={"Accept-Encoding": "gzip;q=0"})
    assert "content-encoding" not in plain.headers and "content-encoding" not in refused.headers
    assert packed.headers["content-encoding"] == "gzip"
    assert int(packed.headers["content-length"]) < len(plain.content)
    assert packed.content == plain.content and len(plain.json()["venues"]) == 2  # httpx decompresses
    assert packed.headers["etag"] == "W/" + plain.headers["etag"]
    for r in (plain, packed):
        assert r.headers["vary"] == "Accept-Encoding"
        for encoding in ("identity", "gzip"):
            again = await client.get(
                URL, params={"cell": CELL}, headers={"Accept-Encoding": encoding, "If-None-Match": r.headers["etag"]}
            )
            assert again.status_code == 304 and again.content == b""


async def test_cached_cell_is_rebuilt_only_when_its_rows_or_settings_change(client, session, monkeypatch):
    first = await venue(session, "First")
    built = []
    original = geofences.cell_response

    async def counting(db, cell_id):
        built.append(cell_id)
        return await original(db, cell_id)

    monkeypatch.setattr(geofences, "cell_response", counting)
    assert ids(await cell(client)) == ids(await cell(client)) == {str(first)} and len(built) == 1

    second = await venue(session, "Second", lat=LAT + 0.01)
    assert ids(await cell(client)) == {str(first), str(second)} and len(built) == 2
    await f.raw(session, "update destinations set status = 'inactive' where id = :id", id=first)
    await session.commit()
    assert ids(await cell(client)) == {str(second)} and len(built) == 3
    await f.raw(session, "delete from destinations where id = :id", id=second)
    await session.commit()
    assert ids(await cell(client)) == set() and len(built) == 4
    monkeypatch.setattr(get_settings(), "presence_heartbeat_seconds", 3600)
    assert (await cell(client))["policy"]["heartbeat_interval_seconds"] == 3600 and len(built) == 5


async def test_cap_validation_and_rate_limit(client, session, monkeypatch):
    await venue(session, "A")
    await venue(session, "B")
    s = get_settings()
    monkeypatch.setattr(s, "presence_cell_max_venues", 1)
    body = await cell(client)
    assert len(body["venues"]) == 1 and body["truncated"] is True

    for bad in ("g1:1800:0", "g1:0:3600", "1055:2537", "g1:01:2"):
        assert (await client.get(URL, params={"cell": bad})).status_code == 422, bad
    for extreme in ("g1:0:0", "g1:1799:3599"):
        assert (await cell(client, extreme))["venues"] == []

    monkeypatch.setattr(s, "geofence_cell_rate_per_hour", 1)
    r = await client.get(URL, params={"cell": CELL})
    assert r.status_code == 429 and r.headers["retry-after"] == "3600"
