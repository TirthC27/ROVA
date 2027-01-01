# Sample bias audit: first-party presence (Agent E)

Base `main` at `63bcb0e`, 2026-12-31. Prefixes as in `HYBRID_INTELLIGENCE_STRATEGY.md`. No ROVA user data exists or
was used. No device was tested (B-35). No percentage here describes ROVA users. Where a rate matters, it is
UNAVAILABLE and the needed measurement is named.

## 1. What a first-party count is

One count = the number of distinct ROVA accounts that, during the last 45 minutes (`CR/presence.py:105`;
`BE/core/config.py:92-93`), met **all** of the following:

installed ROVA (Android only in this repository) → signed in → confirmed being 18 or over → granted fine **and**
background location → enabled venue detection under an approved disclosure → the OS delivered the geofence event and
the background fix → the fix passed the accuracy and edge rules → dwelled 240 s → the event reached the server within
35 minutes. The venue must also be eligible (not `sensitive`, has a usable polygon).

Each arrow is a filter with an unknown, venue- and time-dependent pass rate. The count is the product of all of them
and the true crowd. ROVA can measure some of the rates in aggregate (section 3). It cannot measure the crowd.

## 2. Bias factors

| Factor (brief) | Mechanism in ROVA | Likely direction | Can ROVA measure it? | Evidence | Class |
|---|---|---|---|---|---|
| Application adoption | Early users cluster where ROVA is marketed and among people who look for crowd information | Over-represents planners and repeat visitors. Adoption growth inflates counts over time (S3 C, D) | Regional active users, aggregate: yes, if counted | `docs/backend/CROWD_METHODOLOGY.md:56-60` already notes this | STATICALLY VERIFIED (acknowledged) + SIMULATED (effect) |
| Geographic adoption differences | Mumbai/Pune/Bengaluru residents vs weekend visitors to Lonavala, Mahabaleshwar, Matheran | The same crowd gives different counts at a city park and at a hill station | Per-region active users: yes | – | HYPOTHESIS |
| Location permission rates | Presence needs fine + background (`android/core/data/src/main/kotlin/com/rova/core/data/presence/PresenceAndroid.kt:126-127`); approximate-only users are excluded | Excludes privacy-cautious users | Opt-in share among active users: yes, aggregate | LOC-005; Play policy (`R/04-location/BATTERY_AND_PRIVACY_AUDIT.md` section 5) | STATICALLY VERIFIED |
| Active application usage | Monitoring stops after force stop; Doze defers WorkManager | Heavy users over-represented | Partly (event arrival delays) | LOC-006; `PRESENCE_DETECTION_AUDIT.md` section 4 | DOCUMENTED (OS) / HYPOTHESIS (effect) |
| Device availability | Android only. Vendor battery managers are untested | Excludes iPhone users and devices with aggressive battery managers | Device mix of users: yes | `PRESENCE_DETECTION_AUDIT.md` section 4 | STATICALLY VERIFIED (Android only) |
| Age | `adult_confirmed` required for presence (`CR/router.py:104`) | Excludes school groups and children: forts, zoos and museums on school days | No | – | STATICALLY VERIFIED |
| Tourism demographics | Maharashtra 2024: about 189.4 million domestic and 3.7 million foreign tourist visits (PIB, 4 Dec 2025). Maharashtra had India's highest share of foreign tourist visits, 17.69 % (PIB, 5 Feb 2026). Foreign and out-of-state visitors are less likely to have a regional app | Under-represents foreign and one-time visitors, more so at Mumbai landmarks | No | Sources in section 5 | DOCUMENTED (visit counts) / HYPOTHESIS (effect on ROVA) |
| Sensitive places | Religious sites and other `sensitive` rules are excluded from presence | No first-party data at all for 267 MH and 233 BLR `religious_site` records | Fixed by design | `R/04-location/BATTERY_AND_PRIVACY_AUDIT.md` section 2; `R/00-preflight/EXISTING_CATALOGUE_STATUS.md` section 4; `crowd_contribution_eligible` false for 294 / 288 | VERIFIED (counts) |
| Presence reporting frequency | 240 s dwell, then heartbeats every 30 min; records last 45 min after the last confirmation | Short visits (viewpoints, photo stops) under-counted. Departed users count for up to 45 min, inflating fast-turnover places | Partly (dwell and heartbeat arrival stats) | `PRESENCE_DETECTION_AUDIT.md` sections 1-2 | STATICALLY VERIFIED |
| Destination size | Large venues need a polygon. The edge-distance rule makes many unconfirmable at ordinary accuracy. Default radius 200 m or 400 m | Large parks, beaches and forts under-counted | Polygon eligibility: yes | LOC-002, CAT-10 | STATICALLY VERIFIED / ESTIMATED |
| Dense areas | At most 80 venue geofences monitored at once; 176 eligible within 5 km of Church Street (Agent D estimate) | Venues beyond the nearest 80 miss entries | Yes (counts of monitored vs eligible) | `PRESENCE_DETECTION_AUDIT.md` section 3 | ESTIMATED |
| Duplicate records | One place split over two records splits its count | Under-counts both | Yes (Agent A duplicate list) | LOC-008, CAT-07 | STATICALLY VERIFIED |
| Observation freshness | Network loss drops events after 35 min; heartbeats can be deferred | Under-counts places with poor coverage (some hill stations: HYPOTHESIS) | Partly | `PRESENCE_DETECTION_AUDIT.md` section 3 | STATICALLY VERIFIED |
| Manipulation | Several accounts or a modified client. With k = 10, ten accounts could publish a band | Any direction | Partly (rate limits, anomaly checks) | `PRESENCE_DETECTION_AUDIT.md` section 3 | STATICALLY VERIFIED |
| Sample representativeness | All of the above combine **multiplicatively** and differently per venue and hour | Unknown | Only by calibration against an independent reference | S1, S2 | SIMULATED (illustration) |

## 3. What ROVA could measure without collecting more personal data

| Measure | Use | Needs |
|---|---|---|
| Regional active-user count per window (aggregate) | Normalise counts for adoption growth (G2) | A new aggregate counter; privacy review |
| Opt-in share among active users (aggregate) | Detect permission drift | Same |
| Event arrival delay distribution | Detect OS deferral | Server-side timing only |
| Share of open hours with a publishable window, per venue | G1 coverage | The aggregate-history store (CI-01) |
| Venues where presence is impossible (sensitive, no polygon, ineligible) | Declare "no first-party data by design" instead of "no data" | Catalogue fields that already exist |

None of these turns a count into attendance. They make **trend** claims at one venue defensible once calibrated.

## 4. Implications

1. **Never extrapolate.** The code already refuses to (`CR/schemas.py:45-49`). Keep that. S1 shows that 15 users
   cannot be scaled: the scale factor is unknown and varies by venue and hour.
2. **Compare first-party data only within one venue, and only after normalising for participation.** S3 shows
   adoption growth alone moves the percentile levels.
3. **Treat sensitive and ineligible venues as "no first-party data by design"**, so that missing first-party data is
   never read as quiet there or anywhere else.
4. **Under-coverage of foreign, child and one-time visitors cannot be corrected from inside ROVA.** It is a reason
   to rely on the provider and authorised counts for levels, and to keep first-party data to direction cues.

## 5. External sources

| Title | Publisher | URL | Accessed | Claim used | Limitations |
|---|---|---|---|---|---|
| Rajya Sabha reply on Maharashtra tourism (4 Dec 2025) | Press Information Bureau, Government of India | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2199002 | 2026-12-31 | Maharashtra 2024: 18,93,71,541 domestic and 37,05,170 foreign tourist visits (estimates) | Visits, not people; state level; says nothing about app or smartphone use |
| Rajya Sabha reply on foreign tourist visits to Maharashtra (5 Feb 2026) | Press Information Bureau | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2224263&lang=1&reg=3 | 2026-12-31 | 17.69 % of India's foreign tourist visits in 2024 were in Maharashtra | Same |
| TRAI telecom subscription press release No. 120/2025 | Telecom Regulatory Authority of India | https://trai.gov.in/sites/default/files/2025-10/PR_No.120of2025_0.pdf | 2026-12-31 | Not used: PDF could not be read with the available tools | Device or connectivity rates by region are therefore UNAVAILABLE here |
| Bengaluru figures | – | – | – | No Karnataka or Bengaluru visit figure was looked up | UNAVAILABLE; not needed for the qualitative point |
