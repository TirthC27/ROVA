# Initial content requirements (Agent F)

Snapshot `21b66d1`. Requirements for Workflow 2, per launch area. Figures marked "estimate" are derived from page and card sizes in source (`SEEDING_READINESS_AUDIT.md` section 5), not measured on a populated database. Nothing here was created.

## 1. Content Workflow 2 may produce

| Content | Class | Per launch area (estimate) | Fields that must be filled | Validation |
|---|---|---|---|---|
| Destination catalogue | Open data (import) | All OSM venues in the area (Goa validation region: 550) | Existing importer output | `verify_catalogue.sql` checksums; per-area active count |
| Destination descriptions | Editorial (Wikidata CC0 or ROVA-authored) | Every destination that can appear in the first screens: the nearest places to each area centre and each popular place. Target: all destinations in the area that have a Wikidata link, then ROVA-authored text for the most visited places | `description`, `description_source_id` (a `data_sources` row naming the source) | No description without a source; no invented facts |
| Destination photos | Editorial (licensed) | ≥1 credited photo for the same set; 3 to 5 for the most opened places (the detail hero is a pager) | `url`, `thumbnail_url`, `width`, `height`, `author`, `license_name`, `license_url`, `attribution_text`, `source_id`, `source_ref`, `source_page_url`, `position` | Free licence only (importer rejects non-free); author and attribution present; image reachable |
| Opening hours | Source-backed only | Only where a source exists | `opening_hours`, `hours_source_id`; do not set `hours_verified_at` for unchecked OSM values (FINDING-1006) | Parser accepts the value; source recorded |
| Offline map packages | Operator build | 2D package per area; terrain only if Plus terrain is sold | Registry rows written by `build_region_maps.py` | `GET /maps/regions?q=<area>` returns it; SHA-256 matches |
| Help topic answers | Editorial | 7 topics (`support/router.py:51`) | No model holds answers today (FINDING-2013) | Product owner approval |
| Legal documents and policy version | Legal | One set | Replace `pending-b13` (FINDING-503) | Legal approval |
| Local Awareness editorial tips (only if the product owner chooses option (b)) | Editorial, labelled | 5 current tips spread across transport, expenses and food (free view shows the 5 newest, before the category filter) | All tip fields plus an editorial marker and a validity rule that does not fake recency | Prerequisites B0-4 to B0-6 in `SEEDING_BLOCKERS.md` |
| Hero reference place (only if the product owner chooses that fallback, FINDING-3001) | Editorial, labelled | 1 to 3 per area (carousel shows 3) | Needs a new field or table | Shown as ROVA's pick, never as a community favourite |

## 2. Content Workflow 2 must not produce

| Content | Why |
|---|---|
| Wishlist saves, footprint reactions, tip votes | Fabricated engagement; would also unlock Nearby Favourites and summaries falsely |
| Community footprints (`location_verified = true`) | Claims a visit that did not happen; the database requires it for community visibility |
| Crowd observations, conditions, aggregates, predictions, presence | Manufactured crowd intelligence |
| Points, referrals, purchases, entitlements | Financial and reward records |
| Accounts presented as travellers | Synthetic users must not appear as genuine travellers |
| Hidden Gems flags | Feature deferred; curation is a separate, later decision |

## 3. Relationships and load order

1. Catalogue and timezones (stable ids from the canonical dump; restoring refuses a database that already has destinations, FINDING-1518).
2. `data_sources` rows for every editorial source (Wikidata, Wikimedia Commons, ROVA editorial), with licence and attribution text.
3. Descriptions and photos, keyed by destination id and `(source_id, source_ref)`.
4. Map packages per area.
5. Only for option (b): editorial account(s) of type editorial, then editorial tips referencing destinations or places.
6. Verification report per area (section 4).

## 4. Post-seeding verification (per launch area)

- Active destinations; share with description; share with ≥1 credited photo; photos lacking author or licence (must be 0).
- Duplicate destinations created by enrichment (must be 0; FINDING-1507).
- Rows in `wishlist_items`, `footprints`, `footprint_reactions`, `local_awareness_votes`, `crowd_*`, `sensitive.*` written by the seed (must be 0).
- `verify_no_demo_data.py` passes and the deployment marker is `live`.
- `GET /explore`, `/quiet-nearby?fetch=cache`, `/destinations/{id}`, `/maps/regions` answered for each area centre; Quiet Nearby alternatives with photos counted.
- Paid providers stay disabled during seeding (no BestTime credit used).
