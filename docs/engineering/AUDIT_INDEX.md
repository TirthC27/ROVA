# ROVA audit and engineering evidence index

This index lists where each audit, handoff, decision record and performance document lives, and what state it is in. Built on 2027-01-01 from `origin` with `main` at `63bcb0e`.

**Reading unmerged documents.** Several sources are on documentation branches that are not merged. Read them without merging:

```
git fetch origin
git show origin/<branch>:<path>            # one file
git ls-tree -r --name-only origin/<branch> <dir>
```

The SHAs below pin the exact version the finding register was built from. If a branch has moved, rebuild the register (`python3 docs/engineering/tools/build_finding_register.py`) and review the diff.

## 1. Audits

| Key | Audit | PR | Branch @ SHA | Audited code | Main entry points | Evidence standard |
|---|---|---|---|---|---|---|
| FSIA | Baseline full-stack integration audit | [#16](https://github.com/TirthC27/ROVA/pull/16) (draft) | `audit/full-stack-integration` @ `8f5d93f` | `main` @ `21b66d1` | `docs/audit/full-stack-integration/EXECUTIVE_SUMMARY.md`, `MASTER_FINDINGS.json` (130 canonical + 19 merged duplicates, 29-field records), `MASTER_FEATURE_MATRIX.json`, `P0_P1_LAUNCH_BLOCKERS.md`, `14-handoffs/` | Independent review of all P1s; superseded for status by DIFF |
| DIFF | Differential integration audit | [#17](https://github.com/TirthC27/ROVA/pull/17) (draft) | `audit/differential-63bcb0e` @ `b3920fe` | A: `63bcb0e`; B: `63bcb0e` + `68cbe70` | `docs/audit/full-stack-integration-differential/DIFFERENTIAL_AUDIT_REPORT.md`, `FINDING_RECONCILIATION_MATRIX.json`, `NEW_FINDINGS.json` (FINDING-7000–7010), `LAUNCH_BLOCKERS_REVALIDATION.json`, `MERGE_SEQUENCE.json`, `API_COMPATIBILITY_MATRIX.json`, `SEEDING_READINESS.json` | Independent review APPROVED (round 2); **current authority for integration finding status** |
| HANDOFF | Implementation handoff, contract 0.14.0 | #17 | same | A and B | `docs/audit/full-stack-integration-differential/handoffs/IMPLEMENTATION_HANDOFF_0.14.0.md` | Derived from DIFF; migration chain and the `cab2a85` re-apply checked by git |
| BAA | Backend architecture audit 2026-12-29 | [#12](https://github.com/TirthC27/ROVA/pull/12) | `docs/backend-architecture-audit` @ `00106ad` | `21b66d1` | `docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md` (F-01–F-37, target architecture, cost model, roadmap) | Single document; statuses on B come from PR reports (`SOURCE_CLAIM`) unless DIFF verified them |
| RDI | Regional destination and crowd intelligence audit | [#18](https://github.com/TirthC27/ROVA/pull/18) | `docs/regional-destination-intelligence` @ `611dd8d` | `63bcb0e` | `docs/audit/regional-destination-intelligence/EXECUTIVE_SUMMARY.md`, `MASTER_AUDIT_REPORT.md`, `UNRESOLVED_DECISIONS.md` (P1–P21), `MASTER_DESTINATION_MATRIX.csv`, findings JSON in `01-catalogue/`, `03-besttime/`, `04-location/`, tables in `05-`, `06-`, `08-`, `10-` | Independent review APPROVED with 5 preserved disagreements (D1–D5); assessed `main` only |
| ANDPERF | Android performance work | none (docs not on `main`) | `snapshot/rova-pre-integration-audit` @ `b9abaf9` | Working tree on `18f170a`; code carried into `63bcb0e` (owner report) | `docs/android/performance/IMPLEMENTATION_STATUS.md`, `ROADMAP.md`, `AUDIT_REPORT.md`, `INDEPENDENT_REVIEW.md`, `BENCHMARKING.md`, `NOTHING_PHONE_3A_TESTING_GUIDE.md`, `MINSDK33_ADR_AMENDMENT.md`, `ADR_AMENDMENTS.md`, `BACKEND_HANDOFF.md`; `docs/android/DISPLAY_SCALING.md` | Owner-measured on Nothing Phone (3a); not reproduced in the cloud (no Android SDK) |

**Community audit:** no separate community audit exists on any branch as of this index. Community status is covered by:
- DIFF `COMMUNITY_STATUS.json`
- RDI `13-handoffs/COMMUNITY_CONTENT_HANDOFF.md`
- FSIA findings 508, 1502, 1503, 1504, 3001 and 539

Add the community audit here when it is published.

## 2. Backend implementation stack (application PRs; do not merge from this index)

| PR | Branch @ SHA | Base | Contract | Migration added | Reports on the branch |
|---|---|---|---|---|---|
| [#11](https://github.com/TirthC27/ROVA/pull/11) | `fix/sprint4-5-validation-defects` @ `0159176` | `main` | 0.12.0 | 0014 `20261229_0014_consent_generation.py` | `docs/validation/SPRINT4_5_DEFECT_RESOLUTION_REPORT.md` |
| [#13](https://github.com/TirthC27/ROVA/pull/13) | `backend/p0-connection-lifecycle` @ `2d9e6a3` | #11 | 0.12.0 | 0015 `20261229_0015_trigger_counters.py` | `docs/backend/performance/P0_BATCH_2026-12-29.md`, `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` |
| [#14](https://github.com/TirthC27/ROVA/pull/14) | `backend/perf-batch2` @ `a3d7320` | #13 | 0.13.0 | 0016 `20261229_0016_besttime_week_hours.py` (superseded by #15's edit) | `docs/backend/performance/BATCH2_2026-12-29.md`, `docs/backend/OBSERVABILITY.md` |
| [#15](https://github.com/TirthC27/ROVA/pull/15) | `backend/perf-batch3` @ `68cbe70` | #14 | 0.14.0 | 0017 `20261230_0017_destination_name_gist.py`; edits 0016 | `docs/backend/performance/BATCH3_2026-12-30.md`, `docs/backend/PR_STACK_REVIEW_2026-12-30.md`, `docs/backend/PRODUCTION_READINESS_2026-12-30.md` |

`main` migration head is **0013** (`20261228_0013_contributor_secret_epoch.py`). The stack is linear: 0013 → 0014 → 0015 → 0016 → 0017. Verified with `git show 68cbe70:<file>` (`revision` / `down_revision`).

Historical only: `snapshot/rova-pre-integration-audit` @ `b9abaf9`. Its backend is on contract 0.4.0 with migrations up to 0007. It is not authoritative and must never be merged.

## 3. Decision records and rules

| Document | Where | Notes |
|---|---|---|
| `docs/ARCHITECTURE_DECISIONS.md` | `main` (ADR-A*, ADR-B001–B034); ADR-B035–B044 only on the stack (`68cbe70`) | ADR-A003 on `main` still says minSdk 26; the 33 amendment is only on `b9abaf9` (FINDING-7006) |
| `.kiro/steering/rova-backend-rules.md` | `main` | Backend cost and infrastructure rules |
| `.kiro/steering/rova-audit-driven-development.md` | this branch | Consult this index and the register before changing behaviour |
| `docs/backend/INFRASTRUCTURE_COST_POLICY.md` | `main`; updated on the stack (16.6, 16.7) | Cost policy |
| `docs/BLOCKERS.md`, `docs/DEVELOPMENT_STATUS.md`, `docs/INTEGRATION_MATRIX.md` | `main`; updated on the stack | Owner blocker list (B-xx) |
| Legal pages | public website; sources `rova-landing/` (14 files) on `android/initial` @ `18f170a` and `b9abaf9`, untracked on `main` by `9302111` | Needed for FINDING-503 and 7000 |

## 4. Engineering files on this branch

| File | Purpose |
|---|---|
| `FINDING_REGISTER.json` / `.md` | Every finding from all sources, with separate A/B status and evidence basis |
| `IMPLEMENTATION_TRACKER.md` | S0–S9 order, safeguards, blockers, decisions, per-step status |
| `AUDIT_DOCUMENTATION_REVIEW.md` | Suitability of PRs #16 and #17 for merging; cleanup recommendations |
| `tools/build_finding_register.py` | Rebuilds the register from the pinned SHAs |
