# Source provenance and confidence model (Agent E)

Base `main` at `63bcb0e`, 2026-12-31. Prefixes as in `HYBRID_INTELLIGENCE_STRATEGY.md`. This is a **proposal** written
as documentation. No code, schema or contract was changed. The reference rules in
`.agents/tasks/rova-regional-destination-audit/agent-e/crowd_sim.py` (`proposed_label`) apply them to the S4
scenarios. That run is SIMULATED.

## 1. Can today's system tell the brief's eight states apart?

| State | Distinguishable on `main`? | How | Gap |
|---|---|---|---|
| LIVE OBSERVED | Yes | `status=observed`, `basis=authorized_source` | `confidence` is always "high" (CI-08) |
| PROVIDER LIVE | Yes | `basis=provider_live`, `source=besttime`, `relative_busyness` | `confidence=null`; the label omits "for this place" (CI-06) |
| FORECAST | Yes | `typical` object inside `unavailable`; `/crowds/typical-week` | Lost after 35 days with no refresh path (CI-09) |
| HISTORICAL ESTIMATE | Partly | `/crowds/predictions` (Plus); basis `historical_model` is declared, never written | Validated against itself (CI-03) |
| FIRST-PARTY TREND | No | No trend is computed; presence gives only a band | CI-01 |
| INSUFFICIENT DATA | Yes | `insufficient_sample`, `insufficient_history`, `below_threshold` | – |
| EXPIRED | Partly | ROVA rows → `stale` (`CR/engine.py:318-319`) | An expired provider live reading equals "never fetched" (S4-05/06); an old typical week equals "no data" (S4-08). Android maps any expired value to "Crowd data unavailable" (`AM/Crowd.kt:133-142`) |
| UNAVAILABLE | Yes | `status=unavailable` + reason | – |

Evidence: VERIFIED for the rows exercised in S4 (real `live_condition` and `conditions_for`, synthetic inputs).
STATICALLY VERIFIED otherwise.

## 2. Provenance record (proposed)

Each value ROVA holds or shows carries these fields. Most already exist in the contract. New ones are marked **new**.

| Field | Meaning | Exists today |
|---|---|---|
| `source` | `rova` / `besttime` / operator id | Yes (`CR/schemas.py:57-61`; `source_id` in storage) |
| `kind` | LIVE OBSERVED, PROVIDER LIVE, FORECAST, HISTORICAL ESTIMATE, FIRST-PARTY TREND | Partly, via `status` + `basis` + `typical` |
| `scale` **new** | `absolute_count`, `venue_relative_provider`, `venue_relative_rova_percentile`, `participant_band` | No. Today it is implied by `basis` |
| `cross_venue_comparable` **new** | True only for `absolute_count` with capacity | No (CI-05) |
| `observed_window` | Start and end of what was observed | `as_of`, `valid_until`, `typical.hour_start` |
| `retrieved_at` | When ROVA got it | Yes for provider data |
| `freshness_state` **new** | `fresh`, `expired`, `purged` (see `DATA_FRESHNESS_MODEL.md`) | No (CI-07) |
| `last_valid_at` **new** | When an expired value stopped being valid, so "last reading 2 h ago" can be said | No |
| `mapping_state` | Matched, ambiguous, unsupported | Yes in storage; shown only as a reason |
| `sample_band` | First-party only | Internal (`sample_size_band`) |
| `validation` **new** | `unvalidated` or the id and date of the passed gate (G1-G8) | No |
| `conflict` **new** | Other current sources for the same venue and window, with their kinds | No (CI-04) |

## 3. Confidence: rules, not a formula

BestTime gives no confidence, sample size or accuracy (`R/03-besttime/OFFICIAL_CAPABILITIES.md` section 2). ROVA has no
measured accuracy for any source. A numeric or weighted confidence score would therefore be invented. The proposal:

1. **A confidence value is shown only where it was measured.** Until then the user sees provenance and age ("Live,
   BestTime.app, 14:00-15:00"; "Usually quiet at this hour, updated 9 days ago"). The current `confidence` field
   stays `null` for provider data, as it already is. It should not stay a fixed "high" for authorised feeds whose
   accuracy is unknown (CI-08).
2. **A source's maximum claim depends on its kind and validation**, not on a weight:

| Kind | Maximum claim | Requires |
|---|---|---|
| LIVE OBSERVED | Count-based level; cross-venue comparison | Feed accuracy assessed with the operator |
| PROVIDER LIVE | Level for this place now; above or below usual for this hour | Verified mapping |
| FORECAST | Usual level for this place at a given hour | Verified mapping; week within the provider's refresh guidance |
| HISTORICAL ESTIMATE | Usual level, ROVA model | G5 and the out-of-time test against an independent reference |
| FIRST-PARTY TREND | Direction only ("busier than an hour ago") | G2-G4 passed at this venue |
| First-party band | Nothing customer-facing | – |

3. **Claims are lowered, never raised, by context.** Two sources agreeing does not raise a claim before calibration,
   because agreement between uncalibrated scales is not defined. The following lower a claim one step or remove it:
   * the value is in its last part of validity (the cut-off is a product choice);
   * a FORECAST older than the provider's 2-4-week guidance but within ROVA's 35 days;
   * a current, validated second source disagrees (section 4);
   * a mapping accepted at a large distance (BT-014).

## 4. Disagreement

| Case | Hide by averaging? | Proposed handling |
|---|---|---|
| Same venue, same provider: live vs typical | No | Not a conflict. The difference is information ("quieter than usual") |
| Same venue: provider live vs a validated first-party direction cue | No | If the directions disagree, drop the cue and keep the provider level unqualified. Record the case. A rising disagreement rate sends the venue back to Stage 2 (G8) |
| Same venue: provider live vs unvalidated first-party | No | Not shown. Logged as a calibration pair |
| Same venue: authorised count vs provider live | No | Show the count-based level and log both. If the operator's accuracy is known, the count may be preferred; otherwise neither gains confidence |
| Different venues | – | Not comparable unless both are absolute counts |

**Answer to the brief:** yes, disagreement should lower the claim and be recorded. It must not be hidden by
averaging, and today it is not averaged. But today the precedence hides it without recording it (CI-04). Before
calibration, "disagreement" between a percentile and a percentage is undefined. The first step is to log the pairs,
not to react to them.

## 5. Calibration needed before scales can be combined

| Pair | Problem | Needed |
|---|---|---|
| First-party count ↔ BestTime % | The count depends on adoption, permission, detection yield and venue size. The % is relative to the venue's own peak | Per-venue paired series over held-out weeks; normalisation by regional active users (G2); a monotone mapping tested out of time (G5) |
| ROVA percentile ↔ BestTime % | Both venue-relative, but with different baselines: the ROVA baseline holds only windows with ≥ 10 contributors (CI-02), BestTime's is the typical week | Same, plus re-deriving the ROVA percentile against all open windows, or dropping it |
| Authorised count ↔ BestTime % | Absolute vs relative | Per-venue regression of count on % over many hours; valid only for that venue |
| Any first-party ↔ total attendance | Unknown participation share (S1) | Not attempted. `estimated_visitors` stays null for first-party data (database CHECK, `docs/backend/CROWD_METHODOLOGY.md:61-63`) |

## 6. Effect on today's surfaces (for Agents F and K)

| Surface | Today | Under this model |
|---|---|---|
| Crowd badge | "Live crowd activity · Low crowd" | Same level, worded for this place; age shown; expired shown as expired (product decision) |
| Quiet Nearby `verified_quieter` | Allowed between two contributor-sample levels (CI-05) | Only between `cross_venue_comparable` values |
| Quiet Nearby `verified_low` with provider live | "Quieter than usual for this place right now" for any value ≤ 40 % | Say "quieter than usual" only when live < typical for this hour; otherwise "low for this place" |
| Plus predictions | Served when the self-referential validation passes | Served only after an independent-reference test |
