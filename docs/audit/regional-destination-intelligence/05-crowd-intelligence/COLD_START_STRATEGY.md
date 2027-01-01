# Cold start and staged intelligence (Agent E)

Base `main` at `63bcb0e`, audit date 2026-12-31. Prefixes as in `HYBRID_INTELLIGENCE_STRATEGY.md`. Finding ids CI-xx are
defined there. The brief asks for measurable evidence requirements, not universal user thresholds. This file gives
none: every stage boundary is a measurement per venue, and its pass value is set by the product owner in advance.

## 1. Where ROVA starts

| Fact | Evidence | Class |
|---|---|---|
| No Maharashtra or Bengaluru destination has a BestTime mapping or verified coverage | BT-001; `R/00-preflight/EXISTING_CATALOGUE_STATUS.md` section 3 | VERIFIED (absence) |
| The only India live evidence is 0 of 2 live requests with data (Goa, Uttar Pradesh) | `docs/backend/besttime/coverage_sample.json`; `R/03-besttime/OFFICIAL_CAPABILITIES.md` section 3 | DOCUMENTED (ROVA record) |
| BestTime says live is available only for "select high-traffic venues" | `OFFICIAL_CAPABILITIES.md` section 3 (docs L39) | DOCUMENTED |
| The Maharashtra launch leans on types BestTime supports least (forts, viewpoints, waterfalls, beaches) | BT-013, `R/03-besttime/DESTINATION_TYPE_FEASIBILITY.md` | DOCUMENTED / HYPOTHESIS |
| No authorised count feed exists for any launch venue | No `CrowdSourceReading` rows anywhere; the catalogue dump holds no crowd tables (`R/00-preflight/DATASET_DISCOVERY.md` section 3) | VERIFIED (absence) |
| First-party presence feeds nothing and keeps no history | CI-01, LOC-001 | STATICALLY VERIFIED |
| Presence needs fine and background location, adult confirmation and an approved disclosure. None of these is approved for live mode | LOC-005, LOC-013; B-13 (`docs/BLOCKERS.md:27`); `CR/router.py:101-113` | STATICALLY VERIFIED / DOCUMENTED |

**Consequence.** At launch, the best case for a covered venue is FORECAST ("typically quiet at this hour") with an
occasional PROVIDER LIVE reading. For an uncovered venue it is UNAVAILABLE. How many launch venues fall in each group
is unknown until Agent C's controlled validation runs (`R/03-besttime/CONTROLLED_VALIDATION_PLAN.md`). That is
REQUIRES AUTHORISED PROVIDER VALIDATION.

## 2. Stage 1: cold start (the only stage that can launch)

### 2.1 What users see

| Situation | Shown | Contract today | Change needed |
|---|---|---|---|
| Fresh provider live | Live level for this place, with BestTime credit | `estimated`/`provider_live` (`CR/besttime/read.py:135-148`) | Wording: "for this place" (CI-06, product decision) |
| No current live; typical week usable | "Typically X at this hour", never as current | `typical` inside `unavailable` (`read.py:112-133`); Android `Typical` state (`AM/Crowd.kt:139-141`) | None |
| Typical week older than 35 days, or never fetched | "Crowd data unavailable" | `no_recent_data` | Keep the week fresh (BT-002). Optionally say "last updated …" (CI-07) |
| Venue not covered or ambiguous match | Unavailable, with the reason available to the client | `unsupported_venue`, `ambiguous_match` (`read.py:27-31`) | None |
| Provider closed now / typically closed | "Closed now" / "Usually closed at this hour" | `closed`, `typically_closed` | None |
| Any first-party data | Nothing | Presence `display_disabled` | Keep it off (section 3) |

### 2.2 Making Stage 1 dependable

1. **Measure coverage first.** Without it, no launch-footprint claim about crowd data holds (BT-001). Agent C's plan
   defines the bounded, approved probe.
2. **Keep FORECAST alive.** It is the main Stage 1 signal. Today it disappears after 35 days because nothing refreshes
   it (BT-002, CI-09). BestTime advises a new forecast every 2-4 weeks. Refresh cost belongs to Agent H.
3. **Prefer FORECAST for planning questions.** "Is this a good time to visit?" about a later hour needs the typical
   week. A live call describes only the current hour (`OFFICIAL_CAPABILITIES.md` section 6).
4. **Choose venues partly by crowd-data availability.** A premium first session needs crowd data on the places users
   open first (brief section 2). Agent I should weight measured coverage when selecting the footprint. This is a
   recommendation, not a decision.
5. **Never fill gaps.** S4 confirms that every no-data path ends in `unavailable`
   (`CROWD_SIMULATION_RESULTS.md` S4, scenarios 01, 08, 11).

### 2.3 "Verified available external observations"

The contract already has a path for authorised counts (`observed`, `estimated_visitors`; `CR/router.py:632-641`).
Possible sources are official ticketing or gate counts from a venue operator. No such source was found for the launch
regions. Approaching one is a partnership decision, not a new paid provider (brief section 5), so it was not
researched further. UNAVAILABLE.

## 3. Collecting first-party data during Stage 1 (optional, product owner)

Agent D recommends shipping without venue detection at launch, because of Play policy risk and the lack of a user
benefit (`R/04-location/PRESENCE_DETECTION_AUDIT.md` section 6, option 1). From a crowd-intelligence view:

* Collecting presence in Stage 1 is worth it **only if** an aggregate history is kept. Without one, nothing is ever
  available to validate (CI-01). The smallest design is a per-venue, per-window table of distinct-contributor counts,
  thresholded or coarsened before storage, with no per-user rows. It sits beside the existing `crowd_aggregates`
  retention (400 days, `BE/workers/tasks.py:46-47`). Its privacy terms need the same review as presence itself (B-13,
  B-29). This is a design proposal; nothing was built.
* Log, with each aggregate, the provider value valid for the same venue and window (live and typical), and the regional
  count of active ROVA users. These pairs are the calibration data that CI-04 says is missing today. Whether storing
  provider values for analysis is permitted is open (BT-006). Until it is answered, log only the provider value's
  hash or level, or wait.
* Nothing collected in this mode is shown to users.

## 4. Stage boundaries as evidence, per venue

| From → to | Evidence that must exist (measured per venue) | Not a valid substitute |
|---|---|---|
| 1 → 2 | (a) The product decision to collect presence and the approved disclosure. (b) The aggregate-history store. (c) A measured share of open hours with a publishable window (G1 in `HYBRID_INTELLIGENCE_STRATEGY.md` section 6) | A total download count; a user count at one moment |
| 2 → 3 (direction cue) | G2 participation stability, G3 direction skill and G4 false-change rate, each on held-out weeks against a reference ROVA did not produce | Agreement of the model with its own labels (CI-03); k = 10 being reached (CI-12) |
| 2 → 3 (skip a paid refresh) | G6 refresh-skip miss rate, measured with paid reference calls in a controlled, budgeted sample | An assumed saving |
| 3 → 4 | G5 level calibration and out-of-time prediction accuracy that beats the typical week and persistence, repeated across seasons and festival periods (G7) | A single season; a calibration fitted and tested on the same weeks |
| Any → lower | Any monitored gate fails (G8) | – |

Why these are not user counts: `CROWD_SIMULATION_RESULTS.md` S2 shows that how informative a count is depends on its
expected size **and** on how much participation varies between windows. The second factor is venue- and
season-specific, and ROVA cannot know it in advance. A fixed number such as "50 users" would be right at one venue
and wrong at another.

## 5. The brief's scenarios

All of the following are simulation scenarios, not thresholds. They come from S1-S5 in `CROWD_SIMULATION_RESULTS.md`.

| Scenario | What ROVA `main` does | What it can honestly mean | Stage-aware handling |
|---|---|---|---|
| 1 participating user | Presence `display_disabled`; with display on, `below_threshold`; contributor sample suppressed | At least one participating user claimed presence. No crowd information. Under synthetic shares of 0.1-5 %, it is consistent with about 1 to 5,600 people (S1) | INSUFFICIENT DATA; internal log only |
| 5 users | Same | Same; about 30 to 11,700 under the same shares | INSUFFICIENT DATA |
| 10 users | Band `10-24` if display were on | A disclosure-safe band of participants, not occupancy; about 100 to 18,000 people under the same shares | Internal until validated (CI-12) |
| 50 users | Band `25-99` | Participants only. Direction between windows is still unreliable if participation varies (S2: 18-29 % wrong direction at CV 0.5) | Internal; a Stage 3 cue only at a venue that passed G3/G4 |
| 100 users | Band `100+` | Same; sampling noise is now small, participation variation is not | Same |
| Increasing observations | Higher band; the contributor sample percentile rises | Real growth or adoption growth. S3 scenario E (real +50 %) and D (adoption ×4) both raise the "high" share. Counts alone cannot tell them apart | Normalise by regional active users (G2) before any trend claim |
| Decreasing observations | Lower band, then `below_threshold` | Fewer people, fewer participants, Doze-delayed heartbeats (LOC-006), or users leaving. **Never** evidence of quiet | INSUFFICIENT DATA when below the privacy floor; never "low" |
| Conflicting provider signals (live vs typical) | Live wins; typical not attached | A live reading below the same venue's typical value is "quieter than usual"; above it, "busier than usual". This is the only valid same-scale comparison (principle 4) | Show live; optional "vs usual" cue (CI-06, product decision) |
| Conflicting sources (provider live vs ROVA sample) | Provider live wins silently (S4-04) | Different scales; disagreement undefined before calibration | Show provider; log both (CI-04) |
| Missing provider observation (outage) | `provider_outage`; a fresh ROVA sample is shown instead (S4-10) | A provider failure says nothing about the crowd | Show FORECAST if usable, else UNAVAILABLE (temporary). An unvalidated sample is not shown |
| Fresh forecast, expired live | `unavailable` + `typical` (S4-05), identical to never fetched (S4-06) | The usual pattern; the last live reading is older than its hour | FORECAST, optionally "last live reading HH:MM" (CI-07) |
| No available data | `unavailable`/`no_recent_data` (S4-01) | Nothing known | UNAVAILABLE; a Quiet Nearby candidate is `unverified`, never "quieter" (S5, candidate C) |

## 6. Open items

| Item | Owner | Blocking |
|---|---|---|
| Coverage and live availability for launch venues | Product owner + Agent C plan | Stage 1 quality |
| Collect presence at launch or not | Product owner (D's options) | Stage 2 |
| Aggregate-history store and calibration log design | Backend, after the decision above | Stage 2 |
| Pre-registered values for G1-G8 | Product owner | Stages 2-4 |
| Whether provider values may be stored for analysis | BestTime (S4-B4, BT-006) | The calibration log |
