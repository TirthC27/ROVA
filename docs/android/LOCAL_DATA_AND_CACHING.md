# Local data and caching (Android)

Owner: Kiro Local. This file covers lane C (`core/database`, `core/datastore`, `core/security`) and lane D (`core/maps` offline package database). Document every table, preference key and cache rule here in the same commit as the schema change.

## Stores

| Store | Module | Contents | Backup | Status |
|---|---|---|---|---|
| Room `rova-cache.db` | core/database | API caches with fetched-at and valid-until, wishlist, pending-mutation queue, notification inbox cache | Excluded | NOT_STARTED |
| Room `offline-maps.db` | core/maps | Offline package records (region, version, checksum, path, state, bytes) and per-file download state. See "Offline maps (core/maps)" below | Excluded (needs the app's backup rules, A-MAP-06) | IMPLEMENTED |
| DataStore preferences | core/datastore | Visual theme, appearance, onboarding/setup progress, consent flags, last manual area | Included (no secrets) | NOT_STARTED |
| Encrypted token store | core/security | Access and refresh tokens (Tink AEAD with an Android Keystore master key) | Excluded | NOT_STARTED |
| Offline map package files | core/maps | `files/offline_maps/<regionId>/<version>/...`, staging in `files/offline_maps/.staging/` | Excluded (needs the app's backup rules, A-MAP-06) | IMPLEMENTED |

## Rules

- Cached data is always shown with its server `as_of` time. Nothing falls back to fabricated data.
- Pending mutations are queued only for operations whose contract supports idempotent retry (wishlist add/remove).
- Logout clears tokens, caches and the pending queue. Account deletion also clears preferences.
- Offline map packages survive logout. They are user-owned downloads. Deleting the account removes them.

## Offline maps (core/maps)

Owner: Lane D. Decisions: ADR-A009, ADR-A300 to ADR-A303. Identical in DEMO and LIVE; the two modes have separate app sandboxes, so their packages never mix.

### Room database `offline-maps.db` (version 1, schema exported to `android/core/maps/schemas/`)

| Table | Key | Columns | Notes |
|---|---|---|---|
| `offline_packages` | `key` = `<regionId>@<version>`; unique (`region_id`, `version`) | region id and name, version, package id, format, tile type, min/max zoom, `state` (QUEUED, DOWNLOADING, PAUSED, VERIFYING, INSTALLED, FAILED, UPDATE_AVAILABLE), `bytes_downloaded`, `total_bytes`, tiles `sha256`, attribution, licence name/URL, region bounds, `local_path` (install dir once INSTALLED), `installed_at`, `failure_reason`, `latest_version`, created/updated times | Up to two rows per region during an update: the installed one keeps rendering until the new one is installed |
| `offline_assets` | (`package_key`, `install_path`), cascade delete | role, signed URL and its expiry, size, SHA-256, content type, `bytes_downloaded`, `verified` | Signed URLs are refreshed from a new manifest when they expire. They are never logged |

No personal data and no user location are stored; region bounds come from the public region catalogue.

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
