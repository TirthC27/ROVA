# Handoff: Workflow 4, final end-to-end validation and production readiness

Written by Agent K (audit Workflow 1, Phase 6). This file is meant to be enough to start Workflow 4 without the original conversation.

## 1. Context and entry conditions

| Item | Value |
|---|---|
| Product | ROVA: native Android (Kotlin, Compose; minSdk 26, targetSdk 36), FastAPI, PostgreSQL/PostGIS |
| Audited commit | `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Workflow 4 tests the commit that results from Workflows 2 and 3 |
| Primary device | Nothing Phone (3a) |
| State at the audit | 0 journeys verified end to end; no Android build or device run; launch verdict NOT READY |

Do not start until: the MANDATORY tasks in `13-roadmap/IMPLEMENTATION_BATCHES.md` are done or removed from scope by a recorded decision; a staging environment is deployed with sign-in, legal documents and the launch-area catalogue; and Android unit tests, lint and both debug builds pass. Use staging accounts and synthetic data. Keep BestTime disabled unless the owner approves a test budget.

## 2. Required end-to-end tests

Run each on the device against staging, happy and failure paths. A journey is verified only when the screen, the request, the database state and a later re-read all match. One endpoint passing is not a verified journey.

| Journey | ID | Name | Audit outcome | Key checks |
|---|---|---|---|---|
| S17-01 | JOURNEY-2001 | First launch, location granted | works with defects | Sign-in, setup, nearby content |
| S17-02 | JOURNEY-2002 | First launch, location denied | works with defects | Choose area; return to device location (FINDING-500) |
| S17-03 | JOURNEY-2003 | Explore, all sections | works with defects | Content matches the decision on destination cards (FINDING-510) |
| S17-04 | JOURNEY-2004 | Hidden Gems | deferred | Only that it does not crash or break other screens |
| S17-05 | JOURNEY-2005 | Local Experiences | not present | Only if D7 reverses the exclusion |
| S17-06 | JOURNEY-2006 | Quiet Nearby | works with defects | Distance, duplicates, photos, first render time |
| S17-07 | JOURNEY-2007 | Destination with live crowd | works with defects | Label, source, expiry |
| S17-08 | JOURNEY-2008 | Destination with estimated crowd | works with defects | "Estimated" shown everywhere |
| S17-09 | JOURNEY-2009 | Destination without crowd | works | Never "low" or zero |
| S17-10 | JOURNEY-2010 | Quieter alternative | works with defects | Comparable evidence only |
| S17-11 | JOURNEY-2011 | Search | works with defects | Load more without repeats |
| S17-12 | JOURNEY-2012 | Filters and changing location | works with defects | Chosen area stays inside its boundary; filters are not built |
| S17-13 | JOURNEY-2013 | Save and reopen | works with defects | Restart, second device, more than 100 saves, offline queue then logout |
| S17-14 | JOURNEY-2014 | Community Footprints | works with defects | Post, pending photo, report, delete, photo no longer public |
| S17-15 | JOURNEY-2015 | Community profile and post | not present | Only if D1 = (c) |
| S17-16 | JOURNEY-2016 | Refer a Friend | broken | Code entry, copy matches eligibility; conversion only with billing |
| S17-17 | JOURNEY-2017 | Edit profile | works | Persists after restart |
| S17-18 | JOURNEY-2018 | Pull to refresh with valid cache | works with defects | Content stays during refresh |
| S17-19 | JOURNEY-2019 | Switching bottom tabs | not determined | No requests after first load; no jank |
| S17-20 | JOURNEY-2020 | Return after backgrounding | works with defects | Expired crowd values disappear |
| S17-21 | JOURNEY-2021 | Unreliable connectivity | works with defects | Cached content stays; no duplicate writes |
| S17-22 | JOURNEY-2022 | Auth expires | works with defects | Silent refresh; revoked session goes to sign-in |
| S17-23 | JOURNEY-2023 | Fresh unpopulated database | works with defects | Honest empty states |
| S17-24 | JOURNEY-2024 | Populated fixtures | works with defects | Content as seeded |

The 21 additional journeys (JOURNEY-2025 to JOURNEY-2045) are in `04-product/USER_JOURNEY_MAP.md` and `07-integration/END_TO_END_JOURNEYS.md`; run the launch ones, including account deletion and data export.

## 3. Regression scenarios (audit defects)

| Scenario | Expected after fixes | Finding |
|---|---|---|
| Follow `next_cursor` to the end on every paginated list | No 500, no repeats | 1000, 1012 |
| Deactivate a visited destination, then read footprints | 200 | 1001 |
| Delete a footprint or tip, or revoke sharing, then fetch its photo anonymously | 404 | 1501 |
| Quiet Nearby with a hero 5 km from the user | Distances say what they are measured from | 3500 |
| Refresh endpoint returns 429 or 503 | Cached content, no "session expired" | 4502 |
| Drop the response of `POST /footprints`, retry | One footprint, success | 4505 |
| Drop the response of account deletion, retry | Success and subscription notice | 4504 |
| Queue a save offline, log out, sign in | Save sent or the user warned | 4516 |
| Database down | 503 with Retry-After; cached content | 4511 |
| Captive portal (HTML 200) | Cached content with offline banner | 4512 |

Use `05-contracts/CONTRACT_TEST_FIXTURES/` (mock server) for crowd states and error envelopes.

## 4. Device testing plan

Follow `11-testing/ANDROID_LOCAL_TEST_HANDOFF.md` (setup, Gradle commands, journeys, failure and location modes) and `08-performance/DEVICE_TEST_REQUIREMENTS.md`. Use the demo debug build for the request log and a non-debuggable release-configured build for timing. Also run the 13 instrumented tests.

Location modes: approximate only, denied, location services off, indoor timeout, revoked in Settings, background permission if venue presence ships.

## 5. Slow connectivity

| Profile | Check |
|---|---|
| Throttled (high latency, low bandwidth) | Cached content first; Quiet Nearby renders before any demand response |
| Request dropped mid-flight | Error state with retry; no duplicate write |
| Airplane mode during refresh | Content and session kept |
| Token expired on a slow link at cold start | Splash time bounded and recorded |

## 6. Data correctness checks

- Per launch area: destinations, descriptions, credited photos; 0 duplicates; 0 photos without licence.
- No demo or simulated rows in live (`backend/scripts/verify_no_demo_data.py`).
- 0 seeded rows in engagement, crowd or presence tables.
- Distances against a map for 10 places per area; opening status against a checked source for places marked verified.
- Editorial content is labelled wherever an author is shown.

## 7. Crowd trustworthiness verification

| Question | Required answer |
|---|---|
| Does unknown crowd show as quiet? | No |
| Does a missing score show as zero? | No |
| Does an expired value stay labelled live or current, on screen too? | No |
| Is an estimate shown without saying so? | No, on every surface including Quiet Nearby |
| Is a closed place recommended? | Not when a checked source says closed |
| Is a distant place shown as near? | No |
| Is "quieter" claimed across incompatible sources? | No |
| Do duplicate places appear as separate alternatives? | No |
| Is data shown without source and time? | No |

If BestTime is enabled, run one approved, budgeted check of live values, outage handling and credit ledger totals, and record the credits used.

## 8. Performance measurements

Record build, commit, device, Android version, refresh rate and network with every result. Measurements START-1, NAV-1, QN-1, NET-1, IMG-1 to IMG-3, MEM-1, BG-1, FRESH-1, FRESH-2, PROC-1, SLOW-1, PRE-1 and PAID-1 are defined in `08-performance/DEVICE_TEST_REQUIREMENTS.md`. Pass thresholds are a product-owner decision and are not set; ask before judging results. The audit measured no device performance.

## 9. Required production-readiness evidence

| Evidence | Accept when |
|---|---|
| Android unit, Roborazzi, lint, `verifyContractPin`, both debug builds, instrumented tests | All pass, results recorded |
| Backend suite, ruff, contract drift, migration check, dependency audit | All pass |
| Cross-stack contract tests (B11-2) | Pass |
| Journey results (section 2) | Every launch journey PASS with screen, request and database evidence |
| Findings | Every `blocksLaunch` finding closed with a test, or removed from scope by decision |
| Configuration | `GET /internal/admin/diagnostics` shows no missing configuration |
| Legal and store | Terms and Privacy open in the app; consent versions recorded; Play declarations match the manifest; final icon and application ID |
| Operations | Moderation, support and admin handling tried once; backup restored once |
| Cost | Provider limits approved; credit ledger checked |

Blocked or not executed tests are never counted as passes. Remove tokens, coordinates and personal data from evidence.

## 10. Hidden Gems

UNDER DEVELOPMENT — INTENTIONALLY DEFERRED. Exclude its unfinished functionality from readiness. Report only crashes, navigation errors, unnecessary requests or failures it causes elsewhere.
