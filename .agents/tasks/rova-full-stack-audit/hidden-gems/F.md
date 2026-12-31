# Hidden Gems: seeding and content notes (Agent F)

Status: UNDER DEVELOPMENT — INTENTIONALLY DEFERRED (FEAT-011, spec §31.1). Nothing here is a defect, launch blocker or launch seeding requirement. Snapshot 21b66d1.

## What exists for content
- One flag, `destinations.is_hidden_gem` (`backend/app/domains/discovery/models.py:83`, partial index `:138`).
- Writers: admin patch `PATCH /api/v1/internal/admin/destinations/{id}` (`domains/admin/router.py:293`) and the demo seed (up to 10 Goa places, `backend/app/demo/seed.py:280-287`). No importer sets it, so a live catalogue has 0 gems.
- Reader: `GET /api/v1/explore/hidden-gems` (Plus), nearest first within 50 km (`discovery/router.py:161-181`); Android pages 50 and prefetches when 2 cards remain (`HiddenGemsViewModel.kt:166,259`).
- Android shows photos only with a credit (`CrowdFacts.kt:49`), so a gem without a credited photo shows "photo unavailable" in a photo-led swipe stack.

## Seeding requirements when the feature is approved (separate from launch seeding)
1. Curation criteria agreed by the product owner.
2. Per launch area: a curated set of destinations, each with ≥1 credited photo and a description (depends on FINDING-3000 enrichment).
3. Curation record: curator, reason, date and order (not stored today; only `audit_events`).
4. Decision on whether free users may see membership (`is_hidden_gem` is in every `DestinationSummary`).
5. Load through an admin or seed command with provenance, not ad-hoc SQL.

## Effect on launch seeding
None found. The flag and index do not affect catalogue loading or enrichment. Workflow 2 should not set the flag.
