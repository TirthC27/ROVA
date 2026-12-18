# Local data and caching (Android)

Owner: Kiro Local. This file covers lane C (`core/database`, `core/datastore`, `core/security`) and lane D (`core/maps` offline package database). Document every table, preference key and cache rule here in the same commit as the schema change.

## Stores

| Store | Module | Contents | Backup | Status |
|---|---|---|---|---|
| Room `rova-cache.db` | core/database | API caches with fetched-at and valid-until, wishlist, pending-mutation queue, notification inbox cache, sync state. See "General cache (core/database)" below | Excluded | IMPLEMENTED (schema v2, Lane C-impl) |
| Room `offline-maps.db` | core/maps | Offline package records (region, version, checksum, path, state, bytes) and per-file download state. See "Offline maps (core/maps)" below | Excluded (needs the app's backup rules, A-MAP-06) | IMPLEMENTED |
| DataStore preferences | core/datastore | Visual theme, appearance, onboarding/setup progress, local crowd-contribution consent flag, last manual area. See "Preferences (core/datastore)" below | Included (no secrets) | IMPLEMENTED |
| Encrypted token store | core/security | Access and refresh tokens (Tink AEAD with an Android Keystore master key) | Excluded | Code from Lane C-data; owned by Lane C-session (Task 11) |
| Offline map package files | core/maps | `files/offline_maps/<regionId>/<version>/...`, staging in `files/offline_maps/.staging/` | Excluded (needs the app's backup rules, A-MAP-06) | IMPLEMENTED |

## Rules

- Cached data is always shown with its server `as_of` time (or its fetch time when the server sent none). Nothing falls back to fabricated or demo data.
- A copy served because the network failed is always presented as stale (ADR-A270).
- No table stores tokens or device coordinates. Results for the device location are cached under a fixed `device` key without the echoed origin and without distances (ADR-A271).
- Pending mutations are queued for the wishlist (add/remove) only. Notification read receipts are queued in the `notifications` table (`local_read_pending`).
- Logout (`DataCleanup.onSignedOut`, ADR-A273) clears every cached document, the wishlist, the pending queue, notifications, sync state and the in-memory indexes, and cancels the background sync. Tokens are cleared by `:core:session`. Preferences and offline map packages stay.
- Account deletion (`DataCleanup.onAccountDeleted`) also clears the preferences and deletes every offline map package through `OfflineRegionManager.delete`.
- Offline map packages survive logout. They are user-owned downloads. Deleting the account removes them.

## General cache (core/database)

Owner: Lane C-impl. Decisions: ADR-A270 to ADR-A277. Room database `rova-cache.db`, **version 2**, schemas exported to `android/core/database/schemas/` (`1.json`, `2.json`). `RovaCacheMigrations.MIGRATION_1_2` migrates version 1 installs and is covered by `RovaCacheMigrationTest` (`MigrationTestHelper` with the Android SQLite driver).

| Table | Key | Columns | Used by |
|---|---|---|---|
| `cached_documents` | `cache_key` (`<prefix>/<id>`), index on `key_prefix` | `payload_json` (response DTO as JSON), `fetched_at`, `as_of`, `valid_until` (server `stale_after`, or `generated_at + max_age_seconds`) | `CacheStore` / `CachedReads`; namespaces below |
| `wishlist_items` | `destination_id` | name, region name, cover photo URL, attribution, licence, alt text, thumbnail URL, author, category, category label, country code, hidden-gem flag (v2), `added_at` (server `updated_at` of the save), `pending_op` (`NONE`, `ADD`, `REMOVE`), `updated_at` | `WishlistRepository` (offline-first) |
| `pending_mutations` | `id`; unique `target_key` (v2) and `idempotency_key`; index on `next_attempt_at` | `type` (`wishlist.save`, `wishlist.remove`), `target_key` (`wishlist/<destination_id>`), `payload_json`, `idempotency_key`, `created_at`, `attempts`, `last_error` (short code such as `offline`, `http_503`), `next_attempt_at` | Wishlist replay (ADR-A274) |
| `notifications` | `id`, index on `created_at` | type (contract value, `unknown` for newer values), title, body, `created_at`, `read_at`, deep link, `local_read_pending`, `payload_json` (contract `data` primitives, v2) | `NotificationRepository`; pruned after 90 days |
| `sync_state` (v2) | `name` | `value`, `updated_at`. Names: `wishlist.sync_token`, `notifications.unread_count`, `notifications.fetched_at` | Wishlist delta sync, unread badge, offline inbox |

### Cache namespaces (`cached_documents.key_prefix`)

| Prefix | Keys | Content | User-scoped |
|---|---|---|---|
| `explore` | `place/<placeId>`, `device` | `ExploreResponse` (device copy without `origin` and distances) | Personalised (`public+`) |
| `search` | SHA-256 of type, `near` flag and lower-case query | First `SearchResponse` page | No |
| `destination` | `<destinationId>` | `DestinationDetail` (also used by Hidden Gem details and wishlist snapshots) | Personalised (`in_wishlist`) |
| `hidden-gems` | `place/<placeId>`, `device` | First `DestinationPage` page; deleted on `403` | Plus |
| `local-awareness` | `place/<placeId>/<categories>`, `device/<categories>` (`all` when unfiltered) | First `LocalAwarenessFeed` page | Personalised (`my_vote`, `is_mine`) |
| `footprints-community` | `destination/<id>/<sort>`, `place/<id>/<sort>`, `device/<sort>` | First `CommunityFootprintPage` page | Personalised (`my_reactions`) |
| `footprint-summary` | `<destinationId>` | `CommunitySummary` | No |
| `footprints-mine` | `first` | First `FootprintPage` page | Yes |
| `rewards` | `first` | First `Rewards` page (points wallet and creator rewards) | Yes |
| `map-regions` | SHA-256 of the lower-case query | First `RegionPage` page (no bbox queries) | No |
| `map-region` | `<regionId>` | `MapRegionDetail` | No |
| `notification-prefs` | `me` | `NotificationPrefs` | Yes |
| `profile` | `me`, `preferences` | `Me`, `Preferences` | Yes |
| `support` | `contact` | `ContactInfo` | No |
| `plans` | `IN`, `INTL`, `auto` | `PlansResponse` (display only; includes `billing_account_id`) | Yes |
| `creator` | `me`, `applications`, `referrals` | `CreatorMe`, `Application` list, first `ReferralStats` page | Yes |
| `crowd-alerts` | `list` | `AlertSubscription` list | Yes |

Never cached: crowd conditions, heatmap, predictions and Quiet Nearby (live data), `GET /destinations` (keyed by coordinates), map and terrain manifests (signed URLs), data exports, purchase verification. Every document is deleted on logout. Documents older than 7 days are treated as absent (`FreshnessPolicy.Default`).

### In-memory indexes

Not persisted, cleared on logout: loaded Local Awareness tips and community footprints (LRU, 500 each; ADR-A272) and destination summaries for wishlist snapshots (LRU, 500, without distances).

## Preferences (core/datastore)

Preferences DataStore file `files/datastore/rova_preferences.preferences_pb` (`RovaPreferencesDataSource`). Keys: `visual_theme`, `appearance`, `crowd_contribution_consent`, `intro_completed`, `name_confirmed`, `theme_chosen`, `permissions_explained`, `manual_area_id`, `manual_area_name`, `manual_area_parent_name`, `manual_area_center_lat`, `manual_area_center_lng`, `manual_area_bounds_south/west/north/east`. The manual area is the server-provided area the user picked, never a device location. A corrupted file is replaced with defaults. `ProfileRepository.setConsent(LOCATION_CONTRIBUTION, …)` keeps `crowd_contribution_consent` aligned with the server (ADR-A279). Cleared only on account deletion.

## Offline maps (core/maps)

Owner: Lane D. Decisions: ADR-A009, ADR-A300 to ADR-A303. Identical in DEMO and LIVE; the two modes have separate app sandboxes, so their packages never mix.

### Room database `offline-maps.db` (version 1, schema exported to `android/core/maps/schemas/`)

| Table | Key | Columns | Notes |
|---|---|---|---|
| `offline_packages` | `key` = `<regionId>@<version>`; unique (`region_id`, `version`) | region id and name, version, package id, format, tile type, min/max zoom, `state` (QUEUED, DOWNLOADING, PAUSED, VERIFYING, INSTALLED, FAILED, UPDATE_AVAILABLE), `bytes_downloaded`, `total_bytes`, tiles `sha256`, attribution, licence name/URL, region bounds, `local_path` (install dir once INSTALLED), `installed_at`, `failure_reason`, `latest_version`, created/updated times | Up to two rows per region during an update: the installed one keeps rendering until the new one is installed |
| `offline_assets` | (`package_key`, `install_path`), cascade delete | role, signed URL and its expiry, size, SHA-256, content type, `bytes_downloaded`, `verified` | Signed URLs are refreshed from a new manifest when they expire. They are never logged |

No personal data and no user location are stored; region bounds come from the public region catalogue.

### Contract 0.3.0 file layout (Agent 1 batch 3, 2026-12-18; no Room schema change)

- `files/offline_maps/<regionId>/<version>/tiles.pmtiles` plus `shared.refs` (one `installPath=sha256` line per shared asset).
- `files/offline_maps/.shared/<sha256>/` holds each shared asset once: `style-light.json`, `style-dark.json`, `glyphs.zip` (unpacked to `glyphs/<fontstack>/<range>.pbf`), `sprites.zip` (unpacked to `sprites/light|dark[.json|.png|@2x.*]`). A `.ready` marker is written last; the directory is assembled in `.shared/.tmp-*` and renamed in one step.
- A second region with the same shared sha256 values downloads only its tiles. Shared directories that no `offline_assets` row references are removed on delete, cancel and process-start recovery.
- Archives are unpacked by `SafeUnzip`: entry names must be safe relative paths and their canonical target must stay inside the destination (zip-slip), with caps of 50,000 entries and 512 MiB. A violation fails the download with `invalid_archive`.
- The offline style is the shared `style-light.json` with `{ROVA_TILES}`, `{ROVA_GLYPHS}` and `{ROVA_SPRITE}` replaced by local `pmtiles://file://` and `file://` URLs at render time. The dark style is stored but not yet selected (the resolver has no appearance input).

### Files

| Path | Content |
|---|---|
| `files/offline_maps/<regionId>/<version>/tiles.pmtiles` | Verified PMTiles v3 archive, read by MapLibre through `pmtiles://file://` |
| `…/<version>/style.json`, `glyphs/<path>`, `sprite/<path>` | Optional package assets (contract roles `style`, `glyphs`, `sprite`; placement from `details.path`) |
| `files/offline_maps/.staging/<regionId>/<version>/*.part` | Downloads in progress. Renamed to `<version>/` in one step after every SHA-256 matches |
| `files/offline_maps/.trash/` | Directories being deleted (rename first, then delete) |

Region IDs, versions and asset paths come from the server and are validated as safe path segments before any file is created.

### Rules

- Free storage is checked before a download starts and again before each run (package size plus the larger of 32 MiB and 5 %). `ENOSPC` during a transfer fails the package with `insufficient_storage` and keeps the verified-so-far bytes for a retry.
- A checksum mismatch deletes the partial file and marks the package FAILED; nothing is installed.
- Progress values are bytes actually written to disk.
- Interrupted downloads resume from the partial file length after process death (WorkManager re-runs the job; recovery re-enqueues with KEEP); orphaned directories without a database row are removed at start-up.
- Installed packages never expire (free 2D, docs/backend/OFFLINE_ENTITLEMENTS.md). An update replaces the old version only after the new one is installed. Delete removes every version and its files.
