# Audit limitations

## 1. How the workflow executed

* Each agent ran as its own Kiro workflow step session with agent `wf-coder`. Agents A to D ran concurrently, then
  E to G, then H and I. A designated owner then consolidated the first-user-experience reports. Agent J, the independent
  reviewer, ran in a fresh session. Agent K ran as three steps: root reports and roadmap/handoffs in parallel, then the
  final consolidation.
* Models, as set in the workflow definition: `claude-sonnet-5.6` for setup, Phase 0, A, B, D, G, H, I, the
  first-user-experience owner and the three K steps; `claude-opus-5.5` for C, E, F, J and the correction rounds. The
  step that authored the workflow has no model recorded in the definition.
* **Workflow name (brief section 8).** The plan and run label carry the audit's name, but the stored definition is named
  `workflow-from-prompt` and lives in the Kiro session folder. No reusable definition file named
  `ROVA_REGIONAL_DESTINATION_INTELLIGENCE_AUDIT` was saved to the repository.
* All deliverable files listed in brief sections 9 to 23 are present.
* The user asked to use "connet 5.6" instead of heavy Opus use. The workflow interpreted this as `claude-sonnet-5.6`.
  **The user has not confirmed that interpretation.**
* Review and correction rounds, from `11-review/`: **three review rounds** (the initial review and two re-reviews) and
  **two correction rounds**, the maximum allowed.

| Step | Commit | Result |
|---|---|---|
| Phase 0 | `22f5316` | Preflight |
| Reports 01 to 10 | `4858c61` | – |
| Review round 1 | `c8ceccd` | CHANGES_REQUESTED (J-21, J-22, J-32, J-33) |
| Correction round 1 | `de3aa52` | – |
| Review round 2 | `ab9dbb4` | CHANGES_REQUESTED (J-33 residual) |
| Correction round 2 | `09dd42d` | – |
| Review round 3 | `7026847` | APPROVED |

Final verdicts on 36 findings: 24 accepted, 6 partially accepted, 3 reclassified, 3 requiring additional evidence, 0
rejected. Five disagreements remain (`UNRESOLVED_DECISIONS.md`). Approval does not mean consensus on those.

## 2. What was not done

| Area | Limitation | Effect |
|---|---|---|
| BestTime | No API call, including free endpoints. Keys present but unused | Coverage, plan, balance, live availability and credit expiry unknown |
| Database | No restore or server. Record counts computed from the dump in Python | Index use, query plans and timings are documented from the repository, not re-measured |
| Backend tests | Only 67 mocked BestTime client and matcher tests ran. Database-backed tests did not run (no PostgreSQL) | Ledger, single-flight, presence and crowd behaviour are mostly STATICALLY VERIFIED |
| Android | No build, emulator, device or field test | All screen behaviour is read from source; accuracy and battery figures UNAVAILABLE |
| Fixture check (J-34) | 920 checks with 0 failures reported; no log retained | Cite as reported |
| Users | No ROVA usage, search or location data | Demand, adoption and permission rates are assumptions |
| Visitor statistics | None obtained for any cluster beyond state-level tourism figures | Demand patterns by cluster are HYPOTHESIS |
| Travel | No road distance or travel time | All distances are straight line |
| Ground truth | Nothing checked on the ground | Duplicates, private homes, pins and boundaries are record-based judgements |
| Exchange rate (J-36) | Secondary source | Confirm with FBIL |
| City boundary (J-35) | 0.7 % area match against a news report | Affects only excursion classification |
| Sources | Some pages read only as search excerpts; TRAI PDF unreadable; hosting prices not re-fetched | See `RESEARCH_SOURCES.md` |

## 3. Scope limits

* Audit base `main` at `63bcb0e` (contract 0.11.0). PRs #11, #13, #14 and #15 are unmerged; they were read, not run.
* The full-stack integration audit (PR #16) was read, not repeated. Only findings touching this audit were re-checked.
* The catalogue is OpenStreetMap data from a 2026-12-25 extract.
* The launch shortlist is editorial (HYPOTHESIS). The catalogue has no popularity field.
* The name probe for well-known places used the auditor's list; it is not a coverage percentage.
* The residence-word privacy scan is word-based. It reports every scan hit read and a manual read of non-park
  categories; a private home with a plain family name could remain.
* The committed alternative-density matrix predates the privacy corrections; a re-run changes 10 of 184 rows by one
  survivor each and no verdict (SIMULATED).
* Cost, traffic and crowd-statistics results come from models and simulations with synthetic inputs, not measurements.
* Scratch scripts, logs and snapshots cited by the reports live under `.agents/tasks/rova-regional-destination-audit/`,
  which is not committed. Another machine cannot re-run them from the branch alone; the cost calculator is committed.
* Dates use the sandbox clock (2026-12-31 UTC); `main` commit dates read 2027-01-01 +0530.

## 4. Data handling

The catalogue was downloaded with read-only requests from the private repository. No credential value was read or
printed. No personal or location data about any user was accessed. Names that identify private homes are withheld. The
published branch carries no earlier history, and the full-catalogue CSVs are reduced to shortlisted records (see
`PUBLICATION_NOTES.md`).
