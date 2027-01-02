# Refresh strategy comparison (Agent H)

Modelling scenarios only. No provider request was made. Definitions, formulas and prices:
`BESTTIME_COST_MODEL.md`. All numbers below are ESTIMATED with its default assumptions; change them in
`calculator/index.html`.

## 1. Strategies as modelled

| | Definition | State on `main` |
|---|---|---|
| A | Every crowd-sheet open and Quiet Nearby lookup calls the provider. Mapping is remembered; no reading is reused; unsupported venues are asked again | Not how `main` works |
| B | One shared observation per destination and clock hour; negative cache; typical week refreshed on demand when older than 14 days | **This is `main`**, except that Android never triggers the week refresh (BT-002) |
| C | Every mapped destination: week refreshed every 14 days, live polled every open hour (once a day where no live data exists), users only read the cache | Not built |
| D | B, plus hourly polling in the 8 busiest hours and weekly week refresh for "hot" venues (≥ 50 lookups in 7 days) | Code exists, disabled (`BE/core/config.py:143`, `BE/workers/tasks.py:126-140`) |
| E | D, with a validated first-party signal skipping 20 % of live calls (HYPOTHESIS) | Not possible: no first-party signal is stored or validated (CI-01, `../05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md`) |
| F | Scheduled week refresh for all mapped destinations; live only for venues shown to have live data, on 30 % of lookups (HYPOTHESIS: explicit "check now"); one live probe per month elsewhere | Not built; parts exist |

## 2. Cost, footprint A (54 destinations), typical use

### 100 DAU

| Strategy | Requests/day | Credits/day | Credits/month | Pro Usage USD | Cheapest plan, USD | ₹/month ex GST | ₹/DAU/month | ₹/destination/month |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| A | 675 | 683 | 20,493 | 252 | Venues 100, 119 | 11,143 | 111 | 206 |
| B | 75 | 79 | 2,362 | 120 | Venues 100, 119 | 11,143 | 111 | 206 |
| C | 142 | 148 | 4,426 | 139 | Venues 100, 119 | 11,143 | 111 | 206 |
| D | 84 | 89 | 2,664 | 123 | Venues 100, 119 | 11,143 | 111 | 206 |
| E | 68 | 73 | 2,174 | 119 | Pro Usage, 119 | 11,103 | 111 | 206 |
| F | 28 | 31 | 921 | 107 | Pro Usage, 107 | 10,047 | 100 | 186 |

### 1,000 DAU and 10,000 DAU (credits per month / Pro Usage USD)

| Strategy | 1,000 DAU | 10,000 DAU | Sensitivity to adoption |
|---|---|---|---|
| A | 204,930 / 834 | 2,049,300 / 2,678 | Linear in DAU |
| B | 4,317 / 138 | 4,425 / 139 | Saturates near 4,400 credits |
| C | 4,426 / 139 | 4,426 / 139 | None |
| D | 4,523 / 140 | 4,567 / 140 | Saturates |
| E | 3,679 / 132 | 3,714 / 132 | Saturates; skip share is assumed |
| F | 2,877 / 125 | 3,755 / 133 | Slower to saturate (selective live) |

On Pro Venues, every strategy that uses only the curated footprint costs the same flat fee: $119 (₹11,143 ex GST,
₹13,149 incl) with the 100-venue tier. At 10,000 DAU the cost per DAU is then ₹1.1 a month.

Strategy A at 10,000 DAU typical use averages about 280 requests a minute at the assumed peak, close to BestTime's
limit of 300; heavy, festival and viral use exceed it (up to about 1,460 a minute). DOCUMENTED limit, ESTIMATED load.

## 3. Sensitivity to geographic concentration

At 54 destinations, moving `α` from 0.5 (dispersed) to 1.3 (concentrated) changes B by about 10 %. At 500
destinations and 1,000 DAU it changes B from 27,401 to 13,188 credits. Concentration mainly saves money when the
footprint is large relative to demand. Under Pro Venues the tier depends on the number of venues, not on concentration.
`DESTINATION_SCENARIOS.csv`.

## 4. Risk, complexity, experience

| Strategy | Stale-data risk | Provider-failure risk | Engineering | Experience |
|---|---|---|---|---|
| A | Lowest age, but rate limits and budget stop it first | Highest: every screen depends on the provider; 40 s timeout against Android's 30 s (FINDING-4003) | None to build; unaffordable | Slow: each open waits on a provider call |
| B | Live ≤ 1 hour. Typical week goes stale at 35 days and is deleted at 60 while nothing refreshes it | Degrades to cache; failed calls back off 30 min | Exists on `main` | First viewer of an hour waits; others are instant |
| C | Lowest for all venues | An outage stops refreshes but cache serves until expiry | New scheduled job with per-venue unique keys; live polling ignores demand | Instant everywhere; data for places nobody asks |
| D | Like B, hot venues pre-warmed | Like B | Small: enable the existing proactive plan, add week refresh for hot venues. Keep it off until demand data exists | Fewer waits at popular places |
| E | Stale or wrong skips if the signal is biased; needs refresh-skip miss rate (gate G6) | Like D, plus a dependency on user consent and volume | High: aggregate store, validation study, privacy approval | No visible gain |
| F | Week ≤ 14 days always; live only where requested | Lowest: most screens read the typical week | Medium: a week-refresh job in the existing PostgreSQL queue and a "check live now" trigger | Honest "usually quiet at this hour" immediately; live on request. Product wording decision needed |

Stale-while-revalidate (showing an expired live reading while fetching a new one) is not used by any strategy. BestTime
states live must be refreshed every clock hour, and its caching rights are unanswered
(`../03-besttime/CACHING_AND_USAGE_RIGHTS.md`). The permitted form of the idea is already there: show the typical week
while a live call runs.

## 5. Recommendation

1. Launch on **B with F's scheduled week refresh** (BT-002 fixed). It keeps the typical week alive, which is the main
   launch signal (`../05-crowd-intelligence/COLD_START_STRATEGY.md`), and it costs little: about 140 credits a month for
   32 mapped venues at `c_ref = 2`.
2. Choose the plan after the controlled validation measures `m` and `λ`. If live data turns out rare (`λ` near 0),
   forecast-only on Basic Usage ($29) is enough. If live matters, Pro Venues sized to the curated footprint gives a flat,
   predictable bill; confirm slot counting first.
3. Do not enable D until request metrics show which venues are hot. Do not plan E. Do not adopt A.
4. The "selective live" part of F changes what users see. It is a product decision. Under Pro Venues it saves no money,
   so it is only worth doing on usage pricing.
