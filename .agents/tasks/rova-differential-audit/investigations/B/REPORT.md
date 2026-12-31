# Investigation B: backend branch and capability reconciliation

ROVA_FULL_STACK_DIFFERENTIAL_AUDIT, current snapshot origin/main 63bcb0e. Audit only: no application file, schema, configuration, dependency or SDK setting was changed; nothing was merged, pushed, seeded or deployed; no paid or external provider call was possible (BestTime disabled and its URL pointed at a closed port in every run).

Deliverables in this directory: `REPORT.md` (this file), `merge_sequence_evidence.md`, `finding_evidence.json` (38 entries), `new_findings_candidates.json` (2 entries), `testing_record.md`, and `evidence/` (probe outputs, suite summaries, contract diff, capture diff, Kotlin harness summary, merge-tree outputs, copies of the runner scripts and the baseline harness files used).

## 1. Conclusions

1. **The stack is linear and correctly ordered.** #11 ⊂ #13 ⊂ #14 ⊂ #15 by git ancestry; all four branch from 21b66d1 (the baseline snapshot), which is also their merge-base with main. None is merged. #12 is docs only. The order #11 → #13 → #14 → #15 is the only incremental order git allows.
2. **Every stack head is internally green here.** CI-equivalent checks (ruff, `export_openapi --check`, `gen_api_docs --check`, Alembic upgrade/downgrade/upgrade/check, full pytest on PostgreSQL 16 + PostGIS 3.4) pass on main (540 passed), #11 (609), #13 (622), #14 (672) and #15 (685); 5 catalogue tests skipped and 2 perf/live tests deselected in each.
3. **Only #11 resolves baseline backend findings in B's scope.** Verified by re-running the baseline probes on each head: FINDING-1000, 1010, 1011, 4506 and 4511 are resolved by #11 and stay resolved through #15; FINDING-1013 is partially resolved by #11. #13, #14 and #15 add reliability, cost-control and performance capabilities but resolve none of the 38 findings in B's scope. Commit messages were leads only: #11's commits name DEF-02/DEF-03 (FINDING-1010/1011) and nothing names cursor parsing, yet the cursor fix is in #11. Nothing on the stack touches deactivated destinations (1001), verified_quieter (1004) or opening hours (1006).
4. **Baseline A (main) resolves none of the 38**, because main's backend, contracts, deploy and validation trees are byte-identical to 21b66d1. All 38 were re-verified on main and on #15: 21 at runtime by re-running the baseline probes, the other 17 statically (code read at both refs, plus per-increment diffs).
5. **The cab2a85 backend photo-deletion fix exists nowhere on main or the stack.** It survives only on cab2a85, 6a19585 and 18f170a (origin/android/initial) and the snapshot b9abaf9. FINDING-1501 stays valid on both baselines.
6. **The stack merges into main with zero textual conflicts.** minSdk 33, ui-refresh's Android code and the stack's Android edits all combine cleanly. The expected conflicts in the contract pin and DTOs are semantic, not textual: after #14/#15 the merged tree pins 0.12.0 against contract 0.14.0, and Android's own contract unit test fails on `QuietAlternative.primary_photo` (NEW-B-001).
7. **Contract 0.11.0 → 0.14.0 has no structural breaking change, and Android main decodes real 0.14.0 responses.** 144 responses captured from the #15 backend decode with main's Android DTOs with exactly the same outcomes as 144 captures from main's backend. Behaviour changes that the schema does not show are listed in §5.

## 2. Scope, method and two baselines

**Scope.** The baseline's 130 findings were read from `docs/audit/full-stack-integration/MASTER_FINDINGS.json` (read-only). B covers backend findings not owned by C (contract JSON shape), D (migrations, seeding), E (performance, caching, paid provider) or F (community, creator, social). The result is 38 findings. Some of them sit on a boundary and are marked `scope_note` in `finding_evidence.json`: 1007, 1027 (F); 1506, 1509, 3501 (D); 3502 (C); 4505 (A/F); 1010 (E; included because the brief names it). Backend-layer findings left to other owners: C: 512, 526, 1020, 1021, 1029, 2500, 2502, 3500. D: 1502-1505, 1507, 1508, 1510, 1511, 1513-1516, 1518-1520, 3000, 3003. E: 1002, 4000-4003. F: 1024, 3001, 5500, 5502. A: 509, 4502. Pointers for those are in §8.

**Two baselines (Addendum 1).** Baseline A = Android main 63bcb0e + backend main (0.11.0). Baseline B = Android main + backend 68cbe70 (#15, 0.14.0). `finding_evidence.json` carries `baseline_a_classification` and `baseline_b_classification`. The schema field `proposed_classification` holds the Baseline A value.

**Stash.** Per Addendum 1, the "local backend stash" is the backend of b9abaf9. It is treated as historical. `stash_dependent: true` means the conclusion would differ if b9abaf9's backend were used, and `stash_note` says how. No conclusion depends on anything unavailable.

**Method.**
- Git: ancestry, per-increment diffs and commit lists, `git merge-tree --write-tree` for 15 combinations, and two dangling `commit-tree` simulations (squash and merge commit of #11).
- Runtime: for each ref, a detached worktree `diffaudit-b-<label>` and a disposable PostgreSQL on 127.0.0.1:55442 (data under scratch/B), following the baseline runner `tools/audit_run.sh`. The commands were the CI steps from `.github/workflows/backend.yml`. The baseline probe files `harness/B/test_agentb_probes.py`, `harness/I/test_agenti_probes.py`, `harness/I/nodb_probes.py` and `harness/J/xff_probe.py` ran unmodified on main, #11, #13, #14, #15 and b9abaf9. The baseline capture harness `harness/E/backend/test_agente_capture.py` ran on main and #15. The baseline Kotlin DTO harness `harness/E/kotlin` ran on Android sources of main and of the merged trees.
- Static: reading every cited path at main and #15 (line numbers in `finding_evidence.json` were re-read in this run), plus per-file `git diff --numstat` across all four increments.

## 3. Increment-by-increment reconciliation

Path counts are from `git diff --name-only` per increment (main's backend equals 21b66d1's).

### main → #11 (0159176): 20 commits, 93 files, +4705/−458, contract 0.12.0, migration 0014
Paths: backend/app 25, backend/tests 12, backend/scripts 8, migrations 1, Dockerfile, .env.example, README, contracts 2, **android 14**, docs 15, validation 13.
Capabilities added or changed:
- **BestTime ledger safety (DEF-01).** Calls whose charge is undetermined hold the venue until reconciled (`credits.py`, `service.py`). `scripts/besttime_reconcile.py` resolves held calls.
- **Paid demand needs sign-in (DEF-02).** `crowds/router.py:202, 247, 562` add `fetch == "demand" and p is not None`. Anonymous callers get cached data. The per-account trigger default drops from 30 to 12 per day (`config.py`).
- **Trusted proxy (DEF-03).** The Dockerfile sets `ENV FORWARDED_ALLOW_IPS=""` and drops `--forwarded-allow-ips=*`.
- **Presence consent generation (DEF-04).** Adds `user_consents.generation` (migration 0014), `consent_generation` on LocationAuthorization, PresenceEventIn and PresenceEventResult, and Android presence changes in c1483b4.
- **Robustness (E-01..E-05).** A body-size middleware (`core/bodylimit.py`, 1 MiB JSON). DB statement and command timeouts. A 503 `database_unavailable` mapping with Retry-After. `hide_parameters=True`. Cursor validation helpers `cursor_time`/`cursor_uuid`/`cursor_int` (`core/schemas.py:102-125`).
- **Optional-auth OpenAPI markers on 10 operations (DEF-12).** Also a Quiet Nearby end-to-end deadline of 18 s, an Android day-name locale fix (DEF-15), and a protected-share setting (off).
Baseline findings resolved (verified): **1000, 1010, 1011, 4506, 4511; 1013 partially.** Tests added and passing: test_cursor_validation (24), test_db_outage (6), test_forwarded_headers (7), besttime/test_demand_auth (4), test_body_limit (4), besttime/test_ledger_recovery (15), besttime/test_quiet_deadline (6), test_presence (16, was 13).

### #11 → #13 (2d9e6a3): 6 commits, 23 files, +977/−21, contract unchanged, migration 0015
Paths: backend/app 9 (`core/db.py`, `core/errors.py`, `core/models.py`, `core/ratelimit.py`, besttime `credits.py`/`service.py`, `venues/report.py`, `workers/tasks.py`, `config.py`), tests 5, scripts 1, docs 6. No Android, no contract.
Capabilities: single-flight followers release DB connections while they wait; pool and idle-in-transaction bounds (P0-4); a stale-reservation race fix; hourly reporting of unreconciled holds; **paid-trigger counters stored in PostgreSQL** (`trigger_counters`, migration 0015), so DEF-02 limits survive restarts and are shared across workers.
Baseline findings in B's scope resolved: none. For E: shared trigger counters bear on 4001/4002.

### #13 → #14 (a3d7320): 12 commits, 47 files, +2386/−128, contract 0.13.0, migration 0016
Paths: backend/app 21 (including new `core/metrics.py`, `core/refcache.py`, and 102 new lines in `admin/router.py`), tests 12, scripts 2, contracts 2, docs 8.
Capabilities:
- Typical-week current-hour array maintained by a trigger (0016).
- A process-local cache of categories and data sources.
- A one-statement session/status/roles check.
- A Quiet Nearby column projection and **`QuietAlternative.primary_photo`** (credited Photo, 0.13.0).
- Prefix-only search under 3 characters.
- The idempotency path ends the auth read before taking its own connection.
- A **shared circuit breaker** and a **global in-flight cap** for BestTime through the ledger.
- **Admin operations** GET `/internal/admin/besttime/holds`, POST `.../holds/{usage_id}/resolve` and GET `/internal/admin/metrics`, plus metrics log lines.
Baseline findings in B's scope resolved: none. Pointers: 2500 backend half (C), 4000-4002 (E). The new admin routes do not change FINDING-1017.

### #14 → #15 (68cbe70): 9 commits, 30 files, +1197/−125, contract 0.14.0, migration 0017 (and 0016 amended)
Paths: backend/app 8 (new `core/httpcache.py`; `crowds/quiet.py`, `crowds/engine.py`, discovery `models.py`/`router.py`/`service.py`, `main.py`, `config.py`), migrations 2, tests 5, scripts 3, contracts 2, docs 9.
Capabilities:
- GiST KNN search for 3-5 characters, a GIN/KNN plan choice for 6+, and a bounded ranking cache (0017).
- gzip for JSON above 1 KB.
- **ETag/304** plus bounded `Cache-Control` on destination detail (private, at most 300 s, limited by crowd `valid_until`) and boundary (public, 3600 s).
- Quiet Nearby builds response objects only for returned alternatives.
- Migration 0016 made re-runnable.
Baseline findings in B's scope resolved: none. FINDING-1012 (search paging) still reproduces after the search rewrite: probe p11 on #15 returns 5 rows, 4 unique, and the nearest match never appears.

### Is the newest branch "correct"?
Each head passes its own checks. #15 adds no regression detected by the baseline probes: probe outcomes on #13, #14 and #15 are identical to #11's. The newest head is still not merge-ready against main as published, for two reasons. First, its Android pin is stale and Android's conformance test needs a DTO field (NEW-B-001). Second, its 0.12.0 presence rule needs #11's Android commit in the same release (NEW-B-002). See `merge_sequence_evidence.md` for orders and risks.

## 4. cab2a85 photo-deletion fix, snapshot b9abaf9 and PR #12

- **cab2a85.** It adds `media.discard()` and `media.remove_file()` (`backend/app/domains/media/service.py`, lines 122-147 in cab2a85/b9abaf9) and calls them from `delete_footprint`, `update_footprint` (photo detached) and Local Awareness `remove`. `git grep -c "async def discard"` finds it only in cab2a85, 6a19585, 18f170a and b9abaf9. It is absent from 63bcb0e, 21b66d1, 9302111, 0159176, 2d9e6a3, a3d7320, 68cbe70 and 00106ad. Commit 9302111 ("keep android/ui-refresh Android-only") restored backend/ from main and dropped it. Probe p22 on b9abaf9 shows the effect: anonymous GET after footprint delete = 404, but after consent revocation = 200. So even carried forward, the fix covers deletion and detachment, not revocation.
- **b9abaf9 backend and contract.** Its backend is an older lineage, not main's: merge-base 18f170a/764bd5e, migrations stop at 0007, and it has no BestTime module and no venue boundaries. Its five backend files changed relative to 18f170a are:
  - creator applications: `instagram_handle` and `x_handle` both required, with stricter per-network patterns, in contract 0.4.0;
  - the demo admin account limited to localhost development;
  - demo Quiet Nearby widened to 30 km when results are sparse;
  - demo seed wording;
  - one creator test.
  None of this is on main or the stack. Main's backend and the stack keep optional handles (`creators/router.py:46-47` on main, `53-54` on #15), which is what main's Android sends (5f7bb2b). Using the snapshot's handle rule would break main's Android creator application (owner: F). Merging b9abaf9 conflicts in 20 files with main and 18 with #15.
- **PR #12 (00106ad).** One file, `docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md` (970 lines), an architecture audit of main. Its P0 roadmap items P0-1 to P0-4 (DEF-01 cooldown, trusted proxy, sign-in for demand, DB timeouts and single-flight release) are implemented on #11/#13. P0-5 (backups) and P0-6 (release-like demo build) are not code on the stack. It merges cleanly with main and with #15.

## 5. Contract 0.11.0 → 0.14.0 and Android decoding

Structural diff (`evidence/contract_diff_0.11_to_0.14.json`, from the yaml that `export_openapi --check` proves equal to each head's generated schema):

| Step | Changes | Breaking for an 0.11.0 client |
|---|---|---|
| 0.11.0 → 0.12.0 | 10 operations' security now documented as optional (explore, destination detail, quiet-nearby, crowd conditions, typical-week, footprints/community, local-awareness, media, plans, support); `consent_generation` added to LocationAuthorization (response), PresenceEventIn (optional request field), PresenceEventResult (response) | none structurally |
| 0.12.0 → 0.13.0 | 3 admin operations, HoldResolution schema, `QuietAlternative.primary_photo` (nullable Photo) | none structurally |
| 0.13.0 → 0.14.0 | 304 response on GET destination detail and boundary; Cache-Control/ETag described | none structurally |

Behaviour changes visible only in descriptions or at runtime:
- anonymous `fetch=demand` is served from cache (0.12.0);
- Quiet Nearby answers within about 18 s and leaves out provider data that is not ready (0.12.0);
- an omitted `consent_generation` counts as 1, so an account that ever withdrew gets `stale` (0.12.0; NEW-B-002);
- gzip and ETag (0.14.0).

Runtime: 144 captured responses per backend. Main vs #15 differ only by additive fields (`consent_generation` on 10 captures; `alternatives[].primary_photo` with attribution on 2) and by `cache-control`/`etag` headers on 8 captures. Kotlin harness with Android main DTOs: 62 tests, 0 failures, and identical decode outcomes for both capture sets (95 decoded and mapped, 35 error-mapped, 10 no-content, 2 binary, 1 handled 304, 1 unknown route). Android main has `ignoreUnknownKeys`, no OkHttp HTTP cache and no `If-None-Match`. So ETag/304 gives it no benefit today, and gzip is handled transparently by OkHttp. These are wire-level results for core/network. They do not prove UI integration. Field-by-field ownership of the compatibility matrix stays with C.

## 6. Database migration dependencies

Main's chain ends at 0013 (`20261228_0013_contributor_secret_epoch.py`). The stack adds a linear chain on top: 0014 (down 0013, #11), 0015 (down 0014, #13), 0016 (down 0015, #14), 0017 (down 0016, #15). #15 also rewrites 0016 to be re-runnable. Alembic upgrade → downgrade base → upgrade → check passed on every head. There is no branch point or duplicate revision on main or the stack. The snapshot's chain is unrelated and older: it stops at 0007, and two files carry 0004 in their names. Data effects:
- 0014 sets generation = 2 for accounts withdrawn at migration time (relevant to NEW-B-002).
- 0017 builds its index concurrently.
Seeding readiness belongs to D.

## 7. Finding classifications (38)

| Finding | Sev | Baseline A | Baseline B | Resolution | Key evidence |
|---|---|---|---|---|---|
| 1000 | P1 | STILL VALID | ALREADY RESOLVED | PR #11 | p01-p04: page 2 500 on main, 200 on #11-#15 |
| 1001 | P1 | STILL VALID | STILL VALID | none | p07: 500 on all heads; `engagement/router.py:182` |
| 1003 | P1 | STILL VALID | STILL VALID | none | p21; training and entitlements unchanged |
| 1018 | P1 | STILL VALID | STILL VALID | none | BLOCKERS.md identical; PRODUCTION_READINESS says production not ready |
| 1501 | P1 | STILL VALID | STILL VALID | none | p22: 200 after delete and after revoke on all heads; cab2a85 fix absent |
| 1004 | P2 | STILL VALID | STILL VALID | none | p09 verified_quieter on all heads; `quiet.py:154` |
| 1005 | P2 | STILL VALID | STILL VALID | none | p20: 0 alerts on all heads |
| 1006 | P2 | STILL VALID | STILL VALID | none | `upsert.py:212` unchanged; `service.py:253` status verified |
| 1007 | P2 | STILL VALID | STILL VALID | none | p18 location_verified false on all heads |
| 1009 | P2 | STILL VALID | STILL VALID | none | p15 same export keys |
| 1010 | P2 | STILL VALID | ALREADY RESOLVED | PR #11 | p19: provider call on main, none on #11-#15 |
| 1011 | P2 | STILL VALID | ALREADY RESOLVED | PR #11 | Dockerfile; test_forwarded_headers 7 passed |
| 1012 | P2 | STILL VALID | STILL VALID | none | p11 duplicates on all heads |
| 1016 | P2 | STILL VALID | STILL VALID | none | `media/service.py:62-90` unchanged |
| 1017 | P2 | STILL VALID | STILL VALID | none | new admin routes cover BestTime holds/metrics only |
| 1019 | P2 | STILL VALID | STILL VALID | none | p16 same |
| 1506 | P2 | STILL VALID | STILL VALID | none | `router.py:121` 200; `quiet.py:34` CANDIDATE_LIMIT 200 |
| 1509 | P2 | STILL VALID | STILL VALID | none | `users/service.py:209-256` unchanged |
| 1521 | P2 | STILL VALID | STILL VALID | none | only writer and export read support_requests |
| 2013 | P2 | STILL VALID | STILL VALID | none | topics unchanged; Android rows still inert |
| 3501 | P2 | STILL VALID | STILL VALID | none | no de-duplication in quiet.rank |
| 3502 | P2 | STILL VALID | STILL VALID | none | place_center + radius; no place_id on quiet-nearby |
| 4500 | P2 | STILL VALID | STILL VALID | none | no text/version binding added |
| 4503 | P2 | STILL VALID | STILL VALID | none | i11 same on all heads |
| 4504 | P2 | STILL VALID | STILL VALID | none | i07 same on all heads |
| 4505 | P2 | STILL VALID | STILL VALID | none | i08 same on all heads |
| 4506 | P2 | STILL VALID | ALREADY RESOLVED | PR #11 | i10: no SQL parameters or free text in logs on #11-#15 |
| 5501 | P2 | STILL VALID | STILL VALID | n/a | product decision; inputs unchanged |
| 1013 | P3 | STILL VALID | PARTIALLY RESOLVED | PR #11 | p10 400 on #11-#15; unhandled 500 still without X-Request-ID |
| 1014 | P3 | STILL VALID | STILL VALID | none | p14, p17 500 on all heads |
| 1022 | P3 | STILL VALID | STILL VALID | none | `router.py:727`, `engine.py:171-178` |
| 1023 | P3 | STILL VALID | STILL VALID | none | `local_awareness.py:179-188` |
| 1025 | P3 | STILL VALID | STILL VALID | n/a | scope decision |
| 1026 | P3 | STILL VALID | STILL VALID | none | no /categories; name-only search |
| 1027 | P3 | STILL VALID | STILL VALID | none | no producers |
| 4507 | P3 | STILL VALID | STILL VALID | none | i03: suspended account still signs in |
| 4511 | P3 | STILL VALID | ALREADY RESOLVED | PR #11 | nodb n1: 503 with Retry-After and headers on #11-#15 |
| 4513 | P3 | STILL VALID | STILL VALID | none | i09 same on all heads |

Counts. Baseline A: 38 STILL VALID. Baseline B: 32 STILL VALID, 5 ALREADY RESOLVED (1000, 1010, 1011, 4506, 4511), 1 PARTIALLY RESOLVED (1013). Resolution locations: PR #11 for 6, none for 30, n/a for 2.

Launch-blocking findings in B's scope: 1000, 1001, 1003, 1018 and 1501 were blockers in the baseline. On Baseline A all five remain. On Baseline B, 1000 is resolved and 1001, 1003, 1018 and 1501 remain.

Notes on resolved items:
- 1010 changes signed-out behaviour. The Sprint 4.5 report records founder approval only for the 12-per-day limit; the owner should confirm cache-only demand for signed-out users.
- 1011 needs `FORWARDED_ALLOW_IPS` set to the reverse proxy at deployment. Otherwise every client shares the proxy's address in all per-IP limits, which makes FINDING-4503 worse.
- 4511 keeps the documented residual DEF-13/14: a stall hit during pool pre-ping can still answer 500.

## 8. Evidence for other investigations (not classified by B)

- **C.** 0.12.0 changes exactly the 10 optional-auth operations' security markers, which matches FINDING-2507's list and suggests it is resolved on #11. #14 adds `primary_photo` with attribution, the backend half of FINDING-2500. Android main does not consume it, and Android's conformance test fails until the DTO adds it (NEW-B-001). Local Awareness answers malformed cursors with 422 `invalid_cursor` (`local_awareness.py:195` on #15) while the other cursor endpoints use 400.
- **D.** Migrations 0014-0017 and the 0016 amendment (§6). DATABASE_SCHEMA.md changes on the stack bear on FINDING-1520.
- **E.**
  - #11: ledger holds, sign-in for demand, 18 s deadline.
  - #13: PostgreSQL trigger counters.
  - #14: shared circuit and global in-flight cap.
  - #15: gzip and ETag, which Android main does not use.
  The suites pass, but the paid-provider findings were not classified here.
- **F.** The b9abaf9 required-handles rule (§4) contradicts main's Android. Main and the stack both keep optional handles. FINDING-1007 and 1027 evidence is in `finding_evidence.json`.
- **A.** #11's 14 Android files: 12 untouched by main, 2 auto-merged (DestinationScreen.kt, AccountRepositoriesTest.kt). None compiled beyond core/network.

## 9. Conclusions that would differ under the b9abaf9 backend (historical)

These are marked `stash_dependent: true`:
- 1501: deletion fixed there, revocation not, so it would be PARTIALLY RESOLVED.
- 1010 and 1005: no BestTime integration there.
- 1007: no venue boundaries there.
- 1003: no legacy-observation setting there.

All other conclusions are the same under b9abaf9.

## 10. Blocked or not executed checks

- **Android Gradle build, `verifyContractPin` and Android unit tests on the merged trees** were BLOCKED: no Android SDK. The plain-JVM harness covered core/model, core/common and core/network only, so #11's core:data presence changes were not compiled against ui-refresh.
- **Container image build for the DEF-03 Dockerfile** was BLOCKED: no container runtime. It is covered by #11's tests that load `uvicorn.Config`.
- **Catalogue tests** (5 per run) were BLOCKED: no restored catalogue.
- **perf and live markers** were not executed: live calls external APIs, and perf belongs to E.
- **The full b9abaf9 backend suite** was not executed; probes only.
- **Runtime re-runs of the C/D/G harnesses** for 1506, 1509, 3501 and 3502 were not executed; these were verified statically.
- **`gh` PR metadata** was BLOCKED: gh is not authenticated. Merge state comes from git ancestry.
- The owner-reported Android build PASS and 1,001 unit tests remain external evidence. They were not reproduced, and they do not show integration.

## 11. Hygiene

- **Secret scan** of this directory before hand-off. The baseline `harness/J/secret_scan.py` found 0 matches. An extra regex pass found:
  - one generic token assignment, a synthetic FCM placeholder in a copied baseline probe file;
  - five e-mail addresses, all on reserved example domains (example.com, example.invalid, example.test);
  - no JWTs, private keys, cloud keys, bearer values or database URLs with passwords.
- **Clean-up.**
  - The disposable PostgreSQL clusters were stopped and their data directories deleted at the end of every run.
  - The detached worktrees `diffaudit-b-{main,pr11,pr13,pr14,pr15,snap}` were removed with `git worktree remove`.
  - `scratch/B/` was deleted, including the PostgreSQL install, the virtualenv, the uv and Gradle caches and the raw captures.
  - The two simulation commits (7bcae8be, 25193c09) are unreferenced objects that `git gc` will prune.
- **Git hygiene.** No git add, stash, checkout, reset or commit ran in the audit worktree. Nothing was written outside `investigations/B/` and `scratch/B/`, apart from the temporary worktrees.
