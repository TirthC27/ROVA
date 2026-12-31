"""Builds investigations/D/finding_evidence.json from the checks recorded in testing_record.md (TEST-D-xxx)."""
import json

OUT = "/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/investigations/D/finding_evidence.json"
IDENT = {"ref": "63bcb0e vs 21b66d1", "path": "backend/, contracts/", "lines": "n/a",
         "command": "git diff --quiet 21b66d1 63bcb0e -- backend contracts", "result": "rc 0: byte-identical (TEST-D-001)"}
PROBE = "bash scratch/D/drun.sh <main|pr15> d_probes_<ref> -- bash scratch/D/h/probes.sh <ref> (TEST-D-008/009)"
PR15 = "68cbe70"


def e(ref, path, lines, command, result):
    return {"ref": ref, "path": path, "lines": lines, "command": command, "result": result}


def probe(name, result):
    return e("63bcb0e and 68cbe70", "scratch harness h/probes.py (copy of baseline harness/C/probes.py)", "n/a", PROBE,
             f"probe {name}: {result}; identical on main and #15")


def diff(paths, result):
    return e("63bcb0e..68cbe70", paths, "n/a", f"git diff 63bcb0e 68cbe70 -- {paths}", result)


F = []


def add(fid, a, b, loc_a, loc_b, ev, notes, b9=False, b9_note=""):
    F.append({"finding_id": fid, "proposed_classification": a, "resolution_location": loc_a,
              "baseline_A_classification": a, "baseline_A_resolution_location": loc_a,
              "baseline_B_classification": b, "baseline_B_resolution_location": loc_b,
              "evidence": ev, "stash_dependent": False, "differs_with_b9abaf9_backend": b9,
              "notes": notes + ((" b9abaf9: " + b9_note) if b9_note else "")})


add("FINDING-503", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e", "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt", "145, 231",
       "grep -rn 'pending-b13\\|PENDING_POLICY_VERSION' android --include=*.kt", "const PENDING_POLICY_VERSION = \"pending-b13\" still used"),
     e("63bcb0e", "android/feature/setup/src/main/kotlin/com/rova/feature/setup/SetupPermissionsViewModel.kt", "29, 96", "same grep", "placeholder sent for location consent"),
     e("63bcb0e", "android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/PostTipViewModel.kt", "120, 213", "same grep", "placeholder sent for community_sharing"),
     e("63bcb0e", "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintViewModels.kt", "59, 455", "same grep", "placeholder sent for community_sharing")],
    "Android-side; Baseline B uses the same Android main, and no PR changes the policy version source. Content prerequisite (approved policy text/version) still missing.")
add("FINDING-508", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e", "android/core/network/src/main/kotlin/com/rova/core/network/dto/EngagementDtos.kt", "95-108", "grep -n 'data class CommunityFootprintDto' -A 16",
       "no author fields; DTO unchanged since 21b66d1"),
     e("63bcb0e", "android/core/navigation/src/main/kotlin/com/rova/core/navigation/Routes.kt", "90-94", "git diff 21b66d1 63bcb0e -- Routes.kt",
       "no change; only own ProfileRoute/EditProfileRoute, no other-user profile route"),
     e("63bcb0e", "android/feature/footprints/src/main/res/values/strings.xml", "18, 39, 46", "grep -n anonymous", "fp_anonymous 'Anonymous traveller'; sharing stays anonymous")],
    "Community profiles/posts the seeding plan assumes still have no Android surface. Investigation F owns community UX detail.")
add("FINDING-1001", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("inactive_destination_reads", "list_footprints_after=500, patch_footprint_after=500 after deactivation"),
     e(PR15, "backend/app/domains/engagement/router.py", "62, 166", "grep -n '_summaries\\|_footprint_out'", "same helpers; #11 changed only cursor parsing in this file")],
    "Runtime reproduced on main and on the #15 stack head (contains #11/#13/#14).")
add("FINDING-1501", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("media_after_footprint_delete", "anon_get_after=200, media status approved"),
     probe("media_after_consent_revocation", "anon_get_footprint_photo=200, anon_get_tip_photo=200"),
     diff("backend/app/domains/media", "only router.py: openapi_extra=OPTIONAL_AUTH_OPENAPI (no lifecycle change)"),
     e("cab2a85 / 9302111", "backend/app/domains/media/service.py", "n/a", "git show --stat cab2a85",
       "a photo-deletion fix was committed in cab2a85 but 9302111 restored backend/ from main, so it is on no current ref")],
    "The cab2a85 fix (mark photo removed and delete file on post delete/detach) would address the deletion half only; consent revocation would remain. It is not on main or any PR.")
add("FINDING-1502", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e(PR15, "backend/app/domains/users/models.py", "30-40, 95", "grep Mapped in class User", "users: display_name(60), status, market, onboarding_completed_at only; #11 adds user_consents.generation only"),
     probe("constraint_media_purpose_avatar", "rejected ck_media_uploads_purpose"),
     probe("constraint_auth_provider_editorial", "rejected ck_auth_identities_provider"),
     probe("user_without_identity_allowed", "accepted"),
     e("63bcb0e and 68cbe70", "scratch out/<ref>/catalog.json", "n/a", "python h/catalog.py after upgrade head (TEST-D-002..004)",
       "schema delta main->#15 is only trigger_counters, besttime_venues.week_hours(+trigger), user_consents.generation, ix_destinations_name_trgm_gist")],
    "No profile fields, account-type marker or avatar purpose on either baseline.", True,
    "requires both instagram_handle and x_handle on creator applications (API only, creators/router.py) but adds no profile columns; it does not resolve this finding.")
add("FINDING-1503", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("constraint_community_footprint_requires_verified_visit", "rejected ck_footprints_community_requires_verified"),
     e(PR15, "backend/app/domains/discovery/local_awareness.py", "59, 272", "grep -n VALIDITY", "VALIDITY = timedelta(days=30); valid_until = now + VALIDITY")],
    "Editorial content still cannot be community-visible without claiming a verified visit; tips still expire after 30 days.")
add("FINDING-3000", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, diff("backend/app/domains/discovery/venues/ backend/app/domains/discovery/ingestion.py", "only venues/report.py (+lift_timeouts); pipeline and Wikidata ingestion unchanged"),
     e(PR15, "backend/app/core/config.py", "186", "grep -n wikidata_ingestion_enabled", "wikidata_ingestion_enabled: bool = False (main: line 156)"),
     probe("wikidata_ingest_after_osm_same_place", "2 active rows (duplicate)")],
    "The catalogue dump (private repository) was not available, so the photo/description counts of the real catalogue were not re-measured (BLOCKED, TEST-D-014); the code path that would fill them is unchanged.")
add("FINDING-3001", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e(PR15, "backend/app/core/config.py", "177", "grep -n community_min_cohort", "community_min_cohort: int = 3 (main: 147)"),
     probe("explore_favourite_beyond_200_nearest", "favourites=[], availability unavailable / insufficient_community_signal"),
     e("63bcb0e", "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", "264-267, 512-513",
       "grep -n nearbyFavourites/hero", "hero still taken only from the nearby_favourites section")],
    "Main reworked QuietNearbyViewModel (+197/-94) but the hero still depends on community favourites, which need 3 distinct users per place.")
add("FINDING-1006", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e(PR15, "backend/app/domains/discovery/venues/upsert.py", "211-212, 319-320", "sed -n 205,215p", "hours_verified_at = now() whenever OSM hours parse"),
     e(PR15, "backend/app/domains/discovery/service.py", "231-257", "grep -n hours_verified_at", "status='verified', verified_at=hours_verified_at; quiet.py reads the same columns")],
    "#14/#15 refactored quiet.py and service.py for performance with the same semantics.")
add("FINDING-1016", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, diff("backend/app/domains/media backend/app/core/storage.py", "no change to store_upload/storage"),
     e(PR15, "backend/app/domains/media/service.py", "62-90", "grep -n 'def store_upload' -A 30", "writes local_path(key) only")], "")
add("FINDING-1017", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e(PR15, "backend/app/domains/admin/router.py", "n/a", "git diff 63bcb0e 68cbe70 -- backend/app/domains/admin/router.py | grep @router",
              "#14 adds admin API GET /metrics, GET /besttime/holds, POST hold resolution; no moderation or support tooling, no admin UI"),
     e(PR15, "backend/app/core/config.py", "220", "grep -n media_auto_approve", "media_auto_approve: bool = False")],
    "The new admin routes are operator API for BestTime and metrics, not moderation/support operations.")
add("FINDING-1024", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, diff("backend/app/domains/creators/router.py", "only cursor validation helpers (cursor_time/cursor_uuid/cursor_int)"),
     e("63bcb0e", "backend/app/domains/creators/router.py", "40-52", "grep -n '_HANDLE\\|_one_social'", "one social handle required; referral codes only for approved creators")],
    "Runtime 503 creator_terms_not_published depends on terms publication (B-17); not re-executed here (no change in code).", True,
    "makes both social handles mandatory, so an application would need more data, which further narrows the referral path.")
add("FINDING-1504", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, diff("backend/app/demo backend/app/core/mode.py", "no change"),
     e(PR15, "backend/app/demo/seed.py", "127, 575", "grep -n _check_target", "only seed command; refuses non-demo targets"),
     e("63bcb0e and 68cbe70", "catalog.json", "n/a", "catalog comparison (TEST-D-004)", "no source/batch key added to users, footprints, local_awareness_reports, media_uploads")], "",
    True, "relabels demo accounts without '(demo)' and the source as 'ROVA private test'; still no provenance key or live-safe path.")
add("FINDING-1505", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e(PR15, "backend/app/core/models.py", "157", "catalog constraints", "media_uploads has no author/licence/source columns; purpose only footprint|local_awareness"),
     e(PR15, "backend/app/domains/discovery/models.py", "203", "class DestinationPhoto", "external URLs only; no upload path for curated images")], "")
add("FINDING-1506", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("explore_favourite_beyond_200_nearest", "favourite 4,980 m away saved by 4 users not returned"),
     e(PR15, "backend/app/domains/crowds/quiet.py", "34, 87", "grep -n CANDIDATE_LIMIT", "CANDIDATE_LIMIT = 200 (column projection in #14, same cap)")], "")
add("FINDING-1507", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("wikidata_ingest_after_osm_same_place", "rows_with_same_name_and_point=2")], "")
add("FINDING-1508", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("inactive_destination_reads", "wishlist entry saved=true with destination=null"),
     diff("backend/app/domains/discovery/venues/upsert.py", "no change; no survivor column")], "Merge path not executed (as in baseline).")
add("FINDING-1509", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e("63bcb0e and 68cbe70", "scratch h/probes2.py", "n/a", PROBE,
              "support_rows_left_with_email_and_message=1, idempotency_rows_left=1, idempotency_body_has_review=1 on both"),
     e(PR15, "backend/app/workers/tasks.py", "112", "grep -n 'delete('", "idempotency keys still kept 48 h")], "")
add("FINDING-1518", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e, a3d7320, 68cbe70", "scratch out/<ref>/catalog.json rowCountsAfterMigration", "n/a", "bash drun.sh <ref> d_fresh_<ref> -- bash h/fresh.sh <ref> (TEST-D-002..004)",
       "destinations 0, places 0, data_sources 0, users 0, timezone_areas 0 after upgrade head on all three refs")],
    "Catalogue dump restore (private repository) not tested: BLOCKED.")
add("FINDING-1521", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, diff("backend/app/domains/support", "router.py only: openapi_extra; nothing reads support_requests")], "")
add("FINDING-2013", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e", "android/feature/support/src/main/kotlin/com/rova/feature/support/HelpSupportScreen.kt", "209-228", "sed -n 205,232p",
       "topics rendered as plain bordered Text rows without click handler or answer; comment 'Topics are server strings without answers (CC-17)'")],
    "Main touched the file (visual refresh) without changing behaviour; backend contact() unchanged on the stack.")
add("FINDING-2015", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e", "android/app/src/main/res/mipmap-anydpi/ic_launcher.xml", "4-5", "grep -rn placeholder", "foreground and monochrome use ic_launcher_placeholder_foreground")], "")
add("FINDING-3002", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e and 68cbe70", "docs/backend/INFRASTRUCTURE_COST_POLICY.md", "140", "git grep -niE 'launch (geograph|area|region|cit|market)|first market' <ref> -- docs ':!docs/audit'",
       "only 'the first market is India'; no launch areas defined on either ref (b9abaf9 docs also define none)")], "")
add("FINDING-3003", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, diff("backend/app/domains/maps/router.py", "cursor validation only"),
     e("63bcb0e, a3d7320, 68cbe70", "catalog.json", "n/a", "fresh.sh", "map tables empty after migration")], "Map package build not attempted (pmtiles, external tiles).")
add("FINDING-3501", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, e(PR15, "backend/app/domains/crowds/quiet.py", "whole file", "grep -niE 'dedup|duplicate|normali|distinct'", "no matches: rows are not merged"),
     e("63bcb0e", "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", "476, 532-535",
       "grep -n MAX_ALTERNATIVES", "Android now shows up to MAX_ALTERNATIVES = 10 alternatives (baseline: first 3), filtered only by hero id")],
    "With 10 alternatives shown, both copies of a duplicated place are more likely to be visible than with 3. Fixture sweep (TEST-3512) not re-run.")
add("FINDING-1510", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("account_delete_plain_user", "helpful_count=1 with reaction_rows=0; la_upvotes=1 with vote_rows=0")], "")
add("FINDING-1511", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("duplicate_footprint_without_idempotency_key", "status 201, rows=2"),
     probe("duplicate_footprint_with_idempotency_key", "rows=1, replayed=true")], "")
add("FINDING-1513", "STILL VALID", "STILL VALID", "none", "none",
    [e(PR15, "backend/app/workers/tasks.py", "47, 112-116", "grep -n 'delete('", "only aggregates, idempotency, id tokens, refresh tokens, succeeded jobs, and new trigger_counters (#13) are purged")],
    "#13 gives its own new table a retention rule; predictions, notifications, push deliveries, dead jobs, support rows and orphan media still have none.")
add("FINDING-1514", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e and 68cbe70", "backend/migrations/versions/20261217_0002_integrity_and_reference_data.py", "148-155 (baseline citation; file unchanged)",
       "probes.sh step P3: insert 1 destination, alembic downgrade base",
       "rc 1, stops at 0002: ForeignKeyViolation fk_destinations_category_destination_categories on both refs"),
     e("68cbe70", "scratch h/upg.py", "n/a", "upgrade path (TEST-D-006)", "downgrade base with synthetic rows rc 1, stops at 0002; 0017->0013 downgrade with rows passes")],
    "New migrations 0014-0017 downgrade cleanly with data; the failure is in the old 0002/0003 downgrades.")
add("FINDING-1515", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("coords_out_of_range_insert", "accepted, stored POINT(15 6)"), probe("coords_swapped_in_range_insert", "accepted")], "")
add("FINDING-1516", "STILL VALID", "STILL VALID", "none", "none",
    [IDENT, probe("bbox_width_200_deg / bbox_width_360_deg", "200 with 0 items"),
     e(PR15, "backend/app/core/geo.py", "25, 43", "grep -n 'def parse_bbox\\|def bbox_envelope'", "unchanged on the stack")], "")
add("FINDING-1519", "STILL VALID", "STILL VALID", "none", "none",
    [e("63bcb0e, a3d7320, 68cbe70", "catalog.json foreignKeysWithoutLeadingIndex", "n/a", "fresh.sh + comparison",
       "28 on each ref, same names, incl. footprint_reactions/footprint_flags/local_awareness_votes/local_awareness_flags user_id and wishlist_items.destination_id")], "")
add("FINDING-1520", "STILL VALID", "PARTIALLY RESOLVED", "none", "PR #14",
    [e("63bcb0e", "docs/backend/DATABASE_SCHEMA.md", "whole file", "git show <ref>:docs/backend/DATABASE_SCHEMA.md | grep -oE 'reward_(catalogue|orders|events)|besttime_[a-z_]+'", "no matches on main"),
     e(PR15, "docs/backend/DATABASE_SCHEMA.md", "157-159", "same", "documents trigger_counters (#13), besttime_venues.week_hours (#14) and the 0017 index; reward_catalogue/orders/events and the other 7 besttime_* tables still absent")],
    "Partial on the stack: one besttime table named via its new column.")
add("FINDING-3503", "PARTIALLY RESOLVED", "PARTIALLY RESOLVED", "main", "main",
    [e("21b66d1..63bcb0e", "android/feature/onboarding/src/main/res/values/strings.xml", "6", "git diff 21b66d1 63bcb0e -- <file>",
       "intro_1_body changed from 'Find quieter places with live crowd insights.' to 'Know the crowds. Find your calm.'"),
     e("63bcb0e", "android/feature/quietnearby/src/main/res/values/strings.xml", "6", "grep -rn real-time", "qn_subtitle still 'Popular places around you with real-time crowd insight.'")],
    "The onboarding promise is gone; the Quiet Nearby subtitle remains. The live-default crowd unavailability itself was not re-run (Investigation E).")

json.dump(F, open(OUT, "w"), indent=1)
from collections import Counter
print(len(F), Counter(x["baseline_A_classification"] for x in F), Counter(x["baseline_B_classification"] for x in F))
