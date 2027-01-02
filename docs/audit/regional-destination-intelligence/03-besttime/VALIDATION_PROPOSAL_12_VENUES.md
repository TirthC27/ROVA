# BestTime controlled validation: final 12-venue proposal — NOT EXECUTED

Status: **proposal for founder approval. Nothing here has been run.** Prepared 2026-12-31 on `main` at `63bcb0e`.
No BestTime endpoint was called and no credit was used to prepare it. This document supersedes the sample in section 2
of `CONTROLLED_VALIDATION_PLAN.md`. The preconditions (P1 to P8), procedure, stop rules (S1 to S8) and options (O1 to
O4) of that plan still apply unless changed below.

## 1. Why the sample changed

The first sample was chosen before the launch shortlist existed (precondition P9 of the plan). It included five
records outside the provisional wave A: Phoenix Market City (wave C), ISKCON Bengaluru (wave B), Shaniwar Wada and
Sinhagad Fort (Pune, wave B), and it covered no shopping area, market or promenade. This proposal keeps the six wave A
records of the first sample and replaces the other six with wave A records of the types ROVA actually plans to show.

The 54 wave A destinations are provisional validation candidates. This sample tests destination **types** and
matching risks; it does not finalise any destination.

| Kept from the first sample | Replaced | Replacement |
|---|---|---|
| Juhu Beach, Cubbon Park, Lalbagh Botanical Gardens, CSMVS, Gateway of India, Bangalore Palace | Phoenix Market City, Palladium | Garuda Mall (one mall is enough for the best-case type) |
| | Visvesvaraya Museum | Crawford Market (market) |
| | ISKCON Bengaluru | Shri Doddabasavanna Temple (temple; tests disagreement D2) |
| | Shaniwar Wada, Sinhagad Fort | Haji Ali Dargah (religious, Devanagari-only name), Marine Drive (promenade, point only) |
| | (new type) | V. V. Puram Food Street (food and shopping street, point only) |

Lost by the change: a Pune baseline, a hill fort and a region-only address (about half of eligible Maharashtra
records have no locality, `CONTROLLED_VALIDATION_PLAN.md` §2 #12). These move to option O5 below.

## 2. Final sample (exact identities)

All ids are catalogue ids from `rova_catalogue_2026-12-26.dump`, read from the audit's inventory (VERIFIED). The name
is the exact catalogue name the coverage script matches on (`backend/scripts/besttime_coverage.py:33-47` picks the
largest record with that name, category and region). "Address ROVA will send" is built by `build_query`
(`backend/app/domains/crowds/besttime/matching.py:320-331`, STATICALLY VERIFIED) as locality, admin region and country
name, with duplicates dropped. The locality is VERIFIED from the inventory; the admin region and country values are
assumed to be "Maharashtra"/"Karnataka" and "India" and must be read from the restored database before the run.

| Batch | # | Shortlist id | Catalogue id | OSM ref | Exact catalogue name | Category | Cluster | Boundary | Address ROVA will send | Type question | Prior likelihood (HYPOTHESIS) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 1 | RB-013 | `5310c87d-80fe-4efd-9d8d-8b80170e8800` | way/206808196 | Chhatrapati Shivaji Maharaj Vastu Sangrahalaya | museum | MUM-SOUTH | polygon, 2,028 m² | Mumbai, Maharashtra, India | Best-case type; Mumbai baseline | Likely |
| A | 2 | RB-032 | `b21b444c-265c-43ae-a3a7-4bce813e57df` | way/111997549 | Garuda Mall | shopping_mall | BLR-CENTRAL | polygon, 6,946 m² | Bengaluru Central City Corporation, Karnataka, India | Best-case type; do corporation names geocode? | Likely |
| A | 3 | RB-007 | `9828d4bf-a459-4e5a-acd9-8db97aa274af` | way/151253238 | Juhu Beach | beach | MUM-BANDRA-JUHU | polygon, 197,938 m² (larger of two records) | Mumbai, Maharashtra, India | Weakest type (0 of 4 beaches in ROVA's earlier probes) | Unlikely |
| A | 4 | RB-031 | `5af48f30-323e-4953-8bb7-cd4489cf9b62` | way/22895320 | Cubbon Park | park | BLR-CENTRAL | polygon, 609,635 m² | Bengaluru Central City Corporation, Karnataka, India | Large open park; where is the provider point? | Uncertain |
| B | 5 | RB-016 | `985cc0ba-0432-48f9-9f5f-de9e14843e97` | way/28845634 | Gateway of India - गेटवे ऑफ इंडिया | monument | MUM-SOUTH | polygon, 699 m² | Mumbai, Maharashtra, India | Open tourist attraction; bilingual name | Not rated |
| B | 6 | RB-030 | `fd6ef903-93a8-4f06-a1f1-dc9a9af709e3` | way/143384387 | Bangalore Palace | castle (palace) | BLR-CENTRAL | polygon, 3,031 m² | Bengaluru West City Corporation, Karnataka, India | Ticketed heritage | Not rated |
| B | 7 | RB-028 | `21cf5b88-e3f1-4ece-b22c-7885bdc6a114` | node/674769829 | हाजी अली दर्गा | religious_site (mosque) | MUM-SOUTH | none (point) | Mumbai, Maharashtra, India | Religious site; name with no Latin form | Uncertain (D2) |
| B | 8 | RB-051 | `6bb6fa75-d4c8-4b36-8f9b-384c6e1df66f` | way/299877334 | Shri Doddabasavanna Temple | religious_site (temple) | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | polygon, 2,116 m² | Bengaluru West City Corporation, Karnataka, India | Major temple (D2) | Uncertain (D2) |
| C | 9 | RB-014 | `92ae96cf-fa63-446a-90c5-1055e36146c1` | way/49001325 | Crawford Market | market | MUM-SOUTH | polygon, 22,346 m² | Mumbai, Maharashtra, India | Market / shopping area | Not rated |
| C | 10 | RB-054 | `69c9485e-c5fa-4b92-bc1c-5e890ed4c9ca` | node/11708776949 | V. V. Puram Food Street | tourist_attraction | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | none (point) | Bengaluru Central City Corporation, Karnataka, India | Street-type place; no area value expected | Not rated |
| C | 11 | RB-020 | `4e026600-6b13-4c0b-8bef-5c66181a2514` | node/4583583498 | Marine Drive | tourist_attraction | MUM-SOUTH | none (point) | Mumbai, Maharashtra, India | Linear promenade | Not rated |
| C | 12 | RB-048 | `9cc71a22-f989-4429-87a5-b12b89a3f5d2` | way/15802464 | Lalbagh Botanical Gardens | park (garden) | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | polygon, 910,060 m² | Bengaluru Central City Corporation, Karnataka, India | Second large park; ticketed garden | Uncertain |

Balance: 6 Mumbai and 6 Bengaluru; 4 of the 4 wave A clusters; 12 types. Church Street, MG Road and Colaba Causeway
have no catalogue record, so no shopping street of that kind can be tested until a record exists (VERIFIED, no record).

Record-level cautions (VERIFIED from the inventory):

* Juhu Beach has a second, smaller record (`8cbcf38d-98d2-4aa5-82c8-66b167895bb2`). Only the larger one is in the
  sample; option O1 tests the duplicate.
* Cubbon Park is in duplicate-candidate group DUP0014 and Haji Ali is flagged as a possible parent-child relation.
  Confirm before the run that the script resolves to the ids above.
* Haji Ali and Shri Doddabasavanna Temple are excluded from first-party contribution (sensitive sites). A BestTime
  forecast is aggregated provider data and does not change that rule.
* Haji Ali, V. V. Puram Food Street and Marine Drive are points with no polygon. Stop rule S5 applies as "a person
  judges the provider venue is not the intended place"; record the distance from the catalogue point.

## 3. Proposed API operations per venue

Through the existing production path only (`service.ensure_fresh`, trigger `coverage_test`, per
`CONTROLLED_VALIDATION_PLAN.md` §3). No other endpoint.

| Step | Operation | Condition | Credits (ROVA observation, `CREDIT_CONSUMPTION_MATRIX.md`) |
|---|---|---|---|
| 1 | New forecast by name and address | Always, once | 2 if forecast returned; 1 if not forecastable; 1 if timed out (observed once) |
| 2 | Live request | Only if step 1 matched **and** the returned week does not show the venue closed at that hour | 1 with live data or when closed; observed 0 when open without live data |
| – | Typical-week refresh, query endpoints, Venue Search, Venue Filter | Not used | 0 |

Plus the balance read before the run and after each batch (4 reads), which ROVA observed as free and BestTime does not
document (precondition P2).

## 4. Expected calls and maximum credits

| Batch | Forecast calls | Live calls (max) | Max credits | Cumulative cap (`--max-forecast`) | Suggested time (IST, weekday) |
|---|---:|---:|---:|---:|---|
| A | 4 | 4 | 12 | 12 | 11:00–13:00 |
| B | 4 | 4 | 12 | 24 | 11:00–13:00 |
| C | 4 | 4 | 12 | 36 | 17:00–19:00 (market, food street and promenade activity; the live call is skipped automatically if the forecast shows the venue closed) |
| **Total** | **12** | **≤ 12** | **≤ 36** | 36 | |

Minimum: 12 credits (every venue unforecastable, no live call). Query credits: 0. At the list rates quoted in
`CONTROLLED_VALIDATION_PLAN.md` §4, at most $1.44 (Basic Usage rate) or $0.32 (Pro Usage rate), before monthly fees,
and nothing while free credits remain (ESTIMATED from DOCUMENTED list prices; the account's current balance and plan
are not verified).

ROVA process limits for the run (precondition P6, unchanged): forecast daily and monthly 36, query 0, total monthly 36,
proactive live off. The ledger refuses any call above the cap before sending it.

## 5. Stopping conditions

S1 to S8 of `CONTROLLED_VALIDATION_PLAN.md` §5 apply unchanged. Summary:

| # | Stop when |
|---|---|
| S1 | The balance read fails, or the key is not valid and active |
| S2 | Any HTTP 401, 403 or 429 |
| S3 | Two timeouts or server errors, or any reservation with an unknown outcome |
| S4 | The provider balance moves more than 2 credits beyond the ledger's batch total, or in an unexplained way |
| S5 | A matched venue is not the intended place (polygon records: provider point more than 300 m outside the boundary) |
| S6 | Batch A matches 0 of 4: report coverage as poor and stop; B and C need a new decision |
| S7 | The ledger reaches the cap |
| S8 | Any key, BestTime venue id or raw payload appears in a log, terminal output or output file |

Added for this sample:

| # | Stop when |
|---|---|
| S9 | The script resolves any name to a catalogue id other than the one in section 2 |
| S10 | Batch A and batch B together match fewer than 2 of 8: stop before batch C and report, because the remaining types are rated lower |

## 6. Options (separate approval each; not in the 36)

O1 to O4 of the first plan are unchanged (Juhu duplicate 2 credits; locations catalogue 0 per docs; Venue Filter with
an explicit `limit` of 20; monsoon waterfall run 9). Added:

| Option | Venue | Max credits | Question |
|---|---|---:|---|
| O5 | Sinhagad Fort, `d5adca13-dcbd-44dd-b165-fb783737dea5` (RB-092, wave B), address "Maharashtra, India" | 3 | Region-only address, hill fort, Pune baseline |

## 7. What the results decide

| Result | Decision it informs |
|---|---|
| Matched or not, per type | Which categories can carry a crowd label at launch; `DESTINATION_TYPE_FEASIBILITY.md` |
| Provider point versus boundary (Juhu, Cubbon, Lalbagh, Crawford) | Whether one provider venue may stand for a large place |
| Live available at that hour (yes/no) | Whether live-data plans are worth paying for (cost model, `08-costs/`) |
| Credits per call versus ROVA's observations | Cost symbols in `CREDIT_CONSUMPTION_MATRIX.md` |

One run shows availability on one day; BestTime states availability can change (`CACHING_AND_USAGE_RIGHTS.md`).

## 8. Approvals needed before running

1. Written approval of the 36-credit cap (P1) and of the free balance reads (P2).
2. Decision P8: keep or destroy the resulting BestTime venue ids after the run.
3. Preferably, BestTime's answers to `PROVIDER_CLARIFICATION_EMAIL_DRAFT.md` on retention of venue ids and forecasts,
   so P8 can be decided on stated terms.
