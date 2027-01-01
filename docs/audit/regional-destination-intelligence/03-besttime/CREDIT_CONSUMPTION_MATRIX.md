# BestTime credit consumption matrix (Agent C)

All figures are credits. Prices are BestTime's published list prices on 2026-12-31 (SRC-2 in
`OFFICIAL_CAPABILITIES.md`); nothing was purchased or measured in this audit. Where the official pages disagree or
are silent, the value stays a symbol:

| Symbol | Meaning | Known values | Class |
|---|---|---|---|
| `c_ref` | New forecast by `venue_id` (typical-week refresh) | 1 (pricing page) or 2 (API reference credit table has no separate row; ROVA reserves 2) | conflict, REQUIRES AUTHORISED PROVIDER VALIDATION |
| `c_nolive` | Live call at an open venue that has no live data | 1 (docs) or 0 (ROVA's inference from balances, `SPRINT2_REPORT.md:69-81`) | conflict |
| `c_timeout` | Forecast whose response ROVA never received | 1 recorded once (`SPRINT2_REPORT.md:66`); not documented | DOCUMENTED (ROVA record) |
| `c_4xx` | 400, 401, 403, 429 responses | not documented; ROVA assumes 0 for 401/403/429 and books 400 as charged | UNKNOWN |
| `c_filter` | Venue Filter per returned venue | 0.1 (API reference: 1 per 10) or 1 (pricing page) | conflict |

Operation costs used below: new forecast by name and address 2 if it returns a venue (even a wrong one), 1 if not
forecastable; live 1; query 1 (docs L377-420; pricing page). DOCUMENTED.

## 1. ROVA operations

| ROVA operation | Provider call | Bucket (ROVA record) | Provider cost | ROVA reserves / books | Code |
|---|---|---|---|---|---|
| `forecast_new` | `POST /forecasts` name + address | forecast | 2 or 1 | reserve 2; books 1 when not ok and charged; full 2 when outcome unknown | `credits.py:55-73` |
| `forecast_refresh` | `POST /forecasts` venue_id | forecast (assumed) | `c_ref` | reserve 2 | `credits.py:57` |
| `live` | `POST /forecasts/live` | forecast | 1, or `c_nolive` | 1 always | `credits.py:58` |
| `query_week` | `GET /forecasts/week` | query | 1 (free within one day per docs; charged 1 per ROVA record) | 1; **never called** | `credits.py:59` |
| `key_status` | `GET /keys/{key}` | none | not documented; balance unchanged in ROVA's test | 0 | `client.py:545-559` |

## 2. ROVA user actions on `main`

"Cache" means the answer comes only from PostgreSQL and cannot reach BestTime.

| Action (Android or API) | Path | Cache only? | Worst case | Typical cases |
|---|---|---|---|---|
| Explore, map, search, lists, heatmap, `conditions` with `fetch=cache` or `bbox` | `router.py:138-208` (cache branch), `255-343` | yes | 0 | 0 |
| Quiet Nearby with `fetch=cache` (carousel pages, any omitted `fetch`) | `router.py:509-512` | yes | 0 | 0 |
| `typical-week` with `fetch=cache` | `router.py:246-251` | yes | 0 | 0 |
| Open a crowd sheet (`fetch=demand`, one destination) | `router.py:191-203` → `ensure_fresh` | no | **3** (new forecast 2 + live 1) | unmapped eligible: 3; not forecastable: 1; rejected or ambiguous: 2; mapped with live still valid: 0; mapped, cached week says closed now: 0; mapped otherwise: 1 (`c_nolive` if no live data); within an active cooldown: 0 |
| Open the typical week (`fetch=demand`) — **not called by Android today** | `router.py:234-245` | no | 2 | unmapped: 2 or 1 (no live); mapped with week younger than 14 days (7 if hot): 0; due: `c_ref` |
| Quiet Nearby for a chosen place (`fetch=demand`) | `router.py:470-509`; `service.py:1058-1079` | no | **12** per request (cap `service.py:70`) | origin as a crowd sheet (0-3) plus up to 3 alternatives at 0-3 each, only when no alternative is already verified; at most one paid run per origin per local hour |
| Proactive live job (disabled by default) | `tasks.py:126-140`; `service.py:1119-1155` | no | 1 per hot venue per run | 0 while `besttime_proactive_live_enabled=false` |
| Admin reconcile | `admin/router.py:871-886` | – | 0 (assumed) | 0 |
| Coverage script | `scripts/besttime_coverage.py:66-160` | no | `--max-forecast` cap | per venue as a crowd sheet |
| Any call while BestTime is disabled or keys are missing | `service.py:945-946` | yes | 0 | 0 |

Failures (`EXISTING_INTEGRATION_AUDIT.md`, section 6): connect failure 0; 5xx 0; 401/403/429 booked 0 (`c_4xx`
unknown); timeout booked at the full reservation; other 4xx booked as charged.

### Differences on the unmerged branches

| Branch | Effect on this matrix |
|---|---|
| #11 `fix/sprint4-5-validation-defects` | Anonymous `fetch=demand` becomes cache only (0). A call with an undetermined charge holds the venue: no further paid call for it until reconciled. User trigger limit 12 per day instead of 30 |
| #13 `backend/p0-connection-lifecycle` | Trigger limits hold across processes and restarts |
| #14 `backend/perf-batch2` | At most 8 calls in flight across all processes; shared circuit breaker. Costs per action unchanged |
| #15 `backend/perf-batch3` | No change to costs |

## 3. Budget arithmetic with ROVA's defaults

Defaults (`backend/app/core/config.py:129-136`): forecast bucket 50 a day and 100 a month; query bucket 50 and 100;
combined 200 a month; 30 billable triggers per user a day and 30 per IP an hour.

* First crowd-sheet views of unmapped venues per day before the forecast bucket stops: ⌊50 / 3⌋ = **16**.
  Per month: ⌊100 / 3⌋ = **33**. Calculation.
* Uncached Quiet Nearby requests per day at the cap: ⌊50 / 12⌋ = 4. Calculation.
* After either limit, every user gets cached data or `budget_limited` until the next UTC day or month
  (`credits.py:159-203`). STATICALLY VERIFIED.
* A database restored from the catalogue has an empty ledger, so the limits do not know what the account already
  spent this month (`.kiro/steering/rova-backend-rules.md:67-70`).

## 4. Cost model for a launch footprint (symbolic, not a forecast of usage)

Let `N` be the number of launch destinations that ROVA may ask about, `m` the share BestTime returns a venue for
(matched, ambiguous or rejected), `d` the share of extra duplicate records that each pay their own forecast
(BT-003), and `u` the share of unsupported records whose users ask again after each 30-day cooldown (BT-011).

| Cost item | Formula | Bound | Basis |
|---|---|---|---|
| One-time mapping | `N × (2m + 1(1 − m)) × (1 + d)` | ≤ `2N(1 + d)` | operation costs above |
| Repeat attempts on unsupported records | `N × u × (1 − m') × c_retry` per 30 days, with `c_retry` 1 or 2 and `m'` the matched share | ≤ `2N` per 30 days | BT-011 |
| Live, per matched venue per month | one call per local open hour in which at least one user opens it | ≤ `H_open × 30` (for 12 open hours: ≤ 360) | `service.py:498-538` (one reading per hour) |
| Typical-week refresh, per matched venue per month | 0 with today's Android; if the route were used: ⌈30 / 14⌉ × `c_ref` = 3 × `c_ref`, or ⌈30 / 7⌉ × `c_ref` = 5 × `c_ref` for hot venues | ≤ 10 | `config.py:115-117` |
| Quiet Nearby, per origin | ≤ 12 per local hour that someone asks | ≤ `12 × H_open × 30` | `service.py:70`, `1014-1024` |

Worked bound, `d = 0`: mapping 50 destinations costs at most 100 credits; 200 destinations at most 400. At the Pro
Usage first-tier rate of $0.009 a credit, 400 credits is $3.60 on top of the $99 monthly fee; at the Basic Usage
rate of $0.04 it is $16.00 within the $29 monthly minimum, but Basic Usage has no live data (SRC-2). Calculation from
list prices; no plan has been chosen.

Live calls dominate steady-state spend for popular venues: 50 matched venues each asked about in every one of 12 open
hours would need 50 × 12 × 30 = 18,000 live credits a month, which is $90 at $0.009 for the first 10,000 plus
$48 at $0.006 for the other 8,000, or $138 plus the $99 fee. Calculation, not a usage estimate. A Pro Venues tier
caps this case at a flat fee, with live included for the package venues: $96 a month for up to 50 distinct venues a
calendar month, $119 for 100, $149 for 500 (full ladder from $66 for 1 venue to $2,999 for 100,000 in
`OFFICIAL_CAPABILITIES.md` section 5.2 and `../08-costs/BESTTIME_COST_MODEL.md` section 2; DOCUMENTED, corrected in
correction round 1, J-32). Whether a venue that BestTime cannot forecast still uses one of the tier's slots is not
documented (REQUIRES AUTHORISED PROVIDER VALIDATION).

## 5. Endpoints ROVA does not use, and why the brief's warnings matter

| Endpoint | Cost | Risk |
|---|---|---|
| Venue Filter (`GET /venues/filter`) | `c_filter` per returned venue; `limit` defaults to 5,000 (docs L2199-2200) | One call without `limit` could cost 500 or 5,000 credits. Any future use needs an explicit small `limit` and a ledger reservation sized to it |
| Venue Search | 5 per 20 venues plus 2 per auto-forecast venue (pricing: 20 venues ≈ 45 credits) | Forecasts every found venue whether ROVA wants it or not |
| Venues Update with `update=true` | 2 per listed venue | Bulk re-forecast of every venue in the account |
| Query endpoints (`/forecasts/week`, `/now`, …) | 1 query credit | Could replace `forecast_refresh` for reading a stored week, using the separate query balance; a behaviour change, already flagged in `SPRINT2_REPORT.md:108-111` |

Forecasts and live readings do not cost the same, and endpoints do not all consume credits equally. The matrix above
keeps them separate on purpose.
