# Shared audit specification

Conventions every agent follows. The product owner's specification (`/projects/sandbox/ROVA/.agents/tasks/rova-full-stack-audit/TASK_SPEC.md`) wins over this file on audit content. "§" refers to it.

## 1. Paths and ground rules

| Name | Path |
|---|---|
| Worktree (the only source you read) | `/projects/sandbox/ROVA/.worktrees/full-stack-audit` |
| AUD (deliverables) | `<worktree>/docs/audit/full-stack-integration` |
| TMP (intermediate) | `<worktree>/.agents/tasks/rova-full-stack-audit` |
| Scratch (does not survive a tool call) | `/tmp/rova-audit/<letter>/` |
| Audited commit | `21b66d148f5c474e3d59be78e90ea65ceed542bf` |

- Audit only (§5). Write nothing outside AUD, TMP and `/tmp/rova-audit/`.
- Use `git -C <worktree>` for every git command. Do not fetch, check out, merge, push or open PRs. Only checkpoint steps commit.
- Cite repo-relative paths and line numbers from the audited commit. Branch-only content may be quoted for context with the prefix `[not in snapshot: origin/<branch>]`; it never counts as implemented.
- Run code only through `TMP/tools/audit_run.sh` (`ENVIRONMENT_CAPABILITIES.md` §4 and §5). External providers stay disabled.
- Never print environment values, process command lines, secrets or personal data. Use `[REDACTED]`.

## 2. Agents and directory ownership

Only the owner writes to a directory.

| Letter | Role | Phase | Writes to |
|---|---|---|---|
| P0 | preflight | 0 | `AUD/00-preflight/`, `TMP/P0/`, `TMP/tools/`, `TMP/ID_REGISTRY.json` |
| A | Android consumer audit | 1 | `AUD/01-frontend/`, `TMP/A/` |
| B | backend audit | 1 | `AUD/02-backend/`, `TMP/B/` |
| C | database audit | 1 | `AUD/03-database/`, `TMP/C/` |
| D | features and journeys | 1 | `AUD/04-product/`, `TMP/D/` |
| E | contract reconciliation | 2 | `AUD/05-contracts/`, `TMP/E/` |
| F | data and content readiness | 2 | `AUD/06-data-readiness/`, `TMP/F/` |
| G | end-to-end integration | 3 | `AUD/07-integration/`, `AUD/10-crowd-intelligence/`, `TMP/G/` |
| H | performance, caching, cost | 3 | `AUD/08-performance/`, `TMP/H/` |
| I | auth, privacy, reliability | 3 | `AUD/09-reliability/`, `TMP/I/` |
| T | testing consolidation | after 3 | `AUD/11-testing/`, `TMP/T/` |
| J | adversarial review | 4 | `AUD/12-review/`, `TMP/J/` |
| R | reinvestigation | 5 | `TMP/R/`; revises the disputed findings files and their reports (§8) |
| K | consolidation | 6 | `AUD/13-roadmap/`, `AUD/14-handoffs/`, top-level files in `AUD/`, `TMP/K/` |

Each agent also owns `TMP/tests/<letter>.json`, and one file named after its letter in each shared folder: `TMP/crowd/<letter>.md` (crowd evidence for G) and `TMP/hidden-gems/<letter>.md` (notes for K). `TMP/harness/` belongs to E (contract harness sources) and `TMP/review/` to J. `TMP/PHASE_STATUS.md` and merges into `ID_REGISTRY.json` belong to P0 and the checkpoint steps.

**Crowd intelligence (§20): G is the single report owner.** E records its crowd-related evidence in `TMP/crowd/E.md` (and may file CONTRACT findings tagged `crowd`). G writes all four files in `10-crowd-intelligence/`.

Deliverable file names per agent are those in §§11 to 21 and 24 to 29. Use them exactly.

## 3. IDs

Format: `<TYPE>-<number>`, zero-padded to at least 3 digits (`FEAT-007`, `FINDING-1012`). Types: `FEAT`, `SCREEN`, `JOURNEY`, `API`, `DTO`, `DB`, `CONTRACT`, `FINDING`, `TEST`, `DEP` (dependencies).

Each agent uses only its numeric range, for **every** type:

| Agent | Range | Agent | Range |
|---|---|---|---|
| P0 | 001–499 | G | 3500–3999 |
| A | 500–999 | H | 4000–4499 |
| B | 1000–1499 | I | 4500–4999 |
| C | 1500–1999 | T | 5000–5499 |
| D | 2000–2499 | J | 5500–5999 |
| E | 2500–2999 | R | 6000–6499 |
| F | 3000–3499 | K | 6500–6999 |

**Canonical ownership** (only the owner creates these; everyone else references them):

| ID type | Owner |
|---|---|
| `FEAT`, `JOURNEY` | D |
| `SCREEN`, Android `DTO` | A |
| `API`, backend `DTO` | B |
| `DB` | C |
| `CONTRACT` | E |
| `FINDING`, `TEST`, `DEP` | whoever records it, in its own range |

`ID_REGISTRY.json` already holds preliminary `FEAT-001`–`FEAT-022` and `SCREEN-001`–`SCREEN-044`. Never renumber them. The owner may rename, add, or mark one `mergedInto`.

Parallel agents cannot see each other's new IDs:

- A keys API requirements by `method` + `path`; B issues `API` IDs; E joins them.
- Before D's journeys exist, refer to §17 journeys as `S17-01` … `S17-24` (their number in §17). D records the mapping from `S17-nn` to `JOURNEY` IDs.

Record every ID you issue in `TMP/<letter>/NEW_IDS.json`:

```json
{"agent": "B", "issued": [{"id": "API-1000", "type": "API", "name": "GET /api/v1/destinations", "sourcePath": "backend/app/domains/discovery/router.py:1"}]}
```

Checkpoint steps merge these into `ID_REGISTRY.json`. Do not edit the registry yourself.

## 4. Findings

File shape:

```json
{"agent": "B", "snapshotSha": "21b66d148f5c474e3d59be78e90ea65ceed542bf", "findings": []}
```

File per agent: A `01-frontend/FRONTEND_FINDINGS.json`, B `02-backend/BACKEND_FINDINGS.json`, C `03-database/DATABASE_FINDINGS.json`, D `04-product/PRODUCT_FINDINGS.json`, E `05-contracts/CONTRACT_FINDINGS.json`, F `06-data-readiness/DATA_READINESS_FINDINGS.json`, G `07-integration/INTEGRATION_FINDINGS.json` and `10-crowd-intelligence/CROWD_FINDINGS.json`, H `08-performance/PERFORMANCE_FINDINGS.json`, I `09-reliability/RELIABILITY_FINDINGS.json`.

Every finding has all of these keys. Use `[]`, `"NONE"` or `"UNKNOWN"` rather than leaving one out.

| § 10 # | Key | Value |
|---|---|---|
| 1 | `id` | `FINDING-…` |
| 2 | `title` | string |
| 3 | `affectedFeature` | array of `FEAT` IDs |
| 4 | `affectedJourney` | array of `JOURNEY` or `S17-nn` IDs |
| 5 | `layer` | array from `android-ui`, `android-logic`, `android-data`, `android-network`, `contract`, `backend-api`, `backend-service`, `database`, `external-provider`, `infrastructure`, `content`, `docs`, `test` |
| 6 | `severity` | `P0`, `P1`, `P2`, `P3` (§23) |
| 7 | `confidence` | `CONFIRMED`, `HIGH CONFIDENCE`, `MEDIUM CONFIDENCE`, `HYPOTHESIS`, `UNVERIFIED` |
| 8 | `verificationStatus` | `RUNTIME VERIFIED`, `AUTOMATED TEST VERIFIED`, `STATICALLY VERIFIED`, `DOCUMENTATION ONLY`, `BLOCKED`, `NOT TESTED` |
| 9 | `paths` | array of repo-relative paths |
| 10 | `lineNumbers` | array of `{"path": "...", "start": 10, "end": 24}` |
| 11 | `symbol` | array of class, function or symbol names |
| 12 | `expectedBehaviour` | string |
| 13 | `observedBehaviour` | string |
| 14 | `rootCause` | string |
| 15 | `userImpact` | string |
| 16 | `technicalImpact` | string |
| 17 | `dataIntegrityImpact` | string |
| 18 | `performanceImpact` | string |
| 19 | `infraCostImpact` | string |
| 20 | `dependencies` | array of IDs or short strings |
| 21 | `recommendedResolution` | string |
| 22 | `alternativeResolution` | string or `"NONE"` |
| 23 | `recommendedOwner` | `android`, `backend`, `database`, `contract`, `product-owner`, `infrastructure`, `content` |
| 24 | `regressionTests` | array of strings |
| 25 | `acceptanceCriteria` | array of strings |
| 26 | `complexity` | `S`, `M`, `L`, `XL` |
| 27 | `blocksSeeding` | `true`, `false`, `"UNKNOWN"` |
| 28 | `blocksIntegration` | `true`, `false`, `"UNKNOWN"` |
| 29 | `blocksLaunch` | `true`, `false`, `"UNKNOWN"` |
| | `tags` | `{"crowd": false, "hiddenGems": false, "launchScope": "LAUNCH"}`; `launchScope` is `LAUNCH`, `DEFERRED`, `FUTURE` or `UNKNOWN` |
| | `revisionHistory` | array of `{"round": 0, "by": "B", "change": "created", "reason": "..."}`; append only |

Record evidence inside `observedBehaviour`. Put supporting `TEST` IDs in `dependencies`. Existing code does not prove runtime behaviour: without a test or run, the strongest status is `STATICALLY VERIFIED`. Never invent a measurement, path or line number.

## 5. Test records (§21)

`TMP/tests/<letter>.json`:

```json
{"agent": "P0", "snapshotSha": "…", "tests": [{
  "testId": "TEST-001", "purpose": "", "command": "", "environment": "", "dependencies": [],
  "testDataSource": "", "expected": "", "actual": "", "status": "PASS", "evidence": ""}]}
```

`status`: `PASS`, `FAIL`, `BLOCKED`, `NOT EXECUTED`, `NOT APPLICABLE`. A blocked test is never a pass. One record may cover a whole suite run; give the pass, fail and skip counts in `actual`. Keep logs in `TMP/<letter>/` (no secrets, under 5 MB). Before running a suite, read the other `TMP/tests/*.json` files so it is not run twice on the same commit.

## 6. Disposable databases

The harness creates these. Data lives under `/tmp/rova-audit/<letter>/` and is destroyed when the tool call ends.

| Letter | Database | Port |
|---|---|---|
| P0 | `rova_audit_p0` | 55431 |
| B | `rova_audit_b` | 55432 |
| C | `rova_audit_c` | 55433 |
| E | `rova_audit_e` | 55434 |
| F | `rova_audit_f` | 55435 |
| G | `rova_audit_g` | 55436 |
| H | `rova_audit_h` | 55437 |
| I | `rova_audit_i` | 55438 |
| R | `rova_audit_r` | 55439 |
| T | `rova_audit_t` | 55440 |

Only synthetic fixtures. No other database may be contacted.

## 7. Hidden Gems (§31.1)

Status of `FEAT-011`: **UNDER DEVELOPMENT — INTENTIONALLY DEFERRED.**

- Audit what exists: Android UI, backend capability, contract, database, content needs, caching and prefetch dependencies, remaining work.
- Missing or incomplete Hidden Gems functionality is **not** a defect or launch blocker. Do not file it as a finding with `blocksLaunch: true`, do not put it in the roadmap, and do not recommend removing its code or UI.
- Crashes, performance degradation, wrong navigation, unnecessary API use or breakage of launch features **caused by** its code are ordinary findings, with `tags.hiddenGems: true` and `launchScope: "LAUNCH"`.
- Exclude its unfinished parts from readiness counts and percentages; list them separately.
- F documents its seeding needs in a separate section. Every agent leaves notes in `TMP/hidden-gems/<letter>.md`; K writes `14-handoffs/HIDDEN_GEMS_DEVELOPMENT_STATUS.md`.

## 8. Review and correction (§24, §25)

J verifies every P0 and P1 against source. Disputed findings keep their ID; R appends to `revisionHistory` and never deletes a rejected finding. At most two rounds. R is one fresh session acting for the original investigators.
