# Runtime test results (Agent G, Phase 3)

Snapshot `21b66d1`. Full §21 records are in `.agents/tasks/rova-full-stack-audit/tests/G.json` (TEST-3500 to TEST-3516). Raw, redacted exchanges are in `TMP/G/live_run.json` (106 exchanges, 37 checks) and `TMP/G/demo_run.json` (214 exchanges); the JVM client results are in `TMP/G/kotlin_out/`.

## 1. Totals

| Status | Count | Tests |
|---|---|---|
| PASS | 11 | 3500, 3501, 3503, 3504, 3505, 3506, 3507, 3508, 3509, 3510, 3515 |
| FAIL | 5 | 3502, 3511, 3512, 3513, 3514 |
| BLOCKED | 1 | 3516 |
| NOT EXECUTED | 0 | |

A FAIL here means the system did not do what a user would expect. Every FAIL is an audit probe written for this phase, not a repository test, and each one reproduces a filed finding. A PASS means the server and client behaved as the code reading predicted; it does not mean the experience is acceptable (for example TEST-3500 passes while the app is empty).

## 2. Environment and safety

| Item | Value |
|---|---|
| Harness | `TMP/tools/audit_run.sh G` (empty environment, export of the audited commit, locked virtualenv) |
| Database | `rova_audit_g`, PostgreSQL 16.10 + PostGIS 3.4 on 127.0.0.1:55436, created by the harness, migrated with `alembic upgrade head`, **dropped** at the end of each run (`drop database ... with (force)` returned success in all four runs) |
| API server | `uvicorn` 0.58.0 serving `app.main:app` on 127.0.0.1:18436 only, started by `TMP/harness/G/serve.py` |
| Providers | BestTime disabled (empty keys, base URL `127.0.0.1:9/disabled`, `ROVA_BESTTIME_ENABLED=false`); no Play, FCM, S3 or Redis settings. Google sign-in verified against a JWKS generated for the run, installed with the backend's own `set_jwks` test hook |
| Secrets | JWT, entitlement, contributor-hash and download keys generated per run under `/tmp/rova-audit/g/work` (destroyed with the tool call), never printed. Tokens are redacted from every capture |
| Data | Live run: synthetic `TEST AuditG ...` rows built with `backend/tests/factories.py`. Demo run: the repository's demo seed (`python -m app.demo.seed --reset --allow-any-db`; the hidden flag is needed because the audit database name does not contain "demo"). Nothing left the disposable database |
| Kotlin client | `TMP/harness/G/kotlin` compiles `android/core/{model,common,network}` from the snapshot export on Corretto 21, Gradle 9.6.0 and Kotlin 2.4.21 (same pins as Agent E's harness) and runs `com.rova.audit.g.GLiveStackTest` against the running server. Gradle used the network only for its own distribution and Maven artifacts |
| Network | Every request under test went to 127.0.0.1. No deployed host and no database URL from repository or environment configuration was contacted |

## 3. Runs performed

| Run | Command | Result |
|---|---|---|
| Live, dry run | `bash TMP/tools/audit_run.sh G -- bash -c 'AUDIT_G_SKIP_KOTLIN=1 python $AUDIT_TMP/harness/G/run_live.py'` | Harness check only. Same server results as the recorded run; output overwritten |
| Live, recorded | `bash TMP/tools/audit_run.sh G -- bash -c 'python $AUDIT_TMP/harness/G/run_live.py'` | 106 exchanges, 37 checks (35 held, 2 reproduced defects), Kotlin exit 0, database dropped |
| Demo, first | `bash TMP/tools/audit_run.sh G -- bash -c 'python $AUDIT_TMP/harness/G/run_demo.py'` | Seed exit 0, Kotlin exit 0. The harness read the creator referral code from the wrong JSON level, so the referral step was skipped. Output overwritten |
| Demo, recorded | same command after fixing the harness | 214 exchanges, seed exit 0, Kotlin exit 0, database dropped |

The demo crowd simulation is time-based, so crowd levels differed slightly between the two demo runs (for example the third Quiet Nearby alternative). Numbers in this report come from the recorded runs.

## 4. Results

| Test | Journeys | Status | Result |
|---|---|---|---|
| TEST-3500 | S17-23, 01, 02, 05, 15 | PASS | Empty database: 25 requests, no unexpected status; explicit reasons on every empty section; 422 `location_required` for Quiet Nearby without origin; 503 `location_disclosure_not_configured` for location authorization in live defaults; 404 for profile, post and Local Experiences routes |
| TEST-3501 | S17-01 | PASS | Synthetic Google sign-in 200 (`is_new_user=true`), name and theme PATCHes 200 |
| TEST-3502 | S17-06, 10 | **FAIL** | Closed, out-of-radius and provider-live rules held. Duplicate "Twin Beach" returned twice; contributor estimate `verified_quieter` against an authorized observation; every `distance_m` measured from the hero. 9 requests per Quiet Nearby load |
| TEST-3503 | S17-07, 08, 09 | PASS | Live, observed, estimated, typical, stale, closed and no-data states kept their status, basis and source; nothing unknown became low; demand with the provider disabled spent nothing |
| TEST-3504 | S17-13 | PASS | Save persisted across an API restart; tombstone after delete |
| TEST-3505 | S17-17 | PASS | Name persisted across restart in both runs; empty name 422 |
| TEST-3506 | S17-14 | PASS | Verified shared footprint visible anonymously to another user; one reaction counted once and persisted across restart |
| TEST-3507 | S17-22 | PASS | `token_expired` → refresh → retry 200; reused refresh token revokes the session; logout revokes refresh and access |
| TEST-3508 | 03, 06 to 11, 13, 14, 21, 22 | PASS | Android client stack against the live server: expired token refreshed exactly once; all responses decoded and mapped; `Offline` and `NotConfigured(api)` mapping |
| TEST-3509 | S17-21 | PASS | API stopped: transport error; Android maps it to `Offline` |
| TEST-3510 | S17-24, 03, 04, 06, 12, 16, 18 | PASS | Demo fixture: every launch surface populated; 211 × 200, 1 × 201, 1 × 403, 1 × 500 (the 500 is TEST-3511) |
| TEST-3511 | S17-13 | **FAIL** | 101 saves: page 2 of the wishlist returns 500, so Android's full sync fails |
| TEST-3512 | S17-10 | **FAIL** | 55 origins, 542 alternatives: ordering and exclusion rules held; same-name duplicates in 23 responses, in the shown three in 2 |
| TEST-3513 | S17-12 | **FAIL** | "South Goa" by `place_id`: 2 North Goa places, no favourites; Local Awareness scoped by boundary |
| TEST-3514 | S17-11 | **FAIL** | Search page 2 repeats 4 of 20; 81-character query 422 |
| TEST-3515 | as TEST-3508 | PASS | Android client stack against the demo server; `basis=SIMULATED` reaches the domain model |
| TEST-3516 | all (UI layers), 19, 20, 21 | BLOCKED | No Android SDK, emulator, `adb` or `/dev/kvm` |

## 5. Not run, and why

| What | Why |
|---|---|
| Android Gradle builds, unit and instrumented tests of `app` and `feature/*` modules | No Android SDK (licence needs a person). Agent A recorded TEST-500, 501, 503 as BLOCKED; not repeated |
| Real providers (BestTime, Google JWKS, Play, FCM, S3/R2) | Forbidden or unconfigured; mocked as described |
| The restored venue catalogue | Dump held in a private repository |
| `--with-maps` demo seed | `pmtiles` not installed (ENVIRONMENT_CAPABILITIES.md) |
| Performance, latency, request-count measurements on a device | Agent H's scope and needs a device; sandbox timings in the run files are not product measurements |

## 6. Device handoff for the UI layers (TEST-3516)

Run the demo flavour (`:app:assembleDemoDebug`, base URL `http://127.0.0.1:8000` through `adb reverse tcp:8000 tcp:8000`) against a local demo backend seeded with `python -m app.demo.seed --reset`. Primary device: Nothing Phone (3a).

| Journey | Check on the device |
|---|---|
| S17-01 / 02 | Sign-in, setup and the "Choose area" state; pick "South Goa" and note which places appear (FINDING-3502) |
| S17-03 | Explore shows hero and three cards only (FINDING-510) |
| S17-06 / 10 | Quiet Nearby with the simulated Palolem fix: hero Agonda Beach; read the distance on each alternative card and compare with the map (FINDING-3500); look for two cards with the same name (FINDING-3501) |
| S17-07 / 08 / 09 | Destination crowd chip and "Estimated" / "Live" labels; whether "Simulated" appears anywhere (FINDING-525) |
| S17-13 | Save, kill the app, reopen; sign out and in on a second device |
| S17-18 / 19 | Pull to refresh on Explore and Quiet Nearby; switch tabs 20 times and count requests in the backend log (Agent H) |
| S17-20 | Open a destination, background for longer than its crowd `valid_until`, return: the chip must not stay current (FINDING-514) |
| S17-21 | Airplane mode with and without a cached Explore (FINDING-2010) |
| S17-22 | Shorten `ROVA_ACCESS_TOKEN_TTL_SECONDS`, wait, act: expect a silent refresh; revoke the session server-side: expect Sign-in with a cleared back stack |

## 7. Secret scan of this phase's files

Scanned `TMP/G/`, `TMP/harness/G/` and the G deliverables with patterns for JWTs, bearer headers, private keys, token fields, the synthetic key prefix and e-mail addresses. Matches: 9 strings starting with `eyJ`, all base64 JSON pagination cursors (`{"d": ...}`, `{"t": ...}`), none with the three-part JWT shape; 29 e-mail-shaped strings, of which 27 are the capture redaction marker `redacted@example.invalid` and 2 are the synthetic `audit-g@audit-g-synthetic.org` used for a creator application. Private keys, bearer headers, token fields and the synthetic key prefix: 0. Real secrets: **0**. Nothing needed redacting after the fact.
