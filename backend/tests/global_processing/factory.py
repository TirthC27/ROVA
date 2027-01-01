"""Synthetic InputRecords. Invented names and places only: never copy catalogue data into the repository."""

from __future__ import annotations

import uuid

from app.domains.discovery.venues.global_processing.records import InputRecord


def make_record(n: int = 1, **overrides) -> InputRecord:
    values = {
        "id": uuid.UUID(int=n),
        "name": f"Synthetic Viewpoint {n}",
        "category": "viewpoint",
        "country_code": "IN",
        "lat": 19.0,
        "lon": 73.0,
        "source_key": "osm-destinations",
        "source_ref": f"node/{n}",
        "osm_type": "node",
        "osm_id": n,
        "osm_refs": (f"node/{n}:primary",),
    }
    return InputRecord(**(values | overrides))
