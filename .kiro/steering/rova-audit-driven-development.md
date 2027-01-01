---
inclusion: always
---

# ROVA audit-driven development (mandatory before changing application behaviour)

ROVA's implementation work is driven by recorded audit findings. Before you change Android, backend, schema, contract or configuration behaviour, do the steps below. This rule does not apply to pure documentation edits.

## 1. Read before you change

1. `docs/engineering/AUDIT_INDEX.md`: where each audit, handoff, ADR and performance document lives. Several are on unmerged documentation branches. Read those with `git fetch origin` and `git show origin/<branch>:<path>`; do not merge the branch to read it.
2. `docs/engineering/FINDING_REGISTER.json`, or the `.md` view. Find every entry whose `paths`, feature or title touches the code you will change, in every source (FSIA, DIFF, BAA, RDI, ANDPERF). Follow `duplicateOf` and `relatedIds`.
3. `docs/engineering/IMPLEMENTATION_TRACKER.md`: the S0–S9 order, the safeguards and the open product decisions. Do not start a step before its dependencies are met.
4. For the findings you touch, open the full source record: the 29-field record in the audit branch, plus the implementation handoff `docs/audit/full-stack-integration-differential/handoffs/IMPLEMENTATION_HANDOFF_0.14.0.md` (PR #17) when the finding is listed there.
5. `docs/ARCHITECTURE_DECISIONS.md` for the area, and `.kiro/steering/rova-backend-rules.md` for backend work. For Android performance-sensitive code (navigation, artwork, caching, refresh, Quiet Nearby, maps), read the Android performance documents listed in the audit index before editing.

## 2. Rules while changing

- Keep original finding IDs. Cite them in branch names, commit messages and PR descriptions (for example `fix(backend): FINDING-1001 ...`).
- Do not mark a finding resolved without evidence from the integrated tree: a passing test, a reproduced check or an inspected diff. A status taken from a commit message or report is `SOURCE_CLAIM`, never verified.
- Keep two baselines apart. A is current `main`; B is `main` plus the backend stack #11 → #13 → #14 → #15 (contract 0.14.0). A fix on a PR branch does not resolve the finding on A.
- Do not undo completed Android performance work (ANDPERF entries), the paid-provider protections (credit ledger, in-flight cap, shared circuit breaker, sign-in for paid demand) or the connection-lifecycle bounds.
- Never make a paid provider call in tests or audits. BestTime stays mocked unless the product owner approves a specific, budgeted validation.
- Hidden Gems is UNDER DEVELOPMENT — INTENTIONALLY DEFERRED. Do not complete, remove or count it as a blocker unless it breaks a launch feature.
- Do not decide subscription, policy text, age confirmation or background-location questions yourself. They are product decisions listed in the tracker.

## 3. Integration safeguards (from the audits; do not relax)

- Merge #11, #13, #14 and #15 in order, with merge commits, not squash.
- FINDING-7004: Android `consent_generation` support must reach users no later than any backend at contract 0.12.0+.
- FINDING-7005: the Android contract re-pin (0.14.0) and `QuietAlternativeDto.primary_photo` land in the same change as #14+#15.
- Never deploy #14 without #15 (FINDING-7010). Only #15's corrected migration 0016 may reach a shared database. Deploy 0016 and 0017 together.
- New migrations start after the verified head. Run `alembic heads` on the integration branch first (0017 on the stack; `main` is at 0013), and keep one linear chain.
- FINDING-1501 covers both photo deletion and consent revocation.
- Deploy order: migrations, then server, then app.

## 4. After changing

- Update the finding's status in the tracker, and regenerate the register with `python3 docs/engineering/tools/build_finding_register.py` when a source branch changes. Record the evidence (test name, command, ref).
- If you find a new defect, record it with a new ID, the 29-field schema and its evidence. Do not reuse IDs.
- Report blocked checks as blocked, never as passed. This sandbox has no Android SDK; Android conclusions without a Gradle run must say so.

## Established product direction

- **Launch geography:** selected Maharashtra and Bengaluru destinations.
- **Crowd intelligence:** BestTime plus ROVA first-party location capabilities. No other paid crowd provider.
- **Platform:** Android minSdk 33. The FastAPI + PostgreSQL/PostGIS architecture stays, with no new infrastructure without evidence.
- **Sequencing:** initial content population comes before general feature integration. Minimum contract alignment and schema prerequisites may come before population.
