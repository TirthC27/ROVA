# Decisions and approvals, in roadmap order

Agent K. The decision ids `D1` to `D5` and `P1` to `P23` are those of `../UNRESOLVED_DECISIONS.md`, which states each
question in full. This file only says when each one is needed and which task it blocks. `R1` to `R5` are actions this
roadmap needs that are not numbered there. Recommendations are HYPOTHESIS unless a fact is cited.

## 1. Needed before engineering starts

| Id | Decision or action | Recommendation | What users notice | Blocks |
|---|---|---|---|---|
| P1, P2 | Scenario A or A plus B; is there a curated list outside GitHub | A first; an owner's list takes precedence | A: nothing curated in Pune, Thane or Navi Mumbai | T06 |
| P3, D1 | How a selected set is published | Curation table (D1 stays unresolved: a schema change is not proven necessary) | Only curated places appear, under either option | T03 |
| P10, D4, R1 | Keep background location in the launch build; file the Google Play fine-location declaration (R1) | Ship with venue detection off and remove the permission; file the declaration or ask for the 60-day extension now (mandatory 2027-01-27) | The "Venue visit detection" setting disappears | T14, release |
| P19, R2 | Approve the 36-credit validation and the balance reads; send the BestTime clarification e-mail (R2) | Both. `docs/backend/besttime/BESTTIME_CLARIFICATION_EMAIL.md` plus the two questions in `../03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 4 | None directly | T12, plan choice |

## 2. Needed before content or publication

| Id | Decision or action | Recommendation | What users notice |
|---|---|---|---|
| P4 | Add the three streets as point records; cafés and restaurants | Streets yes; cafés not for launch | Streets appear; no crowd figure for a whole street is possible |
| P5 | Publish religious sites | Selected ones | Temples, churches and a dargah listed |
| P6 | Publish without a photo | Not in wave A | Fewer places rather than blank cards |
| P8 | What unreviewed OSM hours show | Unknown until reviewed | Hours disappear for unreviewed places |
| P17 | Seeded accounts and "Nearby Favourites" | Exclude them from the count | Favourites stay empty until real users act |
| P20 | Photo credit on list tiles | Attribution-free images on tiles until decided | None with that choice |
| R3 | Name a content reviewer, photographer or rights clearer, field checker and closure owner; choose photo hosting | Object storage such as Cloudflare R2 (no account exists) | Photos load from a stable host |
| R4 | Legal position on ODbL for enriched data; ASI and venue photography permissions | Obtain before production | None |

## 3. Needed before public launch

| Id | Decision or action | Recommendation | What users notice |
|---|---|---|---|
| P9 | Ship if BestTime coverage is poor | Decide after T12; possible only as discovery with "no crowd data" | The crowd promise is weaker |
| P18, P21 | Monthly external budget, BestTime plan, selective live refresh | No published plan with live data fits ₹5,000 or less a month; the floor is $96 to $119 (₹8,989 to ₹11,143 before tax). Forecast-only on Basic is $29 | Live readings, or usual patterns only |
| P12 | Claim wording, expired-reading states, unverified banner | Approve before showing comparisons | Text changes |
| P13 | Change the approved Quiet Nearby candidate rule (ADR-B034) | Yes. Ordering against the 200 cap matters only once more than 200 records are published; compatibility gates matter now | Fewer odd alternatives |
| P14 | Non-substitutable pilgrimage and flagship sites | Offer a better time | No alternatives for those |
| P15, P16 | Featured place without favourites; unverified list; "Quieter nearby" on the destination page; destinations on Explore | Curated or nearest hero, never called a favourite; at most three; yes to both entries | Destinations and a headline place appear |
| P23 | Mandatory Google sign-in before any content | Confirm it is intended | Sign-in wall |
| R5 | Release blockers: hosting (B-07), live data loading (B-08), location disclosure (B-13), device testing (B-35), BestTime terms (S4-B4) | Close each, or leave out the feature it blocks | Depends |

Onboarding copy ("Know the crowds", "Discover hidden gems") and the notification-settings text should match what the app
does at launch; wording needs approval with P12.

## 4. Can wait

| Id | Decision | When |
|---|---|---|
| D2 | BestTime likelihood for temples | Settled by T12 results |
| D3 | 20 km coast and 30 km excursion radii | After usage data, only with a travel gate and user-distance cap |
| D5 | CAT-03 severity (P1 or P2) | Matters only if uncurated records are published |
| P7 | Bengaluru excursions | Separate approval |
| P11 | Pass values for gates G1 to G8 | Before any first-party data is examined |
| P22 | Truncate coordinates of withheld records | Owner choice |

Branch history (`../UNRESOLVED_DECISIONS.md` section 5) is decided by the integration owner before any push.
