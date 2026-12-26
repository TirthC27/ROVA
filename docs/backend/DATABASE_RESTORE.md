# Venue catalogue backup and restore (development sandboxes and production)

Why: re-importing from Geofabrik takes ≈ 40 GB of downloads and ≈ 2-3 hours, and it gives every venue a **new UUID**.
Venue ids stay stable only when a database is loaded from one chosen dump. Commands and measurements:
`venues/PRODUCTION_REPRODUCIBILITY.md` (path B, and "Kiro Cloud sandbox restore").

## 1. The verified backup

| Item | Value |
|---|---|
| File | `rova_catalogue_sprint2.dump` (`pg_dump -Fc -Z 6 --data-only`, PostgreSQL 16) |
| Size | 1,764,804,800 bytes (1.64 GiB) |
| sha256 | `85c30d63fc24920438aa5142bf1e7f69686a73f0e14c03fef072865b9493ed21` |
| Tables | `data_sources`, `places`, `destinations`, `destination_osm_refs`, `destination_photos` (0 rows), `timezone_areas`, `venue_ingestion_runs` |
| Content | 1,199,216 active venues, 176,142 places, 419 timezones; OSM rules v5, extracts of 2026-12-24 |
| Schema head required | `0010` or later (`0011` adds only `besttime_*` tables) |
| Verified | Restored into a scratch database on 2026-12-26 in 138.8 s; `verify_catalogue.sql` output identical to the source |
| Current location | Kiro sandbox disk only: `/projects/sandbox/.runtime/backup/` (outside git). **Lost when the sandbox is recycled** |

The Sprint 1 dump (1.80 GB) is not available in any location this session could reach. This Sprint 2 dump is the new
baseline: its UUIDs differ from Sprint 1. No production or Android data references Sprint 1 UUIDs yet, so the
founder should adopt this dump as the id baseline (decision listed in § 4).

Sensitivity: the dump holds OpenStreetMap-derived catalogue data (ODbL) and the two OSM `data_sources` rows. It
contains **no user data, no credentials and no BestTime data** (BestTime tables are not in the dump). It is not a
production database backup, so the founder's 2026-12-25 rule against production backups on R2 does not directly
apply, but any upload still needs approval.

## 2. Recommended storage (not done; needs founder approval)

| Option | Cost | Fit | Notes |
|---|---|---|---|
| **A. Release asset in the private repository `TirthC27/ROVA`** (draft release `catalogue-2026-12-26`, assets: dump + `.sha256`) | $0 (existing account; GitHub release storage and bandwidth are not quota-limited, files must be < 2 GiB: [GitHub docs](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), fetched 2026-12-26) | **Recommended now.** Same access control as the code; any new Kiro sandbox can download it with the pre-configured `gh`; no new account | 1.64 GiB is under the 2 GiB limit; a larger future catalogue must be split (`split -b 1900M`). Never attach it to the public `ROVA-OpenData` repository (that repository publishes GeoJSON exports, not dumps) |
| B. Private Cloudflare R2 bucket | ≈ $0.03/month storage, no egress fee | Later, once the R2 account exists (§ 11 of the cost policy) | Needs the Cloudflare account and checkout approval |
| C. Private S3 bucket in `ap-south-1` | ≈ $0.05/month + egress | Plan A only | Needs the AWS account |

Upload steps for option A, run only after approval:

```bash
cd /projects/sandbox/.runtime/backup && sha256sum -c rova_catalogue_sprint2.dump.sha256
gh release create catalogue-2026-12-26 --repo TirthC27/ROVA --draft --title "Venue catalogue dump 2026-12-26 (private)" \
  --notes "Catalogue-only pg_dump (OSM-derived, ODbL). Not for public distribution. sha256 in the .sha256 asset." \
  rova_catalogue_sprint2.dump rova_catalogue_sprint2.dump.sha256
```

A draft release in a private repository is visible only to collaborators with write access.

## 3. Restore procedure (new Kiro sandbox)

1. Install PostgreSQL 16 + PostGIS 3.4 and create the cluster ("Kiro Cloud sandbox restore" in
   `venues/PRODUCTION_REPRODUCIBILITY.md`).
2. Download and verify the backup:
   `gh release download catalogue-2026-12-26 --repo TirthC27/ROVA --dir /projects/sandbox/.runtime/backup`
   then `sha256sum -c rova_catalogue_sprint2.dump.sha256`. Stop if the checksum differs.
3. Migrate an empty database: `scripts/with_local_pg.sh uv run alembic upgrade head`.
4. Restore data as superuser:
   `scripts/with_local_pg.sh pg_restore -h 127.0.0.1 -p 55432 -U rova -d rova --data-only --single-transaction --disable-triggers <dump>`.
5. Reset sequences and analyze (`setval` statements in path B), then `VACUUM ANALYZE`.
6. Verify: run `verify_catalogue.sql` (path B) and compare with the counts in § 1.
7. Never re-run the importer against an empty database to "repair" a restore; that creates new UUIDs.

Production uses the same steps on the approved host, from the same dump, at the same migration head.

## 4. Open decisions

1. Approve option A (or B/C) as the authorized private location, and the upload.
2. Adopt the Sprint 2 dump as the venue-id baseline.
3. Whether the BestTime mappings (`besttime_venue_mappings`, `besttime_venues`) should be dumped too, so matched
   venues are not re-forecast after a restore (≈ 22 rows today). They are provider data: same private location only,
   never public, and only once BestTime confirms that storing venue ids is permitted (clarification e-mail, question 8).
