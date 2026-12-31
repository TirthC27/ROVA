# Android ↔ backend failure handling matrix (Agent I, Phase 3)

Snapshot `21b66d1`. **Backend** columns are runtime evidence where a TEST ID is given (Agent I: TEST-4500 to TEST-4515; Agent E: TEST-2502 and TEST-2508, 36 real error bodies mapped through the production `SafeApiCall.errorFrom`). **Android** columns are static analysis only; no SDK or device was available (TEST-4516 BLOCKED).

## How Android processes a failure (common path)

1. `safeApiCall` / `guarded` (`android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt:44-78`):
   - `IOException` (timeout, DNS, reset, truncated body) → `Offline`.
   - Unsuccessful HTTP → `errorFrom` (lines 107-131).
   - Any other exception (undecodable body, mapping failure) → `Unknown`.
2. `errorFrom` maps status codes:

   | Status | Result |
   |---|---|
   | 400, 409, 422 | `Validation(code, fieldErrors)` |
   | 401 | `SessionExpired`, or `Forbidden` for the three sign-in token codes |
   | 403 | `Forbidden(code)` |
   | 404 | `NotFound` |
   | 429 | `RateLimited(Retry-After)` |
   | 503 `*_not_configured` | `NotConfigured` |
   | other | `Server(status, code)` |

3. 401 handling. Before any of that, `TokenRefreshAuthenticator` / `AuthInterceptor` refresh once, single-flight, only for `token_expired` or a codeless 401. Any other 401 code revokes the session locally (`TokenRefreshAuthenticator.kt:44-73`).
4. Read-through cache (`android/core/data/src/main/kotlin/com/rova/core/data/cache/CachedReads.kt`):
   - `Offline`, `RateLimited` and `Server` ≥ 500 → the cached copy is served with a stale "as of" banner.
   - `NotFound` and `Forbidden` → the cached copy is deleted.
   - Everything else → the error is returned (lines 127-197).
5. UI (`android/core/ui/src/main/kotlin/com/rova/core/ui/UiStateContent.kt:24-104`):
   - `Offline` → offline view with retry, or cached content with a banner.
   - `SessionExpired` → "session expired" with a sign-in action.
   - `NotConfigured` → not-configured view.
   - Others → error view. Retry is offered only for Offline, RateLimited, Server and Unknown. The message is generic except Validation, which shows the server `message`.
6. Background work is bounded. User-data sync: 8 attempts, exponential backoff, `DataSync.kt:89-98`. Presence worker: 8 attempts, 30 s exponential backoff. The wishlist replay gives up on permanent errors (`OfflineFirstWishlistRepository.kt:163-166`).

## Matrix

Legend for the seven expectations in spec §19:

| Code | Expectation |
|---|---|
| **F** | Understandable feedback |
| **C** | Preserves valid content |
| **R** | Safe retry |
| **D** | No duplicate writes |
| **L** | No infinite retry loop |
| **E** | No misleading empty state |
| **S** | No sensitive information exposed |

Marks: ✔ met, ✖ not met, ~ partly met, n/a not applicable.

| Failure | Backend behaviour (evidence) | Android mapping → UI | F | C | R | D | L | E | S | Findings |
|---|---|---|---|---|---|---|---|---|---|---|
| **HTTP 400** | `invalid_cursor` (TEST-2502). `invalid_idempotency_key` for keys outside 8-128 ASCII (TEST-4511). Some malformed cursors give 500 instead (FINDING-1013) | `Validation(httpStatus=400)` → error view with the server message, no retry button | ~ (server text is English and technical) | ✖ (not served from cache) | ✔ | ✔ | ✔ | ✔ | ✔ | FINDING-1013 |
| **HTTP 401** | `unauthorized`, `token_expired`, `invalid_token`, `session_revoked`, `refresh_token_reused`, `invalid_refresh_token`, `account_suspended` (refresh). Optional-auth routes also reject an expired token (TEST-4500, TEST-4501, TEST-4502) | `token_expired` → one refresh and retry. Other codes → local revoke → `Expired` → app shell shows session expired → sign-in. A **transient refresh failure** still surfaces as `SessionExpired` | ~ | ✖ when the refresh is only transiently failing | ✔ single-flight, max one retry | ✔ | ✔ (`isRetry` stops loops) | ✖ ("session expired" while still signed in) | ✔ (tokens never logged) | FINDING-4502, FINDING-1019, FINDING-4514, FINDING-2504 |
| **HTTP 403** | `plus_required`, `consent_required`, `account_suspended`, `location_authorization_required`, `age_confirmation_required`, `reviewer_required`, `cannot_react_own` (TEST-2508, TEST-4502, TEST-4504) | `Forbidden(code)`. Feature code handles `consent_required` (consent prompt), `cannot_react_own`, `plus_required` (paywall routing). Others → generic "no access". Cache entry deleted | ~ (`account_suspended` shows generic text) | ✔ (correctly drops entitlement-gated copies) | ✔ | ✔ | ✔ | ✔ | ✔ | FINDING-4507, FINDING-2504 |
| **HTTP 404** | `not_found` for missing or foreign objects (no existence oracle, TEST-4504). `demo_mode_disabled`, `invalid_referral_code` | `NotFound` (code dropped) → "not found". Footprints show REMOVED. Cache deleted | ✔ (except referral code, FINDING-2504) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | FINDING-2504, FINDING-526 |
| **HTTP 409** | `idempotency_in_progress` with no Retry-After; an abandoned key keeps answering 409 for up to 48 h (TEST-4508). `application_exists` (TEST-2502) | `Validation(409)` → message "The original request is still being processed." The key is kept until success or an edit | ~ | n/a | ~ | ✔ | ✔ | ✔ | ✔ | FINDING-4513 |
| **HTTP 422** | `validation_failed` + `field_errors`. Domain codes: `location_not_verified`, `disclosure_version_outdated`, `idempotency_key_reused`, `invalid_dimensions`, `photo_purpose_mismatch` (TEST-2508, TEST-4507, TEST-4511) | `Validation(code, fieldErrors)`. Forms show field errors. `idempotency_key_reused` after a retry shows the raw server text | ~ | n/a | ✖ for footprint and tip retries | ✖ (an edit after the 422 creates a duplicate) | ✔ | ✔ | ✔ | FINDING-4505 |
| **HTTP 429** | `rate_limited`, `Retry-After` in seconds (60 for auth, 3600 for daily caps). Per-IP auth limits are shared behind NAT (TEST-4510) | `RateLimited(seconds)` → cached copy for reads, rate-limited message. Retry button available at once (Retry-After not enforced). Refresh 429 → Transient (session kept) | ✔ | ✔ | ✔ | ✔ | ✔ (manual) | ✔ | ✔ | FINDING-4503, FINDING-4502 |
| **HTTP 500** | `internal_error` envelope. Missing `X-Request-ID`/`X-ROVA-Mode` headers (FINDING-1013, TEST-4509). Reproducible 500s: cursor page 2 (FINDING-1000), unknown references (FINDING-1014). The log holds SQL parameters (TEST-4509) | `Server(500)` → cached copy with stale banner, otherwise error with retry. The sync worker retries up to 8 times | ✔ | ✔ | ✔ (handler errors release the idempotency key) | ✔ | ✔ bounded | ✔ | ✖ server logs (FINDING-4506); response body ✔ | FINDING-4506, FINDING-1000, FINDING-1014 |
| **HTTP 502 / 504** | Not produced by the app. A proxy would send a non-JSON body. No proxy config is in the repository; not tested | `Server(502)`, code null → cached copy or generic error with retry | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | none |
| **HTTP 503** | `*_not_configured` (`google_sign_in`, `session_signing`, `billing_provider`, `location_disclosure`, `crowd_contributions`); `identity_provider_unavailable` (TEST-4513, TEST-4514, TEST-4515); `/readyz` 503 during a DB outage (TEST-4512) | `NotConfigured(dependency)` → not-configured view, no retry. Sign-in: `identity_provider_unavailable` → `Server(503)` → SERVER_ERROR message (`SignInViewModel.kt:132-143`) | ✔ | ✔ (503 Server is servable from cache; NotConfigured is not) | ✔ | ✔ | ✔ | ✔ | ✔ | FINDING-1018 |
| **Timeout** (connect 15 s, read/write 30 s, call 60 s; `RovaHttpClients.kt:27-30`) | A request may have completed server-side | `IOException` → `Offline` → cached copy. Mutations: footprint/tip retries resend with a new fix (FINDING-4505); account deletion retries get 401 (FINDING-4504); a refresh whose response was lost makes the next refresh a reuse (FINDING-1019) | ~ ("offline" on a slow server) | ✔ reads | ✖ for the three mutations named | ✖ footprints/tips | ✔ | ✔ | ✔ | FINDING-4505, FINDING-4504, FINDING-1019 |
| **DNS failure** | n/a | `UnknownHostException` → `Offline` → cached copy, offline banner | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | none |
| **Connection interruption** | n/a | `IOException` → `Offline`. OkHttp `retryOnConnectionFailure(true)` may resend some POSTs transparently (MEDIUM CONFIDENCE) | ✔ | ✔ | ~ | ~ | ✔ | ✔ | ✔ | FINDING-4514 |
| **Malformed response** | Not produced in 95 captured payloads (Agent E, TEST-2503) | Undecodable body → `Unknown` → generic error with retry; **cached copy not shown**. Captive-portal 3xx → `Server(3xx)`, not servable. An undecodable 200 from `/auth/refresh` → Transient, but the server already rotated, so the next refresh signs the user out | ✔ | ✖ | ✔ | ✔ | ✔ | ✔ | ✔ | FINDING-4512, FINDING-1019 |
| **Partial response** | Truncated transfer: client-side IOException. Semantic partial data is explicit: Explore section `availability`, crowd `unavailable / not_provided`, Quiet Nearby `unverified_only / no_candidates` (Agent E) | Truncated → `Offline` → cached copy. Unknown enum values degrade to UNAVAILABLE / NO_CANDIDATES, never "available" | ✔ | ✔ | ✔ | ✔ | ✔ | ~ (Explore hides sections without a reason, FINDING-510, FINDING-2010) | ✔ | FINDING-510, FINDING-2010 |
| **External provider failure** | Google JWKS down → 503 `identity_provider_unavailable` in 0.07 s against a closed port; cached keys stay in use if a refetch fails (`backend/app/domains/auth/google.py:55-71`, TEST-4513). BestTime failure/disabled → crowd `unavailable`, never "quiet" (existing suite via TEST-1000; Agent E TEST-2507). FCM/Play unconfigured → 503 `*_not_configured` | Sign-in shows a server error. Crowd UI shows unavailable | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | FINDING-1002 (crowd availability in live) |
| **DB unavailability** | 500 `internal_error`, no Retry-After, no request-id header. `/readyz` 503, `/healthz` and `/environment` 200. Log contains the DB host:port, no credentials (TEST-4512) | `Server(500)` → cached copy with stale banner, otherwise error with retry. Refresh → Transient (session kept), then FINDING-4502 on later 401s | ~ | ✔ | ✔ | ✔ | ✔ | ✔ | ~ (host:port in logs) | FINDING-4511, FINDING-4502 |

## Mutations: duplicate-write protection by operation

| Operation | Idempotency | Retry behaviour | Verdict |
|---|---|---|---|
| `POST /footprints`, `POST /local-awareness` | `Idempotency-Key`; Android keeps the key across retries | The body changes on retry (new fix) → 422; an edit → new key → duplicate (TEST-4507) | ✖ FINDING-4505 |
| `POST /support` | Key held in SavedState with an unchanged form | Same body → replay | ✔ (static) |
| `POST /billing/verify` | New key per verification attempt (`PurchaseCoordinator.kt:158`) | Server verification is idempotent on the purchase token (Agent B) | Not examined further: billing is unconfigured (FINDING-507) |
| `PUT /me/wishlist/{id}`, `DELETE` | Naturally idempotent with tombstones (TEST-1505, Agent C) | Pending mutations replay with the same key | ✔. Pending rows are deleted on logout (FINDING-4516) |
| `POST /me/delete` | None; the session dies with the account | A retry gets 401 → "could not be deleted" | ✖ FINDING-4504 |
| `POST /auth/refresh` | Single use by design | A lost response or transport replay → session revoked | ✖ FINDING-1019, FINDING-4514 |
| Reactions (PUT/DELETE), votes, flags, consents, notification read | Naturally idempotent (upsert / on-conflict-do-nothing) | Safe to repeat | ✔ |
| `POST /media` | None; 20 uploads/day | A retry stores another file and counts against the cap | ~ (bounded; orphan uploads, FINDING-1513) |

## Required device checks (handoff to Agent T / Workflow 4)

Run on the Nothing Phone (3a) with a debug build against a local demo backend:

1. Force `/auth/refresh` to answer 503 and 429 while Explore has a cached copy. Expected after the FINDING-4502 fix: cached content with a stale banner, no "session expired".
2. Drop the response of `POST /footprints` (proxy), then tap retry. Expected: one footprint, no 422.
3. Drop the response of `POST /me/delete`, then retry. Expected: "Account deleted" and the subscription notice when one applies.
4. Captive-portal Wi-Fi (HTML 200 / 302) with cached Explore. Expected: cached content with an offline banner.
5. Location: approximate-only grant, location services off, denied, an indoor timeout, and revocation in Settings, on Explore, Quiet Nearby, Leave Footprint and Post Tip (see `PRIVACY_AND_LOCATION_AUDIT.md` §2.4).
6. Airplane mode toggled during a refresh. Expected: the session is kept, at most one `/auth/refresh` per rotation.
