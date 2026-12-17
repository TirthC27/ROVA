"""Build + register real offline map packages for a region and its districts.

    PMTILES_BIN=/path/to/pmtiles uv run python scripts/build_region_maps.py --region goa --build-date 20261216

Requires the region boundaries to be imported (scripts/region_data.py import, or the demo seed). Files are written
under ROVA_LOCAL_STORAGE_DIR (upload the same keys to S3/R2 when ROVA_STORAGE_BACKEND=s3).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.maps import osm_regions, packaging  # noqa: E402


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="goa", choices=sorted(osm_regions.REGIONS))
    ap.add_argument("--build-date", required=True, help="Protomaps daily build, YYYYMMDD")
    ap.add_argument("--version", type=int, default=1)
    a = ap.parse_args()
    out = {}
    try:
        async with get_sessionmaker()() as s:
            for spec in osm_regions.REGIONS[a.region]:
                out[spec.slug] = await packaging.build_and_register(s, spec.slug, a.build_date, a.version)
                await s.commit()
    finally:
        await dispose_engine()
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
