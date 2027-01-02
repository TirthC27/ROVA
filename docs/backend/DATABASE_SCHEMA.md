# Database schema

PostgreSQL 16 + PostGIS 3.4 + `pg_trgm`. Migrations: `backend/migrations/versions/` (Alembic).
All geometry is WGS84 (SRID 4326) stored as `geography` (distances in metres). All timestamps are `timestamptz` (UTC).

| Migration | Content |
|---|---|
| `0010` remove synthetic country places | Data-only, idempotent, no schema change (`20261225_0010_remove_synthetic_country_places.py`). Deletes `places` rows of source `osm-boundaries` with `source_ref` `relation/-<id>`: stand-in `country` places that older importer versions created from first-level subdivisions when a national relation could not be assembled. Rows still referenced by `destinations`, `map_regions` or `local_awareness_reports` are kept. Development database: 224 → 0 (ES 17, FR 13, IN 35, MY 15, NL 12, PH 82, US 50). The importer no longer creates them (`upsert.py`) and the open-data export excludes them. Downgrade is a no-op (the rows are not recreated). Round trip 0010 → 0007 → head and `alembic check` clean on `rova_test` |
| `0009` timezone areas | Additive. New `timezone_areas` (IANA timezone polygons, empty after the migration; loaded by `scripts/venue_ingest.py timezones`). No change to existing tables |
| `0008` venue catalogue | Additive. `destinations` gains OSM identity (`osm_type`, `osm_id`, `osm_version`), `subcategory`, `alt_names`, `localized_names`, `admin_region`, `locality`, `website`, `opening_hours_raw`, boundary (`boundary` geography MULTIPOLYGON, `boundary_type` mapped/associated/none, `boundary_confidence`, `boundary_source_ref`, `boundary_flags`, `boundary_area_m2`, `boundary_updated_at`), sync fields (`source_updated_at`, `last_synced_at`, `last_import_run_id`, `content_hash`, `inactive_reason`) and `crowd_contribution_eligible`; checks keep boundary, type and confidence consistent; index `(country_code, status)`. New `destination_osm_refs`, `venue_ingestion_runs`, schema `venue_staging` (per-run UNLOGGED tables), 19 new categories. Back-fills OSM refs of previously imported OSM destinations so their ids are kept |
| `0001` initial schema | Extensions, `sensitive` schema, every table, FK, unique/check constraint, GiST and trigram index |
| `0004` unified location authorization | `user_consents.purpose` `location_contribution` → `location`. Existing `location_contribution` rows are **deleted, not mapped** (granted under a different disclosure; history kept in `audit_events`) |
| `0003` demo/live + media | `deployment_marker` (demo/live stamp), `data_sources.is_simulated`, provider `demo` allowed for identities / plan products / purchases (only creatable in demo mode), `media_uploads`, `footprint_flags`, `photo_upload_id` on footprints and Local Awareness, flag reason `inappropriate_photo` |
| `0002` integrity + reference data | Append-only triggers, points reversal check, creator capacity trigger, self-referral trigger; reference data: destination categories, Local Awareness categories (Transport/Expenses/Food), plan catalogue (INR 499, USD 5, Trip Pass INR 100/day min 3), creator programme row (capacity 100, terms unset) |

Migrations insert **no** destinations, photos, crowd values, users or other content. Test data exists only in
`backend/tests/` and is truncated after each test.

## Conventions

* PK: `uuid` (random v4) except append-only/high-volume tables (`bigint identity`).
* Constraint names follow the naming convention in `app/core/db.py` (`ck_<table>_<name>`, `uq_...`, `fk_...`).
* Enumerations are `varchar` + `CHECK` (cheap to extend with a migration; no PG enum lock-in).
* Concurrency rules are enforced by the database (unique indexes, triggers), not only application code.

## Entity overview

```
users 1-* auth_identities (google subject, unique)      users 1-1 user_preferences
users 1-* auth_sessions 1-* refresh_tokens               users 1-* user_consents (per purpose)
users 1-* user_roles                                     used_id_tokens (replay guard)

data_sources 1-* places / destinations / destination_photos / crowd_source_readings / map_packages
places 1-* destinations;  destination_categories 1-* destinations;  destinations 1-* destination_photos
local_awareness_categories 1-* local_awareness_reports *-1 users;  reports 1-* votes / flags

sensitive.crowd_observations *-1 destinations   (no coordinates, no user id)
destinations 1-* crowd_aggregates;  destinations 1-1 crowd_conditions
destinations 1-* crowd_prediction_models 1-* crowd_predictions
users 1-* crowd_alert_subscriptions *-1 destinations

map_regions 1-* map_packages 1-* map_package_assets

users 1-* wishlist_items *-1 destinations (tombstoned)
users 1-* footprints *-1 destinations;  footprints 1-* footprint_reactions

users 1-* notifications 1-* push_deliveries *-1 push_tokens *-1 users
users 1-1 notification_preferences;  users 0-* support_requests

plans 1-* plan_provider_products;  plans 1-* purchases *-0..1 users;  purchases 1-* billing_events
users 1-* entitlements (0..1 purchase | 0..1 creator)

creator_programme (singleton) ;  users 1-* creator_applications ;  users 1-0..1 creators
creators 1-* referral_attributions *-1 users (referred, unique) ;  users 1-* points_ledger
creators 1-* creator_reward_eligibility

audit_events (append-only) ;  idempotency_keys ;  service_api_keys ;  jobs
```

## Tables

### Identity, profile, privacy

| Table | Key columns | Constraints / notes |
|---|---|---|
| `users` | id, display_name, status (active/suspended/pending_deletion/deleting), market (IN/INTL display hint), onboarding_completed_at | No email/password stored here |
| `auth_identities` | user_id, provider (`google` only), subject, email, email_verified | `UNIQUE(provider, subject)` prevents duplicate accounts; sign-ins of one subject are also serialised by a transaction advisory lock, so concurrent first sign-ins all succeed |
| `account_eligibility` | user_id PK, confirmed_at, minimum_age, reference_time_zone | Migration 0019. Self-declared 18+ result; the date of birth is not stored. No row = unresolved (older accounts) |
| `policy_records` | (user_id, document, version) PK, action, recorded_at, flow, mechanism, policy_url | Migration 0019. `terms`/`accepted`, `privacy`/`presented`; written only by the registration action, never backfilled |
| `account_deletions` | user_id PK (no FK: tombstone), requested_at, deadline_at, previous_status, completed_at, attempts, last_error | Migration 0020. One row per scheduled deletion. Restoring an older backup rewinds this table, so permanent deletions are also written to `ROVA_LOCAL_STORAGE_DIR/deletion-ledger/`; `reconcile` replays them (ENVIRONMENT_SETUP.md, "Deleted accounts after a restore") |
| `referral_attributions.source` | manual / install / null | Migration 0021. Client-reported; null for earlier rows |
| `auth_sessions` | user_id, device_label, revoked_at, revoke_reason | Partial index on active sessions |
| `refresh_tokens` | session_id, token_hash (SHA-256, unique), expires_at, used_at | Raw tokens never stored. `used_at` set on rotation; reuse => session revoked |
| `used_id_tokens` | token_hash (PK), expires_at | One-time Google ID token use; purged after expiry |
| `user_preferences` | travel_theme (beach/mountain/null), appearance (light/dark/system), locale, distance_unit | |
| `user_consents` | (user_id, purpose) PK, granted, policy_version | Purposes: `location` (unified location authorization; `policy_version` = disclosure version; managed only via `/me/location-authorization`), community_sharing, crowd_alerts, push_notifications. Changes audited. _`location_contribution` was removed in 0004 (superseded)_ |
| `user_roles` | (user_id, role) | admin, reviewer. Assigned by operators only (no API) |

### Discovery

| Table | Key columns | Constraints / notes |
|---|---|---|
| `data_sources` | key, kind, license_name, license_url, attribution_text, terms_url, health fields | Every external record references one |
| `places` | kind, name, admin_name, country_code, location (POINT), boundary (MULTIPOLYGON, nullable), source_id/source_ref | `UNIQUE(source_id, source_ref)`; GiST on location/boundary; trigram on `lower(name)` |
| `destination_categories` | code, label, theme, similarity_group | Reference data (migration 0002) |
| `destinations` | name, category, description(+source), location, geofence_radius_m (25-3000), place_id, timezone, opening_hours JSONB (+hours_source_id, hours_verified_at), is_hidden_gem, status, source_id/source_ref/source_url; venue and boundary fields from `0008` (docs/backend/venues/README.md) | `UNIQUE(source_id, source_ref)`; `CHECK opening_hours IS NULL OR hours_source_id IS NOT NULL`; boundary consistency checks; GiST on location; trigram; partial index on hidden gems; `(country_code, status)` |
| `destination_osm_refs` | (osm_type, osm_id) PK → destination_id, role primary/merged, last_import_run_id | Stable ROVA ids across OSM changes and merges (ADR-B022) |
| `venue_ingestion_runs` | extract_key, region_key, countries, mode full/update/dry_run, status, source url/sequence/timestamp/bytes/md5, rules_version, stats JSONB, error, heartbeat | One row per pipeline run; latest succeeded run = imported source version |
| `timezone_areas` | id (`bigint identity`), tzid (varchar 64, IANA id), release (varchar 16, e.g. `2026f`), geom (`geometry(GEOMETRY, 4326)`) | GiST `idx_timezone_areas_geom`. timezone-boundary-builder polygons (ODbL) split with `ST_Subdivide` (255 vertices); one release at a time. A reload replaces all rows in one transaction and is refused, keeping the loaded release, when the file has fewer than 300 zones or a `tzid` unknown to the server's `zoneinfo`. Reference data for `destinations.timezone` (docs/backend/venues/README.md#timezones). Stored as `geometry`, unlike the `geography` columns of the other tables |
| `destination_photos` | url, thumbnail_url, author, license_name, license_url, attribution_text, source_id/source_ref, source_page_url, position | Author + licence mandatory (NOT NULL) |
| `local_awareness_categories` | code, label, sort_order, active | transport, expenses, food (approved UI reference) |
| `local_awareness_reports` | author_user_id, category, place_id, destination_id, location_label, location (snapped ~110 m), title (60), body (280), location_verified, status, up/down/flag counts, valid_until | Status published / hidden_pending_review / removed. Expires after 30 days |
| `local_awareness_votes` | (report_id, user_id) PK, value ±1 | |
| `local_awareness_flags` | (report_id, user_id) PK, reason | 3 flags => hidden pending review |

### Crowds (Quiet Nearby)

| Table | Key columns | Constraints / notes |
|---|---|---|
| `sensitive.crowd_observations` | destination_id, window_start, contributor_hash (HMAC of user id + day), accuracy_m, observed_at (latest fix time in the window, so a delayed fix cannot replace a newer one), received_at | **No coordinates, no user id.** `UNIQUE(destination_id, window_start, contributor_hash)` = dedupe. Purged after 48 h |
| `crowd_source_readings` | source_id, destination_id, observed_at, valid_until, visitor_count, capacity, level | Authorized sources only; `CHECK` count or level present |
| `crowd_aggregates` | destination_id, window_start, window_minutes, contributor_count (NULL if < k), suppressed, level | `CHECK suppressed = (contributor_count IS NULL)`; kept 400 days |
| `crowd_conditions` | destination_id PK, status, level, basis, confidence, estimated_visitors, reason, as_of, valid_until | `CHECK (status='unavailable') = (level IS NULL)`; `CHECK estimated_visitors only when observed` |
| `crowd_prediction_models` | destination_id, method, status (ready/insufficient_data/failed_validation), training/holdout windows, holdout_accuracy, baseline_accuracy | Model registry with validation metrics |
| `crowd_predictions` | model_id, destination_id, window_start, level, confidence | |
| `crowd_alert_subscriptions` | user_id, destination_id, trigger_level (low/high), last_notified_at/level | `UNIQUE(user_id, destination_id)`; deleted when crowd_alerts consent is revoked |
| `sensitive.venue_presence` _(migration 0012, Sprint 3)_ | contributor_hash (PK, keyed hash of the account), destination_id, confirmed_at, expires_at, accuracy_band | One current record per account, so one active venue per account. `CHECK expires_at > confirmed_at`. Indexes `(destination_id, expires_at)` and `(expires_at)`. Deleted at expiry (hourly), on withdrawal and on account deletion |
| `sensitive.presence_events` _(migration 0012)_ | event_hash (PK, keyed hash of the account and event id), contributor_hash, received_at | Duplicate detection only. Holds no venue and no coordinates. Purged after 48 h |
| `sensitive.contributor_secret_epoch` _(migration 0013)_ | id (always 1), fingerprint, registered_at | Fingerprint of the contributor secret that transient records are keyed under. See geofencing/SECRET_ROTATION.md. Holds no personal data |

### Offline maps

| Table | Key columns | Constraints / notes |
|---|---|---|
| `map_regions` | slug, name, kind, country_code, boundary (nullable), bounds (POLYGON), boundary_quality (official/osm/bbox_only), boundary_source_id | `CHECK (bbox_only) = (boundary IS NULL)`; boundary requires provenance |
| `map_packages` | region_id, kind (basemap_2d/terrain_3d), version, format (pmtiles v3), tile_type, tile_encoding, zooms, entitlement, status, data_source_id, data_as_of | `UNIQUE(region_id, kind, version)`; `CHECK terrain_3d => entitlement = plus` |
| `map_package_assets` | package_id, role (tiles/style/glyphs/sprite), storage_key, size_bytes, sha256, content_type | Size/checksum computed from the stored object |

### Wishlist, footprints, notifications, support

| Table | Key columns | Constraints / notes |
|---|---|---|
| `wishlist_items` | (user_id, destination_id) PK, updated_at, deleted_at | Tombstones for offline sync (`?since=`) |
| `footprints` | user_id, destination_id, visited_at, location_verified, visibility (private/community), experience_tags[], review (200), moderation_status, reaction counts | `CHECK community => location_verified`; tag whitelist `CHECK`; partial index for community feed |
| `footprint_reactions` | (footprint_id, user_id, kind) PK | same_experience / helpful |
| `notifications` | user_id, type, title, body, deep_link (`rova://` only), data, dedupe_key, read_at | `UNIQUE(user_id, dedupe_key)` |
| `notification_preferences` | push_enabled, crowd_alerts, community_activity, creator_updates, subscription_updates, quiet hours | |
| `push_tokens` | user_id, session_id, token (unique), invalidated_at | Logout invalidates the session's tokens |
| `push_deliveries` | notification_id, push_token_id, status, attempts | `UNIQUE(notification_id, push_token_id)` = no double send |
| `support_requests` | user_id (SET NULL), category, subject, message, contact_email | |

### Billing and entitlements

| Table | Key columns | Constraints / notes |
|---|---|---|
| `plans` | code, kind, market, currency, price_minor, billing_period, unit, min_units, max_units | Seeded from the binding spec |
| `plan_provider_products` | plan_id, provider, product_id, base_plan_id | Empty until the owner configures Play products |
| `purchases` | user_id (SET NULL on delete), provider, purchase_token, order_id, plan_id, kind, quantity, state, is_paid, expires_at, auto_renewing, acknowledged, linked_purchase_token | `UNIQUE(provider, purchase_token)`; partial `UNIQUE(provider, order_id)` |
| `billing_events` | provider, provider_event_id, event_type, purchase_id, event_time, details, result | **Append-only**; `UNIQUE(provider, provider_event_id)` = webhook replay guard |
| `entitlements` | user_id, source (subscription/trip_pass/creator_grant/admin_grant), purchase_id (unique), creator_id (unique), status, is_paid, starts_at, ends_at | `CHECK purchase link iff paid source`; `CHECK creator_grant => not is_paid` |

### Creator programme

| Table | Key columns | Constraints / notes |
|---|---|---|
| `creator_programme` | id = 1, capacity (100), terms_version, terms_url | Singleton; terms NULL until owner publishes |
| `creator_applications` | user_id, full_name, contact_email, instagram_handle, x_handle, audience_range, terms_version, status | `CHECK at least one social`; partial `UNIQUE(user_id) WHERE status IN (pending, approved)` |
| `creators` | user_id (unique), application_id (unique), referral_code (unique), status | **Trigger `rova_creator_capacity`** locks the programme row and refuses activation beyond capacity (SQLSTATE `RV001`) |
| `referral_attributions` | creator_id, referred_user_id (unique), status (joined/converted/reversed/rejected), converting_purchase_id (unique) | **Trigger `rova_referral_check`** blocks self-referral (`RV002`) |
| `points_ledger` | user_id, delta, reason, source_type/source_id, idempotency_key (unique), reverses_entry_id (unique) | **Append-only** trigger; reversal trigger requires exact negation (`RV003`) |
| `creator_reward_eligibility` | creator_id, reward, active_paying_subscribers, threshold, status | `UNIQUE(creator_id, reward)`; `CHECK met threshold`. Review only; no booking |

### Platform

| Table | Notes |
|---|---|
| `audit_events` | Append-only (trigger). Redacted details. Consent changes, admin actions, deletions, fraud blocks |
| `idempotency_keys` | `UNIQUE(scope, key)`; purged after 48 h |
| `service_api_keys` | SHA-256 hashed keys, scopes, optional bound data source |
| `jobs` | Durable queue; `UNIQUE(dedupe_key)` |
| `destinations` index `ix_destinations_name_trgm_gist` | Migration 0017 (ADR-B042). GiST `gist_trgm_ops(siglen=32)` on `lower(name) || ' '`, built concurrently; used only by the KNN search query |
| `besttime_venues.week_hours` | Migration 0016 (ADR-B037). `smallint[168]`, written only by trigger `besttime_venues_week_hours` from `week` via `besttime_week_hours(jsonb)`: index weekday x 24 + local hour, NULL unknown, -1 closed. `week` is the source of truth |
| `trigger_counters` | Migration 0015 (ADR-B036). Fixed-window counts of paid-provider triggers per account and per address. PK `(subject_hash, window_start)`; `subject_hash` is an HMAC, never a raw id or address; deleted by hourly housekeeping after `expires_at` |

### Consent audit records (`audit_events`, `location_authorization.updated`)

* **Necessity.** Each change of location authorization writes one audit row: the account, `granted`, the disclosure version and the number of presence observations purged. It records that consent changed and when. It is kept for accountability of consent changes. It is not used for any product feature.
* **Content.** The row holds the account UUID (`actor_id`, `target_id`), a request id and the three details above. It holds no name, e-mail, token, coordinates or venue. The table is append-only by trigger, so rows cannot be edited or deleted in place.
* **Access.** No application route reads `audit_events`. Only database operators with the maintenance role can query it. Writes come only from the audit helper (`app/core/audit.py`).
* **Retention now.** Indefinite, because nothing removes these rows. **Not approved for release.** The founder decision is that they must not be kept indefinitely. A bounded retention period and its purge procedure need an explicit approval. This is a release gate (Sprint 4.5 final, DEF-11).
* **Account deletion.** Deletion removes the user row and the consent records. The audit rows stay, and they keep the account UUID, which no longer resolves to a user. The deletion audit row (`account.deleted`) behaves the same way.

## Deletion and retention

| Data | Rule |
|---|---|
| Account deletion (`POST /me/delete`) | Deactivated at once (`users.status = pending_deletion`, sessions and push tokens revoked, location withdrawn, content hidden). Restorable for 30 days. Then the `account_cleanup` job hard-deletes the `users` row, which cascades identities, sessions, tokens, preferences, consents, eligibility and policy records, roles, wishlist, footprints (+reactions), Local Awareness posts/votes/flags, alerts, notifications, push tokens, entitlements, creator records, referrals and points ledger (append-only trigger bypassed only inside this transaction via `SET LOCAL rova.ledger_maintenance`); support requests and idempotency keys are deleted in the same transaction; photo files by job `media_file_delete` |
| Kept after deletion | `purchases`/`billing_events` with `user_id = NULL` (financial records); `account_deletions` tombstone (account UUID and timestamps); `audit_events` rows, keyed by the account UUID, including `location_authorization.updated` (every consent change) |
| Crowd observations | 48 h (`ROVA_CROWD_OBSERVATION_RETENTION_HOURS`), hourly purge job |
| Crowd aggregates | 400 days (seasonal models) |
| Idempotency keys | 48 h |
| Used ID tokens | Until token expiry |
| Refresh tokens | 7 days after expiry |
| Succeeded jobs | 7 days |
| Trigger counters | Until the end of their window (1 h per address, 1 day per account), then the next hourly housekeeping run |
| Local Awareness posts | Hidden from feeds after `valid_until` (30 days); deleted with the account |

## Error codes raised by the database

| SQLSTATE | Trigger | API mapping |
|---|---|---|
| `RV000` | append-only tables | 500 (programming error; must never happen through the API) |
| `RV001` | creator capacity | 409 `creator_capacity_reached` |
| `RV002` | self-referral | 422 `self_referral` (checked first in the service) |
| `RV003` | invalid points reversal | 500 (programming error) |

## Migration 0012 (Sprint 3, implemented on `backend/sprint3-geofencing-heartbeat`)

Contract 0.9.0 §8. Additive only. No change to `destinations` and no data rewrite. Canonical venue IDs are untouched.

| Table / column | Notes |
|---|---|
| `user_consents.age_confirmed` | Nullable boolean on the location row. Set by the 18+ self-declaration. Cleared on withdrawal |
| `sensitive.venue_presence` | See the crowds table above |
| `sensitive.presence_events` | See the crowds table above |
| `sensitive.contributor_secret_epoch` | See the crowds table above |

Downgrade drops the two tables and the column. Migration checks: `alembic upgrade head`, `downgrade base`, `upgrade head`,
`alembic check`, all against PostgreSQL with PostGIS. Run on a scratch database on 2026-12-26 (head `30a380b`): passed. The load measurements used a copy of the restored
catalogue migrated from `0011` to `0012` (`measurements.md`, environment).

## Added in 0003

| Table / column | Notes |
|---|---|
| `deployment_marker` | Singleton `(id=1, mode)`. Written on first API start; a different `ROVA_MODE` is refused |
| `data_sources.is_simulated` | True only for the demo simulation source. Live leak check requires zero |
| `media_uploads` | owner, purpose (footprint / local_awareness), storage key, re-encoded JPEG dimensions/size/SHA-256, status (pending_review / approved / rejected / removed), reviewer. Cascades on account deletion |
| `footprints.photo_upload_id`, `footprints.flag_count`, `local_awareness_reports.photo_upload_id` | FK `ON DELETE SET NULL` |
| `footprint_flags` | `(footprint_id, user_id)` PK, reason. 3 flags → hidden pending review |

Deletion: media rows cascade with the account, and `delete_account` removes the photo files from storage after
the commit (tested).
