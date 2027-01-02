# Cost optimisation report

Consolidation of Agent H and the independent review (formulas independently reproduced, J-18). Audit date 2026-12-31
(sandbox clock). No API call, purchase or provisioning. Every usage and cost figure is **ESTIMATED** from the
assumptions below, not measured. Calculator: `08-costs/calculator/index.html`.

## 1. Bottom line

* With ROVA's shared hourly cache, paid calls scale with destinations and open hours, not users. For 54 destinations:
  about 2,400, 4,300 and 4,400 credits a month at 100, 1,000 and 10,000 DAU. This depends on BestTime permitting one
  observation to be shown to many users, which is not established (REQUIRES AUTHORISED PROVIDER VALIDATION).
* A live-capable plan costs at least $96 to $119 a month (₹8,989 to ₹11,143 before tax). No published live plan fits
  ₹5,000 or less.
* ROVA's ledger caps (100 forecast-bucket credits a month, 200 total) are below the need of 10 DAU. They would stop
  paid calls on day 2 at 100 DAU.

## 2. Assumptions and formulas

Lookups a day: `L = DAU × s × (v + q(1 + κ))` with `s` = 1.5 sessions, `v` = 2 crowd-sheet opens, `q` = 1 Quiet Nearby
load, `κ` = 1.5 alternative lookups, so `L = 6.75 × DAU`. Per destination `L_i = L × p_i` (Zipf, α = 1). `H` = 12 demand
hours, `m` = 0.6 share BestTime serves, `λ` = 0.3 share of those with live data, `f` = 0.02 waste, `R` = 14 day week
refresh, `c_live` = 1, `c_ref` = 2, `c_fail` = 1, `N` = 54. Exchange rate ₹93.64 per USD (secondary source, J-36;
confirm with FBIL). 18 % GST may apply (confirm with an accountant).

Alternative lookups currently cost nothing at launch, because Quiet Nearby has no hero and cannot spend without one
(J-28). The model therefore slightly overstates launch cost: removing them lowers strategy B by about 16 % at 100 DAU
and 0 % at 10,000 DAU. Do not attribute launch spend to Quiet Nearby.

Monthly credits (30 days):

| Strategy | Symbolic form |
|---|---|
| A every interaction | `30 × L × (m(1+f)c_live + (1−m)c_fail)` |
| B shared cache | `30 Σ_i [ m(1+f)((λC_i + (1−λ)n_i)c_live + a_i c_ref/R) + (1−m) r_i c_fail ]` with `C_i = H(1−e^(−L_i/H))`, `n_i = min(C_i, L_i/(1+L_i))`, `a_i = 1−e^(−R L_i)`, `r_i = 1/(30+1/L_i)` |
| C scheduled refresh of all | `30 N [ m(1+f)((λH + 1−λ)c_live + c_ref/R) + (1−m)c_fail/30 ]`, independent of DAU |
| D demand plus proactive hot venues | B, with hot venues (`7L_i ≥ 50`): live `λ(P + (H−P)(1−e^(−L_i/H))) + (1−λ)n_i`, `P` = 8, `R` = 7 |
| E D plus first-party signal | D with live calls × (1 − σ), σ = 0.2 (HYPOTHESIS; no signal exists) |
| F forecast-first, selective live | `30 Σ_i [ m(1+f)((λH(1−e^(−φL_i/H)) + (1−λ)/30)c_live + c_ref/R) + (1−m)c_fail/30 ]`, φ = 0.3 (HYPOTHESIS) |

Upper bound for B at any DAU: `30Nm(λH + 1 − λ) + 2.14 N m c_ref + N(1 − m)`, about 4,400 credits for N = 54.

## 3. Refresh strategies at 100, 1,000 and 10,000 DAU

54 destinations, typical use. Credits a month and Pro Usage USD.

| Strategy | 100 DAU | 1,000 DAU | 10,000 DAU | Cheapest at 100 DAU | Risk and experience |
|---|---|---|---|---|---|
| A every interaction | 20,493 / $252 | 204,930 / $834 | 2,049,300 / $2,678 | Pro Venues 100, $119 | About 280 requests a minute at 10,000 DAU peak, limit 300; slow first view |
| **B shared cache (on `main`)** | **2,362 / $120** | **4,317 / $138** | **4,425 / $139** | Pro Venues 100, $119 | Week goes stale without refresh |
| C scheduled refresh of all | 4,426 / $139 | 4,426 / $139 | 4,426 / $139 | Pro Venues 100, $119 | Pays for places nobody opens |
| D B plus hot-venue pre-warm | 2,664 / $123 | 4,523 / $140 | 4,567 / $140 | Pro Venues 100, $119 | Enable only with demand data |
| E D plus first-party skip | 2,174 / $119 | 3,679 / $132 | 3,714 / $132 | Pro Usage, $119 | Needs a validated signal that does not exist |
| F forecast-first | 921 / $107 | 2,877 / $125 | 3,755 / $133 | Pro Usage, $107 | Changes what users see |

On Pro Venues sized to the curated footprint, strategies that stay inside it cost a flat $119 (₹11,143 ex GST, ₹13,149
incl) at every DAU, or $96 (₹8,989 / ₹10,608) if only mapped venues use slots (about 32 of 54). Cost per DAU a month at
₹11,143: ₹111 at 100, ₹11 at 1,000, ₹1.1 at 10,000. Cost per destination: about ₹206 a month.

Sensitivity (strategy B, 100 / 1,000 / 10,000 DAU): `m` 0.3 gives 1,208 / 2,185 / 2,240 and 0.9 gives 3,516 / 6,448 /
6,611; `λ` 0 gives 1,005 / 1,137 / 1,153 and 0.6 gives 3,718 / 7,497 / 7,697. Heavy, weekend, festival and viral use stay
near 4,400 credits at 10,000 DAU. Geographic concentration matters little at 54 destinations and much at 500 (13,188 to
27,401 credits at 1,000 DAU). A cold first day maps every venue: about 234 credits against a 50 daily cap.

Recommendation: **B with a scheduled 14-day week refresh** (about 140 credits a month for 32 mapped venues). Choose the
plan after the validation measures `m` and `λ`. If live data is rare, forecast-only Basic ($29) is enough. Do not adopt
A; do not plan E; enable D only with demand data.

## 4. Can 100 viewers share one observation? (brief question 16)

Technically yes on `main`, for one destination record within one clock hour: 100 concurrent demands make at most one
forecast and one live call (STATICALLY VERIFIED; ROVA's mock test records it). Permission is not established. Exceptions:
duplicate records each pay; requests either side of the hour make two live calls; a timeout may be paid again after
30 minutes on `main`. If BestTime required one retrieval per view, strategy A applies.

PostgreSQL is enough: ledger, advisory locks, in-flight rows and the job queue cover deduplication and coordination. At
10,000 DAU the model adds under 2 writes a second. No Redis, Kafka, Celery or microservices.

## 5. Monthly external API budgets (brief question 18)

BestTime only, excluding hosting. No budget is assumed to match a subscription.

| Budget | USD ex GST / incl GST headroom | What a published plan allows | Realistic delivery |
|---|---|---|---|
| ₹0 | $0 | Only free test credits, if they still exist and the founder approves | Forecast-only pilot of 54 places (about 200 credits a month plus 90 once). Otherwise discovery with "no crowd data" |
| ₹1,000 | $10.68 / $9.05 | Nothing | Same as ₹0 |
| ₹2,500 | $26.70 / $22.62 | Nothing (below Basic's $29) | Same as ₹0 |
| ₹5,000 | $53.40 / $45.25 | Basic only, 1,334 / 1,131 credits | Forecast-only for up to about 440 / 370 places. No live |
| ₹10,000 | $106.79 / $90.50 | Ex GST: Pro Venues 50 or Pro Usage (about 865 credits). Incl GST: Basic only | Live only if GST does not apply and ≤ 50 venues (₹8,989) |
| ₹25,000 | $266.98 / $226.25 | Pro Venues up to 1,000 venues ex GST, 500 incl | Live for A or B at any DAU, with margin |

Prices can change on 30 days' notice. The pricing page mentions student, non-profit and backlink offers without
amounts; asking is a founder decision.

## 6. Hosting and images

ESTIMATED, from prices the repository recorded on 2026-12-25 and this audit did not re-fetch.

| Scenario (54 destinations) | Hosting | BestTime | Total ₹ ex GST | ₹ incl 18 % on both |
|---|---:|---:|---:|---:|
| Forecast-only on free credits | $44 to $57 | $0 | 4,120 to 5,337 | 4,862 to 6,298 |
| Forecast-only, Basic | $57 | $29 | 8,053 | 9,503 |
| Live, Pro Venues 100 | $57 | $119 | 16,480 | 19,447 |
| Live, Pro Venues 100, 10,000 DAU | $98 | $119 | 20,320 | 23,977 |

Photos cost no provider money. About 0.12 GB for 54 destinations and 0.4 GB for 184. Serving images from the API host
at 10,000 DAU could cost about $120 a month in egress (ASSUMPTION on views); object storage with free egress would
avoid it.

## 7. Actions, in order

1. Founder sets a monthly budget.
2. Merge #11, #13 and #14 (anonymous paid demand, in-memory limits, per-process circuit).
3. Allow paid calls only for curated destinations; today any of 5,361 records can be paid for.
4. Set ledger caps from the calculator; add a distinct-venue counter for Pro Venues.
5. Refresh typical weeks on schedule.
6. Do not retry rejected matches with the same query; resolve duplicates before mapping.
7. Verify the rotated keys and balance; get slot and shared-cache answers in writing.

## 8. Verdict

| Area | Verdict | Why | Smallest actions to READY WITH CONDITIONS |
|---|---|---|---|
| API budget readiness | **NOT READY** | Caps below need, no plan chosen, protections unmerged, slot and GST questions open | Actions 1 to 4 and 7 |

Sources: `08-costs/`, `11-review/`.
