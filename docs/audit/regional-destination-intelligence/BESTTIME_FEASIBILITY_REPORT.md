# BestTime feasibility report

Consolidation of Agent C (provider and integration) with Agent H's pricing corrections and the independent review.
Audit date 2026-12-31 (sandbox clock). Base `main` at `63bcb0e`. **No BestTime endpoint was called and no credit was
used.** Sources are listed in `RESEARCH_SOURCES.md`. Costs: `COST_OPTIMISATION_REPORT.md`.

## 1. Answer

ROVA's BestTime integration is well built for caching and single flight, but coverage of the launch regions is
unknown. No Maharashtra or Bengaluru destination has a BestTime mapping or a verified result (VERIFIED absence). The
only India evidence is ROVA's own probe on 2026-12-25 of 6 venues (5 in Goa, 1 in Uttar Pradesh): 3 forecasts, 2 not
forecastable, 1 timeout, and live data for 0 of 2 requests (DOCUMENTED, ROVA record).

Plan on a crowd signal that is mostly **forecast** ("usually quiet at this hour"), with live readings only where
BestTime has them, and "unavailable" everywhere else.

## 2. What BestTime documents

| Topic | Position | Class |
|---|---|---|
| Unit | Busyness relative to the venue's own busiest typical hour (0 to 100 %, live can exceed 100). No visitor counts | DOCUMENTED |
| Cross-venue comparison | Not stated as supported; the unit makes it invalid | DOCUMENTED unit, inference |
| Eligibility | Public business with roughly 100 or more visitors a week | DOCUMENTED |
| Live coverage | "Select high-traffic venues" only | DOCUMENTED |
| Forecast | A typical week from recent weeks; refresh every 2 to 4 weeks. No dated history endpoint | DOCUMENTED / UNAVAILABLE |
| Confidence, sample size, accuracy | None published | DOCUMENTED (absence) |
| Countries | India listed; nothing for Maharashtra or Bengaluru venues | DOCUMENTED (country only) |
| Rate limit | 300 requests a minute | DOCUMENTED |

## 3. Credits and plans

Where the API reference and the pricing page disagree, both values are kept.

| Call | Credits | Note |
|---|---|---|
| New forecast by name and address | 2; 1 if not forecastable | Consistent |
| Refresh by venue id | 1 (pricing page) or 2 (reference; ROVA reserves 2) | Conflict |
| Live | 1; possibly 0 when open with no live data (ROVA inference) | Basic Usage has no live |
| Week query | 1; reference says free within a day of a new forecast, ROVA saw it charged | Conflict |
| Venue Filter | 0.1 or 1 per venue; default limit 5,000 | Never call without an explicit limit |
| 401, 403, 429, 400 | Not documented (ROVA books 401, 403 and 429 as free) | REQUIRES AUTHORISED PROVIDER VALIDATION |

| Plan (USD before tax, pricing page, 2026-12-31) | Price a month | Live |
|---|---|---|
| Basic Usage | $29 minimum, $0.04 a credit | No |
| Pro Usage | $99 + $0.009 (first 10K), $0.006 (10K to 100K), $0.001 (over 100K) | Yes, 1 credit |
| Pro Venues | Ladder by distinct venues per calendar month: $66 (1), $96 (50), $119 (100), $149 (500), $249 (1,000), $399 (5,000), $999 (20,000), $2,999 (100,000) | Included for package venues |
| Enterprise | From $2K | – |

Whether a failed or ambiguous forecast uses a Pro Venues slot, what happens at the limit, and mid-month pro-rating are
not documented. ROVA's account plan, current balance and credit expiry are unknown after the 2026-12-26 key rotation
(last known: 9,929 forecast and 9,999 query credits).

## 4. Destination types

Likelihood of useful coverage. Every entry is HYPOTHESIS until the validation runs.

| Type | Likelihood | Why |
|---|---|---|
| Large shopping malls, museums | Likely | Core venue kinds; museums were the best-evidenced type in ROVA's sample |
| Major temples and other religious sites | **Uncertain** | Never probed. Reclassified from "Likely" by the review (J-31, disagreement D2) |
| City forts and large parks (Shaniwar Wada, Cubbon Park, Lalbagh) | Uncertain | One Goa fort matched; large parks matched abroad; no Indian park probed |
| Waterfalls, lakes, gardens, remote hill forts | Uncertain | Seasonal or weak signal; a typical week may describe the wrong season |
| Promenades, viewpoints | Uncertain to unlikely | No single entrance; one point covers an unknown part |
| Beaches | **Unlikely** | 0 of 4 beach forecasts in ROVA's sample (each charged 1 credit) |
| Small neighbourhood parks | Unlikely | Probably under 100 visitors a week |
| Shopping streets, neighbourhoods | Unsupported as areas | A street is many venue-relative points; averaging them is meaningless |
| Hill stations, caves, peaks | Never requested | Ineligible categories in ROVA's matcher |
| Cafés, restaurants | Likely, but ROVA has no such destinations | A café beside a beach is rejected as the beach's signal (SIMULATED matcher check) |

A correctly named provider point up to 1.5 km away is accepted for large places, and BestTime does not say what area a
venue's signal covers (BT-014). Check the provider point against the boundary during validation.

## 5. Which destinations have or need coverage (brief questions 9 to 11)

* Verified BestTime integration: **none**.
* Require a coverage check: 168 existing shortlisted records (mountain peaks excluded as ineligible), plus the 14 new
  candidates once they have records. `MASTER_DESTINATION_MATRIX.csv` carries the state per row.
* Hardest to represent: beaches, shopping streets, neighbourhoods, hill stations, promenades, viewpoints, small parks.

## 6. Existing integration on `main`

| Behaviour | State | Class |
|---|---|---|
| Disabled by default; needs both keys | Yes | STATICALLY VERIFIED |
| Shared cache: live until the end of the clock hour (≤ 60 min); typical week usable 35 days, deleted at 60 | Yes | STATICALLY VERIFIED |
| Single flight per venue, in process and across processes | Yes | STATICALLY VERIFIED |
| Credit ledger with daily, monthly and total caps | Yes; caps too low for any launch (`COST_OPTIMISATION_REPORT.md`) | STATICALLY VERIFIED |
| Unavailable is never shown as quiet | Yes | STATICALLY VERIFIED |
| Typical week refresh | Only `typical-week?fetch=demand`, which Android never calls. Weeks go stale at 35 days (BT-002) | STATICALLY VERIFIED |
| Duplicate catalogue records | Each can pay its own forecast; the later one ends ambiguous with no data (BT-003) | STATICALLY VERIFIED + SIMULATED |
| Geocoding inputs | 1,978 eligible Maharashtra records would be sent as "name, Maharashtra, India"; Bengaluru uses City Corporation names (BT-004) | VERIFIED counts, HYPOTHESIS effect |
| Anonymous paid demand, in-memory limits, per-process circuit | Present on `main`; fixed on unmerged PRs #11, #13, #14 (BT-008) | STATICALLY VERIFIED |
| Retry of rejected matches | Retried with the same query after 30 days, contrary to ADR-B034 (BT-011) | STATICALLY VERIFIED |
| Mappings | Only in the operational database; a restore or re-import pays again (BT-012) | STATICALLY VERIFIED |

Agent C ran `tests/besttime/test_client.py` and `test_matching.py` without database fixtures: 67 passed. The service
tests need PostGIS and were not run.

## 7. Caching and usage rights

BestTime's terms allow display inside a functional user interface and forbid redistribution. They say nothing about
server-side cache periods, retention, venue ids, attribution, training or showing one result to many users
(DOCUMENTED / UNKNOWN). ROVA's clarification e-mail is drafted and unsent (`docs/BLOCKERS.md`, S4-B4). Showing one
cached observation to many users is HYPOTHESIS until BestTime answers in writing.

Questions to send: shared cache lifetimes; retention of weeks, live readings and venue ids, including after
cancellation; attribution; training and comparison with first-party data; charging of refresh, no-live, 4xx and
timeout calls; live on free credits; Pro Venues slot rules; India venue coverage; what area a venue point represents.

## 8. Controlled validation (not executed)

`03-besttime/CONTROLLED_VALIDATION_PLAN.md`: 12 real records (Phoenix Market City Bengaluru, Cubbon Park, the
Chhatrapati Shivaji Maharaj Vastu Sangrahalaya, Juhu Beach, ISKCON Bengaluru, Bangalore Palace, Gateway of India,
Shaniwar Wada, Lalbagh, the Visvesvaraya Museum, Palladium Mumbai and Sinhagad Fort), at most **36 forecast credits and 0 query credits** (about $1.44 at the Basic rate,
$0 on free credits if they remain). It needs the founder's written approval, verified keys, a disposable database
restored from the dump and ledger limits equal to the cap. Stop rules cover auth errors, rate limits, balance drift
and wrong-place matches.

## 9. Verdicts

| Area | Verdict | Why | Smallest actions to the next level |
|---|---|---|---|
| BestTime integration readiness | **READY WITH CONDITIONS** (code) | Shared cache, single flight and ledger exist | Merge #11, #13, #14; size the ledger caps; choose a plan; obtain written shared-cache permission; refresh typical weeks (BT-002) |
| BestTime coverage verification | **INSUFFICIENT EVIDENCE** | No launch-region venue has been probed | Approve and run the 36-credit validation |

Sources: `03-besttime/`, `08-costs/BESTTIME_COST_MODEL.md`, `11-review/`.
