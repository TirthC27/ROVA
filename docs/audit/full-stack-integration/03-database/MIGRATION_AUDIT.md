# Migration audit

Agent C. Snapshot `21b66d1`. All runs used the disposable database `rova_audit_c` (PostgreSQL 16.10, PostGIS 3.4.3), dropped afterwards. No configured or shared database was contacted.

## History

Linear chain, one head (`0013`). Files are in `backend/migrations/versions/`.

| Revision | File | Content | Data change on existing rows |
|---|---|---|---|
| 0001 | `20261217_0001_initial_schema.py` | Extensions, `sensitive` schema, base tables, indexes | none |
| 0002 | `…_0002_integrity_and_reference_data.py` | Triggers and reference data | inserts reference rows |
| 0003 | `…_0003_demo_live_mode_media_uploads.py` | Media, flags, mode marker | drops `photo_key` from footprints and tips (values are not copied) |
| 0004 | `20261217_0004_unified_location_authorization.py` | Consent purpose rename | **deletes** `location_contribution` consents (documented) |
| 0005 | `20261220_0004_contribution_stickers.py` | `sticker_id` | repeats the 0004 delete for older builds |
| 0006 | `20261221_0006_rewards.py` | Three reward tables | inserts 4 catalogue rows |
| 0007 | `20261221_0007_routes.py` | Map asset roles | none |
| 0008 | `20261224_0008_venue_catalogue.py` | Venue columns, OSM refs, runs, 19 categories | back-fills OSM identity |
| 0009 | `20261225_0009_timezone_areas.py` | Timezone polygons | none |
| 0010 | `20261225_0010_remove_synthetic_country_places.py` | Cleanup | deletes unreferenced stand-in places |
| 0011 | `20261226_0011_besttime.py` | 8 BestTime tables | none |
| 0012 | `20261227_0012_venue_presence.py` | Presence tables, `age_confirmed` | none |
| 0013 | `20261228_0013_contributor_secret_epoch.py` | Secret fingerprint | none |

The file named `0004_contribution_stickers` holds revision `0005`. The chain is consistent; only the filename misleads.

## Verification

| Check | Result | Test |
|---|---|---|
| Fresh `upgrade head` | PASS | TEST-1500 |
| `alembic check` against ORM metadata | PASS, no new operations. It cannot compare the trigram expression indexes and does not cover check constraints or the reward tables | TEST-1501 |
| Migrated schema versus ORM `create_all` (constraints, defaults, indexes, 67 tables) | PASS. Two checks differ only in cast syntax; `besttime_usage`, `besttime_budget_alerts`, `besttime_balance_snapshots` ids are identity in migrations and serial in the ORM | TEST-1521 |
| Downgrade to base and upgrade again, empty database | PASS, identical catalog | TEST-1502 |
| Upgrade from `0003` and `0007` with synthetic rows | PASS | TEST-1503 |
| Downgrade with one destination | **FAIL** (FK from `destinations` to categories) | TEST-1524 |
| Downgrade of demo-seeded database | **FAIL** at `0003` (append-only ledger) | TEST-1516 |

## Schema expected by code versus produced

- Every ORM table exists after migration. The reward tables used by raw SQL exist with the columns the code reads.
- No missing, conflicting or partial migration was found.
- `/readyz` reports the stored revision but does not compare it with the code's head (`backend/app/main.py`, `readyz`), so a database behind head can report ready. The API startup check covers demo/live mode, not schema version. This is for Agent I to weigh.

## Upgrade and rollback notes

- Migrations run one transaction each (`transaction_per_migration=True`), so a failed step leaves the database at the previous revision.
- Index builds are not `CONCURRENTLY`. On today's sizes this is irrelevant for a first launch; later index changes on large tables would lock writes.
- Roll back a populated database from a backup (FINDING-1514). The documented backup method is `pg_dump`/PITR (`docs/backend/ENVIRONMENT_SETUP.md`, "Backup and restore"); no restore was tested here.
- The venue catalogue baseline is restored with `scripts/restore_catalogue.sh` into a database with no destinations. Its dump is in a private repository: **BLOCKED** (TEST-1522).
