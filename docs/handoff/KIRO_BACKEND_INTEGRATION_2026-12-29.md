# Backend integration notes for Kiro (Android), 2026-12-29

From the backend P0 batch (`docs/backend/performance/P0_BATCH_2026-12-29.md`) and the architecture audit
(`docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md`). The backend lane changed no Android file. Everything below is
for Kiro Local to decide and implement; physical-device measurement stays with Kiro Local.

Branches: the backend batch is stacked on PR #11 (`fix/sprint4-5-validation-defects`, contract **0.12.0**). PR #11
already carries its own Android changes (consent generation, contract pin). This batch adds **no contract change**:
the 0.12.0 OpenAPI hash is unchanged (`4a1a37e3…`).

## 1. Behaviour changes the app must handle

| Situation | Response | What the app should do |
|---|---|---|
| Server overloaded: no database connection free within 10 s (new) | `503`, `code: service_busy`, `Retry-After: 2` | Treat as transient. Show cached data with its age. Retry once after `Retry-After` plus jitter, only while the screen is visible. Never retry in a tight loop |
| Database unavailable or stalled (PR #11) | `503`, `code: database_unavailable`, `Retry-After: 5`, `Connection: close` | Same as above. OkHttp opens a new connection automatically |
| Paid crowd lookup by an anonymous caller (PR #11) | `200` with cached or `unavailable` data; no provider call | Anonymous users keep browsing cached crowd data. Offer sign-in where fresh crowd data matters. Do not send `fetch=demand` without a token, it never pays |
| Account or address used its paid-lookup allowance (12 per account per day, 30 per address per hour; now counted across all servers and restarts) | `200`, condition `status: unavailable`, `reason: request_limited` | Show cached or typical data with the honest label. Do not retry the demand that day |
| Shared provider budget exhausted | `reason: budget_limited` | Same |
| Venue held after an undetermined provider charge | `reason: provider_outage` | Same; it clears when an operator reconciles it |
| Quiet Nearby `fetch=demand` slower than 18 s (PR #11) | `200` with whatever is cached by then; provider work finishes in the background and is cached | A later `fetch=cache` request (for example on pull-to-refresh) picks it up. No special handling needed |
| Rate limited request | `429`, `code: rate_limited`, `Retry-After: <window>` | Do not retry before `Retry-After` |

Unchanged rule: `unavailable` never means quiet. A missing level must never be shown as low.

## 2. Freshness semantics (existing, restated)

* Every list and crowd response has `freshness {generated_at, as_of, stale_after, max_age_seconds}`.
* A crowd condition is current only until its `valid_until`. After that, show it as "as of <as_of>" or not at all, never
  as the current level.
* `typical` (usual pattern) is not live. Keep the "usual pattern, not live" wording.
* Recommended client caching model (Kiro's decision): show the cached copy immediately with its age, then refresh in
  the background (stale-while-revalidate). Today `CachedReads.read()` is network-first and uses the cache only after a
  failure (`core/data/.../cache/CachedReads.kt:55`), so every screen waits a full round trip even with a recent copy.
* Refresh crowd data only in the foreground and only after `stale_after`. Background polling is not needed: crowd values
  change on 5-15 minute windows, and crowd alerts use FCM.

## 3. Request consolidation

### 3.1 Quiet Nearby detail fan-out (largest client-side request amplification)

Observed in code (`QuietNearbyViewModel.kt:236-280`): one cold open of the Quiet Nearby tab can issue up to 13
requests: `/explore`, three `/quiet-nearby` pages (`carousel().take(3)`), and up to three `/destinations/{id}` reads per
page (`MAX_ALTERNATIVES` = 3) for alternatives without a credited photo. (Corrected on review; an earlier figure said 33.) Each detail request runs about 15 database queries, more than Quiet Nearby
itself. OkHttp allows 5 concurrent requests per host by default, so the rest queue.

Cause: `QuietAlternative.primary_photo_url` has no attribution (CC-20), so the app fetches details to find a credited
photo.

**Proposed backend change (not implemented, needs approval):** contract 0.13.0, additive: `QuietAlternative.primary_photo`
of the existing `Photo` type (with `attribution`), `null` when no credited photo exists. `primary_photo_url` stays for
older clients. Expected effect: 4 requests per cold tab open (explore + 3 pages) instead of up to 13, to be measured after client integration. Client migration once the
backend ships it: read `primary_photo` and remove the `withPhotos` detail calls; keep reading `primary_photo_url` as a
fallback until the pinned contract is 0.13.0.

Also recommended (client only): load the second and third carousel pages when the user swipes, with `fetch=cache`
(already cache-only), instead of prefetching both.

### 3.2 No aggregated "home" endpoint

The backend lane does not plan a single endpoint that returns explore, Quiet Nearby and details together. It would couple
screens and make every request as slow as its slowest part.

## 4. Search

Measured on the restored catalogue (1.2 M venues): a 2-character search costs about 0.5-0.9 s of database time
(`be`: 181,354 trigram candidates), against 44-160 ms for 4 or more characters. The app searches from 2 characters with a
300 ms debounce (`SearchViewModel.MIN_QUERY = 2`). Suggestions for Kiro:

* Start searching at 3 characters, or treat 1-2 characters as "type more" (product decision).
* Keep `collectLatest` cancellation (already in place) so abandoned queries are dropped on the client.
* Send `lat`/`lon` when the user has granted location. A planned backend change may use it to bound short queries to the
  area.

The backend may later switch queries under 3 characters to prefix-only matching. That would be announced as a contract
note, because results change slightly.

## 5. Cancellation and timeouts

* Cancel reads when the user leaves a screen. The server finishes and caches any paid provider work on its own, so
  cancelling a `fetch=demand` request never wastes credits or loses data. Re-read later with `fetch=cache`.
* Current OkHttp timeouts (connect 15 s, read 30 s, call 60 s) are compatible with the server bounds (Quiet Nearby 18 s
  deadline, 20 s statement timeout, 10 s pool timeout).
* Retries: at most one automatic retry for idempotent GETs on `503`, honouring `Retry-After`; none for `fetch=demand`
  (the server already coalesces and caches it); mutations only with the existing `Idempotency-Key`.

## 6. Authentication

* Access tokens last 15 minutes; refresh is single-flight in `TokenRefreshCoordinator` (good, unchanged).
* Every authenticated request costs the server two database queries for the session check. Do not add an
  authentication header to requests that do not need one (geofence cells must stay anonymous).

## 7. Existing frontend inefficiencies found during backend analysis

Recorded for Kiro Local; the backend lane will not change them. Details and line references are in the audit
(section C.1).

| ID | Finding | Evidence |
|---|---|---|
| F-01 | Demo APK exists only as a debug build, so owner performance tests run a debuggable, non-minified app without a baseline profile | `android/app/build.gradle.kts` (`beforeVariants`), ADR-A013 |
| F-02 | Bottom-tab navigation uses the library's default cross-fade (700 ms in Navigation-Compose 2.7+; confirm for 2.10.2) | `RovaAppShell.kt:153` |
| F-03 | Tab roots decode 1.5-3 MB PNG artwork (6.3 MB bitmaps) synchronously with `painterResource` | `Artwork.kt:33`, `pine_ridge.png`, `gems_valley.png` |
| F-04 | Network-first cache | `CachedReads.kt:55` |
| F-05 | Quiet Nearby detail fan-out | Section 3.1 |
| F-06 | Quiet Nearby waits for a fresh location fix (up to 10 s) before the first request | `QuietNearbyViewModel.kt:194` |
| F-07 | Offline Maps tab creates up to two live MapLibre views as thumbnails | `OfflineMapsScreens.kt:277, 312` |
| — | OkHttp default dispatcher: 5 concurrent requests per host | `RovaHttpClients.kt` |

## 8. Backward compatibility

* Nothing in this batch breaks a 0.12.0 client. New error code `service_busy` uses the existing error envelope and 503
  status, which the app already treats as transient.
* Server first, then app, as for PR #11 (migrations `0014`, `0015`).
