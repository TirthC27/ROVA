# BestTime: officially documented capabilities (Agent C)

Audit date 2026-12-31 (sandbox clock). Audit base `main` at `63bcb0e`. No BestTime API endpoint was called, no
credential value was read or printed, and no credit was used. Every statement below comes from public BestTime web
pages fetched on the audit date, or from ROVA's own committed records of earlier calls, and says which.

Evidence classes follow section 24 of the task brief. "DOCUMENTED" here means stated by BestTime on its public pages.
ROVA's own recorded measurements from 25-26 December 2026 are labelled "DOCUMENTED (ROVA record)", because this audit
could not re-check them.

## 1. Sources

| Id | Title | Publisher | URL | Accessed | Relevant claims | Limitations |
|---|---|---|---|---|---|---|
| SRC-1 | BestTime.app API Reference | BestTime | https://documentation.besttime.app/ | 2026-12-31 | Endpoints, credit table, data units, coverage rule, rate limits, refresh guidance | Single long page with no version or date. Line numbers below (`docs L…`) refer to the text snapshot `.agents/tasks/rova-regional-destination-audit/agent-c/besttime_docs_2026-12-31.txt` (git-ignored scratch copy). The page contradicts itself in places (section 5) |
| SRC-2 | Foot Traffic API Pricing · BestTime | BestTime | https://besttime.app/subscription/pricing | 2026-12-31 | Plans, prices per credit, live entitlement per plan, per-endpoint credit costs, CDN caching | Marketing page. Its credit costs differ from SRC-1 for three endpoints (section 5). Prices are in USD, before tax |
| SRC-3 | Terms of Service | BestTime | https://besttime.app/terms | 2026-12-31 | Permitted use, redistribution ban, data accuracy, cancellation | Header reads "Last Updated: [Date]"; footer reads "Last updated September 17th, 2025". No API-specific terms on caching, retention or attribution |
| SRC-4 | BestTime.app available countries | BestTime | https://besttime.app/app/countries/ | 2026-12-31 | India is listed | Says it is a demo atlas focused on major cities. No city or venue coverage for Maharashtra or Bengaluru can be read from it |
| SRC-5 | Search-result snippets for besttime.app blog pages ("Foot Traffic Data API: A Beginner's Guide With Code", "Filter Public Businesses by Foot Traffic") | BestTime | https://besttime.app/blog/beginners-guide-foot-traffic-data-software-api/ | 2026-12-31 | Forecasts combine anonymised, aggregated phone location data with signals such as weather, events and holidays | Seen only as search snippets; the pages were not fetched. Used for context only, never as the sole support of a conclusion |
| REPO-1 | `docs/backend/besttime/README.md` and `SPRINT2_REPORT.md` | ROVA | repository, `main` | 2026-12-31 | ROVA's 2026-12-25 reading of the same pages and its measured billing | Measurements inferred from balance changes, not per-call invoices (`SPRINT2_REPORT.md:57-95`) |
| REPO-2 | `docs/backend/besttime/coverage_sample.json` | ROVA | repository, `main` | 2026-12-31 | 31 real venues probed on 2026-12-25 | 6 in India (5 Goa, 1 Uttar Pradesh). None in Maharashtra or Bengaluru |

## 2. What BestTime is and what its numbers mean

| Capability | What BestTime says | Source | Class |
|---|---|---|---|
| Data type | Foot-traffic forecasts and live readings for public venues ("Points of Interest") | SRC-1 docs L17, L56-66 | DOCUMENTED |
| Signal origin | Anonymised mobile signals; terms say "aggregated and anonymized signals from external, third-party sources" | SRC-1 docs L19; SRC-3 §6 | DOCUMENTED |
| Unit | Relative busyness 0-100 %, where 100 % is that venue's busiest hour of the typical week | SRC-1 docs L25, L79-83, L722 | DOCUMENTED |
| Visitor counts | Not provided. "does not provide absolute visitor counts" | SRC-1 docs L80; SRC-3 §6 | DOCUMENTED |
| Cross-venue comparison | Not stated as supported. Each venue is scaled to its own peak, so 60 % at one venue and 60 % at another are not the same crowd | SRC-1 docs L25, L685-688 | DOCUMENTED (unit definition); the comparison limit is an inference from it |
| Live reading | `venue_live_busyness` is relative to the same venue's forecast scale and can exceed 100 % | SRC-1 docs L963-967 | DOCUMENTED |
| Hour rating | `intensity_nr` from -2 to +2, 999 when closed; text Low ... High or Closed | SRC-1 docs L732-737 | DOCUMENTED |
| Peaks, busy, quiet and surge hours | Per day: `peak_hours` (intensity 1-5), `busy_hours`, `quiet_hours`, `surge_hours` | SRC-1 docs L739-772 | DOCUMENTED |
| Day ranking | `day_rank_mean`, `day_rank_max` (1-7) | SRC-1 docs L675-681 | DOCUMENTED |
| Dwell time | Minimum, maximum, average minutes, or 0 when not available | SRC-1 docs L800-810 | DOCUMENTED |
| Opening hours | `venue_open_close_v2` with periods, `open_24h`, `special_day`; also returned in error payloads when known | SRC-1 docs L696-718, L816 | DOCUMENTED |
| Venue metadata | Name and address as found by BestTime's geocoder, lat/lon, timezone, broad `venue_type`, detailed `venue_types`, rating, reviews, price level | SRC-1 docs L787-834 | DOCUMENTED |
| Confidence or sample size | No confidence, sample-size or error field is documented for forecasts or live readings. The only availability signals are `venue_live_busyness_available`, `venue_forecast_busyness_available`, and an unsuccessful forecast | SRC-1 docs L969-974 (searched the whole page for "confiden" and "accuracy": no hit) | DOCUMENTED (absence) |
| Accuracy | No accuracy figure is published. Terms disclaim accuracy and continuous availability | SRC-3 §6, §7 | DOCUMENTED |
| BestTime day | Runs 06:00-05:59; array index 0 = 06:00 | SRC-1 docs L127-140 | DOCUMENTED |

## 3. Coverage

| Question | Answer | Source | Class |
|---|---|---|---|
| Countries | "150+ countries" | SRC-1 docs L19, L87 | DOCUMENTED |
| India | Listed on the country atlas | SRC-4 | DOCUMENTED (country only) |
| Maharashtra or Bengaluru venue coverage | Not published anywhere found. The country atlas is a demo of major cities | SRC-4 | **UNAVAILABLE**; needs **REQUIRES AUTHORISED PROVIDER VALIDATION** |
| Eligibility rule | A venue "generally needs to be a public business with at least 100 visitors per week" | SRC-1 docs L90 | DOCUMENTED |
| Supported venue kinds | Restaurants, bars, nightclubs, gyms, sports centres, shops, malls, supermarkets, museums, theatres, theme parks, public offices, tourist attractions; parks named in the introduction | SRC-1 docs L17, L58-66 | DOCUMENTED |
| Beaches, waterfalls, forts, viewpoints, neighbourhoods | Not named as supported or unsupported. The type list contains `PARK`, `NATIONAL_PARK`, `NATURE_RESERVE`, `SCENIC_POINT`, `HIKING`, `SWIMMING`, `TOURIST_DESTINATION`, `HISTORICAL`, `MONUMENT`, `HINDU_TEMPLE`, `TEMPLE`, `MOSQUE`, `CHURCH`, `BOTANICAL_GARDEN`, `PALACE` | SRC-1 docs L813 | DOCUMENTED (type names only); coverage UNAVAILABLE |
| Stability of coverage | A venue "may have data available at one point in time and not at another" | SRC-3 §6 | DOCUMENTED |
| Live coverage | "available for select high-traffic venues" | SRC-1 docs L39 | DOCUMENTED |
| Recorded India result | 6 India venues probed: 3 forecast (Dudhsagar Falls, Chapora Fort, Goa State Museum), 2 not forecastable (Calangute Beach, Taj Mahal), 1 timeout (Butterfly Beach). Live requested for 2, available for 0 | REPO-2; `SPRINT2_REPORT.md:113-131` | DOCUMENTED (ROVA record) |
| City and country catalogue | `GET /locations/countries`, `/locations/cities`; documented as consuming no credits | SRC-1 docs L2535-2575 | DOCUMENTED. Not called in this audit (no-endpoint rule) |

## 4. Endpoints and their documented behaviour

"ROVA uses" refers to `backend/app/domains/crowds/besttime/client.py` on `main` (see `EXISTING_INTEGRATION_AUDIT.md`).

| Endpoint | Purpose | Key | ROVA uses | Source |
|---|---|---|---|---|
| `POST /forecasts` (name + address) | New forecast; BestTime geocodes the name and address to one venue and returns its `venue_id`, typical week and analysis. The caller must check the returned name and address | private | Yes (`forecast_new`, `client.py:561-568`) | docs L475-480, L633-645 |
| `POST /forecasts` (`venue_id`) | New forecast for a venue forecast before | private | Yes (`forecast_refresh`, `client.py:570-573`), only on typical-week demand | docs L651-654 |
| `POST /forecasts/live` | Live busyness for the current hour versus the forecast; does not update the forecast | private | Yes (`live`, `client.py:580-586`) | docs L838-874, L954-1000 |
| `GET /forecasts/week` | The stored whole-week forecast | public | Implemented (`client.py:575-578`), never called by the service | docs L3083-3125 |
| `GET /forecasts/{day,hour,now,busy,quiet,peaks,surge,weekoverview,…}` | Parts of a stored forecast | public | No | docs L3146-5480 |
| `GET /venues/{venue_id}` | Venue details | docs disagree: text says private, example and parameter say public; charged as a query | Implemented with the private key (`client.py:588-600`), never called | docs L2736-2765 |
| `GET /venues` | All venues forecast with this key | private; query credits | No | docs L2882-2910 |
| `GET /venues/update` | Venues older than N weeks; optional bulk re-forecast | private | No | docs L2964-3015 |
| `GET /venues/filter` | Filter venues by busyness, type, time and radius. For accounts created after 25 July 2024 it returns all matching venues in BestTime's database unless `own_venues_only` is set. `limit` default 5,000, maximum 10,000 | private | No | docs L2000-2200 |
| `POST /venues/search` + `GET /venues/progress` | Background search that auto-forecasts every venue found | private | No (blocked by design, `README.md:22`) | docs L1071-1470 |
| Collections | Group venue ids | private | No | docs L1503-1813 |
| `GET /venues/types` | Venue-type catalogue; no credits | public | No | docs L1878-1950 |
| `GET /keys/{key}` | Key validity; returns `credits_forecast` and `credits_query` per ROVA's record | private key in path | Yes, admin reconcile only (`client.py:545-559`; `admin/router.py:871-886`) | docs L317-360. The credit fields are not in the documented example; ROVA observed them (`README.md:54-55`) |

## 5. Credits, prices, plans and limits

### 5.1 Credit cost per call (two official pages disagree)

| Call | API reference (SRC-1, docs L377-418) | Pricing page (SRC-2) | ROVA record (REPO-1) | Status |
|---|---|---|---|---|
| New forecast by name + address, success | 2 | 2 | 2 | DOCUMENTED, consistent |
| New forecast, unsuccessful | 1; server errors free (docs L420) | not stated | 1, including one client-side timeout after 20 s | DOCUMENTED; timeout charge DOCUMENTED (ROVA record) only |
| New forecast by `venue_id` (refresh) | Not listed separately; the table has only "new forecast" (2) | 1 | not exercised | **Conflict.** REQUIRES AUTHORISED PROVIDER VALIDATION |
| Live | 1 | Basic Usage: not included; Pro Usage: 1; Pro Venues: included | 1 with data, 1 when closed, 0 inferred when open without live data | DOCUMENTED; the 0 case is inferred (`SPRINT2_REPORT.md:69-81`) |
| Query (week, day, hour, now, …) | 1; week query free within one day of a new forecast (docs L3117) | 1 | 1 charged within the day | **Conflict** between docs and ROVA record (`SPRINT2_REPORT.md:71`, `85-86`) |
| Venue all / filter / update | 1 per 10 venues | Venue Filter 1 per venue; accounts paid before 16 Oct 2026 keep the old rate | not used | **Conflict.** With the default `limit` of 5,000, one unbounded filter call could cost 500 (reference) or 5,000 (pricing) credits |
| Venue Search | Normal 1 per 20 venues, Fast 5 per 20, plus 2 per auto-forecast venue | 5 per 20 venues plus forecast retrieval; "20 venues can total 45 credits" | not used | Partial conflict |
| Venue types, locations catalogue | No credits (docs L1946, L2575) | not stated | not used | DOCUMENTED |
| Key status `GET /keys` | Not stated | not stated | Balance unchanged across repeated calls | DOCUMENTED (ROVA record) only |
| Failed requests (401, 403, 429, 400, 404) | Only "server errors" are exempt from charging; other failures are not addressed | not stated | 401 and 429 not observed; 404 forecast_unavailable charged 1 | **UNKNOWN** for 401, 403, 429, 400. REQUIRES AUTHORISED PROVIDER VALIDATION |
| CDN cache hits | not stated | Pro plans: responses served entirely from BestTime's CDN cache consume no credits | not used | DOCUMENTED (pricing) |

Which balance each call draws from (forecast or query) is not documented. ROVA recorded that live calls draw from the
forecast balance and the single week query from the query balance (`SPRINT2_REPORT.md:50-55`). DOCUMENTED (ROVA record).

### 5.2 Plans (SRC-2, 2026-12-31)

| Plan | Price | Live | Notes |
|---|---|---|---|
| Basic Usage | $29 per month minimum, $0.04 per credit | Not included | No CDN caching |
| Pro Usage | $99 per month plus $0.009 per credit (first 10K), $0.006 (10K-100K), $0.001 (over 100K) | 1 credit per call | CDN caching; search allowance 10,000 per month |
| Pro Venues | A ladder chosen by venue allowance: $66 (1 venue), $96 (50), $119 (100), $149 (500), $249 (1,000), $399 (5,000), $999 (20,000), $2,999 (100,000) per month. The visible text shows only the $96 default | Included for package venues | The chosen number of distinct venues per calendar month (UTC); unlimited forecasts and queries for them. Venue Filter results and Search allowances scale with the tier (for example 100,000 and 50 a month at 50 venues; 200,000 and 100 at 100 venues) |
| Enterprise | from $2K per month | – | SLA, unlimited venues |
| Free test | "Start and test all features for free (no credit card needed)" | not stated | Free-credit quantity and expiry not published |

ROVA's account: on 2026-12-25 `GET /keys` returned 10,000 forecast and 10,000 query credits, and live worked
(`README.md:54-58`). On 2026-12-26 the balance was 9,929 and 9,999 (`SPRINT2_REPORT.md:37-48`). The keys were rotated
on 2026-12-26 and the new keys have not been verified (`README.md:60-69`). The plan name, current balance, credit
expiry and whether live stays available after the free credits are **UNAVAILABLE** from here.

The Pro Venues ladder is in the page's venue selector (`<select id="pricing-venues">`, `data-price`, `data-venues`,
`data-filter` and `data-search` attributes), not in the visible text. Page-source snapshot:
`.agents/tasks/rova-regional-destination-audit/agent-h/pricing_2026-12-31.html` (git-ignored). DOCUMENTED. Corrected
in correction round 1 (J-32); `../08-costs/BESTTIME_COST_MODEL.md` section 2 is the cost-model reference for these
prices. Not documented: whether a venue BestTime cannot forecast uses a slot, what happens at the slot limit, and
whether a mid-month tier change is pro-rated (REQUIRES AUTHORISED PROVIDER VALIDATION).

Prices change on 30 days' notice (SRC-3 §4). DOCUMENTED.

### 5.3 Rate limits

300 requests per minute overall; Venue Search 30 per minute and 300 per hour; Venue Filter 30 per minute; HTTP 429
above that (docs L474). DOCUMENTED. Error codes 400, 401, 404, 405, 429, 500, 503 (docs L429-472). DOCUMENTED.

## 6. Freshness, refresh and history

| Topic | What BestTime says | Source | Class |
|---|---|---|---|
| Forecast meaning | A "typical week" based on recent weeks | docs L24, L94 | DOCUMENTED |
| Forecast refresh | Refresh every 2-4 weeks with a new forecast | docs L94 | DOCUMENTED |
| Live refresh | Live "must be refreshed every clock hour" | docs L95 | DOCUMENTED |
| Venue Filter data | Cached, never older than a month | docs L96 | DOCUMENTED |
| Re-use between refreshes | Generate a forecast every few weeks and use queries in between | docs L104-110 | DOCUMENTED |
| Dated historical observations | No endpoint for dated past observations, date ranges or exports was found | whole docs page | **UNAVAILABLE** (absence in public docs; ROVA asked the provider, not answered: `BESTTIME_CLARIFICATION_EMAIL.md:54-57`) |
| Seasonality | Not documented. A typical week built from recent weeks cannot describe a season it has not seen | docs L24, L94 | HYPOTHESIS (inference from the definition) |
| Holidays and events | `special_day` opening-hour overrides only; no event crowd forecasts documented | docs L714-718 | DOCUMENTED |

## 7. Venue identity, matching and duplicates

| Topic | What BestTime says | Source | Class |
|---|---|---|---|
| Venue id | Generated from the name + address geocoding result; forecasting the same venue again gives the same id | docs L797 | DOCUMENTED |
| Matching responsibility | The returned name and address are the geocoder's; check them to confirm the right venue was forecast | docs L639 | DOCUMENTED |
| Wrong or missing match | Charged as an unsuccessful forecast (1) or a successful forecast of the wrong venue (2) | docs L377-420 | DOCUMENTED |
| Duplicate venues | Two different inputs that geocode to one place return one `venue_id`; nothing is documented about near-duplicate provider records | docs L797 | DOCUMENTED / UNKNOWN |
| Closed venues | Live returns `venue_open: Closed`; hour rating 999 marks closed hours | docs L732-737, L1018 | DOCUMENTED. ROVA also recorded HTTP 200 with `status: Error` and `venue_next_open` for a closed venue (`README.md:27-30`) |
| Unforecastable venue | Not described in docs. ROVA recorded HTTP 404 with `resolution_info.code = forecast_unavailable` | `README.md:27-30` | DOCUMENTED (ROVA record) |
| Account storage of venues | BestTime stores forecast venues in the account, including those without foot-traffic data | docs L3013 | DOCUMENTED |

## 8. Commercial use, caching, retention, attribution

Summarised here, analysed in `CACHING_AND_USAGE_RIGHTS.md`.

| Topic | BestTime position | Source | Class |
|---|---|---|---|
| Commercial use | Allowed when the data is shown to end users inside a functional user interface | SRC-3 §5 | DOCUMENTED |
| Redistribution | Forbidden: redistribution, resale, sublicensing, or offering raw or analysed data as a standalone product or on a data marketplace, without written permission | SRC-3 §5 | DOCUMENTED |
| Copying the Service | "not to reproduce, duplicate, copy, sell, resell, or exploit any portion of the Service" without written permission | SRC-3 §7 | DOCUMENTED. Whether this reaches server-side caching is not stated (UNKNOWN) |
| Server-side caching period | Not addressed | SRC-1, SRC-3 | UNKNOWN |
| Retention of forecasts, live readings, venue ids | Not addressed | SRC-1, SRC-3 | UNKNOWN |
| Attribution | Not required by any page found | SRC-1, SRC-3 | UNKNOWN (no requirement found) |
| Use for training or comparison with first-party data | Not addressed | SRC-3 | UNKNOWN |

## 9. Limitations of this research

* The API reference is one undated page with internal contradictions (`/venues/{id}` key type; credit table versus
  pricing page). Where the two official pages disagree, both values are kept and the higher one is used for budgets.
* No BestTime endpoint was called, including the free key-status and locations-catalogue endpoints, because this
  workflow forbids any BestTime API call. The account plan, balance and credit expiry therefore stay UNAVAILABLE.
* Provider support was not contacted. ROVA's clarification e-mail (`docs/backend/besttime/BESTTIME_CLARIFICATION_EMAIL.md`)
  is still unsent (`SPRINT2_REPORT.md:14`; `docs/BLOCKERS.md:158`, S4-B4).
