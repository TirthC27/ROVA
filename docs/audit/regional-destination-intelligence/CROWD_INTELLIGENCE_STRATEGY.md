# Crowd intelligence strategy

Consolidation of Agent E (with Agents C and D) and the independent review. Audit date 2026-12-31 (sandbox clock). Base
`main` at `63bcb0e`. Simulations used synthetic data and are labelled SIMULATED; they describe no real venue or user.

## 1. Answer

Launch in **Stage 1 (cold start)**: show BestTime forecasts and live readings with their source and age where a venue
is covered, "Crowd data unavailable" everywhere else, and no first-party crowd signal. The code already keeps sources
apart, never averages them and never treats missing data as quiet (STATICALLY VERIFIED). No Maharashtra or Bengaluru
venue is covered yet (VERIFIED absence).

## 2. Sources and what each may claim

| Source | Unit | Comparable across venues | Maximum claim | State today |
|---|---|---|---|---|
| Authorised operator count (LIVE OBSERVED) | People; level from count ÷ capacity | Only absolute counts | Count-based level and comparison | No feed for the launch regions |
| BestTime live (PROVIDER LIVE) | % of this venue's busiest typical hour | No | Level for this place now; above or below usual for this hour | Built; no launch mapping |
| BestTime typical week (FORECAST) | Same scale | No | "Usually quiet / busy at this hour" | Built; expires without refresh |
| ROVA prediction model | ROVA levels | No | Nothing until validated against an independent reference | Cannot become ready in live mode |
| ROVA contributor percentile | Venue-relative percentile | No | Nothing until validated | Route disabled by default |
| Venue presence band | Participating accounts, 10-24 / 25-99 / 100+ | No | Nothing customer-facing | Display off; no consumer |

Priority when answering "how crowded is it now?": authorised count, then BestTime live, then forecast worded as a
usual pattern, then unavailable with a reason. Sources are never combined into one number.

## 3. Why participating users cannot be turned into attendance

In the simulation, 10 participating users are consistent with about 100 to 18,000 people under synthetic participation
shares of 0.1 to 5 % (SIMULATED). ROVA never extrapolates, and a database constraint keeps `estimated_visitors` null
for first-party data. Keep that. Bias sources: adoption, fine plus background permission, Android only, age 18+, Doze,
venue size, the 80-geofence limit, sensitive venues excluded by design, and tourists (Maharashtra had 189.4 million
domestic and 3.7 million foreign tourist visits in 2024, DOCUMENTED), who are less likely to run the app
(HYPOTHESIS).

Direction is also unreliable at small counts: at 1 to 10 expected participants an unchanged crowd appears to rise 35 to
46 % of the time, and if participation itself varies (CV 0.5), even 100 gives the wrong direction about 17 to 29 % of the
time (SIMULATED).

## 4. Defects and gaps to fix before trusting labels

| Id | Problem | Class |
|---|---|---|
| CI-02 | The contributor percentile uses only windows with 10 or more contributors, so "low" means low among busy windows | STATICALLY VERIFIED + SIMULATED |
| CI-03 | The prediction model is validated against ROVA's own labels; it reached "ready" while matching true relative levels only 33 to 41 % of the time | STATICALLY VERIFIED + SIMULATED |
| CI-05 / FINDING-1004 | Cross-venue "quieter" is still computed for contributor percentiles and for operator-versus-percentile mixes; only BestTime live is excluded. Not reachable in a default live configuration | VERIFIED (real code, synthetic inputs) |
| CI-06 | BestTime "low" means at most 40 % of the venue's weekly peak, but the text says "Quieter than usual"; the provider's live-versus-forecast delta is stored and never read | STATICALLY VERIFIED |
| CI-07 | An expired live reading looks like one never fetched; a week older than 35 days looks like no data | VERIFIED (real code, synthetic inputs) |
| CI-08 | Confidence values are fixed rules with no derivation (operator feeds always "high") | STATICALLY VERIFIED |
| CI-09 / BT-002 | The typical week, the main launch signal, is never refreshed from Android and disappears after 35 days | STATICALLY VERIFIED |
| FINDING-513 | Partly addressed: typical, closed and live states are worded separately | STATICALLY VERIFIED |

Confidence: show a numeric confidence only where it was measured. No new weights or formulas should be introduced.
Disagreement between sources should lower the claim and be logged, never averaged.

Proposed freshness states: FRESH (full claim), AGING (forecast older than 4 weeks: usual pattern only), EXPIRED
("last live reading at HH:MM", no current claim, never ranked), PURGED (unavailable). This needs a contract addition and
a wording decision.

## 5. Staged model

Stages are per venue and set by evidence, not by user counts.

| Stage | May show | Must exist first |
|---|---|---|
| 1 Cold start (launch) | Provider live, forecast, authorised counts, otherwise unavailable | Verified mapping and measured coverage |
| 2 Early adoption | Stage 1; first-party aggregates logged internally next to provider values | Product decision to collect, approved disclosure, k-thresholded aggregate history, measured share of publishable hours |
| 3 Established | A direction cue ("busier than an hour ago") at validated venues; possibly skipped refreshes | Direction skill and false-change rate on held-out weeks against an independent reference; miss rate before skipping paid calls |
| 4 Mature | First-party prediction | Out-of-time accuracy beating both the typical week and persistence across seasons |

Validation gates (values pre-registered by the product owner): G1 coverage, G2 participation stability, G3 direction
skill, G4 false-change rate, G5 level calibration, G6 refresh-skip safety, G7 subgroup robustness, G8 post-launch
monitoring with automatic fallback. The k = 10 disclosure threshold is a privacy rule, not evidence of statistical
sufficiency.

The brief's simulation counts of 1, 5, 10, 50 and 100 users map to: insufficient data, insufficient data, band 10-24,
band 25-99, band 100+, none of which supports a customer-facing crowd level before the gates pass.

## 6. Operating with almost no users (brief question 14)

1. Run the controlled BestTime validation so ROVA knows which venues are covered.
2. Refresh typical weeks on a schedule for mapped venues.
3. Answer "good time to visit?" from the forecast; call live only for the current hour.
4. Show "unavailable" honestly; never fill gaps.
5. Weight coverage when choosing which places to launch.
6. If presence is collected at all, keep an aggregate history, or nothing can ever be validated.

## 7. Verdict

| Area | Verdict | Why | Smallest actions to the next level |
|---|---|---|---|
| Crowd accuracy readiness | **INSUFFICIENT EVIDENCE** | No launch coverage, no reference data, no published provider accuracy | Run the validation; then compare forecasts against on-site observation at a few venues; fix CI-05 and CI-06 before showing comparisons |

Sources: `05-crowd-intelligence/`, `03-besttime/`, `04-location/`, `11-review/`.
