"""OpenStreetMap secondary source: parser, de-duplication/merge rules and (if pyosmium is installed) the
two-pass extractor on a tiny TEST-ONLY .osm file."""

from __future__ import annotations

import textwrap

import pytest

from app.domains.discovery import osm_ingestion as osm
from tests import factories as f

BOUNDARY = "MULTIPOLYGON(((73.9 14.9, 74.2 14.9, 74.2 15.4, 73.9 15.4, 73.9 14.9)))"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("24/7", 7),
        ("Mo-Su 09:00-17:30", 7),
        ("Tu-Su 09:30-17:30", 6),
        ("Sa-Th 09:00-17:00; Fr off", 6),
        ("08:30-18:30", 7),
        ("Mo-Fr 09:00-13:00,14:00-17:00", 10),
    ],
)
def test_opening_hours_supported(value, expected):
    out = osm.parse_opening_hours(value)
    assert out is not None and len(out) == expected


@pytest.mark.parametrize(
    "value", ["sunrise-sunset", "Mo-Fr 09:00-17:00; PH off", "Jan-Mar Mo 10:00-12:00", "open", "Mo 10:00-10:00", ""]
)
def test_opening_hours_rejected(value):
    assert osm.parse_opening_hours(value) is None


def test_category_mapping_requires_name():
    assert osm.category_for({"natural": "beach", "name": "X"}) == "beach"
    assert osm.category_for({"historic": "castle", "name": "X"}) == "fort"
    assert osm.category_for({"natural": "beach"}) is None
    assert osm.category_for({"amenity": "restaurant", "name": "X"}) is None


async def test_ingest_dedupes_merges_and_filters(session):
    from app.core.models import DataSource
    from app.domains.discovery.ingestion import SOURCES

    pid = await f.place(session, "Region", 15.2, 74.05, BOUNDARY)
    session.add(DataSource(key="wikidata", **SOURCES["wikidata"]))
    await session.commit()
    wd = await f.raw(session, "select id from data_sources where key='wikidata'")
    await f.raw(
        session,
        """insert into destinations (id, name, category, location, country_code, source_id,
                source_ref) values (gen_random_uuid(), 'Fort Test', 'fort', 'SRID=4326;POINT(74.0 15.0)', 'IN', :src,
                'Q1'), (gen_random_uuid(), 'Sunset Beach', 'beach', 'SRID=4326;POINT(74.1 15.1)', 'IN', :src, 'Q2')""",
        src=wd[0][0],
    )
    await session.commit()
    feats = [
        osm.OsmFeature(
            "way", 1, "Fort Test", "fort", 15.0001, 74.0001, {"wikidata": "Q1", "opening_hours": "Mo-Su 09:00-17:00"}
        ),  # merge + hours
        osm.OsmFeature("node", 2, "Sunset Beach North", "beach", 15.1005, 74.1005, {}),  # duplicate (name+300 m)
        osm.OsmFeature("node", 3, "Hidden Cove", "beach", 15.2, 74.15, {}),  # new
        osm.OsmFeature("node", 4, "Far Away", "beach", 16.5, 74.0, {}),  # outside region
        osm.OsmFeature("node", 5, "Museum X", "museum", 15.25, 74.0, {"opening_hours": "Tu-Su 10:00-17:00"}),
    ]
    stats = await osm.ingest_features(session, feats, pid)
    await session.commit()
    assert stats == {
        "features": 5,
        "inserted": 2,
        "updated": 0,
        "merged_wikidata": 1,
        "hours_added": 2,
        "duplicate_nearby": 1,
        "outside_boundary": 1,
    }
    rows = await f.raw(
        session,
        """select d.name, s.key, d.source_url, hs.key from destinations d
        join data_sources s on s.id=d.source_id left join data_sources hs on hs.id=d.hours_source_id order by d.name""",
    )
    assert rows == [
        ("Fort Test", "wikidata", None, "osm-destinations"),
        ("Hidden Cove", "osm-destinations", "https://www.openstreetmap.org/node/3", None),
        ("Museum X", "osm-destinations", "https://www.openstreetmap.org/node/5", "osm-destinations"),
        ("Sunset Beach", "wikidata", None, None),
    ]
    again = await osm.ingest_features(session, feats, pid)  # idempotent re-run
    assert again["inserted"] == 0 and again["updated"] == 2


def test_two_pass_extractor_on_tiny_file(tmp_path):
    pytest.importorskip("osmium")
    p = tmp_path / "t.osm"
    p.write_text(
        textwrap.dedent("""\
        <?xml version='1.0' encoding='UTF-8'?>
        <osm version="0.6" generator="TEST">
          <node id="1" lat="15.0" lon="74.0" version="1"><tag k="natural" v="peak"/><tag k="name" v="TEST Peak"/></node>
          <node id="2" lat="15.1" lon="74.1" version="1"/>
          <node id="3" lat="15.1" lon="74.2" version="1"/>
          <node id="4" lat="20.0" lon="80.0" version="1"><tag k="natural" v="beach"/><tag k="name" v="Outside"/></node>
          <node id="5" lat="15.0" lon="74.0" version="1"><tag k="amenity" v="cafe"/><tag k="name" v="Cafe"/></node>
          <way id="10" version="1"><nd ref="2"/><nd ref="3"/>
            <tag k="natural" v="beach"/><tag k="name" v="TEST Beach"/></way>
        </osm>""")
    )
    msgs: list[str] = []
    feats = osm.extract_features(str(p), (73.9, 14.9, 74.3, 15.4), progress=msgs.append)
    got = sorted((x.ref, x.category, round(x.lat, 3), round(x.lon, 3)) for x in feats)
    assert got == [("node/1", "mountain_peak", 15.0, 74.0), ("way/10", "beach", 15.1, 74.15)]
    assert len(msgs) == 3 and msgs[0].startswith("pass 1")
