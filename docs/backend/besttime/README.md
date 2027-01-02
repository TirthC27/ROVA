# BestTime integration (Sprint 2): configuration and operations

BestTime.app is ROVA's external crowd-data provider. ROVA's own venue id stays authoritative; a BestTime venue id is
a validated external reference. The integration is server-side only and spends credits only for explicit,
single-venue user demand. Founder approval for BestTime as a paid provider: Sprint 2 brief (2026-12-25), ADR-B031.

Code: `backend/app/domains/crowds/besttime/` (`client.py` adapter, `matching.py`, `credits.py` ledger, `service.py`
orchestration, `read.py` cache reads, `models.py`, `report.py`). Migration `0011`. Tests: `backend/tests/besttime/`.

## 1. Provider facts (audited 2026-12-25)

Sources: https://documentation.besttime.app/ , https://besttime.app/subscription/pricing ,
https://besttime.app/terms (fetched 2026-12-25), plus controlled real requests (§ 7).

| Operation | Endpoint | Key | Credits (docs) | Bucket (measured) | ROVA reserves |
|---|---|---|---|---|---|
| New forecast by name + address | `POST /forecasts?venue_name&venue_address` | private | 2 success, 1 unsuccessful (server errors free) | forecast; measured 2 / 1; a client timeout after 20 s was charged 1 | 2 |
| Forecast refresh by venue id | `POST /forecasts?venue_id` | private | pricing page: 1; docs table: 2 | forecast (assumed) | 2 (founder rule until billing confirms) |
| Live | `POST /forecasts/live?venue_id` | private | 1 | forecast; measured 1 with data and when closed, **0 inferred** when open without live data | 1 |
| Query week | `GET /forecasts/week?venue_id` | public | 1 ("free within one day of a forecast" per docs) | query, **charged 1 within the day** | not used |
| Key status / balance | `GET /keys/{private_key}` | private | free (balance unchanged across repeated calls) | none | 0 |
| Venue search / filter | not used | | 1 per 20 venues + 2 per auto-forecast venue | | blocked by design |

* Rate limits: 300 requests/minute overall; Venue Search 30/min and 300/hour; Venue Filter 30/min (docs).
  ROVA allows at most 4 concurrent upstream calls per process and opens a circuit breaker on 429.
* Errors: 400, 401, 404, 405, 429, 500, 503. Unsuccessful forecasts are billed (1); server errors are not.
* Response shape (verified): `venue_info.venue_lon` (docs also say `venue_lng`), `venue_timezone` may be an alias
  (`Asia/Calcutta`), no `epoch_analysis` in current forecast responses. A place BestTime knows but cannot forecast
  returns **HTTP 404** with `resolution_info.code = forecast_unavailable`. Live for a closed venue returns HTTP 200
  with `status: Error`, `venue_open: Closed`, `venue_next_open`.
* Day window: BestTime days run 06:00-05:59 (`day_raw[0]` = 06:00). The adapter re-maps hours 00:00-05:59 to the
  next calendar day, so every hour is stored on its real local weekday.
* Freshness: forecasts describe a typical week from recent weeks; BestTime recommends a refresh every 2-4 weeks.
  Live data changes per clock hour and exists only for some high-traffic venues.
* Data meaning: relative busyness, 0-100 % of the venue's own busiest typical hour (live may exceed 100). Not a
  visitor count and not comparable between venues (docs; Terms § 6).
* Coverage requirement (docs): a public venue with roughly 100+ visitors per week.
* Historical data: the documented API offers only typical-week forecasts (plus live for the current hour). No
  dated historical observations, date ranges or export endpoint are documented. Nothing historical is stored or
  synthesized by ROVA. Written confirmation requested (§ 8).
* Terms (updated 2025-09-17) § 5: data may be used in a commercial app when shown to end users in a functional UI;
  redistribution, resale, sublicensing or making the data available as a standalone product is prohibited.
  Caching duration, retention, attribution wording and internal analysis are **not addressed**; clarification
  requested (§ 8). Until then ROVA applies the restrictive retention in § 4.
* Pricing (fetched 2026-12-25): Basic Usage $29/month minimum at $0.04/credit, **live not included**; Pro Usage
  $99/month + $0.009/credit (first 10K), $0.006 (10K-100K), $0.001 (>100K), live 1 credit/call; Pro Venues
  $96/month for 50 unique venues/month with unlimited forecast/query/live for those venues. CDN cache hits served
  by BestTime cost nothing (Pro only).

## 2. Account (verified 2026-12-25, without exposing keys)

* `ROVA_BESTTIME_API_KEY_PRIVATE` and `ROVA_BESTTIME_API_KEY_PUBLIC` are set in the Kiro environment (36 characters
  each, prefixes `pri_` / `pub_`). Values were never printed, logged or committed.
* `GET /keys` returned `valid: true, active: true, credits_forecast: 10000, credits_query: 10000`, matching the
  founder's dashboard screenshot (F 10000 / Q 10000, "Free credits").
* Live entitlement: confirmed by a real live call (Rockefeller Center returned `venue_live_busyness_available: true`).
  The plan name is not exposed by the API; the screenshot shows the free-credit plan. No subscription was started,
  no coupon redeemed.

### Key rotation (2026-12-26)

Both keys were rotated after they were exposed in a Kiro session's tool output
(`../security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md`). To rotate:

1. Set the new values in the environment.
2. Restart the API and worker processes. Keys are read once per process.

No data references a key. The new keys have not been verified: the next approved reconciliation does that with the
free `GET /keys` read. Past forecasts are **not** recreated.

A database restored from the catalogue baseline starts with an empty ledger. In December 2026, either keep
BestTime disabled, or lower the monthly limits to the unspent Sprint 2 allowance: forecast 29, query 99, total
128.

## 3. Request flow and cost controls

1. Lists, map viewports (`/crowds/conditions?bbox`), `/crowds/heatmap`, search, discovery, imports and migrations
   read the cache only. They cannot reach the provider (the service is not called on those paths).
2. Paid calls need a signed-in caller. An anonymous request with `fetch=demand` is answered from the cache: nothing
   is claimed, recorded or sent. Free and Plus accounts have the same access. Paid calls happen only via `fetch=demand` on `GET /crowds/conditions` (exactly one `destination_id`),
   `GET /crowds/typical-week?fetch=demand`, and `GET /quiet-nearby?destination_id=…&fetch=demand` (origin + at most
   `ROVA_BESTTIME_QUIET_NEARBY_MAX_ENRICHMENTS` = 3 candidates without current evidence). An omitted `fetch` means
   `cache` on all three (on Quiet Nearby since contract 0.11.0), so Android builds older than Sprint 4 get cached data only.
3. Mapping: existing validated mapping, or a free alias reuse (another destination that is the same real place),
   or one `forecast_new` with name + `locality, admin_region, country` from OSM data (no paid geocoding, no invented
   address). The answer is validated (`matching.evaluate`: distance by size class and boundary, name similarity
   incl. alt/localized names, BestTime type compatibility, commercial-namesake trap such as "Baga Beach Resort",
   country). Only `matched` mappings are served; `ambiguous` / `unsupported` keep the candidate id for review and
   enter a cooldown.
4. Ineligible categories (valley, river, forest, pass, peak, cave, island, bay, village, picnic site, hill station)
   never trigger a request.
5. Single flight: one upstream call per (operation, venue) across processes (`besttime_inflight` + in-process
   futures). 100 concurrent requests for one uncached venue -> 1 forecast + 1 live (tested).
6. Budget: `credits.reserve()` serializes reservations with a PostgreSQL advisory lock and checks the daily,
   monthly and combined limits per bucket before the request is sent. Alerts at 50/75/90/100 % (logged warning
   `besttime_budget_alert` + `besttime_budget_alerts` table). At the limit new billable calls stop
   (`reason: budget_limited`); cached data is still served.
7. Abuse limits: per user per day (12) and per IP per hour (30), counted only for requests that would call the
   provider. 12 calls reserve at most 24 of the 50 daily credits, so one account cannot use up a day. The counters are
   in process memory (or Redis when configured): a restart resets them; the ledger budgets below do not reset.
   The client IP is the connection address unless the peer is a trusted proxy (`FORWARDED_ALLOW_IPS`, § 6).
8. Failures: 401/403/429 and 5xx are free and open the circuit breaker; timeouts after sending are counted as
   charged (conservative); provider failures put the mapping in `temporarily_unavailable` for 30 minutes. Venue
   discovery and all other endpoints are unaffected.

### Caching rules

| Data | Valid until | Refresh |
|---|---|---|
| Live reading | end of the venue's current local clock hour (zoneinfo, DST-safe), max 60 min | only on demand after expiry |
| Live "closed" | next opening (max 12 h); or closed per cached typical week, without any request | on demand |
| No live data, 3 consecutive open-hour misses | 24 h cooldown for live checks | on demand |
| Typical week | 14 days (7 days when ≥ 50 requests in 7 days); labelled `stale` after 35 days | only on demand (`typical-week?fetch=demand`) |
| Unsupported / no reliable match | 30-day cooldown | on demand after cooldown |
| Ambiguous match | 30-day cooldown | on demand after cooldown |
| Provider outage | 30 min (or Retry-After) | on demand |

Proactive live polling exists (`besttime_proactive_live` job: hot venues, top-N busiest open local hours) but is
**disabled** (`ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false`).

## 4. Storage, retention and OpenData separation

* Tables `besttime_venues`, `besttime_venue_mappings`, `besttime_usage`, `besttime_counters`, `besttime_inflight`,
  `besttime_demand_daily`, `besttime_budget_alerts`, `besttime_balance_snapshots`. Only normalized fields are
  stored: no raw payloads, ratings, reviews, prices or weather. No credentials, user ids or IPs in the ledger.
* Retention (job `besttime_housekeeping`, hourly): live readings cleared one day after expiry, typical weeks not
  refreshed for 60 days cleared, demand rows deleted after 90 days. No archive, no history, no ML use.
* The ROVA-OpenData exporter reads only `destinations`, `destination_osm_refs`, `places`, `data_sources`,
  `timezone_areas` and `venue_ingestion_runs`; the CI validator rejects any `besttime` text. A test inserts BestTime
  data on an exported venue and asserts none of it appears in the export.

## 5. API contract (0.8.0, additive)

* `CrowdCondition`: new `basis` value `provider_live`; new optional fields `source` (`rova` | `besttime`),
  `relative_busyness`, `retrieved_at`. New unavailable reasons: `unsupported_venue`, `ambiguous_match`,
  `insufficient_information`, `provider_outage`, `budget_limited`, `request_limited`, `pending`, `closed`,
  `live_unavailable`, `provider_disabled`, `no_reliable_match`.
* `GET /crowds/conditions`: new `fetch=cache|demand` (default `cache`); response `attributions`.
* `GET /crowds/typical-week` (new): `TypicalWeekResponse` with `data_type: typical_week`, venue-local days and hours,
  provider busy/quiet hours, ROVA-computed quietest/busiest hours, opening periods, `stale`, disclaimer.
* `HeatmapResponse`: `provider_cells` (cached only) and `attributions`.
* `QuietNearbyResponse.attributions` includes BestTime when provider data is shown. Provider levels are never
  compared across venues: a provider-backed candidate can be `verified_low`, never `verified_quieter`.
* Admin: `GET /internal/admin/besttime/usage`, `POST /internal/admin/besttime/reconcile` (free balance read).

Android (no UI redesign; Kiro Local): pass `fetch=demand` only from `CrowdInsightsViewModel` when the user opens a
destination's crowd sheet; call `typical-week?fetch=demand` when the typical-week section is opened; never from
`MapDiscoveryScreen` batches. Show `attributions` text and label typical data as typical. Old app versions keep
working: they ignore new fields, map `provider_live` to an unknown basis and never send `fetch=demand`.

## 6. Configuration (`ROVA_` environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `BESTTIME_ENABLED` | `false` | Master switch; without it and both keys nothing is requested |
| `BESTTIME_API_KEY_PRIVATE` / `_PUBLIC` | — | Secrets; environment or secret store only |
| `BESTTIME_FORECAST_DAILY_LIMIT` / `_MONTHLY_LIMIT` | unset | Forecast-bucket credits (venue identification, forecasts, live) |
| `BESTTIME_QUERY_DAILY_LIMIT` / `_MONTHLY_LIMIT` | unset | Query-bucket credits |
| `BESTTIME_TOTAL_MONTHLY_LIMIT` | unset | Combined |
| `BESTTIME_COST_FORECAST_NEW` / `_FORECAST_REFRESH` / `_LIVE` / `_QUERY_WEEK` | 2 / 2 / 1 / 1 | Credits reserved per call (1-10). `forecast_new` is the venue identification call |
| `BESTTIME_COST_FORECAST_UNSUCCESSFUL` | 1 | Charge for a forecast BestTime could not produce |
| `BESTTIME_BUDGET_TIMEZONE` | `UTC` | IANA zone in which the budget day and month roll over |
| `BESTTIME_PAID_CALLS_SUSPENDED` | `false` | Emergency stop for every paid call |
| `BESTTIME_BUDGET_WARNING_THRESHOLDS` | `50,75,90,100` | Usage percentages that raise an alert |
| `BESTTIME_GLOBAL_MAX_IN_FLIGHT` | 8 | Paid calls in flight across all processes |
| `BESTTIME_QUIET_NEARBY_PROTECTED_SHARE` | 0 | Share of the forecast limits reserved for Quiet Nearby |
| `BESTTIME_SUBSCRIPTION_PRICE_MINOR` / `_CURRENCY` | unset | Shown in the usage report only; never used in credit accounting |
| `BESTTIME_LIVE_ENABLED` | `true` | Live requests (entitlement verified) |
| `BESTTIME_LIVE_MAX_AGE_MINUTES` | 60 | 15-60 |
| `BESTTIME_TYPICAL_REFRESH_DAYS` / `_HOT` / `_STALE_DAYS` | 14 / 7 / 35 | Typical-week refresh and staleness |
| `BESTTIME_UNSUPPORTED_COOLDOWN_DAYS` / `_AMBIGUOUS_` / `_TEMPORARY_COOLDOWN_MINUTES` | 30 / 30 / 30 | Cooldowns |
| `BESTTIME_LIVE_UNAVAILABLE_STREAK` / `_COOLDOWN_HOURS` | 3 / 24 | Stop live checks for venues without live data |
| `BESTTIME_USER_DAILY_TRIGGERS` / `_IP_HOURLY_TRIGGERS` | 12 / 30 | Abuse limits (billable triggers only) |
| `BESTTIME_QUIET_NEARBY_MAX_ENRICHMENTS` | 3 (maximum 3) | Candidates enriched per Quiet Nearby request; founder cap ≤ 12 credits per uncached request (2026-12-26) |
| `BESTTIME_PROACTIVE_LIVE_ENABLED` / `_HOURS_PER_DAY` | `false` / 8 | Optional proactive plan |
| `BESTTIME_TIMEOUT_SECONDS`, `_MAX_CONCURRENCY`, `_CIRCUIT_*`, `_SINGLEFLIGHT_WAIT_SECONDS` | 20, 4, 5 failures / 300 s, 25 | Client protection |

`FORWARDED_ALLOW_IPS` (no `ROVA_` prefix; read by uvicorn) lists the addresses or CIDR ranges of the reverse proxy
whose `X-Forwarded-For` / `-Proto` headers are trusted. The container image sets it empty (trust none). Behind a
proxy, set it to the proxy's address only, have the proxy set or append `X-Forwarded-For`, and never use `*`. Without
it every client behind the proxy shares the proxy's per-IP limits. Outside the image uvicorn trusts `127.0.0.1` when the
variable is unset.

Every name has the `ROVA_` prefix. Restart the API and worker processes after a change.

### Budget rules

* **No launch budget is built in.** A paid call needs its pool's daily and monthly limits and the total monthly limit.
  While one is missing, that pool makes no paid call (`reason: provider_disabled`). `0` blocks explicitly
  (`budget_limited`). Setting or raising a limit needs founder approval. The Sprint 2 validation allowance was
  50 daily / 100 monthly per pool and 200 in total; it is no longer a default.
* **Requests are not credits.** Limits count credits. Each call reserves its configured cost before it is sent.
  Forecasts, venue identification and live draw from the forecast pool; queries draw from the query pool.
* **Charging.** Success is charged at the reserved cost, an unsuccessful forecast at
  `COST_FORECAST_UNSUCCESSFUL`, and a verified free failure (not sent, 401/403, 429, provider server error) at 0.
  An unknown outcome (timeout after sending, cancellation, crash, failed write) keeps counting the full reservation
  and holds the venue until it is reconciled (`scripts/besttime_reconcile.py` or the admin hold routes). It is never
  retried automatically.
* **Persistence.** Consumption is read from the `besttime_usage` ledger in PostgreSQL, so restarts, extra workers and
  retried jobs do not reset it. Reservations are serialized by an advisory lock. A restored database forgets spend
  made after the backup: keep paid calls suspended until the ledger is reconciled with the provider balance.
* **Rollover.** Days and months start at midnight in `BESTTIME_BUDGET_TIMEZONE`. This is ROVA's accounting period;
  confirm it matches the provider's billing period. Changing it re-buckets the existing rows immediately.
* **Emergency stop.** `BESTTIME_PAID_CALLS_SUSPENDED=true` refuses every reservation. Cached readings are still
  served until they expire, and destination information is unaffected. An expired live reading is never shown as
  current, and a missing one is never shown as quiet.

## 7. Operations

* Usage and budget: `GET /internal/admin/besttime/usage` (admin).
* Reconciliation: `POST /internal/admin/besttime/reconcile` stores the provider balance next to the ledger. BestTime
  updates the balance with a delay of seconds to minutes; compare after a quiet period.
* Unresolved calls: see "Unresolved paid calls" below.
* Real requests in development: only `backend/scripts/besttime_coverage.py` (sequential, hard cap per run, coordinator
  only). Never in CI; automated tests use `service.set_client()` fakes and synthetic fixtures with the real schema.
* Load / workload tests: `scripts/besttime_workload_sim.py` (real API + DB, mocked provider, simulated clock) and
  `scripts/besttime_cost_projection.py` (model for 100-100,000 MAU).

### Unresolved paid calls

A call is unresolved when ROVA does not know what it cost. Its `besttime_usage` row has one of these states:

* `status = 'reserved'`: the process died, or the database write of the result or of the completion record failed. A
  reservation is closed only after the paid result has been stored. The `besttime_housekeeping` job later turns it into
  `status = 'unknown'`, `failure_reason = 'reservation_expired'`.
* `status = 'unknown'` with `failure_reason` `timeout`, `network` or `internal`: a timeout or transport error after the
  request was sent, a cancellation, or an unexpected exception during the call.

While a call is unresolved it counts its reserved credits against the daily and monthly caps, and ROVA sends no further
paid call for that venue (`reason: provider_outage`; cached and typical data are still served). This holds across
restarts and does not expire. A call may have been charged, so nothing retries it automatically. Calls known to be free
(not sent, 401/403, 429, 5xx) and billed calls that returned an error (for example a malformed response) are not
unresolved: they keep the 30-minute cooldown.

Alert on the log events `besttime_completion_write_failed`, `besttime_outcome_unknown` and `besttime_budget_alert`. Also, the hourly `besttime_housekeeping` job logs `besttime_unreconciled_holds` (warning, `held=N`) while any call with an undetermined charge is no longer in flight. Alert on that line: each such row keeps its venue on cached data until it is resolved below.
To recover:

1. Repair the database or provider connectivity fault first.
2. List the unresolved calls: `python scripts/besttime_reconcile.py list`. Rows younger than 10 minutes may still be in flight.
3. Find out what was charged. Compare the BestTime dashboard or the free balance read
   (`POST /internal/admin/besttime/reconcile`) with the ledger totals for the period. BestTime updates the balance with
   a delay, so compare after a quiet period.
4. Record it: `python scripts/besttime_reconcile.py resolve <id> --credits N`, where `N` is the confirmed charge, from 0
   to the reserved amount. **If you cannot tell, use the reserved amount.** This releases the venue; the next user demand
   may then call the provider once, within every cap.

Do not edit or delete ledger rows by hand: that loses the audit trail and can release a charged call's budget.

## 8. Open provider questions

Final draft for founder review: `BESTTIME_CLARIFICATION_EMAIL.md` (not sent). Billing reconciliation and the
behaviour that differs from the documentation: `SPRINT2_REPORT.md` § 2. Android: `KIRO_LOCAL_PROMPT_0.8.0.md`.
Catalogue backup and restore: `../DATABASE_RESTORE.md`. BestTime unavailability never removes or hides a ROVA venue.

## 9. Sprint 4 changes (implemented on branch, not merged)

Rules and results: `docs/backend/crowd-intelligence/SPRINT4_REPORT.md` (sections 3 to 6). Decision: ADR-B034
(`docs/ARCHITECTURE_DECISIONS.md`). Cost projection: `docs/backend/INFRASTRUCTURE_COST_POLICY.md` § 14.4.

* Typical-week fallback inside an `unavailable` condition (`typical`), labelled as a usual pattern, never as live.
* `typically_closed` from the cached week when no provider reading is unexpired.
* 30-minute backoff after a failed live call; unsupported venues retried only when their query changes.
* Quiet Nearby: cache first, at most three enrichment slots and 12 credits per request, one provider run per origin per hour,
  `fetch=cache` for carousel pages. The slot rule is approved by the founder (S4-D1, 2026-12-27).
