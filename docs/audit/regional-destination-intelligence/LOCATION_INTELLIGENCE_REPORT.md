# Location intelligence report

Consolidation of Agent D (with Agent A's geospatial database audit) and the independent review. Audit date 2026-12-31
(sandbox clock). Base `main` at `63bcb0e`. No device, emulator, database or real user location was used; **no accuracy
or battery figure was measured**.

## 1. Answer

Foreground discovery works. The opt-in background venue presence is implemented end to end but has never run on a
physical device (B-35), and nothing consumes what it produces. **The location system provides no first-party crowd
signal today** (brief question 12; LOC-001, STATICALLY VERIFIED). It cannot count how many people are at a place.

Recommendation: launch with discovery only, leave venue detection off, and remove the background-location permission
from the release manifest. That is a release-scope change for the product owner.

## 2. What exists

| Capability | State |
|---|---|
| Foreground, approximate and precise location; manual area selection | Yes |
| Nearby discovery | Yes: fix rounded to about 110 m; PostGIS radius from each venue's representative point (straight line, not road) |
| Permission refusal | Yes: the user picks an area; nothing is assumed |
| Geofence entry, dwell, presence, expiry | Implemented, opt-in, unverified on devices. Fine and background location, adult confirmation and an approved disclosure are required. The disclosure is not approved (B-13) |
| Geofence exit | Local only; the server record expires after 45 minutes |
| Aggregation | One expiring row per account; banded distinct count with a minimum of 10; public display off by default |
| Consumption by crowd outputs | **None** |

PostGIS modelling (geography points and multipolygons, GiST indexes, metre distances) is adequate for the launch. No
schema or index change blocks it. Explore takes only the nearest 200 rows before filtering, which in dense areas
reaches 3 to 9 km (SIMULATED).

## 3. Accuracy and boundaries

The device selects a venue only when the fix is at least one accuracy radius inside its polygon. Android reports
accuracy as a 68 % radius. Calculated on catalogue geometry (ESTIMATED):

| Reported accuracy | Presence-eligible venues that can never be selected, Maharashtra | Bengaluru |
|---:|---:|---:|
| 10 m | 13.4 % | 11.1 % |
| 20 m | 37.7 % | 40.4 % |
| 35 m | 67.0 % | 72.3 % |
| 50 m (accepted maximum) | 80.5 % | 85.3 % |

Eligible venues are 2,408 of 4,231 in Maharashtra and 700 of 1,130 in Bengaluru. Mahabaleshwar has 0 of 20 eligible,
Panchgani 1 of 12, Matheran 1 of 29; waterfalls 0 of 40; viewpoints 4 of 131. Church Street, MG Road, Linking Road and
Colaba Causeway have no record; Marine Drive is a point. 326 Maharashtra and 119 Bengaluru polygons extend beyond
their 200 or 400 m default radius (Agent D's figures, used per review finding J-26), so footprint checks can reject a
visitor well inside Cubbon Park or Lalbagh.

Illustrative cases (code analysis, not device tests): a road beside Juhu Beach is rejected by the polygon and a
5 m/s speed filter, but slow traffic passes; a restaurant inside a mall is counted as the mall or not at all; in dense
areas poor accuracy causes under-counting; jitter cannot inflate counts; an app in the background relies on
WorkManager, which Doze defers.

## 4. Boundary strategy by destination type (brief question 21)

| Class | Applies to | Presence | Footprint check |
|---|---|---|---|
| A: reviewed polygon large enough to survive a 35 to 50 m shrink | Large parks, malls, beaches with polygons, large forts | On | Polygon |
| B: polygon needing edits | Duplicates (two Juhu Beach records), roads inside, wrong extent | On after edit | Polygon |
| C: point only or too small | Gateway of India, small shrines, viewpoints | Off; make no presence claim | Radius |
| D: street or promenade | Church Street, MG Road, Colaba Causeway, Marine Drive | Only with a curated corridor | Corridor |

Class D needs either a `curated` boundary type (schema change) or an OSM edit and re-import. Discovery needs only a
correct point, so do not block launch on polygons.

## 5. Privacy and platform policy

The design is privacy-sound: polygon checks on the device, no coordinates or history in presence, expiry, withdrawal
purge and a working no-permission path (LOC-014). Keep it. Any future proxy must not log query strings.

The review reclassified LOC-005 (J-29) into two risks; Agent D's original "critical" rating is kept as an unresolved
disagreement (D4):

| Risk | Severity (reviewer) | Trigger | Action |
|---|---|---|---|
| Google Play background-location rejection | High, conditional | Only while `ACCESS_BACKGROUND_LOCATION` stays in the release manifest. Nothing is shown from the data today, and the disclosure is reachable only through Settings | Remove the permission for launch, or ship a user-visible benefit and the required declaration |
| Fine-location declaration | Medium, dated | Mandatory from 2027-01-27, four weeks after this audit; 60-day extension available | File it; discovery fits the "search nearby" use case |

## 6. Evidence required before presence influences anything customer-facing (brief question 13)

No user-count threshold is valid (`CROWD_INTELLIGENCE_STRATEGY.md` section 5). Required, per venue: a product decision
to collect, an approved disclosure, a k-thresholded aggregate-history store, a passed validation against a reference
ROVA did not produce (gates G1 to G8), and a device run of `PHYSICAL_DEVICE_CHECKLIST.md`. PR #11's consent
generation must be merged first (on `main`, an event queued before withdrawal can count after a new grant, LOC-012).

A venue band needs 10 concurrent participating users. With assumed 10 % opt-in and 50 % detection yield, that is about
200 ROVA users at one venue within 45 minutes (SIMULATED; neither rate is known).

## 7. Verdicts

| Area | Verdict | Why | Smallest actions to the next level |
|---|---|---|---|
| First-party location intelligence | **NOT READY** | No consumer, no history, no device run | Decide whether to collect at all; if yes, add the aggregate store and approve the disclosure |
| Geofencing | **NOT READY** for crowd use (adequate for discovery) | Never device-tested; edge rule excludes most venues at ordinary accuracy; boundaries missing for key places | Classify the curated set A to D; run the device checklist on a small set |

Agent D reports a fixture consistency check of 920 checks with 0 failures; no log was retained (review finding J-34),
so cite it as reported. Sources: `04-location/`, `01-catalogue/GEOSPATIAL_DATABASE_AUDIT.md`, `11-review/`.
