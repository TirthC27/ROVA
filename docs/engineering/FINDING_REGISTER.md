# ROVA finding register

Generated from the audit branches by `docs/engineering/tools/build_finding_register.py`; do not edit by hand.
Machine-readable form: `FINDING_REGISTER.json`. Source locations: `AUDIT_INDEX.md`. Work order: `IMPLEMENTATION_TRACKER.md`.

## Baselines

- **A (current):** current: main @ 63bcb0e, Android and backend at contract 0.11.0
- **B (intended):** intended: main Android @ 63bcb0e + backend/perf-batch3 @ 68cbe70 (PR #11 -> #13 -> #14 -> #15), contract 0.14.0

## Evidence key

| Basis | Meaning |
|---|---|
| `AUDIT_RECONCILED` | classified by the differential audit (PR #17) after independent review; suffix is its evidence basis |
| `AUDIT_REVIEWED` | new finding recorded and independently reviewed in PR #17 |
| `AUDIT_REVIEW` | merged as a duplicate by the PR #16 independent review |
| `STATIC_CHECK` | checked by file inspection on the named ref while building this register |
| `SOURCE_AUDIT` | status as reported by the named source audit; not re-checked here |
| `SOURCE_CLAIM` | stated in a source document, PR report or commit message; NOT independently verified |
| `none` | no evidence for this baseline |

A status with basis `SOURCE_CLAIM` is not verified. Only `AUDIT_*` and `STATIC_CHECK` rest on checked evidence.

## Counts

322 entries: 290 canonical and 32 linked duplicates (kept, not deleted).

| Source | Entries | Canonical |
|---|---|---|
| FSIA: Baseline full-stack integration audit | 149 | 130 |
| DIFF: Differential full-stack integration audit | 11 | 11 |
| BAA: Backend architecture audit 2026-12-29 | 37 | 34 |
| RDI: Regional destination and crowd intelligence audit | 87 | 77 |
| ANDPERF: Android performance implementation status | 38 | 38 |

Canonical entries by normalized state:

| State | A (current) | B (intended) |
|---|---|---|
| claimed-partial | 0 | 4 |
| claimed-resolved | 35 | 42 |
| deferred | 3 | 3 |
| informational | 6 | 6 |
| not-applicable | 4 | 0 |
| not-assessed | 0 | 75 |
| open | 227 | 130 |
| partial | 10 | 13 |
| resolved | 4 | 12 |
| unknown | 1 | 5 |

Open integration-audit findings (PR #16 baseline plus PR #17 new findings), by current severity:

| Severity | A | B |
|---|---|---|
| P0 | 0 | 0 |
| P1 | 22 | 21 |
| P2 | 63 | 62 |
| P3 | 51 | 51 |

## Launch blockers

A: 17. B: 16. Conditional on a product decision (both): FINDING-1502, FINDING-1503, FINDING-3001, FINDING-505, FINDING-507, FINDING-508.

| Finding | Title | Sev (B) | A | B | Step | Owner |
|---|---|---|---|---|---|---|
| FINDING-500 | A manually chosen area can never be cleared, so device location is never used again | P1 | BLOCKING | BLOCKING | S6 | android |
| FINDING-503 | Consents are recorded against a placeholder policy version 'pending-b13' | P1 | BLOCKING | BLOCKING | S6 | product-owner |
| FINDING-506 | ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable | P1 | BLOCKING | BLOCKING | S6 | product-owner |
| FINDING-509 | Live build configuration is empty; without it no user can get past sign-in | P1 | BLOCKING | BLOCKING | S7 | product-owner |
| FINDING-539 | Community footprints cannot be reported from the app | P1 | BLOCKING | BLOCKING | S6 | android |
| FINDING-1000 | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals | P1 (resolved on B) | BLOCKING | resolved | S1 | backend |
| FINDING-1001 | GET /footprints fails permanently for a user once any visited destination is deactivated | P1 | BLOCKING | BLOCKING | S4 | backend |
| FINDING-1002 | With default live configuration no destination has a current crowd reading | P1 | BLOCKING | BLOCKING | S7 | product-owner |
| FINDING-1003 | Plus crowd predictions are sold as a feature but cannot be produced in live | P1 | BLOCKING | BLOCKING | S7 | product-owner |
| FINDING-1018 | Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open | P1 | BLOCKING | BLOCKING | S7 | product-owner |
| FINDING-1501 | Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked | P1 | BLOCKING | BLOCKING | S4 | backend |
| FINDING-2002 | New users cannot enter a referral code, so verified referrals are impossible | P1 | BLOCKING | BLOCKING | S6 | android |
| FINDING-2015 | The launcher icon is a placeholder | P2 | BLOCKING | BLOCKING | S7 | product-owner |
| FINDING-3000 | The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues | P1 | BLOCKING | BLOCKING | S8 | backend |
| FINDING-3500 | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance | P1 | BLOCKING | BLOCKING | S6 | android |
| FINDING-4501 | Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open | P1 | BLOCKING | BLOCKING | S6 | product-owner |
| FINDING-7000 | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither | P1 | BLOCKING | BLOCKING | S5 | product-owner |

## FSIA: Baseline full-stack integration audit (PR #16)

`audit/full-stack-integration` @ `8f5d93f`, path `docs/audit/full-stack-integration`. Audited: 21b66d1.

| ID | Title | Severity | A | B | Evidence (B) | Step | Duplicate of / related |
|---|---|---|---|---|---|---|---|
| FINDING-500 | A manually chosen area can never be cleared, so device location is never used again | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 | FINDING-2004 |
| FINDING-502 | Terms of Service and Privacy Policy cannot be opened anywhere in the app | NONE | ALREADY RESOLVED | ALREADY RESOLVED | AUDIT_RECONCILED |  | FINDING-2005 |
| FINDING-503 | Consents are recorded against a placeholder policy version 'pending-b13' | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 |  |
| FINDING-505 | Push notifications are not implemented, but the app requests permission and offers push and crowd alerts | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-2007 |
| FINDING-506 | ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 | FINDING-2000 |
| FINDING-507 | Live builds have no billing implementation, so ROVA Plus cannot be bought | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-508 | Android cannot show community profiles or travel posts that the seeding plan assumes | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-2008 |
| FINDING-509 | Live build configuration is empty; without it no user can get past sign-in | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S7 | FINDING-2017 |
| FINDING-539 | Community footprints cannot be reported from the app | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 | FINDING-2006 |
| FINDING-1000 | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals | NONE | STILL VALID | ALREADY RESOLVED | AUDIT_RECONCILED | S1 |  |
| FINDING-1001 | GET /footprints fails permanently for a user once any visited destination is deactivated | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S4 | FINDING-1500 |
| FINDING-1002 | With default live configuration no destination has a current crowd reading | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S7 | BAA:F-36, RDI:BT-001, RDI:COST-03, RDI:QA-01 |
| FINDING-1003 | Plus crowd predictions are sold as a feature but cannot be produced in live | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S7 | FINDING-2001 |
| FINDING-1018 | Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S7 | BAA:F-22 |
| FINDING-1501 | Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S4 | FINDING-1008 |
| FINDING-1502 | Schema cannot represent the intended initial profiles: no profile fields and no account-type marker | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-1015 |
| FINDING-1503 | Community content model cannot hold editorial seed content without claiming verified visits | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2002 | New users cannot enter a referral code, so verified referrals are impossible | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 | FINDING-504 |
| FINDING-3000 | The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S8 | RDI:CAT-01, RDI:CAT-06, RDI:UX-10 |
| FINDING-3001 | Community-signal surfaces stay empty for the first users and cannot be filled truthfully by seeding | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-511, RDI:UX-02 |
| FINDING-3500 | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 | RDI:QA-04 |
| FINDING-4501 | Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open | P1 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S6 | RDI:LOC-005 |
| FINDING-501 | Discovery screens never ask for location permission; returning users on a new install are never asked | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-2012 |
| FINDING-510 | Explore shows no destinations; the server's 'discover' section is rendered nowhere | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:UX-01 |
| FINDING-512 | Uploaded photos fail to load for their owner while pending: images are fetched without a token | P2 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-513 | Estimated and predicted crowd values appear unqualified on the Quiet Nearby hero and cards | P2 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-514 | Crowd values can stay 'current' on screen after they expire or after backgrounding | P2 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  | RDI:CI-07 |
| FINDING-515 | Opening status can be shown from a days-old cached copy | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-516 | Saved places never show crowd level or distance | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-517 | Saved places are not synced after sign-in until a list screen is opened | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-518 | Account theme and appearance are uploaded but never read back | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-519 | OS location-permission changes are never reported to the server | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-521 | Community, Local Awareness and inbox lists cannot be refreshed while they stay open | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-522 | Most screens wait for the network even when a valid cached copy exists, and identical requests are not shared | P2 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  | BAA:F-04 |
| FINDING-523 | One Quiet Nearby load can issue about 13 requests | P2 | STILL VALID | REQUIRES COMBINED IMPLEMENTATION | AUDIT_RECONCILED | S3 | BAA:F-05 |
| FINDING-524 | Android asks for on-demand crowd lookups on routine screen opens | P2 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  | RDI:BT-010 |
| FINDING-525 | Demo data is not labelled: the demo ribbon is never drawn and demo wording is stripped | P2 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-526 | Deep links and notifications to a tip or community footprint fail unless it is already loaded | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-2014 |
| FINDING-537 | Crowd contribution opt-in is hidden in Settings; setup shows consent wording without a control | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1004 | Quiet Nearby calls a place 'verified_quieter' by comparing levels that are relative to each venue's own history | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:CI-05, RDI:QA-02 |
| FINDING-1005 | Crowd alerts are accepted but never fire from BestTime readings | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1006 | Opening hours imported from OpenStreetMap are published as 'verified' | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-1512, RDI:CAT-08 |
| FINDING-1007 | Footprint location verification ignores the venue boundary polygon | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1009 | Account data export omits reward orders (shipping addresses, book photos) and uploaded photos | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1010 | Anonymous callers can trigger paid BestTime requests and use up the shared credit budget | NONE | STILL VALID | ALREADY RESOLVED | AUDIT_RECONCILED | S1 | BAA:F-29, RDI:BT-008, RDI:COST-07 |
| FINDING-1011 | Per-IP rate limits can be bypassed with a forged X-Forwarded-For header in the shipped container command | NONE | STILL VALID | ALREADY RESOLVED | AUDIT_RECONCILED | S1 | BAA:F-28, RDI:BT-008 |
| FINDING-1012 | Search pagination repeats results and can never return the nearest match | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1016 | User photos are written to the API server's local disk even when object storage is configured | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1017 | Moderation, admin, support and ingestion have no operational path except direct SQL | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1019 | A retried token refresh after a lost response signs the user out | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1024 | 'Refer a Friend' has no working path in live: codes exist only for approved creators and applications are refused | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1504 | No seed provenance key or live-safe seeding path for user-type content | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1505 | No managed storage or licence record for editorial images and user photos | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1506 | Nearby Favourites, Discover and Quiet Nearby only consider the 200 nearest destinations | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1507 | Wikidata ingestion run after the OSM catalogue creates duplicate destinations | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:CAT-06 |
| FINDING-1508 | Deactivated or merged destinations leave saves, alerts and footprints on the dead row | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-1028 |
| FINDING-1509 | Account deletion keeps support messages with contact email, and cached response bodies for 48 hours | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1518 | A fresh database has no places, destinations, photos or timezone areas; load order constrains seeding | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:CAT-01 |
| FINDING-1521 | Support requests are stored but nothing delivers them or exposes them to an operator | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2003 | 'Refer a Friend' opens a gated Creator Programme application | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2010 | Explore hides search and all entry cards when the area or feed is unavailable | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2011 | Quiet Nearby empty state is a dead end with no way to change area | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2013 | Help topics are inert rows of raw server codes with no answers | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2015 | The launcher icon is a placeholder | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED | S7 |  |
| FINDING-2500 | Quiet Nearby alternatives arrive without photo attribution, so Android hides their photos and fetches each destination again | P2 | STILL VALID | REQUIRES COMBINED IMPLEMENTATION | AUDIT_RECONCILED | S3 | BAA:F-05 |
| FINDING-2502 | Photo and offline-map URLs depend on an undocumented ROVA_API_BASE_URL that defaults to http://localhost:8000 | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-3002 | Launch geography is not defined anywhere, so seeding scope, image coverage and map packages cannot be sized | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:UX-08 |
| FINDING-3003 | Offline Maps tab lists nothing until operator-built map packages are published for each launch area | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-3501 | Duplicate destination records are offered as separate quieter alternatives, sometimes twice in the three cards shown | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:CAT-07, RDI:BT-003, RDI:LOC-008, RDI:QA-05 |
| FINDING-3502 | A chosen area is searched as a circle around its reference point, not as the area: 'South Goa' returns North Goa places and none of its southern beaches | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4000 | Quiet Nearby waits for sequential paid-provider calls before it shows anything on first open, and the worst case exceeds the Android 30 s read timeout | P2 | STILL VALID | PARTIALLY RESOLVED | AUDIT_RECONCILED |  | RDI:QA-11 |
| FINDING-4001 | Default BestTime limits run out after about 15-16 first-time crowd lookups: one user or IP is request-limited after 15 per hour, and the shared daily budget stops live crowd data for everyone after 16 | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | RDI:COST-03 |
| FINDING-4500 | Venue-visit consent is recorded under a server-chosen disclosure version while the app shows a text bundled in the APK | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4502 | When only the token refresh fails (429, 5xx or network), every screen shows 'session expired', including public screens with cached data | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4503 | Per-IP limits on sign-in and refresh are shared by everyone behind one address, so other clients can block a user's token refresh | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4504 | Account deletion retried after a lost response is reported as failed, drops the Play subscription notice and runs logout cleanup instead of deletion cleanup | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4505 | Footprint and tip retries reuse the Idempotency-Key with a new location fix, so a retry after a lost response fails with 422 and editing then creates a duplicate | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4506 | Unhandled server errors write SQL parameters (user id, tip text, approximate location) to the application log | NONE | STILL VALID | ALREADY RESOLVED | AUDIT_RECONCILED | S1 |  |
| FINDING-4516 | Queued offline wishlist changes are deleted, unsent, when the user logs out or the session expires | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-5500 | Verified referrals cannot convert in live: conversion requires a verified paid Play purchase, which the live build cannot make | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-5501 | Product decision: ROVA Plus has no launch-ready benefit, because both non-deferred Plus benefits are unavailable in live | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-5502 | Footprint points are promised to every user, but only active approved creators can earn them | P2 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-527 | Destination hero downloads original-size photos | P3 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-528 | Search accepts 100 characters but the server limit is 80 | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-529 | Search errors have no retry action | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-530 | Several screens hard-code English strings | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-531 | Inbox is reachable only from Profile and no unread indicator is shown | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-532 | Footprint and tip drafts are lost on process death | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-533 | Photo upload rejects common phone photos and reports every failure the same way | P3 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-534 | Map discovery hides a failed nearby request | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-535 | Destination retry sends the same request twice | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-536 | The Explore hero requests a 50-item Hidden Gems page to show one card | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-538 | Photo-book pages ignore EXIF orientation | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1013 | Malformed cursors cause HTTP 500, and 500 responses drop the X-ROVA-Mode and X-Request-Id headers | P3 | STILL VALID | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-1014 | Unknown references and explicit nulls produce HTTP 500 instead of a 4xx | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1020 | OpenAPI error responses do not match the implementation | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1021 | Footprint review limit differs between create (100) and update (200) | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1022 | Authorized source readings with a visitor count but no capacity are accepted and never published | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1023 | Free Local Awareness cap is applied before the category filter with no truncation signal | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1025 | Local Experiences: the audit brief lists it as launch proposition, the approved repository spec excludes it | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-2009 |
| FINDING-1026 | Discovery API has no category list and search ignores alternative and local-language names | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | FINDING-1517, RDI:CAT-04 |
| FINDING-1027 | Some notification preferences have no producer and creator rejection sends no notification | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1029 | Destination distance fields do not mean distance from the user | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1510 | Reaction and vote counters are not recomputed when the reacting account is deleted | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1511 | Repeated footprint or tip submissions without an Idempotency-Key create duplicate rows | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1513 | No retention for predictions, notifications, push deliveries, dead jobs, support rows or orphan media | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  | BAA:F-20 |
| FINDING-1514 | Migration downgrade fails on a database with data although documentation says every downgrade works | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1515 | Out-of-range coordinates are silently coerced and no constraint checks coordinate validity | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1516 | A bbox wider than 180 degrees is accepted and returns an empty result | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1519 | Several foreign keys have no supporting index | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1520 | Database schema document omits the reward and BestTime tables | P3 | STILL VALID | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-2016 | Development status says Explore renders server sections; it does not | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2501 | Setup's crowd-contribution grant (currently uncalled) sends the placeholder disclosure version and is refused by the server | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2503 | Crowd invariants that keep stale values off the screen are enforced in backend code but absent from the contract and its tests | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2504 | Android drops some server error codes: invalid referral code becomes 'not found', a suspended account becomes 'session expired' | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2505 | Android contract documents quote pin 0.7.0 with two different hashes; the enforced pin is 0.11.0 | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2506 | The app never checks the server's contract version, so a non-additive backend change would surface only as per-screen decode failures | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-2507 | OpenAPI marks the ten optional-sign-in operations (Explore, destination detail, Quiet Nearby, crowd conditions and others) as bearer-required | NONE | STILL VALID | ALREADY RESOLVED | AUDIT_RECONCILED | S1 |  |
| FINDING-3503 | Onboarding and Quiet Nearby promise live, real-time crowd insight that a default live deployment cannot supply | P3 | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  |  |
| FINDING-4002 | Every fetch=demand request, including cache hits and repeats by one user, counts toward a venue's 'hot' status, which drives paid typical-week refreshes and the optional proactive live plan | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4003 | BestTime documentation gives a 20 s provider timeout; the code default is 40 s, longer than the Android 30 s read timeout | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4507 | A suspended account can still sign in and receive a session; every call then fails with a generic 'no access' | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4508 | Discovery screens treat 'permission denied', 'location services off' and a fix timeout the same way: they ask to choose an area | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4509 | With approximate location only, footprint and tip verification tell the user to 'try again in a moment', which cannot succeed | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4510 | The personal data export file stays in the app cache after logout and after account deletion | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4511 | When the database is unavailable the API answers 500 internal_error with no Retry-After, indistinguishable from a bug | NONE | STILL VALID | ALREADY RESOLVED | AUDIT_RECONCILED | S1 |  |
| FINDING-4512 | Malformed bodies and captive-portal redirects hide valid cached content behind a generic error | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4513 | An Idempotency-Key whose first request was interrupted keeps answering 409 for up to 48 hours | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4514 | OkHttp connection-failure retry can resend non-idempotent POSTs such as token refresh and account deletion | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-4515 | Settings calls crowd contribution 'anonymous' although contribution records are keyed to the account | P3 | STILL VALID | STILL VALID | AUDIT_RECONCILED |  |  |
| FINDING-1008 | Approved user photos stay publicly downloadable after the footprint or tip is deleted or sharing is revoked | P2 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1501 |
| FINDING-1015 | No backend model for contributor, editorial or demonstration profiles with travel posts | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1502 |
| FINDING-1028 | Wishlist returns saved entries with destination=null after a destination is deactivated | P3 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1508 |
| FINDING-1500 | Listing or editing footprints returns HTTP 500 once a destination they reference is deactivated | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1001 |
| FINDING-1512 | Opening hours parsed from OpenStreetMap are stored and served as 'verified' | P2 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1006 |
| FINDING-1517 | Search ignores alternative and localised destination names | P3 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1026 |
| FINDING-2000 | ROVA Plus sells 'Advanced 3D terrain', which is not built | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-506 |
| FINDING-2001 | Plus crowd predictions cannot be delivered at launch but are sold as a benefit | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1003 |
| FINDING-2004 | A manual area cannot be cleared; the app never returns to device location | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-500 |
| FINDING-2005 | Terms and Privacy are not openable anywhere in the app | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-502 |
| FINDING-2006 | Community Footprints (public photos and text) have no report control | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-539 |
| FINDING-2007 | Push notifications are offered but no device token is ever registered | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-505 |
| FINDING-2008 | The planned 100 profiles and travel posts have no product surface | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-508 |
| FINDING-2009 | Launch brief lists Local Experiences, which the approved spec excludes | P3 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-1025 |
| FINDING-2012 | Location permission is not requested in context after setup | P2 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-501 |
| FINDING-2014 | Footprint and tip deep links resolve only from the local cache | P3 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-526 |
| FINDING-2017 | No one can get past sign-in until Google OAuth client ids exist; there is no guest path | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-509 |
| FINDING-504 | Refer a Friend cannot be completed: the Explore card promises creator-only referral points to every user, and no screen lets a referred user enter a creator's code | P1 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-2002 |
| FINDING-511 | Quiet Nearby's hero depends only on nearby_favourites | P2 | DUPLICATE | DUPLICATE | AUDIT_REVIEW |  | = FINDING-3001 |

## DIFF: Differential full-stack integration audit (PR #17)

`audit/differential-63bcb0e` @ `b3920fe`, path `docs/audit/full-stack-integration-differential`. Audited: 63bcb0e (A) and 68cbe70 (B).

| ID | Title | Severity | A | B | Evidence (B) | Step | Duplicate of / related |
|---|---|---|---|---|---|---|---|
| FINDING-7000 | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither | P1 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED | S5 |  |
| FINDING-7001 | The shared stale-data banner was removed, so stale cached content shows no age on most screens | P2 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7002 | Community cards strip '(demo)' and '(simulated)' from author names in every build | P2 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7003 | Creator application form requires both an Instagram and an X profile, while contract 0.11.0 to 0.14.0 and every backend branch accept either one | P2 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7004 | With a 0.12.0+ backend (#11-#15), presence events the 63bcb0e app sends after a location withdrawal and re-grant are answered 'stale' and silently dropped | P2 | NOT APPLICABLE | NEW - OPEN | AUDIT_REVIEWED | S1 | RDI:LOC-012 |
| FINDING-7005 | Merging PR #14 or #15 into main leaves Android contract checks failing: pin still 0.12.0 and QuietAlternativeDto lacks primary_photo | P2 | NOT APPLICABLE | NEW - OPEN | AUDIT_REVIEWED | S3 | BAA:F-05 |
| FINDING-7006 | minSdk 33 is undocumented on main: ADR and setup docs still say 26, and code cites performance docs that exist only on the snapshot branch | P3 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7007 | Crowd sheet fetch=demand has no response deadline: two sequential provider calls with a 40 s per-call timeout can outlast the Android 30 s read timeout | P3 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7008 | Backend accepts any platform's link in either handle field and stores only the username | P3 | NEW - OPEN | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7009 | Migration 0016 SQL function and its Python twin round .5 busyness values differently | P3 | NOT APPLICABLE | NEW - OPEN | AUDIT_REVIEWED |  |  |
| FINDING-7010 | Migration 0016 as shipped in PR #14 cannot be re-run after an interrupted backfill; PR #15 fixes it by editing the same revision | P3 | NOT APPLICABLE | NEW - OPEN | AUDIT_REVIEWED | S3 |  |

## BAA: Backend architecture audit 2026-12-29 (PR #12)

`docs/backend-architecture-audit` @ `00106ad`, path `docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md`. Audited: 21b66d1.

| ID | Title | Severity | A | B | Evidence (B) | Step | Duplicate of / related |
|---|---|---|---|---|---|---|---|
| BAA:F-01 | Owner performance testing runs on a debug-only build | Critical (for the investigation itself). | RESOLVED | RESOLVED | STATIC_CHECK |  |  |
| BAA:F-02 | Tab switches use the default NavHost transition | High. | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | ANDPERF:P1-01 |
| BAA:F-03 | Tab roots decode large PNG artwork synchronously on the main thread | High. | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | ANDPERF:P0-07 |
| BAA:F-04 | Cached data is not shown before the network answers (network-first cache) | High. | PARTIALLY RESOLVED | PARTIALLY RESOLVED | AUDIT_RECONCILED |  | FINDING-522, ANDPERF:P1-03 |
| BAA:F-05 | Quiet Nearby makes one destination-detail request per alternative to find a credited photo | High. | STILL VALID | REQUIRES COMBINED IMPLEMENTATION | AUDIT_RECONCILED |  | FINDING-2500, FINDING-523, FINDING-7005 |
| BAA:F-06 | The Quiet Nearby tab waits for a fresh location fix before any request | Medium. | UNKNOWN | UNKNOWN | SOURCE_CLAIM |  | ANDPERF:P1-05, ANDPERF:P1-08 |
| BAA:F-07 | Offline Maps tab creates up to two live MapLibre views as thumbnails | Low–Medium. | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | ANDPERF:P1-07 |
| BAA:F-08 | Throughput is limited by Python CPU in a single process | High. | STILL VALID | CLAIMED PARTIALLY RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-09 | Single-flight followers hold a database connection in an open transaction while they wait | High. | STILL VALID | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-10 | No database statement, command or idle-transaction timeouts | High (reliability). | STILL VALID | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-11 | Idempotent mutations check out extra connections while the request connection is held | Low. | STILL VALID | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-12 | Reads write to the database | Low. | STILL VALID | UNKNOWN | SOURCE_CLAIM |  |  |
| BAA:F-13 | Pool sizing and worker multiplication | Medium. | STILL VALID | CLAIMED PARTIALLY RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-14 | `pool_pre_ping=True` adds a round trip to every checkout | Low. | STILL VALID | UNKNOWN | SOURCE_CLAIM |  |  |
| BAA:F-15 | No response compression for JSON | Medium. | STILL VALID | RESOLVED | AUDIT_RECONCILED |  |  |
| BAA:F-16 | No HTTP caching headers on public, cacheable reads | Medium. | STILL VALID | RESOLVED | AUDIT_RECONCILED |  |  |
| BAA:F-17 | Global trigram search with OFFSET pagination | Medium (Measure). | STILL VALID | CLAIMED PARTIALLY RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-18 | Destination detail runs about 15 sequential queries | Low–Medium. | STILL VALID | CLAIMED PARTIALLY RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-19 | Index coverage is appropriate for current access paths | Informational (verified). | INFORMATIONAL | INFORMATIONAL | SOURCE_CLAIM |  |  |
| BAA:F-20 | `crowd_aggregates` retention of 400 days is unbounded by venue count | Low now, Medium at scale. | STILL VALID | STILL VALID | SOURCE_CLAIM |  | FINDING-1513 |
| BAA:F-21 | Global advisory lock serializes credit reservations | Low. | STILL VALID | UNKNOWN | SOURCE_CLAIM |  |  |
| BAA:F-22 | No backup, restore drill or point-in-time recovery for production | Critical before launch. | STILL VALID | STILL VALID | SOURCE_CLAIM |  | FINDING-1018 |
| BAA:F-23 | Reference data is re-read on every request | Low–Medium. | STILL VALID | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-24 | No Redis is needed for caching today | Informational. | INFORMATIONAL | INFORMATIONAL | SOURCE_CLAIM |  |  |
| BAA:F-25 | The Postgres job queue is sufficient | Informational (verified). | INFORMATIONAL | INFORMATIONAL | SOURCE_CLAIM |  |  |
| BAA:F-26 | Real-time crowd delivery: polling with freshness metadata is the right model | Informational. | INFORMATIONAL | INFORMATIONAL | SOURCE_CLAIM |  |  |
| BAA:F-27 | Rate limits, circuit breaker and provider semaphore are per process | Medium. | STILL VALID | CLAIMED RESOLVED | SOURCE_CLAIM |  | RDI:COST-07 |
| BAA:F-28 | Trusted-proxy configuration lets clients choose their IP | Critical before exposure. | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1011 |
| BAA:F-29 | Anonymous billable demand | Critical before launch. | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1010 |
| BAA:F-30 | Public read endpoints have no rate limit | Medium. | STILL VALID | STILL VALID | SOURCE_CLAIM |  |  |
| BAA:F-31 | Request body size is unbounded | Medium. | STILL VALID | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| BAA:F-32 | Supply-chain hardening of the image | Low. | STILL VALID | UNKNOWN | SOURCE_CLAIM |  |  |
| BAA:F-33 | Crowd-signal manipulation | Medium (design limit). | STILL VALID | STILL VALID | SOURCE_CLAIM |  |  |
| BAA:F-34 | "I am going there" (visit intention) is not implemented | High (product gap). | DEFERRED | DEFERRED | SOURCE_CLAIM |  |  |
| BAA:F-35 | Quiet Nearby ranking is deterministic and ignores expected arrivals | High (product correctness). | DEFERRED | DEFERRED | SOURCE_CLAIM |  |  |
| BAA:F-36 | Live crowd coverage depends on a small paid-provider budget | High (strategic). | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1002 |
| BAA:F-37 | Radius and feasibility checks are straight-line only | Low (informational). | INFORMATIONAL | INFORMATIONAL | SOURCE_CLAIM |  |  |

## RDI: Regional destination and crowd intelligence audit (PR #18)

`docs/regional-destination-intelligence` @ `611dd8d`, path `docs/audit/regional-destination-intelligence`. Audited: 63bcb0e.

| ID | Title | Severity | A | B | Evidence (B) | Step | Duplicate of / related |
|---|---|---|---|---|---|---|---|
| RDI:CAT-01 | The catalogue is an unreviewed OSM extract with no launch content | P1 | OPEN | NOT ASSESSED | none |  | FINDING-3000, FINDING-1518 |
| RDI:CAT-02 | Well-known high-footfall places have no record or are stored under another name | P1 | OPEN | NOT ASSESSED | none |  |  |
| RDI:CAT-03 | Nearby and Explore lists are dominated by parks and capped at the nearest 200 | P1 | OPEN | NOT ASSESSED | none |  |  |
| RDI:CAT-04 | Name search ignores alternative and local-language names | P2 | OPEN | NOT ASSESSED | none |  | FINDING-1026 |
| RDI:CAT-05 | Curated name and category edits are overwritten by OSM refresh and there is no curation write path | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:CAT-06 | Running Wikidata enrichment on the loaded catalogue would create duplicates | P2 | OPEN | NOT ASSESSED | none |  | FINDING-1507, FINDING-3000 |
| RDI:CAT-07 | Likely duplicate records exist and no read path suppresses them | P2 | OPEN | NOT ASSESSED | none |  | FINDING-3501 |
| RDI:CAT-08 | Opening hours are sparse and marked verified without review | P2 | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1006 |
| RDI:CAT-09 | Catalogue contains private homes and non-visitor records | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:CAT-10 | Default geofence radius does not match large or dense venues | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:CAT-11 | Locality is missing or inconsistent for half of Maharashtra | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:CAT-12 | No spatial index on destination boundaries | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-001 | No Maharashtra or Bengaluru destination has verified BestTime coverage | P1 | OPEN | NOT ASSESSED | none |  | FINDING-1002 |
| RDI:BT-002 | Typical week is never refreshed from the current Android app | P2 | OPEN | NOT ASSESSED | none |  | RDI:CI-09 |
| RDI:BT-003 | Duplicate catalogue records of one place each pay a new forecast; the later one ends ambiguous with no data | P2 | OPEN | NOT ASSESSED | none |  | FINDING-3501 |
| RDI:BT-004 | Weak geocoding inputs for the launch catalogue | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-005 | Official credit rules conflict or are silent where ROVA depends on them | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-006 | Caching, retention, attribution and analysis rights remain unconfirmed | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-007 | Account plan, balance, live entitlement and credit expiry are unknown after key rotation | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-008 | main lacks the paid-call protections that exist on unmerged #11, #13, #14 | P2 | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1010 |
| RDI:BT-009 | ROVA crowd levels from provider data are ROVA's own thresholds on a venue-relative scale, with no confidence | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-010 | Android sends fetch=demand on every crowd-sheet instance and on Quiet Nearby first load, retry and refresh | P3 | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-524 |
| RDI:BT-011 | Unsupported and rejected matches are retried with the same query after each 30-day cooldown, contrary to ADR-B034 | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-012 | Provider mappings exist only in the operational database | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-013 | Destination types the Maharashtra launch leans on are the weakest for BestTime | P2 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-014 | A correctly named provider point up to 1.5 km away is accepted for large places; its footprint is undocumented | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-015 | No dated historical observations are offered | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:BT-016 | query_week and get_venue implemented but unused; get_venue uses the private key where the docs example uses the public key | P3 | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-001 | Venue presence has no consumer: it never feeds conditions, heatmap or Quiet Nearby, and public display is off by default | high | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-002 | Edge-distance rule makes most eligible venues unconfirmable at ordinary accuracy | high | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-003 | Excursion clusters and shopping streets lack usable boundaries | high | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-004 | No further check for a user who stays inside a large monitoring circle and reaches the venue after the 60-minute recheck sequence | medium | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-005 | Background location and fine location are at risk under Google Play policy | critical | OPEN | NOT ASSESSED | none |  | FINDING-4501 |
| RDI:LOC-006 | Dwell and heartbeat depend on WorkManager and background fixes, which Doze and background limits defer; never device-tested | medium | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-007 | Footprint verification uses a default radius around one point and ignores the polygon | medium | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-008 | Duplicate records split presence and footprints for one place | medium | OPEN | NOT ASSESSED | none |  | FINDING-3501 |
| RDI:LOC-009 | Indoor attribution is venue-container only; some categories are wrong | low | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-010 | Distances from an approximate fix are shown without qualification | low | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-011 | A cohort of 10 unexpired contributors per venue is unlikely to be reached at launch | medium | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-012 | main lacks the consent-generation guard: a queued event can count after withdrawal and regrant | medium | OPEN | CLAIMED RESOLVED | SOURCE_CLAIM |  | FINDING-7004 |
| RDI:LOC-013 | Onboarding mentions consent for crowd estimation but offers no control; related code and strings are unused or stale | low | OPEN | NOT ASSESSED | none |  |  |
| RDI:LOC-014 | Privacy design is sound: on-device polygon check, no coordinates or history in presence, expiry, withdrawal purge, manual area without permission | info | INFORMATIONAL | INFORMATIONAL | SOURCE_AUDIT |  |  |
| RDI:CI-01 | First-party presence can feed neither a label nor a later model. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-02 | The contributor-sample level is a percentile among the venue's own windows that had at least 10 contributors (`CR/engine.py:119-142`). | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-03 | Prediction validation scores the model against ROVA's own levels, not against an independent reference. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-04 | Disagreement is hidden by precedence, not by averaging. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-05 | Quiet Nearby still compares venue-relative levels across venues when both are ROVA contributor-sample levels. | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1004 |
| RDI:CI-06 | A provider live "low" means at most 40 % of the venue's busiest typical hour, a ROVA cut-off (`read.py:35-41`; | not assigned by source | OPEN | NOT ASSESSED | none |  | RDI:QA-03 |
| RDI:CI-07 | An expired live reading and a reading that was never fetched produce identical output. | not assigned by source | OPEN | NOT ASSESSED | none |  | FINDING-514 |
| RDI:CI-08 | Every confidence value in the crowd domain is a fixed rule with no recorded derivation: `authorized_source` always high (`CR/engine.py:236`); | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-09 | At launch, crowd information will mostly be FORECAST, and it expires. | not assigned by source | OPEN | NOT ASSESSED | none |  | RDI:BT-002 |
| RDI:CI-10 | The code never turns participating users into attendance (`CR/schemas.py:45-49`; | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-11 | Small first-party counts cannot show direction reliably. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:CI-12 | k = 10 is a disclosure-control threshold ("k-anonymity threshold", `BE/core/config.py:72`; | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-02 | With the shared hourly cache ROVA already has, paid calls are limited by the number of destinations and open hours, not by the number of users. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-01 | BestTime's "Pro Venues" plan is a ladder, not a single 50-venue package: $96 (50 venues), $119 (100), $149 (500), $249 (1,000) a month, live included. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-04 | A live-capable plan has a floor of about $96 to $119 a month (₹8,989 to ₹11,143 before tax). | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-03 | ROVA's current ledger caps (100 forecast-bucket credits a month, 200 total) are below the need of even 10 DAU | not assigned by source | OPEN | NOT ASSESSED | none |  | FINDING-1002, FINDING-4001 |
| RDI:COST-11 | Calling the provider on every interaction (strategy A) costs 20,000, 205,000 and 2,049,000 credits a month at 100, 1,000 and 10,000 DAU ($252, $834, $2,678 on Pro Usage) | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-05 | Any `active` destination can be paid for: there is no curated or footprint allowlist, and Quiet Nearby enriches from the 200 nearest records. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-06 | The ledger counts credits only. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-07 | On `main` an anonymous caller can spend budget, and the only per-caller limit is per-IP in memory. | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1010 |
| RDI:COST-08 | Alerts are log lines and rows; | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-09 | A restored database has an empty ledger and no mappings, so limits forget the month's spend and mappings are bought again (BT-012) | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:COST-10 | Per-IP limits are shared by all users behind one carrier-grade NAT address, which is common on Indian mobile networks. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:QA-01 | 0 of 170 computed launch candidates have any alternative with usable crowd information. | not assigned by source | OPEN | NOT ASSESSED | none |  | FINDING-1002 |
| RDI:QA-02 | FINDING-1004 is still open on `main` and on every active branch. | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-1004 |
| RDI:QA-03 | The BestTime `verified_low` reason says "Quieter than usual for this place right now" while the level only says "at most 40 % of this venue's weekly peak"; | not assigned by source | OPEN | NOT ASSESSED | none |  | RDI:CI-06 |
| RDI:QA-04 | FINDING-3500 is still open on `main`: for hero requests every alternative's distance is from the hero and is printed as a bare "km" | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-3500 |
| RDI:QA-05 | FINDING-3501 is still open; | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-3501 |
| RDI:QA-06 | With no crowd data, 52 of the 153 first-three alternative slots for scenario A are unusable (the origin itself, a different experience, or a low-quality record); | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:QA-07 | Paid enrichment picks candidates in that same rank order, so the same unusable candidates get first claim on the 3 paid slots: 52 of 153 targets for scenario A | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:QA-08 | The nearest-200 cap, not the 15 km radius, sets the search area: 2.7 to 10.8 km for scenario A; | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:QA-09 | If only the curated set is published, 11 of 51 scenario-A destinations have 3 or more experience-compatible alternatives; | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:QA-10 | Open status, accessibility, seasonal restriction and temporary closure cannot gate alternatives: 401 of 2,967 surviving origin–alternative pairs have parsed OSM hours (p… | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:QA-11 | FINDING-4000 is still present on `main`; | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-4000 |
| RDI:UX-01 | Explore shows no destinations to any user (FINDING-510 is still open). | not assigned by source | DUPLICATE | DUPLICATE | SOURCE_CLAIM |  | = FINDING-510 |
| RDI:UX-02 | Quiet Nearby has no featured place at launch. | not assigned by source | OPEN | NOT ASSESSED | none |  | FINDING-3001 |
| RDI:UX-03 | A user cannot ask for quieter alternatives to a destination they chose. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:UX-04 | Without a hero, "Nearby Alternatives" is a nearest-places list. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:UX-05 | Unverified tiles show "No data" and discard the typical pattern the server sends. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:UX-06 | The destination page never asks for current data. | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:UX-07 | When the budget or request limit is hit on a venue that was never matched, the reason becomes `budget_limited`, and the app says "Live data temporarily unavailable" alth… | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:UX-08 | No screen knows which areas ROVA supports | not assigned by source | OPEN | NOT ASSESSED | none |  | FINDING-3002 |
| RDI:UX-09 | Promises the first session does not keep: "Know the crowds" (no launch destination has crowd data), "Discover hidden gems" (deferred; | not assigned by source | OPEN | NOT ASSESSED | none |  |  |
| RDI:UX-10 | None of the 184 shortlisted records has a photo or a description. | not assigned by source | OPEN | NOT ASSESSED | none |  | FINDING-3000 |
| RDI:UX-11 | With no area, Explore replaces the whole screen with the area prompt: the search icon and cards disappear, and there is no button to system Settings although the text me… | not assigned by source | OPEN | NOT ASSESSED | none |  |  |

## ANDPERF: Android performance implementation status

`snapshot/rova-pre-integration-audit` @ `b9abaf9`, path `docs/android/performance/IMPLEMENTATION_STATUS.md`. Audited: 18f170a + working tree (carried into 63bcb0e per owner).

| ID | Title | Severity | A | B | Evidence (B) | Step | Duplicate of / related |
|---|---|---|---|---|---|---|---|
| ANDPERF:P0-01 | Release-like `demoPerf` variant | roadmap item | RESOLVED | RESOLVED | STATIC_CHECK |  |  |
| ANDPERF:P0-02 | `backup_rules.xml` lint errors | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P0-03 | R8 runtime check | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P0-04 | Time-to-full-display hook | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P0-05 | Test-task fix | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P0-06 | M0 "before" measurements | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P0-07 | Async bundled artwork | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | BAA:F-03 |
| ANDPERF:P0-08 | Bounded Creator stage cache | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-01 | Shorter tab reveal | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | BAA:F-02 |
| ANDPERF:P1-02 | Crowd display rule, source label, map pin expiry | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-02b | Crowd display rule, source label, map pin expiry | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:M-01 | Crowd display rule, source label, map pin expiry | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-03 | Cache-first feed stream and device-area memo | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | BAA:F-04 |
| ANDPERF:P1-04 | Explore refresh lifecycle and saved content | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-05 | Quiet Nearby requests and refresh | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | BAA:F-06 |
| ANDPERF:M-02 | Quiet Nearby requests and refresh | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:M-03 | Quiet Nearby requests and refresh | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-06 | Quiet Nearby recomposition, ordering, touch targets | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-07 | Offline Maps thumbnails | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | BAA:F-07 |
| ANDPERF:P1-08 | Lifecycle-bound GPS | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  | BAA:F-06 |
| ANDPERF:P1-09 | Postcard atlases split | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-10 | Saved device-area feed on cold start (optional) | roadmap item | OPEN | OPEN | SOURCE_CLAIM |  |  |
| ANDPERF:P1-11 | Destination hero thumbnail | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-12 | Owner media fetcher | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-13 | Lazy MapLibre initialization | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-14 | Bounded start gate | roadmap item | BLOCKED | BLOCKED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-15 | MapLibre renderer A/B | roadmap item | DEFERRED | DEFERRED | SOURCE_CLAIM |  |  |
| ANDPERF:P1-16 | One bundled-asset lookup | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-02 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-04 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-07 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-09 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-11 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-12 | Sticker and intro art, GeoJSON diffing, rendering polish, Compose reports, request hygiene, debug StrictMode | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:P2-01_P2-03_P2-05_P2-06_P2-08_P2-10_P2-13_to_P2-17_P3 | Not done: P2-01, P2-03, P2-05, P2-06, P2-08, P2-10, P2-13 to P2-17, P3 | roadmap item | OPEN | OPEN | SOURCE_CLAIM |  |  |
| ANDPERF:D12 | D12 (Onboarding line is now "Know the crowds. Find your calm.") | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
| ANDPERF:minSdk_26_to_33 | minSdk 26 to 33 (MINSDK33_ADR_AMENDMENT.md) | roadmap item | RESOLVED | RESOLVED | STATIC_CHECK |  |  |
| ANDPERF:Quiet_Nearby_pull-to-refresh_and_swipes | Quiet Nearby pull-to-refresh and swipes (Added after the first review round, at your request) | roadmap item | CLAIMED RESOLVED | CLAIMED RESOLVED | SOURCE_CLAIM |  |  |
