# Hybrid crowd intelligence strategy (Agent E)

Audit date 2026-12-31 (sandbox clock). Base: `main` at `63bcb0e`, read in the worktree `audit/regional-destination-intelligence`.
Branches read with `git show`/`git diff` only. Nothing in the application, database or configuration was changed. No
provider endpoint was called. Every simulation used synthetic data and is labelled SIMULATED. Evidence classes follow
section 24 of the task brief.

Path prefixes: `BE/` = `backend/app/`; `CR/` = `backend/app/domains/crowds/`; `AM/` = `android/core/model/src/main/kotlin/com/rova/core/model/`;
`R/` = `docs/audit/regional-destination-intelligence/`.

Companion files: `COLD_START_STRATEGY.md`, `SOURCE_PRIORITY_MATRIX.md`, `CONFIDENCE_MODEL.md`, `SAMPLE_BIAS_AUDIT.md`,
`DATA_FRESHNESS_MODEL.md`, `CROWD_SIMULATION_RESULTS.md`.

## 1. Answer to the brief's question

ROVA can present BestTime forecasts and BestTime live readings side by side with clear provenance today. The code
already keeps the sources apart, never averages them, and never turns missing data into "quiet". It **cannot** combine
them with first-party presence today, and it cannot start learning to. Three facts stop it:

1. Venue presence has no consumer and keeps no history. One row per account, deleted at expiry (`CR/presence.py:3-4`,
   `151-157`). Phase 1 found the same gap (`R/04-location/CURRENT_LOCATION_ARCHITECTURE.md` section 4, LOC-001). So
   "valid historical ROVA observations" do not exist anywhere and cannot build up on `main`. STATICALLY VERIFIED.
2. The only first-party path that does produce levels and history (the legacy contributor sample) is fed by a route
   that is disabled by default and has no Android caller (`CR/router.py:68-91`; LOC-001). Its level rule mislabels
   crowds when samples are small (CI-02 below). STATICALLY VERIFIED + SIMULATED.
3. No reference data exists to calibrate a first-party signal against. BestTime publishes no confidence or accuracy
   figure (`R/03-besttime/OFFICIAL_CAPABILITIES.md` section 2). No authorised count source exists for Maharashtra or
   Bengaluru, and no Maharashtra or Bengaluru venue has verified BestTime coverage (BT-001). UNAVAILABLE.

So the honest launch position is **Stage 1 only**. Crowd information comes from BestTime where a venue is covered.
Everything else is labelled unavailable. Any first-party signal stays internal until a per-venue validation study
passes (section 6). Whether ROVA collects presence at all at launch is the product owner's decision
(`R/04-location/PRESENCE_DETECTION_AUDIT.md` section 6, options 1 to 3). This file does not decide it.

## 2. What is implemented (state on `main`)

| Source | Brief label | Where it comes from | What reaches users | Evidence |
|---|---|---|---|---|
| Authorised count feed (`CrowdSourceReading`) | LIVE OBSERVED | Service route with scope `ingest:crowd` (`CR/router.py:632-641`) | `status=observed`, `basis=authorized_source`, `confidence="high"` always (`CR/engine.py:231-242`) | STATICALLY VERIFIED. No feed exists for the launch regions (UNAVAILABLE) |
| BestTime live | PROVIDER LIVE | Paid on-demand call, shared cache (`R/03-besttime/EXISTING_INTEGRATION_AUDIT.md` sections 3-4) | `status=estimated`, `basis=provider_live`, `relative_busyness`, `confidence=null` (`CR/besttime/read.py:135-148`) | STATICALLY VERIFIED |
| BestTime typical week | FORECAST | Same call path; refreshed only by `typical-week?fetch=demand`, which Android never calls (BT-002) | `typical` inside an `unavailable` condition (`read.py:112-133`); full week at `/crowds/typical-week` | STATICALLY VERIFIED |
| ROVA prediction model `weekday_hour_mode_v1` | HISTORICAL ESTIMATE | Trained daily on contributor-sample levels (`BE/workers/tasks.py:51-61`; `CR/engine.py:381-453`) | Plus endpoint `/crowds/predictions` (`CR/router.py:346-399`); basis `historical_model` is declared (`CR/schemas.py:39-41`) but nothing writes it | STATICALLY VERIFIED. In live mode it can never be `ready`, because nothing feeds the contributor sample |
| Legacy contributor sample | (first-party level) | Disabled coordinate route (`CR/router.py:68-91`) | `status=estimated`, `basis=rova_contributor_sample` (`CR/engine.py:245-256`) | STATICALLY VERIFIED. Off by default |
| Venue presence | FIRST-PARTY TREND (intended) | Opt-in background geofencing (LOC-001) | `GET /crowds/presence`: a band of participating users, `display_disabled` by default (`CR/presence.py:116-148`; `BE/core/config.py:102`) | STATICALLY VERIFIED. No trend is computed anywhere |
| Not enough first-party data | INSUFFICIENT DATA | k = 10 suppression (`CR/engine.py:119`; `presence.py:131`, `141-143`) | `unavailable` / `insufficient_sample`; `insufficient_data` / `below_threshold` | STATICALLY VERIFIED |
| Expired | EXPIRED | `valid_until` checks (`CR/engine.py:318-319`; `read.py:106`) | ROVA rows become `unavailable`/`stale`. An expired BestTime live reading looks the same as one never fetched (CI-07) | VERIFIED (real code, synthetic inputs; `CROWD_SIMULATION_RESULTS.md` S4) |
| No source | UNAVAILABLE | Default (`CR/engine.py:313`) | `unavailable` with a reason; never quiet (`CR/schemas.py:30`) | STATICALLY VERIFIED |

Selection is one fixed precedence in `conditions_for` (`CR/engine.py:311-347`): operator or demo row, then BestTime
live, then the contributor sample, then closed, typical or unavailable. The design record says "No source is merged
with another, and no weighted score is computed" (`docs/backend/crowd-intelligence/SPRINT4_REPORT.md:75`). The branch
`backend/sprint4-crowd-intelligence` is fully contained in `main` (`git merge-base --is-ancestor`, VERIFIED). The
stacked branches #11 to #15 do not change the selection rules. `perf-batch3` changes `engine.unavailable` only
(`git diff main origin/backend/perf-batch3 -- backend/app/domains/crowds/engine.py`) and keeps the Quiet Nearby
comparability rule (`perf-batch3:backend/app/domains/crowds/quiet.py:154`). STATICALLY VERIFIED.

## 3. Findings

| Id | Finding | Evidence | Class |
|---|---|---|---|
| CI-01 | First-party presence can feed neither a label nor a later model. Nothing reads it for crowd output, and it keeps no aggregate history, so Stages 2-4 cannot start on `main` | `CR/presence.py:3-4`, `88-113`, `151-157`; LOC-001 | STATICALLY VERIFIED |
| CI-02 | The contributor-sample level is a percentile among the venue's own windows that had at least 10 contributors (`CR/engine.py:119-142`). Quiet windows rarely reach 10, so the baseline holds mostly busy windows. In synthetic runs, 259 of 262 published "low" labels (scenario B) fell in windows that were moderate or high for that venue. Adoption growth also changed the level mix while the true crowd stayed the same | `CROWD_SIMULATION_RESULTS.md` S3 | STATICALLY VERIFIED (rule) + SIMULATED (effect) |
| CI-03 | Prediction validation scores the model against ROVA's own levels, not against an independent reference. In synthetic runs it reached `ready` (0.626 and 0.615 against majority baselines of 0.42 and 0.431) while matching the venue's true relative level only 0.408 and 0.326 of the time | `CR/engine.py:419-427`; S3 scenarios C, E | STATICALLY VERIFIED + SIMULATED |
| CI-04 | Disagreement is hidden by precedence, not by averaging. A fresh provider live reading replaces a ROVA row in conditions and on the heatmap (`CR/engine.py:333-346`; `CR/router.py:290-293`). Both values are never logged together, so no calibration data builds up | S4 scenario 04 (real code) | VERIFIED (real code, synthetic inputs) |
| CI-05 | Quiet Nearby still compares venue-relative levels across venues when both are ROVA contributor-sample levels. Only `provider_live` is excluded (`CR/quiet.py:91`). The real `rank` returned `verified_quieter`, "Low crowd now vs high at your selected place", for two percentile levels of different venues. FINDING-1004 is partly fixed: provider data, yes; contributor sample and authorised-vs-sample mixes, no | S5 (real code) | VERIFIED (real code, synthetic inputs) |
| CI-06 | A provider live "low" means at most 40 % of the venue's busiest typical hour, a ROVA cut-off (`read.py:35-41`; BT-009). The reason text says "Quieter than usual for this place right now" (`CR/quiet.py:111`). "Usual" for this hour is the typical-week value, so a 35 % reading at an hour that typically shows 30 % is not quieter than usual. Android shows "Live crowd activity · Low crowd" with no "for this place" qualifier (`android/core/designsystem/src/main/kotlin/com/rova/core/designsystem/component/Crowd.kt:108`; `strings.xml:17,23`). The same "lower than usual" wording appears in alerts (`CR/engine.py:530`) | Code lines cited | STATICALLY VERIFIED |
| CI-07 | An expired live reading and a reading that was never fetched produce identical output. A typical week older than 35 days drops to `no_recent_data` with `source=null`. Android shows an expired condition as "Crowd data unavailable" (`AM/Crowd.kt:131-147`). There is no EXPIRED state with an age | S4 scenarios 05, 06, 08 | VERIFIED (real code, synthetic inputs) |
| CI-08 | Every confidence value in the crowd domain is a fixed rule with no recorded derivation: `authorized_source` always high (`CR/engine.py:236`); sample confidence 4k/200 and 2k/48 (`engine.py:159-164`; `docs/backend/CROWD_METHODOLOGY.md:30`); prediction confidence share ≥ 0.8 (`engine.py:447`); `MIN_ACCURACY = 0.6` (`engine.py:366`); Quiet Nearby treats a null provider confidence as 0.85 (`CR/quiet.py:94`) | Code lines cited | STATICALLY VERIFIED (absence of derivation) |
| CI-09 | At launch, crowd information will mostly be FORECAST, and it expires. India live data was available for 0 of 2 recorded requests (BT-001). The typical week counts as usable for 35 days (`BE/core/config.py:118`), while BestTime advises a new forecast every 2-4 weeks (`OFFICIAL_CAPABILITIES.md` section 6). Android never refreshes the week (BT-002), so every mapped venue loses its forecast after 35 days | Cited | STATICALLY VERIFIED / DOCUMENTED |
| CI-10 | The code never turns participating users into attendance (`CR/schemas.py:45-49`; database CHECK, `CROWD_METHODOLOGY.md:61-63`; `CommunityPresence` docstring `schemas.py:127`). S1 shows why this must stay: across synthetic participation shares of 0.1-5 %, a count of 10 users is consistent with roughly 100 to 18,000 people | S1 | STATICALLY VERIFIED + SIMULATED |
| CI-11 | Small first-party counts cannot show direction reliably. At 1 to 10 expected participants per window, an unchanged crowd shows a rise 35-46 % of the time. A real doubling shows a rise only 61-96 % of the time. When participation itself varies from window to window (synthetic CV 0.5), even 100 expected participants give the wrong direction 17-29 % of the time | S2 | SIMULATED |
| CI-12 | k = 10 is a disclosure-control threshold ("k-anonymity threshold", `BE/core/config.py:72`; `presence.py:26`). It is not evidence that 10 users make a statistically sufficient sample, and it should not be reused as a stage gate | Cited | STATICALLY VERIFIED |

Findings touched from earlier audits: FINDING-513 is partly addressed on `main` (typical, closed and live states are
worded separately, `android/core/designsystem/src/main/kotlin/com/rova/core/designsystem/component/Crowd.kt:68-111`), but CI-06 remains. For FINDING-1004, see CI-05. FINDING-524 and BT-010 matter
here only because each paid call is the sole source of current data (`COLD_START_STRATEGY.md`).

## 4. Principles for any hybrid model (all already partly in code; keep them)

1. **Keep sources separate.** A displayed value always has exactly one source and one scale. Do not average user
   counts with provider percentages. They do not share a unit: a count of participating devices versus a percentage
   of one venue's own busiest typical hour (`OFFICIAL_CAPABILITIES.md` section 2).
2. **Absence is not quiet.** Already a contract rule (`CR/schemas.py:30`, `127`; `CROWD_METHODOLOGY.md:10`, `50`).
   S4 and S5 confirm that no-data inputs give `unavailable` and `unverified`, never "low".
3. **Disagreement lowers what may be claimed.** It never produces a merged value. Before calibration, two current
   sources on different scales cannot even be said to "disagree". So the rule before calibration is to show the
   higher-priority source, add no confidence for agreement, and log both for the calibration study (CI-04). After
   calibration, a measured disagreement lowers the claim (`CONFIDENCE_MODEL.md` section 4).
4. **Venue-relative values are compared only within the same venue.** That holds for BestTime percentages (provider
   unit) and for ROVA percentiles (engine rule). The one valid "quieter than usual" comparison is a live reading
   against the same venue's typical value for the same hour. Both are on BestTime's scale for that venue (docs L963-967 in
   `OFFICIAL_CAPABILITIES.md`). Cross-venue "quieter" needs an absolute scale, which only an authorised count source gives.
5. **No weight without evidence.** The Quiet Nearby weights (`CR/quiet.py:9-12`, `146`) and the confidence rules
   (CI-08) are product heuristics. This strategy adds no new weight. Any future mapping between scales must come from
   a calibration fitted on paired data and validated out of time (section 6).

## 5. Staged model (details in `COLD_START_STRATEGY.md`)

The stages are defined per venue by evidence, not by user counts. A venue can be in Stage 1 while a neighbour is in
Stage 3.

| Stage | What may be shown | What must exist first (measurable, per venue) | Today |
|---|---|---|---|
| 1 Cold start | PROVIDER LIVE, FORECAST, LIVE OBSERVED where an authorised feed exists; otherwise UNAVAILABLE | Provider mapping verified, coverage measured (C's `CONTROLLED_VALIDATION_PLAN.md`) | Not reached for any launch venue (BT-001) |
| 2 Early adoption | Stage 1, plus internal-only first-party aggregates logged next to provider values | A product decision to collect presence; an aggregate-history store (k-thresholded, no per-user rows); measured per-venue publishable-window share | Blocked by CI-01 |
| 3 Established local adoption | A first-party direction cue ("busier than an hour ago") at validated venues; possible skipped refreshes | Passing the validation in section 6 at that venue, for direction or for refresh-skipping, against a reference ROVA did not produce | Blocked |
| 4 Mature | First-party prediction; less provider use | Out-of-time accuracy against an independent reference that beats both the typical week and persistence, across seasons | Blocked; future |

## 6. Validation needed before a ROVA-derived signal can influence a customer-facing label

No threshold value is proposed here. The product owner must pre-register each value before the data is seen. Each
gate applies per venue and per signal.

| Gate | Measurement | Reference | Pass condition (value set by product owner) |
|---|---|---|---|
| G1 Coverage | Share of open hours over a full week-cycle with a publishable first-party window | – | Reported per venue; a signal is never shown in hours it does not cover |
| G2 Stability of participation | Week-to-week variation in ROVA active users in the region (the denominator). Needs an aggregate count of active app users, which ROVA does not compute today | – | Drift small enough that a normalised index is stable on held-out weeks |
| G3 Direction skill | Hour-to-hour direction agreement between first-party and the reference, with a 95 % interval, on held-out weeks | BestTime live for the same venue (paid, budgeted) or an authorised count feed | Lower interval bound above the skill of the typical week's own hour-to-hour direction |
| G4 False-change rate | Share of hours where first-party signals a change and the reference shows none | Same | Below a pre-set ceiling |
| G5 Level calibration (only if a level is wanted) | Monotone mapping first-party → reference, fitted on one period and tested on a later one; rank correlation and level agreement | Same | Out-of-time agreement beats both the typical week and "same as last hour" |
| G6 Refresh-skip safety | On hours where ROVA would skip a paid live call, the share where the skipped call would have changed the displayed label | Paid live calls in a controlled sample | Miss rate below a pre-set ceiling |
| G7 Robustness | G3-G6 repeated for weekday/weekend, peak/off-peak and festival days; manipulation checks (several accounts, modified clients; `R/04-location/PRESENCE_DETECTION_AUDIT.md` section 3) | – | No subgroup fails |
| G8 Monitoring after launch | The same metrics recomputed on a rolling basis; automatic return to Stage 1 behaviour on failure | – | Defined before launch |

A passed gate permits only the claim it measured. G3 permits a direction cue, never a level or a count. CI-03 shows
why validating ROVA's levels against themselves does not count.

## 7. Reducing paid provider use while keeping accuracy

Agent H owns the credit and cost numbers. Crowd-intelligence points only:

| Option | Accuracy effect | Prerequisite | Class |
|---|---|---|---|
| Keep the typical week fresh on a schedule for launch venues (provider guidance 2-4 weeks) | Keeps FORECAST and the closed-hour skip, which avoids paid live calls at closed hours (`CR/besttime/service.py:991-1005`) | Fix BT-002 (code change, not done here) | STATICALLY VERIFIED mechanism; credits for Agent H |
| Stop requesting live at venues where live is never available | None: those calls return no live data | The existing 3-miss, 24 h cooldown (`config.py:126-127`) covers part of this; coverage measurement under C's plan | DOCUMENTED (ROVA record) / REQUIRES AUTHORISED PROVIDER VALIDATION |
| Show FORECAST without a live call when the user asks about a future hour | None: live describes only the current hour (`OFFICIAL_CAPABILITIES.md` section 6) | UI flow decision (Agent F, product owner) | DOCUMENTED |
| Skip a live refresh when first-party presence shows no change | Unknown until G6 is measured; it needs paid reference calls to measure | Stage 3 | HYPOTHESIS |

No saving from first-party data can be claimed before G6 passes.

## 8. Hand-offs

| To | Item |
|---|---|
| Agent F | CI-05 (cross-venue percentile comparison) and CI-06 (live-vs-typical wording); the "quieter than usual" test of principle 4 |
| Agent H | Section 7 options; the typical-week refresh credit cost |
| Agent I | Launch can rely only on Stage 1; venues without verified BestTime coverage show `unavailable` |
| Agent J | CI-02 and CI-03 rest on synthetic data; S4 and S5 ran real code with synthetic inputs |
| Product owner | Whether to collect presence at launch (D's options); the pre-registered values for G1-G8; wording changes for CI-06 and CI-07 |

## 9. What was run

| Command | Result |
|---|---|
| `env -i PATH=/usr/bin:/bin HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PYTHONPATH=. <agent-c venv>/bin/python .agents/tasks/rova-regional-destination-audit/agent-e/crowd_sim.py <out>` in the worktree's `backend/` | Completed in 2.8 s; output `agent-e/crowd_sim_results.json`. A clean environment, so no credential reached the process |
| Backend pytest for the crowd engine | **Not run**: it needs PostgreSQL/PostGIS (`backend/tests/conftest.py:138-170`, noted by Agent C), which this audit may not use |

The first import test wrote `__pycache__` folders under `backend/app/` (git-ignored). This agent created them at
21:20 UTC and deleted only those. The later runs wrote no bytecode. `git status` shows no change outside the report
folders.

## 10. External sources

| Title | Publisher | URL | Accessed | Claim used | Limitations |
|---|---|---|---|---|---|
| BestTime.app API Reference; Pricing; Terms | BestTime | via `R/03-besttime/OFFICIAL_CAPABILITIES.md` SRC-1 to SRC-3 | 2026-12-31 (Agent C) | Unit, no confidence field, refresh guidance, live coverage limits | As recorded by Agent C; not refetched |
| "Ministry of Tourism … Maharashtra" (Rajya Sabha reply, 4 Dec 2025) | Press Information Bureau, Government of India | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2199002 | 2026-12-31 | Maharashtra 2024: estimated 189,371,541 domestic and 3,705,170 foreign tourist visits | Visits, not unique people; state level only. Used in `SAMPLE_BIAS_AUDIT.md` |
| Foreign tourist visits in Maharashtra (Rajya Sabha reply, 5 Feb 2026) | Press Information Bureau | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2224263&lang=1&reg=3 | 2026-12-31 | Maharashtra had the highest share of India's foreign tourist visits in 2024, 17.69 % | Same |
| Telecom subscription data press release No. 120/2025 | TRAI | https://trai.gov.in/sites/default/files/2025-10/PR_No.120of2025_0.pdf | 2026-12-31 | **Not used**: the fetch tool cannot read PDF and no PDF text extractor is installed | UNAVAILABLE; device-availability figures are therefore not quoted |
| Android and Google Play location documents | Google | via `R/04-location/BATTERY_AND_PRIVACY_AUDIT.md` section 6 | 2026-12-31 (Agent D) | Background limits, Doze, approximate location, Play background policy | As recorded by Agent D |
