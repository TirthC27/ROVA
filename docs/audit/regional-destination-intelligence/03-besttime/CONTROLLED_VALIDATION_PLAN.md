# Controlled BestTime validation plan (Agent C) — NOT EXECUTED

Status: **plan only.** Nothing in this document has been run. Running it spends paid BestTime credits and needs the
founder's written approval of the credit allowance (`.kiro/steering/rova-backend-rules.md:67-70`). This workflow
forbids any BestTime call, so it cannot run here.

Purpose: replace the HYPOTHESIS rows in `DESTINATION_TYPE_FEASIBILITY.md` with measured results for a small set of
real Maharashtra and Bengaluru catalogue records, and settle the cost questions in `CREDIT_CONSUMPTION_MATRIX.md`,
for at most **36 forecast-bucket credits and 0 query credits** in the core plan.

## 1. Preconditions (all must hold before the first paid call)

| # | Precondition | Why | Owner |
|---|---|---|---|
| P1 | Founder approves, in writing, a cap of 36 forecast credits (core), plus any option in section 6 separately | Steering rule; credits are paid | founder |
| P2 | Founder approves the free `GET /keys` balance read before and after each batch | It is a BestTime call, needed for reconciliation; ROVA observed it as free (`docs/backend/besttime/README.md:54-55`), BestTime does not document its cost | founder |
| P3 | The rotated keys are confirmed valid and active by that read; the balance is ≥ 100 forecast credits | The keys rotated on 2026-12-26 were never verified (`README.md:60-69`) | operator |
| P4 | The plan is known. If the account is on Basic Usage (no live, SRC-2), run with `--live-max 0` and drop the live questions | Avoid paying for a feature the plan lacks | founder |
| P5 | A disposable local PostgreSQL + PostGIS database restored from the canonical dump with `backend/scripts/restore_catalogue.sh`, so destination ids equal the ones below. Not production, not shared, not a port another workflow uses | Ids and catalogue fields must match this audit | operator |
| P6 | ROVA limits in that process equal the cap: `ROVA_BESTTIME_FORECAST_DAILY_LIMIT=36`, `ROVA_BESTTIME_FORECAST_MONTHLY_LIMIT=36`, `ROVA_BESTTIME_QUERY_DAILY_LIMIT=0`, `ROVA_BESTTIME_QUERY_MONTHLY_LIMIT=0`, `ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT=36`, `ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false` | The ledger blocks anything above the cap before sending (`credits.py:159-203`) | operator |
| P7 | Keys only in the environment of that one process; never printed; shell tracing off | Credential incident of 2026-12-26 | operator |
| P8 | Decision on what happens to the resulting mapping rows (BestTime venue ids) after the run: keep in a private backup, or destroy with the database | Retention rights for venue ids are unknown (`CACHING_AND_USAGE_RIGHTS.md`) | founder |
| P9 | The sample is re-checked against Agent I's launch list, if that list exists by then. Replace a record only with one of the same type and risk | The sample below is chosen for coverage of types and risks, not as the launch list | Agent I / founder |

## 2. Sample (real catalogue records, Phase 0 extract)

Each record costs at most 3 credits: one new forecast (2, or 1 if not forecastable) and one live call (1), the live
call only when the forecast matched and the cached week does not show the venue closed at that hour
(`service.py:941-1008`).

| Batch | # | Destination id | Name (as in the catalogue) | Category | Address ROVA will send | Question it answers |
|---|---|---|---|---|---|---|
| A | 1 | `55e1daa1-d282-4cb0-851e-be0ddf9b1157` | Phoenix Market City | shopping_mall | Bengaluru East City Corporation, Karnataka, India | Best-case type; do corporation names geocode? |
| A | 2 | `5af48f30-323e-4953-8bb7-cd4489cf9b62` | Cubbon Park | park (61 ha) | Bengaluru Central City Corporation, Karnataka, India | Large urban park; where is the provider point? |
| A | 3 | `5310c87d-80fe-4efd-9d8d-8b80170e8800` | Chhatrapati Shivaji Maharaj Vastu Sangrahalaya | museum | Mumbai, Maharashtra, India | Strongest type in the earlier sample; Mumbai baseline |
| A | 4 | `9828d4bf-a459-4e5a-acd9-8db97aa274af` | Juhu Beach (larger of two records) | beach | Mumbai, Maharashtra, India | Weakest type (0 of 4 beaches before) |
| B | 5 | `c14f6955-f03c-4136-978c-cfc87004fd3e` | ISKCON Sri Radha Krishna-Chandra Temple | religious_site | Bengaluru West City Corporation, Karnataka, India | Major temple; long official name versus provider name |
| B | 6 | `fd6ef903-93a8-4f06-a1f1-dc9a9af709e3` | Bangalore Palace | castle (palace) | Bengaluru West City Corporation, Karnataka, India | Heritage, ticketed |
| B | 7 | `985cc0ba-0432-48f9-9f5f-de9e14843e97` | Gateway of India - गेटवे ऑफ इंडिया | monument | Mumbai, Maharashtra, India | Bilingual catalogue name (simulated as fragile, `agent-c/matcher_simulation.json` S1-S2) |
| B | 8 | `47091f24-f546-491f-ae4f-9baa56e77b4f` | Shaniwar Wada | fort | Pune, Maharashtra, India | City fort, Pune baseline |
| C | 9 | `9cc71a22-f989-4429-87a5-b12b89a3f5d2` | Lalbagh Botanical Gardens | park (91 ha) | Bengaluru Central City Corporation, Karnataka, India | Second large park; garden types |
| C | 10 | `7bafe5ad-54d0-4076-81e9-cd05d19c9b18` | Visvesvaraya Industrial and Technology Museum | museum | Bengaluru Central City Corporation, Karnataka, India | Bengaluru museum |
| C | 11 | `3709a023-1289-4ab4-85c9-1826079b6081` | Palladium | shopping_mall | Mumbai, Maharashtra, India | Short, generic name |
| C | 12 | `d5adca13-dcbd-44dd-b165-fb783737dea5` | Sinhagad Fort | fort (38 ha) | Maharashtra, India (no locality) | Region-only address (49 % of eligible Maharashtra records); hill fort |

No waterfall is in the core sample: a December run would describe the dry season only (HYPOTHESIS, see
`DESTINATION_TYPE_FEASIBILITY.md`). Test waterfalls in a monsoon run, if at all.

## 3. Procedure

Use the existing script, which runs the production path (`service.ensure_fresh`, trigger `coverage_test`), checks the
ledger cap before every venue, and writes only ROVA ids and match evidence (`backend/scripts/besttime_coverage.py:1-12`,
`84-88`).

1. Free balance read (P2, P3). Record forecast and query balances. Stop on any failure.
2. Batch A, between 11:00 and 13:00 IST on a weekday (all four are open; live data, if any, is more likely while busy):

   ```bash
   cd backend
   ROVA_BESTTIME_ENABLED=true python scripts/besttime_coverage.py \
     --sample <batch_A.json> --max-forecast 12 --max-query 0 --live-max 4 \
     --out ../docs/audit/regional-destination-intelligence/03-besttime/validation_batch_A.json
   ```

   `batch_A.json` lists each record as `{"country": "IN", "name": "<exact catalogue name>", "category": "<category>",
   "admin_region": "<Maharashtra|Karnataka>"}`. The script picks the largest record with that name, category and region
   (`besttime_coverage.py:33-47`), which is the id in section 2. Do **not** write to
   `docs/backend/besttime/coverage_sample.json`.
3. Wait at least 2 minutes (BestTime's balance lags, `SPRINT2_REPORT.md:83-95`), read the balance again, and
   reconcile: provider delta versus the ledger sum for the batch.
4. Review batch A against the stop rules (section 5). Continue to batch B only if none fired.
5. Repeat for batches B and C with `--max-forecast 24` and then `--max-forecast 36`, `--live-max 4` each. The
   script's cap counts every `coverage_test` row in the ledger, not only the current batch (`besttime_coverage.py:51-63`,
   `84-88`), so the cap must be cumulative.
6. After the run: set `ROVA_BESTTIME_ENABLED` back to unset, carry out decision P8, and keep only the three
   `validation_batch_*.json` files plus a written reconciliation note.

## 4. Expected calls and maximum credits

| Item | Calls | Max credits | Bucket |
|---|---:|---:|---|
| Balance reads (before, and after each batch) | 4 | 0 (ROVA record; not documented) | none |
| New forecasts | 12 | 24 (2 each) | forecast |
| Live calls | ≤ 12 | 12 (1 each; may be 0 when open without live data) | forecast |
| Typical-week refresh, query endpoints, Venue Search, Venue Filter | 0 | 0 | – |
| **Core total** | **≤ 28 billable** | **≤ 36** | forecast |

Minimum if every venue is unforecastable: 12 credits (12 × 1, no live). Calculation.
At list prices this is at most 36 × $0.04 = $1.44 (Basic Usage rate) or 36 × $0.009 = $0.32 (Pro Usage rate),
excluding monthly fees, and $0 while free credits remain. Calculation from SRC-2.

## 5. Stop rules

Stop the run, record why, and ask the founder before any further call when:

| # | Condition |
|---|---|
| S1 | The balance read fails, or the key is not valid and active |
| S2 | Any HTTP 401, 403 or 429 |
| S3 | Two timeouts or server errors in the run, or any reservation left with an unknown outcome |
| S4 | After a batch, the provider's balance moved more than 2 credits beyond the ledger's batch total, or moved in a way the documented costs cannot explain |
| S5 | A `matched` venue whose provider point, checked by a person against the ROVA boundary in the disposable database, is not the intended place, or lies more than 300 m outside the mapped boundary |
| S6 | Batch A gives 0 matched of 4: report coverage as poor and stop; batches B and C need a new decision |
| S7 | The ledger reaches the cap (the script stops itself, `besttime_coverage.py:84-88`) |
| S8 | Any BestTime key, venue id or raw payload appears in a log, terminal output or output file |

## 6. Options (separate approval each; not part of the 36)

| Option | Calls | Max credits | Question |
|---|---|---:|---|
| O1 Duplicate record | new forecast for the second Juhu Beach record `8cbcf38d-98d2-4aa5-82c8-66b167895bb2` | 2 (no live: it should end `ambiguous`, `provider_venue_shared`) | Confirms BT-003 on real data |
| O2 Locations catalogue | `GET /locations/countries?q=india` and `/locations/cities/india/...` | 0 per docs (docs L2575) | Whether BestTime lists Mumbai, Pune, Bengaluru |
| O3 Venue Filter around one candidate | one call, `lat`/`lng` of Cubbon Park, `radius` 1,500, `limit` **20**, `own_venues_only` 0 | 20 (pricing rate, 1 per venue) or 2 (reference rate) | Which nearby venues BestTime already has. Never call without an explicit `limit`: the default is 5,000 (docs L2199-2200) |
| O4 Monsoon waterfall run | 2-3 waterfalls with a locality, in July or August | 9 | Seasonal coverage |

## 7. Outputs and how they feed later work

| Output | Feeds |
|---|---|
| Match state, distance, name similarity, provider type per record | `DESTINATION_TYPE_FEASIBILITY.md` likelihood column; Agent I seeding |
| Typical week returned (yes/no) and live availability at that hour | Agent E (crowd reliability); live availability for one hour is not a coverage census |
| Credits per call versus documented costs; balance reconciliation | `CREDIT_CONSUMPTION_MATRIX.md` symbols `c_nolive`, `c_timeout`; Agent H |
| Whether corporation-name and region-only addresses geocode | BT-004; catalogue address fields (Agent A) |
| Provider point versus boundary for Cubbon Park, Lalbagh, Juhu Beach, Sinhagad Fort | Whether a provider venue stands for the whole place (brief, section 12) |

A single run shows coverage on one day. BestTime states that availability can change over time (SRC-3 § 6).
