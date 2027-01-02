# Opening hours audit

Agent G. Question: can OpenStreetMap-derived hours support the claims the app makes today? **No, not as "verified".** They can be shown as community-maintained, with source and date, after review for the launch set.

## 1. Pipeline (STATICALLY VERIFIED)

| Step | Behaviour | Evidence |
|---|---|---|
| Parse | Strict subset. Weekday rules and `24/7` only; anything with months, public holidays, sunrise/sunset or irregular spacing returns nothing | `backend/app/domains/discovery/osm_ingestion.py:27-75` |
| Store | Parsed value with `hours_verified_at = now()` at import. No person reviews it. The date is re-stamped whenever the record's content changes | `discovery/venues/upsert.py:211-212, 266-292` |
| Serve | `status = "verified"` whenever hours and that date exist; `open_now` computed in the venue time zone; public holidays ignored | `discovery/service.py:224-249` |
| Recommend | Quiet Nearby drops places whose hours say closed, and adds the reason "Open now (verified hours)" | `crowds/quiet.py:82-84, 144`; same on `origin/backend/perf-batch3` (`discovery/service.py` `open_now`) |
| Android | Uses `open_now` only when `verified`. Shows weekly hours, "Open now" or "Closed now" and "Source: OpenStreetMap" inside the information dialog. No date, no holiday caveat. Unknown hours: the card is omitted | `core/network/.../DiscoveryMappers.kt:69-80`; `feature/destination/DestinationScreen.kt:327-328, 440-458` |

The current Quiet Nearby screens do not render the reason text "Open now (verified hours)" (no use of `reasons` in the screen files), but the API sends it.

**FINDING-1006 is confirmed on `main`** and not fixed on `perf-batch3`.

A preserved path exists for curated hours: the upsert keeps hours whose `hours_source_id` is not the OSM source (`venues/upsert.py:270-275`). There is no API to write them.

## 2. What the launch geography contains (VERIFIED from the dump)

Scope: the 5,491 inventory records (Maharashtra, Bengaluru city and district).

| Class | Records | Note |
|---|---|---|
| Verified by a person | **0** | Nothing records a review |
| Community-maintained (parsed OSM) | 433 | 321 are parks, 43 malls, 21 museums. 85 are `24/7`. 182 sit on OSM objects last edited in 2023 or earlier (object edit date, not an hours check date) |
| Unverified (raw text the parser rejects) | 147 | 60 sunrise/sunset, 30 split ranges with a space after the comma, 10 with public-holiday rules, 47 other |
| Seasonal | 0 usable | The parser cannot represent seasons; such values become unknown |
| Unknown | 4,911 | No `opening_hours` tag stored |
| Temporary closures | 0 | No column anywhere |

Shortlist: parsed hours exist for 10 of 51 existing wave-A records, 15 of 103 in A plus B, 24 of 170 overall.

## 3. Parser behaviour (SIMULATED: the repository function run alone, `agent-g/hours_probe.py`)

| Input | Result |
|---|---|
| `24/7` | 00:00 to 23:59 every day, so "closed" during the minute 23:59 |
| `Tu-Su 10:15-18:00` | parsed; Monday closed |
| `Mo-Su 07:00-12:30, 17:00-20:30` | rejected (space after comma); unknown |
| `Mo-Su 10:00-18:00; PH off` | rejected; unknown |
| `Mo-Su 10:00-18:00; Jun 01-Sep 30 off` | rejected; unknown |
| `sunrise-sunset`, `Oct-May: 06:00-18:00` | rejected; unknown |

Rejecting is the safe direction for display. It is less safe for recommendations: unknown hours never exclude a place, so a park with split morning and evening hours (P L Deshpande Garden, Sankey Tank Park) or Sri Gavigangadhareshwara Temple can be suggested while shut (STATICALLY VERIFIED logic; the hours themselves are unchecked OSM text).

Accepted values carry no holiday rule, so "Open now" can be wrong on public holidays, festival days, election days and monsoon closures (HYPOTHESIS for how often).

## 4. Can OSM support the UI claims?

| Claim | Supportable? | Condition |
|---|---|---|
| "Verified" hours | No | OSM has no verification step. `check_date:opening_hours` records when a mapper last checked (S13), and ROVA does not store it (STATICALLY VERIFIED: not in `venues/classify.py` outputs) |
| "Open now" / "Closed now" | Only as an estimate | Reviewed hours, or wording such as "Listed hours (OpenStreetMap, checked <date>)" |
| Weekly hours list | Yes, as community data | Source, date and "may differ on holidays" |
| Excluding closed places from alternatives | Acceptable with reviewed hours | Otherwise a wrong tag removes a good alternative or keeps a shut one |

## 5. Recommended states

| State | Meaning | Show | Open/closed claim |
|---|---|---|---|
| Verified | A person checked an official or on-site source; date and source recorded | hours, source, checked date | yes, "unless there is a holiday or closure" |
| Community-maintained | OSM value, unreviewed | hours labelled "from OpenStreetMap, not confirmed" | no |
| Unverified | Raw text not parsed | nothing, or "hours not confirmed" | no |
| Seasonal | Differs by season | dated range, once the model supports it; until then unknown | only inside a reviewed range |
| Unknown | No information | "Opening hours unknown" (the string exists, `destination_hours_unknown`, but the card is currently hidden) | no |
| Temporarily closed | Known closure | a closed notice; today only deactivation is possible | "closed" |

Moving "community-maintained" out of `verified` changes what users see (the hours card disappears or gains a caveat). The contract enum has only `verified` and `unknown` (`contracts/openapi.yaml`, `OpeningHours.status`), so a third value is a contract change. Decision for the product owner; no change made. The smallest option without a contract change is for the server to send `unknown` for unreviewed imports.

## 6. Launch procedure (no code needed to prepare)

For each wave-A destination, record: hours, source (official page, signboard photo, phone call), date, and reviewer. Re-check quarterly and before the monsoon and major festivals. Where no reliable source exists, publish unknown. Parks and public promenades often have gate hours, so do not assume they are always open.

## 7. External source

| Id | Title | Publisher | URL | Accessed | Claim | Limitations |
|---|---|---|---|---|---|---|
| S13 | Key:opening_hours | OpenStreetMap Wiki | https://wiki.openstreetmap.org/wiki/Key:opening_hours | 2026-12-31 | Syntax allows complex rules; `check_date:opening_hours` and `source:opening_hours` record checking and source | Community wiki. Content was rephrased for compliance with licensing restrictions |
