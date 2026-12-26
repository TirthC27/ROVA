"""Load the Sprint 3 geofencing fixtures (standard library only).

Python tests:
    from tests.fixtures.geofencing.loader import load
    doc = load("venue_geometry.json")

Kotlin tests read the identical copies from the test resources directory
android/core/location/src/test/resources/geofencing/ (checked byte for byte by check_fixtures.py --mirror).
"""

from __future__ import annotations

import json
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent

FILES = ("venue_geometry.json", "presence_heartbeat.json", "regional_switching.json", "workload.json")


def load(name: str) -> dict:
    if name not in FILES:
        raise ValueError(f"unknown fixture {name!r}; expected one of {FILES}")
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))
