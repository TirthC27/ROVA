"""Contract 0.13.0: each Quiet Nearby alternative carries its credited primary photo, the same object the destination
detail returns, so clients no longer read every alternative's detail to find one. Cache-only, no provider call."""

from __future__ import annotations

import json

from sqlalchemy import event as sa_event

from app.core.db import get_engine
from tests import factories as f

COLA = (15.0469, 73.9750)
QN = "/api/v1/quiet-nearby"


async def test_alternatives_carry_the_detail_primary_photo(client, session):
    origin = await f.destination(session, "Origin Beach", *COLA)
    with_photo = await f.destination(session, "Photo Beach", COLA[0] + 0.01, COLA[1], photo=True)
    without = await f.destination(session, "Bare Beach", COLA[0] + 0.02, COLA[1])
    r = await client.get(QN, params={"destination_id": str(origin)})
    assert r.status_code == 200, r.text
    alts = {a["destination_id"]: a for a in r.json()["alternatives"]}
    detail = (await client.get(f"/api/v1/destinations/{with_photo}")).json()
    assert alts[str(with_photo)]["primary_photo"] == detail["primary_photo"]
    assert alts[str(with_photo)]["primary_photo"]["attribution"]["license_name"] == "CC BY-SA 4.0"
    assert alts[str(with_photo)]["primary_photo_url"] == "https://example.test/photo.jpg"  # unchanged for old clients
    assert alts[str(without)]["primary_photo"] is None and alts[str(without)]["primary_photo_url"] is None


async def test_photo_enrichment_costs_two_queries_regardless_of_alternative_count(client, session):
    origin = await f.destination(session, "Q Origin", *COLA)
    for i in range(12):
        await f.destination(session, f"Q Alt {i}", COLA[0] + 0.001 * (i + 1), COLA[1], photo=True)
    seen: list[str] = []

    def rec(conn, cursor, statement, *args):  # noqa: ANN001, ANN002
        seen.append(statement)

    await client.get(QN, params={"destination_id": str(origin), "limit": 3})  # warm the reference cache
    sa_event.listen(get_engine().sync_engine, "before_cursor_execute", rec)
    try:
        small = await client.get(QN, params={"destination_id": str(origin), "limit": 3})
        n_small = sum("destination_photos" in q for q in seen)
        seen.clear()
        big = await client.get(QN, params={"destination_id": str(origin), "limit": 12})
        n_big = sum("destination_photos" in q for q in seen)
    finally:
        sa_event.remove(get_engine().sync_engine, "before_cursor_execute", rec)
    assert n_small == n_big == 1
    assert all(a["primary_photo"] for a in big.json()["alternatives"])
    per_alt = (len(big.content) - len(small.content)) / 9
    assert per_alt < 2_000, per_alt  # payload growth per alternative with a photo (bytes, uncompressed)
    json.loads(big.content)
