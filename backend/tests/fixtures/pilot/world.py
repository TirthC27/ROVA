"""Synthetic OpenStreetMap world of the ten-destination pilot: invented venues placed in the four launch clusters.

`world(1)` is the first catalogue import, `world(2)` the later refresh. The box boundaries of country and states are
synthetic too. `PILOT-0x` keys match the rows of the CSV files next to this module."""

from __future__ import annotations

from app.domains.discovery.venues.config import Country, Extract, Region, Registry
from tests.osm_builder import Osm

REGISTRY = Registry(
    extracts={"test": Extract("test", "https://example.test/test.osm.pbf", None, ["IN"])},
    countries={
        "IN": Country(
            code="IN",
            name="India",
            extract="test",
            timezone="Asia/Kolkata",
            timezone_by_region={},
            languages=["hi"],
            region_levels=[4],
            district_levels=[5],
            locality_levels=[8],
            refresh_days=7,
        )
    },
    regions={"goa": Region("goa", "IN", "test", "Goa")},
)

# import_key -> OSM object of the seven pilot destinations already in the catalogue.
EXISTING = {
    "PILOT-01": ("way", 11),
    "PILOT-02": ("node", 201),
    "PILOT-04": ("way", 12),
    "PILOT-05": ("node", 202),
    "PILOT-06": ("way", 13),
    "PILOT-07": ("node", 203),
    "PILOT-09": ("way", 14),
}
NEW = ("PILOT-03", "PILOT-08", "PILOT-10")  # created by the import; the editorial reference is the import key
BYSTANDER = ("node", 204)  # in the catalogue, not part of the pilot
ADDED_BY_REFRESH = ("node", 205)


def world(v: int) -> Osm:
    o = Osm()
    o.ring(9000, [(72.0, 12.0), (79.0, 12.0), (79.0, 20.0), (72.0, 20.0)])
    o.relation(
        1000,
        [("way", 9000, "outer")],
        type="boundary",
        boundary="administrative",
        admin_level="2",
        name="Synthetic Country",
        **{"ISO3166-1": "IN"},
    )
    for wid, rid, name, code, ring in (
        (9001, 1001, "Maharashtra", "IN-MH", [(72.5, 18.5), (73.5, 18.5), (73.5, 19.5), (72.5, 19.5)]),
        (9002, 1002, "Karnataka", "IN-KA", [(77.0, 12.5), (78.0, 12.5), (78.0, 13.5), (77.0, 13.5)]),
    ):
        o.ring(wid, ring)
        o.relation(
            rid,
            [("way", wid, "outer")],
            type="boundary",
            boundary="administrative",
            admin_level="4",
            name=name,
            **{"ISO3166-2": code},
        )

    second = v == 2
    # South Mumbai.
    o.box(
        11,
        72.824,
        18.923,
        0.0004,
        version=v,
        leisure="park",
        name="Synthetic Harbour Promenade Renamed" if second else "Synthetic Harbour Promenade",
    )
    o.node(
        201,
        72.832,
        18.929,
        version=v,
        tourism="museum",
        name="Synthetic Clocktower Museum",
        opening_hours="Mo-Su 11:00-18:00" if second else "Mo-Su 10:00-17:00",
    )
    # Bandra-Juhu.
    o.box(12, 72.825, 19.098, 0.0008, natural="beach", name="Synthetic Sunset Beach")
    o.node(
        202,
        72.820,
        19.045,
        amenity="place_of_worship",
        religion="hindu",
        wikidata="Q999000001",
        name="Synthetic Seaside Temple",
    )
    # Central Bengaluru.
    o.box(
        13,
        77.592,
        12.976,
        0.0008,
        version=v,
        leisure="garden",
        name="Synthetic Central Garden",
        website=f"https://example.test/garden/{v}",
        opening_hours="Mo-Su 07:00-19:00" if second else "Mo-Su 06:00-18:00",
    )
    o.node(
        203,
        77.596,
        12.972,
        version=v,
        tourism="museum",
        name="Synthetic Science Gallery Renamed" if second else "Synthetic Science Gallery",
    )
    # Lalbagh-Basavanagudi-Jayanagar.
    extra = {"opening_hours": "Mo-Su 05:00-20:00"} if second else {}
    o.box(14, 77.585, 12.950, 0.001, version=v, leisure="park", name="Synthetic Botanic Park", **extra)
    # Outside the pilot.
    o.node(204, 77.700, 13.200, tourism="viewpoint", name="Synthetic Bystander Lookout")
    if second:
        o.node(205, 72.810, 18.960, tourism="viewpoint", name="Synthetic New Viewpoint")
    return o
