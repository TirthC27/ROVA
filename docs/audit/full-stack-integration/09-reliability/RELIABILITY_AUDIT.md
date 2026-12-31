# Reliability audit: authentication, privacy, permissions and failure recovery (Agent I, Phase 3)

Snapshot: `main` at `21b66d148f5c474e3d59be78e90ea65ceed542bf`. This step ran as one Phase 3 branch in parallel with Agents G and H, in the same worktree with exclusive write paths. It read Phases 0 to 6 outputs (`00-preflight` to `06-data-readiness`) and did not read `07-integration`, `08-performance` or `10-crowd-intelligence`.

Companion reports:

- [AUTHENTICATION_AUDIT.md](AUTHENTICATION_AUDIT.md): sign-in, tokens, sessions, access control.
- [PRIVACY_AND_LOCATION_AUDIT.md](PRIVACY_AND_LOCATION_AUDIT.md): location, images, community content, logs, backups.
- [ERROR_HANDLING_MATRIX.md](ERROR_HANDLING_MATRIX.md): every failure type against the seven §19 expectations.
- [RELIABILITY_FINDINGS.json](RELIABILITY_FINDINGS.json): 17 findings in the 29-field schema.

## 1. Verdict for this area

The architecture is reliable by design:

- typed errors with one envelope;
- single-flight refresh that keeps the session through transient failures;
- offline-first reads that serve stale cached copies on 5xx, 429 and network loss;
- bounded background retries;
- server-side idempotency keys;
- fail-closed configuration (503 `*_not_configured`);
- a demo/live mode guard.

No P0 issue was found. One P1 blocks launch. It is a release-compliance item, not a code defect: the background-location permission is declared in every build while the Play declaration and the approvals are open (FINDING-4501).

The other problems cluster in three mechanisms:

1. **A transient failure becomes the wrong state.** Examples: a temporarily failing refresh shows "session expired" (FINDING-4502); per-IP limits shared behind NAT trigger it (FINDING-4503); malformed or captive-portal responses hide the cache (FINDING-4512); a DB outage looks like a bug (FINDING-4511).
2. **A lost response makes a retry unsafe.** Examples: footprint and tip retries change the body under the same key, so the server answers 422 and an edit then duplicates the item (FINDING-4505); a deletion retry is reported as failed (FINDING-4504); abandoned keys answer 409 for 48 h (FINDING-4513); transport-level replay of single-use POSTs (FINDING-4514, related FINDING-1019).
3. **Personal data in secondary stores.** Examples: error logs (FINDING-4506); the export file left on the device (FINDING-4510); queued offline saves deleted unsent (FINDING-4516).

## 2. Findings

| ID | Sev | Area | Title | Verification | Blocks launch |
|---|---|---|---|---|---|
| FINDING-4501 | P1 | Privacy / release | `ACCESS_BACKGROUND_LOCATION` declared in all builds while the Play declaration and approvals are open | STATICALLY VERIFIED | yes |
| FINDING-4500 | P2 | Privacy | Venue-visit consent recorded under a server-chosen version while the app shows bundled text | STATICALLY VERIFIED | no |
| FINDING-4502 | P2 | Auth | A transient refresh failure shows "session expired" on all screens, including public ones with cache | STATICALLY VERIFIED (+ TEST-4501, TEST-4510) | no |
| FINDING-4503 | P2 | Auth | Per-IP sign-in/refresh limits are shared behind NAT; others can block a user's refresh | RUNTIME VERIFIED (TEST-4510) | no |
| FINDING-4504 | P2 | Auth / privacy | A deletion retry after a lost response says "failed", loses the Play notice, and skips deletion cleanup | RUNTIME VERIFIED backend (TEST-4506), static Android | no |
| FINDING-4505 | P2 | Reliability | Footprint/tip retry with a new fix under the same key → 422, then a duplicate after an edit | RUNTIME VERIFIED (TEST-4507) | no |
| FINDING-4506 | P2 | Privacy | 500 logs contain SQL parameters (user id, free text, coarse location) | RUNTIME VERIFIED (TEST-4509) | no |
| FINDING-4507 | P3 | Auth | A suspended account can still sign in and get tokens | RUNTIME VERIFIED (TEST-4502) | no |
| FINDING-4508 | P3 | Location | Discovery collapses denied, services-off and timeout into "Choose area" | STATICALLY VERIFIED | no |
| FINDING-4509 | P3 | Location | An approximate-only grant gets "try again" advice that cannot succeed | STATICALLY VERIFIED | no |
| FINDING-4510 | P3 | Privacy | The data export file persists in the app cache after logout and deletion | STATICALLY VERIFIED | no |
| FINDING-4511 | P3 | Reliability | DB outage → 500 `internal_error`, no Retry-After | RUNTIME VERIFIED (TEST-4512) | no |
| FINDING-4512 | P3 | Reliability | Malformed bodies and captive-portal redirects hide valid cached content | STATICALLY VERIFIED | no |
| FINDING-4513 | P3 | Reliability | An abandoned idempotency key answers 409 for up to 48 h | RUNTIME VERIFIED (TEST-4508) | no |
| FINDING-4514 | P3 | Auth | OkHttp connection-failure retry can replay `/auth/refresh` and `/me/delete` | STATICALLY VERIFIED (MEDIUM CONFIDENCE) | no |
| FINDING-4515 | P3 | Privacy | Settings calls pseudonymous crowd contribution "anonymous" | STATICALLY VERIFIED | no |
| FINDING-4516 | P2 (P3 until Phase 5 round 1) | Reliability | Queued offline wishlist changes are deleted unsent on logout or expiry | STATICALLY VERIFIED | no |

**Counts.**

| Severity | Count |
|---|---|
| P0 | 0 |
| P1 | 1 |
| P2 | 7 (6 before Phase 5 round 1) |
| P3 | 9 (10 before Phase 5 round 1) |
| Total | 17 |

| Area | Count | Findings |
|---|---|---|
| Auth | 5 | 4502, 4503, 4504, 4507, 4514 |
| Privacy and location | 7 | 4500, 4501, 4506, 4508, 4509, 4510, 4515 |
| Other reliability | 5 | 4505, 4511, 4512, 4513, 4516 |

None blocks seeding or integration. None concerns Hidden Gems (notes in `TMP/hidden-gems/I.md`). None is a crowd-correctness finding.

**Existing findings this audit relies on (not re-filed).**

| Finding | Severity | Issue |
|---|---|---|
| FINDING-1019 | P2 | Refresh retry signs out |
| FINDING-1011 | P2 | Forged `X-Forwarded-For` |
| FINDING-1013 | P3 | 500 drops headers |
| FINDING-1014 | P3 | Unknown references → 500 |
| FINDING-1000 | P1 | Cursor page 2 → 500 |
| FINDING-1008 / FINDING-1501 | | Public photos after unshare |
| FINDING-1009 | | Export gaps |
| FINDING-1509 | | Deletion leftovers |
| FINDING-503 | | Placeholder policy version |
| FINDING-500 / FINDING-2004 | | Sticky manual area |
| FINDING-501 / FINDING-2012 | | No in-context location prompt |
| FINDING-519 | | OS permission changes not reported |
| FINDING-2504 | | Error codes dropped |
| FINDING-509 / FINDING-1018 / FINDING-2017 | | Live configuration, sign-in impossible |

## 3. Reliability mechanisms reviewed

| Mechanism | Where | Assessment |
|---|---|---|
| Error envelope | `backend/app/core/errors.py`; `SafeApiCall.kt` | One shape for every handled error. Android also accepts FastAPI `detail` (Agent E: 36 real bodies, all envelopes) |
| Token refresh | `TokenRefreshAuthenticator.kt`, `DefaultSessionRepository.kt` | Single-flight; non-cancellable rotation; transient failures keep the session; 30 s backoff for proactive retries. Gaps: FINDING-4502, FINDING-1019, FINDING-4514 |
| Offline-first reads | `CachedReads.kt` | Stale copies on Offline/429/5xx with an "as of" banner. 403/404 delete entitlement-gated copies. Gap: FINDING-4512 |
| Idempotent mutations | `backend/app/core/idempotency.py`; `IdempotencyKeyInterceptor.kt` | Key row in its own transaction; 422 on body mismatch; 409 while in progress; client errors stored for replay; 5xx/429 release the key. Gaps: FINDING-4505, FINDING-4513 |
| Background work | `DataSync.kt` (8 attempts, exponential), `PresenceWorker` (8 attempts, 30 s exponential), wishlist replay (10 rounds, gives up on permanent errors) | Bounded; no infinite loops found |
| Timeouts | `RovaHttpClients.kt:27-30` (15/30/30/60 s); JWKS fetch 5 s (`google.py:42`) | Reasonable. Location fix 10 s with fused then platform fallback |
| Fail-closed configuration | `security.py:27-31`, `google.py:92-93`, `location.py:225-227`, `storage.py:48-52` | Runtime-checked (TEST-4514, TEST-4515). Unconfigured dependencies → 503 `*_not_configured` → Android `NotConfigured` view |
| Mode guard | `backend/app/core/mode.py` | Refuses demo/live database mixing and demo artefacts in live at startup |
| Readiness | `backend/app/main.py:99-110` | `/healthz` is liveness only (200 during a DB outage); `/readyz` checks the DB (503). The load balancer must use `/readyz` (FINDING-4511) |
| Rate limiting | `backend/app/core/ratelimit.py` | Fixed window, in-process unless Redis is configured. Auth limits are per IP only (FINDING-4503) |
| Logging | `backend/app/core/middleware.py` | Path-only access log; error log leaks parameters (FINDING-4506) |
| Account deletion | `backend/app/domains/users/service.py:209-256` | Hard delete under the presence lock; files removed after commit (TEST-4506). Retry semantics: FINDING-4504 |

## 4. Tests executed (`TMP/tests/I.json`)

| Test | What | Status |
|---|---|---|
| TEST-4500 | Access-token failure codes (7 cases) | PASS |
| TEST-4501 | Public operations with an expired token (documents 401 `token_expired`) | PASS |
| TEST-4502 | Suspended account: API, refresh, new sign-in | FAIL (sign-in still succeeds) |
| TEST-4503 | Logout revokes access, refresh and the push token | PASS |
| TEST-4504 | Cross-user access control and export separation | PASS |
| TEST-4505 | Photo EXIF/GPS stripping | PASS |
| TEST-4506 | Account deletion and retry after a lost response | PASS (backend deletion complete; retry 401 used in FINDING-4504) |
| TEST-4507 | Footprint retry with a new fix under the same key | FAIL |
| TEST-4508 | Abandoned in-progress idempotency key | FAIL |
| TEST-4509 | 500 error-log content | FAIL |
| TEST-4510 | Per-IP refresh limit shared by clients | FAIL |
| TEST-4511 | Malformed requests | PASS |
| TEST-4512 | Database unavailable | FAIL (500 instead of 503; `/readyz` correct) |
| TEST-4513 | Google JWKS unreachable | PASS |
| TEST-4514 | Google sign-in not configured | PASS |
| TEST-4515 | Session signing key missing | PASS |
| TEST-4516 | Android failure handling and location modes on a device | BLOCKED (no SDK or device; Gradle excluded this phase) |
| TEST-4517 | Real Google, Play, FCM, S3 under failure | NOT EXECUTED (real providers out of scope) |
| TEST-4518 | BestTime failure through the real client | NOT EXECUTED (paid provider stays off; fake-client tests already ran in TEST-1000) |

| | Count |
|---|---|
| Executed | 16 |
| PASS | 10 |
| FAIL | 6 |
| BLOCKED | 1 |
| NOT EXECUTED | 2 |

"FAIL" means the product expectation was not met; each FAIL backs a finding.

- **How the tests ran.** TEST-4500 to TEST-4511 are one pytest file (`TMP/harness/I/test_agenti_probes.py`) run in the exported snapshot against `rova_audit_i`. The database was created by the harness on port 55438 and dropped with `drop database` at the end of each call. TEST-4512 to TEST-4515 ran with `TMP/harness/I/nodb_probes.py` and no database.
- **Re-run.** The first run had 2 probe-code errors (a wrong expected code for a reviewer route, and a helper keyword clash). After correction, those two probes (TEST-4504, TEST-4508) were re-run once and passed their assertions.
- **No suite repeats.** The full backend suite was not re-run: Agent B ran it on this commit (TEST-1000: 545 selected, 540 passed, 5 skipped, 0 failed).
- **Evidence.** `TMP/I/probe_results.jsonl`, `TMP/I/nodb_results.jsonl`, `TMP/I/*.log`, `TMP/I/*_junit.xml`.
- **Secret scan.** The artefacts contain 0 JWT strings and 0 private-key headers. All identities and data are synthetic.
- **Safety.** No external provider was reachable: providers were disabled, and the proxies and JWKS URL pointed at a closed port. No repository or environment database URL was used. No application file was changed.

## 5. What could not be verified

1. **All Android runtime behaviour.** This covers the refresh UI path, cache fallback, deletion flow, location modes (approximate, denied, GPS off), background-location prompts, and OkHttp retry. There is no SDK, emulator or device (ENVIRONMENT_CAPABILITIES.md), and Gradle was excluded for this phase. Android statements are static; the device checks are listed in `ERROR_HANDLING_MATRIX.md`.
2. **Play Console treatment of the manifest permission** (FINDING-4501): known from policy documentation, not from an upload.
3. **Production behaviour.** There is no deployment, proxy, load balancer, Redis or log pipeline. Retention and access to logs are unknown; multi-instance rate limits are untested.
4. **Real Google sign-in, Play billing, FCM and object storage**: only the repository's test hooks were exercised.
5. **Legal adequacy of consent texts**: an owner and legal decision (B-13, B-36, B-37, B-38 are open).
6. **Changes on unmerged branches** (PRs #11 to #14, `android/initial`) were not examined. Some findings may already be addressed there (KNOWN_LIMITATIONS.md).

## 6. Recommended order (documentation only)

1. **Product owner.** Decide whether venue presence ships at launch (FINDING-4501). If it does, approve the disclosure text and bind it to the version (FINDING-4500, FINDING-4515). If it does not, keep the permission out of the launch manifest.
2. **Auth recovery as one change set.** Android maps transient refresh failures to cache/anonymous service (FINDING-4502). The backend gives a short reuse grace for the previous refresh token (FINDING-1019), and the auth client disables transport retry (FINDING-4514). Rate-limit keys move to the token or subject (FINDING-4503, with FINDING-1011).
3. **Safe retries.** Resend the identical body for footprints and tips (FINDING-4505). Make deletion confirmable (FINDING-4504). Expire abandoned idempotency keys (FINDING-4513).
4. **Log hygiene.** Set `hide_parameters` and redact (FINDING-4506). Return 503 for DB outages (FINDING-4511).
5. **P3 UX and cleanup.** FINDING-4507, 4508, 4509, 4510, 4512, 4516 (4516 raised to P2 in Phase 5 round 1: silent loss of the user's offline wishlist changes).
