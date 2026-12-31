# Handoff: Workflow 2, database seeding and initial content population

Written by Agent K (audit Workflow 1, Phase 6). This file is meant to be enough to start Workflow 2 without the original conversation. Nothing was seeded by the audit.

## 1. Context

| Item | Value |
|---|---|
| Product | ROVA: travel discovery and crowd avoidance. Native Android (Kotlin, Compose) and FastAPI with PostgreSQL/PostGIS |
| Audited commit | `21b66d148f5c474e3d59be78e90ea65ceed542bf` (`main`). Audit files are on branch `audit/full-stack-integration`, not merged or pushed |
| Project sequence | Workflow 1 audit (done) → **Workflow 2 seeding** → Workflow 3 integration implementation → Workflow 4 final validation |
| Product-owner goal | About 100 initial profiles with travel posts, destination images and community content, so the first user does not see an empty app |
| Audit verdict on seeding | **NOT READY** (`DATABASE_SEEDING_READINESS.md`) |
| Hidden Gems | UNDER DEVELOPMENT — INTENTIONALLY DEFERRED. Do not seed it (`HIDDEN_GEMS_DEVELOPMENT_STATUS.md`) |

Product rules from the owner: separate genuine contributors, editorial profiles and clearly identified demonstration content. Never present synthetic users as travellers. Never fabricate crowd observations, reviews, verified visits, engagement metrics or location histories.

## 2. Outstanding decisions (get these first)

| ID | Decision | Options | Recommendation |
|---|---|---|---|
| D1 | What the initial content is | (a) editorial destination content only; (b) (a) plus labelled editorial tips from editorial accounts; (c) public profiles and travel posts (new scope, XL) | (a) first. It is truthful and needs no schema change |
| D2 | Launch areas | Named list with a `places` id or boundary each | Curated data so far targets Goa (North Goa, South Goa, Kushavati); the first market is India |
| D6, D8 | Creator terms; Terms, Privacy and consent versions | Publish texts | Needed before any public content |
| D9 | Hosting and image storage | Needed only for ROVA-owned images (B0-7) | |
| D12 | Open branches (PRs #11, #13, #14, `android/initial`) | Merge or discard | Decide before Workflow 3; re-check whether any branch changes the schema before loading |

Also confirm: owner approval to enable `ROVA_WIKIDATA_INGESTION_ENABLED` (live HTTP to free public services), and access to the private catalogue dump.

## 3. Starting state of the database

- 13 Alembic migrations in `backend/migrations/versions/`. A migrated empty database has reference data only: 41 destination categories, 3 Local Awareness categories, 3 plans, the creator programme row and 4 reward items. No places, destinations, photos or timezones.
- The canonical catalogue is a data-only dump (`rova_catalogue_2026-12-26.dump`, 1.64 GiB, sha256 `6b9c2fa9…1af79db5`) in the private repository `TirthC27/ROVA-DEV-DATA`, release `catalogue-2026-12-26`. It holds 176,141 places, 1,199,311 destinations in 14 countries, 71,538 timezone parts and **0 photos**. Restore guide: `docs/backend/DATABASE_RESTORE.md`. The audit did not download or restore it (TEST-1522, TEST-3008 BLOCKED).
- Restoring keeps destination UUIDs stable. Re-importing from OpenStreetMap gives new UUIDs.

## 4. Entities: supported and missing

| Content | Supported | Table or route | Notes |
|---|---|---|---|
| Destinations, places, timezones | Yes | `destinations`, `places`, `timezone_areas` | Import only |
| Destination descriptions with source | Yes | `destinations.description`, `description_source_id` | Wikidata CC0 or ROVA text |
| Photos with licence, order, attribution | Yes, external URLs | `destination_photos` (`url`, `thumbnail_url`, `author`, `license_name`, `attribution_text` required; unique `(destination_id, source_id, source_ref)`) | Android shows a photo only with a credit |
| Opening hours | Yes | `opening_hours`, `hours_source_id` | Do not set `hours_verified_at` for unchecked OSM values (FINDING-1006) |
| Offline map packages | Yes | region registry via `backend/scripts/build_region_maps.py` | Needs `pmtiles` |
| Editorial tips | **No** | `local_awareness_reports` | No editorial marker; 30-day expiry (FINDING-1503) |
| Community footprints by editorial authors | **No** | `footprints` | Community visibility requires `location_verified = true` |
| Account type, handle, bio, avatar, interests | **No** | `users` has `display_name` only | FINDING-1502 |
| Posts, multiple user images, comments, follows | **No** | none | New scope (FINDING-508) |
| Seed provenance and idempotency for user content | **No** | none | FINDING-1504 |
| Licence record for user or ROVA-hosted media | **No** | `media_uploads` (API host local disk) | FINDING-1505, FINDING-1016 |

## 5. Database prerequisites (roadmap batch B0)

| Task | Work | Needed for | Findings |
|---|---|---|---|
| B0-0 | Record D1 and D2 | all | 3002 |
| B0-1 | Restore catalogue and timezones; run `verify_catalogue.sql` | all | 1518 |
| B0-2 | Enrich existing OSM destinations by `wikidata=` link; never insert destinations; dry run with per-area counts | all | 3000, 1507 |
| B0-3 | Stop labelling parsed OSM hours as verified | all | 1006 |
| B0-4 | `account_type` (`user`, `editorial`, `demo`) and `source_id`/`source_ref` on users, footprints, tips, media, exposed in the API | (b), (c) | 1502, 1504 |
| B7-1 | Android editorial label (must ship before editorial items are visible) | (b) | 1503, 508 |
| B0-5 | Editorial items community-visible with `verified = false`, own validity rule | (b) | 1503 |
| B0-6 | Seed command | (b), (c) | 1504, 1515 |
| B0-7 | Image host and licence fields | only ROVA-owned images | 1505, 1016 |
| B0-8 | Map packages per launch area | Offline Maps tab | 3003 |
| B0-9 | Terms, Privacy, policy version, creator terms | any public content | 1024, 502, 503 |

Task detail, acceptance criteria and rollback: `13-roadmap/IMPLEMENTATION_BATCHES.md`. Then run B1-1 (load enrichment), B1-2 (tips, only under (b)) and B1-3 (verify).

**Do not use:** `app.demo.seed` (truncates tables and refuses live, `backend/app/demo/seed.py:127-150`); the public APIs (they need a Google identity and a device fix at the place, so seeding through them means faking locations); the admin API (no route creates tips, profiles or photos).

## 6. Content requirements per launch area

Figures are estimates from page and card sizes in source, not measurements.

| Content | Target | Rules |
|---|---|---|
| Destination catalogue | All OSM venues in the area (Goa validation region: 550) | Importer output; checksums |
| Descriptions | Every destination that can appear first (nearest to each area centre and popular places); all with a Wikidata link first | Each has a named source; no invented facts |
| Photos | At least 1 credited photo for the same set; 3 to 5 for the most opened places | Free licence only; author and attribution present; URL reachable |
| Opening hours | Only where a source exists | |
| Map package | 1 2D package per area | Terrain only if Plus terrain is sold (it is not built) |
| Editorial tips, only under D1 (b) | About 5 current tips per area across transport, expenses and food. Free users see the 5 newest, before the category filter | Labelled editorial; validity rule that does not fake recency |
| Help answers | 7 topics | No model holds answers today (FINDING-2013) |
| Legal documents | 1 set | Replace the `pending-b13` version |

Prioritise by proximity: Explore, favourites and Quiet Nearby consider only the 200 nearest destinations (FINDING-1506).

## 7. Target initial profile population

About 100 profiles is **neither supported nor a meaningful size**:

- `users` has no profile fields or account type, and there are no posts.
- Profiles are invisible: the only place another user's name appears is the Local Awareness author line. Community footprints are anonymous.
- Screens cap content per area (5 tips, 3 alternatives, 3 carousel places, 6 related places), so size per area.

Under (a) create no profiles. Under (b) create one editorial account per editorial voice (for example one per region), never travellers. Under (c) ~100 public profiles need new schema, API, screens, privacy review and moderation before any load. Editorial accounts never save places, react, vote, flag, record footprints or crowd data, or earn points.

## 8. Content relationships and load order

1. Catalogue and timezones (restore refuses a database that already has destinations).
2. `data_sources` rows for each editorial source (Wikidata, Wikimedia Commons, ROVA editorial), with licence and attribution text.
3. Descriptions and photos keyed by destination id and `(source_id, source_ref)`; `position` 0 is the primary photo.
4. Map packages per area.
5. Only under (b): editorial accounts, then tips that reference existing destinations or places. Account deletion cascades to an account's content, so decide whether editorial content is owned by an account or a data source.

Destination references must resolve against the loaded catalogue; fail the batch on any miss.

## 9. Image requirements

- Commons photos: store external `url` and `thumbnail_url` (1280 px). No ROVA storage needed. Whether direct loading at production volume meets Wikimedia's terms was not checked.
- ROVA-owned images: object storage or a CDN path, never the API host disk; card and hero sizes; licence and photographer recorded; EXIF and GPS removed.
- Do not route seed images through `POST /media`: that stores them on one host's disk without a licence record.
- Removed user media currently stays publicly downloadable (FINDING-1501); fix before relying on removal.

## 10. Environment restrictions

- Never run the demo seed against live.
- Keep BestTime disabled. No seeding step may call a paid provider.
- Run the Wikidata job only in the target environment, with owner approval of its flag.
- No production credentials in the repository or in logs.
- Seed code refuses a database whose demo/live marker it was not told to target.
- Use a disposable database with synthetic fixtures for development of the seed tools.

## 11. Validation after each load (per area)

| Check | Pass condition |
|---|---|
| Active destinations; share with description; share with a credited photo | Reported and accepted by the owner |
| Photos without author or licence | 0 |
| Duplicate destinations created by enrichment | 0 |
| Rows written by the seed to `wishlist_items`, `footprints`, `footprint_reactions`, `local_awareness_votes`, `crowd_*`, `sensitive.*` | 0 |
| `backend/scripts/verify_no_demo_data.py` and deployment marker | Clean; `live` |
| `GET /explore`, `/quiet-nearby?fetch=cache`, `/destinations/{id}`, `/maps/regions` for each area centre | Answer with content |
| Paid provider calls | 0 |
| Re-running the load | 0 changed rows |

The dry run must report the same counts before anything is written.

## 12. Safe rollback

1. Take a database backup before each load.
2. Every seeded row carries a `data_sources` id and `source_ref`. Roll back one batch by deleting that source's rows in one transaction; no cascade into user data.
3. For ROVA-hosted images, delete the objects too.
4. Migration downgrades fail on a populated database (FINDING-1514). Treat restore-from-backup as the rollback for schema changes after data exists.

## 13. What will stay empty even after seeding

Crowd levels (no source by default, FINDING-1002), crowd predictions, Nearby Favourites and the Quiet Nearby hero (need 3 real savers), community summaries, and genuine Community Footprints. Never fill these by seeding. Explore also shows no destination cards at this commit (FINDING-510).

## 14. Sources

`06-data-readiness/` (audit, matrix, requirements, blockers), `03-database/` (schema, migrations, geospatial), `DATABASE_SEEDING_READINESS.md`, `UNRESOLVED_DECISIONS.md`, `MASTER_FINDINGS.json`.
