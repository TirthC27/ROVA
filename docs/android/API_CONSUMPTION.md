# API consumption (Android)

Owner: Kiro Local (Lane C maintains the shared sections, and feature lanes fill in their screen sections). For each screen this file lists the endpoints it calls, the request and response fields it needs from the backend, auth and subscription requirements, the states it handles and its caching behaviour. The contract source is in `CONTRACT_COORDINATION.md`.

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
