# Local data and caching (Android)

Owner: Kiro Local. This file covers lane C (`core/database`, `core/datastore`, `core/security`) and lane D (`core/maps` offline package database). Document every table, preference key and cache rule here in the same commit as the schema change.

## Stores

| Store | Module | Contents | Backup | Status |
|---|---|---|---|---|
| Room `rova-cache.db` | core/database | API caches with fetched-at and valid-until, wishlist, pending-mutation queue, notification inbox cache | Excluded | NOT_STARTED |
| Room offline maps DB | core/maps | Offline package records (region, version, checksum, path, state, bytes) | Excluded | NOT_STARTED |
| DataStore preferences | core/datastore | Visual theme, appearance, onboarding/setup progress, consent flags, last manual area | Included (no secrets) | NOT_STARTED |
| Encrypted token store | core/security | Access and refresh tokens (Tink AEAD with an Android Keystore master key) | Excluded | NOT_STARTED |
| Offline map package files | core/maps | `files/offline_maps/<region>/<version>/...` | Excluded | NOT_STARTED |

## Rules

- Cached data is always shown with its server `as_of` time. Nothing falls back to fabricated data.
- Pending mutations are queued only for operations whose contract supports idempotent retry (wishlist add/remove).
- Logout clears tokens, caches and the pending queue. Account deletion also clears preferences.
- Offline map packages survive logout. They are user-owned downloads. Deleting the account removes them.
