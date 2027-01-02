# Repository snapshot (Phase 0)

Audit date: 2026-12-31 UTC (sandbox clock; commit dates on `main` read 2027-01-01 +0530). Evidence classes follow section 24 of the task brief.

## 1. Audit base

| Item | Value | Evidence |
|---|---|---|
| Repository | `/projects/sandbox/ROVA` (`TirthC27/ROVA`) | VERIFIED |
| `main` and `origin/main` | `63bcb0e525d6ff1c9c148ea19a058875fc01ead7` | VERIFIED (`git rev-parse`; GitHub `branches` API also reports `63bcb0e`) |
| Audit worktree | `.worktrees/regional-destination-intelligence`, branch `audit/regional-destination-intelligence` at `63bcb0e` | VERIFIED |
| API contract | **0.11.0**, SHA-256 `1c0c4f33d3bc3774329eb31291e5e0519556d92a4af84151f23236aa36a668aa` | VERIFIED (`contracts/openapi.yaml:26`; hash recomputed and equal to `contracts/openapi.sha256`) |
| Android SDK | `minSdk` **33**, `targetSdk` 36, `compileSdk` 37.2 | STATICALLY VERIFIED (`android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt:25-28`) |
| `21b66d1..63bcb0e` | 9 commits (`android/initial` legal links and photo deletion, `android/ui-refresh`). No file under `backend/` or `contracts/` differs | VERIFIED (`git diff --name-only`) |

Every non-`main` remote-tracking head equals the head GitHub reported in the `branches` API, so no `git fetch` was run in the main checkout.

## 2. Pull requests

Source: `gh api repos/TirthC27/ROVA/pulls` (REST). `gh pr list` fails here because the gateway rejects GraphQL. PRs #1 to #10 are closed and merged.

| PR | State | Head (sha) → base | Contract on head | Size against base |
|---|---|---|---|---|
| #11 Sprint 4.5 defect correction | open | `fix/sprint4-5-validation-defects` (`0159176`) → `main` | 0.12.0 | 20 commits, 93 files |
| #12 Backend architecture audit (docs) | open | `docs/backend-architecture-audit` (`00106ad`) → `main` | 0.11.0 | 1 file |
| #13 Connection lifecycle, paid-provider protection | open | `backend/p0-connection-lifecycle` (`2d9e6a3`) → #11 branch | 0.12.0 | 6 commits, 23 files |
| #14 Batch 2: CPU, search, shared provider limits | open | `backend/perf-batch2` (`a3d7320`) → #13 branch | 0.13.0 | 12 commits, 47 files |
| #15 Batch 3: search KNN, gzip, HTTP caching | open | `backend/perf-batch3` (`68cbe70`) → #14 branch | 0.14.0 | 9 commits, 30 files |
| #16 Full-stack integration audit (docs) | open, draft | `audit/full-stack-integration` (`8f5d93f`) → `main` | 0.11.0 | 10 commits, 357 files |

#11 → #13 → #14 → #15 form a stack. None is merged, so `main` has none of their changes. #15 was not part of the previously reported list (#11 to #14).

## 3. Remote branches

Unmerged (ahead of `main`): the branches of #11 to #16, plus `snapshot/rova-pre-integration-audit` (`b9abaf9`, 1 commit ahead, contract 0.4.0; an Android snapshot).

Fully contained in `main` (0 commits ahead): `android/initial`, `android/ui-refresh`, `backend/initial`, `backend/osm-secondary-source`, `backend/sprint1-venue-discovery`, `backend/sprint2-besttime`, `backend/sprint3-geofencing-heartbeat`, `backend/sprint4-crowd-intelligence`, `backend/catalogue-baseline-rebuild`, `docs/sprint4-closure-fixes`, `testing/sprint4-integrated-validation`.

## 4. Active backend branches that touch this audit's areas

From `git diff --name-only` between each branch and its base (VERIFIED for file names; the code was not run). Each row shows only what that PR adds.

| Area | #11 | #13 | #14 | #15 |
|---|---|---|---|---|
| Catalogue / destinations | discovery router, `local_awareness.py` | `venues/report.py`, `scripts/venue_ingest.py` | discovery `schemas.py`, `service.py` (search) | discovery `models.py`, `router.py`, `service.py`; migration `0017` (name GiST index) |
| BestTime | `besttime/credits.py`, `service.py`, reconcile script | `credits.py`, `service.py`; migration `0015` (trigger counters) | `credits.py`, `models.py`, `read.py`, `service.py`; migration `0016` (week hours) | – |
| Geofencing / presence | `crowds/presence.py`; migration `0014` (consent generation); Android `PresenceEngine.kt` | – | – | – |
| Crowd intelligence | `crowds/router.py`, `schemas.py` | – | `crowds/router.py`, `schemas.py` | `crowds/engine.py` |
| Recommendations (Quiet Nearby) | deadline and latency bound | – | `crowds/quiet.py` (ranking projection, `primary_photo`) | `crowds/quiet.py` |

`main` migrations end at `0013`. Branches add `0014` to `0017`. A later agent who reads BestTime or Quiet Nearby code on `main` should check `origin/backend/perf-batch3` before reporting a defect as open.

## 5. Project documents read

| Document | Points that matter for this audit |
|---|---|
| `docs/HANDOVER_KIRO_LOCAL.md` | Backend-to-Android handover. Its header (2026-12-17) records a demo-only owner scope with no production deployment |
| `docs/DEVELOPMENT_STATUS.md` | Last backend update 2026-12-26 (line 6, still says contract 0.9.0, so it lags `main`). Sprint 3 release gates open (line 172) |
| `docs/INTEGRATION_MATRIX.md` | Contract 0.11.0 frozen (line 7). Geofence sync, presence, Quiet Nearby and Explore routes are listed with backend status |
| `docs/ARCHITECTURE_DECISIONS.md` | ADR-B022 venues extend `destinations` (line 591); B026 locality by containment (642); B031 BestTime demand-driven with a PostgreSQL ledger (735); B034 crowd-source precedence and cache-first Quiet Nearby (786) |
| `docs/BLOCKERS.md` | B-07 hosting open (line 16); B-08 live destination data not loaded (22); B-13 location disclosure not approved (27); B-35 no physical-device validation (142); S4-B4 BestTime retention and commercial terms open (158) |
| `docs/LOCATION_DISCLOSURE_DRAFT.md` | Draft, not approved (line 3). While `ROVA_LOCATION_DISCLOSURE_VERSION` is empty in live mode, no crowd observations are accepted |
| `docs/backend/` | `DATABASE_RESTORE.md` (canonical catalogue), `venues/`, `besttime/`, `geofencing/`, `crowd-intelligence/`, `INFRASTRUCTURE_COST_POLICY.md` (line 140: first market is India) |
| `docs/android/`, `docs/validation/` | Android screen specs; Sprint 4.5 integrated validation report |
| `.kiro/steering/rova-backend-rules.md` | BestTime: no request without a founder-approved credit allowance; a restored database has an empty credit ledger |

## 6. The full-stack integration audit (read only, PR #16)

Source: `origin/audit/full-stack-integration:docs/audit/full-stack-integration/`. It audited `main` at **`21b66d1`** (`00-preflight/REPOSITORY_SNAPSHOT.md`), before the Android UI refresh.

**What it covers:** frontend, backend, database and PostGIS, product journeys, API contracts, data readiness and seeding, integration traces, performance, reliability, crowd intelligence, testing, roadmap and handoffs. It records 130 canonical findings (22 P1, 60 P2, 48 P3) in `MASTER_FINDINGS.json` and rates seeding and production launch NOT READY (`EXECUTIVE_SUMMARY.md`).

**What it did not do:** it did not download the catalogue dump (`00-preflight/KNOWN_LIMITATIONS.md`), so its coverage figures come from committed reports. It names no launch areas (FINDING-3002). It ran no Android build or device test.

**Do not repeat** its contract reconciliation, feature matrix, screen inventory or general performance and reliability work. Re-check the findings below only as far as this audit needs. "Changed" means a file cited by the finding differs on `main` or on `backend/perf-batch3` compared with `21b66d1`; it does not say whether the defect is fixed.

| Finding | Severity and status there | Subject | Cited files changed on `main` | Changed on `perf-batch3` | Relevant to agents |
|---|---|---|---|---|---|
| 510 | P2, statically verified | Explore renders no destinations from the server's `discover` section | Yes: `ExploreScreen.kt`, `ExploreViewModel.kt`, `QuietNearbyViewModel.kt` | No | F, I, experience |
| 513 | P2, statically verified | Estimated or predicted crowd values shown unqualified | Yes: `CrowdViews.kt`, `Crowd.kt` | No | E |
| 524 | P2, statically verified | On-demand crowd lookups on routine screen opens | Yes: `QuietNearbyViewModel.kt`, `CrowdInsightsViewModel.kt` | No | C, H |
| 1004 | P2, runtime verified | `verified_quieter` compares venue-relative levels | No | Yes: `engine.py`, `quiet.py` | E, F |
| 1006 | P2, statically verified | OSM opening hours published as verified | No | Yes: `quiet.py`, `discovery/service.py` | A, F, G |
| 3500 | P1, runtime verified | Alternative's distance from the hero place shown as the user's distance | Yes: `QuietNearbyScreen.kt`, `Crowd.kt`, `strings.xml`, ViewModel | Yes: `quiet.py`, `router.py` | F |
| 3501 | P2, runtime verified | Duplicate records offered as separate alternatives | Yes (Android ViewModel only) | Yes: `quiet.py`, `discovery/service.py` | A, F |
| 4000 | P2, statically verified | Quiet Nearby waits on sequential provider calls | Yes (Android ViewModel only) | Yes: `router.py`, `besttime/service.py`, `config.py` | C, H |

A local copy of its `MASTER_FINDINGS.json` is at `.agents/tasks/rova-regional-destination-audit/phase0/integration_master_findings.json` (in the main checkout, git-ignored).
