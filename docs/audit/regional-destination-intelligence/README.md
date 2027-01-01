# Regional destination and crowd intelligence audit

Research and planning for ROVA's first launch in Maharashtra and Bengaluru. Code base `main` at `63bcb0e`, audit date
2026-12-31 (sandbox clock). No application code, schema, database or configuration changed. No BestTime call was made.

## How to read this tree

| If you are | Read |
|---|---|
| The founder | `EXECUTIVE_SUMMARY.md`, then `UNRESOLVED_DECISIONS.md` |
| Planning implementation | `IMPLEMENTATION_ROADMAP.md`, `12-roadmap/`, then the matching file in `13-handoffs/` |
| Checking a claim | The root topical report, then its numbered folder, then `11-review/` |
| Checking what was not verified | `AUDIT_LIMITATIONS.md`, `RESEARCH_SOURCES.md` |

Layers, from shortest to most detailed: root summaries, topical root reports, numbered evidence folders. Where a
numbered report and a root report differ after review, the root report and `11-review/` record the later position.
Disagreements D1 to D5 stay open in all of them.

Every material claim carries an evidence class: VERIFIED, STATICALLY VERIFIED, DOCUMENTED, ESTIMATED, SIMULATED,
HYPOTHESIS, UNAVAILABLE or REQUIRES AUTHORISED PROVIDER VALIDATION. Paths under
`.agents/tasks/rova-regional-destination-audit/` that reports cite are scratch files outside this branch.

**Publication status:** accepted by the founder as a planning baseline on 2026-12-31 and published from a single clean
commit on `docs/regional-destination-intelligence`. The 54 wave A destinations are provisional validation candidates,
not a final list. What was removed or redacted for publication, and what was added afterwards, is in `PUBLICATION_NOTES.md`.

## Root documents

| File | Content |
|---|---|
| `README.md` | This index |
| `PUBLICATION_NOTES.md` | Founder decisions of 2026-12-31, privacy redactions for publication, and the documents added afterwards |
| `EXECUTIVE_SUMMARY.md` | Answers to the 30 founder questions and the 12 readiness verdicts |
| `MASTER_AUDIT_REPORT.md` | Consolidated findings, method and review record |
| `REGIONAL_LAUNCH_STRATEGY.md` | Scenarios, clusters, stages and acceptance criteria |
| `MASTER_DESTINATION_MATRIX.csv` | One row for each of the 184 shortlisted destinations |
| `BESTTIME_FEASIBILITY_REPORT.md` | Provider capability, coverage, plans and integration |
| `LOCATION_INTELLIGENCE_REPORT.md` | Location, geofencing, presence and privacy |
| `CROWD_INTELLIGENCE_STRATEGY.md` | Source rules, stages and validation gates |
| `QUIET_ALTERNATIVE_STRATEGY.md` | What may be claimed and how to recommend |
| `COST_OPTIMISATION_REPORT.md` | Cost model, refresh strategies and budgets |
| `DESTINATION_SEEDING_READINESS.md` | Catalogue reuse, content and database prerequisites |
| `IMPLEMENTATION_ROADMAP.md` | Order of work |
| `UNRESOLVED_DECISIONS.md` | Open disagreements, owner decisions and questions for BestTime |
| `RESEARCH_SOURCES.md` | External sources with access dates and limits |
| `AUDIT_LIMITATIONS.md` | What was not done and how the workflow ran |

## 00-preflight: repository and catalogue discovery

| File | Content |
|---|---|
| `REPOSITORY_SNAPSHOT.md` | Branches, pull requests, contract and the integration audit's scope |
| `DATASET_DISCOVERY.md` | Where catalogue data lives and what is in it |
| `EXISTING_CATALOGUE_STATUS.md` | Record counts and field completeness |
| `MISSING_DATA_DEPENDENCIES.md` | Data absent or not visible from the cloud |
| `RESEARCH_LIMITATIONS.md` | Web access, credentials state and environment limits |

## 01-catalogue: destination data and database (Agent A)

| File | Content |
|---|---|
| `DATABASE_CAPABILITY_MATRIX.md` | Fields supported and their launch class |
| `EXISTING_DESTINATION_INVENTORY.csv` | Published subset: the 163 shortlisted catalogue records with quality flags (the full 5,491-record inventory stays local; see `PUBLICATION_NOTES.md`) |
| `DATA_COMPLETENESS_REPORT.md` | Missing data, validity, freshness and withheld records |
| `GEOSPATIAL_DATABASE_AUDIT.md` | PostGIS types, indexes and queries |
| `DUPLICATION_AUDIT.md` | Duplicate candidates and prevention |
| `CATALOGUE_FINDINGS.json` | Findings CAT-01 onward |

## 02-geography: launch footprint (Agent B)

| File | Content |
|---|---|
| `REGIONAL_COVERAGE_STRATEGY.md` | Method, recommendation and gates |
| `MAHARASHTRA_CLUSTER_PLAN.md` | Cluster supply and evaluation |
| `BENGALURU_CLUSTER_PLAN.md` | Cluster supply, evaluation and excursions |
| `DESTINATION_CATEGORY_MATRIX.md` | Categories and their fit |
| `LAUNCH_SCENARIOS.md` | Scenarios A, B and C |
| `PROPOSED_DESTINATION_SHORTLIST.csv` | 184 destinations, existing and new |

## 03-besttime: provider and integration (Agent C)

| File | Content |
|---|---|
| `OFFICIAL_CAPABILITIES.md` | What BestTime documents |
| `EXISTING_INTEGRATION_AUDIT.md` | What ROVA's code does, with findings BT-001 onward |
| `DESTINATION_TYPE_FEASIBILITY.md` | Likelihood of coverage by place type |
| `CREDIT_CONSUMPTION_MATRIX.md` | Credits per operation and plan |
| `CACHING_AND_USAGE_RIGHTS.md` | Caching, retention and sharing terms |
| `CONTROLLED_VALIDATION_PLAN.md` | Paid validation plan, not executed |
| `BESTTIME_FINDINGS.json` | Findings and sources |

## 04-location: location and geofencing (Agent D)

| File | Content |
|---|---|
| `CURRENT_LOCATION_ARCHITECTURE.md` | Trace from Android permission to crowd output |
| `GEOFENCING_ACCURACY_AUDIT.md` | Accuracy limits and the eight cases |
| `DESTINATION_BOUNDARY_STRATEGY.md` | Boundary classes |
| `PRESENCE_DETECTION_AUDIT.md` | Presence, expiry and launch options |
| `BATTERY_AND_PRIVACY_AUDIT.md` | Power design, data handling and Play rules |
| `LOCATION_FINDINGS.json` | Findings LOC-001 onward |

## 05-crowd-intelligence: source fusion (Agent E)

| File | Content |
|---|---|
| `HYBRID_INTELLIGENCE_STRATEGY.md` | Current state, findings CI-01 onward and gates |
| `COLD_START_STRATEGY.md` | Staged model |
| `SOURCE_PRIORITY_MATRIX.md` | Which source answers which question |
| `CONFIDENCE_MODEL.md` | Provenance and confidence rules |
| `SAMPLE_BIAS_AUDIT.md` | Bias sources |
| `DATA_FRESHNESS_MODEL.md` | Expiry and freshness states |
| `CROWD_SIMULATION_RESULTS.md` | Synthetic simulations, labelled SIMULATED |

## 06-recommendations: quiet alternatives (Agent F)

| File | Content |
|---|---|
| `QUIET_ALTERNATIVE_AUDIT.md` | Current behaviour, findings QA-01 onward |
| `CROWD_COMPARABILITY.md` | What each measure can claim |
| `GEOGRAPHIC_RADIUS_STRATEGY.md` | Radius by context |
| `ALTERNATIVE_DENSITY_MATRIX.csv` | Alternative counts per shortlisted destination |
| `RANKING_RECOMMENDATIONS.md` | Proposed ranking pipeline and tests |
| `FALLBACK_STRATEGY.md` | Behaviour when nothing qualifies |

## 07-enrichment: content (Agent G)

| File | Content |
|---|---|
| `DESTINATION_CONTENT_REQUIREMENTS.md` | Fields the UI needs and publication categories |
| `PHOTO_REQUIREMENTS.md` | Counts, sizes, credit and storage |
| `CONTENT_SOURCING_STRATEGY.md` | Lawful sources and licences |
| `OPENING_HOURS_AUDIT.md` | Why OSM hours are not verified |
| `DESTINATION_QUALITY_CHECKLIST.md` | Per-destination publication checklist |
| `ENRICHMENT_REQUIREMENTS.csv` | Content state and actions for the 184 shortlisted destinations (full per-record version stays local) |

## 08-costs: consumption and budgets (Agent H)

| File | Content |
|---|---|
| `BESTTIME_COST_MODEL.md` | Prices, formulas, results and budgets |
| `BESTTIME_COST_MODEL.csv` | Parameters, budgets and sensitivities |
| `DAU_SCENARIOS.csv` | Results by daily users and usage pattern |
| `DESTINATION_SCENARIOS.csv` | Results by destination count |
| `REFRESH_STRATEGY_COMPARISON.md` | Strategies A to F |
| `PAID_REQUEST_OPTIMISATION.md` | Sharing, deduplication and failure handling |
| `BUDGET_PROTECTION_AUDIT.md` | Limits and gaps |
| `INFRASTRUCTURE_COST_ESTIMATE.md` | Hosting, database, jobs and images |
| `calculator/index.html` | Offline calculator with editable assumptions |
| `calculator/cost_model.js` | The formulas the calculator uses |
| `calculator/generate.js` | Rewrites the three CSV files |

## 09-seeding: population plan (Agent I)

| File | Content |
|---|---|
| `DESTINATION_SEEDING_PLAN.md` | Sequence, safety and validation |
| `DESTINATION_IMPORT_TEMPLATE.csv` | Import template with the 54 wave A rows |
| `DESTINATION_SCHEMA_MAPPING.md` | Existing, new, derived and manual fields |
| `SEEDING_PREREQUISITES.md` | What must exist first |
| `REGIONAL_LAUNCH_MATRIX.csv` | Readiness and blockers per destination |
| `GEOGRAPHIC_EXPANSION_PLAN.md` | Waves and entry gates |
| `UNSUPPORTED_LOCATION_EXPERIENCE.md` | Users outside the supported areas |

## 10-experience: first-user scenarios

| File | Content |
|---|---|
| `FIRST_USER_EXPERIENCE_AUDIT.md` | The ten scenarios and verdicts |
| `EMPTY_STATE_MATRIX.md` | Empty and error states |
| `REGIONAL_USER_JOURNEYS.md` | Journeys and simulated lists |

## 11-review: independent review (Agent J) and corrections

| File | Content |
|---|---|
| `INDEPENDENT_REVIEW.md` | Three review rounds |
| `DISPUTED_FINDINGS.json` | Verdict per disputed finding |
| `REVIEW_VERDICT.md` | Final verdict: APPROVED, with preserved disagreements |
| `CORRECTION_ROUND_1.md` | First correction round |
| `CORRECTION_ROUND_2.md` | Second and last correction round |

## 12-roadmap

| File | Content |
|---|---|
| `TASK_BACKLOG.md` | Tasks T01 to T16 with acceptance checks |
| `SEQUENCE_AND_GATES.md` | Dependencies, milestones and launch gates |
| `DECISIONS_AND_APPROVALS.md` | Owner decisions in the order they are needed |
| `POST_LAUNCH_DEFERRALS.md` | What can wait, and what would bring it back |

## 13-handoffs

| File | For |
|---|---|
| `FULL_STACK_INTEGRATION_HANDOFF.md` | The full-stack integration audit |
| `COMMUNITY_CONTENT_HANDOFF.md` | The community content workflow |
| `DATABASE_SEEDING_HANDOFF.md` | The database seeding session |
| `LOCAL_KIRO_HANDOFF.md` | Kiro Local: devices, local data and configuration |
