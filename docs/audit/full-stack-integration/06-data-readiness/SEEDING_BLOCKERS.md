# Seeding blockers (Agent F)

Snapshot `21b66d1`. A blocker here is something that stops Workflow 2 from producing truthful initial content. The list separates **seeding prerequisites** (roadmap batch B0) from **integration work** (Workflow 3) that decides whether seeded content is visible but does not stop it being loaded.

## 1. Product decisions (must come first)

| ID | Decision | Options | Blocks | Findings |
|---|---|---|---|---|
| PD-1 | What initial content is | (a) editorial destination content only; (b) plus labelled editorial tips by editorial accounts; (c) new public profiles and posts scope | Everything beyond the catalogue | 2008, 1015, 1502, 1503 |
| PD-2 | Launch areas | Named list with boundaries | Sizing, enrichment, map packages, verification | 3002 |
| PD-3 | Quiet Nearby hero when there is no community signal | Honest fallback (nearest or ROVA's labelled pick) or accept an empty hero | Not seeding; decides whether option (b) needs a "reference place" content type | 3001 |
| PD-4 | Local Experiences in or out of launch | Confirm exclusion or reverse it | Only if reversed: a new content type | 1025 |

## 2. Seeding prerequisites (B0)

| # | Prerequisite | Needed for | Size | Findings |
|---|---|---|---|---|
| B0-1 | Access to the canonical catalogue dump (private release) for the target environment, then restore catalogue and timezones | All content (FKs to destinations and places) | S (operations) | 1518 |
| B0-2 | OSM-aware enrichment: attach Wikidata descriptions and Commons photos to existing OSM destinations by `wikidata=` link; never create destinations; dry run with per-area counts | Option (a) and every option | M | 3000, 1507 |
| B0-3 | Hours provenance: stop labelling parsed OSM hours as verified, or exclude them from seeding verification | Truthful hours | S | 1006 |
| B0-4 | Account type and content provenance (`account_type`; `source_id`/`source_ref` on users, footprints, tips, media) exposed in the API | Option (b), (c) | M | 1502, 1504 |
| B0-5 | Editorial community items allowed with `verified = false` and an explicit validity rule for editorial tips (instead of 30-day expiry) | Option (b) | S–M | 1503 |
| B0-6 | Dedicated seed command: dry run, environment guard, idempotent upsert by source key, batch rollback, verification report | Option (b), (c) | M | 1504 |
| B0-7 | Image host for ROVA-owned editorial images, with licence fields | Only if ROVA-owned images are used | M | 1505, 1016 |
| B0-8 | Map packages built and published per launch area (`pmtiles` tooling, storage) | Offline Maps content | M | 3003 |
| B0-9 | Legal: Terms, Privacy, policy version; creator terms if the programme opens | Any public launch content | S (content) | 502, 503, 1024 |

Option (a) needs PD-1, PD-2, B0-1, B0-2 and B0-3 (plus B0-8 and B0-9 as launch content). It needs no schema change.

## 3. Not blockers for seeding (Workflow 3)

| Item | Effect on seeded content | Findings |
|---|---|---|
| Explore renders no destination sections | Destination content is not visible on the home tab | 510 |
| Quiet Nearby hero needs favourites | Seeded photos show only in alternatives and detail until PD-3 is implemented | 3001, 511 |
| Android label for editorial authors | Required before option (b) content is shown | follows B0-4 |
| Page 2 returns 500 on four lists | Not content-related | 1000 |
| Deactivated destinations break footprint reads | A catalogue refresh after seeding could break footprint views | 1001, 1500 |
| Removed photos stay public | Editorial removal would not take effect for user media | 1501 |
| Footprints cannot be reported from Android | Moderation of community content | 539, 2006 |
| Crowd source not enabled | Crowd sections stay unavailable; must never be filled by seeding | 1002 |

## 4. Environment restrictions for Workflow 2

- Never run `app.demo.seed` against a live database (it truncates and refuses live, `demo/seed.py:127-150`).
- Keep BestTime disabled during seeding; no seeding step may call a paid provider.
- Wikidata and Commons are free public services, but the job sends live HTTP requests; run it only in the target environment with owner approval of the flag (`ROVA_WIKIDATA_INGESTION_ENABLED`).
- Take a database backup before any content load; roll back by data source batch.
