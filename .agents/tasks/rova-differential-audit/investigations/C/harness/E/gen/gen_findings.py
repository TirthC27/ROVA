"""Investigation C: writes finding_evidence.json and new_findings_candidates.json (audit artefact).

Every classification below was decided from this investigation's own runs (paths under investigations/C/E/) and from
source read at the stated refs. Baseline A = Android main 63bcb0e + backend main (0.11.0). Baseline B = Android main
63bcb0e + backend PR #15 68cbe70 (0.14.0). `proposed_classification` and `resolution_location` are Baseline A (the
current application); `baseline_B` carries the Baseline B classification.
"""

from __future__ import annotations

import json
from pathlib import Path

C = Path("/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/investigations/C")
H = "investigations/C/harness"
RUN = f"bash {H}/audit_run.sh"


def cap(L):
    return f"{RUN} {L} -- pytest -p no:cacheprovider -q -s tests/test_agente_capture.py tests/test_agente_pages.py"


def rep(L):
    return f"{RUN} {L} -- pytest -p no:cacheprovider -q -s tests/test_agente_replay.py"


def prb(L):
    return f"{RUN} {L} -- pytest -p no:cacheprovider -q -s tests/test_c_drift_probes.py"


def wir(L):
    return f"{RUN} {L} -- pytest -p no:cacheprovider -q -s tests/test_c_wire_capture.py"


KOT = f"bash {H}/E/run_kotlin.sh"
REC = f"python3 {H}/E/gen/recount.py"
IDENT = "git diff --quiet 21b66d1 63bcb0e -- backend contracts deploy validation  (exit 0: byte-identical)"
MAIN = "63bcb0e"
P15 = "68cbe70"
P11 = "0159176"


def ev(ref, path, lines, command, result):
    return {"ref": ref, "path": path, "lines": lines, "command": command, "result": result}


IDENT_EV = ev(MAIN, "backend/, contracts/", "n/a", IDENT,
              "exit 0: backend, contracts, deploy and validation on main are byte-identical to the baseline snapshot 21b66d1")


def F(fid, a_cls, a_loc, b_cls, b_loc, evidence, notes, b_notes="", stash_note="", differs=False):
    return {
        "finding_id": fid,
        "proposed_classification": a_cls,
        "resolution_location": a_loc,
        "evidence": evidence,
        "stash_dependent": False,
        "notes": notes,
        "baseline_A": {"classification": a_cls, "resolution_location": a_loc},
        "baseline_B": {"classification": b_cls, "resolution_location": b_loc, "notes": b_notes},
        "b9abaf9_backend": {"conclusion_would_differ": differs,
                            "check": stash_note or "not evaluated at runtime; b9abaf9's backend is historical only (addendum 1)"},
    }


findings = [
    # ------------------------------------------------------------------ 05-contracts
    F("FINDING-2500", "STILL VALID", "none", "REQUIRES COMBINED IMPLEMENTATION", "PR #14 (backend part only)",
      [ev(MAIN, "E/kotlin_out/decode_results_main.json", "GET /api/v1/quiet-nearby", KOT,
          "3 quiet-nearby responses decoded and mapped; 5 alternatives, 1 with primary_photo_url, 0 with a credited photo after mapping"),
       ev(MAIN, "android/core/network/src/main/kotlin/com/rova/core/network/dto/CrowdDtos.kt", "137-149", "read",
          "QuietAlternativeDto carries primary_photo_url only (no primary_photo)"),
       ev(MAIN, "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", "304-312, 357-368",
          "read", "withPhotos still looks up a credited photo per alternative: cachedPhoto, else a destination detail read (MAX_PHOTO_LOOKUPS = 3, line 477)"),
       ev(P15, "E/pr15/backend_captures.json", "GET /api/v1/quiet-nearby", cap("pr15"),
          "5 of 5 alternatives carry the 0.13.0 primary_photo key; 1 is a Photo with author and CC BY-SA attribution"),
       ev(P15, "E/kotlin_out/decode_results_pr15.json", "GET /api/v1/quiet-nearby", KOT,
          "same 63bcb0e DTOs: decoded and mapped, 0 alternatives with a credited photo (primary_photo ignored)")],
      "Backend main is byte-identical to 21b66d1 and still sends a bare primary_photo_url. The 63bcb0e app mitigates the fan-out "
      "(cache-first photo, per-place lookup shared across pages) but still needs a detail read for an uncached alternative.",
      "#14 adds QuietAlternative.primary_photo (Photo with attribution). The 63bcb0e DTO has no such field, so Android still "
      "hides the photo or fetches the detail. Needs an Android DTO and mapper change.",
      "b9abaf9 crowds/schemas.py:106 has primary_photo_url only (static)"),
    F("FINDING-2501", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/request_replay.json", "setLocationAuthorization 'app setup/privacy flow version'", rep("main"),
          "Android-encoded {granted:true, disclosure_version:'pending-b13'} -> 422 disclosure_version_outdated"),
       ev(MAIN, "android/feature/setup/src/main/kotlin/com/rova/feature/setup/SetupPermissionsViewModel.kt", "29, 91-98", "grep -rn setCrowdContribution android/feature",
          "PENDING_POLICY_VERSION = 'pending-b13'; setCrowdContribution still has no caller"),
       ev(P15, "E/pr15/request_replay.json", "setLocationAuthorization", rep("pr15"), "422 disclosure_version_outdated")],
      "Unchanged on main; the path is still uncalled.", "Same on #15.", "not evaluated"),
    F("FINDING-2502", "STILL VALID", "none", "STILL VALID", "none",
      [IDENT_EV,
       ev(MAIN, "backend/app/core/config.py", "27", "grep -n api_base_url backend/app/core/config.py",
          "api_base_url: str = 'http://localhost:8000'; no other reference in config.py (no live-mode validation)"),
       ev(P15, "backend/app/core/config.py", "27", "grep -n api_base_url (diffaudit-c-pr15)", "same default, no validation"),
       ev(MAIN, "E/main/backend_captures.json", "MediaOut.url, Footprint.photo_url", cap("main"),
          "photo URLs are absolute and built from the configured base (http://test/... in the test configuration)")],
      "Production configuration is not visible; the default and the missing validation are unchanged.", "Unchanged on #11-#15.",
      "b9abaf9 config.py:26 has the same default (static)"),
    F("FINDING-2503", "STILL VALID", "none", "STILL VALID", "none",
      [IDENT_EV,
       ev(MAIN, "E/main/openapi_generated.json", "components.schemas.CrowdCondition.description", cap("main"),
          "98-character description; no statement of the valid_until/status invariants"),
       ev(P15, "E/recount/contract_chain_diff.json", "schemaChanges", REC,
          "0.11.0 -> 0.14.0 changes LocationAuthorization, PresenceEventIn, PresenceEventResult, QuietAlternative only; CrowdCondition unchanged"),
       ev(MAIN, "android/core/model/src/main/kotlin/com/rova/core/model/Crowd.kt", "81-82, 131-147", "read",
          "new currentLevelAt() treats a null valid_until as not current, but displayState() still treats it as current")],
      "Contract documentation gap unchanged; the Android half is discussed under FINDING-514.", "Unchanged on #15."),
    F("FINDING-2504", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt", "107-131",
          "git diff --stat 21b66d1 63bcb0e -- .../call/SafeApiCall.kt (no output: unchanged)", "errorFrom maps every 404 to NotFound and every non-sign-in 401 to SessionExpired"),
       ev(MAIN, "E/kotlin_out/decode_results_main.json", "POST /api/v1/creators/referrals (404)", KOT,
          "404 invalid_referral_code -> NotFound (code dropped); 415 unsupported_media_type -> Server(415, code kept)"),
       ev(P15, "E/kotlin_out/decode_results_pr15.json", "POST /api/v1/creators/referrals (404)", KOT, "same mapping")],
      "account_suspended was not captured; its mapping follows the unchanged 401 rule (static).",
      "PR stack adds 503 database_unavailable / service_busy; Android maps them to Server(503) with the code kept (static, errorFrom)."),
    F("FINDING-2505", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "docs/android/CONTRACT_COORDINATION.md", "9-11", "git diff --stat 21b66d1 63bcb0e -- docs/android/CONTRACT_COORDINATION.md docs/android/API_CONSUMPTION.md (no output)",
          "still states 0.7.0 / 1bbf1742...; API_CONSUMPTION.md:5 and :52 still state 0.7.0 / 5746842f... and 75 operations"),
       ev(MAIN, "android/contract/CONTRACT_PIN", "4-6", "read", "pin 0.11.0, sha256 1c0c4f33...a668aa"),
       ev(P15, "docs/android/CONTRACT_COORDINATION.md", "10", "git show 68cbe70:docs/android/CONTRACT_COORDINATION.md",
          "0.7.0 on #11 and #15 and in the merge-tree result main+#15")],
      "Documentation drift only.", "Unchanged."),
    F("FINDING-2506", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "android/core/network/src/main/kotlin/com/rova/core/network/mapper/EnvironmentMediaMappers.kt", "31",
          "grep -rn 'contractVersion|contract_version' android --include=*.kt (non-test)",
          "3 hits: DTO, mapper and model field; no comparison; X-ROVA-Mode not read in :core:network main sources"),
       ev(P15, "E/pr15/pages_and_contract.json", "contract", cap("pr15"), "the #15 backend serves 0.14.0 to an app pinned to 0.11.0; nothing detects it")],
      "Unchanged.", "More relevant under B: the server is three minor versions ahead (0.14.0) of the app pin and the app cannot tell."),
    F("FINDING-2507", "STILL VALID", "none", "ALREADY RESOLVED", "PR #11",
      [ev(MAIN, "E/main/openapi_generated.json", "paths.*.security", cap("main"), "0 operations declare the anonymous alternative {}"),
       ev(P11, "E/pr11/openapi_generated.json", "paths.*.security", cap("pr11"),
          "10 operations declare [{BearerAuth: []}, {}] (commit eade6e5 'declare optional sign-in on the 10 optional-auth operations'); same on #13, #14, #15"),
       ev(P15, "E/pr15/pages_and_contract.json", "contract.differences", cap("pr15"), "generated schema equals contracts/openapi.yaml 0.14.0 (0 differences)")],
      "Documentation only; runtime behaviour (OptionalUser) unchanged.", "Resolved in the contract from 0.12.0 on."),
    # ------------------------------------------------------------------ contract-layer findings in MASTER_FINDINGS
    F("FINDING-503", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintViewModels.kt", "59, 455",
          "grep -rn 'pending-b13|PENDING_POLICY_VERSION' android --include=*.kt", "constant 'pending-b13' still used by footprints, PostTipViewModel.kt:120/213, PrivacyViewModel.kt:145/231, SetupPermissionsViewModel.kt:29/96"),
       ev(MAIN, "E/main/request_replay.json", "setConsent", rep("main"), "Android-encoded {granted:true, policy_version:'pending-b13'} -> 200 (accepted)"),
       ev(P15, "E/pr15/request_replay.json", "setConsent", rep("pr15"), "200 (accepted)")],
      "Owner decision (published consent text and versions, BLOCKERS B-13) still open.", "Same on #15."),
    F("FINDING-508", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/recount/android_descriptors_21b66d1_vs_63bcb0e.json", "classes", REC,
          "compiled Android descriptors identical to 21b66d1 (CommunityFootprint has no author or profile fields)"),
       ev(P15, "E/recount/contract_chain_diff.json", "0.11.0(main)->0.14.0(pr15)", REC,
          "operations added: 3 internal admin routes only; no profile, post, comment or follow operation or schema")],
      "Contract-level check only. Whether the new Android screens present community content differently is for Investigation F.",
      "No backend or contract support added on the PR stack."),
    F("FINDING-512", "ALREADY RESOLVED", "main", "ALREADY RESOLVED", "main",
      [ev(MAIN, "android/app/src/main/kotlin/com/rova/app/RovaApplication.kt", "35-44", "git diff 21b66d1 63bcb0e -- .../RovaApplication.kt",
          "Coil now registers OwnerMediaFetcherFactory and OwnerMediaKeyer (added by 0bd07ed, UI refresh)"),
       ev(MAIN, "android/core/ui/src/main/kotlin/com/rova/core/ui/ContributionMedia.kt", "219-256", "read",
          "FootprintPhotoModel routes /api/v1/media/{id} URLs of a signed-in user through MediaService.getPhoto (bearer token, API host only, memory cache per account, no disk cache); used by ContributionCards.kt:141, FootprintPostcard.kt:100/140, FootprintScreens.kt:625"),
       ev(MAIN, "E/main/request_replay.json", "getPhoto", rep("main"), "authenticated GET /api/v1/media/{id} of the owner's pending upload -> 200"),
       ev(P15, "E/pr15/request_replay.json", "getPhoto", rep("pr15"), "200")],
      "Statically verified plus the backend half of the request; Coil rendering on a device was not run (no Android SDK).",
      "Backend media routes accept the same authenticated request on #15."),
    F("FINDING-523", "STILL VALID", "none", "REQUIRES COMBINED IMPLEMENTATION", "PR #14 (backend part only)",
      [ev(MAIN, "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", "304-333, 357-368, 477", "read",
          "every carousel page is still prefetched (first.carousel().drop(1) -> quietNearby per page) and an uncached alternative still costs one detail read (at most 3 in flight); lookups are now shared per place and cachedPhoto avoids repeat reads"),
       ev(P15, "E/recount/field_records_pr15.json", "QuietAlternative.primary_photo", REC, "BACKEND_ONLY_FIELD: ignored by the 63bcb0e DTOs")],
      "Worst case on a cold cache is unchanged (count derived from code, not measured). Investigations A/E own the request-count measurement.",
      "The detail fan-out disappears only once Android maps primary_photo."),
    F("FINDING-526", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/openapi_generated.json", "paths", cap("main"), "no GET /local-awareness/{id} and no GET /footprints/community/{id} (only /footprints/community/summary)"),
       ev(P15, "E/pr15/openapi_generated.json", "paths", cap("pr15"), "none on 0.14.0 either")],
      "Android community repositories unchanged since 21b66d1 (not in the 21b66d1..63bcb0e diff).", "No route added on the stack."),
    F("FINDING-528", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "android/feature/search/src/main/kotlin/com/rova/feature/search/SearchViewModel.kt", "105, 154", "grep -n MAX_QUERY", "MAX_QUERY = 100"),
       ev(MAIN, "E/main/drift_probes.json", "P-528", prb("main"), "q of 80 chars -> 200; 81 chars -> 422 validation_failed (q string_too_long)"),
       ev(P15, "E/pr15/drift_probes.json", "P-528", prb("pr15"), "same: 80 -> 200, 81 -> 422")],
      "Unchanged.", "Unchanged."),
    F("FINDING-1019", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/drift_probes.json", "P-1019", prb("main"),
          "same refresh token twice: 200, then 401 refresh_token_reused; the first successor access token then gets 401 session_revoked"),
       ev(P15, "E/pr15/drift_probes.json", "P-1019", prb("pr15"), "identical results; backend/app/domains/auth/service.py unchanged on #11-#15")],
      "Documented single-use rotation; no grace window on any ref.", "Unchanged."),
    F("FINDING-1020", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/openapi_generated.json", "responses", cap("main"),
          "6 operations declare HTTPValidationError (auth/demo, auth/google, auth/refresh, creators/rewards/orders, 2 admin reward routes); GET /wishlist, /search, /notifications declare no 400"),
       ev(P15, "E/pr15/openapi_generated.json", "responses", cap("pr15"), "same 6 operations; still no 400 declared"),
       ev(P15, "E/pr15/drift_probes.json", "P-1013", prb("pr15"), "the #11+ backend now answers 400 invalid_cursor on 5 list routes, which the contract does not declare")],
      "Unchanged.", "Still valid; the undeclared 400 invalid_cursor is now returned on more routes."),
    F("FINDING-1021", "STILL VALID", "none", "STILL VALID", "none",
      [IDENT_EV,
       ev(MAIN, "backend/app/domains/engagement/schemas.py", "38, 47", "read", "FootprintCreate.review max_length=100; FootprintUpdate.review max_length=200"),
       ev(P15, "backend/app/domains/engagement/schemas.py", "38, 47", "git diff --quiet 63bcb0e 68cbe70 -- backend/app/domains/engagement/schemas.py (exit 0)", "unchanged")],
      "Unchanged.", "Unchanged."),
    F("FINDING-1023", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "backend/app/domains/discovery/local_awareness.py", "147-148, 179", "read", "five-entry free cap before filtering; no truncation flag"),
       ev(MAIN, "E/main/openapi_generated.json", "components.schemas.LocalAwarenessFeed", cap("main"), "properties: categories, coverage, freshness, items, next_cursor"),
       ev(P15, "E/pr15/openapi_generated.json", "components.schemas.LocalAwarenessFeed", cap("pr15"),
          "same properties; local_awareness.py differs from main only by the OPTIONAL_AUTH_OPENAPI declaration")],
      "Unchanged.", "Unchanged."),
    F("FINDING-1029", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/backend_captures.json", "GET /api/v1/destinations/{destination_id}", cap("main"),
          "distance_m null on detail; related[].distance_m 1278.7 (measured from the viewed destination)"),
       ev(P15, "E/pr15/backend_captures.json", "GET /api/v1/destinations/{destination_id}", cap("pr15"), "same; the operation still takes only destination_id")],
      "Unchanged.", "Unchanged."),
    F("FINDING-3500", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/backend_captures.json", "GET /api/v1/quiet-nearby (destination_id only)", cap("main"),
          "5 of 5 alternatives: distance_m == distance_from_origin_m (lat/lon request: 0 of 5)"),
       ev(MAIN, "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt", "96-99", "read", "with a hero the app sends destination_id and no lat/lon"),
       ev(MAIN, "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt", "452-455, 578", "read",
          "NearbyTile shows (distanceMeters ?: distanceFromReferenceMeters) as 'X km' (qn_distance_km); qn_distance_from ('X km from <place>') has no caller"),
       ev(P15, "E/pr15/backend_captures.json", "GET /api/v1/quiet-nearby", cap("pr15"), "5 of 5 alternatives: distance_m == distance_from_origin_m")],
      "The UI refresh rewrote the Quiet Nearby cards but kept the misleading distance.", "quiet.py changed on #14/#15; the distance semantics did not."),
    F("FINDING-3502", "STILL VALID", "none", "STILL VALID", "none",
      [IDENT_EV,
       ev(MAIN, "backend/app/domains/discovery/router.py", "57-66", "read", "_resolve_origin uses service.place_center (point plus radius)"),
       ev(P15, "backend/app/domains/discovery/router.py", "67-69", "git diff 63bcb0e 68cbe70 -- backend/app/domains/discovery | grep -i covers (no hit)",
          "same place_center origin; no boundary filter added")],
      "Static on both refs; the baseline runtime case (TEST-3510) was not re-run.", "Static."),
    F("FINDING-4500", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt", "115-130", "read",
          "acceptVenueDisclosure sends the server's required version"),
       ev(MAIN, "android/feature/settings/src/main/res/values/strings.xml", "101", "git diff 21b66d1 63bcb0e -- .../settings/.../strings.xml",
          "privacy_venue_disclosure text unchanged (bundled); only legal-link strings were added"),
       ev(P15, "E/recount/contract_chain_diff.json", "LocationAuthorization", REC, "0.12.0 adds consent_generation only; still no text or text hash")],
      "Unchanged.", "Unchanged."),
    # ------------------------------------------------------------------ runtime contract failures
    F("FINDING-1000", "STILL VALID", "none", "ALREADY RESOLVED", "PR #11",
      [ev(MAIN, "E/main/pages_and_contract.json", "pages", cap("main"),
          "page 2 with the unchanged next_cursor: wishlist 500, my footprints 500, notifications 500 (PostgreSQL: operator does not exist: timestamp with time zone > character varying)"),
       ev(MAIN, "backend/app/domains/engagement/router.py", "85-91, 292-297", "read", "the raw cursor string c['t'] is compared with timestamptz columns; notifications/router.py:80-85 and creators/router.py:305-311 the same"),
       ev(P11, "E/pr11/pages_and_contract.json", "pages", cap("pr11"), "page 2 = 200 on all 7 paged lists; same on #13, #14, #15"),
       ev(P11, "backend/app/core/schemas.py", "98-140", "git diff 63bcb0e 0159176 -- backend/app/core/schemas.py",
          "cursor_time/cursor_uuid/cursor_int helpers; creators/router.py:316 uses cursor_time (referrals: static only)")],
      "Runtime re-verified for 3 of the 4 lists; creator referrals by code reading (replay user is not a creator).",
      "Fixed by #11 (runtime for wishlist, my footprints, notifications; static for referrals)."),
    F("FINDING-1001", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/drift_probes.json", "P-1001", prb("main"),
          "footprint created, destination set inactive (admin PATCH 200): GET /footprints 200 -> 500 internal_error; GET /wishlist stays 200"),
       ev(MAIN, "backend/app/domains/engagement/router.py", "62-66, 182", "read", "_summaries returns active destinations only; sums[r.destination_id] raises KeyError"),
       ev(P15, "E/pr15/drift_probes.json", "P-1001", prb("pr15"), "same: 500 after deactivation (also on #11, #13, #14)")],
      "Unchanged.", "Not fixed on any PR.", "b9abaf9 engagement/router.py:182 has the same sums[r.destination_id] lookup (static)"),
    F("FINDING-1012", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/drift_probes.json", "P-1012", prb("main"),
          "5 datasets of 5 matches, limit 2: 3 of 5 trials returned duplicates or missed a match; nearest not first in 1 of 5"),
       ev(P15, "E/pr15/drift_probes.json", "P-1012", prb("pr15"),
          "4 of 5 trials with duplicates or a missing match; nearest first in 5 of 5 (KNN/GIN plan of #15)")],
      "Result varies with UUID tie order, so 5 fresh datasets were used per ref.", "Still valid on #15 (ordering improved, pagination still repeats rows)."),
    F("FINDING-1013", "STILL VALID", "none", "PARTIALLY RESOLVED", "PR #11",
      [ev(MAIN, "E/main/drift_probes.json", "P-1013", prb("main"),
          "base64 JSON cursor with wrong keys: /search, /footprints/community, /wishlist, /notifications 500 without X-ROVA-Mode and X-Request-Id; /destinations 400 invalid_cursor; negative search offset 200"),
       ev(P15, "E/pr15/drift_probes.json", "P-1013", prb("pr15"), "all 5 routes and the negative offset -> 400 invalid_cursor with both headers"),
       ev(P15, "E/pr15/drift_probes.json", "P-1001, P-1014", prb("pr15"), "the 500 responses on #15 still carry neither X-ROVA-Mode nor X-Request-Id")],
      "Unchanged.", "Cursor validation fixed by #11; the missing headers on 500 responses remain."),
    F("FINDING-1014", "STILL VALID", "none", "STILL VALID", "none",
      [ev(MAIN, "E/main/drift_probes.json", "P-1014", prb("main"),
          "POST /local-awareness with unknown destination_id 500; admin PATCH {is_hidden_gem:null} 500; grant for unknown user_id 500"),
       ev(P15, "E/pr15/drift_probes.json", "P-1014", prb("pr15"), "same three 500s (also on #11, #13, #14)")],
      "Unchanged.", "Not fixed on any PR."),
    F("FINDING-514", "PARTIALLY RESOLVED", "main", "PARTIALLY RESOLVED", "main",
      [ev(MAIN, "android/core/model/src/main/kotlin/com/rova/core/model/Crowd.kt", "75-82", "git diff 21b66d1 63bcb0e -- .../Crowd.kt",
          "new currentLevelAt(now): a null valid_until is never current; used by DestinationViewModel.kt:53, MapDiscoveryScreen.kt:93, CrowdViews.kt:61/134"),
       ev(MAIN, "android/core/model/src/main/kotlin/com/rova/core/model/Crowd.kt", "131-147", "read",
          "displayState() still treats a usable level with null valid_until as current; it is used by DestinationScreen.kt:258/356/383, MapDiscoveryScreen.kt:344, CrowdFacts.kt:34, QuietNearbyViewModel.kt:84/555, WishlistScreen.kt:271"),
       ev(MAIN, "E/kotlin_out/decode_results_main.json", "crowd displayState", KOT, "every captured usable condition carries valid_until (backend invariant)")],
      "Scope of C: the null-valid_until half only. The expiry-on-resume half (no timer after backgrounding) belongs to Investigation A and was not assessed here.",
      "Android-only; the backend on #15 still sends valid_until with every usable condition (decode_results_pr15.json)."),
]

for f in findings:
    if f["finding_id"] in ("FINDING-2501", "FINDING-503", "FINDING-4500"):
        f["notes"] += " Depends on owner decisions (consent and disclosure texts and versions)."

# ------------------------------------------------------------------ new candidates (29-field schema of TASK_SPEC.md section 10)
new = [
    {
        "id": "NEW-C-001",
        "title": "With a 0.12.0+ backend (#11-#15), presence events the 63bcb0e app sends after a location withdrawal and re-grant are answered 'stale' and silently dropped",
        "affectedFeature": ["FEAT-2007"],
        "affectedJourney": ["Venue presence contribution after the user withdraws and re-grants location authorization (no baseline journey ID covers it)"],
        "layer": ["contract", "android-data", "backend-service"],
        "severity": "P2",
        "confidence": "CONFIRMED",
        "verificationStatus": "RUNTIME VERIFIED",
        "paths": ["android/core/data/src/main/kotlin/com/rova/core/data/presence/PresenceEngine.kt",
                  "android/core/network/src/main/kotlin/com/rova/core/network/dto/PresenceDtos.kt",
                  "backend/app/domains/crowds/presence.py", "backend/app/domains/users/location.py", "contracts/openapi.yaml"],
        "lineNumbers": [{"path": "android/core/data/src/main/kotlin/com/rova/core/data/presence/PresenceEngine.kt", "start": 685, "end": 695, "ref": "63bcb0e"},
                        {"path": "android/core/data/src/main/kotlin/com/rova/core/data/presence/PresenceEngine.kt", "start": 735, "end": 742, "ref": "63bcb0e"},
                        {"path": "backend/app/domains/crowds/presence.py", "start": 82, "end": 86, "ref": "0159176"},
                        {"path": "backend/app/domains/users/location.py", "start": 246, "end": 252, "ref": "0159176"}],
        "symbol": ["QueuedEvent.toDto", "PresenceEventInDto", "record_presence (obsolete check)", "set_authorization (generation + 1 on withdrawal)"],
        "expectedBehaviour": "A presence event observed under the account's current authorization counts, whatever the account's withdrawal history.",
        "observedBehaviour": "P-CG probe, same requests on every ref: an account that never withdrew -> 'accepted' on main and #11-#15. An account that withdrew and granted again (consent_generation 2 on #11+) -> event without consent_generation, exactly as PresenceEngine.toDto builds it: 'accepted' on main, 'stale' on #11, #13, #14, #15. The same event with consent_generation=2 -> 'accepted' on #11+, but 422 extra_forbidden on main. The 63bcb0e app removes every 2xx result from its queue (PresenceEngine.kt:686-695) and has no consent_generation field, so these events are lost without any signal.",
        "rootCause": "0.12.0 treats an omitted consent_generation as 1 (presence.py:84). Android support (c1483b4) exists only on the PR #11 branch, not on main.",
        "userImpact": "None visible; the user believes they contribute.",
        "technicalImpact": "Crowd contribution from every re-granting account stops on a 0.12.0+ backend until the app sends consent_generation.",
        "dataIntegrityImpact": "Under-counting of venue presence; no wrong data is written (the server discards, which is privacy-safe).",
        "performanceImpact": "None.",
        "infraCostImpact": "None.",
        "dependencies": ["PR #11 backend (DEF-04)", "Android commit c1483b4 (PR #11 branch)", "NEW-C-002"],
        "recommendedResolution": "Ship the Android consent_generation support (c1483b4: DTO fields, queue stamping, drop on a newer generation) together with, or before, any backend at 0.12.0+. The merge-tree result main+#11 already contains it textually; build and run the Android unit tests on that combination.",
        "alternativeResolution": "Backend: treat an omitted consent_generation as the current generation for a deprecation window, then require it. This weakens the withdrawal guarantee for events queued before the withdrawal.",
        "recommendedOwner": "android + backend (merge sequencing)",
        "regressionTests": ["Contract test: withdraw, re-grant, event without the field -> stale (0.12.0 rule), event with the current generation -> accepted",
                            "Android unit test: the queued event carries the generation it was observed under"],
        "acceptanceCriteria": ["On the integrated build, a re-granting account's events are 'accepted'", "Events made before a withdrawal are 'stale'"],
        "complexity": "S",
        "blocksSeeding": False,
        "blocksIntegration": True,
        "blocksLaunch": False,
        "baseline": "B only (main backend 0.11.0 accepts the events)",
        "evidence": ["E/main/drift_probes.json P-CG", "E/pr11/drift_probes.json P-CG", "E/pr13/drift_probes.json P-CG",
                     "E/pr14/drift_probes.json P-CG", "E/pr15/drift_probes.json P-CG"],
        "stash_dependent": False,
    },
    {
        "id": "NEW-C-002",
        "title": "PRs #14 and #15 carry contracts 0.13.0/0.14.0 but keep CONTRACT_PIN at 0.12.0 and no QuietAlternative.primary_photo DTO, so merging them makes the Android contract gate fail",
        "affectedFeature": ["FEAT-006"],
        "affectedJourney": [],
        "layer": ["contract", "android-network", "test"],
        "severity": "P2",
        "confidence": "CONFIRMED",
        "verificationStatus": "AUTOMATED TEST VERIFIED",
        "paths": ["android/contract/CONTRACT_PIN", "contracts/openapi.yaml", "contracts/openapi.sha256",
                  "android/core/network/src/test/kotlin/com/rova/core/network/contract/ContractConformanceTest.kt",
                  "android/core/network/build.gradle.kts", "android/core/network/src/main/kotlin/com/rova/core/network/dto/CrowdDtos.kt"],
        "lineNumbers": [{"path": "android/contract/CONTRACT_PIN", "start": 4, "end": 6, "ref": "a3d7320 and 68cbe70"},
                        {"path": "android/core/network/build.gradle.kts", "start": 35, "end": 46, "ref": "63bcb0e"},
                        {"path": "android/core/network/src/test/kotlin/com/rova/core/network/contract/ContractConformanceTest.kt", "start": 31, "end": 36, "ref": "63bcb0e"}],
        "symbol": ["CONTRACT_PIN", "verifyContractPin", "ContractConformanceTest.pinnedContractIsCanonical060", "ContractConformanceTest.requestAndResponseDtosMatchTheirSchemas", "QuietAlternativeDto"],
        "expectedBehaviour": "After each step of the backend merge sequence the Android contract gate (verifyContractPin + ContractConformanceTest) passes, or the step brings the matching Android pin and DTO change.",
        "observedBehaviour": "`git merge-tree --write-tree` of main with #11, #13, #14 and #15 reports no textual conflicts. On the merged trees: pin 0.12.0 (4a1a37e3...) vs contract 0.12.0 for #11/#13 (match; repo contract tests 59/59 pass in the JVM harness); pin 0.12.0 vs contract 0.13.0 (a12f1bb1...) for #14 and 0.14.0 (a7aabd87...) for #15. The JVM harness run on the main+#14 and main+#15 trees fails 2 repository tests: pinnedContractIsCanonical060 (expected 0.12.0, was 0.13.0/0.14.0) and requestAndResponseDtosMatchTheirSchemas ('QuietAlternative.primary_photo: schema property missing from DTO'). verifyContractPin, a dependency of every :core:network test task, compares the pin's sha256 with the contract (statically mismatching; the Gradle task itself was not run: no Android SDK).",
        "rootCause": "The #14/#15 contract bumps were not accompanied by the Android pin and DTO update; the branches' own CONTRACT_PIN still says 0.12.0.",
        "userImpact": "None directly; the Android build or CI fails after merging #14 or #15.",
        "technicalImpact": "Blocks the Android build/test gate on the integrated branch; forces an unplanned Android change in the middle of the backend merge sequence.",
        "dataIntegrityImpact": "None.",
        "performanceImpact": "None.",
        "infraCostImpact": "None.",
        "dependencies": ["FINDING-2500", "NEW-C-001"],
        "recommendedResolution": "Pair the #14 and #15 merges with an Android change: re-pin CONTRACT_PIN to 0.14.0 (a7aabd87...), add QuietAlternativeDto.primary_photo (nullable Photo) and map it, and update the expected version in ContractConformanceTest.",
        "alternativeResolution": "Merge only #11 and #13 (0.12.0, pin consistent) until the Android 0.14.0 change is ready.",
        "recommendedOwner": "android (with backend merge owner)",
        "regressionTests": ["verifyContractPin and ContractConformanceTest on the integrated branch", "ResponseDecodingTest with a 0.14.0 quiet-nearby sample including primary_photo"],
        "acceptanceCriteria": ["`gradlew :core:network:test` passes on main + #15", "Quiet Nearby shows the credited primary_photo without a detail read"],
        "complexity": "S",
        "blocksSeeding": False,
        "blocksIntegration": True,
        "blocksLaunch": False,
        "baseline": "B (merge sequence)",
        "evidence": ["E/merge_tree/main_vs_pr11.txt .. main_vs_pr15.txt", "E/kotlin_out_merged_main_pr11/junit", "E/kotlin_out_merged_main_pr14/junit",
                     "E/kotlin_out_merged_main_pr15/junit", "E/kotlin_gradle_merged_main_pr15.log", "E/recount/merged_trees_summary.json"],
        "stash_dependent": False,
    },
    {
        "id": "NEW-C-003",
        "title": "The 63bcb0e creator application form requires both an Instagram and an X handle, while contract 0.11.0 (and 0.12.0-0.14.0) requires at least one",
        "affectedFeature": ["FEAT-021"],
        "affectedJourney": ["JOURNEY-2035"],
        "layer": ["android-ui", "contract"],
        "severity": "P3",
        "confidence": "CONFIRMED",
        "verificationStatus": "AUTOMATED TEST VERIFIED",
        "paths": ["android/feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorViewModels.kt",
                  "android/core/model/src/main/kotlin/com/rova/core/model/Plus.kt",
                  "android/core/network/src/main/kotlin/com/rova/core/network/mapper/BillingCreatorMappers.kt",
                  "backend/app/domains/creators/router.py"],
        "lineNumbers": [{"path": "android/feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorViewModels.kt", "start": 131, "end": 141, "ref": "63bcb0e"},
                        {"path": "android/core/model/src/main/kotlin/com/rova/core/model/Plus.kt", "start": 129, "end": 140, "ref": "63bcb0e"},
                        {"path": "android/core/network/src/main/kotlin/com/rova/core/network/mapper/BillingCreatorMappers.kt", "start": 284, "end": 291, "ref": "63bcb0e"},
                        {"path": "backend/app/domains/creators/router.py", "start": 40, "end": 63, "ref": "63bcb0e"}],
        "symbol": ["CreatorApplicationForm.errors (SOCIAL_REQUIRED)", "CreatorApplicationDraft", "CreatorApplicationDraft.toDto", "ApplicationCreate._one_social"],
        "expectedBehaviour": "The app accepts what the contract accepts: at least one of instagram_handle / x_handle (ApplicationCreate._one_social).",
        "observedBehaviour": "CreatorApplicationForm.errors adds SOCIAL_REQUIRED when either handle is empty (line 138), so an applicant with only one profile cannot submit. The wire DTO is unchanged since 21b66d1 (optional, nullable; 5f7bb2b restored it) and the production mapper drops blank handles. Replay through the production mapper: both handles -> 201; blank X handle -> request accepted by schema (409 application_exists for the second application); both blank -> 422 'At least one social profile is required'. Android's X pattern (15 chars, no '.') is a strict subset of the backend pattern, so every value Android accepts is accepted by the server.",
        "rootCause": "The UI refresh kept the 'both profiles' rule of an unpublished local backend edit (the b9abaf9 backend's 0.4.0 contract makes both handles required); the merged contract 0.11.0 does not.",
        "userImpact": "Creators with only one of the two profiles cannot apply.",
        "technicalImpact": "Client rule diverges from the contract; no wire incompatibility.",
        "dataIntegrityImpact": "None.",
        "performanceImpact": "None.",
        "infraCostImpact": "None.",
        "dependencies": ["Product decision: one profile or both"],
        "recommendedResolution": "Product owner decides. If one profile is enough, drop SOCIAL_REQUIRED's 'both' condition (keep 'at least one'). If both are required, change the backend and contract in a new version (as b9abaf9 did) and keep the form.",
        "alternativeResolution": "Keep the form and document the stricter client rule as intentional.",
        "recommendedOwner": "product-owner, then android or backend",
        "regressionTests": ["CreatorApplicationForm unit test for a single handle", "Contract test for ApplicationCreate with one handle"],
        "acceptanceCriteria": ["The form rule and the contract rule are the same, and documented"],
        "complexity": "XS",
        "blocksSeeding": False,
        "blocksIntegration": False,
        "blocksLaunch": False,
        "baseline": "A and B (ApplicationCreate unchanged on #11-#15)",
        "evidence": ["E/main/request_replay.json submitCreatorApplication 'C: production mapper, ...'", "E/pr15/request_replay.json",
                     "E/snapshot_b9abaf9_contract_vs_android.json (ApplicationCreate.required includes both handles)"],
        "stash_dependent": False,
        "b9abaf9_backend": "Conclusion differs: with b9abaf9's backend (both handles required) the form rule would match the server.",
    },
]

(C / "finding_evidence.json").write_text(json.dumps(findings, indent=1))
(C / "new_findings_candidates.json").write_text(json.dumps(new, indent=1))
import collections  # noqa: E402

print(len(findings), dict(collections.Counter(f["proposed_classification"] for f in findings)))
print("B:", dict(collections.Counter(f["baseline_B"]["classification"] for f in findings)))
print("new", len(new))
