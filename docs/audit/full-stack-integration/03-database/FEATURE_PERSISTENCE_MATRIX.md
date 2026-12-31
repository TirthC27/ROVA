# Feature persistence matrix

Agent C. Server-side persistence at snapshot `21b66d1`. `FEAT` IDs are the preliminary registry IDs. Android caches and preference stores are listed only where their existence is obvious from file names; their behaviour is Agent A's scope. "Verified" column: **R** runtime, **S** static.

| Feature | Data origin | Server storage | Written by backend | Read back | Updates persist | Delete side effects | Duplicates | History | Verified |
|---|---|---|---|---|---|---|---|---|---|
| FEAT-001 to 004 Start, onboarding, sign-in, account setup | Google identity, user input | `users`, `auth_identities`, `auth_sessions`, `refresh_tokens`, `used_id_tokens` | Yes | Yes (`/me`, refresh) | `display_name`, `onboarding_completed_at` | Account delete cascades | Identity unique per provider and subject | Revoked sessions kept | S, R (session creation and deletion) |
| FEAT-005 Explore | Catalogue importer; saves and footprints; crowd cache | `destinations`, `destination_photos`, `places`, `wishlist_items`, `footprints`, `crowd_conditions`, `besttime_venues`, `user_preferences` | Catalogue by importer; a signed-in GET may insert default preferences | Yes | n/a | Inactive rows disappear | Cross-source duplicates possible (FINDING-1507) | n/a | R |
| FEAT-006 Quiet Nearby and crowd | Contributors, authorized sources, BestTime | `crowd_*`, `besttime_*`, `sensitive.*`, `crowd_alert_subscriptions` | Yes (jobs, presence, readings, provider cache) | Yes | Conditions overwritten | Destination cascade; consent revocation deletes alerts, observations, presence | Unique keys on observations, events, alerts | Aggregates 400 days; no provider history | S (R for quiet query) |
| FEAT-007 Offline maps | Packaging command | `map_regions`, `map_packages`, `map_package_assets` | Admin or packaging only | Yes | Versioned | Package cascade | Unique (region, kind, version) | Retired versions kept | S; no packages exist after migration |
| FEAT-008 Search | Catalogue | `places`, `destinations` | No search history stored | Yes | n/a | n/a | n/a | n/a | R (name only, FINDING-1517) |
| FEAT-009 Local Awareness | Users | `local_awareness_reports`, `_votes`, `_flags`, `_categories`, `media_uploads` | Yes | Yes | Votes upsert | Author delete removes tip; photo remains reachable (FINDING-1501) | Duplicate posts without key (FINDING-1511) | Expired rows kept | R |
| FEAT-010 Community Footprints and points | Users | `footprints`, `footprint_reactions`, `footprint_flags`, `media_uploads`, `points_ledger` | Yes | Yes, **500 for inactive destinations** (FINDING-1500) | Patch persists | Delete reverses the point; photo remains reachable; counters drift on account delete (FINDING-1510) | FINDING-1511 | Ledger append-only | R |
| FEAT-011 Hidden Gems (deferred) | Admin curation | `destinations.is_hidden_gem` | Admin patch | Yes | Yes | n/a | n/a | Audit events | S; see `TMP/hidden-gems/C.md` |
| FEAT-012 Destination details and map | Importer | `destinations`, `destination_photos`, `destination_osm_refs`, `data_sources` | Importer | Yes | Importer upsert | Soft deactivate | OSM identity unique | No content history | S, R (queries) |
| FEAT-013 3D terrain | Packaging command | `map_packages` (`terrain_3d`, Plus) | Packaging | Yes | Versioned | - | - | - | S |
| FEAT-014 Profile | User input | `users.display_name` only | Yes | Yes | Yes | Account delete | n/a | none | S (FINDING-1502) |
| FEAT-015 Wishlist | User | `wishlist_items` (client also has `WishlistDao`, `PendingMutationDao`) | Yes | Yes, delta sync with tombstones | Yes | Unsave tombstones; inactive destination shows as null (FINDING-1508) | Prevented by primary key | Tombstones kept | R |
| FEAT-016 Notifications | Backend jobs | `notifications`, `notification_preferences`, `push_tokens`, `push_deliveries` (client has `NotificationDao`) | Yes | Yes | Read state, preferences | Account delete | Unique dedupe keys | Never purged | S |
| FEAT-017 Settings and privacy | User | `user_preferences`, `user_consents`, `audit_events` | Yes | Yes | Yes | Delete leaves support text and cached bodies (FINDING-1509) | One row per purpose | Consent changes audited | R (consent, delete) |
| FEAT-018 Help and support | User | `support_requests` | Yes | Export only; nothing delivers it (FINDING-1521) | Status never updated | Kept after account deletion | Possible without key | Kept | R (write), S |
| FEAT-019, 020 Plus, Trip Pass, subscriptions | Google Play | `plans`, `plan_provider_products`, `purchases`, `billing_events`, `entitlements` | Yes | Yes | Reconciliation | Purchases retained, unlinked | Unique token and event id | Billing ledger | S |
| FEAT-021 Creator programme and rewards | User, admin | `creator_*`, `referral_attributions`, `points_ledger`, `reward_*` | Yes | Yes | Yes | All removed with account | Unique constraints and request keys | Ledger, reward events | R (cascade), S |
| FEAT-022 Debug tools | Demo seed | demo rows | Demo mode only | - | - | Reset truncates | - | - | R (seed) |

## Not persisted or absent

| Item | State |
|---|---|
| Public community profiles, travel post entity, comments, follows, likes, multiple images per post | No tables (FINDING-1502, FINDING-1503) |
| Local Experiences | No tables; excluded from the product (`docs/android/EXCLUDED_FEATURES_CHECKLIST.md:5`) |
| Search history, recently viewed | No server tables |
| Travel intent, itineraries, bookings | No tables (future scope) |
