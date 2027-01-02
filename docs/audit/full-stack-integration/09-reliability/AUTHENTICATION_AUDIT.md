# Authentication, session and access-control audit (Agent I, Phase 3)

Snapshot: `main` at `21b66d148f5c474e3d59be78e90ea65ceed542bf`. All paths are repo-relative.

**Method.** I read the backend auth code (`backend/app/core/security.py`, `core/deps.py`, `domains/auth/*`, `domains/users/*`) and the Android session stack (`android/core/network/.../auth`, `core/session`, `core/security`, `core/data/cleanup`). Backend behaviour was run in a disposable PostGIS database (`rova_audit_i`) with synthetic Google identities, the repository's `StaticJwks` hook, and providers disabled (TEST-4500 to TEST-4515, `TMP/tests/I.json`). Android behaviour is **static only**: no SDK, emulator or device was available, and Gradle was excluded from this phase (TEST-4516 BLOCKED).

## 1. Summary

The backend auth design is sound and runtime-checked. It uses one sign-in method (Google ID token, verified server-side, single use) and short HS256 access tokens (900 s) bound to a server-side session row. Refresh tokens are opaque, single use, and revoke the session on reuse. Every authenticated request re-checks that the session is not revoked and the user is active. In TEST-4504 every cross-user access probe was refused with 404, and the reviewer and service-key routes were refused.

Android stores tokens with Tink and the Android Keystore, refreshes single-flight, keeps the session through transient failures, and clears user-scoped data at every session end.

The issues are at the edges, where a transient failure or a lost response is turned into the wrong user-visible state:

| Finding | Severity | Verification | Issue |
|---|---|---|---|
| FINDING-4502 | P2 | Static (Android) + TEST-4501, TEST-4510 | A refresh that fails only transiently (429, 5xx, network) shows "session expired" on every screen, including public screens with cached data |
| FINDING-4503 | P2 | Runtime (TEST-4510) | Per-IP limits on `/auth/refresh` (60/min) and `/auth/google` (20/min) are shared by everyone behind one address; other clients' failures blocked a valid user's refresh |
| FINDING-4504 | P2 | Runtime backend (TEST-4506) + static Android | A retried account deletion after a lost response says "could not be deleted". It drops the Play subscription notice and runs logout cleanup instead of deletion cleanup |
| FINDING-4507 | P3 | Runtime (TEST-4502) | A suspended account can still sign in and get tokens; every call then returns 403 |
| FINDING-4514 | P3 | Static, MEDIUM CONFIDENCE | OkHttp's connection-failure retry can resend `/auth/refresh` and `/me/delete` |

These are the **5 new auth issues**. Related issues already filed by other agents (not duplicated):

- FINDING-1019 (P2, retried refresh signs the user out)
- FINDING-1011 (P2, forged `X-Forwarded-For` defeats per-IP limits)
- FINDING-2504 (P3, Android drops `account_suspended` and `invalid_referral_code`)
- FINDING-2507 (P3, OpenAPI marks optional-auth operations as bearer-required)
- FINDING-509, FINDING-1018 and FINDING-2017 (P1, live configuration missing, so no one can get past sign-in)

## 2. Item-by-item (spec §19)

| Item | Backend | Android | Verdict | Evidence |
|---|---|---|---|---|
| Registration consistency | No registration route. The first Google sign-in creates `users` + `auth_identities` (unique on provider + subject). A concurrent first sign-in gets an IntegrityError (500) instead of a duplicate account (`domains/auth/service.py:34-63`) | `is_new_user` and `setup_required` drive setup | OK. The losing racer sees a generic error and retries | `backend/tests/test_auth.py` (TEST-1000) |
| Login | ID token: RS256 against Google JWKS, issuer, audience = configured client IDs, `exp`/`iat` with 60 s leeway, non-empty `sub`. HS256 alg confusion is rejected. Single use via `used_id_tokens` (`domains/auth/google.py:90-127`, `service.py:21-31`) | Credential Manager → `POST /auth/google` on the auth client (no bearer, own dispatcher) | OK. A suspended account can still sign in (FINDING-4507). Live sign-in is impossible until OAuth client IDs exist (FINDING-509, FINDING-2017) | TEST-4502, TEST-4513, TEST-4514, existing `test_auth.py` |
| Token handling | Access JWT: `sub`, `sid`, `aud=rova-api`, `iss=rova`, `jti`, 900 s TTL. A key shorter than 32 bytes fails closed with 503 `session_signing_not_configured` (`core/security.py:27-63`). Refresh: 32-byte opaque token stored as SHA-256, 60-day sliding expiry, rotated on use | Tokens are in memory plus `TinkTokenStore` (AEAD keyset wrapped by a Keystore master key, `core/security/AndroidKeystoreAeadProvider.kt`). They never reach `toString` or logs | OK | TEST-4500 (7 failure codes), TEST-4515 |
| Session restoration | n/a | `restore()` loads the stored session. An access token expired by the device clock (60 s margin) is refreshed first. Offline it stays SignedIn. A rejected refresh ends in `Expired` (`DefaultSessionRepository.kt` `restore`) | OK (static) | Code review |
| Expired sessions | 401 `token_expired`, distinct from `invalid_token` and `session_revoked` (TEST-4500). **Optional-auth (public) routes also return 401 for an expired token** (TEST-4501) | Only `token_expired` or a codeless 401 triggers a refresh. Other codes revoke locally (`TokenRefreshAuthenticator.kt:44-73`). Transient refresh failures keep the session, but the request still surfaces as `SessionExpired` | **Issue**, FINDING-4502 | TEST-4501, static |
| Refresh reuse | Reuse of a rotated token revokes the whole session and is audited (`service.py:95-108`) | Single-flight mutex, non-cancellable rotation | By design. A lost response, a transport replay (FINDING-4514) or an undecodable 200 makes the next refresh a "reuse" and signs the user out (FINDING-1019) | TEST-1021 (Agent B) |
| Logout | `POST /auth/logout` revokes the session and invalidates that session's push tokens (`service.py:124-137`). A second logout with the same token returns 401 `session_revoked` | Logout waits at most 10 s for the server, then always clears tokens and runs cleanups (`DefaultSessionRepository.kt:160-175`) | OK. Queued offline wishlist changes are deleted unsent (FINDING-4516) | TEST-4503 |
| Account switching | Push tokens move to the newest user/session that registers them (`notifications/router.py:156-175`) | `establish()` runs the LOGOUT cleanups when a different user signs in over a stored session. A normal logout already cleaned up | OK (static). The manual area and theme stay on the device (device-level preferences by design, `DataCleanup.kt:42-49`) | Code review |
| Account deletion | `POST /me/delete {confirm: "DELETE"}` hard-deletes the user (cascades), purges presence and retained observations under the presence lock, deletes local photo files, and keeps purchases unlinked and an audit row (`users/service.py:209-256`) | Success → `onAccountDeleted()` → deletion cleanup (also preferences and offline maps) | Backend OK. The **retry after a lost response is mishandled** (FINDING-4504). Support messages and cached responses outlive deletion (FINDING-1509). The export file stays on the device (FINDING-4510) | TEST-4506, existing `test_account_deletion_removes_personal_data` |
| User data separation | Every personal query filters on `p.user_id`. Foreign objects return 404 with no existence oracle | Room cache cleared on every session end. In-memory indexes are cleared | OK | TEST-4504 |
| Cache clearing | Idempotency responses are kept 48 h (FINDING-1509) | `DataCleanup.onSignedOut`: cached documents, wishlist, pending mutations, notifications, sync state, snapshots, community indexes. `onAccountDeleted` also clears preferences and offline maps | OK, except FINDING-4510 (export file) and FINDING-4516 (unsent mutations) | Static |
| Backend access control | Levels: public, user, plus, admin/reviewer, service key (`core/deps.py`). Admin and reviewer roles come from `user_roles`. Service keys are hashed and scoped | Admin APIs are not used by the app | OK. 403 `reviewer_required` and 401 `service_key_required` were observed | TEST-4504 |
| Ownership checks | `_own()` for footprints, author check for tips, `claim_for()` for photo uploads, user filter on notification read | n/a | OK. B could not edit or delete A's footprint or tip, claim A's photo, view A's pending photo, or mark A's notification | TEST-4504 |
| Secure storage | n/a | Keystore-wrapped Tink keyset. If the Keystore is unusable, the session stays in memory only. Token files are excluded from cloud backup and device transfer (`app/src/main/res/xml/data_extraction_rules.xml`) | OK (static) | Code review |
| Credential handling | Secrets are `SecretStr` from the environment. `.env.example` files have empty secret values except a placeholder `ROVA_DOWNLOAD_SIGNING_KEY` (placeholder wording, 51 characters; value not reproduced) | No secrets in the APK config template | OK. Hardening note: nothing rejects the example download-signing key in production | Pattern scan, counts below |
| Environment config | `missing_dependencies()` lists unconfigured groups. The mode marker refuses demo/live mixing at startup | Live build configuration is empty (FINDING-509) | Open launch configuration: FINDING-1018 | Agent B |

## 3. Access-token failure codes (TEST-4500)

| Case | Status | Code | Android result |
|---|---|---|---|
| No token | 401 | `unauthorized` | SessionExpired (codeless 401 → refresh attempt if a token existed) |
| Expired | 401 | `token_expired` | Single-flight refresh, then one retry |
| Wrong key, `alg: none`, wrong audience, garbage | 401 | `invalid_token` | Session revoked locally → Expired(REVOKED) |
| Session revoked or unknown | 401 | `session_revoked` | Session revoked locally |
| Suspended | 403 (API), 401 (refresh) | `account_suspended` | Forbidden (generic text); refresh → Expired(REFRESH_FAILED) |

Every 401 carries `WWW-Authenticate: Bearer`.

## 4. Cross-user access probes (TEST-4504)

User B, signed in, tried each operation on user A's data:

| Operation | Result |
|---|---|
| PATCH / DELETE A's footprint | 404 `not_found`; the row is unchanged |
| DELETE A's Local Awareness tip | 404 |
| GET A's pending photo (as B, and anonymously) | 404 / 404 (A gets 200 with `Cache-Control: private, no-store`) |
| Create a footprint with A's `photo_upload_id` | 404 |
| Mark A's notification read | 404; `read_at` stays null |
| `GET /internal/admin/media` as a normal user | 403 `reviewer_required` |
| `POST /ingest/crowd-readings` without a service key, or with a user bearer | 401 `service_key_required` |
| B's `GET /me/export` | Only B's email and no footprints or tips of A |

## 5. Secret handling checks (counts only)

- A `git grep` on the snapshot for private-key headers and common cloud/GitHub/Slack/Google key formats found 3 files, excluding `docs/audit`. Two are the AWS documentation example key in `backend/tests/test_maps.py:170` and `backend/tests/test_storage_r2_compat.py:151`; that key is public. The third is the pattern name `github_pat_` in `docs/backend/security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md:19`. **0 real secrets.**
- `backend/.env.example` and `.env.demo.example` contain database URLs with local development credentials for docker-compose (values not reproduced) and empty JWT, entitlement, contributor-hash and provider keys.
- The December 2026 incident record lists credential rotation as founder-reported. That cannot be verified from the repository, and I made no provider call to check it.
- The Android debug HTTP logger (`core/network/.../http/RedactingHttpLogger.kt`) logs no bodies, no Authorization header and no coordinates, and only allow-listed query values. Release builds install no logger.

## 6. Not verified

- Android token refresh, restoration, logout and deletion flows on a device: BLOCKED (TEST-4516). The Android parts of FINDING-4502, FINDING-4504, FINDING-4514 and FINDING-4516 are static.
- OkHttp's exact retry conditions (FINDING-4514) come from the library's documented behaviour; the library source was not inspected or run.
- Real Google sign-in, Play and FCM are not configured and are out of scope (TEST-4517).
- Multi-instance rate limiting with Redis: no Redis server (ENVIRONMENT_CAPABILITIES.md).
- Uvicorn's proxy-header behaviour against a running server: Agent B's FINDING-1011 is static.
