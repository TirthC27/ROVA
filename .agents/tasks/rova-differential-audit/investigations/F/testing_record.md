# Investigation F — testing record

Format: TASK_SPEC §21 (test ID, purpose, exact command, environment, dependencies, test data source, expected, actual, status, evidence).

Common environment for TEST-F-003 to TEST-F-020 ("F runtime harness"):
- Script `scratch/F/harness/f_run.sh` (deleted after the run; logic adapted from the baseline `tools/audit_run.sh`). For each ref it runs `git archive <sha> backend contracts` into `scratch/F/rt/src-<label>`, `uv sync --frozen --python 3.12.13`, creates database `rova_f_<label>` on a disposable PostgreSQL 16.10 + PostGIS 3.4 (conda-forge via micromamba, data directory `scratch/F/rt/pgdata`, port 55446, TCP only, trust auth, stopped by an EXIT trap) and runs pytest inside `env -i` with BestTime disabled (`ROVA_BESTTIME_ENABLED=false`, empty keys, dead base URL), Wikidata ingestion off, local storage, and all HTTP proxies pointed at 127.0.0.1:9. No checkout was built or run in place; no application file was changed.
- Refs: main = 63bcb0e525d6ff1c9c148ea19a058875fc01ead7; pr11 = 01591766666ec505863aa6c17e4ec2107327f310; pr15 = 68cbe7066c9447a27caf8f0f661b6d67c69d3500 (contains #11, #13, #14); snapshot = b9abaf998bfbf47975dfe195301a2f554248bf9d (historical only).
- Probe file `test_agentf_probes.py` (copied only into the exported tree). Probes p01–p05, p07, p10, p22, p23 reuse the baseline agent B probe logic; f01–f09 are new. Test data: synthetic users signed in through the test JWKS, factory destinations near (15.0469, 73.9750), synthetic 100×100 JPEG. Results appended to `out/probe_results.jsonl` (values copied into finding_evidence.json).
- Final invocations: `bash harness/f_run.sh main=63bcb0e… pr11=0159176…` then `bash harness/f_run.sh pr15=68cbe70… snapshot=b9abaf9…`.

| Test ID | Purpose | Command | Expected | Actual | Status |
|---|---|---|---|---|---|
| TEST-F-000a | First harness attempt (background `nohup`) | `nohup bash harness/f_run.sh … &` | harness runs | Background process did not survive the tool call; no output, no rt/ directory | NOT EXECUTED (re-run in foreground) |
| TEST-F-000b | First foreground attempt | `bash harness/f_run.sh main=…` | PostgreSQL starts | `pg_ctl` failed: Unix socket path longer than 107 bytes. Fixed by `-c unix_socket_directories=''` (TCP only) | FAIL (environment; corrected) |
| TEST-F-000c | Second foreground attempt | same | probes meaningful | Every creator application returned 422 because the synthetic email used the reserved `.test` TLD, which `EmailStr` rejects. Fixture changed to `example.com`; this run's results discarded | FAIL (harness fixture; corrected) |
| TEST-F-001 | Android creator-form handle rules on a 26-value corpus | `java AndroidHandles.java android/feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorViewModels.kt corpus.json` (corretto-21; the X and IG regexes are read from the main source, the isHandle wrapper is transliterated) | per-value accept/reject for both fields | 52 results; patterns X=`(?:@?[A-Za-z0-9_]{1,15}\|https://(?:www[.])?(?:x\|twitter)[.]com/[A-Za-z0-9_]{1,15}/?)`, IG=`(?:@?\|https://(?:www[.])?instagram[.]com/)[A-Za-z0-9._]{1,30}` | PASS (executed) |
| TEST-F-002 | Backend `ApplicationCreate` on the same corpus | `python handles_backend.py corpus.json <label>` per ref | per-value accept/reject | main/pr11/pr15 identical: agree with Android on 31/52; 0 Android-accepted values rejected (the 2 nominal ones are `" @asha "`, which Android trims before sending); 19 values accepted only by the backend (cross-platform links, dotted names, 16–30 char X names). snapshot: agrees on 50/52 (same whitespace pair), 0 backend-only | PASS (executed) |
| TEST-F-003 | p01 wishlist page 2 | probe | page 2 = 200 | main 500 internal_error; pr11 200; pr15 200 | FAIL main / PASS pr11, pr15 |
| TEST-F-004 | p02 my footprints page 2 | probe | 200 | main 500; pr11 200; pr15 200 | FAIL main / PASS pr11, pr15 |
| TEST-F-005 | p03 notifications page 2 | probe | 200 | main 500; pr11 200; pr15 200 | FAIL main / PASS pr11, pr15 |
| TEST-F-006 | p04 creator referrals page 2 | probe | 200 | main 500; pr11 200; pr15 200 | FAIL main / PASS pr11, pr15 |
| TEST-F-007 | p05 rewards ledger page 2 (control) | probe | 200 | 200 on all three | PASS |
| TEST-F-008 | p07 GET /footprints after visited destination deactivated | probe | 200 | 500 internal_error on main, pr11, pr15 | FAIL (all) |
| TEST-F-009 | p10 malformed cursor on /footprints/community, /footprints, /creators/referrals | probe (3 params) | 400 invalid_cursor with X-ROVA-Mode and X-Request-Id | main: 500, both headers missing (3/3); pr11 and pr15: 400 invalid_cursor, both headers present (3/3) | FAIL main / PASS pr11, pr15 |
| TEST-F-010 | p22 photo visibility (pending, after consent revocation, after delete) | probe | pending anon 404, owner 200; after revoke 404; after delete 404 | pending anon 404, owner 200 on all; after revoke 200 and after delete 200 on main, pr11, pr15 | FAIL (all) |
| TEST-F-011 | p23 creator with referrals deletes account | probe | 200, application rows gone | 200, 0 rows left on all | PASS |
| TEST-F-012 | f01 application handle combinations (terms published) | probe (6 cases) | contract 0.11.0: IG-only 201, X-only 201, both 201, neither/null/blank 422 | main, pr11, pr15 exactly as expected (stored handles normalised: `synthetic.travels`, `synthetic_x`). snapshot: IG-only 422, X-only 422, both 201, others 422 | PASS main/pr11/pr15; snapshot differs from contract 0.11.0 (historical) |
| TEST-F-013 | f02 application with default programme row | probe | records live default | 503 creator_terms_not_published, terms_version null, capacity 100, trip_threshold 2500 on all four refs | PASS (observation) |
| TEST-F-014 | f03 non-creator verified community footprint points | probe | records points | footprint 201 community/verified; rewards 200, points_balance 0, is_creator false on main, pr11, pr15 | PASS (confirms FINDING-5502 backend rule) |
| TEST-F-015 | f04 community feed anonymity and flag | probe | no author name/id in feed; flag 204; anonymous flag 401 | as expected on main, pr11, pr15 (item keys: destination, experience_tags, helpful_count, id, my_reactions, photo_url, review, same_experience_count, sticker_id, verified, visited_on) | PASS |
| TEST-F-016 | f05 review limits | probe | records | create 101 chars 422; update 150 chars 200 on all three | PASS (confirms FINDING-1021) |
| TEST-F-017 | f06 duplicate footprints without Idempotency-Key | probe | records | 201, 201, 2 rows on all three | PASS (confirms FINDING-1511) |
| TEST-F-018 | f07 export of creator application | probe | full_name and contact_email present | export 200 with 12 sections; creator_applications fields audience_range, id, instagram_handle, status, submitted_at, x_handle; name and email absent from the whole export on main, pr11, pr15 | FAIL (NEW-F-002) |
| TEST-F-019 | f08 referral listing anonymity | probe | no referred-user identity | apply 201; listing keys attributed_at, converted_at, status; no id or name on all three | PASS |
| TEST-F-020 | f09 community summary | probe | 200 | 200 keys destination_id, footprint_count, suppressed, tags on all three | PASS |
| TEST-F-021 | Existing suites `tests/test_billing_creators.py tests/test_engagement.py tests/test_reward_catalogue.py` (+ `tests/test_cursor_validation.py` where present) | `python -m pytest -p no:cacheprovider -q <suites>` | pass | main: 28 passed; pr11: 52 passed; pr15: 52 passed | PASS |
| TEST-F-022 | Existing snapshot creator test | `python -m pytest -q tests/test_billing_creators.py -k application` at b9abaf9 | pass | 1 passed, 14 deselected | PASS |
| TEST-F-023 | Probe pytest run totals | `python -m pytest -q -rA tests/test_agentf_probes.py` | n/a | main: 9 failed, 16 passed; pr11: 2 failed, 23 passed; pr15: 2 failed, 23 passed; snapshot (`-k "f01 or f02"`): 7 passed | n/a (failures are the defects above) |
| TEST-F-024 | Android Gradle build and unit tests (incl. CreatorViewModelsTest, CreatorScreensTest) | not run | — | No Android SDK (ANDROID_HOME/ANDROID_SDK_ROOT unset, no sdkmanager; setup SOURCE_STATE.md) | BLOCKED |
| TEST-F-025 | Android instrumentation (CreatorJourneyTest, CreatorMotionTest, FootprintCropTest) and device checks | not run | — | No SDK, emulator or device | BLOCKED |
| TEST-F-026 | End-to-end Android app against a running backend | not run | — | Requires an Android build; owner-reported build PASS and test counts remain external evidence | BLOCKED |

Static checks (git/grep, no execution) are recorded with their exact commands in `finding_evidence.json` and in REPORT.md §Method.

Cleanup: PostgreSQL stopped by the EXIT trap after each run; `scratch/F/` (exported trees, virtualenvs, PostgreSQL binaries and data directory, harness) deleted at the end. No worktree was created for F.
