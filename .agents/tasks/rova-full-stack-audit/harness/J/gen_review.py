"""Agent J (Phase 4): writes 12-review/DISPUTED_FINDINGS.json, TMP/review/review-gate.json and
TMP/review/correction_rounds.json from the verdict table below. Original severity, confidence, verification
status and title are read from the agents' findings files, never retyped."""

from __future__ import annotations

import glob
import json
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
AUD = WT / "docs/audit/full-stack-integration"
TMP = WT / ".agents/tasks/rova-full-stack-audit"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"

orig: dict[str, tuple[str, dict]] = {}
for f in sorted(glob.glob(str(AUD / "*/*FINDINGS.json"))):
    if "/12-review/" in f:
        continue  # J's own output
    d = json.load(open(f))
    for x in d["findings"]:
        orig[x["id"]] = (d["agent"], x, str(Path(f).relative_to(AUD)))

P1 = "P1 (all P1 verified; there are no P0)"
SAMPLE = "P2/P3 risk-based sample"

# id: (selection, verdict, reasons, evidence, required correction, canonical/duplicateOf, revised severity)
V: dict[str, dict] = {}


def v(i, sel, verdict, reasons, evidence, required="NONE", dup=None, sev=None, gate=False):
    V[i] = dict(selection=sel, verdict=verdict, reasons=reasons, evidence=evidence, required=required,
                duplicateOf=dup, revisedSeverity=sev, gate=gate)


# ---------------------------------------------------------------- P1 ------------------------------------------------
v("FINDING-500", P1, "ACCEPTED",
  "Confirmed. setManualArea has one caller and it always passes a non-null area; every discovery ViewModel uses the device fix only for AreaSelection.None; sign-out keeps preferences. P1 is proportionate: after one area pick, location-aware discovery is gone for the life of the install. Canonical for the manual-area cluster.",
  ["android/feature/search/src/main/kotlin/com/rova/feature/search/SearchViewModel.kt:139-148 (only call, :143, non-null)",
   "grep setManualArea: only Repositories.kt:316 (interface), DataStoreUserPreferencesRepository.kt:50, SearchViewModel.kt:143",
   "android/core/data/src/main/kotlin/com/rova/core/data/preferences/DataStoreUserPreferencesRepository.kt:40-42",
   "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt:110-113",
   "android/core/data/src/main/kotlin/com/rova/core/data/cleanup/DataCleanup.kt:37-49 (logout keeps preferences)"])
v("FINDING-2004", P1, "DUPLICATE", "Same defect, same lines and same resolution as FINDING-500 (parallel Phase 1 agents).",
  ["Compare FINDING-500 lineNumbers"], "K: merge into FINDING-500; keep FEAT-2001 in the merged feature list.", dup="FINDING-500")
v("FINDING-502", P1, "ACCEPTED",
  "Confirmed. The sign-in labels are rendered by a plain Text loop with no click handler; Settings has no legal row; settings_privacy_policy is declared but never referenced. Store and consent compliance make P1 appropriate. Canonical.",
  ["android/feature/auth/src/main/kotlin/com/rova/feature/auth/SignInScreen.kt:127-130",
   "android/feature/settings/src/main/kotlin/com/rova/feature/settings/SettingsScreen.kt:142-147",
   "android/feature/settings/src/main/res/values/strings.xml:15 (only occurrence of settings_privacy_policy)"])
v("FINDING-2005", P1, "DUPLICATE", "Same defect and evidence as FINDING-502.", ["Compare FINDING-502"],
  "K: merge into FINDING-502; keep FEAT-2014.", dup="FINDING-502")
v("FINDING-503", P1, "ACCEPTED",
  "Confirmed. Four Android constants send policy_version 'pending-b13'; the backend stores any string up to 32 characters, so consents are not tied to any approved text. Distinct from FINDING-1018 (backend deployment) because the Android constant must change too.",
  ["android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt:231",
   "android/feature/setup/src/main/kotlin/com/rova/feature/setup/SetupPermissionsViewModel.kt:29",
   "android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/PostTipViewModel.kt:213",
   "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintViewModels.kt:59",
   "backend/app/domains/users/service.py:83-95 (upsert of the client-supplied version)"],
  "NONE. Fix-risk note for K: the recommendation 'block grants until then' also blocks community sharing, so no user can publish footprints or tips at launch; state this as a product decision.")
v("FINDING-504", P1, "PARTIALLY ACCEPTED",
  "The code-entry gap is confirmed (applyReferralCode has no caller under android/feature). The claim that normal users having no code is a defect, and the recommendation to 'build a user referral flow (share code...)', contradict the approved scope: referral codes belong to approved creators only. The finding also omits two other blocks on the same journey: applications are refused until programme terms are published (FINDING-1024, B-17) and a referral converts only on a verified paid purchase, which live cannot make (FINDING-507, FINDING-5500).",
  ["android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreFeatureEntry.kt:37",
   "android/core/data/src/main/kotlin/com/rova/core/data/plus/PlusRepositories.kt:174-178 (no caller)",
   "ROVA_UI/KIRO_LOCAL.md:24, :50, :104, :120 (Creator Programme owns verified referrals; referral entry 'where approved')",
   "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22-28 (a creator's personal code; a referred account applies it)",
   "backend/app/domains/creators/service.py:170-224 (attach_referral before first paid purchase; on_purchase_paid converts)"],
  "A: retitle to the code-entry and card-audience gap; move 'user-to-user referral flow' to alternativeResolution as unapproved new scope for the product owner; add dependencies FINDING-2002, FINDING-1024, FINDING-507, FINDING-5500; then K may merge it into FINDING-2002.",
  gate=True)
v("FINDING-2002", P1, "ACCEPTED",
  "Confirmed and correctly framed against the approved creator-only model: the backend accepts codes but no Android screen, sign-in parameter or deep link submits one. Canonical for the referral code-entry gap. K should add the conversion dependency recorded in FINDING-5500.",
  ["android/core/data/src/main/kotlin/com/rova/core/data/plus/PlusRepositories.kt:174-178",
   "android/core/data/src/main/kotlin/com/rova/core/data/repository/Repositories.kt:390-391",
   "backend/app/domains/creators/router.py:266-274", "docs/BLOCKERS.md:118 (A-INV-22 code entry not built), :120 (A-LINK-01)"])
v("FINDING-505", P1, "ACCEPTED",
  "Confirmed. No Firebase or messaging artifact in the version catalogue or build files; registerPushToken is defined but never called; the setup step still requests POST_NOTIFICATIONS. launchScope UNKNOWN is honest because the product owner must choose FCM or hiding the controls. Canonical.",
  ["android/gradle/libs.versions.toml (no firebase/messaging entries)",
   "android/core/data/src/main/kotlin/com/rova/core/data/notifications/CachedNotificationRepository.kt:172-181 (no caller)",
   "android/feature/setup/src/main/kotlin/com/rova/feature/setup/SetupPermissionsScreen.kt:106",
   "android/feature/setup/src/main/AndroidManifest.xml:4"])
v("FINDING-2007", P1, "DUPLICATE", "Same root cause and evidence as FINDING-505; adds the crowd-alert copy.",
  ["Compare FINDING-505"], "K: merge into FINDING-505 and keep tags.crowd=true from FINDING-2007.", dup="FINDING-505")
v("FINDING-506", P1, "ACCEPTED",
  "Confirmed. Plus copy lists 'Advanced 3D terrain'; for an entitled user the button shows '3D terrain is unavailable in this map renderer.'; feature/terrain holds only a build file; TerrainRoute is declared and never registered. Canonical.",
  ["android/feature/offlinemaps/src/main/kotlin/com/rova/feature/offlinemaps/OfflineViewer.kt:140-146",
   "android/feature/plus/src/main/res/values/strings.xml:7", "android/feature/plus/src/main/kotlin/com/rova/feature/plus/PlusViewModels.kt:36",
   "android/core/navigation/src/main/kotlin/com/rova/core/navigation/Routes.kt:88", "android/feature/terrain/ (build.gradle.kts only)"],
  "NONE. K: FINDING-2000 says blocksLaunch true, FINDING-506 says UNKNOWN. Use 'true if Plus is sold at launch' and record it as a product decision.")
v("FINDING-2000", P1, "DUPLICATE", "Same defect as FINDING-506 with the renderer cause (A-MAP-07).", ["Compare FINDING-506"],
  "K: merge into FINDING-506; carry the A-MAP-07 root cause and reconcile blocksLaunch.", dup="FINDING-506")
v("FINDING-507", P1, "ACCEPTED",
  "Confirmed: the live flavour binds LiveUnconfiguredBillingChannel unconditionally and every call returns NotConfigured. Small precision for K: the Play Billing library is declared and feature/billing depends on it, but no BillingClient implementation exists, so 'no billing implementation' is accurate while 'no billing dependency' would not be.",
  ["android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt:33-35, :44-57",
   "android/gradle/libs.versions.toml:30, :119; android/feature/billing/build.gradle.kts:10"])
v("FINDING-508", P1, "PARTIALLY ACCEPTED",
  "The finding (no Android surface for profiles or travel posts) is confirmed. Its option 'seed clearly labelled editorial footprints/tips within today's model' cannot be done: community footprints must be location-verified (database check), and the Android detail screen hard-codes 'Anonymous traveller' and 'Visited <date>'. Today's model cannot label an editorial item, and following the option would show editorial content as a traveller's visit (spec section 4).",
  ["android/core/network/src/main/kotlin/com/rova/core/network/dto/EngagementDtos.kt:91-108",
   "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt:375-377",
   "android/feature/footprints/src/main/res/values/strings.xml:16-19",
   "backend/app/domains/engagement/models.py:69 (community_requires_verified)"],
  "A: rewrite option (a) to say editorial footprints or tips need, at minimum, a provenance field in the API (B0-4) and an Android label that replaces 'Anonymous traveller' / 'Visited' for non-traveller content, before any is shown. Link FINDING-1503 and 06-data-readiness/SEEDING_BLOCKERS.md:21-22, :36.",
  gate=True)
v("FINDING-2008", P1, "DUPLICATE", "Same product gap as FINDING-508 (no profile/post surface), stated at product level. Option (a) has the same defect as FINDING-508's.",
  ["Compare FINDING-508", "ROVA_UI/KIRO_LOCAL.md:12-25 (approved scope has no public profiles or posts)"],
  "K: merge into FINDING-508 after A's correction; keep the KIRO_LOCAL.md scope citation.", dup="FINDING-508")
v("FINDING-509", P1, "ACCEPTED",
  "Confirmed. Live values come from rovaConfig with empty defaults; StartGate routes every signed-out user to sign-in; an empty client id returns NotConfigured. Canonical for live Android configuration.",
  ["android/app/build.gradle.kts:96-108", "android/app/src/main/kotlin/com/rova/app/ui/AppShellViewModel.kt:127-133",
   "android/feature/auth/src/main/kotlin/com/rova/feature/auth/CredentialManagerGoogleIdTokenProvider.kt:28-30"],
  "NONE. Fix-risk note: scope the proposed 'fail the build when keys are empty' check to release/live variants so debug, demo and CI builds keep working.")
v("FINDING-2017", P1, "DUPLICATE", "Subset of FINDING-509 (Google client id part).", ["Compare FINDING-509"],
  "K: merge into FINDING-509.", dup="FINDING-509")
v("FINDING-539", P1, "ACCEPTED",
  "Confirmed. flagFootprint is declared in Retrofit and served by the backend (per-user deduplicated, auto-hide at 3), but nothing in core/data or feature/footprints calls it. User-generated photos and text without in-app reporting justify P1. Canonical.",
  ["android/core/network/src/main/kotlin/com/rova/core/network/service/Services.kt:434-438 (only reference)",
   "backend/app/domains/engagement/router.py:563-589"])
v("FINDING-2006", P1, "DUPLICATE", "Same defect as FINDING-539.", ["Compare FINDING-539"], "K: merge into FINDING-539.", dup="FINDING-539")
v("FINDING-1000", P1, "ACCEPTED",
  "Reproduced independently (TEST-5500, TEST-5501) and consistent with SQLAlchemy behaviour: a str compared with a DateTime column is bound as VARCHAR, hence 'timestamp with time zone < character varying'. Likelihood note for K: Android pages with limit=100, so page 2 needs more than 100 items. The wishlist full sync then fails outright, because fetchAll returns the first failed page. Creators (target 2,500 referrals) are the most exposed. P1 kept.",
  ["backend/app/domains/engagement/router.py:85-92, :290-298", "backend/app/domains/notifications/router.py:79-86",
   "backend/app/domains/creators/router.py:306-312", "android/core/network/src/main/kotlin/com/rova/core/network/call/Pagination.kt:29-30",
   "android/core/data/src/main/kotlin/com/rova/core/data/wishlist/OfflineFirstWishlistRepository.kt:210-224", "TEST-5500", "TEST-5501", "TEST-2506 (E)"])
v("FINDING-1001", P1, "ACCEPTED",
  "Reproduced independently (TEST-5501): GET /footprints 200 before and 500 after the referenced destination is set inactive; PATCH also 500. The venue refresh deactivates merged or removed venues, so this will happen in production. Canonical.",
  ["backend/app/domains/engagement/router.py:62-66, :182", "backend/app/domains/discovery/service.py:125-137 (status='active')",
   "backend/app/domains/discovery/venues/upsert.py:374-388", "TEST-5501"],
  "NONE. Fix-risk note: B's alternative 're-point footprints and wishlist items on merge' is a data rewrite that can collide with the wishlist (user, destination) key and the one-footprint-per-destination points key. Prefer C's read-side fix (unfiltered summaries for the owner's own rows) and keep community feeds filtered.")
v("FINDING-1500", P1, "DUPLICATE", "Same defect as FINDING-1001; adds the PATCH path and the exact base_query root cause.",
  ["Compare FINDING-1001", "TEST-1507 (C)", "TEST-5501"], "K: merge into FINDING-1001 and carry the PATCH evidence and C's resolution.", dup="FINDING-1001")
v("FINDING-1501", P1, "ACCEPTED",
  "Reproduced independently (TEST-5502): after DELETE /footprints/{id}, anonymous GET /media/{id} still returns 200 with 'public, max-age=86400' and the row stays approved. Content a user deleted stays public: P1 privacy. Canonical.",
  ["backend/app/domains/media/service.py:109-115", "backend/app/domains/media/router.py:81-89",
   "backend/app/domains/engagement/router.py:347-355", "backend/app/domains/users/service.py:98-110", "TEST-5502"],
  "NONE. Fix-risk notes: media.hide_for_review already exists and is used by flagging (engagement/router.py:585-586). Copies cached under 'public, max-age=86400' can outlive the fix by up to a day, so the resolution should include a shorter max-age or cache purge.")
v("FINDING-1008", SAMPLE, "DUPLICATE",
  "Same defect as P1 FINDING-1501 (B TEST-1027, C TEST-1508, J TEST-5502). B rated it P2; the canonical record is P1, and J agrees with P1 (deleted user content stays public).",
  ["Compare FINDING-1501", "TEST-5502"], "K: merge into FINDING-1501 at P1.", dup="FINDING-1501")
v("FINDING-1002", P1, "PARTIALLY ACCEPTED",
  "The core claim holds: in default live configuration every crowd producer is off or capped (P1, product decision). One statement is wrong: 'Lists only read caches, so BestTime data appears only after someone opens a destination.' GET /quiet-nearby with destination_id and fetch=demand runs ensure_fresh for the origin and enrich() for up to 3 alternatives, capped at 12 credits per origin per local hour. Android takes this path whenever a hero exists, and on first load and every refresh. Without a hero (the launch state, FINDING-3001) Android sends lat/lon and the server never looks up, so alternatives stay unverified even with BestTime enabled. Both facts change the budget advice.",
  ["backend/app/domains/crowds/router.py:470-505", "backend/app/domains/crowds/besttime/service.py:70 (QUIET_NEARBY_CREDIT_CAP = 12), :1058-1079",
   "backend/app/core/config.py:138", "backend/app/domains/crowds/engine.py:332-336 (cache-only applies to conditions_for)",
   "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:96-103",
   "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt:155, :180, :183-184"],
  "B: replace 'Lists only read caches, so BestTime data appears only after someone opens a destination' with: Explore, destination lists and the map read only caches; GET /quiet-nearby with destination_id and fetch=demand (the Android hero path, on first load and every refresh) looks up the origin and up to 3 alternatives, at most 12 credits per origin per local hour (crowds/router.py:470-505); without a hero Android sends lat/lon and no lookup happens, so alternatives stay unverified even with BestTime enabled. Size the budget recommendation to include Quiet Nearby hero lookups. Link FINDING-4000, FINDING-4001 and FINDING-3001.",
  gate=True)
v("FINDING-1003", P1, "ACCEPTED",
  "Confirmed: crowd_train reads only crowd_aggregates, which are built only from crowd_observations, which only the disabled legacy route writes; presence never writes aggregates; entitlements grant crowd_predictions to every Plus user. Canonical.",
  ["backend/app/workers/tasks.py:52-61", "backend/app/domains/crowds/engine.py:60-157, :363 (MIN_TRAIN_WEEKS = 6)",
   "backend/app/domains/crowds/router.py:76-91", "backend/app/core/config.py:79", "backend/app/domains/crowds/presence.py:4",
   "backend/app/domains/billing/service.py:147"])
v("FINDING-2001", P1, "DUPLICATE", "Same defect as FINDING-1003 from the product side (model readiness thresholds).",
  ["Compare FINDING-1003"], "K: merge into FINDING-1003; keep FEAT-2018 and the MIN_TRAIN_WEEKS detail.", dup="FINDING-1003")
v("FINDING-1015", P1, "DUPLICATE",
  "Same gap as FINDING-1502 (no profile fields or account type). Its content-model half is covered by FINDING-1503. FINDING-1502 is canonical because it is runtime-verified (TEST-1509) and names the minimum prerequisite.",
  ["Compare FINDING-1502 and FINDING-1503"], "K: merge into FINDING-1502; keep the 'no public profile endpoint' API detail.", dup="FINDING-1502")
v("FINDING-1502", P1, "ACCEPTED",
  "Confirmed in models: users has display_name/status/market only; travel_theme is beach|mountain; auth provider is google|demo; media purpose excludes avatar. The account_type prerequisite is additive and non-destructive. Canonical.",
  ["backend/app/domains/users/models.py:29-43, :54-68, :92-105", "backend/app/core/models.py:144-166"])
v("FINDING-1503", P1, "PARTIALLY ACCEPTED",
  "The constraint and content-model facts are confirmed. The recommended minimum prerequisite (a provenance column so editorial items can be community-visible with verified=false) is incomplete and, used alone, misleading: the API does not expose provenance, the Android detail screen labels every community footprint 'Anonymous traveller' and 'Visited <date>', and the verified pill appears only on the detail screen. Seeding under this resolution would show editorial content as traveller visits (spec section 4).",
  ["backend/app/domains/engagement/models.py:69", "backend/app/domains/engagement/schemas.py:72-86 (no provenance field)",
   "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt:325-331, :375-377",
   "android/feature/footprints/src/main/res/values/strings.xml:16-19"],
  "C: add to recommendedResolution and acceptanceCriteria that provenance is exposed in CommunityFootprint and LocalAwarenessItem (additive) and that Android renders an editorial label instead of 'Anonymous traveller' / 'Visited', before any editorial row is community-visible. Add dependency on FINDING-508.",
  gate=True)
v("FINDING-1018", P1, "ACCEPTED",
  "Confirmed from docs/BLOCKERS.md (B-01 to B-07 OPEN at lines 10-16). CONFIRMED with DOCUMENTATION ONLY is acceptable here because the claim is that the blockers are open; the 503 *_not_configured behaviour is test-covered (TEST-1000).",
  ["docs/BLOCKERS.md:8-16"])
v("FINDING-3000", P1, "ACCEPTED",
  "Confirmed against the repository's own measurements (destination_photos 0 in DATABASE_RESTORE.md and the rebuild baseline). The OSM open-data export excludes photos and descriptions; Wikidata ingestion is off by default. Correctly labelled HIGH CONFIDENCE because the dump was not inspected (TEST-3008 BLOCKED).",
  ["docs/backend/DATABASE_RESTORE.md:18, :50", "docs/backend/venues/catalogue_baseline/rebuild_2026-12-26.json:318-328",
   "backend/app/core/config.py:155-156", "backend/app/domains/discovery/ingestion.py:1-8", "backend/app/domains/discovery/venues/open_data.py:10",
   "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdFacts.kt:48-49"])
v("FINDING-3001", P1, "ACCEPTED",
  "Confirmed: Nearby Favourites needs at least 3 distinct savers or community footprints per destination, and the Android hero comes only from that section. Fix-risk notes for K: (1) the recommended non-community fallback hero switches Android to the destination_id request, which starts paid BestTime lookups (up to 12 credits per hero per local hour; crowds/router.py:470-505) on every first Quiet Nearby open, so load the fallback hero with fetch=cache until a budget is approved; (2) it exposes every Quiet Nearby view to FINDING-3500. Verification is mixed (backend runtime, Android static); K should report it per component.",
  ["backend/app/domains/discovery/router.py:110-122", "backend/app/core/config.py:147", "backend/app/domains/discovery/service.py:447-469",
   "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt:212-216, :407-408"])
v("FINDING-511", SAMPLE, "DUPLICATE", "FINDING-3001 confirms and extends this open question with runtime evidence (TEST-3002 to TEST-3004).",
  ["Compare FINDING-3001"], "K: merge into FINDING-3001 (P1).", dup="FINDING-3001")
v("FINDING-4501", P1, "ACCEPTED",
  "Confirmed: ACCESS_BACKGROUND_LOCATION is in the shared location manifest for every variant, is requested at runtime after venue authorization, and B-36/B-38 are OPEN. Location.kt:7 still says ROVA never requests background location (doc drift). The manifest removal proposal changes no runtime behaviour while venue presence is unapproved.",
  ["android/core/location/src/main/AndroidManifest.xml:11", "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyScreen.kt:195-198",
   "android/core/location/src/main/kotlin/com/rova/core/location/Location.kt:7", "docs/BLOCKERS.md:143, :145"])

# ---------------------------------------------------------- P2/P3 sample --------------------------------------------
v("FINDING-3500", SAMPLE, "RECLASSIFIED",
  "Confirmed, but under-classified. Section 23 lists 'incorrect destination info' as P1, and section 20 asks whether a distant destination can appear nearby. Whenever a hero exists, every alternative's distance is measured from the hero and printed as a bare 'X km' (G: 10/10 and 542/542 alternatives). The recommended P1 fix for FINDING-3001 (a fallback hero) would make this affect every Quiet Nearby view. The fix is Android-only and small.",
  ["android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt:517-520",
   "android/feature/quietnearby/src/main/res/values/strings.xml:31-32",
   "android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt:181",
   "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:96-100", "backend/app/domains/crowds/router.py:452-462"],
  "G: raise severity to P1 and reassess blocksLaunch. J recommends true, because any hero source, including the FINDING-3001 fallback, makes the defect universal. Add FINDING-3001 to dependencies.",
  sev="P1", gate=True)
v("FINDING-4516", SAMPLE, "RECLASSIFIED",
  "Confirmed: logout always ends the session and clearAll deletes pending_mutations without attempting a sync or warning. Silent loss of changes the user made is data loss, not cleanup (P3). It is likely for offline travellers, and FINDING-1019 / FINDING-4514 can trigger it without user action. Not P0, because the loss is limited to unsynced wishlist changes.",
  ["android/core/database/src/main/kotlin/com/rova/core/database/CacheDatabaseCleaner.kt:19-27",
   "android/core/session/src/main/kotlin/com/rova/core/session/DefaultSessionRepository.kt:160-174",
   "android/core/data/src/main/kotlin/com/rova/core/data/cleanup/DataCleanup.kt:42-49"],
  "I: raise severity to P2 and record the user-visible loss in userImpact.", sev="P2", gate=True)
v("FINDING-1512", SAMPLE, "DUPLICATE", "Same defect, same lines as FINDING-1006 (OSM hours stamped hours_verified_at=now()).",
  ["backend/app/domains/discovery/venues/upsert.py:211-212"], "K: merge into FINDING-1006.", dup="FINDING-1006")
v("FINDING-1006", SAMPLE, "ACCEPTED",
  "Confirmed: the OSM importer stamps hours_verified_at=now() whenever hours parse, and opening_hours() serves verified for any non-null stamp. P2 is right: the hours themselves are plausible and only the 'verified' label misleads. The fix adds an enum value, so Android must map the new status to UNKNOWN first (WireEnum already does).",
  ["backend/app/domains/discovery/venues/upsert.py:211-212", "backend/app/domains/discovery/service.py:224-236"])
v("FINDING-2014", SAMPLE, "DUPLICATE", "Same defect and identical line references as FINDING-526.", ["Compare FINDING-526"],
  "K: merge into FINDING-526.", dup="FINDING-526")
v("FINDING-526", SAMPLE, "ACCEPTED", "Confirmed: tip() reads only the in-memory index and cached feed pages, then returns NotFound.",
  ["android/core/data/src/main/kotlin/com/rova/core/data/community/CommunityRepositories.kt:117-125"])
v("FINDING-2012", SAMPLE, "DUPLICATE", "Same defect as FINDING-501.", ["Compare FINDING-501"], "K: merge into FINDING-501.", dup="FINDING-501")
v("FINDING-501", SAMPLE, "ACCEPTED",
  "Confirmed: location permission launchers exist only in setup, the offline viewer and venue detection.",
  ["android/feature/setup/src/main/kotlin/com/rova/feature/setup/SetupPermissionsScreen.kt:87, :104",
   "android/feature/offlinemaps/src/main/kotlin/com/rova/feature/offlinemaps/OfflineViewer.kt:69, :104, :137",
   "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyScreen.kt:202-208"])
v("FINDING-2009", SAMPLE, "DUPLICATE", "Same documentation conflict as FINDING-1025.", ["ROVA_UI/KIRO_LOCAL.md:28-31"],
  "K: merge into FINDING-1025 and list it under UNRESOLVED_DECISIONS.", dup="FINDING-1025")
v("FINDING-1025", SAMPLE, "ACCEPTED",
  "Correct handling: the brief lists Local Experiences, while the approved spec forbids building or stubbing it. Recorded as a P3 product decision, not a missing feature.",
  ["ROVA_UI/KIRO_LOCAL.md:28-31"])
v("FINDING-1517", SAMPLE, "DUPLICATE", "Search-name half of FINDING-1026, with runtime evidence (TEST-1518).", ["Compare FINDING-1026"],
  "K: merge into FINDING-1026 and carry TEST-1518.", dup="FINDING-1026")
v("FINDING-1026", SAMPLE, "ACCEPTED",
  "Search half confirmed: search() matches lower(Destination.name) and lower(Place.name) only. The category-list half was not re-checked by J.",
  ["backend/app/domains/discovery/service.py:481-513"])
v("FINDING-1028", SAMPLE, "DUPLICATE", "The runtime part of FINDING-1508 (TEST-1015 / TEST-1507: saved=true, destination=null).",
  ["Compare FINDING-1508"], "K: merge into FINDING-1508.", dup="FINDING-1508")
v("FINDING-1508", SAMPLE, "ACCEPTED", "Confirmed: deactivation is a status update with no re-pointing of dependent rows.",
  ["backend/app/domains/discovery/venues/upsert.py:374-388"])
v("FINDING-513", SAMPLE, "ACCEPTED",
  "Confirmed: HeroCrowdBadge adds 'Live' only for provider_live and shows only the level for Rova (estimated or predicted) states, with no qualifier. P2 is proportionate, because the detail page and CrowdBadge do qualify and the value is a real estimate. K should list it under crowd trust (section 20: does an estimate appear verified?).",
  ["android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdViews.kt:77-88",
   "android/core/model/src/main/kotlin/com/rova/core/model/Crowd.kt:121-126"])
v("FINDING-514", SAMPLE, "ACCEPTED",
  "Confirmed: displayState treats validUntil=null as never expiring, and expiry is evaluated only when the composable recomposes. MEDIUM CONFIDENCE is honest (no device run).",
  ["android/core/model/src/main/kotlin/com/rova/core/model/Crowd.kt:121-126"])
v("FINDING-1004", SAMPLE, "ACCEPTED",
  "Confirmed: 'comparable' excludes only provider_live, so rova_contributor_sample levels (each relative to its own venue's history) are compared across venues. Not reachable in default live (FINDING-1002), so P2 is right. B's note that it becomes P0-class if that pipeline is enabled is the correct escalation rule.",
  ["backend/app/domains/crowds/quiet.py:87-104 (comparable at :91)"])
v("FINDING-1005", SAMPLE, "ACCEPTED", "Confirmed: evaluate_alerts joins crowd_conditions only, never the BestTime cache.",
  ["backend/app/domains/crowds/engine.py:488-512"])
v("FINDING-1010", SAMPLE, "ACCEPTED",
  "Confirmed and correctly not P0: spending is bounded by the PostgreSQL credit ledger (200 credits per month by default), so the consumption is controlled. The impact is budget exhaustion, which denies service to others. The proposed sign-in requirement for fetch=demand changes signed-out behaviour; B correctly routes it to the product owner.",
  ["backend/app/core/config.py:128-136", "backend/app/domains/crowds/router.py:470-480"])
v("FINDING-1011", SAMPLE, "ACCEPTED",
  "Confirmed at middleware level (TEST-5503): uvicorn 0.58.0 ProxyHeadersMiddleware with trusted_hosts='*' sets client.host to the first, client-supplied X-Forwarded-For entry, and client_ip() keys every per-IP limit on it. B may upgrade the verification to AUTOMATED TEST VERIFIED (middleware only); not required.",
  ["backend/Dockerfile:20", "backend/app/core/ratelimit.py:80-82", "TEST-5503"])
v("FINDING-4506", SAMPLE, "ACCEPTED",
  "Confirmed: JsonFormatter defines REDACT_KEYS but never applies them, logs the full traceback in 'exc', and the engine is created without hide_parameters.",
  ["backend/app/core/middleware.py:18-44", "backend/app/core/db.py:47-52", "backend/app/core/errors.py:109-112"])
v("FINDING-512", SAMPLE, "ACCEPTED",
  "Confirmed: Coil's fetcher uses the @BaseOkHttpClient (no auth interceptor); pending media is served only to its authenticated owner; media_auto_approve defaults to false.",
  ["android/app/src/main/kotlin/com/rova/app/RovaApplication.kt:30-43", "backend/app/domains/media/service.py:109-115",
   "backend/app/core/config.py:189"])
v("FINDING-2502", SAMPLE, "ACCEPTED",
  "Confirmed: api_base_url defaults to http://localhost:8000 and _mode_guards does not check it, while photo URLs are built from it.",
  ["backend/app/core/config.py:27, :223-235", "backend/app/domains/media/service.py:109-115"])
v("FINDING-522", SAMPLE, "ACCEPTED",
  "Confirmed: CachedReads.read always calls the network first and uses the cache only for Offline/5xx/429. This is a gap against the spec's own Android expectations, not a false positive. The perf batches from the brief are not in the snapshot (KNOWN_LIMITATIONS), so they may already fix it.",
  ["android/core/data/src/main/kotlin/com/rova/core/data/cache/CachedReads.kt:33-74"])
v("FINDING-1012", SAMPLE, "ACCEPTED",
  "Confirmed: each kind fetches limit+offset rows ordered by similarity; the distance bonus is applied in Python after the cut, and pages are sliced from separately ranked windows.",
  ["backend/app/domains/discovery/service.py:481-513"])
v("FINDING-2015", SAMPLE, "ACCEPTED", "Confirmed: both icon layers use ic_launcher_placeholder_foreground.",
  ["android/app/src/main/res/mipmap-anydpi/ic_launcher.xml:4-5"])
v("FINDING-4000", SAMPLE, "ACCEPTED",
  "Confirmed: the demand path runs origin and alternative lookups sequentially in the request. The 30 s worst case is a labelled static estimate from the repository's measured BestTime latencies (forecast up to 19.1 s), not an invented figure. The proposed Android change (cache first, demand in background) does not raise provider calls.",
  ["backend/app/domains/crowds/router.py:470-505", "backend/app/domains/crowds/besttime/service.py:1058-1079"])
v("FINDING-4001", SAMPLE, "ACCEPTED", "Default limits confirmed in config; runtime figures are H's (TEST-4002, TEST-4003). The recommendation keeps the ledger and caps.",
  ["backend/app/core/config.py:128-136"])
v("FINDING-4003", SAMPLE, "ACCEPTED", "Confirmed: the README default is 20 and the config default is 40.0.",
  ["docs/backend/besttime/README.md:164", "backend/app/core/config.py:111"])
v("FINDING-524", SAMPLE, "ACCEPTED",
  "Confirmed: fetch=DEMAND on the first load and on every refresh. A correctly leaves the spending question to the server: the per-origin hour marker absorbs repeats within an hour.",
  ["android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt:155, :180, :183-184",
   "backend/app/domains/crowds/router.py:480-483"])
v("FINDING-1024", SAMPLE, "ACCEPTED",
  "Consistent with the approved creator-only referral model. K should link it to FINDING-2002 and FINDING-5500 as the three blocks on the referral journey.",
  ["ROVA_UI/KIRO_LOCAL.md:24, :50"])
v("FINDING-2003", SAMPLE, "ACCEPTED", "Confirmed: the card navigates to CreatorProgramRoute; this matches the open A-INV-22 audience question.",
  ["android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreFeatureEntry.kt:37", "docs/BLOCKERS.md:118"])
v("FINDING-536", SAMPLE, "ACCEPTED",
  "Confirmed (limit=DISCOVERY_MAX=50 to show one item). Correctly handled under section 31.1: an ordinary performance effect of Hidden Gems code on Explore, with tags.hiddenGems=true, launchScope LAUNCH and no blocker.",
  ["android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt:149-162",
   "android/core/data/src/main/kotlin/com/rova/core/data/discovery/DiscoveryRepositories.kt:199"])
v("FINDING-3501", SAMPLE, "ACCEPTED", "Confirmed: quiet.rank has no name/proximity de-duplication; runtime evidence is G's (TEST-3502, TEST-3512).",
  ["backend/app/domains/crowds/quiet.py:80-110"])
v("FINDING-3502", SAMPLE, "ACCEPTED", "Confirmed: _resolve_origin reduces place_id to the place's point.",
  ["backend/app/domains/discovery/router.py:57-66"])
v("FINDING-1509", SAMPLE, "ACCEPTED",
  "The delete_account docstring lists only purchases, billing events and the audit event as retained, while C observed support rows and idempotency bodies surviving (TEST-1510). Accepted on C's runtime evidence; J did not re-run it.",
  ["backend/app/domains/users/service.py:209-216"])
v("FINDING-1009", SAMPLE, "ACCEPTED",
  "Confirmed: the export keys are exactly the 12 listed; there is no reward_orders, media, votes, reactions or flags key.",
  ["backend/app/domains/users/service.py:136-206"])
v("FINDING-4500", SAMPLE, "ACCEPTED", "Confirmed: acceptVenueDisclosure sends the server's version after showing bundled text.",
  ["android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt:115-130"])
v("FINDING-525", SAMPLE, "ACCEPTED", "Confirmed: showDemoRibbon is defined and has no collector anywhere in main source.",
  ["android/app/src/main/kotlin/com/rova/app/ui/AppShellViewModel.kt:65-67"])
v("FINDING-1016", SAMPLE, "ACCEPTED", "Confirmed: store_upload always writes through local_path().",
  ["backend/app/domains/media/service.py:62-90", "backend/app/core/storage.py:76-81"])

# ----------------------------------------------------------- missed -------------------------------------------------
MISSED = json.loads((TMP / "review" / "missed_findings.json").read_text())["findings"]
GATE_MISSED = {"FINDING-5500": "B"}

records = []
for i, r in V.items():
    agent, x, src = orig[i]
    records.append({
        "id": i, "owningAgent": agent, "sourceFile": src, "title": x["title"],
        "originalSeverity": x["severity"], "originalConfidence": x["confidence"],
        "originalVerificationStatus": x["verificationStatus"], "selection": r["selection"],
        "verdict": r["verdict"], "reasons": r["reasons"], "evidence": r["evidence"],
        "requiredCorrection": r["required"], "duplicateOf": r["duplicateOf"],
        "revisedSeverity": r["revisedSeverity"], "routedToPhase5": r["gate"], "round": 0,
    })

p1_ids = sorted(i for i, (_, x, _) in orig.items() if x["severity"] in ("P0", "P1"))
missing_p1 = [i for i in p1_ids if i not in V]
assert not missing_p1, missing_p1

out = {
    "agent": "J", "phase": 4, "round": 0, "snapshotSha": SHA,
    "method": "Every P0/P1 verified against source at the audited commit; runtime P1s re-run by J (TEST-5500 to TEST-5502). "
              "P2/P3 chosen by risk (crowd trust, privacy/security, cross-agent duplicates and severity conflicts, "
              "possible false positives, paid-provider cost, Hidden Gems handling, seeding prerequisites); see INDEPENDENT_REVIEW.md section 3.",
    "counts": {},
    "records": records,
    "missedFindings": MISSED,
}
from collections import Counter
out["counts"] = {
    "findingsInAudit": len(orig),
    "P0inAudit": sum(1 for _, x, _ in orig.values() if x["severity"] == "P0"),
    "P1inAudit": len(p1_ids),
    "P1reviewed": sum(1 for r in records if r["originalSeverity"] == "P1"),
    "P2P3inAudit": sum(1 for _, x, _ in orig.values() if x["severity"] in ("P2", "P3")),
    "P2P3sampled": sum(1 for r in records if r["originalSeverity"] in ("P2", "P3")),
    "verdictsAll": dict(Counter(r["verdict"] for r in records)),
    "verdictsP1": dict(Counter(r["verdict"] for r in records if r["originalSeverity"] == "P1")),
    "verdictsP2P3": dict(Counter(r["verdict"] for r in records if r["originalSeverity"] in ("P2", "P3"))),
    "missedFindings": len(MISSED),
    "routedToPhase5": sum(1 for r in records if r["routedToPhase5"]) + len(GATE_MISSED),
}
(AUD / "12-review").mkdir(parents=True, exist_ok=True)
(AUD / "12-review/DISPUTED_FINDINGS.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")

gate = [{"id": r["id"], "owner": r["owningAgent"], "verdict": r["verdict"], "required": r["requiredCorrection"]}
        for r in records if r["routedToPhase5"]]
for m in MISSED:
    if m["id"] in GATE_MISSED:
        gate.append({"id": m["id"], "owner": GATE_MISSED[m["id"]], "verdict": "MISSED",
                     "required": m["reviewRouting"]})
(TMP / "review/review-gate.json").write_text(json.dumps({
    "verdict": "CHANGES_REQUESTED" if gate else "APPROVED",
    "findings": gate,
    "reviewDoc": str(AUD / "12-review/INDEPENDENT_REVIEW.md"),
}, indent=1, ensure_ascii=False) + "\n")
(TMP / "review/correction_rounds.json").write_text(json.dumps({"round": 0}) + "\n")
print(json.dumps(out["counts"], indent=1))
print("gate:", [(g["id"], g["owner"], g["verdict"]) for g in gate])
