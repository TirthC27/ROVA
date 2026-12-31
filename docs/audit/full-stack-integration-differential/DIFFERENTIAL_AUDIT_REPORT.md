# ROVA differential full-stack audit

Audit only. No application source, schema, configuration or dependency was changed; nothing was seeded, merged, pushed or deployed; no paid provider was called. The baseline audit in `docs/audit/full-stack-integration/` (snapshot 21b66d1) is unchanged and remains the historical record.

Two integration baselines are assessed:
- **A (current):** Android main 63bcb0e + backend main, contract 0.11.0.
- **B (intended):** Android main 63bcb0e + backend/perf-batch3 68cbe70, contract 0.14.0 (stack #11 → #13 → #14 → #15).

Hidden Gems is **UNDER DEVELOPMENT — INTENTIONALLY DEFERRED** and is not counted as a defect or blocker.

## 1. Verdict

| | Baseline A | Baseline B |
|---|---|---|
| Launch ready | No | No |
| Launch blockers | 17 | 16 |
| Integration readiness | Android and backend main are wire-compatible; page 2 of four lists returns 500 | Wire-compatible, but needs Android changes first (FINDING-7004, 7005) |
| Seeding (about 100 profiles) | NOT READY | NOT READY |

The independent review ended **APPROVED** after one correction round (round 2, review-round-2.md). There are no unresolved reviewer disputes.

## 2. Source reconciliation

- `origin/main` is 63bcb0e, a merge of 21b66d1 (baseline snapshot) and 9302111 (android/ui-refresh). All changes since the baseline are under `android/`; backend, contracts, deploy and validation are byte-identical.
- Contract on main is 0.11.0 and matches the Android pin. minSdk is 33 on main and 26 on the stack branches.
- PRs #11, #12, #13, #14 and #15 are **not merged** (by git ancestry; `gh` is not authenticated). Heads: #11 0159176 (0.12.0), #12 00106ad (docs), #13 2d9e6a3 (0.12.0), #14 a3d7320 (0.13.0), #15 68cbe70 (0.14.0). #11 ⊂ #13 ⊂ #14 ⊂ #15.
- The owner's "local backend stash" is the backend of b9abaf9 (contract 0.4.0). It is historical, not authoritative.
- Commit cab2a85 is in main's history, but 9302111 removed its backend hunks (including the photo-deletion fix) and the `rova-landing/` legal page sources.

Details: `SOURCE_RECONCILIATION.json` and `.agents/tasks/rova-differential-audit/setup/SOURCE_STATE.md`.

## 3. Finding counts, original and current

| Measure | Original (21b66d1) | Baseline A | Baseline B |
|---|---|---|---|
| Baseline findings | 130 | 130 | 130 |
| Resolved | - | 1 | 7 |
| Still valid | - | 120 | 109 |
| Partially resolved | - | 9 | 12 |
| Outdated snapshot | - | 0 | 0 |
| Superseded | - | 0 | 0 |
| Requires runtime verification | - | 0 | 0 |
| Requires combined implementation | - | 0 | 2 |
| Insufficient evidence | - | 0 | 0 |
| Baseline findings remaining | 130 | 129 | 123 |
| New findings | - | 7 | 11 |
| Total open | 130 | 136 | 134 |
| Total open P0 / P1 / P2 / P3 | 0 / 22 / 60 / 48 | 0 / 22 / 63 / 51 | 0 / 21 / 62 / 51 |

Total open = 130 − resolved + new findings that apply to that baseline. One classification per baseline per finding, with evidence: `FINDING_RECONCILIATION_MATRIX.json`. Counts: `FINDING_COUNTS.json`.

## 4. Resolved findings

| Finding | Severity | Resolved in A | Where | Title |
|---|---|---|---|---|
| FINDING-502 | P1 | yes | main | Terms of Service and Privacy Policy cannot be opened anywhere in the app |
| FINDING-1000 | P1 | no | PR #11 | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals |
| FINDING-1010 | P2 | no | PR #11 | Anonymous callers can trigger paid BestTime requests and use up the shared credit budget |
| FINDING-1011 | P2 | no | PR #11 | Per-IP rate limits can be bypassed with a forged X-Forwarded-For header in the shipped container command |
| FINDING-2507 | P3 | no | PR #11 | OpenAPI marks the ten optional-sign-in operations (Explore, destination detail, Quiet Nearby, crowd conditions and others) as bearer-required |
| FINDING-4506 | P2 | no | PR #11 | Unhandled server errors write SQL parameters (user id, tip text, approximate location) to the application log |
| FINDING-4511 | P3 | no | PR #11 | When the database is unavailable the API answers 500 internal_error with no Retry-After, indistinguishable from a bug |

FINDING-502 is resolved statically: the links exist and the pages are served, but no device tap test ran.

Partially resolved: A: 512, 513, 514, 522, 524, 525, 527, 533, 3503. B: 512, 513, 514, 522, 524, 525, 527, 533, 1013, 1520, 3503, 4000. Requires combined Android and backend work (B): 523, 2500.

## 5. Remaining findings

| Baseline | Severity | Finding numbers |
|---|---|---|
| A | P1 | 500, 503, 505, 506, 507, 508, 509, 539, 1000, 1001, 1002, 1003, 1018, 1501, 1502, 1503, 2002, 3000, 3001, 3500, 4501 |
| A | P2 | 501, 510, 512, 513, 514, 515, 516, 517, 518, 519, 521, 522, 523, 524, 525, 526, 537, 1004, 1005, 1006, 1007, 1009, 1010, 1011, 1012, 1016, 1017, 1019, 1024, 1504, 1505, 1506, 1507, 1508, 1509, 1518, 1521, 2003, 2010, 2011, 2013, 2015, 2500, 2502, 3002, 3003, 3501, 3502, 4000, 4001, 4500, 4502, 4503, 4504, 4505, 4506, 4516, 5500, 5501, 5502 |
| A | P3 | 527, 528, 529, 530, 531, 532, 533, 534, 535, 536, 538, 1013, 1014, 1020, 1021, 1022, 1023, 1025, 1026, 1027, 1029, 1510, 1511, 1513, 1514, 1515, 1516, 1519, 1520, 2016, 2501, 2503, 2504, 2505, 2506, 2507, 3503, 4002, 4003, 4507, 4508, 4509, 4510, 4511, 4512, 4513, 4514, 4515 |
| B | P1 | 500, 503, 505, 506, 507, 508, 509, 539, 1001, 1002, 1003, 1018, 1501, 1502, 1503, 2002, 3000, 3001, 3500, 4501 |
| B | P2 | 501, 510, 512, 513, 514, 515, 516, 517, 518, 519, 521, 522, 523, 524, 525, 526, 537, 1004, 1005, 1006, 1007, 1009, 1012, 1016, 1017, 1019, 1024, 1504, 1505, 1506, 1507, 1508, 1509, 1518, 1521, 2003, 2010, 2011, 2013, 2015, 2500, 2502, 3002, 3003, 3501, 3502, 4000, 4001, 4500, 4502, 4503, 4504, 4505, 4516, 5500, 5501, 5502 |
| B | P3 | 527, 528, 529, 530, 531, 532, 533, 534, 535, 536, 538, 1013, 1014, 1020, 1021, 1022, 1023, 1025, 1026, 1027, 1029, 1510, 1511, 1513, 1514, 1515, 1516, 1519, 1520, 2016, 2501, 2503, 2504, 2505, 2506, 3503, 4002, 4003, 4507, 4508, 4509, 4510, 4512, 4513, 4514, 4515 |

Titles and evidence are in the reconciliation matrix; full records are in the baseline `MASTER_FINDINGS.json`. Lists: `FINDING_STATUS_LISTS.json`.

## 6. New findings

| Finding | Severity | Applies to | Title |
|---|---|---|---|
| FINDING-7000 | P1 | A, B | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither |
| FINDING-7001 | P2 | A, B | The shared stale-data banner was removed, so stale cached content shows no age on most screens |
| FINDING-7002 | P2 | A, B | Community cards strip '(demo)' and '(simulated)' from author names in every build |
| FINDING-7003 | P2 | A, B | Creator application form requires both an Instagram and an X profile, while contract 0.11.0 to 0.14.0 and every backend branch accept either one |
| FINDING-7004 | P2 | B | With a 0.12.0+ backend (#11-#15), presence events the 63bcb0e app sends after a location withdrawal and re-grant are answered 'stale' and silently dropped |
| FINDING-7005 | P2 | B | Merging PR #14 or #15 into main leaves Android contract checks failing: pin still 0.12.0 and QuietAlternativeDto lacks primary_photo |
| FINDING-7006 | P3 | A, B | minSdk 33 is undocumented on main: ADR and setup docs still say 26, and code cites performance docs that exist only on the snapshot branch |
| FINDING-7007 | P3 | A, B | Crowd sheet fetch=demand has no response deadline: two sequential provider calls with a 40 s per-call timeout can outlast the Android 30 s read timeout |
| FINDING-7008 | P3 | A, B | Backend accepts any platform's link in either handle field and stores only the username |
| FINDING-7009 | P3 | B | Migration 0016 SQL function and its Python twin round .5 busyness values differently |
| FINDING-7010 | P3 | B | Migration 0016 as shipped in PR #14 cannot be re-run after an interrupted backfill; PR #15 fixes it by editing the same revision |

Full 29-field records: `NEW_FINDINGS.json`.

## 7. Coverage

| Dimension | Original | A | B |
|---|---|---|---|
| Frontend implementation | 7/35 | 8/35 | 7/35 |
| Backend capability | 18/32 | 18/32 | 18/32 |
| API compatibility (operations) | 47/77 | 47/77 | 51/77 |
| Database support | 29/30 | 29/30 | 29/30 |
| Content readiness, fresh database | 2/20 | 2/20 | 2/20 |
| Content readiness, catalogue restored | 5/20 | 5/20 | 5/20 |
| End-to-end verification | 0/21 | 0/21 | 0/21 |
| Automated test presence | 34/35 | 34/35 | 34/35 |

Formulas and the rows counted: `COVERAGE_RECALCULATION.md` and `.json`. Test presence is not code coverage. No overall readiness percentage is reported.

## 8. Missing backend capabilities

Absent on both baselines:

| Capability | Findings |
|---|---|
| Terms acceptance and 18+ confirmation with a stored record | 7000 |
| Profile fields and an account-type marker (editorial, creator, traveller) | 1502 |
| Community profiles, travel posts, comments, follows | 508 |
| Editorial content that does not claim a verified visit, plus seed provenance and a live-safe seed command | 1503, 1504 |
| Managed media storage and licence records | 1016, 1505 |
| Removal of photos from public access on delete and consent revocation | 1501 |
| Read one tip or community footprint by ID | 526 |
| Moderation, admin and support operations | 1017, 1521 |
| A current crowd reading source and prediction training data under default live configuration | 1002, 1003 |
| Crowd alerts that fire from BestTime readings | 1005 |
| Destination photo and description enrichment that does not duplicate OSM venues | 3000, 1507 |
| Producers for all offered notification preferences | 1027 |
| Category list and alternative-name search | 1026 |
| Search of a chosen area by its boundary | 3502 |
| Complete account export and deletion | 1009, 1509 |
| Data retention jobs | 1513 |

Absent on main but present on the stack:

| Capability | Findings | From |
|---|---|---|
| Cursor parsing for page 2 of four lists | 1000 | PR #11 |
| Sign-in required for paid crowd demand | 1010 | PR #11 |
| Trusted-proxy handling of X-Forwarded-For | 1011 | PR #11 |
| Log redaction of SQL parameters | 4506 | PR #11 |
| 503 database_unavailable with Retry-After | 4511 | PR #11 |
| Optional sign-in declared in the contract | 2507 | PR #11 |
| Credited photo on Quiet Nearby alternatives (also needs Android) | 2500 | PR #14 |

`MISSING_BACKEND_CAPABILITIES.json`.

## 9. Missing frontend integrations

12 Android Retrofit operations have no production caller (baseline 13; `GET /api/v1/media/{media_id}` is now used):

- `DELETE /api/v1/devices/push-token` (505)
- `GET /api/v1/creators/applications`
- `GET /api/v1/crowds/heatmap`
- `GET /api/v1/crowds/typical-week`
- `GET /api/v1/destinations/{destination_id}/boundary`
- `GET /api/v1/footprints/community/summary` (3001)
- `GET /api/v1/maps/files/{token}`
- `GET /api/v1/maps/terrain/manifest`
- `GET /api/v1/me/preferences` (518)
- `POST /api/v1/creators/referrals` (2002)
- `POST /api/v1/footprints/{footprint_id}/flags` (539)
- `PUT /api/v1/devices/push-token` (505)

User-facing gaps:

| Gap | Findings |
|---|---|
| Return to device location after choosing an area | 500 |
| Ask for location permission on discovery screens | 501 |
| Push notifications | 505 |
| Play Billing purchase | 507 |
| 3D terrain renderer (or remove the claim) | 506 |
| Render the Explore discover section | 510 |
| Crowd level and distance on saved places | 516 |
| Sync saved places, appearance and permission state | 517, 518, 519 |
| Report a community footprint | 539 |
| Referral code entry | 2002 |
| Open a tip or footprint from a link or notification | 526 |
| Terms acceptance and 18+ step | 7000 |
| Distance from the user on Quiet Nearby alternatives | 3500 |
| consent_generation on presence events (needed for a 0.12.0+ backend) | 7004 |
| Use QuietAlternative.primary_photo and re-pin the contract (needed for 0.13.0/0.14.0) | 2500, 523, 7005 |
| Creator application accepting one social handle | 7003 |

`MISSING_FRONTEND_INTEGRATIONS.json`.

## 10. API compatibility

**The 705-field assessment still represents the current app (Baseline A):** recomputed on main it gives 705 records in 133 schemas, with 0 removed, 0 added and 0 changed. All are structurally compatible; 686 are fully compatible and 19 have meaning-level mismatches.

| Backend | Contract | Field records | Operations compatible | With semantic issues | Page 1 only |
|---|---|---|---|---|---|
| main | 0.11.0 | 705 | 48 | 26 | 4 |
| #11, #13 | 0.12.0 | 708 | 52 | 26 | 0 |
| #14 | 0.13.0 | 709 | 52 | 26 | 0 |
| #15 | 0.14.0 | 709 | 52 | 26 | 0 |

The operation totals are of 78. The coverage row in section 7 excludes the Hidden Gems operation (denominator 77).

The compiled 63bcb0e DTOs decoded real serializer responses from every ref with the same outcomes. This covers the network layer only.

| Step | Breaking | Backward compatible |
|---|---|---|
| 0.11.0 -> 0.12.0 (#11, #13) | Semantic: presence events without consent_generation are answered stale after a withdrawal and re-grant (FINDING-7004). | consent_generation on two responses and one request; optional sign-in declared on 10 operations; anonymous fetch=demand served from cache; 400 invalid_cursor and 503 codes. |
| 0.12.0 -> 0.13.0 (#14) | Build gate: Android pin and QuietAlternativeDto lag the contract (FINDING-7005). | QuietAlternative.primary_photo; 3 internal admin operations. |
| 0.13.0 -> 0.14.0 (#15) | None found. | ETag/304 and Cache-Control on destination detail and boundary; gzip. |

**Required Android migration work (B):** consent_generation support (commit c1483b4 on #11, never compiled with the new UI); re-pin to 0.14.0 and update `ContractConformanceTest`; map `primary_photo`.

**Required backend corrections (both):** FINDING-1001, 1012, 1013 (headers on 500), 1014, 1020, 1501, 2502; contract additions for 526, 1021, 1023, 1029.

`API_COMPATIBILITY_MATRIX.json`.

## 11. Community, creator and social status

Android statuses are static.

| Capability | Baseline A | Baseline B | Findings |
|---|---|---|---|
| Creator Programme overview (GET /creators/me) | IMPLEMENTED BUT UNVERIFIED | IMPLEMENTED BUT UNVERIFIED | 1024 |
| Creator application submit with social handles (POST /creators/applications) | PARTIALLY INTEGRATED | PARTIALLY INTEGRATED | 1024, 7003, 1009, 7008 |
| List / withdraw my applications | IMPLEMENTED BUT UNVERIFIED | IMPLEMENTED BUT UNVERIFIED | none |
| Creator dashboard: referral statistics (GET /creators/referrals) and rewards (GET /creators/rewards) | BROKEN INTEGRATION | IMPLEMENTED BUT UNVERIFIED | 1000, 1013 |
| Referral code entry by a new user (POST /creators/referrals) | FRONTEND MISSING | FRONTEND MISSING | 2002, 2504, 2003 |
| Referral conversion and creator points | BROKEN INTEGRATION | BROKEN INTEGRATION | 5500, 5502 |
| Reward catalogue and redemption (photo book) | IMPLEMENTED BUT UNVERIFIED | IMPLEMENTED BUT UNVERIFIED | 538, 530 |
| Community Footprints feed (GET /footprints/community) and detail | PARTIALLY INTEGRATED | PARTIALLY INTEGRATED | 508, 526, 3001, 521, 522, 2507, 3502 |
| My footprints: create, list, edit, delete | BROKEN INTEGRATION | BROKEN INTEGRATION | 1000, 1001, 1007, 1021, 1511, 4505, 4513, 532, 4509, 503 |
| Footprint reactions (same experience / helpful) | IMPLEMENTED BUT UNVERIFIED | IMPLEMENTED BUT UNVERIFIED | 1510 |
| Report (flag) a community footprint | FRONTEND MISSING | FRONTEND MISSING | 539, 1017 |
| Community experience summary (GET /footprints/community/summary) | FRONTEND MISSING | FRONTEND MISSING | 3001 |
| Local Awareness tips: feed, post, vote, flag, delete | PARTIALLY INTEGRATED | PARTIALLY INTEGRATED | 1014, 1023, 4506, 521, 526 |
| Contribution photos (upload, owner preview, public display, removal) | PARTIALLY INTEGRATED | PARTIALLY INTEGRATED | 512, 1501, 1016, 1505, 2502, 533, 530 |
| Community profiles, travel posts, comments, follows | BACKEND MISSING | BACKEND MISSING | 508, 1502, 1503 |
| Community/creator notifications | BROKEN INTEGRATION | PARTIALLY INTEGRATED | 1027, 1000 |
| Moderation of community content and creator applications | PARTIALLY INTEGRATED | PARTIALLY INTEGRATED | 1017 |

`COMMUNITY_STATUS.json`.

## 12. Database seeding readiness

**NOT READY on both baselines.** Nothing was seeded. The PR stack changes no profile, content, provenance or licence structure.

| Requirement | State | Findings |
|---|---|---|
| Profile fields (handle, bio, avatar, interests, home region) | Absent: users has id, display_name, status, market, onboarding_completed_at | 1502 |
| Account type for editorial or creator profiles | Absent: auth provider limited to google and demo | 1502 |
| Profile photo | Absent: media purpose limited to footprint and local_awareness | 1502, 1505 |
| Creator profiles | Application needs contact details, terms version and a handle; 503 until creator terms are published | 1024 |
| Posts and community content | No post entity; footprints must be location-verified; tips expire after 30 days | 1503, 508 |
| Provenance and idempotent seeding | Absent: only the demo seed, which truncates and refuses live | 1504, 1511 |
| Media storage and licensing | Local disk only; no licence columns | 1016, 1505 |
| Catalogue prerequisite | Fresh database has 0 destinations, places, data sources, users, timezone areas | 1518, 3000 |
| Venue ingestion and updates | Pipeline tests pass; OSM hours published as verified; deactivation orphans saves and footprints | 1006, 1508, 1001 |
| Destination photos and descriptions | Only the disabled Wikidata job writes them, and it duplicates OSM venues | 3000, 1507, 3501 |
| Community-signal surfaces | Need 3 distinct real users per place; cannot be seeded truthfully | 3001, 1506 |
| Launch geography | Not defined | 3002 |
| Consent and policy version | Android still sends 'pending-b13' | 503 |

Content dependencies present: 2 of 20 on a fresh database, 5 of 20 with the catalogue restored.

Migration dependencies:
- main head is 0013
- #11 adds 0014 (user_consents.generation)
- #13 adds 0015 (trigger_counters)
- #14 adds 0016 (besttime_venues.week_hours)
- #15 adds 0017 (trigram index) and edits 0016; deploy 0016 and 0017 together (FINDING-7010)
- b9abaf9 stops at 0007 on an older chain: do not merge
- downgrade below 0002 fails on a populated database on main and #15 (FINDING-1514)

`SEEDING_READINESS.json`.

## 13. Launch blockers

Baseline A: 16 of 17 baseline blockers still block, plus 1 new = **17**. Baseline B: 15 of 17 still block, plus 1 new = **16**.

| Finding | Severity | Title | A | B |
|---|---|---|---|---|
| FINDING-500 | P1 | A manually chosen area can never be cleared, so device location is never used again | BLOCKING | BLOCKING |
| FINDING-502 | P1 | Terms of Service and Privacy Policy cannot be opened anywhere in the app | RESOLVED | RESOLVED |
| FINDING-503 | P1 | Consents are recorded against a placeholder policy version 'pending-b13' | BLOCKING | BLOCKING |
| FINDING-506 | P1 | ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable | BLOCKING | BLOCKING |
| FINDING-509 | P1 | Live build configuration is empty; without it no user can get past sign-in | BLOCKING | BLOCKING |
| FINDING-539 | P1 | Community footprints cannot be reported from the app | BLOCKING | BLOCKING |
| FINDING-1000 | P1 | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals | BLOCKING | RESOLVED |
| FINDING-1001 | P1 | GET /footprints fails permanently for a user once any visited destination is deactivated | BLOCKING | BLOCKING |
| FINDING-1002 | P1 | With default live configuration no destination has a current crowd reading | BLOCKING | BLOCKING |
| FINDING-1003 | P1 | Plus crowd predictions are sold as a feature but cannot be produced in live | BLOCKING | BLOCKING |
| FINDING-1018 | P1 | Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open | BLOCKING | BLOCKING |
| FINDING-1501 | P1 | Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked | BLOCKING | BLOCKING |
| FINDING-2002 | P1 | New users cannot enter a referral code, so verified referrals are impossible | BLOCKING | BLOCKING |
| FINDING-2015 | P2 | The launcher icon is a placeholder | BLOCKING | BLOCKING |
| FINDING-3000 | P1 | The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues | BLOCKING | BLOCKING |
| FINDING-3500 | P1 | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance | BLOCKING | BLOCKING |
| FINDING-4501 | P1 | Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open | BLOCKING | BLOCKING |
| FINDING-7000 | P1 (new) | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither | BLOCKING | BLOCKING |

Conditional blockers, still open on both unless a product decision removes the feature: 505, 507, 508, 1502, 1503, 3001.

Evidence per blocker: `LAUNCH_BLOCKERS_REVALIDATION.md` and `.json`.

## 14. Recommended backend merge sequence

android/ui-refresh is already in main. `git merge-tree` shows 0 textual conflicts between main and each stack head; the risks are semantic (FINDING-7004, 7005). Use merge commits: a squash of #11 causes 8, 14 and 15 conflicted files for #13, #14 and #15.

| Step | Action | Contract | Migrations | Resolves |
|---|---|---|---|---|
| 1 | Merge PR #11 with a merge commit. Build and test Android on the merged tree on a machine with the SDK. | 0.12.0 | 0014 | 1000, 1010, 1011, 4506, 4511, 2507 |
| 2 | Merge PR #13. | 0.12.0 | 0015 | none |
| 3 | Merge PR #14 and #15 together with one Android change: re-pin to 0.14.0, add QuietAlternativeDto.primary_photo and mapping, update ContractConformanceTest. | 0.14.0 | 0016, 0017 | none |
| 4 | PR #12 (docs only) at any time. | - | - | none |
| 5 | Separate change: restore the cab2a85 photo-discard hunks on top of the stack and extend them to consent revocation. | - | - | 1501 |

Deploy order: Migrations, then server, then app. Set FORWARDED_ALLOW_IPS. Do not serve 0.12.0+ to app builds without consent_generation (FINDING-7004).

Do not: squash-merging any stack PR; deploying #14 without #15; merging b9abaf9. b9abaf9 conflicts in 21 files with main and 18 with #15.

`MERGE_SEQUENCE.json`.

## 15. Implementation roadmap

| Phase | Content | Items |
|---|---|---|
| 1 | Owner decisions | D1-D12 from the baseline UNRESOLVED_DECISIONS.md; N-1 Terms acceptance; N-5 creator handle rule; Community profiles/posts scope (FINDING-508) |
| 2 | Integrate the backend stack | Baseline tasks B2-0 and B2-1 via merge steps 1-4; N-2; N-3; N-7 |
| 3 | Mandatory launch fixes not on any PR | B7-3 (1501); B5-1 (1001); B8-1 (3500); B4-1 (500); B4-3 (539); B4-5 (2002); B10-1 (506); B6-3 (4501); B6-2 (503); B8-7 (1003); N-1 |
| 4 | Content and seeding prerequisites | B0-0 to B0-9; B1-1 to B1-3 in a separate seeding workflow |
| 5 | Production and crowd source | B6-1 (509, 1018); B8-3 (1002); B8-4 (3001) |
| 6 | Verification | B11 (Android CI and contract tests); B12-1 end-to-end journeys; B13-1 device validation |

Of the 75 baseline tasks, status on A is 1 DONE, 68 OPEN, 6 PARTLY DONE; on B 1 DONE, 61 OPEN, 13 PARTLY DONE. Per-task status and the 8 new tasks: `IMPLEMENTATION_ROADMAP.json`. Task definitions stay in the baseline `13-roadmap/`.

## 16. Remaining verification limitations

- No Android SDK: no Gradle build, unit, instrumentation, lint or device run. All Android conclusions are static or plain-JVM.
- The owner-reported Android build PASS and 1,001 unit tests (0 failures, 8 skipped; excluding :app) are external evidence and were not reproduced. Android unit tests do not prove integration.
- The plain-JVM harness compiles only :core:model, :core:common and :core:network. core:data and feature code on merged trees was never compiled.
- No end-to-end journey was run through the Android app against any backend (0 of 21).
- No deployed environment. Production configuration, sign-in, billing and push were not exercised.
- No paid provider call: BestTime latency and budget behaviour are unmeasured. Redis-backed rate limiting was not exercised.
- The canonical catalogue dump is in a private repository: real catalogue, photo and description counts were not re-measured.
- No seeding, demo seed run or map package build. Migration duration at production scale was not measured.
- gh is not authenticated: PR state comes from git ancestry, and PR descriptions and CI results were not read.
- Legal pages were checked on the public website; their sources are not on main. No brand-gate run for FINDING-2015.
- Creator referrals page 2 on the stack was not executed by investigation C (covered by B and F probes).
- The revalidation step re-checked 36 findings itself; the others rest on the investigations' evidence.
- Line numbers refer to 63bcb0e unless a ref is named. Refs were read on 2027-01-01; later pushes are not covered.

## 17. Dependencies on the local backend stash

The stash is b9abaf9's backend (Addendum 1) and was inspected, so no conclusion rests on unavailable code. These conclusions would differ if that backend were used:

| Finding | Difference |
|---|---|
| FINDING-1003 | b9abaf9's backend has no legacy_coordinate_observations_enabled setting (probe p21 errored with KeyError); prediction behaviour there may differ (B). |
| FINDING-1005 | b9abaf9's backend has no BestTime module (probe p20 errored: relation besttime_venues does not exist), so the finding would not apply there (B). |
| FINDING-1007 | b9abaf9's backend has no destination boundary column (probe p18 errored), so the finding would not apply there (B). |
| FINDING-1010 | b9abaf9's backend has no BestTime integration (module app.domains.crowds.besttime absent), so the finding would not apply there (B). |
| FINDING-1501 | Under b9abaf9's backend (carries cab2a85 media.discard/remove_file) deletion and photo detachment would be fixed but consent revocation would not: PARTIALLY RESOLVED there (B probe p22 on b9abaf9). |
| FINDING-7003 | Under b9abaf9's backend (both handles required, platform-specific patterns, contract 0.4.0) the Android form would match the server and this finding would not exist; that backend is historical and not authoritative (Addendum 1). |
| FINDING-7008 | b9abaf9's backend uses per-platform patterns, so cross-platform links would be rejected there (F); historical only. |
