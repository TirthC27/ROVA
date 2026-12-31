# Database inventory

Agent C, Phase 1. Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Machine-readable version with every column, constraint, index, trigger and code reference: `DATABASE_INVENTORY.json`.

## What was verified

| Item | Result | Evidence |
|---|---|---|
| Engine | PostgreSQL 16.10, PostGIS 3.4.3, `pg_trgm` | `TMP/C/schema_catalog.json` |
| Fresh initialization | **Runtime verified**: `alembic upgrade head` from an empty database reaches `0013` | TEST-1500 |
| Migrations | 13 revision files (`0001` to `0013`), one head | `MIGRATION_AUDIT.md` |
| Application tables | 70: 66 in `public`, 4 in `sensitive` (plus `alembic_version`) | TEST-1500 |
| Tables with an ORM model | 67. `reward_catalogue`, `reward_orders`, `reward_events` are raw SQL only | TEST-1521 |
| ORM versus migrations | No material drift | TEST-1501, TEST-1521 |
| Rows after migration | `destination_categories` 41, `local_awareness_categories` 3, `plans` 3, `creator_programme` 1, `reward_catalogue` 4; everything else empty | TEST-1500 |
| Shared or production database | **Not inspected.** Applied revision and data are unknown | TEST-1523 |

`venue_staging` is a schema for the importer's per-run UNLOGGED tables. It is empty at rest.

## Tables

| ID | Table | Purpose | Cols | FKs | Unique/Check | Indexes | Sensitivity | Retention |
|---|---|---|---|---|---|---|---|---|
| DB-1500 | `audit_events` | Append-only audit log | 9 | 0 | 0/1 | 3 | user ids | No purge |
| DB-1501 | `auth_identities` | Sign-in identity (Google or demo) | 8 | 1 | 1/1 | 3 | email | Kept until account deletion |
| DB-1502 | `auth_sessions` | Login sessions | 7 | 1 | 0/0 | 3 | device label | Kept until account deletion (revoked rows stay) |
| DB-1503 | `besttime_balance_snapshots` | Provider credit balances | 6 | 0 | 0/0 | 1 | none | No purge |
| DB-1504 | `besttime_budget_alerts` | Budget thresholds announced | 7 | 0 | 1/0 | 2 | none | No purge |
| DB-1505 | `besttime_counters` | Cache hit/miss counters | 8 | 0 | 0/0 | 1 | none | No purge |
| DB-1506 | `besttime_demand_daily` | Demand per destination per day | 3 | 1 | 0/0 | 2 | none | 90 days |
| DB-1507 | `besttime_inflight` | Single-flight markers | 3 | 0 | 0/0 | 1 | none | Expiry purge |
| DB-1508 | `besttime_usage` | Paid-credit ledger | 17 | 1 | 0/4 | 3 | none | No purge (ledger) |
| DB-1509 | `besttime_venue_mappings` | Destination to provider venue | 16 | 2 | 0/2 | 3 | none | With destination |
| DB-1510 | `besttime_venues` | Cached typical week and live reading | 21 | 0 | 0/3 | 2 | provider data | Live 1 day, week 60 days |
| DB-1511 | `billing_events` | Append-only billing ledger | 9 | 1 | 1/0 | 2 | financial | Retained |
| DB-1512 | `creator_applications` | Creator applications | 13 | 2 | 0/3 | 3 | name, email, handles | Kept until account deletion |
| DB-1513 | `creator_programme` | Capacity and terms (singleton) | 4 | 0 | 0/2 | 1 | none | Config |
| DB-1514 | `creator_reward_eligibility` | Creator trip eligibility | 10 | 2 | 1/3 | 2 | none | Kept until account deletion |
| DB-1515 | `creators` | Approved creators and referral code | 7 | 2 | 3/2 | 4 | none | Kept until account deletion |
| DB-1516 | `crowd_aggregates` | Per-window contributor aggregate | 8 | 1 | 1/2 | 3 | aggregate only | 400 days |
| DB-1517 | `crowd_alert_subscriptions` | Crowd alert subscriptions | 7 | 2 | 1/1 | 4 | interest in places | Kept until account deletion or consent revoked |
| DB-1518 | `crowd_conditions` | Current published condition per destination | 12 | 2 | 0/4 | 1 | none | Overwritten |
| DB-1519 | `crowd_prediction_models` | Trained model records | 9 | 1 | 0/1 | 2 | none | No purge |
| DB-1520 | `crowd_predictions` | Hourly predictions | 7 | 2 | 1/0 | 3 | none | No purge |
| DB-1521 | `crowd_source_readings` | Authorized source readings | 9 | 2 | 1/4 | 3 | none | No purge |
| DB-1522 | `data_sources` | Provenance and licences | 14 | 0 | 1/1 | 2 | none | Reference |
| DB-1523 | `deployment_marker` | demo/live stamp | 3 | 0 | 0/2 | 1 | none | Singleton |
| DB-1524 | `destination_categories` | Category, theme, similarity group | 4 | 0 | 0/1 | 1 | none | Reference (41 rows) |
| DB-1525 | `destination_osm_refs` | OSM object to destination identity | 6 | 1 | 0/2 | 2 | none | With destination |
| DB-1526 | `destination_photos` | Licensed photos (external URLs) | 15 | 2 | 1/0 | 3 | author names | With destination |
| DB-1527 | `destinations` | Venue catalogue | 43 | 5 | 1/8 | 7 | none | Soft-deactivated, never deleted by code |
| DB-1528 | `entitlements` | Plus entitlements | 12 | 3 | 2/5 | 5 | none | Kept until account deletion |
| DB-1529 | `footprint_flags` | Footprint reports | 4 | 2 | 0/1 | 1 | reporter id | Kept until account deletion |
| DB-1530 | `footprint_reactions` | Same-experience / helpful | 4 | 2 | 0/1 | 1 | user id | Kept until account deletion |
| DB-1531 | `footprints` | Check-ins and community items | 16 | 3 | 0/4 | 4 | visit history | Until deleted by user |
| DB-1532 | `idempotency_keys` | Replay protection with response body | 9 | 0 | 1/0 | 3 | response bodies | 48 h |
| DB-1533 | `jobs` | Durable job queue | 13 | 0 | 1/1 | 3 | payloads | Succeeded 7 days; dead kept |
| DB-1534 | `local_awareness_categories` | Tip categories | 4 | 0 | 0/0 | 1 | none | Reference (3 rows) |
| DB-1535 | `local_awareness_flags` | Tip reports | 4 | 2 | 0/1 | 1 | reporter id | Kept until account deletion |
| DB-1536 | `local_awareness_reports` | Practical tips | 19 | 5 | 0/2 | 5 | author, snapped location | Expire 30 days (rows stay) |
| DB-1537 | `local_awareness_votes` | Tip votes | 4 | 2 | 0/1 | 1 | user id | Kept until account deletion |
| DB-1538 | `map_package_assets` | Map package files | 8 | 1 | 1/3 | 3 | none | With package |
| DB-1539 | `map_packages` | Versioned offline packages | 18 | 2 | 1/8 | 3 | none | Retired, not deleted |
| DB-1540 | `map_regions` | Offline regions | 11 | 2 | 1/4 | 5 | none | Reference |
| DB-1541 | `media_uploads` | User photo metadata | 13 | 2 | 1/3 | 4 | personal photos | Until account deletion |
| DB-1542 | `notification_preferences` | Push settings and quiet hours | 10 | 1 | 0/0 | 1 | timezone | Kept until account deletion |
| DB-1543 | `notifications` | In-app inbox | 10 | 1 | 1/2 | 4 | message text | No purge |
| DB-1544 | `places` | Cities, districts, regions | 12 | 1 | 1/1 | 5 | none | Reference |
| DB-1545 | `plan_provider_products` | Store SKU mapping (empty until configured) | 5 | 1 | 1/1 | 3 | none | Config |
| DB-1546 | `plans` | Plan catalogue | 14 | 0 | 1/7 | 2 | none | Reference (3 rows) |
| DB-1547 | `points_ledger` | Append-only points | 11 | 2 | 2/3 | 4 | user id | Deleted with account |
| DB-1548 | `purchases` | Verified purchases | 23 | 2 | 1/4 | 4 | purchase tokens | Retained, user unlinked |
| DB-1549 | `push_deliveries` | Push outbox | 9 | 2 | 1/1 | 2 | none | No purge |
| DB-1550 | `push_tokens` | Device push tokens | 8 | 2 | 1/1 | 3 | device token | Kept until account deletion |
| DB-1551 | `referral_attributions` | Creator referrals | 9 | 3 | 2/1 | 4 | user ids | Kept until account deletion |
| DB-1552 | `refresh_tokens` | Hashed refresh tokens | 6 | 1 | 1/0 | 3 | token hashes | 7 days after expiry |
| DB-1553 | `reward_catalogue` | Reward items (no ORM model) | 9 | 0 | 0/5 | 1 | none | Reference (4 rows) |
| DB-1554 | `reward_events` | Reward order history (no ORM model) | 5 | 1 | 0/0 | 1 | actor id | With order |
| DB-1555 | `reward_orders` | Reward redemptions (no ORM model) | 12 | 3 | 2/2 | 3 | shipping address, photos | Kept until account deletion |
| DB-1556 | `service_api_keys` | Hashed service keys | 8 | 1 | 2/0 | 3 | key hashes | Manual |
| DB-1557 | `support_requests` | Support messages | 9 | 1 | 0/2 | 2 | email, free text | Kept after account deletion |
| DB-1558 | `timezone_areas` | IANA timezone polygons | 4 | 0 | 0/0 | 2 | none | Replaced per release |
| DB-1559 | `used_id_tokens` | ID token replay guard | 2 | 0 | 0/0 | 2 | token hashes | Until expiry |
| DB-1560 | `user_consents` | Consent and location authorization | 6 | 1 | 0/1 | 1 | consent state | Kept until account deletion |
| DB-1561 | `user_preferences` | Theme, appearance, locale, units | 6 | 1 | 0/3 | 1 | preferences | Kept until account deletion |
| DB-1562 | `user_roles` | admin / reviewer | 3 | 1 | 0/1 | 1 | roles | Kept until account deletion |
| DB-1563 | `users` | Account | 7 | 0 | 0/2 | 1 | display name | Hard delete on request |
| DB-1564 | `venue_ingestion_runs` | Importer run log | 17 | 0 | 0/2 | 2 | none | No purge |
| DB-1565 | `wishlist_items` | Saved destinations with tombstones | 5 | 2 | 0/0 | 3 | interest in places | Kept until account deletion |
| DB-1566 | `sensitive.contributor_secret_epoch` | Fingerprint of contributor secret | 3 | 0 | 0/1 | 1 | hash | Singleton |
| DB-1567 | `sensitive.crowd_observations` | Raw contributor observations (no coordinates) | 6 | 1 | 1/0 | 4 | keyed hash | 48 h |
| DB-1568 | `sensitive.presence_events` | Processed presence event hashes | 3 | 0 | 0/0 | 3 | keyed hash | 48 h |
| DB-1569 | `sensitive.venue_presence` | Current presence record | 5 | 1 | 0/2 | 3 | pseudonymous location | Expiry purge |

## Types, keys and conventions

- Primary keys are random UUIDs, or `bigint` identity/serial for append-only and high-volume tables.
- Enumerations are `varchar` with `CHECK` constraints.
- Timestamps are `timestamptz`; the catalog holds no `timestamp without time zone` column.
- Coordinates are `geography(…, 4326)`; only `timezone_areas.geom` is `geometry` (see `GEOSPATIAL_AUDIT.md`).
- Soft deletion exists only for `wishlist_items.deleted_at` (sync tombstones), `destinations.status`, `local_awareness_reports.status`, `footprints.moderation_status` and `media_uploads.status`. Account deletion is a hard delete.
- 28 foreign keys have no leading non-partial index (FINDING-1519).

## Raw SQL

| Location | Use |
|---|---|
| `domains/creators/catalogue.py` | All reward reads and writes; values are bound parameters; rows locked `FOR UPDATE` |
| `domains/discovery/geofences.py` | Venue eligibility and grid-cell queries; module constants plus bound values |
| `domains/discovery/venues/{staging,upsert,pipeline,timezones,open_data}.py` | Importer set operations on `venue_staging` |
| `domains/users/location.py` | Advisory locks |
| `core/mode.py`, `demo/seed.py`, migrations | Leak checks, demo reset, reference data |

## Connections and transaction boundaries

- One async engine: `pool_size` 10, `max_overflow` 10, `pool_pre_ping`, session time zone UTC (`core/db.py`, `core/config.py:32-33`). No `statement_timeout` or `lock_timeout` is set by the application.
- Request-scoped sessions; handlers commit explicitly and anything uncommitted is rolled back.
- Account deletion runs in one transaction under a per-account advisory lock, then removes photo files after the commit (a crash in between would leave files behind).
- Idempotency keys are written in separate transactions from the handler. A crash between the two leaves the key "in progress" until the 48-hour purge (static reading, not tested).
- Jobs are claimed with `FOR UPDATE SKIP LOCKED`; each handler commits its own work.
- Paid-credit reservations are serialized by a transaction-level advisory lock (`besttime/credits.py`); cost behaviour is Agent H's scope.
- The venue importer commits in batches with `synchronous_commit = off` by default (re-runs are idempotent by design; not tested here).

## Cascades, retention and data loss

The full delete rules are in `ENTITY_RELATIONSHIPS.md`. Points that matter:

- Hard-deleting a destination would cascade into footprints, saves, crowd data and photos. No application code deletes destinations; the importer and the admin endpoint only set `status = 'inactive'`.
- Soft deactivation hides data rather than losing it, and currently breaks footprint reads (FINDING-1500, FINDING-1508).
- Purged by jobs: idempotency keys (48 h), used ID tokens, refresh tokens, succeeded jobs (7 days), crowd observations and presence events (48 h), expired presence, crowd aggregates (400 days), BestTime cache and demand rows.
- No retention: FINDING-1513.

## Configuration rows that must be set before features work

| Data | State after migration | Effect |
|---|---|---|
| `creator_programme.terms_version` | NULL | Creator applications are refused until an admin sets it |
| `plan_provider_products` | empty | No Play product is mapped to a plan |
| `user_roles` | empty | No admin; granted by SQL by design (`docs/backend/DATABASE_SCHEMA.md`) |
| `data_sources`, `places`, `destinations`, `destination_photos`, `timezone_areas`, `map_*` | empty | Catalogue and map packages must be loaded (FINDING-1518) |
| `reward_catalogue` | `plus` enabled; `bag`, `book`, `hotel` disabled with stock 0 | Only Plus is redeemable |

## Schema support for initial content population

| Need (spec §16) | Support | Where |
|---|---|---|
| Destinations with name, category, description and source, coordinates, hours | Yes | `destinations` |
| Address | Partial: `locality`, `admin_region`, `place_id`; no street address | `destinations` |
| Licensed destination images with order and attribution | Yes for external URLs; no upload path (FINDING-1505) | `destination_photos` |
| Hidden Gem classification | Flag only (deferred feature) | `destinations.is_hidden_gem` |
| Local Experiences classification | None; excluded from the product (`docs/android/EXCLUDED_FEATURES_CHECKLIST.md:5`) | not applicable |
| Contributor or editorial profiles, handle, avatar, bio, interests | No (FINDING-1502). Only `display_name`, and `travel_theme` beach or mountain | `users`, `user_preferences` |
| Community posts, captions, images, destination tag, timestamps | Partial: verified footprints (one photo, 200 characters) and 30-day tips (FINDING-1503) | `footprints`, `local_awareness_reports` |
| Multiple images per post, image ordering | No | |
| Comments, follows, likes | No; two footprint reactions and tip up/down votes only | |
| Visibility, moderation, ownership, removal, reporting | Yes | status columns, flag tables |
| Licence and attribution for user media | No (FINDING-1505) | `media_uploads` |
| Provenance, batch key, idempotent re-run, rollback | Destinations, places, photos only (FINDING-1504) | `(source_id, source_ref)` |
| Feed pagination and ranking | Cursor or offset pagination in queries; favourites need 3 distinct users per destination; candidate cap 200 (FINDING-1506) | |

Community footprints are anonymous by contract (`engagement/schemas.py:72-86`), so seeded profiles would appear only as the author name on Local Awareness tips. Free users see five tips per area (`local_awareness.py`).

Seeding route: the existing public APIs require a signed-in identity and a claimed nearby device fix, so they are unsuitable for seeding. A dedicated import command with provenance is the appropriate route after the product decisions in FINDING-1502 and FINDING-1503. Nothing was implemented.

## Findings

22 findings: P0 0, P1 4, P2 9, P3 9. See `DATABASE_FINDINGS.json`.
