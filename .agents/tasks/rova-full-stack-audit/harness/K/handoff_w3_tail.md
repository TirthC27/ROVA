## 6. Feature dependencies

| Feature | Depends on |
|---|---|
| Sign-in (everything behind it) | Google OAuth client IDs, API host, final application ID (B6-1; D9, D10) |
| Discovery screens with content | Catalogue and enrichment from Workflow 2 (B0-1, B0-2, B1-1) |
| Crowd levels, Quiet Nearby claims | Source and budget (D3, B8-3), after the comparison rule (B8-2) |
| Quiet Nearby fallback hero | Distance fix first (B8-1), then B8-4; loads with `fetch=cache` until a budget is approved |
| Editorial content visible | API provenance (B0-4), Android label (B7-1), then B0-5 and B1-2 |
| Referrals | Creator terms (B0-9), code entry (B4-5), Play Billing (B4-7). Code entry alone converts nothing (FINDING-5500) |
| ROVA Plus | D4. Neither non-deferred benefit works today (FINDING-5501) |
| Push and crowd alerts | D5, Firebase, and a crowd source that feeds alerts (FINDING-1005) |
| Background location (venue presence) | D9 and the Play declaration (B6-3) |

## 7. Protected architecture decisions

Keep these unless measured evidence shows a limitation:

- FastAPI modular monolith, PostgreSQL/PostGIS, PostgreSQL-backed job queue. Add no microservices, Redis requirement, Kafka, Celery, Kubernetes or search engine.
- Generated contract plus Android pin.
- Android tab state retention, cancellation of obsolete loads, offline copies labelled stale, per-item `valid_until`.
- Batched list queries (SQL statement count independent of list size).
- Unavailable crowd data never becomes "low", zero or "live".
- minSdk 26 (ADR-A003) until the owner decides D11.

## 8. Performance safeguards

- Render valid cached data first, revalidate in the background, share identical requests.
- A reused response must still expire each item at its `valid_until` (test FRESH-2).
- Bounded prefetch only (`08-performance/PREFETCH_AUDIT.md`); no prerendering of screens; prefer unmetered networks for images.
- Bounded-width images; measure on the Nothing Phone (3a) before claiming any improvement (`08-performance/DEVICE_TEST_REQUIREMENTS.md`).
- Keep SQL statement counts flat at 20 and 200 destinations (T-PERF-1).

## 9. Paid API safeguards

- Never call BestTime or any paid provider in development or CI. Use the existing fake provider.
- `fetch=cache` is the default; `fetch=demand` only for one destination the user opened, never from lists, scrolling, prefetch or recomposition (T-PAID-1, T-PAID-2).
- Keep the PostgreSQL credit ledger, hard daily and monthly caps, single flight and hourly Quiet Nearby marker (T-PAID-3, T-PAID-4).
- Do not add server-side retries that call a provider again.
- Current defaults allow about 16 first-time venue lookups a day (FINDING-4001); enabling BestTime needs approved limits.

## 10. Outstanding conflicts

| Conflict | Where | Resolved by |
|---|---|---|
| Brief says minSdk 33; code and ADR-A003 use 26 | `00-preflight/REPOSITORY_SNAPSHOT.md` | D11 |
| Brief lists Local Experiences; `ROVA_UI/KIRO_LOCAL.md` excludes it | FINDING-1025 | D7 |
| Seeding plan assumes profiles and posts; the product has none | FINDING-508, 1502 | D1 |
| Referral promise to all users; approved scope is creator-only | FINDING-2002, 2003, 5502 | D6 |
| Plus sold with benefits that do not work | FINDING-5501 | D4 |
| Unmerged contract 0.12.0 and 0.13.0; `backend/perf-batch2` pins 0.12.0 against 0.13.0 | `05-contracts/CONTRACT_DRIFT.md` | D12, B2-0 |

No review disagreement is open (`12-review/REVIEW_VERDICT.md`).
