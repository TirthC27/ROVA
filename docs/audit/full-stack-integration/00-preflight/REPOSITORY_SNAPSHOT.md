# Repository snapshot (Phase 0)

**Classification: PARTIALLY COMPLETE.** `main` holds a working-source Android app, backend, migrations and contract, so the audit can proceed. It does not hold 38 commits of open backend and Android work (PRs #11, #13, #14), the `android/initial` legal and photo-deletion commit, any Android performance audit, or a minSdk 33 change. No unconditional launch verdict is possible from this snapshot alone.

Machine-readable copy: `REPOSITORY_SNAPSHOT.json`.

## 1. What is audited

| Item | Value |
|---|---|
| Repository root | `/projects/sandbox/ROVA` |
| Audit worktree | `/projects/sandbox/ROVA/.worktrees/full-stack-audit` |
| Audit branch | `audit/full-stack-integration` |
| Audited commit | `21b66d148f5c474e3d59be78e90ea65ceed542bf` (merge of PR #10, 2026-12-27) |
| Base | `main`, equal to `origin/main` |
| Clone | full (not shallow) |
| Tag | `v0.1.0` (`b2acb66`, contained in `main`) |
| Uncommitted changes at start | none in the audit worktree |
| Untracked application files at start | none. The main checkout shows only `.worktrees/full-stack-audit/` as untracked |
| Git-ignored | `.agents/` is ignored by the global git config (`/root/.config/git/ignore`) |

Every agent reads source at this commit. Remote refs were not fetched; all 14 non-`main` remote-tracking heads matched GitHub's branch list (`gh api .../branches`) when queried on 2026-12-30 and 31 (sandbox clock).

**Local work may be missing.** A cloud session cannot see uncommitted files on the owner's machine. The message of `cab2a85` (on `origin/android/initial`) says "other working-tree changes stay uncommitted", so such changes existed on 2026-12-26.

## 2. Pull requests #11 to #14

Source: `gh api repos/TirthC27/ROVA/pulls/<n>` and `git merge-base --is-ancestor`.

| PR | Title | State | Merged | Base ← head | Head SHA | Test-merge SHA | In `main`? |
|---|---|---|---|---|---|---|---|
| #11 | Sprint 4.5 validation defect correction (DEF-01 to DEF-06, P3, escalations) | open | no (`merged_at` null) | `main` ← `fix/sprint4-5-validation-defects` | `01591766666ec505863aa6c17e4ec2107327f310` | `e30d7670b104795ea059c2028e4df16fd6d661b0` | no |
| #12 | docs(audit): backend architecture audit 2026-12-29 | open | no | `main` ← `docs/backend-architecture-audit` | `00106ad21929d070528bd3a50ec598d6e41bb971` | `9121e33a028ebdd3b627c0724a10bd6d36cd2949` | no |
| #13 | Backend P0: connection lifecycle and paid-provider protection | open | no | `fix/sprint4-5-validation-defects` ← `backend/p0-connection-lifecycle` | `2d9e6a3be0fac2ec48547545c4093f94f31e2847` | `c9220f203415fb66e0cbfadb13407bf96b2e59c6` | no |
| #14 | Backend batch 2: CPU, search, Quiet Nearby photos, shared provider limits, metrics | open | no | `backend/p0-connection-lifecycle` ← `backend/perf-batch2` | `a3d73203371a510a58e9de069fb4e3c9dd10beea` | `08874460350f9e142e5c4f598a1d7439599c6834` | no |

Neither the head commits nor the test-merge commits are ancestors of `main`. The test-merge commits are not present in the local clone at all.

PRs #11 → #13 → #14 are stacked: each head is an ancestor of the next. PR #12 is independent. PRs #1 to #10 are closed and merged.

## 3. Remote branches

| Branch | Head | Commits in `main..ref` | `git diff --stat main...ref` | Absent from `main` |
|---|---|---|---|---|
| `backend/perf-batch2` | `a3d7320` | 38 | 127 files, +8022 −561 | See below (PR #14, includes #13 and #11) |
| `backend/p0-connection-lifecycle` | `2d9e6a3` | 26 | 103 files, +5675 −472 | See below (PR #13, includes #11) |
| `fix/sprint4-5-validation-defects` | `0159176` | 20 | 93 files, +4705 −458 | See below (PR #11) |
| `docs/backend-architecture-audit` | `00106ad` | 3 | 1 file, +970 | `docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md` (PR #12) |
| `android/initial` | `cab2a85` | 1 | 23 files, +2209 −4 | See below |
| `backend/catalogue-baseline-rebuild` | `c8f10a1` | 0 | none | nothing |
| `backend/osm-secondary-source` | `cabe00a` | 0 | none | nothing |
| `backend/sprint4-crowd-intelligence` | `7947ffa` | 0 | none | nothing |
| `testing/sprint4-integrated-validation` | `e6c08de` | 0 | none | nothing |
| `backend/initial`, `backend/sprint1-venue-discovery`, `backend/sprint2-besttime`, `backend/sprint3-geofencing-heartbeat`, `docs/sprint4-closure-fixes` | see JSON | 0 | none | nothing |

Full commit subjects and file lists are in `REPOSITORY_SNAPSHOT.json` under `remoteBranches`.

### PR #11 (`fix/sprint4-5-validation-defects`)

- Backend: forwarded headers trusted only from configured proxies; no repeat of a paid call with an unrecorded outcome; holds on undetermined BestTime charges; sign-in required for paid demand retrieval; request body limit (`app/core/bodylimit.py`); migration `0014` (consent generation).
- Contract: 0.12.0 (`consent_generation`, optional sign-in declared on 10 operations).
- Android: 12 files in `android/core` (presence events carry the consent generation; DTOs gain `consent_generation`), `DestinationScreen.kt` (day-name locale), and the contract pin.

### PR #13 (`backend/p0-connection-lifecycle`), on top of #11

- Database connections released while single-flight followers wait; pool and idle-transaction time bounded.
- Paid-provider trigger counters moved to PostgreSQL (migration `0015`); unreconciled paid-call holds reported.
- `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md`.

### PR #14 (`backend/perf-batch2`), on top of #13

- BestTime typical week read from a trigger-maintained array (migration `0016`); circuit breaker and in-flight cap shared across processes.
- Fewer auth and discovery queries; prefix-only search under 3 characters.
- Quiet Nearby ranks a column projection and adds `primary_photo`; contract 0.13.0.
- Three new admin operations (`adminBestTimeHolds`, `adminResolveBestTimeHold`, `adminMetrics`), bringing 113 operations to 116. Metrics logging.

### `android/initial` (commit `cab2a85`, added after PR #3 merged)

Each file in this commit is either missing from `main` or differs from it.

- Six legal documents and their renderer under `rova-landing/` (the directory does not exist on `main`).
- `LegalLinks.kt` and Legal entries in Settings, sign-in links and the ROVA Plus pre-purchase disclosure. On `main`, the sign-in Terms and Privacy labels are plain `Text` with no click handler.
- Backend: when a post or report is deleted or its photo detached, mark the photo `removed` and delete the file (`media.discard`, `media.remove_file`). Neither function exists on `main` or on `backend/perf-batch2`. This is a lead for Agent I and Agent C to verify, not yet a finding.

Nothing was fetched, checked out, merged or cherry-picked. To read branch content for context, use `git -C <worktree> show origin/<branch>:<path>` and label it "not in snapshot".

## 4. Previously referenced work

| Item | Result |
|---|---|
| Backend PRs #11 to #14 | All open, none merged (section 2) |
| Android performance optimisation batches | Not identifiable in any local or remote ref. No commit, document or branch names an Android performance batch. `main` does contain caching and request-handling code (ADR-A206 single-flight token refresh, ADR-A270 to A272 read-through cache, search debounce). The owner's batches may be uncommitted local work |
| minSdk 33 decision | **Not present.** `RovaSdk.MIN = 26` (`android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt`); ADR-A003 (`docs/ARCHITECTURE_DECISIONS.md:119`) records 26 as approved. No module overrides it, and no ref or history entry sets 33. targetSdk 36, compileSdk 37.2. **Product-owner decision needed** |
| API contract 0.4.0 or newer | Present: 0.11.0, 113 operations on 98 paths, SHA-256 `1c0c4f33…68aa`, matching `contracts/openapi.sha256` and `android/contract/CONTRACT_PIN`. 0.12.0 (PR #11) and 0.13.0 (PR #14) are unmerged |
| Backend architecture audit | Exists only on `origin/docs/backend-architecture-audit` (PR #12); it says it audited `21b66d1` |
| Android performance audit | Not found in any ref |
| Frame or performance measurements | `docs/validation/SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md` section G (backend, sandbox); no Android device measurements found |
| `docs/INTEGRATION_MATRIX.md` | Present; cites contract 0.11.0. Backend rows read `READY_FOR_INTEGRATION`; sampled rows show integration test `NOT_STARTED` |
| `docs/DEVELOPMENT_STATUS.md` | Present; its "last backend update" header cites contract 0.9.0 and lags the 0.11.0 contract |
| `docs/ARCHITECTURE_DECISIONS.md`, `docs/BLOCKERS.md`, `docs/DEMO_AND_LIVE_MODES.md` | Present |
| `docs/HANDOVER_KIRO_LOCAL.md` | Present; written for contract 0.4.0 |

## 5. Contents of the snapshot

**Android** (`android/`, 38 Gradle modules plus the `build-logic` included build):
`:app` (flavours `demo` and `live`); 17 `:core:*` (common, model, data, navigation, designsystem, ui, brand, network, database, datastore, security, session, entitlements, location, maps, testing, demo); 20 `:feature:*` (onboarding, auth, setup, explore, localawareness, search, footprints, destination, quietnearby, offlinemaps, terrain, profile, wishlist, notifications, settings, support, plus, billing, hiddengems, creator).

**Backend** (`backend/app/`): `core`, `demo`, `workers`, and `domains/` admin, auth, billing, creators, crowds (+`besttime`), discovery (+`venues`), engagement, maps, media, notifications, support, users.

**Migrations**: 13 Alembic revisions, `0001` to `0013`, linear (`backend/migrations/versions/`).

**Contract**: `contracts/openapi.yaml` (generated by `backend/scripts/export_openapi.py`).

**Architecture and integration docs**: `docs/` root files, `docs/android/`, `docs/backend/`, `.kiro/steering/rova-backend-rules.md`.

**Performance docs**: `docs/validation/`, `validation/sprint4_5/`.

**Tests**: 32 backend test modules (547 tests collected, 545 selected by default markers); 792 Android `@Test` annotations under `src/test` and 13 under `src/androidTest` (annotation counts, not executed tests).

**Infrastructure and deployment**: `backend/Dockerfile`, `backend/docker-compose.yml`, `backend/docker/`, `deploy/aws/` (templates), `deploy/venue-refresh/` (cron and systemd units).

**CI**: `.github/workflows/backend.yml` and `docker-timezones.yml`. There is no Android CI workflow.

**Test environments**: `ROVA_MODE=demo` (database `rova_demo`) and `ROVA_MODE=live` (`rova_live`), `docs/DEMO_AND_LIVE_MODES.md`.

**Dev tools**: `android/scripts/`, `android/devtools/`, `backend/scripts/`.

**Design references**: `ROVA_UI/` (owner, read-only).

No `docs/audit/` directory exists at the audited commit, so this run does not overwrite an earlier audit.
