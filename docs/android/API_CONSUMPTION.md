# API consumption (Android)

Owner: Kiro Local (Lane C maintains the shared sections, and feature lanes fill in their screen sections). For each screen this file lists the endpoints it calls, the request and response fields it needs from the backend, auth and subscription requirements, the states it handles and its caching behaviour.

**Pinned contract:** `contracts/openapi.yaml` version **0.2.0**, SHA-256 `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640` (Kiro Cloud, `backend/initial` @ `f421d54`). Pin file: `android/contract/CONTRACT_PIN`. Consumption is acknowledged (B-25), but **no real API test has been run**.

**Both modes use this contract.** In DEMO mode the in-app demo backend answers the same paths and schemas (ADR-A013).

## Client conventions (all endpoints)

| Convention | Android behaviour |
|---|---|
| Base path | `{API_BASE_URL}/api/v1`. The base URL comes from build configuration and there is no production default. |
| Auth | `Authorization: Bearer <access token>`. On a 401 the client makes one single-flight refresh through `POST /auth/refresh`. If the refresh fails, `SessionState.Expired` is set and the shell routes to sign-in. |
| Errors | `{code, message, request_id, field_errors?}` is mapped to `RovaError` (Validation, Forbidden, NotFound, RateLimited, Server, Offline, SessionExpired). |
| IDs / time / geo / money | Opaque UUID strings. UTC ISO 8601 timestamps become `Instant`. WGS84 lat/lon. Money is integer minor units plus an ISO 4217 currency. |
| Pagination | Cursor based (`cursor` → `next_cursor`) |
| Freshness | `as_of` and `valid_until` become `Freshness`. The UI shows a stale banner after `valid_until`. |
| Idempotency | Retried mutations send `Idempotency-Key` (a UUID per logical mutation) |
| Logging | Tokens, coordinates and personal data are never logged |

## Screens

_Feature lanes add one section per screen using this template:_

```
### <Screen> (`<Route>`)
- Endpoints: METHOD /path (purpose)
- Required response fields: ...
- Request fields sent: ...
- Auth / entitlement: Public | Account | Plus:<FEATURE>
- States handled: loading, content, empty, offline (cached?), stale, permission denied, session expired, not configured, error
- Caching: none | Room table <name> (TTL / freshness rule) | DataStore
- Integration status: see INTEGRATION_MATRIX.md
```
