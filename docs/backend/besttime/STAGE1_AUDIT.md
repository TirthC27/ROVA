# Sprint 2, Stage 1: BestTime audit

Date: 2026-12-25. Branch: `backend/sprint2-besttime` (from `main` 230372d, the PR #4 merge).
Scope: audit only. No code changed, no BestTime request made, **0 credits consumed**.

Sources: the repository at 230372d; https://documentation.besttime.app/ (fetched 2026-12-25, 209,883 bytes);
https://besttime.app/subscription/pricing (fetched 2026-12-25); https://besttime.app/terms (fetched 2026-12-25,
"Last updated September 17th, 2025"). Everything marked **unverified** needs a real request or the account
dashboard.

---

## 1. Account entitlements and credit balance

| Item | Finding |
|---|---|
| Credentials in this sandbox | **None.** No `ROVA_BESTTIME_*` (or any BestTime) environment variable, no `.env` file. Nothing can be verified against the account yet |
| Balance via the API | **No documented endpoint returns the credit balance or usage.** The only account endpoint is `GET /api/v1/keys/{api_key_private}` (returns `active`, `valid`, the paired public key). Its credit cost is not in the credit table (unverified). Balance and plan must be read on the BestTime dashboard, or derived from ROVA's own accounting |
| Credit buckets | The docs describe **one credit pool per account** ("All key sets use credits from the same account"). The offer to ROVA describes **two buckets** (10,000 forecast + 10,000 query). Which one applies, and which bucket live and venue calls draw from, is **unverified** |
| Plan on the account | Unknown. The pricing page says live data is **not included in Basic Usage** ("Upgrade to Pro"). Live access on ROVA's account is therefore unverified |
| 50 % coupon | Not redeemed. Applicability (base fee only, or usage too) unverified |

## 2. Documented API (relevant subset)

Base URL `https://besttime.app/api/v1`. Keys are passed as query parameters (`api_key_private`, `api_key_public`).
Private key: create forecasts, live data, list/update venues. Public key: read-only queries of forecasts created with
the same key set.

| Operation ROVA needs | Endpoint | Key | Credits (docs) | Credits (pricing page) |
|---|---|---|---|---|
| Initial forecast by name + address (also the matching step) | `POST /forecasts?venue_name=&venue_address=` | private | 2 success, 1 unsuccessful | 2 |
| Refresh an existing venue | `POST /forecasts?venue_id=` | private | 2 / 1 | **1** ("Forecast by venue ID") |
| Typical week from an existing forecast | `GET /forecasts/week` (same schema as the forecast) or `/forecasts/week/raw2` | public | 1 (free within one day of a new forecast) | 1 |
| Live | `POST /forecasts/live?venue_id=` | private | 1 | 1 (Pro and Venues plans only) |
| Previously registered venues | `GET /venues` (all), `GET /venues/{venue_id}` | private / public | query credit | — |
| Stale venue list | `GET /venues/update?weeks=&update=false` | private | 1 per 10 venues | — |
| Not to use | Venue Search (auto-forecasts every hit: up to 41–45 credits per call), Venue Filter (per-venue credits) | | | |

Discrepancies to resolve with real requests: refresh-by-ID cost (1 vs 2), Venue Filter cost (1 per 10 venues in the
docs vs 1 per venue on the pricing page), search cost (1 vs 5 per 20), and the venue longitude field
(`venue_lon` in examples, `venue_lng` in the attribute list).

**Failed requests:** unsuccessful forecasts are charged (1 credit) except server errors. A wrong-venue match is a
*successful* forecast and costs 2 credits, so match validation happens after the charge. There is no cheaper
"look up without forecasting" endpoint.

**Response contents:** `venue_info` (id, name, address, address list, timezone, lat/lon, `venue_type`,
`venue_types`, dwell min/max/avg, rating, reviews, opening hours `venue_open_close_v2`, also in error payloads);
`analysis[0..6]` (Monday = 0) with `day_raw` (24 values, index 0 = 06:00, index 23 = 05:00 next day), `hour_analysis`
(intensity −2..2, 999 = closed), `busy_hours`, `quiet_hours`, `peak_hours`, `surge_hours`, day rank/mean/max;
`epoch_analysis`. Live: `venue_live_busyness` (may exceed 100), `venue_live_busyness_available`,
`venue_forecasted_busyness`, delta, `hour_start`/`hour_end`, local time.

**Rate limits:** 300 requests/min default; Venue Search 30/min and 300/h; Venue Filter 30/min; HTTP 429 above.
**Errors:** 400, 401, 404, 405, 429, 500, 503; body `status: "Error"`.

**Freshness:** forecasts are a "typical week based on recent history"; BestTime recommends refreshing every 2–4
weeks. Live data covers the current clock hour and "must be refreshed every clock hour". Live is "available for
select high-traffic venues" only.

**Coverage:** "a public business with at least 100 visitors per week". The venue type list has MUSEUM, HISTORICAL,
PARK, NATIONAL_PARK, NATURE_RESERVE, SCENIC_POINT, HIKING, MONUMENT, PALACE, TOURIST_DESTINATION; **it has no
beach type**. Expect low coverage for beaches, peaks, caves, waterfalls, viewpoints and islands (most of ROVA's OSM
categories). This is an expectation to measure in Stage 6, not a finding.

## 3. Pricing (fetched 2026-12-25)

| Plan | Price | Notes |
|---|---|---|
| Free start | "Start and test all features for free (no credit card needed)" | Amount not stated |
| Basic Usage | $29/month minimum, $0.04 per credit | **Live not included** |
| Pro Usage | $99/month + $0.009/credit (first 10K), $0.006 (10K–100K), $0.001 (over 100K) | Matches the brief. Live 1 credit/call. CDN cache hits consume no credits |
| Pro Venues | $96/month for 50 distinct venues per calendar month (UTC) | Unlimited forecasts, queries and live for those venues; Filter 100,000 results, Search 50/month |
| Enterprise | from $2K/month | Custom terms |
| Student / non-profit | "Contact us" | Eligibility unverified; free credits for a backlink |

## 4. Terms, retention and attribution

* Permitted: using API data in a commercial app "where the data is presented to end-users as part of a functional
  user interface".
* Prohibited without written permission: redistributing, reselling, sublicensing or offering the raw or analysed
  data as a standalone product or on a data marketplace; reproducing or exploiting the Service.
* **Not addressed:** caching or retention periods, storage after cancellation, attribution requirements,
  machine-learning use. The docs themselves recommend storing the `venue_id` and reusing a forecast between
  refreshes.
* Consequence for ROVA: caching forecast and live responses to serve them in the app fits the documented usage
  model. Archival beyond the serving need, ML training, OpenData or any bulk/public export are **not permitted**
  until BestTime confirms in writing. Proposed written question to support@besttime.app: permitted cache duration
  for forecast and live data, retention after cancellation, required attribution text, ML use.

## 5. Historical data

The documented API has **no dated historical observations and no export**. It offers typical-week forecasts from
recent weeks and current-hour live data only. One or two years of history is not available through the documented
API; only an Enterprise/custom inquiry could say otherwise. Nothing will be built or bought for it this sprint.

## 6. Existing ROVA implementation (reuse map)

| Area | What exists | Use in Sprint 2 |
|---|---|---|
| BestTime code | **None.** `BestTime` in `crowds/schemas.py` and `contracts/openapi.yaml` is the Plus "best time to visit" window of ROVA's own prediction model, unrelated to the provider. Name collision to keep in mind | New adapter |
| Provider adapter pattern | No shared abstraction. Each provider is a module with its own `httpx.AsyncClient` (`auth/google.py` 5 s, `billing/google_play.py` 15 s, `discovery/ingestion.py`) | One `besttime` client module following the same style; no new framework |
| Crowd contract | `CrowdCondition.status` = observed / estimated / predicted / unavailable; `basis` enum; `unavailable` never means quiet (enforced in schemas and `CROWD_METHODOLOGY.md`) | Additive values for provider live/typical data; BestTime is relative busyness, never `observed` or `estimated_visitors` |
| `crowd_conditions` | One row per destination, rewritten by the 5-minute `crowd_aggregate` job from ROVA contributors | BestTime data stored separately so the job never overwrites or mixes it |
| `GET /crowds/conditions` | Up to 100 ids or a bbox (≤ 500 venues) | **Must stay cache-only** (viewport rule) |
| `GET /quiet-nearby` | `quiet.rank` reads conditions for up to 200 candidates | Cache-only for candidates, at most 3 paid enrichments per request (configurable) |
| `GET /crowds/predictions` | Plus, ROVA model | Unchanged; provider typical week is a separate, labelled data type |
| Provenance | `data_sources` table, `source_id` on readings/conditions, `attributions` in responses (B-31) | One `besttime` data source row; attribution text pending §4 |
| Rate limiting | `core/ratelimit.py`: Redis fixed window, in-memory fallback when `ROVA_REDIS_URL` is unset | Per-user/per-IP abuse limits. **Not** for budgets or single-flight: the fallback is per process |
| Concurrency primitives | PostgreSQL is mandatory; Redis is optional | Budget reservation and single-flight in PostgreSQL (row locks / advisory locks), which works across processes with or without Redis |
| Jobs and scheduler | PostgreSQL job queue (`core/jobs.py`), periodic kinds in `workers/scheduler.py` | Demand-based refresh job, disabled by default |
| Venue data for matching | `name`, `alt_names`, `localized_names`, `category`, `subcategory`, `locality`, `admin_region`, `country_code`, `timezone`, boundary; **no street address** | Address = locality, region, country only; never fabricated |
| Venue ids | Random UUIDs (`gen_random_uuid()`), stable across refreshes via OSM refs | Mapping keyed by `destinations.id` with FK |
| OpenData export | Allowlist of OSM-derived `destinations`/`places` columns; validator rejects `besttime`/`best_time` keys and text | New tables excluded by construction; add a regression test |
| Contract | 0.7.0, SHA-256 `5746842f…`, Android pinned | Additive bump (0.8.0) with coordination notes |

## 7. Sandbox state

This is a **fresh sandbox**. The Sprint 1 development database (1,199,216 active venues), the micromamba
PostgreSQL/PostGIS runtime (`/projects/sandbox/.runtime`) and Redis are **not present**. Unit and integration tests
need only the runtime (free, minutes). The real-venue coverage test (Stage 6) needs the catalogue re-imported
(≈ 40 GB of Geofabrik downloads, several hours of sandbox compute, already approved at no cost on 2026-12-25). A
re-import assigns new random venue ids in development; production has no catalogue yet, so no published id changes.

## 8. Blockers and decisions before Stage 2 real requests

1. **Credentials** (blocker): `ROVA_BESTTIME_API_KEY_PRIVATE` and `ROVA_BESTTIME_API_KEY_PUBLIC` configured as
   sandbox secrets (never in chat, code or logs).
2. **Balance and buckets** (blocker for budgets): current balance per bucket and plan, read from the dashboard;
   whether live calls are enabled on the account.
3. **Live cache window** (decision): BestTime live values cover the current clock hour. Proposal: cache a live
   result until the end of its provider hour, never longer than the configured maximum (15–60 min). With a 30-minute
   maximum, a busy venue can cost 2 live credits per hour for the same hourly value.
4. **Category eligibility** (decision): whether paid matching is allowed for categories with low expected coverage
   (beach, peak, cave, waterfall, viewpoint, island), or only after the Stage 6 sample shows they work.
5. **Written terms clarification** from BestTime (§ 4) before persistent retention beyond the cache windows.
