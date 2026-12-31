# Seeding workflow handoff (Agent F → Agent K → Workflow 2)

Self-contained input for `14-handoffs/WORKFLOW_2_DATABASE_SEEDING.md`. Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Audit only: nothing was seeded.

## 1. Starting state

- A migrated database has reference data only: 41 destination categories, 3 Local Awareness categories, 3 plans, creator programme singleton, 4 reward items (Agent C, TEST-1500). Everything else is empty (TEST-3000).
- The canonical catalogue (1,199,311 OSM venues, 176,141 places, 71,538 timezone parts, **0 photos**) is a private dump (`docs/backend/DATABASE_RESTORE.md`). Restoring it keeps venue ids stable; re-importing from Geofabrik gives new ids.
- No public profile, post, follow or comment model exists. Community footprints are anonymous and need a verified visit. Local Awareness tips expire after 30 days, and free users see the 5 newest per area.

## 2. Decisions required before starting

See `SEEDING_BLOCKERS.md` section 1: PD-1 content form, PD-2 launch areas, PD-3 Quiet Nearby hero fallback, PD-4 Local Experiences.

## 3. Supported and missing entities

| Entity | Supported now | Notes |
|---|---|---|
| Destinations, places, timezones | Yes | Import only |
| Destination descriptions | Yes (field and source FK) | Wikidata CC0 or ROVA text |
| Destination photos with licence, order, attribution | Yes (external URLs) | Commons |
| Map regions and packages | Yes | Operator build |
| Editorial tips | No (no editorial marker; verified flag; 30-day expiry) | B0-4, B0-5 |
| Editorial or contributor profiles | No | PD-1 option (c) is new scope |
| Posts with multiple images, comments, follows, likes | No | New scope |
| Hidden Gems curation | Flag only | Deferred, do not seed |

## 4. Recommended sequence

1. Record PD-1 to PD-4.
2. B0-1: restore catalogue and timezones in the target environment; run `verify_catalogue.sql`.
3. B0-3: fix hours labelling or exclude OSM hours from "verified" claims.
4. B0-2: OSM-aware description and photo enrichment per launch area (dry run, then apply); report coverage.
5. B0-8: build and publish map packages per launch area.
6. B0-9: publish legal documents and the consent policy version.
7. Only for option (b): B0-4 to B0-6, then load labelled editorial tips per area (target 5 current tips across the 3 categories) from reviewed source files.
8. Post-seeding verification (`INITIAL_CONTENT_REQUIREMENTS.md` section 4).

## 5. Target population

Per launch area, not per profile: all catalogue venues; descriptions and ≥1 credited photo for destinations likely to be shown first (nearest to where users stand and most popular), 3 to 5 photos for the most opened places; one 2D map package; optionally 5 labelled editorial tips and 1 to 3 labelled reference places. These are estimates from page and card sizes (`SEEDING_READINESS_AUDIT.md` section 5). The ~100 profile target does not fit the current product (INITIAL_PROFILE_REQUIREMENTS.md).

## 6. Validation and rollback

- Every seeded row carries a `data_sources` id and `source_ref`; roll back by deleting one source's rows in one transaction.
- Before and after counts per area; 0 duplicate destinations; 0 photos without licence or author; 0 seeded rows in genuine-signal tables (saves, reactions, votes, verified footprints, crowd and presence tables); `verify_no_demo_data.py` clean; deployment marker `live`.
- Backup before each load.

## 7. Never

Fabricated saves, reactions, votes, verified visits, visit histories, crowd observations or predictions; synthetic accounts shown as travellers; demo seed on live; any paid provider call.

## 8. Outstanding

- Catalogue density, photo and hours coverage per launch area (needs the dump; TEST-3008 BLOCKED).
- Android rendering of empty and editorial states (TEST-3009 BLOCKED).
- Whether loading Commons images directly at production volume is acceptable (HYPOTHESIS, `IMAGE_STORAGE_REQUIREMENTS.md`).

## 9. Hidden Gems (separate)

Deferred. Seeding needs are in `SEEDING_READINESS_AUDIT.md` section 9 and `.agents/tasks/rova-full-stack-audit/hidden-gems/F.md`. Do not set `is_hidden_gem` in Workflow 2 unless the product owner approves the feature.
