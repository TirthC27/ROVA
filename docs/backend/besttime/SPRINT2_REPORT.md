# Sprint 2 closure report: BestTime integration

Closed 2026-12-26 on branch `backend/sprint2-besttime` (PR #5), contract 0.8.0 (additive). Every measurement
comes from the Kiro Cloud sandbox, not production hardware. Operations and configuration are in `README.md`;
costs are in `../INFRASTRUCTURE_COST_POLICY.md` § 4, § 9, § 11, § 14.1 and § 16.2.

## 0. Status

| Track | Status | Evidence |
|---|---|---|
| **Technical** | **Complete** | Section 1 (features). Section 7: 415 backend tests pass, and CI is green on the closure commit (PR #5). Section 2: the real-provider validation stayed inside the allowance |
| **Production approvals (founder)** | **Partly decided** | 2026-12-26: backup repository and baseline approved; Quiet Nearby cap of 12 credits approved. Still open: paid plan, coupon, credit limits, sending the e-mail (section 8 A). Nothing purchased or deployed |
| **Catalogue baseline** | **Complete (2026-12-26)** | The first verified dump (`85c30d63…`) was lost with its sandbox before upload. With founder approval it was rebuilt with the same pipeline and rules v5: 14 countries, 1,199,311 active venues, 0 BestTime credits, $0. The rebuilt `rova_catalogue_2026-12-26.dump` (sha256 `6b9c2fa9…af79db5`) passed the integrity, content and reference checks. It was uploaded to the private `TirthC27/ROVA-DEV-DATA`, downloaded again, checksum-verified and restore-tested from the downloaded copy. Release `catalogue-2026-12-26` is published (`../DATABASE_RESTORE.md` § 1–2). The old record is kept in § 5 there |
| **Provider licensing and billing clarification (BestTime)** | **Open** | Section 8 B. Final e-mail draft in `BESTTIME_CLARIFICATION_EMAIL.md`, not sent. Until BestTime answers, the restrictive retention in section 6 applies |
| **Android (Kiro Local)** | **Not started** | Prompt in `KIRO_LOCAL_PROMPT_0.8.0.md`. Older apps keep working; without the update they never request BestTime data |

Closure work requested on 2026-12-26 sent **no** further real requests to BestTime. The only call was the free
balance read, `GET /keys`.

## 1. Implementation summary

| Area | What exists | Where |
|---|---|---|
| Provider adapter | Operations: new forecast, refresh by venue id, query week, live, key status. Bounded timeouts: 5 s connect, 40 s total. A single retry, only when the connection never opened. Each error records whether it may have been charged. Responses are validated. Keys are redacted from errors and from the `httpx`/`httpcore` logs | `crowds/besttime/client.py` |
| Week normalization | BestTime's 06:00-05:59 day is mapped onto venue-local calendar days. Closed hours become null. Opening periods, busy/quiet/peak lists and dwell time are kept | `client.parse_week` |
| Venue matching | Query built from OSM name + locality + region + country; no geocoding and nothing invented. Validation: distance (size class, boundary radius), names (alt and localized), type compatibility, commercial namesakes, country. Six mapping states. Free alias reuse. Unrelated venues cannot share an id | `matching.py`, `service.py` |
| Storage | 8 `besttime_*` tables (migration 0011, additive, round trip tested). No writes to the venue catalogue (section 5) | `models.py` |
| Credit ledger | Advisory-lock reservation before every call. Daily, monthly and combined limits per bucket. Unknown outcomes counted conservatively. Alerts at 50/75/90/100 %. Reconciliation against `GET /keys` | `credits.py` |
| Shared cache + single flight | One PostgreSQL cache for all users and processes. At most one upstream call per (operation, venue). A leader re-checks the cache before calling (fix for a CI race, section 7) | `service.py` |
| Demand gate | Paid calls happen only for `fetch=demand` (one destination), a typical-week demand, or Quiet Nearby (origin + at most 3 alternatives). Lists, bbox, heatmap, search and ingestion read the cache only | `router.py`, `engine.conditions_for` |
| Live / typical / failures | Live: cached to the end of the local hour; no request during closed hours; 24 h cooldown after 3 open-hour misses. Typical week: arrives with the match, refreshed on demand after 14 days. Failures: circuit breaker, cooldowns, per-user and per-IP abuse limits | `service.py`, `read.py` |
| API 0.8.0 | `provider_live`, `source`, `relative_busyness`, `retrieved_at`, `fetch`, `GET /crowds/typical-week`, heatmap `provider_cells`, attributions, admin usage and reconcile endpoints | `contracts/openapi.yaml` |
| OpenData isolation | The exporter reads no `besttime_*` table (tested) | `tests/test_venue_open_data.py` |

## 2. Credit accounting and reconciliation

### 2.1 Balances (`GET /keys`, free)

| | Forecast bucket | Query bucket |
|---|---:|---:|
| Start (matches the founder's screenshot) | 10,000 | 10,000 |
| Smoke test | 9 | 1 |
| Coverage sample | 62 | 0 |
| **Consumed** | **71** | **1** |
| **Remaining (re-read 2026-12-26, closure)** | **9,929** | **9,999** |
| Sprint 2 allowance | 100 | 100 |

Actual expenditure: **$0**. At Pro Usage list price the 72 credits would have cost about $0.65.

### 2.2 Which bucket live uses

**Live requests are charged to the forecast bucket.** The query balance stayed at 9,999 through 12 live
requests, and the forecast balance absorbed them. The query bucket moved exactly once, for the single
`GET /forecasts/week` call. ROVA's normal request flow uses **no** query credits, because the typical week arrives
with the forecast response.

### 2.3 Reconciliation by operation

The provider reports only balances, not charges per call, so per-call costs are inferred. All 42 real requests
are in the ledger (smoke `ledger.jsonl` plus `besttime_usage`):

| Request class | Count | Documented cost | Inferred actual cost each | Credits |
|---|---:|---|---:|---:|
| New forecast, successful (matched or ambiguous) | 27 (3 smoke + 24 sample) | 2 | 2 | 54 |
| New forecast, BestTime cannot forecast (HTTP 404) | 7 (1 + 6) | 1 | 1 | 7 |
| New forecast, client timeout after 20 s (Butterfly Beach) | 1 | not documented | 1 | 1 |
| Live, live data returned | 7 (1 + 6) | 1 | 1 | 7 |
| Live, venue closed (`venue_open: Closed`) | 2 (1 + 1) | 1 | 1 | 2 |
| Live, venue open but no live data | 3 | 1 | **0** | 0 |
| **Forecast bucket total** | | | | **71** ✔ provider |
| Query week, one day after the forecast | 1 | 1, "free within one day" | **1** | **1** ✔ provider |

Method: the smoke balance gives 6 + u + c + 1 = 9, where u is the cost of an unsupported forecast and c the cost
of a closed-venue live call. The sample gives 48 + 6u + 6 + 3n + c + t = 62, where n is the cost of an
open-venue live call without data and t the cost of the timeout. With every live call costing at most 1 credit,
the only integer solution is u = 1, c = 1, n = 0, t = 1. The Goa batch matches it exactly (9). Batches 1 and 3
match in sum (53) but not individually (+1 / −1), which fits a balance update arriving between the two reads.

ROVA's ledger estimated 66 for the sample against the provider's 62. The ledger deliberately over-counts the
three open-venue live calls without data (3) and the timeout (2 reserved, 1 charged), following the founder's
"use the more conservative estimate" rule. The ledger is not changed until BestTime confirms the costs.

### 2.4 Billing behaviour that differs from the documentation

1. A `GET /forecasts/week` query **was charged 1 query credit** one day after the forecast. The documentation says
   it is free within one day.
2. A live call at an open venue with no live data **appears to be free** (inferred, n = 0). The pricing page says
   live costs 1 credit per call.
3. A request that ROVA timed out after 20 s was **charged 1 credit**, apparently billed as an unsuccessful
   forecast. The documentation exempts only server errors.
4. Forecast refresh by `venue_id` costs 1 credit on the pricing page and 2 in the documentation table. It was not
   exercised in Sprint 2 (no refresh was due); ROVA reserves 2.
5. The balance shown by `GET /keys` lags real usage by seconds to about a minute.

All five are question 2 of the clarification e-mail.

### 2.5 Lifespan of each bucket (projection)

Projected forecast-bucket use per month comes from section 4. The query bucket is unused by design.

| MAU | Traffic | Credits/month, steady (no QN / 3 QN per user) | Forecast bucket (9,929) lasts | Query bucket (9,999) |
|---:|---|---|---|---|
| 100 | concentrated | 602 / 854-1,142 | **16.5 / 8.7-11.6 months** | not consumed |
| 100 | dispersed | 1,595 / 3,061-3,107 | **6.2 / 3.2 months** | not consumed |
| 1,000 | concentrated | 2,920 / 4,133-5,214 | 3.4 / 1.9-2.4 months | not consumed |
| 1,000 | dispersed | 14,253 / 25,251-26,408 | 0.7 / 0.4 months | not consumed |

The two buckets are not interchangeable. Query credits could only be used by reading typical weeks with
`GET /forecasts/week` (1 query credit) instead of refreshing them (1-2 forecast credits). That read returns
BestTime's stored week without a refresh, so it would change behaviour and needs a decision (section 8 A). The
free credits' expiry date is unknown (e-mail question 1c).

## 3. Venue coverage (31 real catalogue venues, a sample and not a census)

| Country | Tested | Matched | Ambiguous | Unsupported | Outage | Typical week | Live requested / available | Credits (ledger) | Forecast latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| India (5 Goa + Taj Mahal) | 6 | 3 | 0 | 2 | 1 | 3 | 2 / 0 | 12 | 354-19,141 |
| United States | 2 | 2 | 0 | 0 | 0 | 2 | 2 / 1 | 6 | 857-1,286 |
| United Kingdom | 2 | 2 | 0 | 0 | 0 | 2 | 0 / – | 4 | 588-677 |
| Canada | 2 | 2 | 0 | 0 | 0 | 2 | 1 / 1 | 5 | 630-1,300 |
| Australia | 3 | 1 | 0 | 2 | 0 | 1 | 1 / 1 | 5 | 1,155-12,978 |
| UAE | 2 | 2 | 0 | 0 | 0 | 2 | 0 / – | 4 | 497-947 |
| Singapore | 2 | 1 | 1 | 0 | 0 | 1 | 0 / – | 4 | 659-907 |
| Malaysia | 1 | 0 | 0 | 1 | 0 | 0 | 0 / – | 1 | 1,062 |
| Philippines | 1 | 1 | 0 | 0 | 0 | 1 | 1 / 1 | 3 | 14,333 |
| France | 2 | 2 | 0 | 0 | 0 | 2 | 1 / 0 | 5 | 1,002-1,129 |
| Germany | 2 | 1 | 0 | 1 | 0 | 1 | 1 / 1 | 4 | 976-1,290 |
| Netherlands | 2 | 2 | 0 | 0 | 0 | 2 | 1 / 1 | 5 | 523-954 |
| Spain | 2 | 2 | 0 | 0 | 0 | 2 | 0 / – | 4 | 999-1,530 |
| Italy | 2 | 1 | 1 | 0 | 0 | 1 | 0 / – | 4 | 466-1,008 |
| **Total** | **31** | **22** | **2** | **6** | **1** | **22** | **10 / 6** | 66 (provider 62) | median 1,002 |

* **Matched**, all spot-checked with no incorrect match: Dudhsagar Falls, Chapora Fort, Goa State Museum,
  Griffith Observatory, Multnomah Falls, British Museum, Tower of London, Royal Ontario Museum, Stanley Park,
  Australian Museum, Louvre Abu Dhabi, The Dubai Mall, National Museum of Singapore, Rizal Park, Musée d'Orsay,
  Jardin du Luxembourg, Englischer Garten, Rijksmuseum, Vondelpark, Museo del Prado, Parque del Retiro, Colosseo.
  Match distances ranged from 5 to 323 m.
* **Ambiguous** (not served, evidence kept, 30-day cooldown):
  - Gardens by the Bay: the BestTime type could not be verified.
  - Galleria degli Uffizi: BestTime returned a differently named record 71 m away (name similarity 0.43).
* **Unsupported** (BestTime has no foot-traffic data, HTTP 404): Calangute Beach, Bondi Beach, Hyams Beach, the Taj
  Mahal, the Pergamonmuseum (closed for renovation) and the Islamic Arts Museum Malaysia. All 4 beaches tried had
  no data, counting Baga Beach in the smoke test. **All of them stay in the ROVA catalogue** (section 5).
* **Live data**: available at 6 of 10 requests. Two venues were closed (Goa State Museum, and Fort Aguada in the
  smoke test); three were open without live data (Dudhsagar, Multnomah, Luxembourg).
* **Limitations**: the sample favours popular venues, and Goa venues often lack a locality, so their address
  sent to BestTime was "Goa, India". About 18 further venues were not tested, to keep credits for users. Do not
  extrapolate this sample to the 1.2 M catalogue.

## 4. Cost projections: verification

### 4.1 What is measured and what is simulated

| Kind | What | Values |
|---|---|---|
| **Measured: real provider** | Billing (section 2), coverage (section 3), forecast latency median 1.0 s (0.35-19.1 s, n = 30), live latency 268-646 ms (n = 10) | 42 real requests |
| **Measured: ROVA code, mocked provider** | 100 concurrent requests → 1 forecast + 1 live. A concurrent budget test stays within its 6-credit limit. Cached API response median 7.4-9.0 ms; uncached ROVA overhead 18-21 ms | tests and `besttime_workload_sim.py` |
| **Simulated workload through real code** | A 100-MAU month through the real API, ledger and cache with a mocked provider. Without Quiet Nearby: concentrated 226-528 credits (8 seeds), dispersed 907-1,007 (4 seeds). With 3 Quiet Nearby requests per user: 338-450 and 1,337-1,467 (3 seeds). Credits are ledger counts against fake provider outcomes | `workload_sim.json` |
| **Projection (model)** | Monte Carlo replay of the same caching rules for 100-100,000 MAU | `cost_projection.json`, cost policy § 14.1 |

Calibration of the model against the replay: section 4.2.

### 4.2 Assumptions

| Item | Assumption | Basis |
|---|---|---|
| Users and demand | 60 % of MAU use crowd information, 10 lookups each per month; 35 % of lookups also open the typical week; lookups fall at 08:00-20:00 venue-local | Founder's workload; the week share is a ROVA estimate |
| Venue matching | One `forecast_new` per venue on first demand: 2 credits with data, 1 without. A typical-week view matches without a live call. No retry within the month (30-day cooldown). Ambiguous venues are modelled as supported, which slightly overestimates live calls | Implemented rules; costs measured |
| Supported / live share | 60 % / 30 % (base). Sample sensitivity: 71 % / 60 % gives +1-29 % | Coverage: 22/31 matched, 6/10 live |
| Live requests | At most one per venue per local hour, then shared. None while the cached week says closed. 24 h pause after 3 misses. Charged 1 (conservative; section 2.3 suggests misses are free) | Implemented rules |
| Typical-week refresh | On demand only, when older than 14 days, 2 credits reserved; no scheduled refresh; proactive polling disabled | Implemented rules |
| Quiet Nearby (cap approved 2026-12-26: ≤ 12 credits per uncached request) | 0, 1, 3 or 5 requests per participating user per month. The origin is served like a lookup (shared hourly cache). Then at most 3 of the 10 ranked alternatives without current live evidence are enriched. Unsupported candidates in cooldown cost 0. Candidates are either "popular" (warm cache) or "long tail" (cold) | Implemented rules (`router.quiet_nearby`) |
| Pools | Concentrated: Zipf (s = 1.1) over 2,000 popular venues. Dispersed: Zipf (s = 0.5) over 100,000 venues in 14 countries (the 100-MAU database replay uses 40 and 500) | Model choice |
| Prices | Pro Usage $99 + marginal tiers (fetched 2026-12-25), no discount | Pricing page |

Calibration (100 MAU, real API and database with a mocked provider, 3 seeds, against the model):

| | Database replay | Model |
|---|---|---|
| Concentrated, no Quiet Nearby | 226-344 | 251-359 |
| Dispersed, no Quiet Nearby | 907-954 | 1,002-1,077 |
| Concentrated, 3 QN per user | 338-450 | 340-493 |
| Dispersed, 3 QN per user | 1,337-1,467 | 1,538-1,640 |

The model matches or overestimates the replay, so it is conservative.

### 4.3 The 2,220-credit unoptimized baseline (100 MAU)

The baseline counts what an integration without mappings or caching would pay:

* 100 MAU × 60 % = 60 users, × 10 lookups = **600 lookups**.
* Each lookup: a new forecast by name and address (2) + one live call (1) = 3 credits → **1,800 credits**.
* 35 % of lookups also open the typical week: 210 × a new forecast (2) → **420 credits**.
* Total: **2,220 credits**.

The baseline assumes every venue is supported and excludes Quiet Nearby. With 3 Quiet Nearby requests per user at
12 credits each, the naive figure becomes 4,380.

### 4.4 Projected monthly BestTime cost (Pro Usage, steady month, no discount)

Each cell shows credits / $ per month. The two figures in the Quiet Nearby column are for "popular" and "long
tail" candidates.

| MAU | Concentrated, no QN | Concentrated, 3 QN/user | Dispersed, no QN | Dispersed, 3 QN/user | Naive, no QN | Naive, 3 QN/user |
|---:|---|---|---|---|---|---|
| 100 | 602 / $104 | 854-1,142 / $107-109 | 1,595 / $113 | 3,061-3,107 / $127 | 2,220 / $119 | 4,380 / $138 |
| 1,000 | 2,920 / $125 | 4,133-5,214 / $136-146 | 14,253 / $215 | 25,251-26,408 / $281-287 | 22,200 / $262 | 43,800 / $392 |
| 10,000 | 11,993 / $201 | 15,595-21,488 / $223-258 | 83,681 / $631 | 121,353-121,771 / $750-751 | 222,000 / $851 | 438,000 / $1,067 |
| 100,000 | 36,371 / $347 | 41,150-48,625 / $376-421 | 403,893 / $1,033 | 648,619-676,576 / $1,278-1,306 | 2,220,000 / $2,849 | 4,380,000 / $5,009 |

* Quiet Nearby averages **0.1-8.8 credits per request**, well under the 12-credit cap. The cost falls with scale and
  concentration as candidates become cached. Dispersed traffic at low MAU is the expensive case, because most
  candidates are first-time matches.
* Sweeps for 1 and 5 requests per user, and the cache-hit ratios (2-96 %), are in cost policy § 14.1.
* Incremental hosting cost is about $0; storage is ≤ 1.2 GB/month in the largest case. AWS credits do not cover
  BestTime, so Plan A and Plan B are identical here.

## 5. Catalogue preservation

BestTime availability never changes the ROVA venue catalogue:

* The BestTime package contains no write to `destinations`; the code was checked and finds none.
* An unsupported venue keeps its OSM record, status, id and boundary. Its BestTime state is stored only in
  `besttime_venue_mappings`.
* Discovery, venue detail and maps never filter on BestTime state.
* In Quiet Nearby, an unsupported venue stays listed as an `unverified` discovery alternative. It is never
  claimed to be quieter.
* New test `test_unsupported_venues_stay_in_the_catalogue`: a beach, a waterfall and a viewpoint without BestTime
  data stay `active`, stay reachable through the detail endpoint, and stay listed in Quiet Nearby.
* The real unsupported venues (Calangute, Bondi, Hyams, Baga, the Taj Mahal and others) are unchanged in the
  catalogue.

## 6. Data rights applied until BestTime answers

The Terms (§ 5) allow in-app display and forbid redistribution; they do not address caching, retention,
attribution or internal analysis. Until BestTime answers, ROVA applies these rules:

* Only normalized values are stored, overwritten in place, with no history.
* Live readings are deleted one day after they expire.
* Typical weeks are deleted 60 days after the last refresh.
* No analysis or ML use.
* Attribution "Foot traffic data: BestTime.app" is shown with the data.
* BestTime data is never included in OpenData or in the catalogue dump.

The API documents no historical data beyond the typical week. Nothing historical was bought, stored or
synthesized.

## 7. Tests and CI

* Local run: **415 passed**, 0 failed, on real PostGIS 3.4.3 (96 BestTime tests: 67 adapter/matching, 29
  service/API). Lint and format are clean; `export_openapi.py --check` passes; the 0011 migration was tested
  down to 0010 and back up.
* CI on the first PR #5 commit `d0a0056` **failed** in `test_hundred_concurrent_requests_one_upstream_call`
  (2 live calls instead of 1). The cause was a real race. A request that read the cache before the first leader
  finished could become leader after the first leader released its marker, and then paid again. The fix: every
  leader re-reads the cache before calling the provider. It is covered by the deterministic test
  `test_late_leader_rechecks_cache_before_calling` and by 15 repeated concurrency runs. CI on the closure commit
  is recorded in the PR #5 description.
* No real BestTime request runs in tests or CI. The tests use `service.set_client()` fakes and synthetic fixtures
  with the real schema.

## 8. Outstanding items

### A. Founder approvals (production)

Decided 2026-12-26:

* The backup goes to the private `TirthC27/ROVA-DEV-DATA`, and that dump is the canonical venue baseline.
* Rebuild of the lost baseline (later the same day). Done: `rova_catalogue_2026-12-26.dump` is published and
  verified, and it is now the canonical baseline. Section 3 used ids of the lost baseline; the mapping to the
  rebuilt ids is in `../venues/catalogue_baseline/coverage_sample_id_crosswalk.json`.
* Quiet Nearby may use at most 12 credits per uncached request.

Still open:

1. **Credential exposure follow-up** (`../security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md`). The read-only
   `ROVA_DEVDATA_GITHUB_TOKEN` is issued and the BestTime keys are rotated (founder). Still to do: confirm in
   GitHub that the old write token is revoked. The running session still saw a write-capable token. Until the
   next approved reconciliation, the new BestTime keys have not been used.
2. **Paid plan after the free credits.** Pro Usage is recommended because it includes live data. Decide on the
   coupon once BestTime confirms its scope.
3. Raising ROVA's credit limits above the Sprint 2 allowance (100/100 per month) before launch. With Quiet Nearby,
   100 MAU may need up to ≈ 3,100 forecast credits per month (section 4.4).
4. Send the clarification e-mail.
5. Hand `KIRO_LOCAL_PROMPT_0.8.0.md` to Kiro Local.
6. Optional: use query credits for typical-week reads (section 2.5).

### B. Provider clarification (BestTime, `BESTTIME_CLARIFICATION_EMAIL.md`)

Live entitlement and credit expiry; exact costs and the five billing differences in section 2.4; caching
durations; retention; historical data; attribution wording; internal analysis and ML; long-term storage of venue
ids; scope of the coupon.

### C. Known technical limits (no action needed for closure)

* The circuit breaker and the concurrency limit are per process.
* The Quiet Nearby credit impact is modelled (section 4.4) but not yet observed with real users.
* Goa venues without a locality produce coarse queries.
* The catalogue rebuild exposed a slow admin-attribution step, which is documented and not fixed here
  (`../venues/PRODUCTION_REPRODUCIBILITY.md`).
