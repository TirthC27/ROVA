# Sprint 4 cost results: BestTime credits, provider expenditure and incremental hosting

**Status: simulated and projected. Not measured customer traffic, and no provider expenditure has occurred.** Every
number below comes from `cost_projection_sprint4.json` (3 seeds per row) or from the price and hosting references in
`INFRASTRUCTURE_COST_POLICY.md`. No BestTime call, balance check or coupon was used.

## 1. Labels, scope and scenarios

Labels used in this file, the same as the sandbox benchmark file:

| Label | Meaning here |
|---|---|
| Actual expenditure | None. No provider invoice exists and no paid resource was provisioned. |
| Measured resource consumption | Not used in this file. Sandbox measurements are in `BENCHMARK_RESULTS.md`. |
| Simulated usage | Credits, provider calls, cache hits and storage rows from the Monte Carlo replay. |
| Projected monthly expenses | Provider Pro Usage formula applied to simulated credits. |
| Costs before promotional credits | All USD figures. No credit is assumed. |
| Conditional costs after approved credits | **Not applicable.** No startup credit or BestTime coupon is approved or assumed. |

Scenarios (model labels from `besttime_cost_projection.py`):

* **A, naive.** Every lookup forecasts by name and address and calls live. No shared cache. Each Quiet Nearby request
  makes origin plus three candidate lookups without a cache. A is one month with no carried state.
* **B, existing Sprint 2.** Shared mapping and live cache, demand-only live calls, one live call per venue per local
  hour, a 24-hour pause after three live misses, 30-day negative cache, 14-day typical-week refresh, and Quiet Nearby
  walking 3 attempts over 10 candidates. The steady month is shown.
* **C, final Sprint 4.** B plus the implemented Sprint 4 rules (`SPRINT4_REPORT.md` §3 to §5; policy summary in
  `INFRASTRUCTURE_COST_POLICY.md` § 14.4): cache-only browsing, cache-first Quiet Nearby with early stop at the first
  cached low reading, 30 candidates where only callable candidates use a slot, one provider run per origin per hour,
  a 12-credit request cap, a 30-minute backoff after a failed live call, and the existing credit limits. Steady month.

Inputs (shared by all scenarios, from the Sprint 2 model): 60 % of MAU use crowd information; typical demand is 10
lookups per participating user per month, 35 % with week views, and 1 Quiet Nearby request; higher demand is 2.5 times
the lookups, 50 % week views and 3 Quiet Nearby requests. Venue pools: concentrated 2,000 venues (Zipf 1.1); dispersed
100,000 venues (Zipf 0.5). Provider shares: 60 % of venues supported, 30 % of those with live data, 33 % of live
readings low (assumed). Query credits are 0 in every scenario because no flow calls `query_week` or Venue Search.

Reproduce from `ROVA/backend`: `python3 scripts/besttime_cost_projection.py --out <file> --runs 3` (about 13 minutes on
the sandbox). The rerun on 2026-12-26 reproduced `scenario_matrix` and `sensitivity` exactly. The rerun on 2026-12-27, after adding the
outcome counters in section 3b, reproduced every earlier value in the committed JSON exactly (zero differences).

Price sources: BestTime Pro Usage (https://besttime.app/subscription/pricing, fetched 2026-12-25, not rechecked in
Sprint 4). EBS gp3 ap-south-1 $0.0912 per GB-month (`INFRASTRUCTURE_COST_POLICY.md` § 13.2, verified 2026-12-25). No new
pricing was needed, so no new source was fetched.

## 2. Hosting: Sprint 3 estimates reused, Sprint 4 increment separate

Sprint 4 creates no paid resource, table, index, queue or job, and it adds no migration (head `0013`). Hosting therefore
stays at the Sprint 3 closure estimates, which are not repeated here (`INFRASTRUCTURE_COST_POLICY.md` § 14.3):

| MAU | Plan A before credits, USD/month (absorbed by credits if approved) | Plan B cash, USD/month |
|---:|---|---|
| 100 | about 56 | about 70 |
| 1,000 | about 56 | about 70 |
| 10,000 | about 101 | about 70 |
| 100,000 | 315 to 332 | about 189 |

Sprint 4 increment (incremental, not total hosting): the added BestTime ledger storage in section 5 (at most $0.0028 per month
for each month of added ledger, at 100,000 MAU, dispersed, higher demand), plus extra compute. The extra compute is database
reads from cache-only Quiet Nearby, which the benchmark measured locally but did not price. The increment is the same
under Plan A and Plan B. Only provider expenditure depends on usage.

The hosting totals above are the § 14.3 figures and are not split by geography in this file.

## 3. Credits per scenario (credits per month)

A is a single month without shared state, which is its steady state in expectation. B and C are the steady month (second replayed month). Forecast = forecast_new + forecast_refresh. Query credits are 0 in every scenario.

| MAU | Geography | Demand | A forecast | A live | A total | B forecast | B live | B total | C forecast | C live | C total | Query credits (A / B / C) |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 100 | Concentrated | Typical | 2,100 | 840 | 2,940 | 401 | 370 | 771 | 398 | 376 | 774 | 0 / 0 / 0 |
| 100 | Concentrated | Higher | 5,940 | 2,220 | 8,160 | 806 | 764 | 1,571 | 846 | 980 | 1,827 | 0 / 0 / 0 |
| 100 | Dispersed | Typical | 2,100 | 840 | 2,940 | 1,636 | 516 | 2,153 | 1,591 | 490 | 2,081 | 0 / 0 / 0 |
| 100 | Dispersed | Higher | 5,940 | 2,220 | 8,160 | 4,319 | 1,267 | 5,585 | 4,337 | 1,298 | 5,635 | 0 / 0 / 0 |
| 1,000 | Concentrated | Typical | 21,000 | 8,400 | 29,400 | 1,401 | 2,188 | 3,589 | 1,459 | 2,631 | 4,090 | 0 / 0 / 0 |
| 1,000 | Concentrated | Higher | 59,400 | 22,200 | 81,600 | 2,348 | 4,658 | 7,006 | 2,412 | 5,719 | 8,132 | 0 / 0 / 0 |
| 1,000 | Dispersed | Typical | 21,000 | 8,400 | 29,400 | 13,422 | 4,980 | 18,402 | 13,485 | 5,023 | 18,508 | 0 / 0 / 0 |
| 1,000 | Dispersed | Higher | 59,400 | 22,200 | 81,600 | 30,467 | 13,035 | 43,503 | 30,665 | 13,258 | 43,923 | 0 / 0 / 0 |
| 10,000 | Concentrated | Typical | 210,000 | 84,000 | 294,000 | 3,464 | 10,878 | 14,342 | 3,467 | 12,938 | 16,404 | 0 / 0 / 0 |
| 10,000 | Concentrated | Higher | 594,000 | 222,000 | 816,000 | 4,802 | 18,443 | 23,245 | 4,802 | 18,372 | 23,174 | 0 / 0 / 0 |
| 10,000 | Dispersed | Typical | 210,000 | 84,000 | 294,000 | 59,275 | 48,318 | 107,593 | 59,491 | 50,324 | 109,815 | 0 / 0 / 0 |
| 10,000 | Dispersed | Higher | 594,000 | 222,000 | 816,000 | 96,654 | 120,573 | 217,227 | 96,977 | 129,499 | 226,476 | 0 / 0 / 0 |
| 100,000 | Concentrated | Typical | 2,100,000 | 840,000 | 2,940,000 | 5,498 | 33,342 | 38,840 | 5,534 | 35,852 | 41,386 | 0 / 0 / 0 |
| 100,000 | Concentrated | Higher | 5,940,000 | 2,220,000 | 8,160,000 | 5,732 | 42,529 | 48,261 | 5,735 | 43,912 | 49,647 | 0 / 0 / 0 |
| 100,000 | Dispersed | Typical | 2,100,000 | 840,000 | 2,940,000 | 154,717 | 378,817 | 533,533 | 154,910 | 410,020 | 564,931 | 0 / 0 / 0 |
| 100,000 | Dispersed | Higher | 5,940,000 | 2,220,000 | 8,160,000 | 235,039 | 766,849 | 1,001,888 | 235,687 | 848,961 | 1,084,648 | 0 / 0 / 0 |

## 3b. Recommendation efficiency: Sprint 2 (B) against Sprint 4 (C)

Source: `cost_projection_sprint4.json`, fields `quiet_nearby_*` and `qn_*` in the steady month of B and C (added
2026-12-27; the earlier fields did not change). Means over 3 seeds, rounded, so the three outcome counts can differ from the
request count by 1. Both policies get the same traffic per row: the request count is identical for B and C in all 16 rows.
Concentrated and dispersed traffic are reported separately in each row.

Definitions, per Quiet Nearby request with a selected origin:

* **Successful supported**: at the time of the answer, a candidate has a verified low live reading. The low share is
  assumed (33 % of readings, `--live-low-share`).
* **Unknown crowd**: no successful alternative, but at least one supported candidate has no verified reading. The app
  could show it as an alternative with unknown crowd information.
* **No suitable**: no successful alternative and no supported candidate.
* **Success %**: successful supported requests divided by Quiet Nearby requests.
* **Forecast and live credits**: credits spent inside the request, on the origin and the candidate lookups.
  **Query credits**: 0 in every row, because no flow calls `query_week` or Venue Search.
* **Credits per success**: Quiet Nearby credits divided by successful supported requests.
* **Provider USD per success**: the marginal Pro Usage cost of the Quiet Nearby credits within the month's tiers, divided
  by successful supported requests. The $99 base fee is excluded, because it does not change per request.
* **Projected monthly BestTime USD**: the whole-month Pro Usage total, as in section 5 (base fee included).

### 3b.1 Requests and outcomes (steady month, 3 seeds, means)

| MAU | Geography | Demand | QN requests | Successful supported, B / C | Unknown crowd, B / C | No suitable, B / C | Success %, B / C |
|---:|---|---|---:|---:|---:|---:|---:|
| 100 | Concentrated | Typical | 60 / 60 | 8 / 26 | 51 / 34 | 0 / 0 | 13.3 % / 43.3 % |
| 100 | Concentrated | Higher | 177 / 177 | 35 / 47 | 142 / 130 | 0 / 0 | 19.8 % / 26.6 % |
| 100 | Dispersed | Typical | 60 / 60 | 13 / 10 | 47 / 50 | 0 / 0 | 21.7 % / 16.7 % |
| 100 | Dispersed | Higher | 177 / 177 | 25 / 29 | 152 / 148 | 0 / 0 | 14.1 % / 16.4 % |
| 1,000 | Concentrated | Typical | 597 / 597 | 63 / 342 | 533 / 254 | 0 / 0 | 10.6 % / 57.3 % |
| 1,000 | Concentrated | Higher | 1,778 / 1,778 | 380 / 1,008 | 1,395 / 770 | 3 / 0 | 21.4 % / 56.7 % |
| 1,000 | Dispersed | Typical | 597 / 597 | 101 / 99 | 496 / 497 | 0 / 0 | 16.9 % / 16.6 % |
| 1,000 | Dispersed | Higher | 1,778 / 1,778 | 286 / 348 | 1,492 / 1,430 | 0 / 0 | 16.1 % / 19.6 % |
| 10,000 | Concentrated | Typical | 6,011 / 6,011 | 2,050 / 3,794 | 3,959 / 2,217 | 2 / 0 | 34.1 % / 63.1 % |
| 10,000 | Concentrated | Higher | 18,052 / 18,052 | 7,705 / 14,679 | 10,270 / 3,374 | 77 / 0 | 42.7 % / 81.3 % |
| 10,000 | Dispersed | Typical | 6,011 / 6,011 | 1,134 / 1,480 | 4,876 / 4,531 | 2 / 0 | 18.9 % / 24.6 % |
| 10,000 | Dispersed | Higher | 18,052 / 18,052 | 3,192 / 5,487 | 14,857 / 12,565 | 3 / 0 | 17.7 % / 30.4 % |
| 100,000 | Concentrated | Typical | 59,990 / 59,990 | 21,350 / 44,713 | 38,607 / 15,277 | 34 / 0 | 35.6 % / 74.5 % |
| 100,000 | Concentrated | Higher | 180,110 / 180,110 | 48,679 / 108,359 | 131,377 / 71,751 | 54 / 0 | 27.0 % / 60.2 % |
| 100,000 | Dispersed | Typical | 59,990 / 59,990 | 12,466 / 26,717 | 47,503 / 33,274 | 21 / 0 | 20.8 % / 44.5 % |
| 100,000 | Dispersed | Higher | 180,110 / 180,110 | 43,845 / 102,282 | 136,168 / 77,828 | 97 / 0 | 24.3 % / 56.8 % |

### 3b.2 Quiet Nearby credits and cost per success

| MAU | Geography | Demand | Forecast credits, B / C | Live credits, B / C | Query credits | QN credits, B / C | Credits per success, B / C | Provider USD per success, B / C | Projected monthly BestTime USD, B / C |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| 100 | Concentrated | Typical | 56 / 61 | 111 / 127 | 0 / 0 | 167 / 188 | 20.88 / 7.23 | 0.1888 / 0.0650 | 105.94 / 105.97 |
| 100 | Concentrated | Higher | 83 / 161 | 234 / 476 | 0 / 0 | 317 / 637 | 9.06 / 13.55 | 0.0814 / 0.1219 | 113.14 / 115.44 |
| 100 | Dispersed | Typical | 379 / 358 | 151 / 136 | 0 / 0 | 529 / 494 | 40.69 / 49.40 | 0.3662 / 0.4440 | 118.38 / 117.73 |
| 100 | Dispersed | Higher | 1,013 / 1,023 | 397 / 417 | 0 / 0 | 1,410 / 1,440 | 56.40 / 49.66 | 0.5076 / 0.4469 | 149.26 / 149.72 |
| 1,000 | Concentrated | Typical | 113 / 189 | 561 / 1,099 | 0 / 0 | 675 / 1,288 | 10.71 / 3.77 | 0.0963 / 0.0339 | 131.30 / 135.81 |
| 1,000 | Concentrated | Higher | 119 / 192 | 1,369 / 2,801 | 0 / 0 | 1,488 / 2,993 | 3.92 / 2.97 | 0.0352 / 0.0267 | 162.05 / 172.19 |
| 1,000 | Dispersed | Typical | 2,924 / 2,976 | 1,413 / 1,434 | 0 / 0 | 4,337 / 4,409 | 42.94 / 44.54 | 0.2576 / 0.2673 | 239.41 / 240.05 |
| 1,000 | Dispersed | Higher | 6,443 / 6,771 | 4,237 / 4,431 | 0 / 0 | 10,680 / 11,202 | 37.34 / 32.19 | 0.2241 / 0.1931 | 390.02 / 392.54 |
| 10,000 | Concentrated | Typical | 106 / 204 | 2,533 / 5,586 | 0 / 0 | 2,639 / 5,790 | 1.29 / 1.53 | 0.0077 / 0.0092 | 215.05 / 227.42 |
| 10,000 | Concentrated | Higher | 138 / 131 | 4,909 / 5,164 | 0 / 0 | 5,046 / 5,295 | 0.65 / 0.36 | 0.0039 / 0.0022 | 268.47 / 268.04 |
| 10,000 | Dispersed | Typical | 9,688 / 10,843 | 13,836 / 15,875 | 0 / 0 | 23,524 / 26,719 | 20.74 / 18.05 | 0.0910 / 0.0752 | 736.59 / 738.82 |
| 10,000 | Dispersed | Higher | 9,466 / 11,042 | 39,100 / 48,659 | 0 / 0 | 48,566 / 59,701 | 15.21 / 10.88 | 0.0152 / 0.0109 | 846.23 / 855.48 |
| 100,000 | Concentrated | Typical | 117 / 215 | 6,922 / 13,083 | 0 / 0 | 7,039 / 13,298 | 0.33 / 0.30 | 0.0020 / 0.0018 | 362.04 / 377.32 |
| 100,000 | Concentrated | Higher | 107 / 203 | 8,846 / 15,295 | 0 / 0 | 8,953 / 15,498 | 0.18 / 0.14 | 0.0011 / 0.0009 | 418.57 / 426.88 |
| 100,000 | Dispersed | Typical | 8,555 / 10,412 | 107,770 / 144,113 | 0 / 0 | 116,325 / 154,524 | 9.33 / 5.78 | 0.0093 / 0.0058 | 1,162.53 / 1,193.93 |
| 100,000 | Dispersed | Higher | 9,182 / 11,514 | 246,504 / 355,638 | 0 / 0 | 255,687 / 367,152 | 5.83 / 3.59 | 0.0058 / 0.0036 | 1,630.89 / 1,713.65 |

Reading the rows:

* **Concentrated traffic.** C finds a successful alternative more often in all eight concentrated rows. At 1,000 MAU,
  typical demand, success rises from 10.6 % to 57.3 %. Credits per success fall from 10.71 to 3.77, and provider USD per
  success from $0.096 to $0.034. The projected monthly total rises from $131.30 to $135.81.
* **Dispersed traffic.** The gain is small at 100 and 1,000 MAU. At 100 MAU, typical, success falls from 21.7 % to 16.7 %.
  At 1,000 MAU, typical, it moves from 16.9 % to 16.6 %, and C costs more per success (44.54 against 42.94 credits).
  The gain appears at larger scale: at 100,000 MAU, typical, success rises from 20.8 % to 44.5 %, and credits per success
  fall from 9.33 to 5.78.
* **Cost per success.** C has the lower value in 12 of 16 rows. It is higher in four rows: 100 concentrated higher
  (9.06 to 13.55), 100 dispersed typical (40.69 to 49.40), 1,000 dispersed typical (42.94 to 44.54), and 10,000
  concentrated typical (1.29 to 1.53). The 100-MAU counts are small (60 or 177 requests), so those percentages are noisy.
* **Higher spend with better results.** At 10,000 MAU, concentrated, higher demand, C spends about 5 % more Quiet Nearby
  credits than B (5,295 against 5,046). Success rises from 42.7 % to 81.3 %, so credits per success fall from 0.65 to
  0.36. A higher BestTime cost in a row does not, on its own, show a worse design.
* **Why the rule gains.** The gain comes from the Sprint 4 candidate walk (up to 30 candidates, uncallable candidates use no
  slot, early stop on the first verified low reading). It does not come from a larger credit budget per request, because
  the per-request cap stays at 12 credits and three slots. The simulation does not separate the candidate count from the
  skip and early-stop rules.
* **Relative activity.** Venue popularity follows a Zipf weight in the simulation. These are relative-activity assumptions,
  not verified visitor headcounts. Absolute visitor numbers were not used.

Limits specific to this section:

* "Unknown crowd" is the usual non-success outcome. "No suitable" is almost zero because the model has no opening hours
  and no typical-level data, so any supported venue counts as suitable. Real "no suitable" rates will be higher.
* Success counts scale with the assumed 33 % low-reading share. They are not validated against real visits or live
  provider data.
* Sprint 2 walks 10 candidates and Sprint 4 walks up to 30. This difference is part of the comparison, not a control.
* The traffic has the same event times, request counts and origin lists in B and C. Venue draws can diverge after the first
  policy-dependent random draw, as in the Sprint 2 model. The seeds are unchanged, so earlier values reproduce exactly.
* No adaptive credit allocation was added. The existing per-request cap and slot rule are not shown to be insufficient.
  The dispersed 1,000-MAU result (no gain) is recorded here, and no rule change is proposed.


## 3c. Query counts and cost per successful supported recommendation (summary)

### 3c.1 Database query counts (sandbox, mock provider)

The query work in the follow-up (`5c9d0cb`) changed how the database is read. It did not change which providers are
called. Both runs used the same inputs. "Before" is `761423d`, "after" is `5c9d0cb`. Counts are SQL statements per
request, measured in `BENCHMARK_RESULTS.md`.

| Path | Before | After | Change |
|---|---:|---:|---:|
| Quiet Nearby, empty cache, worst request (1 client, 20 requests) | 180 | 122 | -32 % |
| Quiet Nearby, empty cache, average (same run) | 150.2 | 103.5 | -31 % |
| Quiet Nearby, cache-only, average (mixed phase) | 16.0 | 11.0 | -31 % |
| Demand on a warmed venue, average (mixed phase) | 10.0 | 8.0 | -20 % |
| Cached destination crowd state, average (mixed phase) | 4.0 | 3.0 | -25 % |

Provider calls, verified alternatives and credits did not change. In the multi-worker harness, the empty-cache run of
20 requests at 1 client made 142 provider calls, spent 213 credits and found 10 verified alternatives, both before and
after. The 50 % target (90 statements) was not reached. In the worst request, 76 of the remaining 122 statements
belong to the 4 forecast and 4 live provider calls (single-process query analysis, `crowd_benchmark.py`). They are the
single-flight, budget, credit reservation, ledger and storage statements that keep credit accounting and concurrency
protection in place. The follow-up did not remove them.

The empty-cache run gives 21.3 credits per verified alternative (213 credits, 10 alternatives). This is a mock-provider
sample, not a projection, and it does not use the simulated "successful supported" definition below.

### 3c.2 Cost per successful supported recommendation (steady month, typical demand)

Values come from section 3b (`cost_projection_sprint4.json`, 3 seeds). Higher-demand rows are in section 3b.2. The
query work (`5c9d0cb`) changed no candidate rule, credit rule or provider call, so these figures are unchanged by it.
The outcome counters in section 3b were added in `9191e45`; the earlier values did not change.

| MAU | Geography | QN requests | Success %, B / C | Successful supported, B / C | Credits per success, B / C | Provider USD per success, B / C | Projected monthly BestTime USD, B / C |
|---:|---|---:|---:|---:|---:|---:|---:|
| 100 | Concentrated | 60 | 13.3 % / 43.3 % | 8 / 26 | 20.88 / 7.23 | 0.1888 / 0.0650 | 105.94 / 105.97 |
| 100 | Dispersed | 60 | 21.7 % / 16.7 % | 13 / 10 | 40.69 / 49.40 | 0.3662 / 0.4440 | 118.38 / 117.73 |
| 1,000 | Concentrated | 597 | 10.6 % / 57.3 % | 63 / 342 | 10.71 / 3.77 | 0.0963 / 0.0339 | 131.30 / 135.81 |
| 1,000 | Dispersed | 597 | 16.9 % / 16.6 % | 101 / 99 | 42.94 / 44.54 | 0.2576 / 0.2673 | 239.41 / 240.05 |
| 10,000 | Concentrated | 6,011 | 34.1 % / 63.1 % | 2,050 / 3,794 | 1.29 / 1.53 | 0.0077 / 0.0092 | 215.05 / 227.42 |
| 10,000 | Dispersed | 6,011 | 18.9 % / 24.6 % | 1,134 / 1,480 | 20.74 / 18.05 | 0.0910 / 0.0752 | 736.59 / 738.82 |
| 100,000 | Concentrated | 59,990 | 35.6 % / 74.5 % | 21,350 / 44,713 | 0.33 / 0.30 | 0.0020 / 0.0018 | 362.04 / 377.32 |
| 100,000 | Dispersed | 59,990 | 20.8 % / 44.5 % | 12,466 / 26,717 | 9.33 / 5.78 | 0.0093 / 0.0058 | 1,162.53 / 1,193.93 |

Reading the summary:

* Sprint 4 (C) finds more successful supported recommendations than Sprint 2 (B) in every typical row shown, except
  100 dispersed (13 against 10) and 1,000 dispersed (101 against 99, where the rates are about equal).
* Credits per success are lower under C in five of the eight typical rows. They are higher in 100 dispersed, 1,000
  dispersed and 10,000 concentrated. The 100-MAU rows have 60 requests, so their percentages are noisy.
* At 10,000 MAU, concentrated, typical, the projected monthly total rises by $12.37 (5.8 %) for 1.85 times as many
  successes (2,050 to 3,794). A higher BestTime cost does not show a worse design on its own.
* At 1,000 MAU, concentrated, higher demand, credits per success fall from 3.92 to 2.97 (section 3b.2).
* The USD figures are list-price estimates from simulated traffic. They are not provider invoices.
* Relative-activity assumptions drive the popularity of venues. They are not verified visitor headcounts.

## 4. Requests, savings and cache effectiveness

External API requests are provider calls (forecast and live). Savings are credits; a negative saving means the scenario spends more. Cache effectiveness is the share of requests that cost no provider credit in the month. Unique venues and distinct venue-hours are for C.

| MAU | Geography | Demand | A requests | B requests | C requests | C saved vs A | C saved vs A (%) | B saved vs A (%) | C saved vs B | C saved vs B (%) | B zero-credit share | C zero-credit share | C unique venues | C distinct venue-hours |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | Concentrated | Typical | 1,530 | 629 | 634 | 2,166 | 73.7 % | 73.8 % | -3 | -0.4 % | 0.446 | 0.468 | 326 | 754 |
| 100 | Concentrated | Higher | 4,110 | 1,279 | 1,522 | 6,333 | 77.6 % | 80.7 % | -256 | -16.3 % | 0.574 | 0.581 | 684 | 1,974 |
| 100 | Dispersed | Typical | 1,530 | 1,527 | 1,488 | 859 | 29.2 % | 26.8 % | 72 | 3.3 % | 0.009 | 0.013 | 1,011 | 822 |
| 100 | Dispersed | Higher | 4,110 | 3,994 | 4,014 | 2,525 | 30.9 % | 31.6 % | -50 | -0.9 % | 0.028 | 0.026 | 2,800 | 2,144 |
| 1,000 | Concentrated | Typical | 15,300 | 3,091 | 3,579 | 25,310 | 86.1 % | 87.8 % | -501 | -14.0 % | 0.689 | 0.693 | 1,270 | 6,126 |
| 1,000 | Concentrated | Higher | 41,100 | 6,137 | 7,237 | 73,468 | 90.0 % | 91.4 % | -1,126 | -16.1 % | 0.771 | 0.779 | 1,761 | 13,615 |
| 1,000 | Dispersed | Typical | 15,300 | 13,448 | 13,503 | 10,892 | 37.0 % | 37.4 % | -106 | -0.6 % | 0.069 | 0.070 | 9,349 | 8,249 |
| 1,000 | Dispersed | Higher | 41,100 | 32,380 | 32,712 | 37,677 | 46.2 % | 46.7 % | -420 | -1.0 % | 0.141 | 0.143 | 23,260 | 21,571 |
| 10,000 | Concentrated | Typical | 153,000 | 12,991 | 15,059 | 277,596 | 94.4 % | 95.1 % | -2,062 | -14.4 % | 0.859 | 0.864 | 1,995 | 37,885 |
| 10,000 | Concentrated | Higher | 411,000 | 21,248 | 21,177 | 792,826 | 97.2 % | 97.2 % | 71 | 0.3 % | 0.917 | 0.922 | 2,000 | 70,783 |
| 10,000 | Dispersed | Typical | 153,000 | 87,289 | 89,551 | 184,185 | 62.6 % | 63.4 % | -2,222 | -2.1 % | 0.254 | 0.259 | 57,466 | 81,748 |
| 10,000 | Dispersed | Higher | 411,000 | 183,990 | 193,376 | 589,524 | 72.2 % | 73.4 % | -9,249 | -4.3 % | 0.378 | 0.384 | 88,658 | 212,012 |
| 100,000 | Concentrated | Typical | 1,530,000 | 36,491 | 39,013 | 2,898,614 | 98.6 % | 98.7 % | -2,546 | -6.6 % | 0.959 | 0.962 | 2,000 | 183,532 |
| 100,000 | Concentrated | Higher | 4,110,000 | 45,798 | 47,179 | 8,110,353 | 99.4 % | 99.4 % | -1,386 | -2.9 % | 0.981 | 0.983 | 2,000 | 315,223 |
| 100,000 | Dispersed | Typical | 1,530,000 | 476,038 | 507,312 | 2,375,069 | 80.8 % | 81.9 % | -31,398 | -5.9 % | 0.524 | 0.534 | 99,866 | 767,872 |
| 100,000 | Dispersed | Higher | 4,110,000 | 904,490 | 986,824 | 7,075,352 | 86.7 % | 87.7 % | -82,760 | -8.3 % | 0.674 | 0.689 | 100,000 | 1,886,623 |

## 5. Provider expenditure and incremental hosting

Provider expenditure is the BestTime Pro Usage formula ($99 base plus marginal credit tiers). It is a projected monthly expense, before promotional credits. No credit is approved, so conditional costs after approved credits are **not applicable**: no startup credit and no BestTime coupon is assumed. Incremental hosting is the extra ledger storage of C over B. Its cost uses the EBS gp3 proxy price ($0.0912 per GB-month). Ledger rows are kept, so each month adds about the same storage again. Sprint 4 adds no paid service, so the increment has no compute or hosting line.

| MAU | Geography | Demand | A provider USD/month | B provider USD/month | C provider USD/month | C minus B provider USD | C minus B ledger growth (MB/month) | Incremental storage USD per month (added each month) |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 100 | Concentrated | Typical | 125.46 | 105.94 | 105.97 | +0.03 | 0.002 | 0.0000 |
| 100 | Concentrated | Higher | 172.44 | 113.14 | 115.44 | +2.30 | 0.090 | 0.0000 |
| 100 | Dispersed | Typical | 125.46 | 118.38 | 117.73 | -0.65 | -0.014 | -0.0000 |
| 100 | Dispersed | Higher | 172.44 | 149.26 | 149.72 | +0.46 | 0.007 | 0.0000 |
| 1,000 | Concentrated | Typical | 305.40 | 131.30 | 135.81 | +4.51 | 0.181 | 0.0000 |
| 1,000 | Concentrated | Higher | 618.60 | 162.05 | 172.19 | +10.14 | 0.407 | 0.0000 |
| 1,000 | Dispersed | Typical | 305.40 | 239.41 | 240.05 | +0.64 | 0.020 | 0.0000 |
| 1,000 | Dispersed | Higher | 618.60 | 390.02 | 392.54 | +2.52 | 0.123 | 0.0000 |
| 10,000 | Concentrated | Typical | 923.00 | 215.05 | 227.42 | +12.37 | 0.765 | 0.0001 |
| 10,000 | Concentrated | Higher | 1,445.00 | 268.47 | 268.04 | -0.43 | -0.026 | -0.0000 |
| 10,000 | Dispersed | Typical | 923.00 | 736.59 | 738.82 | +2.23 | 0.837 | 0.0001 |
| 10,000 | Dispersed | Higher | 1,445.00 | 846.23 | 855.48 | +9.25 | 3.473 | 0.0003 |
| 100,000 | Concentrated | Typical | 3,569.00 | 362.04 | 377.32 | +15.28 | 0.933 | 0.0001 |
| 100,000 | Concentrated | Higher | 8,789.00 | 418.57 | 426.88 | +8.31 | 0.511 | 0.0000 |
| 100,000 | Dispersed | Typical | 3,569.00 | 1,162.53 | 1,193.93 | +31.40 | 11.571 | 0.0011 |
| 100,000 | Dispersed | Higher | 8,789.00 | 1,630.89 | 1,713.65 | +82.76 | 30.464 | 0.0028 |

## 6. Sensitivity (1,000 MAU, typical demand, steady month)

One parameter changes at a time. Credits per month; blocked calls are provider calls refused by the monthly cap. C without early stop is the same rule with the early stop removed. A negative saving means C spends more than B. The row for the Sprint 2 app carousel changes only B: C already has no carousel calls, so its figure is the base C figure.

| Parameter | Value | Geography | B credits | C credits | C saved vs B (%) | C without early stop | B blocked calls | C blocked calls |
|---|---|---|---:|---:|---:|---:|---:|---:|
| venue_pool_scale | 0.5 | Concentrated | 2,974 | 3,610 | -21.4 | 3,941 | 0 | 0 |
| venue_pool_scale | 2.0 | Concentrated | 4,179 | 5,027 | -20.3 | 5,308 | 0 | 0 |
| lookups_per_user | 5 | Concentrated | 2,717 | 3,099 | -14.1 | 3,848 | 0 | 0 |
| lookups_per_user | 20 | Concentrated | 5,218 | 5,813 | -11.4 | 6,123 | 0 | 0 |
| quiet_nearby_per_user | 0.0 | Concentrated | 3,161 | 3,161 | +0.0 | 3,161 | 0 | 0 |
| quiet_nearby_per_user | 3.0 | Concentrated | 4,448 | 5,594 | -25.8 | 7,109 | 0 | 0 |
| provider_supported_share | 0.3 | Concentrated | 2,364 | 2,975 | -25.8 | 3,168 | 0 | 0 |
| provider_supported_share | 0.9 | Concentrated | 4,967 | 5,171 | -4.1 | 5,728 | 0 | 0 |
| live_data_share | 0.1 | Concentrated | 3,477 | 4,305 | -23.8 | 4,426 | 0 | 0 |
| live_data_share | 0.6 | Concentrated | 3,885 | 4,050 | -4.2 | 4,820 | 0 | 0 |
| live_low_share | 0.15 | Concentrated | 3,589 | 4,404 | -22.7 | 4,554 | 0 | 0 |
| live_low_share | 0.6 | Concentrated | 3,589 | 4,068 | -13.3 | 4,554 | 0 | 0 |
| negative_cache_days | 0 | Concentrated | 5,541 | 5,922 | -6.9 | 6,396 | 0 | 0 |
| negative_cache_days | 90 | Concentrated | 3,317 | 3,816 | -15.0 | 4,316 | 0 | 0 |
| typical_week_refresh_days | 7 | Concentrated | 3,768 | 4,274 | -13.4 | 4,732 | 0 | 0 |
| typical_week_refresh_days | 30 | Concentrated | 3,418 | 3,903 | -14.2 | 4,366 | 0 | 0 |
| provider_failure_share | 0.05 | Concentrated | 3,724 | 4,218 | -13.3 | 4,543 | 0 | 0 |
| candidates_locality | long_tail | Concentrated | 4,168 | 4,540 | -8.9 | 4,923 | 0 | 0 |
| sprint2_app_carousel_calls_per_hero | 3 | Concentrated | 4,638 | 4,090 | +11.8 | 4,554 | 0 | 0 |
| monthly_credit_cap | 1794 | Concentrated | 1,794 | 1,794 | +0.0 | 1,794 | 2,859 | 3,425 |
| monthly_credit_cap | 897 | Concentrated | 897 | 897 | +0.0 | 897 | 4,590 | 4,810 |
| venue_pool_scale | 0.5 | Dispersed | 16,572 | 16,655 | -0.5 | 16,972 | 0 | 0 |
| venue_pool_scale | 2.0 | Dispersed | 19,775 | 19,584 | +1.0 | 19,744 | 0 | 0 |
| lookups_per_user | 5 | Dispersed | 12,154 | 12,130 | +0.2 | 12,338 | 0 | 0 |
| lookups_per_user | 20 | Dispersed | 30,068 | 30,047 | +0.1 | 30,269 | 0 | 0 |
| quiet_nearby_per_user | 0.0 | Dispersed | 14,455 | 14,455 | +0.0 | 14,455 | 0 | 0 |
| quiet_nearby_per_user | 3.0 | Dispersed | 25,874 | 26,076 | -0.8 | 26,694 | 0 | 0 |
| provider_supported_share | 0.3 | Dispersed | 13,564 | 13,849 | -2.1 | 13,927 | 0 | 0 |
| provider_supported_share | 0.9 | Dispersed | 23,190 | 22,993 | +0.8 | 23,436 | 0 | 0 |
| live_data_share | 0.1 | Dispersed | 18,391 | 18,566 | -1.0 | 18,638 | 0 | 0 |
| live_data_share | 0.6 | Dispersed | 18,420 | 18,297 | +0.7 | 18,605 | 0 | 0 |
| live_low_share | 0.15 | Dispersed | 18,402 | 18,603 | -1.1 | 18,640 | 0 | 0 |
| live_low_share | 0.6 | Dispersed | 18,402 | 18,299 | +0.6 | 18,640 | 0 | 0 |
| negative_cache_days | 0 | Dispersed | 19,053 | 18,927 | +0.7 | 19,206 | 0 | 0 |
| negative_cache_days | 90 | Dispersed | 18,068 | 18,210 | -0.8 | 18,520 | 0 | 0 |
| typical_week_refresh_days | 7 | Dispersed | 18,482 | 18,588 | -0.6 | 18,722 | 0 | 0 |
| typical_week_refresh_days | 30 | Dispersed | 18,217 | 18,321 | -0.6 | 18,454 | 0 | 0 |
| provider_failure_share | 0.05 | Dispersed | 18,546 | 18,567 | -0.1 | 18,750 | 0 | 0 |
| candidates_locality | long_tail | Dispersed | 18,723 | 18,670 | +0.3 | 19,003 | 0 | 0 |
| sprint2_app_carousel_calls_per_hero | 3 | Dispersed | 28,997 | 18,508 | +36.2 | 18,640 | 0 | 0 |
| monthly_credit_cap | 9201 | Dispersed | 9,201 | 9,201 | +0.0 | 9,201 | 4,433 | 4,470 |
| monthly_credit_cap | 4600 | Dispersed | 4,600 | 4,600 | +0.0 | 4,600 | 6,686 | 6,712 |

## 7. Limits

* Simulated usage only. The model uses a fixed random candidate list per origin, not the PostGIS ordering. It does not
  model HTTP 429 responses or closed-hour skips for unknown weeks. The low-reading share (33 %) is an assumption.
* Typical-week levels are not simulated, so a low typical alternative does not count as an early stop.
* A is one month with no carried state. B and C are steady months after one replayed month.
* The sensitivity list maps the brief as follows: destination-detail requests are the lookups per user; unique venues,
  distinct venue-hours, cache-hit share and external requests are reported for every row; typical-week refresh is
  varied, but typical-week share is not varied separately.
* Provider expenditure is the list-price formula with no discount, rebate, coupon or credit.
* Projections for 100,000 MAU are not customer traffic. Sandbox benchmark limits are in `BENCHMARK_RESULTS.md`.
