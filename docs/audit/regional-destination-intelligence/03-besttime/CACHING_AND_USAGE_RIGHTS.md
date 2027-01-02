# BestTime caching, retention and usage rights (Agent C)

This is a reading of BestTime's public pages as fetched on 2026-12-31, set against what ROVA's code does. It is not
legal advice. No provider was contacted. Source ids (SRC-1 to SRC-5) are defined in `OFFICIAL_CAPABILITIES.md`,
section 1.

## 1. What BestTime's public terms and documentation say

| Topic | Provider text (paraphrased; § numbers from SRC-3) | Class |
|---|---|---|
| Commercial use | API data may be used in commercial applications when it is presented to end users as part of a functional user interface (§ 5) | DOCUMENTED |
| Redistribution | Redistributing, reselling, sublicensing, or making the raw or analysed data available for profit as a standalone product or on a data marketplace is prohibited without prior written permission (§ 5) | DOCUMENTED |
| Copying the Service | Users agree not to reproduce, duplicate, copy, sell, resell or exploit any portion of the Service, use of it, or access to it without express written permission (§ 7) | DOCUMENTED. Whether a server-side cache of API responses counts as "duplicating a portion of the Service" is not stated |
| Nature of data | Aggregated, anonymised signals from third parties; relative percentages, not visitor counts; availability per venue not guaranteed and may change (§ 6) | DOCUMENTED |
| Cancellation | On cancellation the account's content becomes inaccessible at once and is deleted from BestTime's systems and backups within 30 days (§ 3) | DOCUMENTED. This concerns BestTime's copy of the account content; it says nothing about copies held by the customer |
| Price changes | 30 days' notice (§ 4) | DOCUMENTED |
| Server-side caching duration | Not addressed in the terms, the API reference or the pricing page | UNKNOWN |
| Retention of forecasts, live readings, venue ids | Not addressed | UNKNOWN |
| Attribution | No attribution requirement found on any page fetched | UNKNOWN (none found) |
| Internal analysis, comparison with first-party data, model training | Not addressed | UNKNOWN |
| Display to many users of one fetched result | Not addressed directly. § 5 permits presenting data to end users; the API reference recommends querying a stored forecast "as often as needed" between refreshes (docs L104-110) | UNKNOWN (no explicit permission or prohibition) |

Operational guidance in the API reference, which describes freshness rather than rights:

* Forecasts describe a typical week and should be refreshed every 2-4 weeks (docs L94).
* Live data "must be refreshed every clock hour" (docs L95).
* Venue Filter returns cached data never older than a month (docs L96).
* BestTime's own CDN may serve cached responses at no credit cost on Pro plans (SRC-2).

These statements show how BestTime expects its data to age. They do not grant ROVA a right to cache for those
periods. HYPOTHESIS that BestTime would accept caching within these windows; REQUIRES AUTHORISED PROVIDER VALIDATION.

## 2. What ROVA stores, for how long, and who sees it (`main`)

| Data | Table and fields | Kept for | Shown to | Leaves ROVA? | Code | Class |
|---|---|---|---|---|---|---|
| BestTime venue id | `besttime_venues.venue_id`, `besttime_venue_mappings.besttime_venue_id`, `candidate_venue_id` | indefinitely; deleted only with the ROVA destination (CASCADE) | not in API responses | no | `backend/app/domains/crowds/besttime/models.py:49-112` | STATICALLY VERIFIED |
| Venue metadata: provider name, address, point, timezone, types, dwell times | `besttime_venues` | indefinitely, overwritten by the next forecast | dwell time in the typical-week response | no | `service.py:470-495`; `read.py:239` | STATICALLY VERIFIED |
| Ratings, reviews, price level, raw payloads | not stored | – | – | – | `models.py:1-10` (docstring); `service.py:470-495` | STATICALLY VERIFIED |
| Typical week (normalised hours, busy/quiet/peak hours, opening periods) | `besttime_venues.week` | refreshed at 14 days (7 if hot); labelled stale at 35; cleared 60 days after the last fetch | every user who asks about that destination | no | `config.py:115-118`; `service.py:1094-1098` | STATICALLY VERIFIED |
| Last live reading | `besttime_venues.live` | valid to the end of the local hour (≤ 60 min; closed ≤ 12 h; no-data cooldown 24 h); cleared one day after expiry | every user during that window | no | `service.py:498-538`, `1089-1093` | STATICALLY VERIFIED |
| Match evidence (score, reasons, checks, query sent) | `besttime_venue_mappings` | indefinitely | no | no | `models.py:82-112` | STATICALLY VERIFIED |
| Credit ledger | `besttime_usage`, counters, alerts, balance snapshots | indefinitely; no user id or IP | admin only | no | `models.py:115-193` | STATICALLY VERIFIED |
| Demand counts per destination per day | `besttime_demand_daily` | 90 days | no | no | `service.py:1099` | STATICALLY VERIFIED |
| Open-data export | exporter reads no `besttime_*` table; the CI validator rejects any "besttime" text | – | – | **no** | `docs/backend/besttime/README.md:124-127`; `backend/app/domains/discovery/venues/open_data.py:9` | DOCUMENTED (ROVA) + STATICALLY VERIFIED (exporter docstring) |
| Catalogue dump and backups | no `besttime_*` table, no venue id | – | – | no | `docs/backend/DATABASE_RESTORE.md:21`, `51` | DOCUMENTED (ROVA) |

Attribution: every response that contains BestTime data carries the data source
"Foot traffic data: BestTime.app (relative busyness, not visitor counts)", licence label
"BestTime.app API terms (display in app only; no redistribution)", and a link to `https://besttime.app/terms`
(`service.py:60-68`; `router.py:205`, `250`, `294`, `520-521`; `discovery/service.py:303-306`). STATICALLY
VERIFIED. This exceeds what the terms require, since they require nothing found.

## 3. Assessment

| Question | Answer | Class |
|---|---|---|
| Is showing cached BestTime data to many ROVA users inside the app permitted? | Consistent with § 5 (display in a functional UI). Neither permitted nor forbidden explicitly for a shared cache | HYPOTHESIS (permitted); REQUIRES AUTHORISED PROVIDER VALIDATION |
| Is ROVA's live cache (≤ 1 hour) within BestTime's guidance? | It matches the documented hourly live refresh (docs L95) | DOCUMENTED (guidance) / STATICALLY VERIFIED (code) |
| Is ROVA's typical-week cache within BestTime's guidance? | Refresh at 14 days fits "every 2-4 weeks", but today nothing triggers the refresh from Android (BT-002), so in practice the week ages to 35 days (stale) and 60 days (deleted). A 35-60-day-old week is outside the 2-4-week guidance | STATICALLY VERIFIED |
| May ROVA keep venue ids and metadata indefinitely? | Not addressed by BestTime. ROVA keeps them indefinitely | UNKNOWN |
| What happens to stored data if ROVA cancels? | BestTime deletes its account content within 30 days (§ 3). Whether ROVA must then delete its copies is not stated | UNKNOWN |
| Does any ROVA path redistribute BestTime data? | No export path found; open data and catalogue dumps exclude it | STATICALLY VERIFIED (paths reviewed in section 2) |
| May BestTime data be used to calibrate or train ROVA's first-party crowd models? | Not addressed. ROVA does not do this today (`docs/backend/besttime/README.md:122-123`: "No archive, no history, no ML use") | UNKNOWN |
| Is attribution required? | None found | UNKNOWN |

`docs/BLOCKERS.md:158` (S4-B4) keeps retention, storage and commercial-use clarification open, and the clarification
e-mail is still unsent (`docs/backend/besttime/SPRINT2_REPORT.md:14`). This audit confirms that the public pages fetched
on 2026-12-31 still do not answer those questions.

## 4. Questions that still need a written answer from BestTime

The existing draft `docs/backend/besttime/BESTTIME_CLARIFICATION_EMAIL.md` already asks questions 1-9 below in
substance. Two items should be added for the regional launch:

1. Server-side shared cache: typical week for up to 14 days (worst case 35), live reading until the end of the hour.
2. Retention periods for the normalised week, the last live reading, venue ids and venue metadata, including in
   private backups and after cancellation.
3. Attribution wording and link, if any.
4. Internal comparison with ROVA's own anonymous observations; model training.
5. Credit cost of: refresh by venue id; live without live data; 401, 403, 429 and 400 responses; a request the
   client timed out on; `GET /keys`.
6. Which plans include live data after the free credits, and whether free credits expire.
7. Whether a query week within one day of a forecast is free.
8. Venue Filter rate: 1 credit per venue or 1 per 10 venues for this account.
9. Pro Venues: whether a venue that cannot be forecast uses one of the tier's monthly venue slots.
10. **New:** coverage of Indian venues, and whether a city-level coverage indication exists for Mumbai, Pune and
    Bengaluru (the countries page only lists India).
11. **New:** whether the provider point for a large open place (a beach or a 60-90 ha park) represents the whole place
    or one entrance.

## 5. Conservative rule until answered (no change made)

ROVA's current behaviour already matches a restrictive reading: data only displayed inside the app, labelled with its
source and meaning, never exported, live kept ≤ 1 hour, weeks deleted after 60 days, no history, no training. The only
open gaps this audit found are the indefinite retention of venue ids and metadata, and the 35-60-day effective age of
typical weeks caused by BT-002. Changing either is a product and legal decision for the founder; this audit makes no
change.
