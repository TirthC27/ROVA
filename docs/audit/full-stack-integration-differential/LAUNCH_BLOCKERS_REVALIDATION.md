# Launch blockers revalidation

ROVA_FULL_STACK_DIFFERENTIAL_AUDIT, revalidation step (round 0; round 1 correction for review R1-01 on FINDING-1501, no status or count changed). Generated from `LAUNCH_BLOCKERS_REVALIDATION.json`; the counts below come from that file.

- **Baseline A (current):** Android main 63bcb0e + backend main (contract 0.11.0).
- **Baseline B (intended):** Android main 63bcb0e + backend 68cbe70 (contract 0.14.0, stack #11 → #13 → #14 → #15).

## Summary

| | Baseline A | Baseline B |
|---|---|---|
| Baseline blockers still blocking | 16 of 17 | 15 of 17 |
| Baseline blockers resolved | 1 (FINDING-502) | 2 (FINDING-502, FINDING-1000) |
| New launch blockers | 1 (FINDING-7000) | 1 (FINDING-7000) |
| Current launch blockers | **17** | **16** |
| Conditional blockers (product decision) still open | 6 of 6 | 6 of 6 |

No P0 exists in the baseline or among the new findings. FINDING-502 is resolved at the static level: the links exist and the pages are served, but no device tap test ran. Stash-dependent blockers (would differ under b9abaf9's backend): FINDING-1003, FINDING-1501.

## The 17 baseline blockers

| Finding | Sev | Title | Baseline A | Baseline B | Resolution exists | Remaining work |
|---|---|---|---|---|---|---|
| FINDING-500 | P1 | A manually chosen area can never be cleared, so device location is never used again | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Android: 'Use current location' action that clears the saved area; decide whether sign-out clears it. |
| FINDING-502 | P1 | Terms of Service and Privacy Policy cannot be opened anywhere in the app | RESOLVED (ALREADY RESOLVED) | RESOLVED (ALREADY RESOLVED) | main (Android: cab2a85 legal links, carried into 63bcb0e by 9302111) | None for the finding. Residual: keep the hosted legal page sources under version control (rova-landing/ is not on main); consent prompts have no links; Terms acceptance is FINDING-7000. |
| FINDING-503 | P1 | Consents are recorded against a placeholder policy version 'pending-b13' | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Product owner: publish versioned consent text; app and server use the published version instead of 'pending-b13'. |
| FINDING-506 | P1 | ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Product owner: remove 3D terrain from Plus copy and control until implemented. |
| FINDING-509 | P1 | Live build configuration is empty; without it no user can get past sign-in | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Supply live configuration values and add a release-build check. |
| FINDING-539 | P1 | Community footprints cannot be reported from the app | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Android: report action on community footprint detail calling the existing flags endpoint. |
| FINDING-1000 | P1 | Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals | STILL BLOCKING (STILL VALID) | RESOLVED (ALREADY RESOLVED) | PR #11 (0159176, fix/sprint4-5-validation-defects; not merged into main; inherited by #13, #14, #15) | Baseline A: merge PR #11 (or port its cursor helpers). Baseline B: none. |
| FINDING-1001 | P1 | GET /footprints fails permanently for a user once any visited destination is deactivated | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Backend: return footprint destinations regardless of status; re-point on merge. Not on any PR. |
| FINDING-1002 | P1 | With default live configuration no destination has a current crowd reading | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Product owner: launch crowd source and budget decision. |
| FINDING-1003 | P1 | Plus crowd predictions are sold as a feature but cannot be produced in live | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Product owner: remove predictions from Plus or approve a history source. |
| FINDING-1018 | P1 | Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Owner: deploy and configure production (sign-in, billing, push, secrets, disclosure version, FORWARDED_ALLOW_IPS). |
| FINDING-1501 | P1 | Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none on main or any PR. A partial fix covering deletion and detachment, not revocation, sits in commits already in main's history (cab2a85, and its descendants 6a19585 and 18f170a; also carried by the historical snapshot b9abaf9), but 9302111 removed its backend hunks; it has to be restored on main or a PR by reverting those hunks of 9302111 or cherry-picking cab2a85's backend hunks (merging cab2a85 would change nothing). None of #11-#15 contains it | Backend: re-apply the cab2a85 discard hunks onto the stack and extend them to consent revocation; not on main or any PR. |
| FINDING-2002 | P1 | New users cannot enter a referral code, so verified referrals are impossible | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Android: referral-code entry calling the existing repository method; needs FINDING-1024 terms and FINDING-507 billing to convert. |
| FINDING-3000 | P1 | The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Seeding prerequisite B0: enrich launch-area destinations with licensed photos and descriptions. |
| FINDING-3500 | P1 | Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Android: render distance_from_origin_m with qn_distance_from when the request used destination_id. |
| FINDING-4501 | P1 | Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Product owner: decide whether venue presence ships; otherwise remove the permission from the launch manifest. |
| FINDING-2015 | P2 | The launcher icon is a placeholder | STILL BLOCKING (STILL VALID) | STILL BLOCKING (STILL VALID) | none | Owner: supply brand masters. Main adds a live-release brand gate meant to fail live release and staging builds while placeholders exist (gate not run here). |

## Conditional blockers (block launch unless a product decision removes them from scope)

| Finding | Sev | Title | Baseline A | Baseline B |
|---|---|---|---|---|
| FINDING-505 | P1 | Push notifications are not implemented, but the app requests permission and offers push and crowd alerts | STILL VALID | STILL VALID |
| FINDING-507 | P1 | Live builds have no billing implementation, so ROVA Plus cannot be bought | STILL VALID | STILL VALID |
| FINDING-508 | P1 | Android cannot show community profiles or travel posts that the seeding plan assumes | STILL VALID | STILL VALID |
| FINDING-1502 | P1 | Schema cannot represent the intended initial profiles: no profile fields and no account-type marker | STILL VALID | STILL VALID |
| FINDING-1503 | P1 | Community content model cannot hold editorial seed content without claiming verified visits | STILL VALID | STILL VALID |
| FINDING-3001 | P1 | Community-signal surfaces stay empty for the first users and cannot be filled truthfully by seeding | STILL VALID | STILL VALID |

## New launch blockers

| Finding | Sev | Title | Applies to | Reason |
|---|---|---|---|---|
| FINDING-7000 | P1 | Published Terms require recorded Terms acceptance and an 18+ confirmation at account creation; the app and API have neither | A, B | Published Terms 2.1 (sections 2.1 and 2.4, effective 31 December 2026) require an account-creation step in which users accept the Terms and confirm they are 18 or older, with a stored record of the accepted version and time; neither the app nor the API has that step or record. Either the flow is built or the owner changes the published Terms. |

## New findings that do not block launch

| Finding | Sev | Applies to | Blocks integration | Why not a launch blocker |
|---|---|---|---|---|
| FINDING-7001 | P2 | A, B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7002 | P2 | A, B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7003 | P2 | A, B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7004 | P2 | B | True | Affects only Baseline B, and only accounts that withdrew and re-granted venue detection; venue presence itself is gated by FINDING-4501. Blocks integration: the Android consent_generation change must ship with or before any 0.12.0+ backend. |
| FINDING-7005 | P2 | B | True | Build-time gate on the merged tree; fixed by the Android re-pin and DTO field in the same change as #14/#15. Blocks integration, not users. |
| FINDING-7006 | P3 | A, B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7007 | P3 | A, B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7008 | P3 | A, B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7009 | P3 | B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |
| FINDING-7010 | P3 | B | False | P2/P3 defect with no launch-blocking user, data or compliance impact by itself. |

## Per-blocker evidence

- **FINDING-500** (STATIC): STILL VALID on both baselines. SearchViewModel.kt:143 is still the only production caller of setManualArea and always passes a non-null area; no 'use current location' action exists. DataCleanup.onSignedOut now also clears DeviceAreaMemo but still keeps the saved area. The backend PR stack touches no file involved. A and F agree.
- **FINDING-502** (RUNTIME RE-RUN + STATIC): ALREADY RESOLVED on main (cab2a85, carried into 63bcb0e by 9302111); the same Android code applies to Baseline B. Sign-in (SignInScreen.kt:137-139) and a Settings Legal section (SettingsScreen.kt:152-158) open https://its-rova.app pages, which meets the acceptance criterion 'Both documents open from sign-in and Settings' at the static level the baseline used. The pages were reachable on 2027-01-01 (A TEST-A-05; re-fetched here). Limits: no device tap test; the page sources (rova-landing/) are not in the repository; consent prompts still have no links; the missing Terms acceptance record is filed separately as FINDING-7000.
- **FINDING-503** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. 'pending-b13' is still used in 4 production files (PrivacyViewModel, SetupPermissionsViewModel, PostTipViewModel, FootprintViewModels). C replayed the requests and the server accepts the placeholder (200) on main and #11-#15. Publishing website policies did not change the version the app records. A, C, D and F agree.
- **FINDING-506** (STATIC): STILL VALID on both baselines. PLUS_FEATURES still lists TERRAIN_3D (PlusViewModels.kt:36) and strings.xml:7 still sells 'Advanced 3D terrain'.
- **FINDING-509** (STATIC): STILL VALID on both baselines. Live configuration is still read from Gradle properties, ROVA_* environment variables or a local file and defaults to empty (app/build.gradle.kts:23-29, 111-117); no values are committed. The new live-release brand gate (see FINDING-2015) adds a second release-time failure while placeholders exist.
- **FINDING-539** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. Services.kt:434-435 declares flagFootprint and the backend route exists on every ref, but no production Android code calls it.
- **FINDING-1000** (RUNTIME RE-RUN + STATIC): Baseline A STILL VALID: main's backend is byte-identical to 21b66d1 and still compares the raw cursor string with timestamp columns in all four handlers; B and C reproduced page 2 = 500 at runtime. Baseline B ALREADY RESOLVED by PR #11: cursor_time/cursor_uuid (core/schemas.py:102-125) parse the cursor in all four handlers, and page 2 = 200 on #11, #13, #14 and #15 (B probes p01-p04, C replay). No commit message names this fix; the touch-map lead was confirmed by code and probes.
- **FINDING-1001** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. _footprint_out indexes sums[r.destination_id] (engagement/router.py:182), and _summaries is built from discovery.base_query(), which keeps only active destinations (discovery/service.py:134 on main, :139 on #15). B probe p07 and C probe P-1001 return 500 on main and every stack head.
- **FINDING-1002** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. besttime_enabled defaults to False on main (config.py:107) and #15 (config.py:125), and no other current-reading source is configured. In Baseline B anonymous demand is served from cache only (PR #11), which removes the only current-reading path for signed-out users. Needs the product owner's crowd source and budget decision.
- **FINDING-1003** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. B probe p21 shows predictions still depend on the disabled legacy observation setting (legacy_coordinate_observations_enabled False at config.py:79 on main, :97 on #15); entitlements and copy are unchanged. Stash-dependent: b9abaf9's backend has no such setting.
- **FINDING-1018** (STATIC): STILL VALID on both baselines. docs/BLOCKERS.md is identical on main and all four stack heads, and no deployment or production configuration exists in the repository. The stack adds settings (FORWARDED_ALLOW_IPS, database timeouts, BestTime caps) that also need production values.
- **FINDING-1501** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. B probe p22 returns 200 for the photo after footprint deletion and after consent revocation on main and #11-#15. The cab2a85 photo-deletion fix (media.discard/remove_file) is absent from main and every stack head ('async def discard' is found only on cab2a85, its descendants 6a19585 and 18f170a, and b9abaf9). cab2a85 is in main's history, but 9302111 removed its backend hunks when it restored backend/ from main. Main's Android now offers 'Remove photo' and 'Replace photo' on footprints (ContributionMedia.kt:190-212), which detaches photos through PATCH without discarding them, and the published Terms section 13.6 promise deletion. Candidate NEW-A-004 is merged into this finding (DISPUTED_CONCLUSIONS DC-11). Stash-dependent: under b9abaf9's backend deletion would be fixed but revocation would not.
- **FINDING-2002** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. applyReferralCode exists in the repository layer (PlusRepositories.kt:174-177) but no feature or app code calls it, and no route for code entry was added (Routes.kt identical to 21b66d1).
- **FINDING-3000** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. wikidata_ingestion_enabled stays False (config.py:156 on main, :186 on #15). D found 0 destinations and photos on a fresh database and duplicates when Wikidata runs after OSM. #14's QuietAlternative.primary_photo only exposes existing photos and adds none.
- **FINDING-3500** (RUNTIME RE-RUN + STATIC): STILL VALID on both baselines. The backend still sets distance_m from the search origin, which is the hero place when destination_id is given (quiet.py:157-158 on main, :216-217 on #15). The redesigned Android tile prints item.distanceMeters ?: item.distanceFromReferenceMeters as a bare 'X km' (QuietNearbyScreen.kt:455), and the 'km from <place>' string (qn_distance_from, strings.xml:32) has no Kotlin reference. C measured distance_m == distance_from_origin_m on 5 of 5 alternatives on main and #15.
- **FINDING-4501** (STATIC): STILL VALID on both baselines. core/location's AndroidManifest.xml:11 declares ACCESS_BACKGROUND_LOCATION and no flavour removes it.
- **FINDING-2015** (STATIC): STILL VALID on Baseline A; STILL VALID on Baseline B (investigations A, D agree). [A] Adaptive icon still uses ic_launcher_placeholder_foreground. Mitigation on main: live release and staging builds now depend on :core:brand:verifyBrandAssets, so a placeholder cannot be shipped in a live release build (gate not executed here). Baseline B (Android main + backend 68cbe70): the PR stack changes no file on the Android side of this finding, so the classification is the same.

Hidden Gems remains UNDER DEVELOPMENT — INTENTIONALLY DEFERRED; no Hidden Gems item is a launch blocker.
