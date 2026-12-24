"""Strict OSM opening_hours subset parser. The OSM venue pipeline itself is tested in test_venue_*.py."""

from __future__ import annotations

import pytest

from app.domains.discovery import osm_ingestion as osm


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
