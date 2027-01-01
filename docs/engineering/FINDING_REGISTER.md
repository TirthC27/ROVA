# ROVA finding register

Machine-readable register: [`FINDING_REGISTER.json`](FINDING_REGISTER.json). It is the source of truth; this page summarises it. Governance: [`.kiro/steering/rova-audit-driven-development.md`](../../.kiro/steering/rova-audit-driven-development.md).

Created 2027-01-01. Statuses describe `main` at `63bcb0e` (contract 0.11.0, Android minSdk 33) unless a record says otherwise. Backend stack #11 -> #13 -> #14 -> #15 (contract 0.14.0, head 68cbe70) is open and unmerged.

No finding is VERIFIED yet. VERIFIED requires the regression checklist in the steering document, with test and review evidence recorded in the JSON. Audit statements such as ALREADY RESOLVED or Done are recorded as IMPLEMENTED at most.

## Counts

| Source | OPEN | CONFIRMED | IN PROGRESS | IMPLEMENTED | PARTIALLY RESOLVED | BLOCKED | INTENTIONALLY DEFERRED | Total |
|---|---|---|---|---|---|---|---|---|
| full-stack-integration | 0 | 111 | 6 | 1 | 9 | 2 | 1 | 130 |
| full-stack-integration-differential | 0 | 11 | 0 | 0 | 0 | 0 | 0 | 11 |
| sprint4.5-integrated-validation | 4 | 1 | 24 | 3 | 0 | 0 | 0 | 32 |
| backend-architecture-audit | 16 | 0 | 12 | 0 | 0 | 1 | 0 | 29 |
| android-performance-audit | 18 | 0 | 0 | 37 | 3 | 1 | 1 | 60 |
| **All** | **38** | **123** | **42** | **41** | **12** | **4** | **2** | **262** |

47 duplicate or merged IDs are kept as aliases on their canonical record. 10 informational records (no defect) are listed at the end.

## Status meanings

| Status | Meaning |
|---|---|
| OPEN | Reported by an audit; not yet re-verified against the current source snapshot. |
| CONFIRMED | Independently reviewed and revalidated as still present on a recent snapshot of the current source. |
| PLANNED | Assigned to an approved implementation batch; work not started. |
| IN PROGRESS | A fix exists on an unmerged branch or is being built; not on main. |
| IMPLEMENTED | Code change present on the stated snapshot; regression checklist not completed. |
| VERIFIED | Regression checklist (steering section 6) completed with recorded test and review evidence against the stated snapshot. Never set merely because code changed. |
| PARTIALLY RESOLVED | Part of the resolution is present; the remainder is recorded in remainingLimitations. |
| BLOCKED | Cannot progress until a named dependency (decision, host, data) is met. |
| SUPERSEDED | Replaced by a later finding or decision; supersededBy names it. |
| INTENTIONALLY DEFERRED | Product owner chose to defer (for example Hidden Gems). |
| REOPENED | Was IMPLEMENTED or VERIFIED; a later check found it present again. |

Rules applied when seeding:

- Status describes main (currentSourceSnapshot) unless statusBasis says otherwise.
- A fix on an unmerged branch is IN PROGRESS, never IMPLEMENTED.
- Audit resolution claims (ALREADY RESOLVED, Done) map to IMPLEMENTED at most; VERIFIED needs steering section 6 evidence recorded here.
- Original finding IDs are never renumbered. Duplicates are kept as aliases on the canonical record with their original source.
- Overlaps that no source states explicitly are recorded as relatedFindings with relation 'possible overlap', not merged.
- Every status change appends to statusHistory with date, author, evidence and source snapshot.

## Sources and precedence

| Source | Where | Audited snapshot | Review | Precedence |
|---|---|---|---|---|
| full-stack-integration | `docs/audit/full-stack-integration/README.md` on `audit/full-stack-integration` (PR #16, open draft) | 21b66d148f5c474e3d59be78e90ea65ceed542bf | Independent review (agent J): round 0 CHANGES REQUESTED, round 1 APPROVED (12-review/REVIEW_VERDICT.md) | Superseded for current status by the differential audit; kept as the canonical record of each finding. |
| full-stack-integration-differential | `docs/audit/full-stack-integration-differential/DIFFERENTIAL_AUDIT_REPORT.md` on `audit/differential-63bcb0e` (PR #17, open draft) | 63bcb0e525d6ff1c9c148ea19a058875fc01ead7 (Baseline A) and 68cbe7066c9447a27caf8f0f661b6d67c69d3500 (Baseline B) | APPROVED (VERIFICATION_LIMITATIONS.json reviewVerdict; review rounds in .agents/tasks/rova-differential-audit/review/) | Latest independently reviewed audit for the current main snapshot; governs current status of FINDING-* records. |
| backend-architecture-audit | `docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md` on `docs/backend-architecture-audit` (PR #12, open) | 21b66d148f5c474e3d59be78e90ea65ceed542bf | Four review findings corrected and resolved (per docs/backend/PR_STACK_REVIEW_2026-12-30.md); review record not located |  |
| android-performance-audit | `docs/android/performance/IMPLEMENTATION_STATUS.md` on `snapshot/rova-pre-integration-audit` (no PR; branch not merged) | 18f170a888c4627eb2f9b72a3b715b2c4f635f4f + uncommitted working tree | Audit revision 2 CHANGES_REQUESTED (INDEPENDENT_REVIEW.md), answered in revisions 3-5; implementation review approved round 2 |  |
| sprint4.5-integrated-validation | `docs/validation/SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md` on `main (report); fix/sprint4-5-validation-defects (resolution, PR #11 open)` | 21b66d148f5c474e3d59be78e90ea65ceed542bf | Merged via PR #10; resolution report docs/validation/SPRINT4_5_DEFECT_RESOLUTION_REPORT.md on PR #11 | Included because the backend architecture audit deduplicates against DEF IDs. |

Only the Sprint 4.5 validation report is on `main`. The other audit directories exist only on their branches; read them there (see the steering document) without merging.

## Missing dependencies

- **Regional destination intelligence audit**: not found. No entries created.
- **Community architecture audit**: not found. No entries created. Partial community coverage exists in docs/audit/full-stack-integration-differential/COMMUNITY_STATUS.json.
- **Android performance area reports and phase 2 finding register (.agents/tasks/android-perf-audit/**: audit/build.md, ui.md, media.md, data.md, phase2/FINDING_REGISTER.md, impl-review/impl-gate.json)**: not pushed. Android entries use the C.1 index and C.2 details only; review-round IDs (F-01..F-24, C1..C10, P-01..P-10) are not registered as findings.
- **Backend architecture audit review record (the four PR #12 review findings)**: not located. Review evidence cites PR_STACK_REVIEW_2026-12-30.md only.
- **Android performance verification on main 63bcb0e**: not performed by any audit. Android IMPLEMENTED statuses refer to snapshot b9abaf9, which is not an ancestor of main.
- **TirthC27/ROVA-HIDDEN-GEMS-RESEARCH** (Hidden Gems research (capability-audit.md, rova-contract-audit.md, licensing-audit.md and others)): Not ingested: Hidden Gems is intentionally under development. Inspect when Hidden Gems work is approved.

## Product decisions applied

- **PD-2027-01-01-1**: Initial geography is selected Maharashtra and Bengaluru locations. Affects: UNRESOLVED_DECISIONS D2, FINDING-3002, FINDING-3000, FINDING-3003. Remaining: Exact locations and boundaries still to be named.
- **PD-2027-01-01-2**: Initial crowd intelligence uses BestTime and ROVA's own location capabilities. Affects: UNRESOLVED_DECISIONS D3, FINDING-1002, FINDING-4001, FINDING-1010, FINDING-3001, FINDING-3503, F-36, DEF-06. Remaining: Launch BestTime budget and limits.
- **PD-2027-01-01-3**: Hidden Gems remains intentionally under development.
- **PD-2027-01-01-4**: Initial destination and community data population happens before general integration implementation; minimum technical prerequisites for seeding may be implemented first. Affects: Differential roadmap phase 4 (B0-0..B0-9, B1-1..B1-3), docs/audit/full-stack-integration-differential/SEEDING_READINESS.json.
- **PD-2027-01-01-5**: AI itineraries, bookings and telecom integrations are outside the current launch scope unless explicitly approved. Affects: Backend audit E.7, P3-6, P3-7.

Open decision registers: `docs/audit/full-stack-integration/UNRESOLVED_DECISIONS.md (D1-D12)`; `docs/audit/full-stack-integration-differential/DISPUTED_CONCLUSIONS.json`; `docs/BLOCKERS.md (main)`; `docs/backend/INFRASTRUCTURE_COST_POLICY.md section 11 (main)`; `docs/validation/SPRINT4_5_DEFECT_RESOLUTION_REPORT.md section 1 'Decisions for the founder' (PR #11)`.

## Launch-blocking findings not resolved on main

`blocks.launch` is true on the current baseline and the status is not IMPLEMENTED or VERIFIED.

| ID | Sev | Status | Title | Proposed tasks |
|---|---|---|---|---|
| FINDING-500 | P1 | CONFIRMED | A manually chosen area can never be cleared, so device location is never used again | B4-1 |
| FINDING-503 | P1 | CONFIRMED | Consents are recorded against a placeholder policy version 'pending-b13' | B6-2 |
| FINDING-506 | P1 | CONFIRMED | ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable | B10-1 |
| FINDING-509 | P1 | CONFIRMED | Live build configuration is empty; without it no user can get past sign-in | B6-1 |
| FINDING-539 | P1 | CONFIRMED | Community footprints cannot be reported from the app | B4-3 |
| FINDING-1000 | P1 | IN PROGRESS | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals | B2-1 |
| FINDING-1001 | P1 | CONFIRMED | GET /footprints fails permanently for a user once any visited destination is deactivated | B5-1 |
| FINDING-1002 | P1 | CONFIRMED | With default live configuration no destination has a current crowd reading | B8-3 |
| FINDING-1003 | P1 | CONFIRMED | Plus crowd predictions are sold as a feature but cannot be produced in live | B8-7 |
| FINDING-1018 | P1 | CONFIRMED | Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open | B6-1 |
| FINDING-1501 | P1 | CONFIRMED | Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked | B7-3 |
| FINDING-2002 | P1 | CONFIRMED | New users cannot enter a referral code, so verified referrals are impossible | B4-5 |
| FINDING-3000 | P1 | CONFIRMED | The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues | B0-2 |
| FINDING-3500 | P1 | CONFIRMED | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance | B8-1 |
| FINDING-4501 | P1 | CONFIRMED | Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open | B6-3 |
| FINDING-2015 | P2 | CONFIRMED | The launcher icon is a placeholder | B10-3 |
| FINDING-7000 | P1 | CONFIRMED | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither | N-1 |

## Full-stack integration audit (baseline, reconciled by the differential audit)

| ID | Aliases | Sev | Status | Layer | Title | Batch / basis |
|---|---|---|---|---|---|---|
| FINDING-500 | FINDING-2004 | P1 | CONFIRMED | android-ui, android-data | A manually chosen area can never be cleared, so device location is never used again | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-502 | FINDING-2005 | P1 | IMPLEMENTED | android-ui | Terms of Service and Privacy Policy cannot be opened anywhere in the app | Differential audit classifies it ALREADY RESOLVED on main 63bcb0e (main (Android: cab2a85 legal links, carried into 63bcb0e by 9302111)).... |
| FINDING-503 |  | P1 | CONFIRMED | android-logic, contract, content | Consents are recorded against a placeholder policy version 'pending-b13' | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-505 | FINDING-2007 | P1 | CONFIRMED | android-logic, android-data | Push notifications are not implemented, but the app requests permission and offers push and crowd alerts | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-506 | FINDING-2000 | P1 | CONFIRMED | android-ui, android-logic | ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-507 |  | P1 | CONFIRMED | android-logic | Live builds have no billing implementation, so ROVA Plus cannot be bought | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-508 | FINDING-2008 | P1 | CONFIRMED | android-ui, contract, content | Android cannot show community profiles or travel posts that the seeding plan assumes | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-509 | FINDING-2017 | P1 | CONFIRMED | infrastructure, android-logic | Live build configuration is empty; without it no user can get past sign-in | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-539 | FINDING-2006 | P1 | CONFIRMED | android-ui | Community footprints cannot be reported from the app | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1000 |  | P1 | IN PROGRESS | backend-api | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals | Backend PR stack #11 -> #13 -> #14 -> #15 (unmerged) |
| FINDING-1001 | FINDING-1500 | P1 | CONFIRMED | backend-api, database | GET /footprints fails permanently for a user once any visited destination is deactivated | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1002 |  | P1 | CONFIRMED | backend-service, external-provider, infrastructure | With default live configuration no destination has a current crowd reading | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1003 | FINDING-2001 | P1 | CONFIRMED | backend-service | Plus crowd predictions are sold as a feature but cannot be produced in live | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1018 |  | P1 | CONFIRMED | infrastructure, external-provider | Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1501 | FINDING-1008, NEW-A-004 | P1 | CONFIRMED | backend-service, database | Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1502 | FINDING-1015 | P1 | CONFIRMED | database, content | Schema cannot represent the intended initial profiles: no profile fields and no account-type marker | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1503 |  | P1 | CONFIRMED | database, content | Community content model cannot hold editorial seed content without claiming verified visits | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2002 | FINDING-504 | P1 | CONFIRMED | android-ui | New users cannot enter a referral code, so verified referrals are impossible | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3000 |  | P1 | CONFIRMED | content, database, backend-service | The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3001 | FINDING-511 | P1 | CONFIRMED | content, backend-service, android-logic | Community-signal surfaces stay empty for the first users and cannot be filled truthfully by seeding | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3500 |  | P1 | CONFIRMED | android-ui, android-logic, contract, backend-api | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4501 |  | P1 | CONFIRMED | android-logic, docs | Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-501 | FINDING-2012 | P2 | CONFIRMED | android-ui, android-logic | Discovery screens never ask for location permission; returning users on a new install are never asked | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-510 |  | P2 | CONFIRMED | android-ui | Explore shows no destinations; the server's 'discover' section is rendered nowhere | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-512 |  | P2 | PARTIALLY RESOLVED | android-network, backend-api, contract | Uploaded photos fail to load for their owner while pending: images are fetched without a token | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, footprint photos only: OwnerMediaFetcherFacto... |
| FINDING-513 |  | P2 | PARTIALLY RESOLVED | android-ui | Estimated and predicted crowd values appear unqualified on the Quiet Nearby hero and cards | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: crowdSourceLabel); remainde... |
| FINDING-514 |  | P2 | PARTIALLY RESOLVED | android-ui, android-logic | Crowd values can stay 'current' on screen after they expire or after backgrounding | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: on-screen expiry, currentLe... |
| FINDING-515 |  | P2 | CONFIRMED | android-ui, android-data | Opening status can be shown from a days-old cached copy | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-516 |  | P2 | CONFIRMED | android-data, android-ui | Saved places never show crowd level or distance | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-517 |  | P2 | CONFIRMED | android-data | Saved places are not synced after sign-in until a list screen is opened | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-518 |  | P2 | CONFIRMED | android-data | Account theme and appearance are uploaded but never read back | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-519 |  | P2 | CONFIRMED | android-logic | OS location-permission changes are never reported to the server | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-521 |  | P2 | CONFIRMED | android-ui, android-logic | Community, Local Awareness and inbox lists cannot be refreshed while they stay open | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-522 |  | P2 | PARTIALLY RESOLVED | android-data, android-network | Most screens wait for the network even when a valid cached copy exists, and identical requests are not shared | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: CachedReads.stream for Expl... |
| FINDING-523 |  | P2 | CONFIRMED | android-logic, contract | One Quiet Nearby load can issue about 13 requests | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. Baseline B (unmerged stack): REQUIRES COMBINED IMPLEME... |
| FINDING-524 |  | P2 | PARTIALLY RESOLVED | android-logic | Android asks for on-demand crowd lookups on routine screen opens | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: cache fetch on automatic re... |
| FINDING-525 |  | P2 | PARTIALLY RESOLVED | android-ui | Demo data is not labelled: the demo ribbon is never drawn and demo wording is stripped | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: 'Demo' crowd label); remain... |
| FINDING-526 | FINDING-2014 | P2 | CONFIRMED | android-data, contract, backend-api | Deep links and notifications to a tip or community footprint fail unless it is already loaded | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-537 |  | P2 | CONFIRMED | android-ui | Crowd contribution opt-in is hidden in Settings; setup shows consent wording without a control | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1004 |  | P2 | CONFIRMED | backend-service | Quiet Nearby calls a place 'verified_quieter' by comparing levels that are relative to each venue's own history | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1005 |  | P2 | CONFIRMED | backend-service | Crowd alerts are accepted but never fire from BestTime readings | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1006 | FINDING-1512 | P2 | CONFIRMED | backend-service, database | Opening hours imported from OpenStreetMap are published as 'verified' | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1007 |  | P2 | CONFIRMED | backend-service | Footprint location verification ignores the venue boundary polygon | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1009 | NEW-F-002 | P2 | CONFIRMED | backend-service | Account data export omits reward orders (shipping addresses, book photos) and uploaded photos | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1010 |  | P2 | IN PROGRESS | backend-api, external-provider | Anonymous callers can trigger paid BestTime requests and use up the shared credit budget | Backend PR stack #11 -> #13 -> #14 -> #15 (unmerged) |
| FINDING-1011 |  | P2 | IN PROGRESS | infrastructure, backend-api | Per-IP rate limits can be bypassed with a forged X-Forwarded-For header in the shipped container command | Backend PR stack #11 -> #13 -> #14 -> #15 (unmerged) |
| FINDING-1012 |  | P2 | CONFIRMED | backend-service | Search pagination repeats results and can never return the nearest match | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1016 |  | P2 | CONFIRMED | infrastructure, backend-service | User photos are written to the API server's local disk even when object storage is configured | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1017 |  | P2 | CONFIRMED | backend-api, infrastructure | Moderation, admin, support and ingestion have no operational path except direct SQL | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1019 |  | P2 | CONFIRMED | backend-service, contract | A retried token refresh after a lost response signs the user out | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1024 |  | P2 | CONFIRMED | backend-api, content | 'Refer a Friend' has no working path in live: codes exist only for approved creators and applications are refused | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1504 |  | P2 | CONFIRMED | database, infrastructure | No seed provenance key or live-safe seeding path for user-type content | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1505 |  | P2 | CONFIRMED | database, infrastructure, content | No managed storage or licence record for editorial images and user photos | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1506 |  | P2 | CONFIRMED | backend-service, database | Nearby Favourites, Discover and Quiet Nearby only consider the 200 nearest destinations | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1507 |  | P2 | CONFIRMED | backend-service, database, content | Wikidata ingestion run after the OSM catalogue creates duplicate destinations | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1508 | FINDING-1028 | P2 | CONFIRMED | database, backend-service | Deactivated or merged destinations leave saves, alerts and footprints on the dead row | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1509 |  | P2 | CONFIRMED | database, backend-service | Account deletion keeps support messages with contact email, and cached response bodies for 48 hours | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1518 |  | P2 | CONFIRMED | database, infrastructure, content | A fresh database has no places, destinations, photos or timezone areas; load order constrains seeding | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1521 |  | P2 | CONFIRMED | database, backend-service | Support requests are stored but nothing delivers them or exposes them to an operator | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2003 |  | P2 | CONFIRMED | android-ui | 'Refer a Friend' opens a gated Creator Programme application | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2010 |  | P2 | CONFIRMED | android-ui | Explore hides search and all entry cards when the area or feed is unavailable | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2011 |  | P2 | CONFIRMED | android-ui | Quiet Nearby empty state is a dead end with no way to change area | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2013 |  | P2 | CONFIRMED | android-ui, backend-api, content | Help topics are inert rows of raw server codes with no answers | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2015 |  | P2 | CONFIRMED | android-ui, content | The launcher icon is a placeholder | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2500 |  | P2 | CONFIRMED | contract, backend-api, android-data | Quiet Nearby alternatives arrive without photo attribution, so Android hides their photos and fetches each destination again | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. Baseline B (unmerged stack): REQUIRES COMBINED IMPLEME... |
| FINDING-2502 |  | P2 | CONFIRMED | contract, backend-service, infrastructure | Photo and offline-map URLs depend on an undocumented ROVA_API_BASE_URL that defaults to http://localhost:8000 | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3002 |  | P2 | CONFIRMED | content, docs | Launch geography is not defined anywhere, so seeding scope, image coverage and map packages cannot be sized | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3003 |  | P2 | CONFIRMED | content, infrastructure, backend-service | Offline Maps tab lists nothing until operator-built map packages are published for each launch area | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3501 |  | P2 | CONFIRMED | backend-service, database, content | Duplicate destination records are offered as separate quieter alternatives, sometimes twice in the three cards shown | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-3502 |  | P2 | CONFIRMED | backend-api, backend-service, contract, android-logic | A chosen area is searched as a circle around its reference point, not as the area: 'South Goa' returns North Goa places and none of its southern beaches | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4000 |  | P2 | CONFIRMED | android-logic, backend-service, external-provider | Quiet Nearby waits for sequential paid-provider calls before it shows anything on first open, and the worst case exceeds the Android 30 s read timeout | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. Baseline B (unmerged stack): PARTIALLY RESOLVED; PR #1... |
| FINDING-4001 |  | P2 | CONFIRMED | backend-service, external-provider, infrastructure | Default BestTime limits run out after about 15-16 first-time crowd lookups: one user or IP is request-limited after 15 per hour, and the shared daily budget stops live crowd data for everyone after 16 | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4500 |  | P2 | CONFIRMED | android-ui, contract, backend-service | Venue-visit consent is recorded under a server-chosen disclosure version while the app shows a text bundled in the APK | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4502 |  | P2 | CONFIRMED | android-network, android-data, android-ui, backend-api | When only the token refresh fails (429, 5xx or network), every screen shows 'session expired', including public screens with cached data | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4503 |  | P2 | CONFIRMED | backend-api, infrastructure | Per-IP limits on sign-in and refresh are shared by everyone behind one address, so other clients can block a user's token refresh | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4504 |  | P2 | CONFIRMED | android-logic, android-data, backend-api | Account deletion retried after a lost response is reported as failed, drops the Play subscription notice and runs logout cleanup instead of deletion cleanup | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4505 |  | P2 | CONFIRMED | android-logic, backend-api | Footprint and tip retries reuse the Idempotency-Key with a new location fix, so a retry after a lost response fails with 422 and editing then creates a duplicate | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4506 |  | P2 | IN PROGRESS | backend-service, infrastructure | Unhandled server errors write SQL parameters (user id, tip text, approximate location) to the application log | Backend PR stack #11 -> #13 -> #14 -> #15 (unmerged) |
| FINDING-4516 |  | P2 | CONFIRMED | android-data | Queued offline wishlist changes are deleted, unsent, when the user logs out or the session expires | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-5500 |  | P2 | CONFIRMED | backend-service, android-logic, external-provider | Verified referrals cannot convert in live: conversion requires a verified paid Play purchase, which the live build cannot make | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-5501 |  | P2 | BLOCKED | android-ui, backend-service, docs | Product decision: ROVA Plus has no launch-ready benefit, because both non-deferred Plus benefits are unavailable in live | STILL VALID; waits on a product-owner decision (n/a (product decision)). See docs/audit/full-stack-integration/UNRESOLVED_DECISIONS.md. |
| FINDING-5502 |  | P2 | CONFIRMED | android-ui, backend-service | Footprint points are promised to every user, but only active approved creators can earn them | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-527 |  | P3 | PARTIALLY RESOLVED | android-ui, android-network | Destination hero downloads original-size photos | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: thumbnail unless slot and p... |
| FINDING-528 |  | P3 | CONFIRMED | android-logic, contract | Search accepts 100 characters but the server limit is 80 | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-529 |  | P3 | CONFIRMED | android-ui | Search errors have no retry action | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-530 |  | P3 | CONFIRMED | android-ui | Several screens hard-code English strings | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-531 |  | P3 | CONFIRMED | android-ui | Inbox is reachable only from Profile and no unread indicator is shown | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-532 |  | P3 | CONFIRMED | android-logic | Footprint and tip drafts are lost on process death | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-533 |  | P3 | PARTIALLY RESOLVED | android-logic, android-network | Photo upload rejects common phone photos and reports every failure the same way | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, 21b66d1..63bcb0e: footprint crop path); tip u... |
| FINDING-534 |  | P3 | CONFIRMED | android-logic | Map discovery hides a failed nearby request | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-535 |  | P3 | CONFIRMED | android-logic | Destination retry sends the same request twice | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-536 |  | P3 | INTENTIONALLY DEFERRED | android-data | The Explore hero requests a 50-item Hidden Gems page to show one card | Hidden Gems is intentionally under development (product decision); the audit classifies no Hidden Gems incompleteness as a defect. |
| FINDING-538 |  | P3 | CONFIRMED | android-logic | Photo-book pages ignore EXIF orientation | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1013 |  | P3 | CONFIRMED | backend-api | Malformed cursors cause HTTP 500, and 500 responses drop the X-ROVA-Mode and X-Request-Id headers | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. Baseline B (unmerged stack): PARTIALLY RESOLVED; PR #1... |
| FINDING-1014 |  | P3 | CONFIRMED | backend-api | Unknown references and explicit nulls produce HTTP 500 instead of a 4xx | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1020 |  | P3 | CONFIRMED | contract, backend-api, docs | OpenAPI error responses do not match the implementation | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1021 |  | P3 | CONFIRMED | contract | Footprint review limit differs between create (100) and update (200) | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1022 |  | P3 | CONFIRMED | backend-service | Authorized source readings with a visitor count but no capacity are accepted and never published | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1023 |  | P3 | CONFIRMED | backend-api, contract | Free Local Awareness cap is applied before the category filter with no truncation signal | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1025 | FINDING-2009 | P3 | BLOCKED | docs, backend-api | Local Experiences: the audit brief lists it as launch proposition, the approved repository spec excludes it | STILL VALID; waits on a product-owner decision (n/a (scope decision for the product owner)). See docs/audit/full-stack-integration/UNRESO... |
| FINDING-1026 | FINDING-1517 | P3 | CONFIRMED | backend-api | Discovery API has no category list and search ignores alternative and local-language names | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1027 |  | P3 | CONFIRMED | backend-service | Some notification preferences have no producer and creator rejection sends no notification | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1029 |  | P3 | CONFIRMED | contract, backend-api | Destination distance fields do not mean distance from the user | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1510 |  | P3 | CONFIRMED | database, backend-service | Reaction and vote counters are not recomputed when the reacting account is deleted | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1511 |  | P3 | CONFIRMED | database, backend-api | Repeated footprint or tip submissions without an Idempotency-Key create duplicate rows | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1513 |  | P3 | CONFIRMED | database, infrastructure | No retention for predictions, notifications, push deliveries, dead jobs, support rows or orphan media | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1514 |  | P3 | CONFIRMED | database, docs | Migration downgrade fails on a database with data although documentation says every downgrade works | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1515 |  | P3 | CONFIRMED | database | Out-of-range coordinates are silently coerced and no constraint checks coordinate validity | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1516 |  | P3 | CONFIRMED | backend-api, database | A bbox wider than 180 degrees is accepted and returns an empty result | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1519 |  | P3 | CONFIRMED | database | Several foreign keys have no supporting index | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-1520 |  | P3 | CONFIRMED | docs | Database schema document omits the reward and BestTime tables | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. Baseline B (unmerged stack): PARTIALLY RESOLVED; PR #1... |
| FINDING-2016 |  | P3 | CONFIRMED | docs | Development status says Explore renders server sections; it does not | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2501 |  | P3 | CONFIRMED | android-logic, contract | Setup's crowd-contribution grant (currently uncalled) sends the placeholder disclosure version and is refused by the server | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2503 |  | P3 | CONFIRMED | contract, docs, test | Crowd invariants that keep stale values off the screen are enforced in backend code but absent from the contract and its tests | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2504 |  | P3 | CONFIRMED | android-network, contract | Android drops some server error codes: invalid referral code becomes 'not found', a suspended account becomes 'session expired' | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2505 |  | P3 | CONFIRMED | docs | Android contract documents quote pin 0.7.0 with two different hashes; the enforced pin is 0.11.0 | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2506 |  | P3 | CONFIRMED | android-logic, contract | The app never checks the server's contract version, so a non-additive backend change would surface only as per-screen decode failures | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-2507 |  | P3 | IN PROGRESS | docs, contract | OpenAPI marks the ten optional-sign-in operations (Explore, destination detail, Quiet Nearby, crowd conditions and others) as bearer-required | Backend PR stack #11 -> #13 -> #14 -> #15 (unmerged) |
| FINDING-3503 |  | P3 | PARTIALLY RESOLVED | android-ui, content | Onboarding and Quiet Nearby promise live, real-time crowd insight that a default live deployment cannot supply | Differential audit: PARTIALLY RESOLVED on main 63bcb0e. Resolution location: main (Android, onboarding copy); Quiet Nearby subtitle: none. |
| FINDING-4002 |  | P3 | CONFIRMED | backend-service, external-provider | Every fetch=demand request, including cache hits and repeats by one user, counts toward a venue's 'hot' status, which drives paid typical-week refreshes and the optional proactive live plan | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4003 |  | P3 | CONFIRMED | docs, backend-service | BestTime documentation gives a 20 s provider timeout; the code default is 40 s, longer than the Android 30 s read timeout | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4507 |  | P3 | CONFIRMED | backend-service, android-ui | A suspended account can still sign in and receive a session; every call then fails with a generic 'no access' | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4508 |  | P3 | CONFIRMED | android-logic, android-ui | Discovery screens treat 'permission denied', 'location services off' and a fix timeout the same way: they ask to choose an area | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4509 |  | P3 | CONFIRMED | android-ui, android-logic | With approximate location only, footprint and tip verification tell the user to 'try again in a moment', which cannot succeed | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4510 |  | P3 | CONFIRMED | android-data | The personal data export file stays in the app cache after logout and after account deletion | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4511 |  | P3 | IN PROGRESS | backend-api, infrastructure | When the database is unavailable the API answers 500 internal_error with no Retry-After, indistinguishable from a bug | Backend PR stack #11 -> #13 -> #14 -> #15 (unmerged) |
| FINDING-4512 |  | P3 | CONFIRMED | android-network, android-data | Malformed bodies and captive-portal redirects hide valid cached content behind a generic error | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4513 |  | P3 | CONFIRMED | backend-api, android-logic | An Idempotency-Key whose first request was interrupted keeps answering 409 for up to 48 hours | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4514 |  | P3 | CONFIRMED | android-network | OkHttp connection-failure retry can resend non-idempotent POSTs such as token refresh and account deletion | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |
| FINDING-4515 |  | P3 | CONFIRMED | android-ui, docs | Settings calls crowd contribution 'anonymous' although contribution records are keyed to the account | Independently reviewed; STILL VALID on main 63bcb0e per differential revalidation. |

## Differential integration audit: new findings

| ID | Aliases | Sev | Status | Layer | Title | Batch / basis |
|---|---|---|---|---|---|---|
| FINDING-7000 | NEW-A-003 | P1 | CONFIRMED | android-ui, backend-api, contract, docs | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither | New finding of the independently reviewed differential audit. |
| FINDING-7001 | NEW-A-001 | P2 | CONFIRMED | android-ui | The shared stale-data banner was removed, so stale cached content shows no age on most screens | New finding of the independently reviewed differential audit. |
| FINDING-7002 | NEW-A-002 | P2 | CONFIRMED | android-ui, content | Community cards strip '(demo)' and '(simulated)' from author names in every build | New finding of the independently reviewed differential audit. |
| FINDING-7003 | NEW-F-001, NEW-C-003 | P2 | CONFIRMED | android-ui, android-logic, contract | Creator application form requires both an Instagram and an X profile, while contract 0.11.0 to 0.14.0 and every backend branch accept either one | New finding of the independently reviewed differential audit. |
| FINDING-7004 | NEW-C-001, NEW-A-006, NEW-B-002 | P2 | CONFIRMED | contract, android-data, backend-service | With a 0.12.0+ backend (#11-#15), presence events the 63bcb0e app sends after a location withdrawal and re-grant are answered 'stale' and silently dropped | New finding of the independently reviewed differential audit. |
| FINDING-7005 | NEW-B-001, NEW-C-002 | P2 | CONFIRMED | contract, android-data, test, android-network | Merging PR #14 or #15 into main leaves Android contract checks failing: pin still 0.12.0 and QuietAlternativeDto lacks primary_photo | New finding of the independently reviewed differential audit. |
| FINDING-7006 | NEW-A-005 | P3 | CONFIRMED | docs | minSdk 33 is undocumented on main: ADR and setup docs still say 26, and code cites performance docs that exist only on the snapshot branch | New finding of the independently reviewed differential audit. |
| FINDING-7007 | NEW-E-001 | P3 | CONFIRMED | backend-service, external-provider, android-network | Crowd sheet fetch=demand has no response deadline: two sequential provider calls with a 40 s per-call timeout can outlast the Android 30 s read timeout | New finding of the independently reviewed differential audit. |
| FINDING-7008 | NEW-F-003 | P3 | CONFIRMED | backend-api | Backend accepts any platform's link in either handle field and stores only the username | New finding of the independently reviewed differential audit. |
| FINDING-7009 | NEW-D-001 | P3 | CONFIRMED | database, backend-service | Migration 0016 SQL function and its Python twin round .5 busyness values differently | New finding of the independently reviewed differential audit. |
| FINDING-7010 | NEW-D-002 | P3 | CONFIRMED | database, infrastructure | Migration 0016 as shipped in PR #14 cannot be re-run after an interrupted backfill; PR #15 fixes it by editing the same revision | New finding of the independently reviewed differential audit. |

## Sprint 4.5 integrated validation defects

| ID | Aliases | Sev | Status | Layer | Title | Batch / basis |
|---|---|---|---|---|---|---|
| DEF-01 |  | P1 | IN PROGRESS |  | Repeated paid provider calls for one venue when the credit completion write fails | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-02 | F-29 | P2 | IN PROGRESS |  | One anonymous caller can use up the shared daily BestTime budget | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-03 | F-28 | P2 | IN PROGRESS |  | Per-IP rate limits can be bypassed through a client-set forwarded header | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-04 |  | P2 | IN PROGRESS |  | A presence event from before a withdrawal is accepted again after a new grant | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-05 |  | P2 | IN PROGRESS |  | Quiet Nearby cold-burst tail latency reaches the Android timeout at 100 simultaneous cold requests | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-06 |  | P2 | CONFIRMED |  | Quiet Nearby produced no verified alternatives under synthetic load | Not a code defect per PR #11; unchanged. Depends on crowd data budget and community density (product decision). |
| DEF-07 |  | P3 | IN PROGRESS |  | Catalogue reporting (`discovery/geofences.py` served predicate): expected Reported eligible count equals what the server delivers | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-08 |  | P3 | IN PROGRESS |  | Cursor decoding on destinations, search, footprints, map regions: expected 400 `invalid_cursor` | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-09 |  | P3 | IN PROGRESS |  | `GET /api/v1/search`; SQLAlchemy engine has no `hide_parameters`: expected 422. Database errors never log bound parameters. | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-10 | F-31 | P3 | IN PROGRESS |  | Request size, all JSON routes: expected 413 before parsing | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-11 |  | P3 | IN PROGRESS |  | `docs/backend/DATABASE_SCHEMA.md` line 163 (retention list): expected Documentation lists every retained record | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-12 |  | P3 | IN PROGRESS |  | `contracts/openapi.yaml` security declarations: expected Optional sign-in declared (`security: [{}]`) | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-13 |  | P3 | IN PROGRESS |  | `app/core/db.py` `get_engine` (no command or statement timeout): expected A request against a stalled database fails within a bounded time | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-14 |  | P3 | IN PROGRESS |  | Unhandled-error path (`app/core/errors.py` under uvicorn): expected Connection stays usable, or the 500 carries `Connection: close`. Database outage reported as 503. | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-15 |  | P3 | IN PROGRESS |  | `feature/destination` `DestinationScreen.kt:443`: expected Lint reports no errors | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-16 |  | P3 | OPEN |  | Android CI (`.github/workflows` has no Android job): expected Android tests and lint run automatically | Recorded as a documented limitation in PR #11 (not fixed); not re-verified against main 63bcb0e. |
| DEF-17 |  | P3 | IN PROGRESS |  | `docs/INTEGRATION_MATRIX.md`: expected Every app-facing operation has a row | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-18 |  | P3 | IN PROGRESS |  | `validation/sprint4_5/` (added this sprint): expected Lint clean, or outside lint scope | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-19 |  | P3 | IN PROGRESS |  | Planning assumptions in `profiles.json`: expected Planned cache-hit (0.9 A, 0.5 B) and provider support (0.6) realized | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-20 |  | P3 | IN PROGRESS |  | Rate-limit coverage: expected 429 behaviour measured at population scale | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-21 |  | P3 | OPEN |  | Android `core/maps` tests and cost-model inputs: expected Tests run. Cost inputs traceable. | Recorded as a documented limitation in PR #11 (not fixed); not re-verified against main 63bcb0e. |
| DEF-22 |  | P3 | IN PROGRESS |  | `docs/backend/INFRASTRUCTURE_COST_POLICY.md` §§14.3, 16.4: expected Cited source exists | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-23 |  | P3 | IN PROGRESS |  | `docs/DEVELOPMENT_STATUS.md` header: expected Contract 0.11.0 | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-24 |  | P3 | IN PROGRESS |  | Sprint 4 regression count (`SPRINT4_REPORT.md`, `DEVELOPMENT_STATUS.md`): expected Documented count matches | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-25 |  | P3 | IN PROGRESS |  | `docs/backend/DATABASE_RESTORE.md` § 1: expected One schema head | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-26 |  | P3 | IN PROGRESS |  | `DEVELOPMENT_STATUS.md` line 80, `DATA_PROVIDERS.md`: expected Consistent counts | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-27 |  | P3 | IN PROGRESS |  | `docs/backend/INFRASTRUCTURE_COST_POLICY.md` §4: expected Accurate sandbox description | PR #11 fix/sprint4-5-validation-defects (unmerged; base of stack #13 -> #14 -> #15) |
| DEF-28 |  | P3 | IMPLEMENTED |  | A3 result files (`agent_a3.md`, `agent_a3.json`): expected One consistent total | PR #10 testing/sprint4-integrated-validation (merged) |
| DEF-29 |  | P3 | OPEN |  | Presence submission path, closed loop: expected p95 not above Sprint 3 | Recorded as a documented limitation in PR #11 (not fixed); not re-verified against main 63bcb0e. |
| DEF-30 |  | P3 | OPEN |  | Sprint 1 to 4 reports: expected Requirements listed with IDs | Recorded as a documented limitation in PR #11 (not fixed); not re-verified against main 63bcb0e. |
| DEF-31 |  | P3 | IMPLEMENTED |  | Adult-declaration test coverage: expected Test fails when the condition is removed | PR #10 testing/sprint4-integrated-validation (merged) |
| DEF-32 |  | P3 | IMPLEMENTED |  | Sprint 3 and 4 benchmark scripts: expected A runnable script exists | PR #10 testing/sprint4-integrated-validation (merged) |

## Backend architecture audit

| ID | Aliases | Sev | Status | Layer | Title | Batch / basis |
|---|---|---|---|---|---|---|
| F-01 |  | Critical | OPEN | android | Owner performance testing runs on a debug-only build | Backend audit hands Android findings to the Android lane; the Android performance audit tracks the implementation. Status not re-verified... |
| F-02 |  | High | OPEN | android | Tab switches use the default NavHost transition | Backend audit hands Android findings to the Android lane; the Android performance audit tracks the implementation. Status not re-verified... |
| F-03 |  | High | OPEN | android | Tab roots decode large PNG artwork synchronously on the main thread | Backend audit hands Android findings to the Android lane; the Android performance audit tracks the implementation. Status not re-verified... |
| F-04 |  | High | OPEN | android | Cached data is not shown before the network answers (network-first cache) | Backend audit hands Android findings to the Android lane; the Android performance audit tracks the implementation. Status not re-verified... |
| F-05 |  | High | IN PROGRESS | backend | Quiet Nearby makes one destination-detail request per alternative to find a credited photo | PR #14 backend/perf-batch2 |
| F-06 |  | Medium | OPEN | android | The Quiet Nearby tab waits for a fresh location fix before any request | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-07 |  | Low–Medium | OPEN | android | Offline Maps tab creates up to two live MapLibre views as thumbnails | Backend audit hands Android findings to the Android lane; the Android performance audit tracks the implementation. Status not re-verified... |
| F-08 |  | High | IN PROGRESS | backend | Throughput is limited by Python CPU in a single process | PR #14 / PR #15 |
| F-09 |  | High | IN PROGRESS | backend | Single-flight followers hold a database connection in an open transaction while they wait | PR #13 backend/p0-connection-lifecycle |
| F-10 |  | High | IN PROGRESS | backend | No database statement, command or idle-transaction timeouts | PR #11 + PR #13 |
| F-11 |  | Low | IN PROGRESS | backend | Idempotent mutations check out extra connections while the request connection is held | PR #14 backend/perf-batch2 |
| F-12 |  | Low | OPEN | backend | Reads write to the database | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-13 |  | Medium | IN PROGRESS | backend | Pool sizing and worker multiplication | PR #13 backend/p0-connection-lifecycle |
| F-14 |  | Low | OPEN | backend | `pool_pre_ping=True` adds a round trip to every checkout | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-15 |  | Medium | IN PROGRESS | backend | No response compression for JSON | PR #15 backend/perf-batch3 |
| F-16 |  | Medium | IN PROGRESS | backend | No HTTP caching headers on public, cacheable reads | PR #15 backend/perf-batch3 |
| F-17 |  | Medium | IN PROGRESS | backend | Global trigram search with OFFSET pagination | PR #14 + PR #15 |
| F-18 |  | Low–Medium | IN PROGRESS | backend | Destination detail runs about 15 sequential queries | PR #14 backend/perf-batch2 |
| F-20 |  | Low | OPEN | backend | `crowd_aggregates` retention of 400 days is unbounded by venue count | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-21 |  | Low | OPEN | backend | Global advisory lock serializes credit reservations | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-22 |  | Critical | BLOCKED | backend | No backup, restore drill or point-in-time recovery for production | No production host exists (B-07); backups and restore drill cannot be set up yet. |
| F-23 |  | Low–Medium | IN PROGRESS | backend | Reference data is re-read on every request | PR #14 backend/perf-batch2 |
| F-27 |  | Medium | IN PROGRESS | backend | Rate limits, circuit breaker and provider semaphore are per process | PR #14 backend/perf-batch2 |
| F-30 |  | Medium | OPEN | backend | Public read endpoints have no rate limit | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-32 |  | Low | OPEN | backend | Supply-chain hardening of the image | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-33 |  | Medium | OPEN | backend | Crowd-signal manipulation | Reviewed audit finding at 21b66d1; not re-verified against main 63bcb0e or the PR stack. |
| F-34 |  | High | OPEN | backend | "I am going there" (visit intention) is not implemented | Product gap; roadmap P2-2 needs founder approval and privacy review. |
| F-35 |  | High | OPEN | backend | Quiet Nearby ranking is deterministic and ignores expected arrivals | Product gap; roadmap P2-2 needs founder approval and privacy review. |
| F-36 |  | High | OPEN | backend | Live crowd coverage depends on a small paid-provider budget | Strategy decided (BestTime plus ROVA's own location capabilities); the launch budget is still open. |

## Android performance audit

| ID | Aliases | Sev | Status | Layer | Title | Batch / basis |
|---|---|---|---|---|---|---|
| BLD-01 |  | High | IMPLEMENTED | android | Only demo build is debuggable, unshrunk, unprofiled (Known Finding 1) | Android performance implementation phase 2 (android-perf-audit) |
| BLD-02 |  | High | IMPLEMENTED | android | R8 keep rules never validated at runtime | Android performance implementation phase 2 (android-perf-audit) |
| BLD-03 | NET-16 | High | IMPLEMENTED | android | Three gates block a release-like demo build | Android performance implementation phase 2 (android-perf-audit) |
| BLD-15 |  | High | IMPLEMENTED | android | `backup_rules.xml` has 5 lint-fatal errors; blocks every non-debuggable build | Android performance implementation phase 2 (android-perf-audit) |
| MED-01 | UI-N2 | High | IMPLEMENTED | android | Main-thread full-size artwork decode in composition (Known Finding 3), including setup theme and sign-in | Android performance implementation phase 2 (android-perf-audit) |
| MED-08 |  | Med-High | IMPLEMENTED | android | Creator stage cache fixed at 112 MB, never trimmed | Android performance implementation phase 2 (android-perf-audit) |
| UI-N1 |  | Info | IMPLEMENTED | android | 700 ms fade already removed in working tree (Known Finding 2) | Android performance implementation phase 2 (android-perf-audit) |
| NET-02 |  | High | IMPLEMENTED | android | Network-first cache; saved content only after failure (Known Finding 4) | Android performance implementation phase 2 (android-perf-audit) |
| NET-06 |  | High | IMPLEMENTED | android | Expired crowd can be drawn as a current level (prerequisite of NET-02) | Android performance implementation phase 2 (android-perf-audit) |
| NET-01 |  | High | IMPLEMENTED | android | Quiet Nearby fans out up to 35 requests (Known Finding 5) | Android performance implementation phase 2 (android-perf-audit) |
| MED-09 | UI-N3 | High (suspected cost) | IMPLEMENTED | android | Offline Maps tab rebuilds up to 2 live `MapView`s per visit | Android performance implementation phase 2 (android-perf-audit) |
| UI-N4 | UI-N5 | Medium | IMPLEMENTED | android | Tab reveal replays 380 ms on every switch; orders ≥ 5 never settle | Android performance implementation phase 2 (android-perf-audit) |
| UI-S1 |  | Medium | IMPLEMENTED | android | Quiet Nearby passes the whole state to every page; N+1 emission burst | Android performance implementation phase 2 (android-perf-audit) |
| UI-L1 | NET-13 | Medium | IMPLEMENTED | android | Alternatives re-sort after photos arrive | Android performance implementation phase 2 (android-perf-audit) |
| NET-03 |  | Medium | PARTIALLY RESOLVED | android | `/explore` fetched twice within its freshness window | Android performance implementation phase 2 (android-perf-audit) |
| NET-04 |  | Medium | IMPLEMENTED | android | Fan-out fills the 5-per-host dispatcher and delays user taps | Android performance implementation phase 2 (android-perf-audit) |
| NET-05 |  | Medium | IMPLEMENTED | android | JSON mapping/encoding on the main thread | Android performance implementation phase 2 (android-perf-audit) |
| NET-07 |  | Medium | IMPLEMENTED | android | Device-location cache key ignores the location | Android performance implementation phase 2 (android-perf-audit) |
| NET-17 |  | Low | OPEN | android | `observeDestination` always refreshes; destination → crowd sheet → map sends 2 detail requests | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| BLD-05 | MED-14 | Medium | IMPLEMENTED | android | MapLibre initialized on the main thread at cold start | Android performance implementation phase 2 (android-perf-audit) |
| BLD-06 | NET-08 | Medium | BLOCKED | android | Splash can wait for a token refresh with no own timeout | P1-14 blocked: the app has no guest access policy (IMPLEMENTATION_STATUS.md). |
| BLD-07 |  | Medium | PARTIALLY RESOLVED | android | No TTFD signal, no benchmark or baseline profile module | Android performance implementation phase 2 (android-perf-audit) |
| BLD-04 |  | High (compat) | INTENTIONALLY DEFERRED | android | MapLibre default artifact requires Vulkan 1.0.3 | P1-15 deferred by decision D8 (IMPLEMENTATION_STATUS.md). |
| BLD-08 |  | Medium | IMPLEMENTED | android | Four ABIs of MapLibre native code in every APK | Android performance implementation phase 2 (android-perf-audit) |
| MED-03 |  | Medium | IMPLEMENTED | android | Postcard fallback decodes a 6 MiB atlas on Main to draw one cell | Android performance implementation phase 2 (android-perf-audit) |
| MED-05 |  | Medium | IMPLEMENTED | android | Destination hero downloads the original photo | Android performance implementation phase 2 (android-perf-audit) |
| MED-06 |  | Medium | IMPLEMENTED | android | Owner-only footprint photos re-downloaded per composition | Android performance implementation phase 2 (android-perf-audit) |
| MED-07 | UI-I1 | Low | IMPLEMENTED | android | `AssetManager.list` on Main per image in composition | Android performance implementation phase 2 (android-perf-audit) |
| MED-12 |  | Medium | IMPLEMENTED | android | Offline viewer GPS stream not tied to the screen lifecycle | Android performance implementation phase 2 (android-perf-audit) |
| UI-A1 |  | Medium | IMPLEMENTED | android | Quiet Nearby hero touch targets below 48 dp | Android performance implementation phase 2 (android-perf-audit) |
| BLD-16 |  | Low | IMPLEMENTED | android | 3 modules fail Gradle 9 `failOnNoDiscoveredTests` | Android performance implementation phase 2 (android-perf-audit) |
| MED-02 |  | Medium | OPEN | android | Artwork far larger than display size, 24-bit PNG | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| MED-04 |  | Low-Med | PARTIALLY RESOLVED | android | Stickers and onboarding art decode synchronously | Android performance implementation phase 2 (android-perf-audit) |
| MED-10 |  | Medium | OPEN | android | Destination detail builds a live map for a static preview | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| MED-11 |  | Low-Med | IMPLEMENTED | android | Every layer update re-sends all GeoJSON sources | Android performance implementation phase 2 (android-perf-audit) |
| MED-18 |  | Medium | OPEN | android | Footprint crop peaks near 80 MB | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-S2 |  | Low | IMPLEMENTED | android | Shell `SideEffect` resets system bars on every recomposition | Android performance implementation phase 2 (android-perf-audit) |
| UI-G1 |  | Low | IMPLEMENTED | android | 3 to 5 stacked full-screen fills on tab roots | Android performance implementation phase 2 (android-perf-audit) |
| UI-G2 |  | Low | OPEN | android | Generic path clips cost more before API 33 | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-G3 |  | Low | IMPLEMENTED | android | Canvas decorations allocate Paths per draw | Android performance implementation phase 2 (android-perf-audit) |
| UI-M1 |  | Low | OPEN | android | No push/pop transitions; `pageTransitionMillis` unused | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-M2 |  | Low | IMPLEMENTED | android | Creator reveal recomposes every frame for 420 ms | Android performance implementation phase 2 (android-perf-audit) |
| UI-A2 |  | Medium | OPEN | android | App overrides system Display size | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-A3 |  | Low | OPEN | android | Hard-coded strings; fixed-height rows clip at large font | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-A4 |  | Low | OPEN | android | Hard-coded strings; fixed-height rows clip at large font | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| NET-09 |  | Low | IMPLEMENTED | android | Small request and hygiene items | Android performance implementation phase 2 (android-perf-audit) |
| NET-10 |  | Low | IMPLEMENTED | android | Small request and hygiene items | Android performance implementation phase 2 (android-perf-audit) |
| NET-12 |  | Low | IMPLEMENTED | android | Small request and hygiene items | Android performance implementation phase 2 (android-perf-audit) |
| NET-14 |  | Low | IMPLEMENTED | android | Small request and hygiene items | Android performance implementation phase 2 (android-perf-audit) |
| NET-15 |  | Low | IMPLEMENTED | android | Small request and hygiene items | Android performance implementation phase 2 (android-perf-audit) |
| NET-18 |  | Low | OPEN | android | Small request and hygiene items | No completed roadmap item (IMPLEMENTATION_STATUS.md). Not mapped to a roadmap item. |
| BLD-11 |  | Low | IMPLEMENTED | android | No opt-in Compose compiler reports | Android performance implementation phase 2 (android-perf-audit) |
| UI-S3 |  | Low | OPEN | android | Header VM per tab, sheet motion, search pill feedback, inline banners | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-M3 |  | Low | OPEN | android | Header VM per tab, sheet motion, search pill feedback, inline banners | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-A5 |  | Low | OPEN | android | Header VM per tab, sheet motion, search pill feedback, inline banners | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| UI-L2 |  | Low | OPEN | android | Header VM per tab, sheet motion, search pill feedback, inline banners | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| MED-15 |  | Low | OPEN | android | Map trim on background (keep), Creator ambience wakes per vsync, bearing read in composition | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| MED-17 |  | Low | OPEN | android | Map trim on background (keep), Creator ambience wakes per vsync, bearing read in composition | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| NET-11 |  | Medium | OPEN | android | No conditional requests (backend-dependent) | No completed roadmap item (IMPLEMENTATION_STATUS.md). |
| BLD-09 |  | Low | OPEN | android | androidx.startup initializers on Main (measure first) | No completed roadmap item (IMPLEMENTATION_STATUS.md). |

## Informational records

| ID | Source | Title | Note |
|---|---|---|---|
| F-19 | backend-architecture-audit | Index coverage is appropriate for current access paths | Informational (verified). |
| F-24 | backend-architecture-audit | No Redis is needed for caching today | Informational. |
| F-25 | backend-architecture-audit | The Postgres job queue is sufficient | Informational (verified). |
| F-26 | backend-architecture-audit | Real-time crowd delivery: polling with freshness metadata is the right model | Informational. |
| F-37 | backend-architecture-audit | Radius and feasibility checks are straight-line only | Low (informational). |
| MED-13 | android-performance-audit | Map trim on background (keep), Creator ambience wakes per vsync, bearing read in composition | Low; Verified |
| BLD-10 | android-performance-audit | Debug logging noise, doc drift, user's own build edits | Low / info; Verified |
| BLD-12 | android-performance-audit | Debug logging noise, doc drift, user's own build edits | Low / info; Verified |
| BLD-13 | android-performance-audit | Debug logging noise, doc drift, user's own build edits | Low / info; Verified |
| BLD-14 | android-performance-audit | Debug logging noise, doc drift, user's own build edits | Low / info; Verified |

## Updating the register

1. Edit `FINDING_REGISTER.json`; never renumber or delete an ID. Use SUPERSEDED with `supersededBy` instead of deleting.
2. On every status change, append to `statusHistory` (date, status, by, note) and update `lastVerifiedSourceSnapshot`, `testEvidence` and `reviewEvidence`.
3. Add findings from a new audit with their original IDs and a new `sources` entry; record duplicates as aliases of the canonical record.
4. Regenerate or edit this summary in the same commit, and update `counts` and `lastUpdated`.
