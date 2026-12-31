# Validation

Run on 2027-01-01 from the audit worktree root. No build, test suite or database ran in this step: it changes only audit documents.

## Commands

1. `python3 .agents/tasks/rova-differential-audit/consolidation/build_report.py` (generates the report and its tables) → rc 0.
2. `python3 .agents/tasks/rova-differential-audit/consolidation/validate.py` → rc 0. Output:

```
PASS JSON parses under docs/audit/full-stack-integration-differential : 16 files, 0 bad []
PASS JSONL lines are objects under docs/audit/full-stack-integration-differential : 0 files
PASS JSON parses under .agents/tasks/rova-differential-audit : 115 files, 0 bad []
PASS JSONL lines are objects under .agents/tasks/rova-differential-audit : 24 files
PASS finding IDs referenced in OUT exist : 141 distinct IDs, unknown []
PASS matrix: 130 unique IDs equal to baseline canonical IDs
PASS matrix: exactly one of 8 classes (classification) : {'STILL VALID': 120, 'ALREADY RESOLVED': 1, 'PARTIALLY RESOLVED': 9}
PASS matrix: exactly one of 8 classes (classification_baseline_b) : {'STILL VALID': 109, 'ALREADY RESOLVED': 7, 'PARTIALLY RESOLVED': 12, 'REQUIRES COMBINED IMPLEMENTATION': 2}
PASS matrix: every entry has evidence
PASS new findings: 29+ fields, unique IDs, no collision : 11 new
PASS report section 3 counts, baseline A : {'Resolved': 1, 'Still valid': 120, 'Partially resolved': 9, 'Requires combined implementation': 0, 'Baseline findings remaining': 129, 'New findings': 7, 'Total open': 136}
PASS report severity row, baseline A
PASS report section 3 counts, baseline B : {'Resolved': 7, 'Still valid': 109, 'Partially resolved': 12, 'Requires combined implementation': 2, 'Baseline findings remaining': 123, 'New findings': 11, 'Total open': 134}
PASS report severity row, baseline B
PASS blocker JSON summary matches its list
PASS blocker MD totals match JSON
PASS report blocker totals match JSON
PASS blockers still blocking recomputed from matrix, baseline A : 16
PASS blockers still blocking recomputed from matrix, baseline B : 15
PASS coverage "Frontend implementation": formula, MD and report agree : 7/35 8/35 7/35
PASS coverage "Backend capability": formula, MD and report agree : 18/32 18/32 18/32
PASS coverage "API contract compatibility (operations)": formula, MD and report agree : 47/77 47/77 51/77
PASS coverage "API contract compatibility (field records, supporting figure)": formula present (record counts, not a ratio)
PASS coverage "Database support": formula, MD and report agree : 29/30 29/30 29/30
PASS coverage "Content readiness (fresh live database)": formula, MD and report agree : 2/20 2/20 2/20
PASS coverage "Content readiness (catalogue restored)": formula, MD and report agree : 5/20 5/20 5/20
PASS coverage "End-to-end verification": formula, MD and report agree : 0/21 0/21 0/21
PASS coverage "Automated test coverage (presence of tests)": formula, MD and report agree : 34/35 34/35 34/35
PASS README lists only existing files : []
RESULT: PASS
```

## Cleanup

- `git -C /projects/sandbox/ROVA worktree remove` for `diffaudit-ro-pr11`, `-pr13`, `-pr14`, `-pr15`, `-snapshot` (each had 0 status lines), then `worktree prune`. No other `diffaudit-*` worktree existed. `differential-audit` and `full-stack-audit` were kept.
- `ps -eo comm | grep -cE '^(postgres|postmaster)$'` → 0. No `PG_VERSION` file (database data directory) was found under the audit worktree. The run's database data directories were under `scratch/`, which is deleted.
- `git -C .worktrees/full-stack-audit status --porcelain` → 0 lines (HEAD 8f5d93f).

## Secret scan (counts only)

Patterns: those of `investigations/D/harness/secret_scan_counts.py` plus GitHub, Slack and Stripe live tokens, over every staged file. Results are recorded in the commit message.
