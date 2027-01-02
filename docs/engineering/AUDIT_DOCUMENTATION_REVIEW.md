# Review of audit PRs #16 and #17 for documentation-only merging

This review covers [PR #16](https://github.com/TirthC27/ROVA/pull/16) (`audit/full-stack-integration` @ `8f5d93f`) and [PR #17](https://github.com/TirthC27/ROVA/pull/17) (`audit/differential-63bcb0e` @ `b3920fe`). It changes nothing on either branch: no file was deleted and no history was rewritten. The recommendations below are for a later, explicit cleanup.

## 1. Verdict

| PR | Merge as documentation? | Condition |
|---|---|---|
| #16 | **Yes, with cleanup.** Its published reports (`docs/audit/full-stack-integration/`, 130 files) are final and internally consistent (14/14 consistency checks). | Decide where the 227 `.agents/` files go (section 3). Label the audit as historical for `21b66d1` in its README, so readers go to #17 for current status. |
| #17 | **Yes, with cleanup.** Its reports (`docs/audit/full-stack-integration-differential/`, 23 files + handoff) are the current authority for integration finding status. | Prune the 342 `.agents/` files to the evidence set (section 4). Normalise sandbox paths (section 5). |

**Sensitive information.** I scanned both branches; no credentials or personal data were found.
- **Credentials:** 0 of the sandbox's sensitive environment values appear. There are 0 private keys, cloud/GitHub/Google keys, JWTs, bearer tokens or database URLs with passwords.
- **Emails:** all email addresses are synthetic (`*@example.*`, `*.invalid`, audit fixtures).
- **IP addresses:** the only addresses are `203.0.113.77` (a documentation range) and `10.0.0.x` test headers.
- **No real user data:** neither PR contains real user data or real location history.

Low-sensitivity environment details do appear; see section 5.

**Where `.agents/` is ignored.** The ignore rule is in the sandbox's *global* git config (`~/.config/git/ignore`), not in the repository's `.gitignore`. On other machines these paths are ordinary tracked files. The workflows added them with `git add -f`.

## 2. References that must keep working

- Published reports cite `.agents/tasks/...` paths: **214 references in 35 files** in #16 and **15 references in 8 files** in #17. The most cited are test records (`tests/*.json`), `ID_REGISTRY.json`, `PHASE_STATUS.md`, the review records and the harnesses.
- Any move must rewrite those references in the same commit, or leave the cited files where they are.
- Recommended: keep every cited file, and remove only uncited, reproducible or duplicated files.

## 3. PR #16: 227 agent files (5.6 MB)

| Category | Files | Size | Needed for | Recommendation |
|---|---|---|---|---|
| Control: `TASK_SPEC.md`, `PHASE_STATUS.md`, `ID_REGISTRY.json`, `BASELINE.json`, `CONSISTENCY_CHECK.json`, `FINAL_VERIFICATION.md`, `FINAL_PRODUCT_OWNER_SUMMARY.md` | 7 | 347 KB | Traceability (cited) | **Keep** |
| Test records `tests/*.json` (TEST-IDs cited by findings) | 14 | 174 KB | Evidence | **Keep** |
| Review records `review/` | 5 | 34 KB | Independent-review traceability | **Keep** |
| Harness sources `harness/A–K, R` (probes, Kotlin decode harness, consistency check) | 53 | 548 KB | Reproducibility; reused by #17 | **Keep** |
| `tools/audit_run.sh` | 1 | 4 KB | Reproducibility | **Keep** |
| `hidden-gems/` notes | 9 | 15 KB | Hidden Gems status input | Keep (small); the handoff `14-handoffs/HIDDEN_GEMS_DEVELOPMENT_STATUS.md` is the canonical copy |
| Captured payloads and probe results (`B/captured.json`, `probe_results.jsonl`, `G/demo_run.json`, `C/*.json`, `E/kotlin_out/*.json`) | 39 | 3.0 MB | Runtime evidence for RUNTIME VERIFIED findings | **Keep the ones cited**. `B/openapi.json` is reproducible from `21b66d1` and can go. |
| Report generator scripts (`*/gen_*.py`, `build_*.py`, `K/*.py`) | 19 | 529 KB | Rebuilding the reports | Keep if the reports may be regenerated; otherwise archive. They hard-code `/projects/sandbox/...` paths. |
| Per-agent `NEW_IDS.json` | 11 | 189 KB | None after consolidation (superseded by `ID_REGISTRY.json`) | **Remove** (intermediate) |
| Raw logs (`*.log`: gradle, pytest, alembic, probes) | 30 | 405 KB | Supporting detail; the test records carry the results | Keep only logs cited by a TEST record; remove the rest. They contain `/tmp` and toolchain paths. |
| JUnit XML | 27 | 146 KB | Duplicates the test records | **Remove**, or keep one per harness run if cited |
| Other notes (`B/crowd_evidence.md`, `crowd/*.md`, `H/crowd_notes_for_G.md`) | 13 | 224 KB | Intermediate hand-offs between agents | Keep if cited; the 10-crowd-intelligence reports supersede them |

Estimated safe reduction: about 50–70 files and about 0.7–1 MB, without losing any cited evidence. The exact list needs a reference check against the 214 citations.

## 4. PR #17: 342 agent files (14.4 MB)

| Category | Files | Size | Needed for | Recommendation |
|---|---|---|---|---|
| Investigation reports, `finding_evidence.json`, `testing_record.md`, candidates, matrices, `merge_sequence_evidence.md` | 27 | 2.3 MB | **Evidence** behind every A/B classification | **Keep** |
| Review records `review/` (rounds 1–2, `review.json`) | 3–4 | 23 KB | Independent-review traceability | **Keep** |
| `setup/SOURCE_STATE.md`, `revalidation/RUN_LOG.md` | 2 | small | Traceability (cited) | **Keep** |
| Probe results per ref (`investigations/B/evidence/probes/<ref>/`) | 31 | 50 KB | Runtime evidence for 1000, 1001, 1010, 1011, 1501 on each ref | **Keep**. 25 groups of byte-identical files (82 files) exist across refs; keep them, because identical results per ref are themselves evidence, or replace them with a manifest of hashes. |
| Test-suite tails per ref (`suites/`) | 20 | 12 KB | Evidence for the pytest counts (540/609/622/672/685) | **Keep** |
| Empty `.gitkeep` | 8 | 0 | Nothing | **Remove** |
| Generated OpenAPI copies (`C/E/<ref>/openapi_generated.json`) | 5 | 1.9 MB | Reproducible from each ref with `backend/scripts/export_openapi.py` | **Remove**; record the SHA-256 of each in the testing record |
| Field-record recounts (`C/E/recount/`) | 10 | 2.6 MB | Recount behind "705 fields unchanged" | Keep `main` and `pr15`, or all if storage is not a concern; they are reproducible with the harness |
| Kotlin decode outputs (`kotlin_out*`, 4 merged-tree variants, incl. JUnit XML) | 92 | 3.8 MB | Evidence for the "95/95 decoded" claim | Keep `decode_results.json` and the descriptor dumps per variant. **Remove the JUnit XML** (duplicated in the testing record). |
| Harness copies and adapted harnesses (`B/evidence/harness_copies/`, `C/harness/`) | 48 | 569 KB | Reproducibility; partly copies of the PR #16 harness | Keep the adapted versions (`C/harness/E`, `G`). Replace verbatim copies with a reference to the PR #16 path and its SHA. |
| G live-run captures (`C/G/<ref>/`) | 6 | 766 KB | End-to-end network-layer evidence | Keep `live_run.json`; gradle logs optional |
| Revalidation work files (`revalidation/work/`) | 7 | 146 KB | Builds the published JSON | Keep the script (`reval_data.py`); remove other intermediates |
| Other (consolidation scripts, D/E/F evidence) | 85 | 2.2 MB | Mixed | Keep where cited (15 citations); review the remainder individually |

Estimated safe reduction: about 100–140 files and about 6–8 MB (mostly the OpenAPI copies, JUnit XML and duplicate harnesses), with no loss of cited evidence.

## 5. Environment details to normalise (low sensitivity)

| Pattern | #16 | #17 | Action |
|---|---|---|---|
| Absolute sandbox paths `/projects/sandbox/...` | 67 matches, 23 files | 1,351 matches, 12 files | Replace with repo-relative paths in scripts and evidence JSON |
| Toolchain paths `/root/.pyenv`, `/root/.local`, `/root/.android` | 27 | 17 | Leave in raw logs or drop the logs; no action in reports |
| `127.0.0.1:<port>` of disposable databases | 260 | 155 | Harmless; optional |
| `/tmp/...` paths | 1,728 (mostly Gradle logs) | 135 | Removed along with the raw logs |

None of these gives access to anything. They reveal the sandbox layout only.

## 6. Recommended documentation structure

```
docs/
  engineering/                      # living: register, tracker, index (this branch)
  audit/
    full-stack-integration/         # PR #16, historical for 21b66d1
      evidence/                     # retained files from .agents/tasks/rova-full-stack-audit
    full-stack-integration-differential/   # PR #17, current authority for A/B status
      handoffs/IMPLEMENTATION_HANDOFF_0.14.0.md
      evidence/                     # retained files from .agents/tasks/rova-differential-audit
    regional-destination-intelligence/     # PR #18
    BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md   # PR #12
  android/performance/              # bring over from b9abaf9 (FINDING-7006)
```

Two ways to get there, neither of which rewrites the published branches:
1. **Follow-up commits** on each audit branch: `git mv .agents/tasks/<run>/<kept> docs/audit/<audit>/evidence/`, delete the files listed for removal, and rewrite the cited paths in the same commit. Then merge the PR. History keeps the removed files.
2. **New clean PRs** built from the audit branches, with the originals closed and unmerged as the preserved record.

Option 1 is simpler and keeps the PR discussion in one place.

## 7. Other gaps found while reviewing

- The Android performance documents (`docs/android/performance/*`, `docs/android/DISPLAY_SCALING.md`) exist only on `snapshot/rova-pre-integration-audit` @ `b9abaf9`, yet code on `main` cites them (FINDING-7006). Bring only those documents to `main` in a documentation PR. Do not merge `b9abaf9` itself: its backend is historical.
- The legal page sources (`rova-landing/`, 14 files) were untracked on `main` by `9302111`. They still exist on `android/initial` @ `18f170a` and on `b9abaf9`. They are needed for FINDING-503 and 7000; the owner should decide where they are versioned.
