# Crowd comparability across venues

Agent F. Audit base `main` at `63bcb0e`; active branches read with `git show` only. Audit date 2026-12-31 (sandbox
clock). Evidence classes follow section 24 of the task brief. No provider API was called, no database was used, and
no crowd value below is real or synthetic data presented as real.

Path prefixes: `BE/` = `backend/app/`, `AQ/` = `android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/`.
BestTime documentation lines (`docs L…`) refer to Agent C's text snapshot of https://documentation.besttime.app/
(`.agents/tasks/rova-regional-destination-audit/agent-c/besttime_docs_2026-12-31.txt`, see section 7).

## 1. Answer

None of the crowd measures ROVA holds or can obtain today supports the statement "place B is less crowded than
place A". Every one of them is either relative to the venue's own history (BestTime, ROVA contributors) or relative
to a capacity figure whose meaning is not standardised (operator readings). Only an absolute visitor count from an
authorised source, divided by a comparable usable area, would support a cross-venue "less crowded" claim, and ROVA
has no such source for any Maharashtra or Bengaluru destination. VERIFIED (absence) and STATICALLY VERIFIED.

The brief's example holds in ROVA's model: a café at 30 % of its weekly peak and a garden at 30 % of its weekly
peak get the same level (`low`, because 30 ≤ 40, `BE/domains/crowds/besttime/read.py:34-41`), and nothing in the
data says how many people either place holds.

## 2. What each measure represents

| Basis value (`BE/domains/crowds/schemas.py:39-45`) | Where it comes from | Unit | What it says | What it cannot say | Evidence |
|---|---|---|---|---|---|
| `provider_live` | BestTime live reading for the current hour | % of **this venue's** busiest typical hour; can exceed 100 | Busier or quieter than this venue's own weekly peak | Visitor count, density, or comparison with another venue | docs L25, L79-83, L963-967 (DOCUMENTED); level from `level_for(live_busyness)` at `BE/domains/crowds/besttime/service.py:506` (STATICALLY VERIFIED) |
| `typical` (inside an `unavailable` condition) | BestTime typical week, this hour | same venue-relative % | How busy this hour usually is at this venue | Anything current | `read.py:117-133`; docs L23-25 |
| live vs forecast delta (`venue_live_forecasted_delta`) | BestTime live response | percentage points, −100 to +100 | **Less or more busy than usual for this hour** at this venue | Comparison with another venue | docs L975-976 (DOCUMENTED). ROVA parses and stores it (`BE/domains/crowds/besttime/client.py:390`, `service.py:519`) but **never reads it** (repository search: no other use). STATICALLY VERIFIED |
| `rova_contributor_sample` | Distinct opted-in ROVA contributors in a window | percentile of this venue's own publishable windows over 28 days; ≤ 40th = low, ≤ 80th = moderate | Busier or quieter than this venue's own recent ROVA-sampled history | Attendance, density, comparison with another venue; the sample also depends on ROVA's user base at each place | `BE/domains/crowds/engine.py:10-12`, `102-103`; `docs/backend/CROWD_METHODOLOGY.md:26-29` (STATICALLY VERIFIED) |
| `authorized_source` with `visitor_count` and `capacity` | Operator feed | occupancy ratio; < 0.4 low, < 0.75 moderate | How full the venue is against the capacity the operator reports | Whether two operators define capacity the same way | `engine.py:171-177` (STATICALLY VERIFIED) |
| `authorized_source` with an operator `level` | Operator feed | operator's own label | Whatever the operator means by it | Anything comparable | `engine.py:171-173` |
| `authorized_source` `estimated_visitors` | Operator count | people | Absolute attendance at that venue | Density, unless a usable area is known | `engine.py:230-243`; schema text `schemas.py:45-48` |
| Venue presence band | Opted-in ROVA devices confirmed inside the polygon | banded distinct count (minimum 10) | How many ROVA users are present | Attendance (depends on app penetration). **Not consumed by any crowd output** | Agent D LOC-001 (`04-location/CURRENT_LOCATION_ARCHITECTURE.md` section 4) |
| `simulated` | Demo only | as contributor sample | Nothing real | – | `engine.py:249` |

BestTime publishes no confidence, sample size or accuracy figure (`03-besttime/OFFICIAL_CAPABILITIES.md` section 2,
DOCUMENTED absence). ROVA's `confidence` for provider live readings is `None` (`read.py:135-148`).

## 3. Which comparisons are valid

Rows are the measure at the origin, columns the measure at the alternative. "Own baseline only" means each side
can be described against itself, but the two cannot be ranked against each other.

| Origin \ Alternative | provider live % | live − forecast delta | contributor percentile | occupancy ratio | absolute count | count ÷ usable area |
|---|---|---|---|---|---|---|
| provider live % | own baseline only | own baseline only | not comparable | not comparable | not comparable | not comparable |
| live − forecast delta | own baseline only | **"both less busy than usual"**; no ranking | not comparable | not comparable | not comparable | not comparable |
| contributor percentile | not comparable | not comparable | own baseline only (FINDING-1004) | not comparable | not comparable | not comparable |
| occupancy ratio | not comparable | not comparable | not comparable | "fuller / emptier against stated capacity"; valid only if capacities are defined alike | not comparable | not comparable |
| absolute count | not comparable | not comparable | not comparable | not comparable | **lower attendance** | not comparable |
| count ÷ usable area | not comparable | not comparable | not comparable | not comparable | not comparable | **lower density** |

Basis for the table: unit definitions in section 2. Classification: the cell rules are an inference from the
documented units (DOCUMENTED + HYPOTHESIS for the "valid only if" condition).

Lower attendance is still not the same as a better experience. A garden with twice the visitors of a café can feel
emptier because it is a hundred times larger. Density needs an area figure. ROVA has a mapped polygon for many
records (`boundary_area_m2`; 2,694 of 4,231 MH and 928 of 1,130 BLR records, `00-preflight/EXISTING_CATALOGUE_STATUS.md`
section 3), but polygon area is not usable visitor area (a fort polygon includes walls and slopes). HYPOTHESIS.

## 4. What ROVA does today

### 4.1 Comparison rule (FINDING-1004)

`BE/domains/crowds/quiet.py:89-91` on `main`:

```
comparable = o_ok and "provider_live" not in (c.basis, origin_crowd.basis if origin_crowd else None)
```

Only `provider_live` is excluded. Consequences, STATICALLY VERIFIED:

* Two `rova_contributor_sample` levels are ranked against each other and the alternative is labelled
  `verified_quieter` with the text "Low crowd now vs moderate at your selected place" (`quiet.py:95-106`). The
  committed test asserts exactly this (`backend/tests/test_crowds.py:178-211`, condition basis
  `rova_contributor_sample` at line 184). **FINDING-1004 is still open on `main`.**
* The same line is unchanged on `fix/sprint4-5-validation-defects` (`quiet.py:91`), `backend/perf-batch2`
  (`quiet.py:151`) and `backend/perf-batch3` (`quiet.py:154`) (`git grep`). No branch fixes it.
* Not reported by the integration audit: **mixed bases** are also compared. An origin with an operator occupancy
  reading and an alternative with a contributor percentile pass the same test, because neither is `provider_live`.
* Reachability: contributor levels need the legacy observation endpoint, disabled by default, and no Android code
  calls it (Agent D, `04-location/CURRENT_LOCATION_ARCHITECTURE.md` section 4). Operator feeds do not exist for the
  launch regions. So in a default live configuration the wrong comparison cannot fire today. It fires as soon as
  either source is switched on. STATICALLY VERIFIED. Agent E ran the real `rank` with synthetic inputs and got
  `verified_quieter` for two contributor percentiles, and flags the authorised-versus-sample mix too
  (`05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md` CI-05).

### 4.2 Wording of `verified_low` for BestTime (new)

`quiet.py:107-115` gives a provider-live candidate at level `low` the reason text "Quieter than usual for this
place right now (BestTime.app)". The level is `low` when live busyness is at most 40 % of the venue's busiest
typical hour (`service.py:506`, `read.py:34-41`). That says "well below this venue's peak", not "below what is usual
at this hour". At 07:00 a venue that usually sits at 10 % and now reads 35 % is busier than usual and still gets
the text. The number that does measure "than usual" is the delta in section 2, which ROVA stores and ignores.
STATICALLY VERIFIED (code); the 07:00 case is an illustration, not data.

Android `main` drops `less_crowded` reasons unless the label is `QUIETER` (`AQ/QuietNearbyViewModel.kt:563`), so
the app does not show this text. Other API consumers would. STATICALLY VERIFIED. Agent E reports the same
wording defect and the matching "lower than usual" text in alerts (CI-06); the stored, unused delta is the
additional point here.

### 4.3 What Android shows

On `main` the alternative tile shows the name, photo, a crowd reading from the condition (for example "Quiet", or
"No data" when unverified) and a distance (`AQ/QuietNearbyScreen.kt:449-459`, `566-581`; `CrowdViews.kt:86-116`). The
strings `qn_label_quieter`, `qn_label_low_now`, `qn_label_unverified` and `qn_alternatives_unverified_only`
(`android/feature/quietnearby/src/main/res/values/strings.xml:46-49`) have no reference in any Kotlin or XML file
(repository `grep`). So the app makes no explicit "quieter than" claim today; the ranking (verified first,
`quiet.py:166-167`) and the crowd word on each tile carry the comparison implicitly. STATICALLY VERIFIED.

## 5. Claim taxonomy for ROVA

The brief asks whether ROVA should distinguish six claims. It should. Each claim below names the evidence it needs,
the wording it allows and the current support in ROVA. Wording is a proposal for the product owner, not approved
copy.

| Claim | Required evidence | Allowed wording (proposal) | Supported in ROVA today | Class |
|---|---|---|---|---|
| **Less busy than usual** (this place) | Live vs typical for this hour at the same venue: BestTime delta < 0 by a margin, or contributor count vs its own hour-of-week baseline | "Quieter than usual for this time" | Data parsed but unused (section 2); no rule | STATICALLY VERIFIED |
| **Less busy relative to its own baseline** | Venue-relative level: BestTime live %, contributor percentile | "Low for this place right now" | Yes, as `verified_low` (`quiet.py:107-115`) | STATICALLY VERIFIED |
| **Lower estimated crowd density** | Absolute count (or calibrated estimate) at both places ÷ comparable usable area, same time window | "Less crowded than X right now" | No source, no area model | VERIFIED (absence) |
| **Lower absolute attendance** | Absolute count at both places, same time window, both from authorised sources | "Fewer visitors than X right now" | Only if two operator feeds report counts; none exists for the launch regions | STATICALLY VERIFIED (code path `engine.py:230-243`), UNAVAILABLE (data) |
| **More suitable alternative** | Compatibility, distance, open status and quality gates passed (see `RANKING_RECOMMENDATIONS.md`), plus at least a "low for this place" or "less busy than usual" reading | "A good alternative right now: low for this place, 2.1 km from X" | Partially: ranking exists, gates do not | SIMULATED (see `QUIET_ALTERNATIVE_AUDIT.md`) |
| **Insufficient comparison data** | Any case where the above cannot be shown | "Crowd data unavailable" / "No current crowd data" | Yes: `unverified` and `unavailable` (`quiet.py:118-128`; `CROWD_METHODOLOGY.md:10`) | STATICALLY VERIFIED |

Rules that follow from the table:

1. `verified_quieter` should require both sides to carry an absolute basis of the same kind and window
   (`authorized_source` with `estimated_visitors`), and density additionally needs a reviewed usable area. Any
   venue-relative basis on either side yields at most `verified_low`. This is the integration audit's recommended
   resolution for FINDING-1004, extended to operator ratio and label readings. HYPOTHESIS (design), not implemented.
2. Mixed bases are never compared.
3. "Than usual" is reserved for a same-venue, same-hour comparison (delta or hour-of-week baseline).
4. A typical-week value never ranks a candidate as quieter; ROVA already keeps it inside `unavailable`
   (`read.py:117-133`). Keep it.
5. Any claim based on BestTime carries the provider attribution ROVA already appends (`BE/domains/crowds/router.py:520-521`).

## 6. Effect on the launch

* No Maharashtra or Bengaluru destination has a BestTime mapping, a contributor history or an operator feed
  (`03-besttime/EXISTING_INTEGRATION_AUDIT.md` BT-001; Agent D LOC-001). The density matrix therefore records **0**
  alternatives with usable crowd information for all 170 computed launch candidates
  (`ALTERNATIVE_DENSITY_MATRIX.csv`, column `with_usable_crowd_information`). VERIFIED (absence).
* Even after an authorised BestTime validation, the strongest claim available is "low for this place right now" or,
  if ROVA uses the delta, "quieter than usual for this time". Neither says one place is less crowded than another.
  DOCUMENTED (units).
* Beaches, promenades, viewpoints and open parks are the categories Agent C expects BestTime to cover worst
  (`03-besttime/DESTINATION_TYPE_FEASIBILITY.md` section 2, HYPOTHESIS). In the matrix, Mumbai beach origins have
  between 8 and 11 beach alternatives within 20 km and **none** of a provider-plausible type. The beach scenario
  cannot produce any crowd-backed alternative from BestTime alone.

## 7. External source

| Title | Publisher | URL | Accessed | Relevant claim | Limitations |
|---|---|---|---|---|---|
| BestTime.app API Reference | BestTime | https://documentation.besttime.app/ | 2026-12-31 (text snapshot taken by Agent C the same day; this agent read lines 20-30, 76-96, 958-985 of the snapshot) | Busyness is 0-100 % of the venue's own weekly peak (L25, L79-83); no absolute counts (L80); live can exceed 100 % (L963-967); `venue_live_forecasted_delta` measures live vs forecast for this hour, negative = less busy than normal (L975-976) | Undated single page; Agent C records internal contradictions on other topics (`03-besttime/OFFICIAL_CAPABILITIES.md` section 5). No statement on cross-venue comparison; the limit is inferred from the unit definition |

No other external source was used for this file.
