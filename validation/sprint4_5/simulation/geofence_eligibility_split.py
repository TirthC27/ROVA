"""Splits the gap between flagged and served eligible venues (Sprint 4.5 DEF-07). Read-only.

    ROVA_DATABASE_URL=postgresql+asyncpg://rova@127.0.0.1:55432/rova_s45 \
      PYTHONPATH=backend backend/.venv/bin/python validation/sprint4_5/simulation/geofence_eligibility_split.py \
      --out <run>/geofence_eligibility_split.json

Steps, each a subset of the one above it:
  flagged      active, crowd_contribution_eligible, mapped boundary, confidence high or medium (the catalogue
               test's `eligible_by_flags`)
  valid        flagged and a valid boundary geometry (`ST_IsValid`; part of the served predicate)
  served       valid and the greatest centroid-to-vertex distance plus 50 m at most the presence radius cap
               (`presence_max_monitor_radius_m`, 2,500 m). This is the served count.
The served predicate also applies the disabled-category and disabled-venue lists. Both are empty by default, so the
script reports how many venues those lists would remove and fails loudly if they are not empty.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.domains.discovery import geofences

FLAGGED = """
    d.status = 'active' AND d.crowd_contribution_eligible AND d.boundary_type = 'mapped'
    AND d.boundary_confidence IN ('high', 'medium')
"""


async def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()
    s = get_settings()
    if s.presence_disabled_categories or s.presence_disabled_venue_ids or s.presence_associated_enabled:
        raise SystemExit("settings differ from the defaults this report describes; stop")
    params = geofences._eligibility_params()
    async with get_sessionmaker()() as session:
        row = (
            await session.execute(
                text(
                    f"""
                    SELECT
                      count(*) AS flagged,
                      count(*) FILTER (WHERE ST_IsValid(d.boundary::geometry)) AS valid,
                      count(*) FILTER (WHERE NOT ST_IsValid(d.boundary::geometry)) AS invalid_boundary,
                      count(*) FILTER (WHERE ST_IsValid(d.boundary::geometry) AND {geofences._RADIUS_M}
                                       <= :max_radius) AS served,
                      count(*) FILTER (WHERE ST_IsValid(d.boundary::geometry) AND {geofences._RADIUS_M}
                                       > :max_radius) AS radius_excluded_valid,
                      count(*) FILTER (WHERE boundary_confidence = 'high') AS flagged_high,
                      count(*) FILTER (WHERE boundary_confidence = 'medium') AS flagged_medium
                    FROM destinations d
                    WHERE {FLAGGED}
                    """
                ).bindparams(max_radius=params["max_radius"])
            )
        ).one()
        result = {
            "schema": "rova-sprint4-5-geofence-eligibility-split/1",
            "max_radius_m": params["max_radius"],
            "flagged": row.flagged,
            "flagged_high": row.flagged_high,
            "flagged_medium": row.flagged_medium,
            "invalid_boundary_geometry": row.invalid_boundary,
            "valid_boundary_geometry": row.valid,
            "radius_excluded_among_valid": row.radius_excluded_valid,
            "served": row.served,
            "gap_flagged_minus_served": row.flagged - row.served,
        }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
