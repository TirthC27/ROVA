# Seeding readiness audit (Agent F)

Phase 2, snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Audit only: no content was created or inserted anywhere. The probes in this report ran against the disposable database `rova_audit_f` with synthetic `TEST` rows, which were discarded when the tool call ended. Hidden Gems (FEAT-011) is UNDER DEVELOPMENT, INTENTIONALLY DEFERRED; its seeding needs are listed separately in section 9 and are not counted as gaps.

Inputs: Phase 1 reports in `01-frontend` to `04-product`, each material conclusion re-checked against source (paths below). Runtime evidence: TEST-3000 to TEST-3007 (8 probes, all matched the statically predicted behaviour) in `.agents/tasks/rova-full-stack-audit/tests/F.json`, raw values in `TMP/F/probe_results.jsonl`. Not run: catalogue baseline restore (TEST-3008, BLOCKED, private dump) and Android rendering (TEST-3009, BLOCKED, no SDK).

## 1. Answer in brief

| Question | Answer |
|---|---|
| Can the schema hold ~100 initial profiles with travel posts and images? | **No.** Only bare account rows can be stored: `users` has `display_name` (60), `status`, `market`, `onboarding_completed_at` (TEST-3007). There is no handle, bio, avatar, interests, account type, post entity, multiple images or public profile, and no Android screen shows another user's profile (FINDING-1502, 1015, 508, 2008). |
| Where would 100 seeded profiles be visible? | Only as the author display name on Local Awareness tips. Community footprints are anonymous by contract (TEST-3003: no author field in the feed item). |
| Can editorial community content be seeded truthfully today? | **No.** A community-visible footprint must have `location_verified = true` (`ck_footprints_community_requires_verified`, rejected in TEST-3007; FINDING-1503). Local Awareness tips carry `location_verified` and expire after 30 days (TEST-3005). |
| Is 100 profiles the right target? | It is not derived from any screen. What the app displays is bounded per area, not per profile: 5 tips per area for free users, a 100-item footprint page, 3 Quiet Nearby alternatives, 3 carousel places, 6 related places (section 6). The useful target is per-launch-area content, and the launch areas are not defined (FINDING-3002). |
| What does the first real user see? | On a fresh live database: nothing in any discovery surface (TEST-3000). After restoring the catalogue baseline: destinations without any photo or description (FINDING-3000), Quiet Nearby without a hero (FINDING-3001), no crowd data (FINDING-1002), empty Local Awareness, Community Footprints and Offline Maps. Details in `EMPTY_EXPERIENCE_AUDIT.md`. |
| How can content be inserted? | Catalogue: existing controlled import (`restore_catalogue.sh` or the venue pipeline). Photos and descriptions: a controlled enrichment import (the existing Wikidata job needs OSM-aware matching first). Editorial community content: only through a dedicated future seed command, after schema prerequisites. Current public APIs are unsuitable (section 8). |

## 2. Content-model support (spec §16 list)

Verified against source; "S" statically verified, "R" runtime verified in this phase or in Phase 1 (test ID given).

| Capability | Support | Evidence |
|---|---|---|
| Contributor profiles | Account rows only; no public profile | `backend/app/domains/users/models.py:29-43`; TEST-3007 (R) |
| Editorial profiles | No account-type marker | same; FINDING-1502 |
| Names | `users.display_name` varchar(60) | `users/models.py:32` |
| Usernames / handles | No | FINDING-1502 |
| Profile photos | No; media purpose is `footprint` or `local_awareness` only | `backend/app/domains/media/router.py:32,55` |
| Bios | No | FINDING-1502 |
| Travel interests | `user_preferences.travel_theme` beach or mountain only | `users/models.py:57,65` |
| Destination associations | Footprints and tips reference `destination_id`; saves in `wishlist_items` | `engagement/models.py:41-76`, `discovery/models.py:235-262` |
| Community posts | No post entity. Closest: footprint (review ≤100 characters on create, 200 on edit, tags, sticker, one photo) and Local Awareness tip (title 60, body 80 on create, one photo) | `engagement/schemas.py:31-47`, `discovery/schemas.py:291-306` |
| Captions | Footprint `review`, tip `title`/`body` | same |
| Post images | One photo per footprint or tip (`photo_upload_id`) | `engagement/models.py:52`, `discovery/models.py:248` |
| Multiple images, image ordering | No for community content. Yes for destination photos (`position`) | `discovery/models.py:199-218`; `discovery/service.py:142-152` orders by position, id |
| Destination tagging | Footprint `destination_id` (required), tip `destination_id` optional | as above |
| Geographic associations | Destination point (geography 4326), tip location snapped to about 110 m, `place_id` | `discovery/models.py:243-244` |
| Travel categories | 41 destination categories (migration data), 3 tip categories, 6 footprint experience tags | DATABASE_INVENTORY; `engagement/models.py:23` |
| Content timestamps | `created_at`, footprint `visited_at` (exposed as date only), tip `valid_until` | `engagement/schemas.py:72-86` |
| Visibility rules | Footprint `private`/`community`; community requires verified visit and `community_sharing` consent | `engagement/models.py:63-69`, `engagement/router.py:241-266` |
| Moderation | Footprint and tip status columns, 3 flags hide an item, admin moderation routes; media `pending_review` until approved | `admin/router.py:765,803`; `media/service.py:86` |
| Ownership | `user_id` / `author_user_id` with cascade on account deletion | `engagement/models.py:43`, `discovery/models.py:238` |
| Image licensing and attribution | Destination photos: author, licence, attribution NOT NULL. User media: none | `discovery/models.py:199-218`; FINDING-1505 |
| Content removal | Owner delete, moderation `removed`; photo stays public after removal (FINDING-1501, R) | |
| Feed pagination | Cursor (tips, saves) or offset cursor (community footprints) | `engagement/router.py:412-451`, `local_awareness.py:189-211` |
| Feed ranking | Footprints: recent (Android default), nearby, discoveries; tips: newest first | `engagement/router.py:376,402-417`; `FootprintViewModels.kt:101` |
| Empty feed fallback | Server returns empty lists with availability reasons; no fallback content | TEST-3000, 3002 (R) |
| Content reporting | Footprint and tip flags in the API; Android cannot report footprints (FINDING-539, 2006) | |

## 3. Destination catalogue completeness

| Field | Model | Live source | State for a launch user |
|---|---|---|---|
| Name | `destinations.name` | OSM | Present for all catalogue venues |
| Alternative / local names | `alt_names`, `localized_names` | OSM | Stored, not searched (FINDING-1517) |
| Description | `description` + `description_source_id` | Wikidata only | **0 in the OSM baseline** (FINDING-3000) |
| Category | `category` FK, 41 codes | OSM rules | Present |
| Coordinates | `location` geography point | OSM | Present; 0 null locations in the rebuild |
| Address | `locality`, `admin_region`, `place_id`; no street address | OSM boundaries | Region 100 % for India, locality 36.5 % (COVERAGE_REPORT.md attribution table) |
| Images | `destination_photos` | Wikimedia Commons only | **0 in the baseline** (DATABASE_RESTORE.md:18) |
| Opening hours | `opening_hours` (strict-subset parse of OSM), `opening_hours_raw` | OSM | Sparse (Goa Wikidata+OSM set: 5 verified); parsed OSM hours are labelled verified (FINDING-1006) |
| Source references | `source_id`, `source_ref`, `source_url`, OSM type/id/version | OSM | Present |
| Crowd data | `crowd_conditions`, `besttime_*`, contributor aggregates | Providers, contributors | None by default (FINDING-1002); TEST-3002 `no_recent_data` |
| Quiet alternatives | Computed from nearest 200 | Derived | Only `unverified` without crowd data (TEST-3002) |
| Hidden Gem classification | `is_hidden_gem` | Admin curation | Deferred; none in live (section 9) |
| Local Experience classification | none | n/a | Excluded by `ROVA_UI/KIRO_LOCAL.md:31` (FINDING-1025, product decision open) |

The baseline lists 34,462 active venues for India and 550 for the Goa validation region (`docs/backend/venues/GOA_VALIDATION.md:16`). Counts per proposed launch area could not be measured because the dump is private (TEST-3008 BLOCKED).

## 4. The three classes of content

| Class | What belongs | Where it can live today | Rule |
|---|---|---|---|
| 1. Genuine contributor data | Saves, verified footprints, tips, votes, reactions, flags, crowd observations and presence, uploads from real signed-in users | Existing tables via the app | Only real users create it. Never seed, never back-date. |
| 2. Clearly identified editorial content | Destination descriptions and licensed photos; ROVA-authored practical tips or reference places; curated classifications | Destination fields and `destination_photos` support it now (with `data_sources` provenance). Editorial community items have no home: no provenance marker and the verified-visit constraint (FINDING-1502, 1503) | Shown with a visible "ROVA editorial" or source label; never shown as a traveller, never counted as community signal, never given reactions or verified flags |
| 3. Synthetic development and test fixtures | `app.demo.seed` accounts "(demo)", simulated crowds, demo purchases; `tests/factories.py` "TEST" rows | Demo databases only. `app/demo/seed.py:127-150` refuses non-demo mode, a database name without "demo", and a database stamped live. `app/core/mode.py:20-48` stops a live API that holds demo artefacts (verified by C, TEST-1512) | Never in production |

Never recommended: seeding saves to reach the favourites cohort, reactions or helpful counts, verified footprints, `visited_at` histories, crowd observations, conditions, predictions or presence. Each would show engagement or crowd intelligence that did not happen.

## 5. Is 100 profiles technically supported and sufficient?

Technically: 100 rows in `users` can be inserted (TEST-3007 inserted one without any sign-in identity), but they have no profile surface and cannot author community-visible content without claiming visits. So the target is **not supported** in the meaning the product owner intends.

Sufficiency was derived from what the screens consume, not assumed:

| Surface | Server rule (source) | Android consumption (source) | What fills it |
|---|---|---|---|
| Explore | `GET /explore`: nearest 200 within 25 km, limit 20 per section (`discovery/router.py:84,110`) | Sections are not rendered; hero plus 3 static entry cards (`ExploreScreen.kt:157-170`, FINDING-510) | Catalogue only; no profile content |
| Nearby Favourites (feeds Quiet Nearby hero) | ≥3 distinct users per destination (`config.py:147`; TEST-3004) | Hero = first favourite; carousel ≤3 (`QuietNearbyViewModel.kt:212-215,407-408`) | Real users only (FINDING-3001) |
| Quiet Nearby alternatives | Nearest 200 within 15 km, limit 10 (`crowds/router.py:440-441`) | Shows ≤3 (`MAX_ALTERNATIVES`, `QuietNearbyViewModel.kt:400`) | Catalogue plus photos; crowd from providers |
| Destination detail | Up to 6 related within 25 km, same similarity group (`discovery/service.py:279-282`) | Related row, photo pager | Catalogue plus photos and descriptions |
| Community summary | ≥3 distinct users (`engagement/router.py:463-475`) | Destination detail | Real users only |
| Community Footprints feed | 25 km radius, sort recent, page ≤100 (`engagement/router.py:375-377`) | Requests limit 100, load more (`CommunityRepositories.kt:200-206`) | Verified visits only; anonymous |
| Local Awareness | 5 newest per area for free and signed-out users, before the category filter; 30-day validity; 25 km or place boundary (`local_awareness.py:59,142-187`; TEST-3005) | Requests limit 50 (`CommunityRepositories.kt:101-107`) | Tips from authors with a device fix within 5 km |
| Search | Name match, offset cap 200 (`discovery/router.py:356-370`) | Auto load more | Catalogue |

Consequences:

- **Per area, the visible community ceiling is small.** A free user sees at most 5 tips per area, and a category filter can show fewer (FINDING-1023). Anything beyond 5 current tips per area is visible only to Plus users.
- **Profiles are invisible.** The number of profiles changes nothing a user sees except the tip author name.
- **The binding constraint is the number of launch areas.** If launch is Goa only (3 districts), 5 to 15 honest tips per district and full photo coverage of the most-shown destinations is a complete community-and-content seed, far below 100 profiles. If launch is "India" (34,462 venues), 100 profiles cannot populate it at all.
- **Deduplication.** Footprints have no duplicate guard without an Idempotency-Key (FINDING-1511); destinations from Wikidata duplicate OSM rows (FINDING-1507). A seed must deduplicate by stable source keys.

Conclusion: 100 profiles is neither supported nor a meaningful sizing target. Size Workflow 2 per named launch area (`INITIAL_CONTENT_REQUIREMENTS.md`).

## 6. Insertion route

| Route | Usable? | Why |
|---|---|---|
| Current public APIs | **No** | Every write needs a Google-signed identity (demo identities are refused in live), consent, and a current device fix: footprints within geofence + accuracy (≤200 m) and ≤30 min old (`engagement/router.py:241-266`); tips within 5 km (`local_awareness.py:236-242`). Rate limits: 10 tips per user per day, 20 uploads per day. Using them for seeding means faking device locations. |
| Admin API | **No for content** | `/internal/admin/*` can patch destinations, curate Hidden Gems, register data sources, moderate media, queue Wikidata ingestion (`admin/router.py:293-720`). No route creates editorial tips, profiles or photos. |
| Existing controlled import | **Yes for catalogue** | `scripts/restore_catalogue.sh` (canonical dump, stable venue ids, refuses a database that already holds destinations, FINDING-1518) or `scripts/venue_ingest.py` plus `timezones`. |
| Existing Wikidata/Commons job | **Not as is** | Disabled by flag; creates duplicates on an OSM catalogue (FINDING-1507). Usable after OSM-aware matching (FINDING-3000). |
| Demo seed (`app.demo.seed`) | **Never for production** | Truncates tables, demo-only, simulated sources. |
| Dedicated future seed command | **Required for editorial content** | Must provide what section 7 lists. Not implemented here. |

## 7. Future seeding system requirements

| Requirement | State today | Needed |
|---|---|---|
| Deterministic generation | Demo seed uses a fixed RNG seed; nothing for live | Content comes from reviewed source files (JSON/CSV in a private content repository), not generated |
| Stable IDs | Destinations stable only via the canonical dump (DATABASE_RESTORE.md); content tables have random UUIDs | Content keyed by `(source_id, source_ref)`; destination references by stable ROVA id or OSM object |
| Referential integrity | FKs exist; destination ids differ between dump and re-import | Resolve every destination reference against the loaded catalogue; fail the batch on any miss |
| Duplicate prevention, idempotency | Unique keys on destinations, places, photos only (FINDING-1504) | Unique `(source_id, source_ref)` on every seeded content table; upsert |
| Environment separation | Demo/live marker and leak check exist (`core/mode.py`) | Seed refuses unknown targets; editorial data uses a non-simulated `data_sources` row, so live checks still pass |
| Dry run, validation | Venue pipeline has dry run; nothing for content | Dry run prints per-area counts, missing references, licence gaps |
| Safe rollback | None for content | Delete by batch (`source_id`) in one transaction; no cascade into user data |
| Image storage, thumbnails | External URLs for destination photos; user media on local disk, 2048 px only, no thumbnail (FINDING-1016) | See `IMAGE_STORAGE_REQUIREMENTS.md` |
| Provenance, ownership | `data_sources` for catalogue and photos | Every editorial row names its source and an editorial owner account of type editorial |
| Post-seeding verification | `verify_catalogue.sql`, `verify_no_demo_data.py` | Per-area count report plus a check that no seeded row exists in genuine-signal tables (saves, reactions, verified footprints, crowd tables) |

## 8. Minimum seeding prerequisites (roadmap B0), separate from integration work

These must happen before Workflow 2 can seed anything beyond the catalogue. `SEEDING_BLOCKERS.md` lists the same work as product decisions PD-1 to PD-4 and prerequisites B0-1 to B0-9 (rows 1-2 here are PD-1 and PD-2, row 3 is B0-1, row 4 is B0-2, rows 5-8 are B0-4 to B0-7; B0-3 hours labelling, B0-8 map packages and B0-9 legal content are launch content prerequisites listed there). Items marked "only if (b)" apply only if the product owner chooses labelled editorial community content.

| # | Prerequisite | Type | Findings |
|---|---|---|---|
| 1 | Decide what initial content is: (a) editorial destination content only (descriptions, licensed photos, optional curated reference places), or (b) also labelled editorial community items, or (c) new profiles/posts scope | Product decision | 2008, 1015, 1502, 1503 |
| 2 | Name the launch areas | Product decision | 3002 |
| 3 | Load catalogue and timezones from the canonical dump (needs access to the private release) | Operations | 1518 |
| 4 | Make photo and description enrichment OSM-aware (match by `wikidata=` tag; never insert new destinations) and run it per launch area | Backend (small) | 3000, 1507 |
| 5 | Only if (b): account-type marker (`user`/`editorial`/`demo`) and content provenance on `users`, `footprints`, `local_awareness_reports`, `media_uploads`, exposed in the API so Android can label it | Schema + API | 1502, 1503, 1504 |
| 6 | Only if (b): let editorial items be community-visible with `verified = false` (constraint conditioned on provenance) and give editorial tips an explicit validity rule instead of 30-day expiry | Schema | 1503 |
| 7 | Only if (b): dedicated seed command with dry run, batch rollback and verification (section 7) | Backend tool | 1504 |
| 8 | Only if editorial images are ROVA-hosted: image host decision and licence fields for them | Infrastructure | 1505, 1016 |

Not seeding prerequisites (belong to integration, Workflow 3), although they decide whether seeded content is seen: Explore does not render destination sections (FINDING-510); Quiet Nearby hero fallback (FINDING-3001); pagination 500s (FINDING-1000); deactivated destinations break footprints (FINDING-1001/1500); photo removal (FINDING-1501); Android footprint report control (FINDING-539/2006); Android rendering of an editorial label (follows item 5).

Path (a) needs only items 1 to 4 and no schema change. It is the smallest, lowest-risk route that gives the first user imagery and descriptions without any synthetic traveller.

## 9. Hidden Gems seeding (separate, deferred)

Not counted in any total. Status UNDER DEVELOPMENT, INTENTIONALLY DEFERRED. Storage is one flag, `destinations.is_hidden_gem` (`discovery/models.py:83`, partial index `:138`); the only writers are the admin patch route (`admin/router.py:293-320`) and the demo seed (10 Goa places, `demo/seed.py:280-287`). No importer sets it, so live has none. A future completion would need: per launch area, curated destinations with a credited photo (the Android stack shows photos only with credit) and a description; curator, reason and date (not stored today); a decision on whether membership is visible to free users (it is returned in every `DestinationSummary`). Full notes: `.agents/tasks/rova-full-stack-audit/hidden-gems/F.md`. No Hidden Gems code was found to harm seeding or launch content.

## 10. Findings filed by F

| ID | Severity | Title | Blocks seeding |
|---|---|---|---|
| FINDING-3000 | P1 | Catalogue has no photos or descriptions; enrichment disabled and duplicates OSM | yes |
| FINDING-3001 | P1 | Community-signal surfaces empty for first users and cannot be seeded truthfully | no |
| FINDING-3002 | P2 | Launch geography undefined | yes |
| FINDING-3003 | P2 | Offline Maps empty until packages are built per area | no |

Phase 1 findings re-verified and relied on here (not duplicated): 508, 510, 511, 1002, 1006, 1015, 1023, 1501, 1502, 1503, 1504, 1505, 1506, 1507, 1511, 1518, 2008.

## 11. Not verified

- Real catalogue density, photo and hours coverage per area (private dump; TEST-3008 BLOCKED).
- Android rendering of the empty, unverified and photo-unavailable states (TEST-3009 BLOCKED).
- Whether the Wikimedia Commons URLs stored as `url`/`thumbnail_url` may be loaded directly by the app at production volume (Wikimedia's hotlinking terms were not consulted; HYPOTHESIS, see `IMAGE_STORAGE_REQUIREMENTS.md`).
- Any shared or production database (not contacted).
