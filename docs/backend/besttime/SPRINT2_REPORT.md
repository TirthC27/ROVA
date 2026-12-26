# Sprint 2 report: BestTime integration

Date 2026-12-26. Branch `backend/sprint2-besttime`. Contract 0.8.0 (additive). Environment: Kiro Cloud sandbox,
not production hardware. Operations and configuration: `README.md`. Cost policy: `../INFRASTRUCTURE_COST_POLICY.md`
§ 4, § 9, § 11, § 14.1, § 16.2.

**Status: partially completed.** The integration, the controls and the tests are done and verified. Real requests ran
inside the approved allowance, and the 100-MAU workload was validated with a mocked provider. Four items depend on
people outside this sprint: BestTime's written answers on caching, retention and attribution (e-mail drafted, not
sent), the founder's plan and coupon decision before the free credits run out, the Android `fetch=demand` change
(Kiro Local), and a durable backup location. Production behaviour that depends on unconfirmed rights is restricted
(see § 6).

## 1. Implementation summary

| Area | What exists | Where |
|---|---|---|
| Provider adapter | One client: new forecast, refresh by venue id, query week, live, key status, venue lookup. Bounded timeouts (5 s connect, 40 s total), one retry only when the connection never opened, error mapping with a "may have been charged" flag, response validation, keys redacted from errors and the `httpx`/`httpcore` logs | `crowds/besttime/client.py` |
| Week normalization | BestTime's 06:00-05:59 "day" mapped to venue-local calendar days; closed hours null; opening periods; busy/quiet/peak lists; dwell time | `client.parse_week` |
| Venue matching | Query from OSM name + locality + region + country (no geocoding, nothing invented). Validation by distance (size class, boundary radius), name similarity (alt and localized names), BestTime type compatibility, commercial-namesake trap, country. States: unmapped, matched, ambiguous, unsupported, temporarily_unavailable, invalidated. Free alias reuse; unrelated venues cannot share a BestTime id | `matching.py`, `service.py` |
| Storage | 8 `besttime_*` tables (migration 0011, additive, round trip tested) | `models.py` |
| Credit ledger | Advisory-lock reservation before every call; daily, monthly and combined limits per bucket; conservative accounting of unknown outcomes; alerts at 50/75/90/100 %; reconciliation with the free balance endpoint | `credits.py` |
| Shared cache + single flight | PostgreSQL cache shared by all users and processes; one upstream call per (operation, venue) across processes, crash-safe markers | `service.py` |
| Demand gate | Paid calls only for `fetch=demand` (one destination), typical-week demand, and Quiet Nearby (origin + ≤ 3). Lists, bbox, heatmap, search, ingestion: cache only | `router.py`, `engine.conditions_for` |
| Live caching | Until the end of the venue's local clock hour (zoneinfo/DST); closed hours skipped without a request; 24 h live cooldown after 3 open-hour misses | `service.py` |
| Typical week | Arrives with the match (no extra request); refresh on demand after 14 days (7 for hot venues) | `service.py`, `read.py` |
| Failure handling | Circuit breaker, cooldowns, 30-minute outage state, abuse limits per user and IP; discovery unaffected | `service.py` |
| API | `CrowdCondition` (+`provider_live`, `source`, `relative_busyness`, `retrieved_at`), `fetch` parameter, `GET /crowds/typical-week`, heatmap `provider_cells`, attributions, admin usage + reconcile | `contracts/openapi.yaml` 0.8.0 |
| Quiet Nearby | Cached data first, ≤ 3 enrichments, provider levels never compared across venues (`verified_low` only), BestTime attribution added | `quiet.py`, `router.py` |
| Jobs | `besttime_housekeeping` (retention, stale reservations); `besttime_proactive_live` (top-N busiest open hours of hot venues; **disabled**) | `workers/` |
| OpenData isolation | Exporter reads no `besttime_*` table; new test with BestTime data on an exported venue | `tests/test_venue_open_data.py` |
| Tools | Coverage runner (only real-request path), DB workload replay (mocked), cost model | `scripts/besttime_*.py` |

Parallel work: two delegated agents with exclusive write scopes ran at the same time as the coordinator. One built
the adapter and matching modules and their 67 tests, with no network access. The other restored the catalogue. Each
used its own PostgreSQL cluster or port, because the sandbox cannot share one server between concurrent sessions.
The coordinator owned the schema, migration, ledger, service, API, contract, every real BestTime request and all
documentation.

## 2. Credit report

| | Forecast bucket | Query bucket |
|---|---:|---:|
| Starting balance (`GET /keys`, matches the founder's screenshot) | 10,000 | 10,000 |
| Smoke test, 3 Goa venues + 1 US check (cap 10 / 10) | 9 | 1 |
| Coverage sample (30 forecasts, 10 live) | 62 | 0 |
| **Total consumed (provider balance)** | **71** | **1** |
| Remaining (provider balance 2026-12-26 01:59 UTC) | **9,929** | **9,999** |
| Sprint 2 allowance | 100 | 100 |

By operation (measured from the balance and consistent with the documentation): a new forecast costs 2, or 1 when
BestTime cannot forecast the venue; a live call costs 1, even when the venue is closed or has no live data. Both draw
on the forecast bucket. A week query costs 1 from the query bucket, even within a day of a forecast, which
contradicts the documented free window. ROVA's ledger estimated 66 for the sample. The 4-credit difference is
mainly a timeout that the ledger counted conservatively as 2. The `/keys` balance updates within seconds to a
minute. Actual expenditure: **$0**. At Pro Usage list prices the 72 credits would have cost ≈ $0.65.

Credits avoided: all automated, concurrency and load tests used mocks. The 100-concurrent-request test and the
month-long replays would otherwise have cost ≈ 3,000+ credits. Three further real calls were avoided by design:
the closed-hour skip, the typical week arriving with the match, and the cache-only lookups that are free.

## 3. Venue coverage (sample, not a census)

Real ROVA catalogue venues, 31 attempts in 14 countries (Goa first), tested at 01:55 UTC on 2026-12-26.
Venues not found in the catalogue under the expected name cost nothing and are listed separately.

| Country | Tested | Matched | Ambiguous | Unsupported | Outage | Typical week | Live requested / available | Credits | Forecast latency (ms) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| India (5 Goa + Taj Mahal) | 6 | 3 | 0 | 2 | 1 | 3 | 2 / 0 (1 closed) | 12 | 354-19,141 |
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
| **Total** | **31** | **22** | **2** | **6** | **1** | **22** | **10 / 6** | **66 (ledger)** | median 1,002 |

* Matched (all spot-checked, no incorrect match found): Dudhsagar Falls, Chapora Fort, Goa State Museum, Griffith
  Observatory, Multnomah Falls, British Museum, Tower of London, Royal Ontario Museum, Stanley Park, Australian Museum,
  Louvre Abu Dhabi, The Dubai Mall, National Museum of Singapore, Rizal Park, Musée d'Orsay, Jardin du Luxembourg,
  Englischer Garten, Rijksmuseum, Vondelpark, Museo del Prado, Parque del Retiro, Colosseo. Distances 5-323 m.
* Ambiguous (not served, 30-day cooldown, evidence kept): Gardens by the Bay (BestTime type not verifiable),
  Galleria degli Uffizi (BestTime returned a differently named record 71 m away; name similarity 0.43).
* Unsupported (BestTime found no foot-traffic data, HTTP 404): Calangute Beach, Taj Mahal, Bondi Beach, Hyams Beach,
  Pergamonmuseum (closed for renovation), Islamic Arts Museum Malaysia (catalogue name is the Malay
  "Muzium Kesenian Islam Malaysia"). Beaches are the weakest category: 0 of 3 beaches had data (Baga Beach also
  had none in the smoke test).
* Outage: Butterfly Beach hit the client timeout, which was 20 s at the time. Forecasts take up to 19 s, so the
  timeout is now 40 s.
* Live: available at 6 of 10 requests (US, CA, AU, PH, DE, NL). At the other 4 the venue was closed or had no
  live data. One live call (Goa State Museum, closed) was a real charge before the cached opening hours took
  effect. Opening hours now prevent such calls.
* Not in the catalogue under the tested name (0 credits): Batu Caves, Museo Nacional del Prado (found as
  "Museo del Prado"), Fort Santiago, Lodhi Garden, National Museum of Fine Arts (PH), Kinderdijk.
* Not tested because the allowance was reached (credits kept for users): about 18 further venues, mostly lesser-known
  beaches, gorges and parks.
* Limitations: 31 venues. Do not extrapolate to the 1.2 M catalogue. The sample favours popular venues. Goa beaches
  and lesser-known nature sites are under-covered by BestTime. Goa venues often lack a locality, so the address was
  "Goa, India". Live results depend on the local hour of the test.

## 4. Performance

| Measure | Result | Source |
|---|---|---|
| Cached crowd response (API in-process, sandbox) | median 7.4-9.0 ms | DB replay, 600 lookups |
| Uncached response with a mocked provider (ROVA overhead) | median 18-21 ms | DB replay |
| Real forecast latency | median 1.0 s, range 0.35-19.1 s (n = 30) | coverage |
| Real live latency | 268-646 ms (n = 10) | coverage |
| 100 concurrent requests, same uncached venue | 1 forecast + 1 live, all 100 answered | test |
| Concurrent budget test (12 venues, 6-credit limit) | ≤ 6 credits reserved, the rest `budget_limited` | test |
| Cache-hit ratio, 100 MAU (mocked month) | concentrated 41-51 %, dispersed 6 % (first-time matching dominates) | DB replay |
| Provider failures in the sample | 1 timeout (20 s), 0 errors | coverage |

## 5. Financial projections (estimates)

Full table and assumptions: cost policy § 14.1. Pro Usage, no discount, shared cache with demand rules, steady
month:

| MAU | Concentrated credits / $ | Dispersed credits / $ | Naive (no cache) credits / $ |
|---:|---|---|---|
| 100 | 533 / $104 | 1,253 / $110 | 2,220 / $119 |
| 1,000 | 2,760 / $124 | 11,369 / $197 | 22,200 / $262 |
| 10,000 | 11,994 / $201 | 73,727 / $571 | 222,000 / $851 |
| 100,000 | 36,371 / $347 | 404,099 / $1,033 | 2,220,000 / $2,849 |

* Savings against naive requests: 42-98 % of credits, more as concentration and scale grow.
* Incremental hosting cost: ≈ $0, because the work fits the planned host. Storage stays under 1.1 GB/month even
  in the largest dispersed scenario.
* The free credits cover ≈ 8-18 months at 100 MAU (estimate). After that the $99 Pro base fee dominates at low scale.
* The 50 % coupon would roughly halve these figures only if it covers both the base fee and usage, which is
  unconfirmed.
* AWS credits do not pay for BestTime. Plan A and Plan B are identical here.

## 6. Data rights and restrictions applied

The Terms allow use inside the app UI and forbid redistribution or resale. They say nothing on caching, retention,
attribution or internal analysis. Until BestTime answers, ROVA applies these restrictions:

* Normalized values only, overwritten in place, with no history.
* Live data cleared one day after it expires; typical weeks cleared 60 days after the last refresh.
* No ML or analysis use.
* The public OpenData export never contains BestTime data.
* Attribution "Foot traffic data: BestTime.app" is added wherever BestTime data appears.

Historical data: the API documents only typical-week forecasts plus current-hour live data. Nothing historical was
bought, stored or synthesized.

## 7. Tests

* Backend suite: **413 passed**, 0 failed (real PostGIS 3.4.3, 2026-12-26). The BestTime tests are 94: adapter and
  matching 67, service and API 27.
* Lint and format: clean. OpenAPI is regenerated and passes `--check`. The migration round trip is exercised by the
  test harness (downgrade base → upgrade head).
* No real BestTime request runs in tests or CI: tests use `service.set_client()` fakes and synthetic fixtures that
  copy the real schema.

## 8. Outstanding decisions (founder, provider or external)

1. Send, or edit and send, `BESTTIME_CLARIFICATION_EMAIL.md`, which asks about live entitlement, credit costs,
   caching, retention, attribution and internal analysis.
2. Choose a plan before the free credits run out: Pro Usage is recommended (live included); Pro Venues fits only
   if demand stays within about 50 venues a month. Also decide on redeeming the coupon once BestTime confirms its
   scope.
3. Approve any increase of the ROVA credit limits above the Sprint 2 allowance before launch (currently 100/100
   per month).
4. Kiro Local: Android sends `fetch=demand` only from the crowd sheet and the typical-week view, and shows
   attributions (no UI redesign).
5. Provide a durable, authorized location for the ≈ 1.8 GB catalogue dump so future sandboxes restore it instead of
   re-importing 40 GB. Restoring is also required to keep the Sprint 1 venue UUIDs. This sandbox's rebuild produced
   new UUIDs; production must restore from a dump, not re-import.
