# Authentication and authorization

## Sign-in (Google only)

There is no password or email login route, and no password recovery. The contract tests assert that.

```
Android Credential Manager (GetGoogleIdOption, serverClientId = ROVA_GOOGLE_OAUTH_CLIENT_IDS[0])
   -> Google ID token
POST /api/v1/auth/google {id_token, device_label?, registration?}
   -> {access_token (15 min), refresh_token (60 days, single use), user, is_new_user,
       registration_required, referral}
```

The server verifies the ID token (`app/domains/auth/google.py`):

| Check | Rule |
|---|---|
| Signature | RS256 only, key from Google JWKS (`https://www.googleapis.com/oauth2/v3/certs`), cached per `Cache-Control`, refetched on unknown `kid` (at most once per minute) |
| `iss` | `https://accounts.google.com` or `accounts.google.com` |
| `aud` | One of `ROVA_GOOGLE_OAUTH_CLIENT_IDS` |
| `exp`, `iat` | Required; 60 s leeway |
| `sub` | Required, non-empty, ≤ 255 chars; the account key is `(google, sub)` |
| Replay | Each ID token can be exchanged once (`used_id_tokens`); a reused token gets `401 id_token_replayed` |
| Profile claims | `email` is stored for display only; nothing from the token is used for authorization |

If `ROVA_GOOGLE_OAUTH_CLIENT_IDS` is empty, the server returns `503 google_sign_in_not_configured`.

## Registration (18+, Terms and Privacy)

The first sign-in creates the account and needs `registration {date_of_birth, terms_version, privacy_version,
referral?}`. `GET /auth/policies` gives the documents and the notice to show beside the action. The server computes
completed years on today's date in `Asia/Kolkata` (29 February birthdays complete a year on 1 March in other
years); the date of birth is not stored or logged. A refusal creates nothing and leaves the ID token usable. Stored:
`account_eligibility`, and `policy_records` (Terms `accepted`, Privacy `presented`). Accounts that already existed
have neither: sign-in reports `registration_required` and `POST /auth/registration` completes them. Nothing is
backfilled. This is self-declared eligibility, not age verification. Registration grants no consent or permission.

## Demo sign-in (demo environment only)

`POST /auth/demo {"account": "traveller"|"plus"|"creator"|"newcomer"|"admin"}` issues a normal ROVA session for a
seeded demo account (identity provider `demo`). In live mode it returns **404 `demo_mode_disabled`**, and the
live database can contain no `demo` identities (start-up check). Sessions, refresh, logout and authorization are
otherwise identical. See docs/DEMO_AND_LIVE_MODES.md.

## Sessions

* **Access token**: HS256 JWT (`ROVA_JWT_SIGNING_KEY`), `aud=rova-api`, `iss=rova`, claims `sub` (user id) and `sid`
  (session id), TTL 15 min. Every request checks that the session is not revoked and the user is active, so
  logout takes effect immediately.
* **Refresh token**: 256-bit opaque random value, stored as SHA-256, single use. `POST /auth/refresh` rotates it.
  Presenting an already-rotated token revokes the whole session (`401 refresh_token_reused`); the app must return to sign-in.
* **Logout**: `POST /auth/logout` revokes the session and invalidates push tokens registered from that session.
* **Account deletion**: `POST /me/delete {"confirm":"DELETE"}` ends every session at once and schedules permanent
  deletion 30 days later. During that time sign-in answers `403 account_pending_deletion`;
  `POST /auth/account/restore {id_token, confirm:"RESTORE"}` restores the account strictly before the deadline.
  Location authorization stays withdrawn. See DATABASE_SCHEMA.md for what is retained.

### Android client rules

1. Keep both tokens in encrypted storage (Android Keystore-backed).
2. On `401 token_expired`, call `/auth/refresh` once, then retry. On any other 401 code, sign out locally.
3. Serialise refresh calls. Two parallel refreshes with the same token trigger reuse detection.
4. ID tokens are single use. Request a fresh one for each sign-in attempt.

## Access levels

| Level | Requirement | Failure |
|---|---|---|
| public | none | — |
| public+ | optional bearer token (personalises results) | invalid token → 401 |
| user | valid bearer token, active session, active user | 401 / 403 `account_suspended` |
| plus | user + current Plus entitlement **checked server-side on every request** (`entitlements` table) | 403 `plus_required` |
| reviewer / admin | user + role in `user_roles` (assigned by operators via SQL/CLI only) | 403 `reviewer_required` / `admin_required` |
| service | `X-Service-Key` header; SHA-256-hashed key with the required scope (e.g. `ingest:crowd`) | 401 / 403 `scope_required` |
| webhook | Google Pub/Sub push OIDC JWT: Google-signed, `aud = ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE`, `email = ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT`, `email_verified` | 401 `invalid_webhook_signature` |

Client-side flags never grant access. The Android app may cache `GET /entitlements` and use the signed
offline proof (OFFLINE_ENTITLEMENTS.md) for offline UI. Every Plus API call is still re-checked by the server.

## Object-level authorization (IDOR)

Every user-owned resource is queried with `user_id = <token subject>`. Anything owned by another user returns
`404 not_found`, the same response as a missing resource, so IDs cannot be probed. Covered by tests for
wishlist, footprints, notifications, alerts, Local Awareness deletion and creator applications.

## Unified location authorization (2026-12-17; supersedes the `location_contribution` consent)

One disclosed location permission covers nearby discovery **and** anonymised crowd intelligence. There is no
separate crowd-contribution opt-in, approval or toggle.

| Step | Behaviour |
|---|---|
| Disclosure | The app shows the approved location disclosure (version = `required_disclosure_version` from `GET /me/location-authorization`), then the Android permission dialog. One interaction |
| Record | `PUT /me/location-authorization {granted, disclosure_version}`. Stored in `user_consents` (purpose `location`) and audited as `location_authorization.updated` |
| Grant validity | Only for the currently required disclosure version. Other versions get `422 disclosure_version_outdated`. A grant made under an older disclosure has status `reauthorization_required` and does **not** authorize observations. Unset version (live default) gives `503 location_disclosure_not_configured` |
| Crowd contribution | Automatic while status is `granted`. `POST /crowds/observations` otherwise returns `403 location_authorization_required` |
| Revocation | `granted: false` (app reports when the OS permission is revoked). New observations are refused immediately, and the user's raw observations still in the 48 h retention window are deleted |
| Discovery | Endpoints taking `lat/lon` never store them and do not require this record |
| Isolation | A `DEMO…` disclosure version is rejected in live config, and the live leak check counts demo-version location grants |

## Consents

Optional consents (`PUT /me/consents/{purpose}`, purposes `community_sharing`, `crowd_alerts`, `push_notifications`) are revocable, and revocation applies immediately. Location is **not** one of them (see above):

| Purpose | Required for | On revocation |
|---|---|---|
| `community_sharing` | Community footprints, Local Awareness posts | Footprints become private; Local Awareness posts are removed |
| `crowd_alerts` | `POST /crowd-alerts` | Subscriptions deleted; preference turned off |
| `push_notifications` | Push delivery (inbox still works) | Push disabled |

## Rate limits

Fixed-window limits, kept in Redis when `ROVA_REDIS_URL` is set and in process memory otherwise (single
instance only). The per-route limits are listed in API_ROUTES.md. Exceeding one returns `429 rate_limited`
with `Retry-After`.

## Secrets

Secrets live only in the environment or a secret manager (`.env.example` lists them). Logs never contain
query strings, tokens, purchase tokens, emails or coordinates: the access log records the path without the
query, and audit details are redacted.
