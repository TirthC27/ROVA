# Error contract audit (Agent E, Phase 2)

Snapshot `21b66d1`.

**Evidence.** TEST-2502 captured 36 real error responses from the audited backend; 35 belong to an Android operation, and 1 is an unknown route. TEST-2508 ran each of the 35 through the production Android mapping `SafeApiCall.errorFrom` (`android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt:107-131`). The bodies are in `CONTRACT_TEST_FIXTURES/error_envelopes.json`.

## 1. Envelope

| Aspect | Backend | Android | Result |
|---|---|---|---|
| Body shape | `ErrorResponse{code, message, request_id, field_errors: FieldError[]\|null}` for every handled error: `ApiError`, `RequestValidationError`, Starlette `HTTPException` and unhandled exceptions (`backend/app/core/errors.py:79-112`) | `ErrorResponseDto`, with a fallback to FastAPI `{detail:[{loc,msg,type}]}` (`SafeApiCall.kt:143-180`) | Compatible. All 36 captured bodies were envelopes; the FastAPI `detail` shape was never produced |
| Validation errors | 422 `validation_failed` plus `field_errors[{field, code, message}]`; `field` drops the `body/query/path/header` prefix | `Validation(fieldErrors = field → first message)` | Compatible; for example `{id_token: "Field required"}` and `{appearance: "Input should be 'light', 'dark' or 'system'"}` |
| Documented 422 schema | `HTTPValidationError` on 6 operations, `ErrorResponse` on 102 | Android handles both | Documentation drift only (FINDING-1020, CONTRACT-2707) |
| `request_id` | In the body; also the `X-Request-ID` header (absent on 500, FINDING-1013) | Taken from the body, else the header | Compatible |
| `WWW-Authenticate: Bearer` on 401 | Sent | Not needed | Compatible |

## 2. Status-by-status mapping (observed)

| Status | Backend codes observed (TEST-2502) | Android result (TEST-2508) | Assessment |
|---|---|---|---|
| 304 | `GET /geofences` with `if-none-match` | Not passed through `errorFrom`; `PresenceEngine.kt:557-566` handles 304 directly | Compatible |
| 400 | `invalid_cursor` | `Validation(code=invalid_cursor, httpStatus=400)` | Compatible. FINDING-1013 notes 500 for some well-formed but wrong cursors |
| 401 | `unauthorized` (no token), `token_expired`, `invalid_token`, `session_revoked`, `refresh_token_reused`, `invalid_id_token` | `invalid_id_token`, `id_token_expired` and `id_token_replayed` → `Forbidden(code)`; every other code → `SessionExpired`. The authenticator refreshes only on `token_expired` or a codeless 401, and revokes locally otherwise (`TokenRefreshAuthenticator.kt:24-25`) | Compatible. `account_suspended` (401 on refresh, `auth/service.py:113`) reads as an expired session (FINDING-2504, P3) |
| 403 | `plus_required` (hidden gems, predictions); `account_suspended` from authenticated requests (`deps.py:67`) | `Forbidden(code, message)` | Compatible; the code is kept |
| 404 | `not_found` (destination, photo, unknown route), `demo_mode_disabled`, `invalid_referral_code` | `NotFound`, with no code | `invalid_referral_code` loses its meaning (FINDING-2504, P3). `demo_mode_disabled` as NotFound is intended |
| 405 | `method_not_allowed` | `Server(405, code)` | Compatible; Android never sends a wrong method (TEST-2504) |
| 409 | `application_exists` | `Validation(code=application_exists, httpStatus=409)` | Compatible |
| 413 | Not captured: it needs a body over 10 MB. Declared on `POST /media` | Would be `Server(413)` | Android rejects files over 10 MB before upload (`ContributionMedia.kt:47-55`), so this is rare |
| 415 | `unsupported_media_type` | `Server(415, code)` | Generic failure message on Android (FINDING-533, FINDING-2504) |
| 422 | `validation_failed` (11 cases), `location_required`, `disclosure_version_outdated`, `location_not_verified`, `demand_requires_single_destination` | `Validation(code, fieldErrors)` | Compatible; domain codes are preserved |
| 429 | `rate_limited` with `Retry-After: 3600` (delta seconds) | `RateLimited(retryAfterSeconds=3600)`; HTTP-date form also supported | Compatible |
| 500 | `internal_error` envelope, without `X-ROVA-Mode` or `X-Request-ID` headers (FINDING-1013) | `Server(500, code)` | Compatible shape. Cursor page 2 on 4 lists produces it (FINDING-1000, TEST-2506) |
| 502, 504 | Not produced by the app; would come from a proxy with a non-JSON body | `Server(status, null, null, null)` (undecodable error bodies yield a null code) | Compatible; no specific message |
| 503 | `billing_provider_not_configured`, `creator_terms_not_published`; also `location_disclosure_not_configured`, `google_sign_in_not_configured` (from source) | `NotConfigured("billing_provider")`, `NotConfigured("creator_terms")` | Compatible (`notConfiguredDependency`, `SafeApiCall.kt:135-141`) |
| Timeout, DNS, reset | n/a | `IOException` → `Offline` | Android-only (Agent I covers retries) |
| Undecodable success body | n/a (0 cases in 95 payloads) | `Unknown(cause)` | Compatible |

## 3. No-content and partial responses

- **204 responses:** 10 operations answered 204 with no body. Their Android methods return `Response<Unit>` and use `safeApiCallNoContent` or ignore the body (TEST-2503 `NO_CONTENT_OK`: 10).
- **Partial data:** sections that cannot be filled are signalled in the body, not by status. Examples are Explore `availability {status: unavailable, reason: location_not_provided | no_destinations_in_area | insufficient_community_signal}` and Quiet Nearby `availability: unverified_only | no_candidates`. Android maps both. Unknown values become `UNAVAILABLE` or `NO_CANDIDATES` respectively, never "available".
- **Crowd lookups:** IDs that were requested but not returned become `unavailable / not_provided` on Android (`CrowdMappers.kt:52-57`). For an unknown destination ID, the backend itself returns `unavailable / no_recent_data` rather than 404.

## 4. Silent-failure checks (section 15 examples)

| Risk | Result |
|---|---|
| Failed requests appear as "no destinations" | Not at the contract level. Errors are typed; empty Explore sections carry a reason. Whether screens show the reason is UI work (FINDING-510, FINDING-2010) |
| Auth errors look like empty feeds | No. A 401 becomes `SessionExpired` or `Forbidden`, never an empty success |
| Missing images break cards | Destination photos: `primary_photo` null means no photo, which is legitimate. User photos: depend on `api_base_url` (FINDING-2502). Quiet alternatives: placeholder because the photo has no credit (FINDING-2500) |
| Missing lists become empty | Only where the contract marks the list optional with a default (`attributions`, `provider_cells`). Required lists are always emitted by the backend |

## 5. Recommendations (documentation only)

1. **Declare errors in OpenAPI.** Declare every emitted error code in `responses=` and replace `HTTPValidationError` (FINDING-1020).
2. **Keep codes on Android.** Carry the server `code` on `NotFound` and `SessionExpired`. This is additive in `RovaError` (FINDING-2504).
3. **Add headers to 500 responses.** Add `X-Request-ID` and `X-ROVA-Mode` to 500 responses (FINDING-1013).
4. **Add contract tests.** Add one backend contract test per documented error code that asserts the envelope, and one Android `ErrorMappingTest` case per code the UI distinguishes.
