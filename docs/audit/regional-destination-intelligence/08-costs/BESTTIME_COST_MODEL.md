# BestTime cost model for the regional launch (Agent H)

Audit date 2026-12-31 (sandbox clock). Base `main` at `63bcb0e`. No BestTime API endpoint was called, no credit was
used, nothing was bought. Public web pages were read; the pricing page is not an API call. Evidence classes follow
section 24 of the task brief.

Companion files: `REFRESH_STRATEGY_COMPARISON.md`, `PAID_REQUEST_OPTIMISATION.md`, `BUDGET_PROTECTION_AUDIT.md`,
`INFRASTRUCTURE_COST_ESTIMATE.md`, `BESTTIME_COST_MODEL.csv` (parameters, prices, budgets, sensitivities),
`DAU_SCENARIOS.csv`, `DESTINATION_SCENARIOS.csv`, `calculator/`.

Path prefix `BE/` = `backend/app/`, `BT/` = `backend/app/domains/crowds/besttime/`.

## 1. Bottom line

| Id | Conclusion | Class |
|---|---|---|
| COST-02 | With the shared hourly cache ROVA already has, paid calls are limited by the number of destinations and open hours, not by the number of users. For the 54-destination footprint, typical use costs about **2,400, 4,300 and 4,400 credits a month at 100, 1,000 and 10,000 DAU**. This assumes BestTime allows one fetched observation to be shown to many users: the cache is STATICALLY VERIFIED, but the permission is neither granted nor refused in BestTime's public terms (HYPOTHESIS, REQUIRES AUTHORISED PROVIDER VALIDATION; `../03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 3). If one retrieval per user view were required, strategy A (COST-11) applies instead | ESTIMATED (formula checked by SIMULATION); permission REQUIRES AUTHORISED PROVIDER VALIDATION |
| COST-01 | BestTime's "Pro Venues" plan is a ladder, not a single 50-venue package: $96 (50 venues), $119 (100), $149 (500), $249 (1,000) a month, live included. For a curated footprint the provider bill is then a flat fee at every DAU | DOCUMENTED (pricing page source); slot-counting rules REQUIRE AUTHORISED PROVIDER VALIDATION |
| COST-04 | A live-capable plan has a floor of about $96 to $119 a month (₹8,989 to ₹11,143 before tax). No published plan with live data fits ₹5,000 or less a month | ESTIMATED from DOCUMENTED list prices |
| COST-03 | ROVA's current ledger caps (100 forecast-bucket credits a month, 200 total) are below the need of even 10 DAU | STATICALLY VERIFIED (caps) + ESTIMATED (need) |
| COST-11 | Calling the provider on every interaction (strategy A) costs 20,000, 205,000 and 2,049,000 credits a month at 100, 1,000 and 10,000 DAU ($252, $834, $2,678 on Pro Usage) | ESTIMATED |

COST-05 to COST-10 are in `BUDGET_PROTECTION_AUDIT.md`.

None of these is a measurement of real use. Demand, coverage and live availability are assumptions; no Maharashtra or
Bengaluru venue has been tested (BT-001, `../03-besttime/EXISTING_INTEGRATION_AUDIT.md`).

## 2. Prices

BestTime list prices, USD before tax, read 2026-12-31.

| Plan | Price | Live | Allowance |
|---|---|---|---|
| Basic Usage | $29 a month minimum, $0.04 per credit | no | pay per credit |
| Pro Usage | $99 a month plus $0.009 per credit (first 10K), $0.006 (10K to 100K), $0.001 (over 100K) | 1 credit per call | CDN-cached responses free (availability per endpoint not documented) |
| Pro Venues | $66 (1 venue), $96 (50), $119 (100), $149 (500), $249 (1,000), $399 (5,000), $999 (20,000), $2,999 (100,000) | included for package venues | unlimited forecast and query calls for that many distinct venues per calendar month (UTC) |
| Enterprise | from $2K+ a month | – | – |

The venue ladder above 50 is in the page's venue selector (`data-price`, `data-venues` attributes), not in the visible
text. A snapshot of the page source is in `.agents/tasks/rova-regional-destination-audit/agent-h/pricing_2026-12-31.html`
(git-ignored). This corrected `../03-besttime/CREDIT_CONSUMPTION_MATRIX.md` section 4 and
`../03-besttime/OFFICIAL_CAPABILITIES.md` section 5.2, which described Pro Venues as a 50-venue package; both were
aligned with this ladder in correction round 1 (J-32). Not documented:
whether a failed, rejected or ambiguous forecast uses a venue slot, what happens at the slot limit, and whether a plan
change mid-month is pro-rated.

Unit costs (from `../03-besttime/CREDIT_CONSUMPTION_MATRIX.md`): new forecast 2 (1 if not forecastable), live 1,
query 1, refresh by venue id 1 (pricing page) or 2 (API table; ROVA reserves 2). The model uses 2.

Which balance each plan draws from, and whether the free test credits keep live data, are UNAVAILABLE.

## 3. Money conventions

| Item | Value | Class |
|---|---|---|
| Exchange rate | ₹93.64 per USD: FBIL reference rate ₹93.6424 for 2026-12-29 as reported (source X1). Not fetched from FBIL directly | DOCUMENTED (secondary) |
| Bank or card forex markup | unknown, `fxMarkup = 0` in the calculator | UNAVAILABLE |
| GST | 18 % may apply to an imported digital service, charged by the supplier or paid by ROVA under reverse charge if registered (sources X3, X4). Whether BestTime charges it is unknown. Both values are shown | REQUIRES CONFIRMATION by an accountant |
| Subscription fee | the plan's monthly price | |
| Included credits | Pro Venues: unlimited for package venues. Usage plans: none, pay per credit | |
| Additional usage | Pro Usage per-credit tiers; Basic above the $29 minimum | |
| Hosting and storage | separate, `INFRASTRUCTURE_COST_ESTIMATE.md`. External API budgets below exclude them | |

## 4. Model

Steady month, destination `i` of `N`, popularity `p_i` (Zipf, exponent `α`):

```
L_i  = DAU × s × (v + q × (1 + κ)) × p_i            lookups per day
live(mapped, has live)   = H × (1 − exp(−L_i / H))   one paid call per venue per open hour with demand
live(mapped, no live)    ≈ L_i / (1 + L_i)           24 h pause after misses
week refresh             = P(asked in last R days) / R × c_ref
unsupported retry        = 1 / (30 + 1 / L_i)         30-day cooldown, then on demand
credits per month        = 30 × Σ_i [ m × (λ·live + (1−λ)·nolive) × c_live + m × refresh + (1−m) × retry ] × (1 + f)
```

| Symbol | Default | Meaning | Class |
|---|---:|---|---|
| `s`, `v`, `q`, `κ` | 1.5, 2, 1, 1.5 | sessions per DAU, crowd-sheet opens and Quiet Nearby demand loads per session, extra alternative lookups per run | ASSUMPTION |
| `α` | 1.0 | popularity skew | HYPOTHESIS |
| `H` | 12 | hours a day with demand | ASSUMPTION |
| `m`, `λ` | 0.6, 0.3 | share of destinations BestTime can serve; share of those with live data (the repository model's values; the only India live result is 0 of 2) | ASSUMPTION |
| `f` | 0.02 | calls charged but useless | ASSUMPTION |
| `R`, `c_ref` | 14, 2 | refresh interval (`BE/core/config.py:115`), refresh cost | STATICALLY VERIFIED / conflict |

Upper bound, independent of DAU, when every destination is asked every open hour:

```
credits per month ≤ 30 × N × m × (λ·H + (1 − λ)) + N × m × c_ref × 30/14 + N × (1 − m)
```

For `N = 54`: about 4,400 with `m = 0.6, λ = 0.3`; about 19,600 even with `m = λ = 1` (Calculation). The even spread
of demand across `H` hours gives the highest call count for a given total, so peaks during the day only lower it.

Checks: a Monte Carlo replay of the hourly cache gives the same live-call counts as the formula within 0.3 % for
54 and 500 destinations at 10 to 10,000 DAU (SIMULATED, synthetic demand; `agent-h/mc_check.js`, `mc_check.txt`).
The repository's own simulation reaches the same shape with different pools (2,000 and 100,000 venues):
`docs/backend/INFRASTRUCTURE_COST_POLICY.md` § 14.1 and `docs/backend/crowd-intelligence/COST_RESULTS_SPRINT4.md`.

The model describes strategy B, the design on `main`, plus the typical-week refresh that `main` supports but today's
Android never triggers (BT-002).

## 5. Results: 100, 1,000 and 10,000 DAU

Footprint A (54 destinations, `../02-geography/LAUNCH_SCENARIOS.md`), typical use, strategy B.

| DAU | Lookups/day | Provider calls/day | Credits/month | Pro Usage USD | Pro Venues 100 USD | Cheapest, ₹ ex GST / incl GST | ₹ per DAU per month (ex GST) |
|---:|---:|---:|---:|---:|---:|---|---:|
| 100 | 675 | 75 | 2,362 | 120 | 119 | 11,143 / 13,149 | 111 |
| 1,000 | 6,750 | 139 | 4,317 | 138 | 119 | 11,143 / 13,149 | 11 |
| 10,000 | 67,500 | 142 | 4,425 | 139 | 119 | 11,143 / 13,149 | 1.1 |

Pro Venues 100 is used because 54 destinations exceed the 50-venue tier if failed forecasts use slots. If only mapped
venues count (about 32), the 50 tier applies: $96 (₹8,989 ex GST, ₹10,608 incl).

Footprint B (113 destinations), typical use: 3,333 / 7,971 / 9,256 credits; cheapest $129 (Pro Usage) / $149 / $149.

Usage patterns at footprint A, strategy B: light, heavy, weekend (×1.5 DAU), festival (×3 DAU, more use) and viral
(×10 DAU) all stay near 4,400 credits a month at 10,000 DAU, because the footprint is already saturated. All rows are
in `DAU_SCENARIOS.csv`. A viral or first day with an empty cache adds one mapping per destination: about 234 credits in
the first day, against a daily cap of 50.

Sensitivity to destinations (1,000 DAU, typical, `α = 1`; `DESTINATION_SCENARIOS.csv`):

| Destinations | 25 | 50 | 100 | 250 | 500 | 1,000 |
|---|---:|---:|---:|---:|---:|---:|
| Credits/month, B | 2,046 | 4,020 | 7,271 | 13,342 | 19,281 | 26,769 |
| Cheapest USD/month | 96 | 96 | 119 | 149 | 149 | 249 |
| Credits/month, F | 1,649 | 2,744 | 3,977 | 5,730 | 7,358 | 9,716 |
| Cheapest USD/month, F | 96 | 96 | 119 | 149 | 149 | 186 |

Geographic concentration barely matters at 54 destinations (4,417 / 4,317 / 3,997 credits at `α` 0.5 / 1.0 / 1.3).
It matters for large footprints: at 500 destinations, 27,401 against 13,188 credits.

Coverage sensitivity (footprint A, strategy B, credits/month):

| Change | 100 DAU | 1,000 DAU | 10,000 DAU |
|---|---:|---:|---:|
| Base | 2,362 | 4,317 | 4,425 |
| `m` 0.3 / 0.9 | 1,208 / 3,516 | 2,185 / 6,448 | 2,240 / 6,611 |
| `λ` 0 / 0.6 | 1,005 / 3,718 | 1,137 / 7,497 | 1,153 / 7,697 |
| `c_ref` 1 | 2,291 | 4,246 | 4,354 |
| 16 demand hours | 2,563 | 5,333 | 5,615 |

A negative cache of 1 day instead of 30 raises B to 2,891, 4,931 and 5,050 credits
(`BESTTIME_COST_MODEL.csv`, section `sensitivity`), so the 30-day cooldown matters.

Cost per destination per month at footprint A with Pro Venues 100: $2.20 (₹206 ex GST). Calculation.

## 6. Monthly external API budgets

Budgets cover BestTime only, not hosting. No budget is assumed to match a subscription.

| Budget | USD ex GST / with 18 % GST | What a published plan allows | Feasible |
|---|---|---|---|
| ₹0 | 0 / 0 | Only BestTime's free test credits (quantity and expiry not published). ROVA's record: 9,929 forecast and 9,999 query credits on 2026-12-26; keys rotated since and unverified (`docs/backend/besttime/README.md:54-69`) | Forecast-only pilot on footprint A needs about 200 credits a month plus about 90 once, if those credits still exist and the founder approves their use. Live on free credits is possible only while they last and while the account keeps live |
| ₹1,000 | 10.68 / 9.05 | None | No paid plan. Same as ₹0 |
| ₹2,500 | 26.70 / 22.62 | None: below the $29 Basic minimum | No paid plan. Same as ₹0 |
| ₹5,000 | 53.40 / 45.25 | Basic only: up to 1,334 / 1,131 credits, **no live** | Forecast-only for up to about 440 / 370 destinations refreshed every 14 days. No live data |
| ₹10,000 | 106.79 / 90.50 | Ex GST: Pro Venues 50 ($96) or Pro Usage (about 865 credits above the fee). With GST: no live plan; Basic up to 2,262 credits | Live only if GST does not apply and the footprint is 50 venues or fewer (₹8,989) |
| ₹25,000 | 266.98 / 226.25 | Ex GST: Pro Venues up to 1,000 venues, or about 23,000 Pro Usage credits. With GST: Pro Venues up to 500, or about 16,200 credits | Footprint A or B with live at any DAU on Pro Venues, with margin |

Prices change on 30 days' notice (BestTime terms § 4). A budget that just fits today can stop fitting with the
exchange rate: at ₹10,000 the Pro Venues 50 margin ex GST is ₹1,011.

Unpriced options for the ₹0 to ₹5,000 rows (added in correction round 1, J-22). The pricing page says "Working on a
student project? Are you a non-profit? Contact us" and "Get free credits / a discount by posting a backlink to
BestTime.app on your website" (pricing page, read 2026-12-31; snapshot
`.agents/tasks/rova-regional-destination-audit/agent-h/pricing_2026-12-31.html`). DOCUMENTED that both routes exist.
The page gives no amount, eligibility rule, duration or effect on live access for either, so neither changes any row
above: whether ROVA qualifies, and what it would receive, REQUIRES AUTHORISED PROVIDER VALIDATION in writing. Asking is
a founder decision, and a backlink would be a public statement on ROVA's website. The same page's 20 % referral revenue
share is income for referrals, not a discount, and is not modelled.

## 7. Cost calculator

`calculator/index.html` opens in any browser, offline. Change demand, coverage, prices' conversion (exchange rate,
markup, GST), footprint, DAU and pattern, and read credits, plan and ₹ for all six strategies.

`node calculator/generate.js [overrides.json]` rewrites the three CSVs. Both use `calculator/cost_model.js`, so there
is one set of formulas. Example override: `{"mappedShare": 0.8, "liveShare": 0.1, "gstRate": 0}`.

Replace the assumptions with measurements in this order: `m` and `λ` (controlled validation,
`../03-besttime/CONTROLLED_VALIDATION_PLAN.md`), then `s`, `v`, `q` (request metrics), then `c_ref` and slot counting
(written answer from BestTime).

## 8. Limits

* No real usage, coverage or billing data. Every result is ESTIMATED or SIMULATED.
* The model has no monthly seasonality, assumes each destination maps to at most one venue (set `duplicateShare` for
  duplicates, BT-003), and counts Quiet Nearby alternatives as ordinary lookups on the same popularity curve.
* It does not count lookups on destinations outside the footprint. If the full catalogue is loaded, `main` can pay for
  any active destination (`BUDGET_PROTECTION_AUDIT.md`, COST-05), and these figures no longer apply.
* Pro Venues slot semantics are undocumented.

## 9. External sources

Accessed 2026-12-31.

| Id | Title | Publisher | URL | Claim used | Limitations |
|---|---|---|---|---|---|
| P1 | Foot Traffic API Pricing · BestTime | BestTime | https://besttime.app/subscription/pricing | Plans, per-credit tiers, venue ladder, operation costs, free test, live per plan | Marketing page; ladder read from HTML attributes; conflicts with the API reference on some operation costs |
| P2 | BestTime.app API Reference and Terms of Service | BestTime | https://documentation.besttime.app/ , https://besttime.app/terms | Operation costs, rate limit 300/min, price-change notice | Via `../03-besttime/OFFICIAL_CAPABILITIES.md` (SRC-1, SRC-3) |
| X1 | India Macro-Finance Tracker, 30 December 2026 | Buttondown (independent newsletter) | https://buttondown.com/indiamacrofinance/archive/rupee-weakened-009-to-u20b9-9357-per-us-dollar/ | FBIL reference rate ₹93.6424 on 2026-12-29 | Secondary, AI-written from a stored series; not checked against FBIL |
| X2 | Rupee ends 2026 down 4% | Inshorts | https://inshorts.com/en/news/rupee-ends-2026-down-4--after-record-lows--rbi-steps-1798727658942 | Year-end close ₹93.46, cross-check | News summary |
| X3 | OIDAR services in GST (flyer) | CBIC | https://cbic-gst.gov.in/hindi/pdf/e-version-gst-fliers/OIDAR_online%20version_online%20version_20_July_2017.pdf | Services from abroad to registered entities are taxed under reverse charge | Read only as a search excerpt (PDF unreadable here); 2017 |
| X4 | OIDAR Services GST Registration 2026 | Legal Suvidha (advisory firm) | https://legalsuvidha.com/blog/filing-for-registration-by-provider-of-oidar-services | Foreign supplier pays 18 % IGST on supplies to unregistered recipients | Secondary; search excerpt; whether BestTime is OIDAR is not decided |

Content from these pages is paraphrased.
