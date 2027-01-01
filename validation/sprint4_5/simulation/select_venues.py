#!/usr/bin/env python3
"""Sprint 4.5 Stage I: select real catalogue venues for the synthetic profiles, read-only.

The canonical catalogue (`rova`) is opened in a read-only session (PGOPTIONS default_transaction_read_only=on). The
script writes a ranked venue list for simulation/synthetic_traffic.py. Nothing is written to the database.

Popularity proxy (the catalogue holds no visit counts):
  * candidates: active, crowd_contribution_eligible, monitoring radius <= 2500 m, timezone and admin region present,
    and a tourist-type category;
  * Profile A (concentrated): the three admin regions with the most candidates across all countries. Their venues are
    interleaved (round robin, mapped boundaries first) so that the planner's shared pool of 2000 spans all three;
  * Profile B (dispersed): per country, up to 1500 candidates from the country's most candidate-dense regions first,
    mapped boundaries first.

Usage (from the repository root, with PostgreSQL started by backend/scripts/with_local_pg.sh):
  python3 validation/sprint4_5/simulation/select_venues.py --out <run>/evidence/i/ranked_venues.json
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

TOURIST_CATEGORIES = [
    "tourist_attraction",
    "landmark",
    "monument",
    "museum",
    "historic_site",
    "heritage_site",
    "castle",
    "fort",
    "viewpoint",
    "observation_deck",
    "art_gallery",
    "cultural_attraction",
    "religious_site",
    "national_park",
    "natural_attraction",
    "waterfall",
    "beach",
    "lake",
    "archaeological_site",
    "theme_park",
    "zoo",
    "aquarium",
    "garden",
    "island",
    "cave",
    "market",
    "shopping_district",
]
COUNTRIES_14 = ["IN", "US", "GB", "CA", "AU", "AE", "SG", "MY", "PH", "FR", "DE", "NL", "ES", "IT"]
CONCENTRATED_REGIONS = 3
CONCENTRATED_POOL = 2000
PER_COUNTRY = 1500


def sql(categories: list[str]) -> str:
    cats = ", ".join(f"'{c}'" for c in categories)  # fixed vocabulary from TOURIST_CATEGORIES, no user input
    radius = (
        "greatest(100, ceil((SELECT max(ST_Distance(h.c, dp.geom::geography)) FROM "
        "(SELECT ST_Centroid(p.boundary::geometry)::geography AS c, ST_ConvexHull(p.boundary::geometry) AS hull "
        "OFFSET 0) h, ST_DumpPoints(h.hull) dp)) + 50)"
    )  # discovery/geofences.py _RADIUS_M, the served monitoring radius
    return f"""
WITH cand AS (
  SELECT id, ST_Y(location::geometry) AS lat, ST_X(location::geometry) AS lon, country_code AS country,
         timezone, country_code || '/' || admin_region AS region, (boundary_type = 'mapped') AS mapped, boundary
  FROM destinations
  WHERE status = 'active' AND crowd_contribution_eligible AND geofence_radius_m <= 2500
    AND boundary_type = 'mapped' AND boundary_confidence IN ('high', 'medium') AND ST_IsValid(boundary::geometry)
    AND timezone IS NOT NULL AND admin_region IS NOT NULL AND category IN ({cats})
),
region_n AS (SELECT country, region, count(*) AS n FROM cand GROUP BY country, region),
top_regions AS (
  SELECT region, row_number() OVER (ORDER BY n DESC, region) AS rr FROM region_n ORDER BY n DESC, region
  LIMIT {CONCENTRATED_REGIONS}
),
conc AS (
  SELECT c.*, t.rr, row_number() OVER (PARTITION BY t.rr ORDER BY c.mapped DESC, c.id) AS pos
  FROM cand c JOIN top_regions t ON t.region = c.region
),
ctry AS (
  SELECT c.*, row_number() OVER (PARTITION BY c.country ORDER BY rn.n DESC, c.region, c.mapped DESC, c.id) AS ord
  FROM cand c JOIN region_n rn ON rn.country = c.country AND rn.region = c.region
),
pre AS (
  SELECT id, lat, lon, country, timezone, region, mapped, boundary, rr, pos AS ord, 1 AS src FROM conc
  WHERE pos <= {2 * CONCENTRATED_POOL}
  UNION ALL
  SELECT id, lat, lon, country, timezone, region, mapped, boundary, NULL::int, ord, 2 FROM ctry
  WHERE ord <= {2 * PER_COUNTRY}
),
served AS (
  SELECT p.* FROM pre p, LATERAL (SELECT {radius} AS radius_m) r
  WHERE r.radius_m <= 2500
),
conc_final AS (
  SELECT id, lat, lon, country, timezone, region, mapped, rr, row_number() OVER (PARTITION BY rr ORDER BY ord) AS ord, 1 AS src
  FROM served WHERE src = 1
),
ctry_final AS (
  SELECT id, lat, lon, country, timezone, region, mapped, NULL::int AS rr,
         row_number() OVER (PARTITION BY country ORDER BY ord) AS ord, 2 AS src
  FROM served WHERE src = 2
),
picked AS (
  SELECT * FROM conc_final WHERE ord <= {CONCENTRATED_POOL}
  UNION ALL
  SELECT * FROM ctry_final WHERE ord <= {PER_COUNTRY}
),
dedup AS (SELECT DISTINCT ON (id) * FROM picked ORDER BY id, src, ord)
SELECT id, lat, lon, country, timezone, region, mapped, src, ord, rr FROM dedup ORDER BY src, ord, rr, id
"""


def psql_csv(query: str, db: str, port: int) -> list[dict]:
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "HOME", "LANG")}
    env["PGOPTIONS"] = "-c default_transaction_read_only=on"
    cmd = [
        "psql",
        "-h",
        "127.0.0.1",
        "-p",
        str(port),
        "-U",
        "rova",
        "-d",
        db,
        "-X",
        "-v",
        "ON_ERROR_STOP=1",
        "-c",
        f"COPY ({query}) TO STDOUT WITH CSV HEADER",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"psql failed: {res.stderr.strip()[:300]}")
    return list(csv.DictReader(io.StringIO(res.stdout)))


def fingerprint(db: str, port: int) -> str:
    rows = psql_csv("SELECT md5(string_agg(id::text, ',' ORDER BY id)) AS fp FROM destinations", db, port)
    return rows[0]["fp"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="rova", help="canonical database (read-only)")
    ap.add_argument("--port", type=int, default=int(os.environ.get("ROVA_PG_PORT", "55432")))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    rows = psql_csv(sql(TOURIST_CATEGORIES), a.db, a.port)
    venues, seen_regions, per_country = [], {}, Counter()
    for r in rows:
        v = {
            "id": r["id"],
            "lat": round(float(r["lat"]), 6),
            "lon": round(float(r["lon"]), 6),
            "country": r["country"],
            "timezone": r["timezone"],
            "region": r["region"],
            "boundary_type": "mapped" if r["mapped"] in ("t", "true") else "associated",
            "selection": "concentrated" if r["src"] == "1" else "country",
        }
        venues.append(v)
        per_country[v["country"]] += 1
        seen_regions[v["region"]] = seen_regions.get(v["region"], 0) + 1
    missing = [c for c in COUNTRIES_14 if per_country[c] == 0]
    if missing:
        raise SystemExit(f"no candidate venues for {', '.join(missing)}")
    top = [r for r in dict.fromkeys(v["region"] for v in venues if v["selection"] == "concentrated")][
        :CONCENTRATED_REGIONS
    ]
    out = {
        "schema": "rova-sprint4-5-ranked-venues/1",
        "generated_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_database": a.db,
        "source_access": "read-only session (default_transaction_read_only=on); no writes",
        "catalogue_fingerprint": fingerprint(a.db, a.port),
        "method": {
            "popularity_proxy": "tourist-type category, mapped boundary first; no visit counts in the catalogue",
            "categories": TOURIST_CATEGORIES,
            "concentrated_regions": top,
            "concentrated_pool_size": min(
                CONCENTRATED_POOL, sum(1 for v in venues if v["selection"] == "concentrated")
            ),
            "per_country_cap": PER_COUNTRY,
        },
        "countries_covered": sorted(per_country),
        "venues_per_country": dict(sorted(per_country.items())),
        "venue_count": len(venues),
        "venues": venues,
    }
    digest = hashlib.sha256(json.dumps(venues, sort_keys=True).encode()).hexdigest()
    out["venues_sha256"] = digest
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(
        json.dumps(
            {
                "venues": len(venues),
                "countries": len(per_country),
                "concentrated_regions": top,
                "fingerprint": out["catalogue_fingerprint"],
                "sha256": digest[:16],
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
