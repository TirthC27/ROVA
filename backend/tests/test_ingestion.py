"""Ingestion adapter tests. Payloads below are TEST-ONLY, shaped like the real WDQS/Commons responses.
The `live` test hits the real public APIs and is run explicitly (`pytest -m live`)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.domains.discovery import ingestion
from tests import factories as f

SPARQL = {
    "results": {
        "bindings": [
            {
                "item": {"value": "http://www.wikidata.org/entity/Q900001"},
                "itemLabel": {"value": "TEST Beach One"},
                "itemDescription": {"value": "TEST description"},
                "coord": {"value": "Point(73.975 15.0469)"},
                "class": {"value": "http://www.wikidata.org/entity/Q40080"},
                "cc": {"value": "IN"},
                "image": {"value": "http://commons.wikimedia.org/wiki/Special:FilePath/TEST%20Beach.jpg"},
            },
            {
                "item": {"value": "http://www.wikidata.org/entity/Q900001"},
                "itemLabel": {"value": "TEST Beach One"},
                "coord": {"value": "Point(73.975 15.0469)"},
                "class": {"value": "http://www.wikidata.org/entity/Q23442"},
                "cc": {"value": "IN"},
            },
            {
                "item": {"value": "http://www.wikidata.org/entity/Q900002"},
                "itemLabel": {"value": "Q900002"},
                "coord": {"value": "Point(74 15)"},
                "class": {"value": "http://www.wikidata.org/entity/Q40080"},
                "cc": {"value": "IN"},
            },
            {
                "item": {"value": "http://www.wikidata.org/entity/Q900003"},
                "itemLabel": {"value": "TEST Fort"},
                "coord": {"value": "Point(74.01 15.01)"},
                "class": {"value": "http://www.wikidata.org/entity/Q1785071"},
                "cc": {"value": "IN"},
                "image": {"value": "http://commons.wikimedia.org/wiki/Special:FilePath/TEST%20NonFree.jpg"},
            },
        ]
    }
}

COMMONS = {
    "query": {
        "pages": {
            "1": {
                "title": "File:TEST Beach.jpg",
                "imageinfo": [
                    {
                        "url": "https://upload.wikimedia.org/TEST_Beach.jpg",
                        "thumburl": "https://upload.wikimedia.org/thumb.jpg",
                        "width": 4000,
                        "height": 3000,
                        "descriptionurl": "https://commons.wikimedia.org/wiki/File:TEST_Beach.jpg",
                        "extmetadata": {
                            "LicenseShortName": {"value": "CC BY-SA 4.0"},
                            "Artist": {"value": "<a href='x'>TEST Author</a>"},
                            "LicenseUrl": {"value": "https://creativecommons.org/licenses/by-sa/4.0"},
                        },
                    }
                ],
            },
            "2": {
                "title": "File:TEST NonFree.jpg",
                "imageinfo": [
                    {
                        "url": "https://upload.wikimedia.org/nf.jpg",
                        "extmetadata": {"LicenseShortName": {"value": "Fair use"}, "Artist": {"value": "Someone"}},
                    }
                ],
            },
        }
    }
}


def test_parse_sparql_dedupes_and_skips_unlabelled():
    items = ingestion.parse_sparql(SPARQL)
    assert [(i.qid, i.category) for i in items] == [("Q900001", "beach"), ("Q900003", "fort")]
    assert items[0].lat == 15.0469 and items[0].lon == 73.975 and items[0].image == "TEST_Beach.jpg"


def test_parse_commons_accepts_only_free_licences_with_author():
    photos = ingestion.parse_commons(COMMONS)
    assert list(photos) == ["TEST_Beach.jpg"]
    p = photos["TEST_Beach.jpg"]
    assert p["author"] == "TEST Author" and p["license_name"] == "CC BY-SA 4.0"
    assert p["attribution_text"] == "TEST Author / CC BY-SA 4.0 / Wikimedia Commons"


async def test_ingest_upserts_with_provenance(client, session):
    def handler(req: httpx.Request) -> httpx.Response:
        if "sparql" in str(req.url):
            return httpx.Response(200, json=SPARQL)
        assert "File:TEST Beach.jpg" in req.url.params["titles"]
        return httpx.Response(200, json=COMMONS)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        stats = await ingestion.ingest_bbox(session, (73.9, 14.9, 74.1, 15.1), c)
        await session.commit()
        assert stats == {"items": 2, "photos": 1, "outside_boundary": 0, "no_country": 0}
        again = await ingestion.ingest_bbox(session, (73.9, 14.9, 74.1, 15.1), c)  # idempotent
        await session.commit()
        assert again == stats
    rows = await f.raw(
        session,
        "select d.name, d.source_ref, s.key, d.timezone from destinations d "
        "join data_sources s on s.id = d.source_id order by d.name",
    )
    assert rows == [
        ("TEST Beach One", "Q900001", "wikidata", "Asia/Kolkata"),
        ("TEST Fort", "Q900003", "wikidata", "Asia/Kolkata"),
    ]
    r = await client.get("/api/v1/destinations", params={"lat": 15.0469, "lon": 73.975, "radius_m": 5000})
    first = r.json()["items"][0]
    assert first["primary_photo"]["attribution"]["license_name"] == "CC BY-SA 4.0"
    det = (await client.get(f"/api/v1/destinations/{first['id']}")).json()
    assert det["provenance"]["source_url"] == "https://www.wikidata.org/wiki/Q900001"
    assert det["description_attribution"]["license_name"] == "CC0 1.0"


async def test_ingestion_bbox_cap(session):
    from app.core.errors import ApiError

    with pytest.raises(ApiError):
        await ingestion.ingest_bbox(session, (73.0, 14.0, 75.0, 16.0))


@pytest.mark.live
async def test_live_wikidata_small_bbox(session):
    """Real WDQS + Commons call for a ~0.1 deg^2 box around South Goa. Writes only to the test DB."""
    stats = await ingestion.ingest_bbox(session, (73.90, 14.95, 74.10, 15.10))
    await session.commit()
    rows = await f.raw(session, "select category, count(*) from destinations group by category order by 2 desc")
    print(json.dumps({"stats": stats, "by_category": rows}))
    assert stats["items"] > 0
