# Backend integration notes for Kiro (Android), updated 2026-12-30 for batches 2 and 3

From the backend P0 batch (`docs/backend/performance/P0_BATCH_2026-12-29.md`) and the architecture audit
(`docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md`). The backend lane changed no Android file. Everything below is
for Kiro Local to decide and implement; physical-device measurement stays with Kiro Local.

## 0. What to do, in order

1. **Contract pin.** Backend batches 2 and 3 publish contract **0.14.0** (0.13.0 is not released on its own: PR #14 and the batch 3 PR merge together).
   When PR #14 and the batch 3 PR merge, update `android/contract/CONTRACT_PIN` once to version `0.14.0` and SHA-256
   `a7aabd87540275596d8b60636cb31f600ff5d1ebe98bcba6134e1b30fa43cb8b` (from `contracts/openapi.sha256`). Until then
   `verifyContractPin` fails the Android build; the installed app keeps working (`ignoreUnknownKeys`). Merge sequence:
   `docs/backend/PR_STACK_REVIEW_2026-12-30.md` § 1.
2. **Quiet Nearby photos** (§ 3.1): read `QuietAlternative.primary_photo`, delete the per-alternative detail reads.
3. **HTTP cache** (§ 5): optional OkHttp `Cache` to benefit from ETags on destination detail and boundary.
4. **Search** (§ 4): no change required; semantics below.
5. **Compression**: nothing to do; do not set `Accept-Encoding` manually (OkHttp then stops decompressing).

Every change is additive; a 0.12.0 app works against the new server.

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

**Implemented in batch 2 (contract 0.13.0, additive):** `QuietAlternative.primary_photo`, of the existing `Photo`
type, `null` when the place has no photo. It is the same object `GET /destinations/{id}` returns as `primary_photo`
(position-first photo with its licence attribution). `primary_photo_url` is unchanged.

```json
"primary_photo": {
  "id": "bc6202da-78b1-43cd-b0d9-6eb4e7478147",
  "url": "https://example.test/photo.jpg",
  "thumbnail_url": null, "width": null, "height": null,
  "author": "TEST author",
  "attribution": {"source_name": "…", "license_name": "CC BY-SA 4.0", "license_url": null, "text": "…",
                  "source_url": null, "attribution_url": null, "license_notice": null, "database_url": null}
}
```

Client migration (Kiro): map `primary_photo` to the alternative's credited photo and delete the `withPhotos` detail
calls in `QuietNearbyViewModel`; fall back to "photo unavailable" when it is `null` (do not fall back to a detail
read). Show the attribution with the image, as on the detail screen. Expected effect: 4 requests per cold tab open
instead of up to 13 (the earlier figure of 33 was wrong). **Not achieved until the client change ships; please measure it on a device** (OkHttp event
listener or request log) and report the count. Payload cost: about 160 bytes per alternative with a photo
(measured, 10 alternatives: 8.9 → 10.5 KB uncompressed). No provider call is made for photos.

Also recommended (client only): load the second and third carousel pages when the user swipes, with `fetch=cache`
(already cache-only), instead of prefetching both.

### 3.2 No aggregated "home" endpoint

The backend lane does not plan a single endpoint that returns explore, Quiet Nearby and details together. It would couple
screens and make every request as slow as its slowest part.

## 4. Search

* **1-2 characters** (batch 2): name **prefix** only. Exact short names ("LA", "Go!") are found and ranked first;
  fuzzy matches that do not start with the query (mostly abbreviations such as "1st St." for "st") are gone.
* **3 characters and more** (batch 3): same results as before, faster. Over 300 full-catalogue searches, 264 pages are
  identical and 36 differ only in which of many equally similar names (for example 204 venues called "Park") fill the
  page. Misspellings and words inside names still match.
* Measured database time: "par" 876 → 142 ms, "park" 1,107 → 77 ms, "central park" 837 → 33 ms; a few long queries are
  still ≈ 0.4 s. Repeated identical queries are served from a 10-minute server-side ranking cache.
* Client: keep the 300 ms debounce, `collectLatest` cancellation and `MIN_QUERY = 2`. Send `lat`/`lon` when location is
  granted. Treat `503 service_busy` as transient and keep the previous results visible.

## 5. Cancellation and timeouts

* Cancel reads when the user leaves a screen. The server finishes and caches any paid provider work on its own, so
  cancelling a `fetch=demand` request never wastes credits or loses data. Re-read later with `fetch=cache`.
* Current OkHttp timeouts (connect 15 s, read 30 s, call 60 s) are compatible with the server bounds (Quiet Nearby 18 s
  deadline, 20 s statement timeout, 10 s pool timeout).
* Retries: at most one automatic retry for idempotent GETs on `503`, honouring `Retry-After`; none for `fetch=demand`
  (the server already coalesces and caches it); mutations only with the existing `Idempotency-Key`.

## 5a. Compression and HTTP caching (batch 3)

**Compression.** JSON responses of 1 KB or more are gzip-encoded when the request carries `Accept-Encoding: gzip`,
which OkHttp adds and decodes automatically. Measured: a 0.5° viewport conditions response 141.7 KB → 13.5 KB; the
launch request mix 45 KB → 8 KB per request (−82 %). Map packages, photos and Range downloads are never re-encoded;
geofence cells keep their own gzip and ETag. If an interceptor ever sets `Accept-Encoding` itself, OkHttp no longer
decompresses: do not do that.

**Caching headers.**

| Route | Headers | Client use |
|---|---|---|
| `GET /destinations/{id}` | `Cache-Control: private, max-age=N, must-revalidate` (N ≤ 300 s and never past the earliest crowd `valid_until` in the response; `private, no-cache` once one has expired), `Vary: Authorization`, weak `ETag` | With an OkHttp `Cache`, repeat opens within N are local; afterwards OkHttp revalidates with `If-None-Match` and gets `304` (empty body) when nothing changed |
| `GET /destinations/{id}/boundary` | `public, max-age=3600`, weak `ETag` | Same; geometry changes only with a catalogue refresh |
| Everything else | no caching headers | Keep using the Room cache and `freshness` |

Rules that stay with the app: an HTTP-cached detail is fresh only within its `max-age`; crowd values inside it are
current only until their own `valid_until`, then show "as of" or nothing. `in_wishlist` comes from the signed-in
request (`Vary: Authorization`); after sign-out clear the HTTP cache. Without an OkHttp `Cache` these headers have no
effect (the server still answers 200 with the full body).

## 6. Authentication and paid lookups

* Paid crowd lookups (`fetch=demand`) need a signed-in user (since 0.12.0). Anonymous users get cached or typical data
  and `unavailable` with a reason, never a fabricated level.
* Allowances (12 paid lookups per account per day, 30 per address per hour) are now counted across every server
  process and survive restarts. Over the allowance: `reason: request_limited`.
* A server-wide cap on provider calls in flight (8) means a paid lookup may answer from the cache when many users
  request uncached data at the same moment; the provider result is cached for the next request.
* A venue whose last paid call could not be confirmed answers `reason: provider_outage` until an operator reconciles it.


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

* Nothing in batch 1 or 2 breaks a 0.12.0 client: `service_busy` uses the existing error envelope and 503 status, and
  `primary_photo` is an optional new field. Only the contract pin must move (to 0.14.0) for the Android build.
* Server first, then app, as for PR #11 (migrations `0014`, `0015`).
