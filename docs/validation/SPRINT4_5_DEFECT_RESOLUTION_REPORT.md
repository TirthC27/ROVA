# Sprint 4.5: defect resolution report

## Verdict

**PASS WITH LIMITATIONS** (development readiness only; it does not authorize a public launch or a production release).

DEF-01 to DEF-05 no longer reproduce in their original scenarios. DEF-06 was investigated and is not a code defect, so Quiet Nearby still returns no verified alternative in the workload as originally planned. The full backend suite, Android unit tests, lint and debug APK builds pass.

CI passed on `38f8a01` in PR #11: both `test` runs (push and pull request) succeeded, each with 609 passed, 5 skipped and 2 deselected. PR #11 is not merged, and Sprint 5 has not started.

Machine-readable results: [SPRINT4_5_DEFECT_RESOLUTION_RESULTS.json](SPRINT4_5_DEFECT_RESOLUTION_RESULTS.json). Original report: [SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md](SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md).

| Item | Value |
|---|---|
| Branch | `fix/sprint4-5-validation-defects` |
| Base (merge of PR #10) | `21b66d1` |
| Before-and-after reproduction | `21b66d1` against `f088f49` |
| Full regression | `6b6d6f4` |
| Last code-side commit | `c780e66` (changes one validation script only) |
| BestTime | Mock provider only. 0 real requests, 0 real credits |
| Paid infrastructure, deployment | None |

Evidence paths that start with `verify/`, `def05/`, `def06/`, `android/` or `e2e/` are relative to `.agents/tasks/rova-sprint4-5-fix/`, which is outside git.

## 1. Remaining defects and limitations

### Open defects

| ID | Severity | Defect |
|---|---|---|
| DEF-13, DEF-14 (residual) | P3 | A request against a stalled database is not bounded under the K2 check's 20 s. A 40 s stall was answered after 27.0 s with 500 `internal_error` instead of 503 `database_unavailable`, because the timeout hit the pool pre-ping. A one-line change to `app/core/db.py` made the server drop the connection, so it was reverted. The timeouts and 503 mapping cover the other tested paths. |

### Limitations of the corrections

- **DEF-01:** reconciliation is manual. A held venue stays on cached data until someone runs `besttime_reconcile.py`. One narrow race was not tested: a different operation on the same venue can skip a stale `reserved` row while another request holds that row's single-flight marker. It cannot repeat the same operation.
- **DEF-02:** per-account trigger counters are in memory and reset on restart. The ledger's daily and monthly caps persist.
- **DEF-03:** a host behind a reverse proxy must set `FORWARDED_ALLOW_IPS`, otherwise all clients share one per-IP limit. No container image was built to test this.
- **DEF-04:** deploy the server before the app. An app build that does not send `consent_generation` can no longer contribute presence for an account that has ever withdrawn. A device that has not seen a newer generation can lose one observation.
- **DEF-05:** with a 2,000 ms provider delay and 50 or 100 cold clients, no request gets a verified alternative. `/crowds/conditions` and `/crowds/typical-week` demand are not bounded by the deadline (provider timeout 40 s).
- **DEF-06:** verified Quiet Nearby alternatives remain rare under the production limits (section 2).
- **Latency:** `crowd_conditions` p99 rose in the 7-day simulations (455 to 1,168 ms and 607 to 1,424 ms). The 30-day runs do not show the rise. The cause was not investigated.
- **P3 items left as limitations:** DEF-16, DEF-21, DEF-29, DEF-30 (section 3).

### Decisions for the founder

1. Monthly BestTime forecast cap (100 credits). It runs out in two to five simulated days at 100 users.
2. Consent audit retention (DEF-11): audit rows keep the account ID after deletion.
3. Whether the 2,500 m presence radius cap should apply to large venues (DEF-07).
4. DEF-10: the body size limit was built as ASGI middleware. No choice between that and a proxy limit is recorded. Confirm before merge.
5. `ROVA_BESTTIME_QUIET_NEARBY_PROTECTED_SHARE` is a setting the task did not ask for. It is off (0), has no unit test, and can be kept or removed.
6. The "Points redemption catalogue" row in the integration matrix needs an owner's decision on its meaning (DEF-17).

## 2. Before and after, per defect

Before is `21b66d1`. After is the fix branch at `f088f49`. `verify/run_repro.sh prefix|fix` runs `sprint4_5_failures.py K4 K5 K10`, `verify/probe.py`, the DEF-05 benchmark and the DEF-06 replay. K4, K5 and K10 together: 20 passed and 1 failed before, 21 passed and 0 failed after.

### DEF-01 (P1): duplicate paid provider requests. Fixed

| Scenario | Before | After |
|---|---|---|
| Unwritable ledger (K5), 5 demands | 5 provider calls, 10 credits, five 500s | 1 call, 2 credits |
| API killed mid-call, then restart and marker expiry | Retries bought the forecast again (3 calls, 5 credits) | 3 serial and 20 concurrent retries make 0 new calls (1 call, 2 credits). The row stays `reserved` |
| Recovery | None | `besttime_reconcile.py resolve` releases the row; the next demand retrieves (2 calls in total) |

Every call with an undetermined charge (`reserved`, or `unknown` after expiry, timeout, network error, cancellation or unexpected exception) holds the venue until reconciled. Calls known to be free or billed keep the 30-minute cooldown. The daily, monthly and 12-credit per-request caps are unchanged. Runbook: `docs/backend/besttime/README.md`. Tests: `tests/besttime/test_ledger_recovery.py`; `tests/besttime` 135 passed at `547164a`.

### DEF-02 (P2): anonymous callers could spend credits. Fixed

| Scenario | Before | After |
|---|---|---|
| Anonymous: 3 serial, 1 Quiet Nearby and 30 concurrent requests | 12 provider calls, 18 credits | 0 calls, 0 credits (`no_recent_data`) |
| Signed-in demand | 2 calls | 2 calls |

The per-account paid trigger limit is 12 per day (was 30; approved by the founder). Quiet Nearby enrichment and retries count against it, and cached reads are unaffected. Tests: `tests/besttime/test_demand_auth.py`.

### DEF-03 (P2): forwarded-header trust. Fixed

Per-IP paid limit set to 2; `verify/probe.py`.

| Scenario | Before | After |
|---|---|---|
| Shipped trust value | `*` | empty |
| Spoofed `X-Forwarded-For`, shipped value: paid of 4 attempts | 4 | 1 |
| Spoofed, shipped value: first sign-in 429 in 60 attempts | none | attempt 21 |
| Configured proxy is the peer | header honoured (4 of 4) | header honoured (4 of 4, expected) |
| Configured proxy is elsewhere | ignored (1 of 4, 429 at 21) | ignored (1 of 4, 429 at 21) |

The trust value was set through `FORWARDED_ALLOW_IPS` on the harness server. Security harness: 44 passed, 0 failed. Tests: `tests/test_forwarded_headers.py`.

### DEF-04 (P2): replay after consent regrant. Fixed

| Scenario | Before | After |
|---|---|---|
| Same event after withdrawal and new grant | `accepted`, 1 row | `stale`, 0 rows |
| Old event with a new ID and timestamp | `accepted` | `stale` |
| Current-generation event delayed 10 minutes | `accepted` | `accepted` |

**Migration and contract decision: both were required.** A client timestamp can be changed, so only a server-held version can tell an old authorization from a new one.

- Migration `0014` adds `user_consents.generation` (default 1). It is additive, and it starts accounts that are already withdrawn at 2. Downgrade drops the column. Up, down, up and drift check passed on `rova_test`.
- Contract 0.11.0 to 0.12.0 adds an optional `consent_generation`. An omitted value counts as 1.
- Evidence: the after column above, and seven end-to-end scenarios with the Android client against a real server (`verify/e2e/`): online confirmation, obsolete queue entry removed with 0 requests, obsolete upload answered `stale`, replays with changed ID, timestamp or missing field, offline event of the current generation accepted, offline withdrawal then grant, and account switching.
- Android consent unit classes: 59 passed. The per-account transaction locks and account deletion are unchanged. No device run.

### DEF-05 (P2): Quiet Nearby latency. Fixed for Quiet Nearby

**Deadline:** `ROVA_QUIET_NEARBY_DEADLINE_SECONDS` = 18 s (allowed range 0.5 to 25 s), against Android's 30 s read timeout. The configured margin is 12 s. The deadline starts inside the route handler and limits waiting on provider work, so total response time can exceed 18 s under load. The slowest measured p99 was 24.7 s, which leaves 5.3 s. A provider call that has started is allowed to finish in the background, so it is not cancelled after a possible charge.

Evidence: `multiworker_bench.py --workers 1 --only-empty-cache --clients 1 10 50 100 --provider-delay-ms 300|2000`, one worker, mock provider, same script on both trees. 0 errors in every cell. Times are seconds.

| Delay, clients | Before p50 / p95 / p99 | After p50 / p95 / p99 | Requests with a verified alternative |
|---|---|---|---|
| 300 ms, 1 | 2.8 / 2.9 / 3.0 | 2.8 / 2.9 / 2.9 | 10 to 10 of 20 |
| 300 ms, 10 | 2.6 / 6.2 / 6.3 | 3.1 / 6.4 / 6.5 | 39 to 39 of 50 |
| 300 ms, 50 | 7.3 / 26.5 / 27.8 | 8.0 / 19.5 / 19.7 | 98 to 86 of 100 |
| 300 ms, 100 | 21.7 / 32.9 / 33.2 | 16.8 / 20.3 / 20.4 | 100 to 78 of 100 |
| 2,000 ms, 1 | 16.4 / 16.5 / 16.5 | 16.4 / 16.5 / 16.5 | 10 to 10 of 20 |
| 2,000 ms, 10 | 20.0 / 40.2 / 40.2 | 18.1 / 18.5 / 18.6 | 39 to 22 of 50 |
| 2,000 ms, 50 | 50.0 / 176.7 / 186.5 | 19.1 / 21.0 / 21.7 | 98 to 0 of 100 |
| 2,000 ms, 100 | 100.5 / 202.6 / 202.6 | 21.7 / 24.6 / 24.7 | 100 to 0 of 100 |

The deadline trades verified results for answering in time. With the Android client against the fixed server, a provider taking 35 s gave HTTP 200 after 18.0 s, and one taking 50 s after 18.1 s. The before value for the client, `SocketTimeoutException after 30.0 s`, comes from `e2e/before.txt` at `d91f453` and was not rerun.

### DEF-06 (P2): no verified Quiet Nearby alternative. Not a code defect; unchanged

The replay (profile A, 30 days, 300 Quiet Nearby requests) gives 300 of 300 `unverified_only` both before and after.

**Root-cause classification:**

| Category | Classification | Evidence |
|---|---|---|
| Implementation | Not a defect. S4-D1 kept | With hero demand and no budget, the unchanged ranking gives 214 of 300 |
| Workload assumption | Primary cause in the plan as specified | `demand_fetch_share` is 0.0: 0 Quiet Nearby ledger rows; 119.9 of 127.3 candidates never matched |
| Budget limit | Legitimate; kept | The 50-credit daily cap went to destination views and typical weeks. On the simulated clock the 100-credit monthly cap binds |
| Provider data | Limitation of the replay data | 0.59 matched venues per request with hero demand |
| Community threshold | Workload density; threshold kept | At most 3 venues reached 5 contributors; the threshold is 10 |
| Harness clock | Artefact of the compressed replay | 30 days ran within one real day and hour; a simulated clock was added to the harness |

Measurements on the fix branch (`run_quiet_diagnostic.sh <dir> <variant>`). Means are per request.

| Measure | As planned | Unlimited budget | Hero demand | Unlimited and hero |
|---|---:|---:|---:|---:|
| Requests with a verified alternative (of 300) | 0 | 1 | 87 | 214 |
| Eligible candidates | 127.28 | 127.28 | 127.26 | 127.26 |
| Supported (matched) venues | 0 | 0.09 | 0.59 | 2.31 |
| Valid cached live readings | 0 | 0.08 | 0.59 | 2.31 |
| Verified low alternatives | 0 | 0.00 | 0.29 | 0.82 |
| Unknown-crowd alternatives | 127.28 | 127.2 | 126.67 | 124.95 |
| Requests with usable origin data | 123 | 210 | 100 | 244 |
| Negative-cache restrictions active | 0 | 0.01 | 0 | 0.12 |
| Credits charged | 50 | 384 | 50 | 1,172 |
| Credits charged to Quiet Nearby | 0 | 0 | 34 | 870 |

The unlimited variants are sensitivity runs. Full rejection reasons are in the JSON file. The replay runs on wall-clock time, so counts vary between runs: `def06_analysis.md` records an earlier run with 27 (hero demand) and 216 (unlimited and hero). It also records 619 and 1,008 budget-blocked forecast lookups for the as-planned and hero runs.

Against the Sprint 4 model (`besttime_cost_projection.py`, scenario C, 100 MAU, higher demand): 47 of 177 uncapped, reproduced exactly, and 0 of 177 with a 50-credit total cap. The model and replay assumptions differ, so this is a consistency check only.

On the simulated clock with hero demand and production limits, success was 8 of 300 (concentrated) and 4 of 100 (dispersed).

## 3. Low-severity findings (26 P3)

| Disposition | Count | IDs |
|---|---:|---|
| Fixed | 16 | DEF-07, 08, 09, 10, 11 (documentation), 12, 15, 17, 19, 20, 22, 23, 24, 25, 26, 27 |
| Partly fixed | 3 | DEF-13 and 14 (K2 residual above), DEF-18 (32 lint findings remain in `validation/`, from 55) |
| Already resolved in PR #10 | 3 | DEF-28, 31, 32 |
| Documented limitation | 4 | DEF-16 (no Android CI job), DEF-21 (3 map tests need local data), DEF-29 (presence p95 not re-measured), DEF-30 (no requirement IDs) |

`p3_disposition.md` counts DEF-13 and DEF-14 as fixed (19 fixed). The K2 result above moves them to partly fixed.

### 604,905 flagged against 581,922 served

604,905 venues carry the flags for automatic geofencing: active, contribution-eligible, mapped boundary, high (581,904) or medium (23,001) confidence. All have valid geometry. The server delivers only those whose greatest centroid-to-vertex distance plus 50 m is at most 2,500 m, which is 581,922. The 22,983 difference is entirely that radius cap. It is a safety restriction and was not changed. Measured with `validation/sprint4_5/simulation/geofence_eligibility_split.py`.

## 4. Verification

### Backend

| Check | Before (PR #10) | After (`6b6d6f4`) |
|---|---|---|
| Full suite, `scripts/with_local_pg.sh uv run pytest -q -W default` | 540 passed, 5 skipped, 2 deselected | 614 selected: 609 passed, 0 failed, 5 skipped; 2 deselected |
| 5 skipped catalogue tests, run on `rova_s45` | 5 passed | 5 passed |
| `ruff check` and format, OpenAPI check, API docs check, migrations up/down/up/check | | pass |
| `pip-audit` | clean, 1 ignored | clean, 1 ignored (CVE-2026-137940) |

### Failure injection, security, journeys

| Check | Before | After |
|---|---|---|
| Failure injection | 87 of 90 passed | At `f088f49`: 88 passed, 2 failed (K1, K2). K1's expectation was stale; after `6b6d6f4` K1 is 14 of 14. K2 rerun: 14 passed, 1 failed |
| Security harness | 44 checks; the A2 run of 186 journey and security checks had 3 failures | 44 passed, 0 failed |
| Journeys J1 to J10 and D | 142 checks | 140 passed, 2 failed; the script sent no `consent_generation`. After `c780e66`, D is 31 of 31 |
| Targeted pytest at `f088f49` | | 253 passed, 1 failed (stale expectation, updated); `test_sprint4_5_crowd.py` then 22 of 22 |

Original non-passing validation areas: T-K05, T-H02, T-H03 and T-G08 now pass. T-K02 still fails one check. T-I10 (verified recommendations under synthetic load) is still not met in the plan as specified (DEF-06).

### Android and APKs

Run with `--offline -Pandroid.builder.sdkDownload=false`.

| Check | Before | After |
|---|---|---|
| JVM and Robolectric unit tests | 833 passed, 3 skipped | 839 run: 836 passed, 0 failed, 3 skipped (absent local map files) |
| Lint (3 variants) | 1 error (DEF-15) | 0 errors; 11 warnings per app flavour report |
| `verifyContractPin`, `verifyExcludedFeatures` | | pass |
| Demo debug APK | built | 116,550,085 bytes, sha256 `4e1c8125c7f5b90d4e1407f799329e3f090550092e4ee105af6b52b685aef153`, signature verified |
| Live debug APK | built | 115,529,021 bytes, sha256 `863ca291f30303e57f19423fb6c2a51210f6227e94c6897e4b86b79c5424ced3`, signature verified |

APKs are not committed.

### 100-user simulations (before to after)

| Run | Requests | Quiet Nearby | Mock credits | Crowd estimated / unavailable |
|---|---:|---|---|---|
| A, 7 days | 2,545 | 69 unverified, unchanged | 50, unchanged | 102/84, unchanged |
| B, 7 days | 1,877 | 22 unverified, unchanged | 50, unchanged | 20/72, unchanged |
| A, 30 days | 11,013 | 300 unverified, unchanged | 50, unchanged | 280/482 to 278/484 |
| B, 30 days | 8,827 | 100 unverified, unchanged | 50, unchanged | 23/428 to 27/424 |
| A, 30 days, simulated clock | 11,013 | 8 available, 292 unverified, unchanged | 100, unchanged | 26/736, unchanged |
| B, 30 days, simulated clock | 8,827 | 4 available, 96 unverified, unchanged | 100, unchanged | 33/418, unchanged |

A is concentrated and B is dispersed. The simulated-clock "before" is the run made on this branch before the review fixes; the others compare with the original Sprint 4.5 runs. All responses were 200 or 304. After each cleanup no synthetic identity, presence row or open reservation remained. p95 and p99 latencies are in the JSON file.

### Catalogue and contract

| Check | Result |
|---|---|
| Fingerprint, `rova` and `rova_s45` | `d952245c2342e4a173266f41e727d8aa` on both, unchanged; 1,199,311 active venues; content checksums of 7 tables identical |
| Migration head | `rova` 0013 (untouched), `rova_s45` 0014 |
| Contract | 0.12.0; `openapi.yaml`, `openapi.sha256` and the Android `CONTRACT_PIN` agree on `4a1a37e3de9a22bc45e989d48bd36d26bf2ebc75b3bf2d39e87302e362b1a5fc` |
| Contract changes since 0.11.0 | Optional `consent_generation` (DEF-04); `{}` security entry on 10 optional-auth operations (DEF-12) |

### CI

| Commit | Result |
|---|---|
| `e6c08de` (PR #10 head) | `test` success |
| `0d77991` (earlier PR #11 head) | 3 check runs, all success |
| `38f8a01` (all code changes) | 2 `test` check runs, both success (runs 52190856825 push, 52190858050 pull request). Lint, contract and route docs, migrations and drift, tests (609 passed, 5 skipped, 2 deselected) and dependency audit passed. No artifacts |

`docker-timezones` did not run on `38f8a01` because no file in its path filter changed since `0d77991`.

## 5. PR #10 reconciliation and merge

The reconciliation removed double counting: harness checks went from 272 to 186 (86 pytest reruns) and failure-injection checks from 94 to 90. The total went from 1,744 executed, 1,738 passed to 1,654 executed, 1,648 passed, with the same 6 failures. 3 Android tests were skipped, and 2 backend `perf` and `live` tests were deselected. Details are in section P of the original report, and the original failure evidence is preserved.

PR #10 merged on 2026-12-27 at 15:54:22 UTC as `21b66d1`, after its `test` check passed on `e6c08de`. `android/scripts/cloud-sdk-setup.sh` was kept in the form that requires a person at a terminal to accept the licence.

This branch also corrects two statements in the original report that said the community threshold was k=5 (the T-I10 row and the DEF-06 affected component). The default is 10. The earlier text is in git history at `21b66d1`.

## 6. Android SDK licence record

During the validation run an agent accepted `android-sdk-license` **without the founder's authorization**. The founder had been asked and had not answered. Earlier text that claimed approval was wrong.

During the correction run the founder approved use of the existing installation, limited to the Android SDK licence. No further terms were accepted in this run, and no new SDK package was installed.

## 7. Release gates still open

- Physical-device testing. No emulator or device run was made.
- Legal and provider-contract review.
- All production release gates in section M of the original report.
- Consent audit retention approval.
- The monthly BestTime cap decision.

## 8. Checks not run

- A local full backend suite on `c780e66` and later. CI ran it on `38f8a01`.
- Failure injection, security harness, DEF-05 benchmark, DEF-06 diagnostics and Android client end-to-end runs on the last commits. They ran at `f088f49`; production code has not changed since.
- Rate-limited 100-user replay after the review fixes. It ran at `914b2c5` (367 presence 429s, no server errors).
- Simulated-clock runs at protected share 0.25, 0.5 and 0.75 after the review fixes.
- Emulator and physical device; real BestTime provider.
- 2 deselected `perf` and `live` backend tests; 3 Android map tests.
- Android client "before" latency case (taken from `d91f453`).
- Container image build for DEF-03.
- The DEF-01 single-flight race; a latency bound for crowd and typical-week demand; a matched presence benchmark (DEF-29).

## 9. Models and credits

| Step | Model observed in the workflow state |
|---|---|
| Phase 1 (PR #10), Agent A, Agent B, escalation, review, verification, this report | `claude-sonnet-5.6` |
| Agent C | `claude-haiku-5.5` |
| Workflow creation and the Opus review gate | `claude-opus-5.5` |

The Opus focused review did not run. Its step returned "Opus review not needed" after about 6 seconds, and the follow-up recorded no findings.

Kiro credits recorded in the workflow state, excluding this report step and any later step:

| Model | Credits |
|---|---:|
| Sonnet | 68.49 |
| Haiku | 34.48 |
| Opus | 4.68 |
| **Total** | **107.65** |
