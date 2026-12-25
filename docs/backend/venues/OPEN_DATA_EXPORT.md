# ROVA-OpenData export

How to produce and publish the public ODbL copy of ROVA's OpenStreetMap-derived venue database. Why it is needed
and what may be included: [OSM_LICENSING.md](OSM_LICENSING.md). Code: `backend/app/domains/discovery/venues/open_data.py`,
CLI `backend/scripts/venue_open_data_export.py`, tests `backend/tests/test_venue_open_data.py`.

> Status 2026-12-25: full export of the 14-country development catalogue produced and validated locally
> (1,199,680 venues, 176,142 places, 37 release assets, 927 MiB; 496 s, 180 MiB peak RSS). **Nothing is
> published.** Results, file list with hashes and samples: [OPEN_DATA_EXPORT_PREVIEW.md](OPEN_DATA_EXPORT_PREVIEW.md).
> Publication needs founder approval (OSM_LICENSING.md, open item 1). Staged repository contents:
> `/projects/sandbox/ROVA-OpenData/`.

## Run

From `backend/`, against `ROVA_DATABASE_URL` (the live database for a real release). The export only reads, in one
`REPEATABLE READ, READ ONLY` transaction, so it sees one consistent snapshot even if a refresh runs at the same
time. It needs no `ingest` dependency group.

```bash
# 1. counts and estimated sizes per country (writes nothing)
uv run python scripts/venue_open_data_export.py --dry-run
# 2. one release into a new directory (refuses a non-empty directory)
uv run python scripts/venue_open_data_export.py --out-dir var/open-data/2026-12-29 \
    --repo-url https://github.com/<OWNER>/ROVA-OpenData
# optional: --countries IN,GB   --max-part-mb 90   --batch-size 2000
#           --license-file odbl-10.txt  (local copy instead of downloading the licence)
# 3. documents only (no database): README.md, LICENSE, ATTRIBUTION.md, SCHEMA.md
uv run python scripts/venue_open_data_export.py --docs-only --out-dir ../../ROVA-OpenData \
    --repo-url https://github.com/<OWNER>/ROVA-OpenData
```

The licence is fetched from <https://opendatacommons.org/licenses/odbl/odbl-10.txt> and checked against the
SHA-256 pinned in `open_data.py` (`ODBL_TXT_SHA256`, read 2026-12-25). A mismatch stops the export: review the
new text, then update the constant. `--repo-url` defaults to `ROVA_OPEN_DATA_URL`.

`manifest.json` is written last. A directory without it is an incomplete export (for example after an error):
delete it and run again.

## Contents

* **Venues:** every row of `destinations` with `osm_type` set, `status` active or inactive (with
  `inactive_reason`), from non-simulated sources, with the OSM-derived columns listed in `VENUE_FIELDS`
  (ROVA-OpenData `SCHEMA.md`). Merged OSM objects come from `destination_osm_refs`. `opening_hours` is exported only
  when its source is `osm-destinations`. `place_id` is exported only when the place is itself exported.
* **Places:** every row of `places` from the `osm-boundaries` source whose `source_ref` is an OSM relation
  (positive id): id, kind, name, admin name, country, representative point, stored (simplified) boundary, OSM
  relation. Synthetic stand-ins with negative ids (`relation/-<id>`, state copies stored by imports before
  2026-12-25) are never exported.
* **Never selected:** `is_hidden_gem`, `geofence_radius_m`, `crowd_contribution_eligible`, descriptions,
  photos, `content_hash`, run ids, any crowd, BestTime, user, wishlist or footprint data (`EXCLUDED_PROPERTIES`;
  reasons in OSM_LICENSING.md section 3).
* **Manifest:** export time (UTC), export format version, schema version, licence, attribution, per file
  `path`, `asset_name`, `kind`, `country`, `part`/`parts`, `features`, `bytes`, `sha256`; document hashes; the
  latest successful import per extract from `venue_ingestion_runs` (Geofabrik URL, replication sequence number
  and timestamp, import time; local file paths are replaced by `null`); the timezone-boundary-builder release(s)
  in `timezone_areas`. Internal run ids and statistics are not included.

## File layout

```
<out-dir>/
  manifest.json
  SHA256SUMS                            sha256sum -c format, release asset names, every file incl. manifest.json
  LICENSE  ATTRIBUTION.md  README.md  SCHEMA.md
  venues/IN.geojsonl.gz                 one part: <kind>/<CC>.geojsonl.gz
  venues/US/part-0001.geojsonl.gz       several parts: <kind>/<CC>/part-NNNN.geojsonl.gz
  venues/US/part-0002.geojsonl.gz
  places/IN.geojsonl.gz
```

Each line is one RFC 7946 GeoJSON Feature: `id` = ROVA id, `geometry` = full stored boundary (MultiPolygon,
exterior rings counter-clockwise) or the point, `properties` in a fixed order including `rep_point`. Lines are
ordered by id within a country, and gzip uses mtime 0, so an unchanged database produces byte-identical files and
the SHA-256 changes only when the data changes. Release asset names are the paths with `/` replaced by `-`
(`venues-US-part-0001.geojsonl.gz`).

## Size limits and where the files go

| Limit | Value | Source |
|---|---|---|
| Git file warning / hard block | 50 MiB / 100 MiB | GitHub "About large files" |
| Git repository size | ideally < 1 GB, < 5 GB strongly recommended | same |
| Single push | 2 GiB | GitHub "Troubleshooting the 2 GiB push limit" |
| Release asset | < 2 GiB each, up to 1000 per release, no total size or bandwidth limit | GitHub "About releases" |
| Git LFS (free) | 10 GiB storage, 10 GiB download bandwidth per month | GitHub "Git LFS billing" |

Measured size (2026-12-25, 14 countries): 972,074,033 bytes of data files (927 MiB) per release; only Canada
(2 parts) and the US (3 parts) are split, the largest part is 94,299,421 bytes. The `--dry-run` model estimated
1,117 MiB.

**Recommendation: GitHub Releases for the data, git for the documents.** Every weekly release would add about
1 GB to git history, which exceeds the repository guidance within weeks, and LFS bandwidth (10 GiB/month) would
be used up by about ten full downloads. Release assets have no bandwidth or total-size limit and stay within the
free plan. Parts are capped at 90 MiB (`--max-part-mb`) even though assets may be 2 GiB: smaller files download
and resume more reliably, single countries can be fetched alone, and the cap keeps the option of committing a
file to git. The `.gitignore` in ROVA-OpenData keeps data files out of git.

## Publication process

The step-by-step checklist (repository creation, first release, weekly releases, approvals) is
`PUBLISHING.md` in ROVA-OpenData (staged at `/projects/sandbox/ROVA-OpenData/PUBLISHING.md`). In short:

1. Founder approves (first release and any change of contents).
2. `--dry-run`, then export into a new directory from the live database.
3. Check: `uv run python scripts/ci/open_data_validate.py <out-dir> --database-url "$ROVA_DATABASE_URL"`
   (independent validator: GeoJSON validity and ring orientation, schema fields, forbidden fields, manifest and
   `SHA256SUMS`, gzip, size limits, licence hash, attribution, private-data scan, counts against the database;
   exit 0 = pass); `manifest.json` totals against `scripts/venue_ingest.py report`.
4. Create a GitHub release `vYYYY.MM.DD` with the data files (flat asset names), `manifest.json`, `SHA256SUMS`
   and the four documents; commit `manifest.json`, the documents and a CHANGELOG entry to the repository.
5. First release only: set `ROVA_OPEN_DATA_URL=https://github.com/<OWNER>/ROVA-OpenData` in production so the API
   returns `database_url` and the extended `license_notice`.

## Cadence

After the scheduled venue refreshes (`scripts/venue_ingest.py scheduled`), at least every 7 days while the app is
public. The latest release always matches the data in public use within one refresh cycle.

## Tests (need PostgreSQL + PostGIS and the `ingest` group)

```bash
uv run --group ingest pytest tests/test_venue_open_data.py tests/test_venue_api.py -q
```

`test_venue_open_data.py` runs the real venue pipeline on synthetic OSM data (`tests/test_venue_pipeline.py`),
then checks: excluded fields and non-OSM rows absent; inactive venues present with their reason; valid GeoJSON
(PostGIS `ST_IsValid`, counter-clockwise exteriors); manifest checksums, byte counts and feature counts;
byte-identical repeat exports; part splitting with a 1 KiB limit; the country filter, the non-empty-directory
guard and the dry run; synthetic negative-id places are not exported.
