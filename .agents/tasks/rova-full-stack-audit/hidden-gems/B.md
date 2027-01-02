# Hidden Gems: backend notes (Agent B)

Status: UNDER DEVELOPMENT — INTENTIONALLY DEFERRED. Nothing here is a launch defect.

## What exists
- `destinations.is_hidden_gem` (boolean, partial index) — backend/app/domains/discovery/models.py.
- `GET /api/v1/explore/hidden-gems` (Plus): nearby filtered on the flag, distance cursor — domains/discovery/router.py:160-181.
- `ExploreResponse.hidden_gems` = available | plus_required — router.py:88-90.
- Curation: `PATCH /api/v1/internal/admin/destinations/{id}` — domains/admin/router.py:300.
- Entitlement flag `features.hidden_gems`; offline proof lists it — domains/billing/service.py.
- Demo seed marks up to 10 Goa places (app/demo/seed.py:280-287). No importer or migration sets the flag, so live starts empty.
- Runtime: capture TEST-1007 returned 403 plus_required for a free user and one gem for a Plus user.

## Remaining development (for the handoff)
- Curation criteria, tooling and content (live has no gems until an admin sets them).
- The endpoint's cursor decoding reads c["d"], c["id"] without validation (500 on a malformed cursor); affects only this endpoint.
- `is_hidden_gem` is returned to free callers in every DestinationSummary, so the Plus gate hides the list, not the membership. Product decision before launch of the feature.
- `?sort=discoveries` on community footprints also uses the `hidden_gem` experience tag (user tag, unrelated to curation).

## Effect on launch features
No crash, extra request or paid call caused by Hidden Gems code was found in the backend.
