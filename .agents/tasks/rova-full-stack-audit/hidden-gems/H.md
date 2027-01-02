# Hidden Gems: performance, caching, prefetch and cost notes (Agent H)

Status: UNDER DEVELOPMENT — INTENTIONALLY DEFERRED (FEAT-011, spec §31.1). Nothing here is a defect or launch blocker of Hidden Gems itself. Snapshot 21b66d1.

## Existing caching and prefetch dependencies
- Endpoint `GET /api/v1/explore/hidden-gems` (Plus). Cache-only with respect to BestTime: with the provider enabled (fake), a `limit=50` request made 0 provider calls (TEST-4009).
- Backend cost (TEST-4000, 200 synthetic destinations, 20 flagged): 10 SQL statements for both `limit=50` and `limit=1`; response 19,964 bytes vs 1,470 bytes. Statement count does not grow with page size (batched summaries).
- Freshness: `max_age_seconds = 300`, `as_of = null` (same `freshness()` as discovery lists, TEST-4008).
- Android: first page cached per area (`hidden-gems/place/<id>` or `device`), deleted on 403; next page of 50 when 2 cards remain (`HiddenGemsViewModel.kt:166,259`); thumbnails via Coil, no image prefetch.

## Effect on launch features (reported normally)
- FINDING-536 (P3, Agent A): the Explore hero, a launch surface, requests a 50-item page for one card on every Explore load and refresh for Plus users. Measured payload ratio about 13.6 to 1 at 20 gems; extra request per Explore load. No paid call, no crash path found statically.
- No other launch-feature effect found: Hidden Gems requests are not on the Quiet Nearby or crowd paths.

## For the future feature
- If Hidden Gems later shows crowd levels, keep them `fetch=cache`; a swipe stack must never send `fetch=demand` per card (each card would be a paid lookup, PAID_API_CONSUMPTION_AUDIT.md).
- Image prefetch for the next 1-2 cards of the stack is the natural place for the bounded image prefetch in PREFETCH_AUDIT.md §3 (thumbnail size, unmetered networks only).
