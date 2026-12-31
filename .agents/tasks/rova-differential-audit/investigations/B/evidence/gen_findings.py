"""Generate investigations/B/finding_evidence.json and new_findings_candidates.json from the verified evidence
recorded in this investigation (probe JSONL, junit, git greps). Every line number below was read with git show/grep
in this run."""

import json

D = "/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/investigations/B"
MAIN, P11, P13, P14, P15, SNAP = "63bcb0e", "0159176", "2d9e6a3", "a3d7320", "68cbe70", "b9abaf9"


def probe(label: str, sha: str, probe_id: str, result: str, path: str = "harness/B/test_agentb_probes.py") -> dict:
    return {
        "ref": sha,
        "path": path,
        "lines": probe_id,
        "command": f"bash scratch/B/run_probes.sh {label} {sha} (probe copied into a disposable detached worktree "
                   "diffaudit-b-" + label + "; PostgreSQL 16 + PostGIS 3.4 on 127.0.0.1:55442; providers disabled)",
        "result": result,
    }


def code(ref: str, path: str, lines: str, result: str, command: str | None = None) -> dict:
    return {"ref": ref, "path": path, "lines": lines,
            "command": command or f"git show {ref}:{path} | grep -n / sed -n (read-only)", "result": result}


def suite(ref: str, label: str, path: str, result: str) -> dict:
    return {"ref": ref, "path": path, "lines": "n/a (junit testcases)",
            "command": f"bash scratch/B/run_ref.sh {label} {ref} (pytest -p no:cacheprovider -q -rfEs -W default)",
            "result": result}


def diffstat(path: str, result: str) -> dict:
    return {"ref": f"{MAIN}..{P15}", "path": path, "lines": "n/a",
            "command": f"git diff --numstat 21b66d1 {P11}; {P11} {P13}; {P13} {P14}; {P14} {P15} -- {path}",
            "result": result}


SNAP_SAME = "b9abaf9 backend probe gives the same defective result; conclusion unchanged under the historical snapshot backend."

F = []


def add(fid, a, b, loc, ev, stash, stash_note, notes, scope=""):
    assert a in CLS and b in CLS, fid
    F.append({
        "finding_id": fid,
        "proposed_classification": a,
        "baseline_a_classification": a,
        "baseline_b_classification": b,
        "resolution_location": loc,
        "evidence": ev,
        "stash_dependent": stash,
        "stash_note": stash_note,
        "scope_note": scope,
        "notes": notes,
    })


CLS = {"STILL VALID", "ALREADY RESOLVED", "PARTIALLY RESOLVED", "OUTDATED SNAPSHOT", "SUPERSEDED",
       "REQUIRES RUNTIME VERIFICATION", "REQUIRES COMBINED IMPLEMENTATION", "INSUFFICIENT EVIDENCE"}

add("FINDING-1000", "STILL VALID", "ALREADY RESOLVED", "PR #11", [
    probe("main", MAIN, "test_p01..test_p04", "main: page 1 = 200, page 2 = 500 internal_error for /wishlist, /footprints, /notifications, /creators/referrals; /creators/rewards control 200"),
    code(MAIN, "backend/app/domains/engagement/router.py", "85-90, 291-296", "cursor value c['t'] compared with the timestamp column without parsing (unchanged from baseline)"),
    code(MAIN, "backend/app/domains/notifications/router.py", "79-84", "same pattern"),
    code(P11, "backend/app/core/schemas.py", "102-125", "cursor_time/cursor_uuid/cursor_int added: parse ISO timestamp, UUID and int, else 400 invalid_cursor"),
    code(P15, "backend/app/domains/engagement/router.py", "89-90, 295", "wishlist and my-footprints use cursor_time(c)/cursor_uuid(c)"),
    probe("pr11", P11, "test_p01..test_p04", "page 2 = 200 for all four endpoints; identical on pr13, pr14, pr15"),
    suite(P15, "pr15", "backend/tests/test_cursor_validation.py", "24 passed on #11, #13, #14 and #15"),
], False, SNAP_SAME,
    "Fixed by #11 commit set (cursor helpers); commit messages do not name FINDING-1000, the code and probes prove it. Not on main.")

add("FINDING-1001", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p07", "GET /footprints = 500 after the visited destination is set inactive; GET /wishlist = 200"),
    probe("pr15", P15, "test_p07", "unchanged: 500 on #11, #13, #14 and #15"),
    code(P15, "backend/app/domains/engagement/router.py", "62-66, 167, 182", "_summaries() uses discovery.base_query() (active destinations); _footprint_out indexes sums[r.destination_id] without a fallback"),
    diffstat("backend/app/domains/engagement/router.py", "#11 +8/-7 (cursor helpers only); no change in #13-#15"),
], False, SNAP_SAME, "No branch on the stack addresses deactivated destinations. Overlaps FINDING-1508 (D).")

add("FINDING-1003", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p21", "legacy coordinate observations default = false (prediction pipeline has no input in live)"),
    probe("pr15", P15, "test_p21", "same on #11-#15"),
    code(P15, "backend/app/domains/crowds/engine.py", "387 (train_destination)", "training path unchanged; #15 changed only unavailable() (lines 294-311)"),
    diffstat("backend/app/domains/billing/service.py", "no change on any stack increment (entitlement features unchanged)"),
], True, "b9abaf9 backend has no legacy_coordinate_observations_enabled setting (probe p21 errored with KeyError), so the older observation pipeline may behave differently there; not authoritative.",
    "Product decision (remove predictions from Plus copy or provide a source) remains open on both baselines.")

add("FINDING-1004", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p09", "verification = verified_quieter, reason 'Low crowd now vs moderate at your selected place' for two rova_contributor_sample levels"),
    probe("pr15", P15, "test_p09", "identical result on #11, #13, #14 and #15"),
    code(P15, "backend/app/domains/crowds/quiet.py", "154-162", "comparable = o_ok and 'provider_live' not in (...): contributor-relative levels still compared across venues; #14/#15 refactored rank() (column projection, deferred object build) without changing the rule"),
], False, SNAP_SAME,
    "None of #11-#15 mentions or fixes verified_quieter. Becomes higher-severity if contributor data is enabled (baseline note).")

add("FINDING-1005", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p20", "provider_live level=low published; evaluate_alerts created 0 alerts"),
    probe("pr15", P15, "test_p20", "identical on #11-#15"),
    code(P15, "backend/app/domains/crowds/engine.py", "494 (evaluate_alerts)", "still evaluates crowd_conditions rows only"),
], True, "b9abaf9 backend has no BestTime module (probe p20 errored: relation besttime_venues does not exist); the finding does not apply to that historical backend.",
    "Product decision: hide alerts or evaluate cached provider_live readings.")

add("FINDING-1006", "STILL VALID", "STILL VALID", "none", [
    code(MAIN, "backend/app/domains/discovery/venues/upsert.py", "193, 212", "hours_verified_at = CASE WHEN x.hours IS NOT NULL THEN now() END (import time)"),
    code(P15, "backend/app/domains/discovery/venues/upsert.py", "193, 212, 276-277", "byte-identical to main (no change on any increment)"),
    code(P15, "backend/app/domains/discovery/service.py", "229-245, 247-260", "open_now() and opening_hours() still treat any hours_verified_at as verified; status='verified' at line 253"),
    code(P15, "backend/app/domains/crowds/quiet.py", "146-149, 205", "Quiet Nearby excludes 'closed' and adds 'Open now (verified hours)' from the same field"),
], False, "b9abaf9 backend has no venue pipeline (backend/app/domains/discovery/venues/upsert.py absent); not evaluated there.",
    "Static verification; no commit on the stack mentions opening hours. Contract change (status 'listed') needs Android agreement.")

add("FINDING-1007", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p18", "fix inside the boundary polygon, 600 m from the point: 201 with location_verified=false"),
    probe("pr15", P15, "test_p18", "identical on #11-#15"),
    code(P15, "backend/app/domains/engagement/router.py", "253", "verified = dist <= d.geofence_radius_m + accuracy (point radius only)"),
], True, "b9abaf9 backend has no destination boundary column (probe p18 errored); the finding does not apply to that historical backend.",
    "Overlaps community footprints (F).", scope="shared with F (footprints)")

add("FINDING-1009", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p15", "export keys: creator_applications, crowd_alerts, entitlements, footprints, local_awareness_reports, notification_preferences, notifications, points_ledger, profile, purchases, support_requests, wishlist (no reward orders, media, votes, reactions, flags)"),
    probe("pr15", P15, "test_p15", "identical key set on #11-#15"),
    diffstat("backend/app/domains/users/service.py", "no change on any increment"),
], False, SNAP_SAME, "")

add("FINDING-1010", "STILL VALID", "ALREADY RESOLVED", "PR #11", [
    probe("main", MAIN, "test_p19", "anonymous GET /crowds/conditions?fetch=demand: 200 and the fake provider received forecast_new"),
    probe("pr11", P11, "test_p19", "anonymous demand: 200, fake provider calls = [] (cache only); identical on #13, #14, #15"),
    code(P15, "backend/app/domains/crowds/router.py", "202, 247, 563", "fetch == 'demand' and p is not None (conditions, typical-week, quiet-nearby)"),
    code(P11, "contracts/openapi.yaml", "fetch parameter descriptions", "0.12.0 documents 'Fetching needs a signed-in caller; anonymous requests get cached data'"),
    suite(P15, "pr15", "backend/tests/besttime/test_demand_auth.py", "4 passed on #11, 6 passed on #13-#15"),
], True, "b9abaf9 backend has no BestTime integration (module app.domains.crowds.besttime absent), so there is no paid call to protect there.",
    "Commit d91f453 (DEF-02). The signed-out behaviour change (cache-only) was raised as a product decision in PR #12 (P0-3); the Sprint 4.5 resolution report records founder approval only for the per-account limit 12/day. Owner should confirm the signed-out behaviour. Classification of paid-provider risk overall belongs to E.",
    scope="shared with E (paid provider); included because the brief names it")

add("FINDING-1011", "STILL VALID", "ALREADY RESOLVED", "PR #11", [
    code(MAIN, "backend/Dockerfile", "20", "CMD ... --proxy-headers --forwarded-allow-ips=*"),
    {"ref": MAIN, "path": "harness/J/xff_probe.py", "lines": "n/a",
     "command": "python xff_probe.py (uvicorn 0.58.0 ProxyHeadersMiddleware with trusted_hosts='*', as main's CMD configures)",
     "result": "request.client.host = 203.0.113.77 (the client-chosen first X-Forwarded-For entry)"},
    code(P11, "backend/Dockerfile", "22-23", "ENV FORWARDED_ALLOW_IPS=\"\"; CMD without --forwarded-allow-ips"),
    suite(P15, "pr15", "backend/tests/test_forwarded_headers.py", "7 passed on #11-#15 (uvicorn.Config with the image default: forged headers ignored for peers 203.0.113.9, 127.0.0.1, 10.0.0.5)"),
], False, "b9abaf9 Dockerfile still has --forwarded-allow-ips=*; same as main.",
    "Commit ffb8c55 (DEF-03). Container image not built (no container runtime). Deployment requirement: behind a reverse proxy FORWARDED_ALLOW_IPS must name the proxy, otherwise every client shares the proxy's address in all per-IP limits (documented in #11 resolution report and #15 PRODUCTION_READINESS: FORWARDED_ALLOW_IPS=127.0.0.1 behind Caddy).")

add("FINDING-1012", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p11", "5 matches, limit 2: 5 returned, 4 unique, nearest never returned"),
    probe("pr15", P15, "test_p11", "identical on #11-#15"),
    code(P15, "backend/app/domains/discovery/service.py", "536-592, 595-632", "_ranked_destination_ids ranks top limit+offset by similarity only; prefix and proximity boosts applied after, then results[offset:offset+limit] re-sliced (line 632)"),
], False, SNAP_SAME, "#14 (prefix-only under 3 chars) and #15 (GiST KNN/GIN, ranking cache) change performance, not the paging defect.")

add("FINDING-1013", "STILL VALID", "PARTIALLY RESOLVED", "PR #11", [
    probe("main", MAIN, "test_p10", "malformed cursors: 500 without X-ROVA-Mode/X-Request-Id on /search, /destinations, /footprints/community, /wishlist; negative search offset = 200"),
    probe("pr11", P11, "test_p10", "all cases 400 invalid_cursor with both headers (also on #13-#15)"),
    probe("pr15", P15, "test_i10_doc_unhandled_error_log_content", "a remaining unhandled 500 still has response_has_request_id_header=false", "harness/I/test_agenti_probes.py"),
    code(P15, "backend/app/core/errors.py", "141", "_unhandled handler unchanged; request middleware headers not added to 500 responses"),
], False, SNAP_SAME, "Cursor half resolved in #11; the 500-header half is still valid on both baselines.")

add("FINDING-1014", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p14, test_p17", "unknown destination_id on POST /local-awareness = 500; admin PATCH null = 500; grant to unknown user = 500"),
    probe("pr15", P15, "test_p14, test_p17", "identical on #11-#15"),
], False, SNAP_SAME, "")

add("FINDING-1016", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/media/service.py", "62-90", "store_upload writes local_path(key) only"),
    diffstat("backend/app/domains/media/service.py", "no change on any increment"),
    code(P15, "backend/app/domains/maps/router.py", "287", "storage_backend is consulted for map packages only"),
], False, "b9abaf9 media service also writes locally; same conclusion.", "Static verification.")

add("FINDING-1017", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/admin/router.py", "#14 +102 lines", "new admin routes: GET /internal/admin/besttime/holds, POST .../holds/{usage_id}/resolve, GET /internal/admin/metrics (operations for paid-call reconciliation and metrics only)"),
    code(P15, "backend/app/core/models.py", "107", "ServiceApiKey model; no code outside tests creates a key; role rows created only by backend/app/demo/seed.py"),
    code(P15, "backend/app/domains/support/router.py", "83", "support requests are only inserted"),
], False, SNAP_SAME, "The stack adds operator tooling for BestTime holds (also scripts/besttime_reconcile.py in #11) but no moderation, support, admin bootstrap or key-issuance path.")

add("FINDING-1018", "STILL VALID", "STILL VALID", "none", [
    code(MAIN, "docs/BLOCKERS.md", "B-01..B-07, B-13, B-18, B-31 rows", "open"),
    code(P15, "docs/BLOCKERS.md", "same rows", "byte-identical to main (git diff --stat empty)"),
    code(P15, "docs/backend/PRODUCTION_READINESS_2026-12-30.md", "1-8", "'the code is ready for a staging deployment; production is not ready' (no host, TLS, backups, alerting or production secrets)"),
], False, SNAP_SAME, "Owner actions; additionally FORWARDED_ALLOW_IPS must be set at deployment for Baseline B (see FINDING-1011).")

add("FINDING-1019", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p16", "first refresh 200; retry with the same token 401 refresh_token_reused; new access token then 401 session_revoked"),
    probe("pr15", P15, "test_p16", "identical on #11-#15"),
    diffstat("backend/app/domains/auth/service.py", "no change on any increment"),
], False, SNAP_SAME, "Documented single-use rotation; product decision on a grace window still open.")

add("FINDING-1022", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/crowds/router.py", "712-740", "ingest_readings rejects only rows with neither visitor_count nor level (line 727)"),
    code(P15, "backend/app/domains/crowds/engine.py", "171-178", "_source_level needs visitor_count and capacity, else None, so the reading is never published"),
], False, "b9abaf9 crowds/router.py also defines ingest_readings (line 390); not re-checked in detail.", "Static verification; logic byte-identical to main.")

add("FINDING-1023", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/discovery/local_awareness.py", "179-188", "free/anonymous five-entry allowance applied before the category filter; response has no truncation flag"),
    diffstat("backend/app/domains/discovery/local_awareness.py", "#11 +2/-1 (openapi_extra optional-auth marker only)"),
], False, SNAP_SAME, "Product decision (add limited_by_plan) open. Side observation: this endpoint answers malformed cursors with 422 invalid_cursor while other cursor endpoints use 400 (line 195 on #15).")

add("FINDING-1025", "STILL VALID", "STILL VALID", "n/a", [
    code(P15, "backend/app/domains/discovery/local_awareness.py", "3", "'This is not Local Experiences and has no booking'; no Local Experiences route in the 0.14.0 contract"),
], False, SNAP_SAME, "Scope decision for the product owner; no code change expected.")

add("FINDING-1026", "STILL VALID", "STILL VALID", "none", [
    {"ref": P15, "path": "contracts/openapi.yaml", "lines": "paths", "command": "git show 68cbe70:contracts/openapi.yaml | grep -c '^  /api/v1/categories'", "result": "0 (no categories endpoint in 0.11.0 or 0.14.0)"},
    code(P15, "backend/app/domains/discovery/service.py", "536-592", "search ranks lower(Destination.name) only; alt_names/localized_names are output fields (lines 359-360), not searched"),
], False, SNAP_SAME, "#15's search rewrite keeps name-only matching.")

add("FINDING-1027", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/notifications/models.py", "56-58", "community_activity and subscription_updates toggles exist"),
    {"ref": P15, "path": "backend/app", "lines": "n/a", "command": "git grep -n 'community_activity\\|subscription_updates' 68cbe70 -- backend/app", "result": "only models, router schema and export; no producer"},
    diffstat("backend/app/domains/creators/service.py", "no change on any increment (reject sends no notification)"),
], False, SNAP_SAME, "", scope="shared with F (creator rejection)")

add("FINDING-1501", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_p22", "anonymous GET /media/{id} after consent revoke = 200 and after footprint delete = 200 (Cache-Control public, max-age=86400)"),
    probe("pr15", P15, "test_p22", "identical on #11-#15"),
    {"ref": "all", "path": "backend/app/domains/media/service.py", "lines": "cab2a85 and b9abaf9: 122-147 (discard, remove_file)",
     "command": "git grep -c 'async def discard' <ref> -- backend/app/domains/media/service.py for 63bcb0e 21b66d1 9302111 0159176 2d9e6a3 a3d7320 68cbe70 b9abaf9 00106ad cab2a85 6a19585 18f170a",
     "result": "present only in cab2a85, 6a19585, 18f170a and b9abaf9; absent on main, 9302111 and every stack head (9302111 restored backend/ from main, dropping it)"},
    probe("snap", SNAP, "test_p22", "b9abaf9 backend: after delete 404, after consent revoke still 200"),
], True, "Under the b9abaf9 backend (which carries cab2a85's discard()/remove_file()) deletion is fixed but revocation is not, so the finding would be PARTIALLY RESOLVED there. That backend is historical, not authoritative.",
    "The cab2a85 photo-deletion fix exists nowhere on main or the PR stack. Its three hunks (media/service.py +27, engagement/router.py, local_awareness.py) would need to be re-applied, plus a revocation path.")

add("FINDING-1506", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/discovery/router.py", "121", "explore: service.nearby(session, olat, olon, radius_m, 200)"),
    code(P15, "backend/app/domains/crowds/quiet.py", "34, 78-88", "CANDIDATE_LIMIT = 200 nearest, ordered by distance, before ranking"),
], False, SNAP_SAME, "#14 changed quiet.candidates to a column projection with the same limit. Static verification.", scope="shared with D/E")

add("FINDING-1509", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/users/service.py", "209-256", "delete_account unchanged on every increment: support_requests kept (SET NULL), idempotency rows not deleted"),
    code(P15, "backend/app/core/idempotency.py", "51-52", "#14 adds only an early commit of the authentication read"),
], False, SNAP_SAME, "Static verification (baseline runtime test TEST-1510 not re-run by B).", scope="shared with D")

add("FINDING-1521", "STILL VALID", "STILL VALID", "none", [
    {"ref": P15, "path": "backend/app, backend/scripts", "lines": "n/a", "command": "git grep -n 'SupportRequest\\b' 68cbe70 -- backend/app backend/scripts", "result": "only support/router.py:83 (insert) and users/service.py:144,203 (export)"},
], False, SNAP_SAME, "")

add("FINDING-2013", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/support/router.py", "51", "help_topics list of codes unchanged"),
    code(MAIN, "android/feature/support/src/main/kotlin/com/rova/feature/support/HelpSupportScreen.kt", "209-229", "main restyled the search box (RovaSearchPill); topics still rendered as inert Text rows"),
], False, SNAP_SAME, "Product/content decision.")

add("FINDING-3501", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/crowds/quiet.py", "78-91, 125-225", "candidates and rank have no same-name/proximity de-duplication"),
], False, SNAP_SAME, "Static verification; the baseline demo-fixture sweep was not re-run. Root cause also in catalogue duplicates (D).", scope="shared with D")

add("FINDING-3502", "STILL VALID", "STILL VALID", "none", [
    code(P15, "backend/app/domains/discovery/router.py", "69, 94, 121", "place_id resolved to service.place_center and the 25 km radius"),
    {"ref": P15, "path": "contracts/openapi.yaml", "lines": "/api/v1/quiet-nearby parameters", "command": "python yaml parse of 68cbe70 contract", "result": "parameters: destination_id, lat, lon, radius_m, limit, fetch (no place_id)"},
    code(MAIN, "android/core/network/src/main/kotlin/com/rova/core/network/mapper/CommonMappers.kt", "195-206", "AreaQuery.withPlace / pointOnly unchanged on main"),
], False, SNAP_SAME, "", scope="shared with C (contract addition place_id)")

add("FINDING-4500", "STILL VALID", "STILL VALID", "none", [
    code(MAIN, "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt", "115-130", "unchanged since baseline: sends the server's required_disclosure_version"),
    code(P11, "backend/app/domains/users/schemas.py", "70-74", "#11 adds consent_generation only; no disclosure text or hash"),
    code(P11, "backend/app/domains/users/location.py", "244-267", "#11 increments generation on withdrawal; version/text binding unchanged"),
], False, SNAP_SAME, "#11's consent-generation work is a different defect (DEF-04).")

add("FINDING-4503", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_i11_doc_refresh_rate_limit_shared_per_ip", "60 x 401 then 429 from attempt 61; a valid user's refresh from the same address 429", "harness/I/test_agenti_probes.py"),
    probe("pr15", P15, "test_i11_doc_refresh_rate_limit_shared_per_ip", "identical on #11-#15", "harness/I/test_agenti_probes.py"),
    code(P15, "backend/app/domains/auth/router.py", "23, 43", "by_ip(Limit('auth_google', 20, 60)), by_ip(Limit('auth_refresh', 60, 60))"),
], False, SNAP_SAME, "Baseline B fixes the forged-header part (FINDING-1011) but per-IP keying remains; behind a proxy without FORWARDED_ALLOW_IPS all users would share one bucket.")

add("FINDING-4504", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_i07_account_deletion_and_retry_after_lost_response", "first delete 200; retry 401 session_revoked; refresh 401 invalid_refresh_token", "harness/I/test_agenti_probes.py"),
    probe("pr15", P15, "test_i07_account_deletion_and_retry_after_lost_response", "identical on #11-#15", "harness/I/test_agenti_probes.py"),
    code(MAIN, "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt", "197-215", "unchanged since baseline (DELETE_FAILED on non-offline failure)"),
], False, SNAP_SAME, "")

add("FINDING-4505", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_i08_doc_idempotent_retry_with_new_fix", "retry with new fix 422 idempotency_key_reused; same body 201 replayed; edit + new key = second row", "harness/I/test_agenti_probes.py"),
    probe("pr15", P15, "test_i08_doc_idempotent_retry_with_new_fix", "identical on #11-#15", "harness/I/test_agenti_probes.py"),
    code(MAIN, "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintViewModels.kt", "385, 466, 470-497", "key kept across retries while a fresh fix is taken (unchanged since baseline)"),
], False, SNAP_SAME, "Android-side fix recommended by the baseline; backend unchanged.", scope="shared with A/F")

add("FINDING-4506", "STILL VALID", "ALREADY RESOLVED", "PR #11", [
    probe("main", MAIN, "test_i10_doc_unhandled_error_log_content", "500 log record contains SQL parameters, tip title, body, label, user id and snapped coordinate", "harness/I/test_agenti_probes.py"),
    probe("pr11", P11, "test_i10_doc_unhandled_error_log_content", "log_has_sql_parameters=false, no title/body/label/user id/coordinate; identical on #13-#15", "harness/I/test_agenti_probes.py"),
    code(P15, "backend/app/core/db.py", "64, 115", "create_async_engine(..., hide_parameters=True); timeout errors re-raised with hide_parameters=True"),
], False, SNAP_SAME, "Acceptance criterion met on #11-#15. JsonFormatter.REDACT_KEYS is still unused (cleanup, not a privacy leak in this probe).")

add("FINDING-4507", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_i03_suspended_account", "API 403 account_suspended; refresh 401 account_suspended; new Google sign-in 200 signed_in", "harness/I/test_agenti_probes.py"),
    probe("pr15", P15, "test_i03_suspended_account", "identical on #11-#15", "harness/I/test_agenti_probes.py"),
    diffstat("backend/app/domains/auth/service.py", "no change on any increment"),
], False, SNAP_SAME, "")

add("FINDING-4511", "STILL VALID", "ALREADY RESOLVED", "PR #11", [
    {"ref": MAIN, "path": "harness/I/nodb_probes.py", "lines": "n1", "command": "bash scratch/B/run_probes.sh main 63bcb0e (nodb step, database URL on a closed port)", "result": "GET /me, /destinations/{id}, /explore = 500 internal_error, no X-Request-ID/X-ROVA-Mode/Retry-After; log mentions DB host:port 3 times"},
    {"ref": P11, "path": "harness/I/nodb_probes.py", "lines": "n1", "command": "bash scratch/B/run_probes.sh pr11 0159176 (nodb step)", "result": "503 database_unavailable with Retry-After 5, X-Request-ID and X-ROVA-Mode; log mentions DB host:port 0 times; identical on #13-#15"},
    code(P15, "backend/app/core/errors.py", "115-125", "OperationalError/InterfaceError/DisconnectionError -> 503 database_unavailable, Retry-After 5"),
    suite(P15, "pr15", "backend/tests/test_db_outage.py", "6 passed on #11-#15"),
], False, SNAP_SAME, "#11 report keeps a residual (DEF-13/14): a stalled database hit during pool pre-ping can still answer 500 after ~27 s. #13 adds pool/idle-transaction bounds. Deployment health check must use /readyz (not deployed).")

add("FINDING-4513", "STILL VALID", "STILL VALID", "none", [
    probe("main", MAIN, "test_i09_doc_in_progress_idempotency_key", "two retries 409 idempotency_in_progress, Retry-After absent", "harness/I/test_agenti_probes.py"),
    probe("pr15", P15, "test_i09_doc_in_progress_idempotency_key", "identical on #11-#15", "harness/I/test_agenti_probes.py"),
    code(P15, "backend/app/core/idempotency.py", "73", "409 with no expiry of in-progress rows"),
], False, SNAP_SAME, "")

add("FINDING-5501", "STILL VALID", "STILL VALID", "n/a", [
    code(MAIN, "android/feature/plus/src/main/kotlin/com/rova/feature/plus/PlusViewModels.kt", "36", "PLUS_FEATURES = CROWD_PREDICTIONS, HIDDEN_GEMS, TERRAIN_3D (unchanged since baseline)"),
    diffstat("backend/app/domains/billing/service.py", "no change on any increment"),
], False, SNAP_SAME, "Product decision; depends on FINDING-1003 (still valid) and FINDING-506 (A). Hidden Gems remains UNDER DEVELOPMENT - INTENTIONALLY DEFERRED and is not counted.")

json.dump(F, open(f"{D}/finding_evidence.json", "w"), indent=1)

# ------------------------------------------------------------------ new candidates (29-field schema)
N = [
    {
        "id": "NEW-B-001",
        "title": "Merging PR #14 or #15 into main leaves Android contract checks failing: pin still 0.12.0 and QuietAlternativeDto lacks primary_photo",
        "affectedFeature": ["FEAT-009 Quiet Nearby (contract conformance)", "Android build and unit tests"],
        "affectedJourney": ["Release engineering: merge of the backend stack with android/ui-refresh"],
        "layer": ["contract", "android-data", "test"],
        "severity": "P2",
        "confidence": "CONFIRMED",
        "verificationStatus": "AUTOMATED TEST VERIFIED",
        "paths": ["android/contract/CONTRACT_PIN", "contracts/openapi.yaml",
                  "android/core/network/src/test/kotlin/com/rova/core/network/contract/ContractConformanceTest.kt",
                  "android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/VerifyContractPinTask.kt",
                  "android/core/network/build.gradle.kts",
                  "docs/backend/PR_STACK_REVIEW_2026-12-30.md"],
        "lineNumbers": [
            {"path": "android/contract/CONTRACT_PIN", "start": 5, "end": 6, "ref": "68cbe70 and merged tree 30e4a3c9"},
            {"path": "android/core/network/src/test/kotlin/com/rova/core/network/contract/ContractConformanceTest.kt", "start": 32, "end": 33, "ref": "merged tree 30e4a3c9 (from #11: assertEquals(\"0.12.0\", contract.version)); requestAndResponseDtosMatchTheirSchemas at line 91"},
            {"path": "android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/VerifyContractPinTask.kt", "start": 55, "end": 73, "ref": "63bcb0e"},
            {"path": "android/core/network/build.gradle.kts", "start": 35, "end": 47, "ref": "63bcb0e (check and every Test task depend on verifyContractPin)"},
            {"path": "docs/backend/PR_STACK_REVIEW_2026-12-30.md", "start": 17, "end": 26, "ref": "68cbe70"},
        ],
        "symbol": ["VerifyContractPinTask.verify", "ContractConformanceTest.pinnedContractIsCanonical060",
                   "ContractConformanceTest.requestAndResponseDtosMatchTheirSchemas", "QuietAlternativeDto"],
        "expectedBehaviour": "After the stack is merged, the Android build's contract pin check and contract unit tests pass, or the merge plan lists every Android change needed to make them pass.",
        "observedBehaviour": "#14 (0.13.0) and #15 (0.14.0) change contracts/openapi.yaml but keep CONTRACT_PIN at 0.12.0/4a1a37e3. git merge-tree of main with #14 or #15 is textually clean, and the merged tree pins 0.12.0 against contract 0.14.0 (sha a7aabd87). The baseline Kotlin harness, run on Android sources of the merged trees (main+#14 tree 99684dba, main+#15 tree 30e4a3c9), fails 2 of 62 tests: ContractConformanceTest.pinnedContractIsCanonical060 (expected 0.12.0, was 0.13.0/0.14.0) and requestAndResponseDtosMatchTheirSchemas ('QuietAlternative.primary_photo: schema property missing from DTO'). main+#11 (tree 117da944): 62 tests, 0 failures. verifyContractPin (a dependency of every core:network Test task and of check) would also fail; it was not executed (needs the Android Gradle build, no SDK) but its comparison logic is deterministic. The stack's own plan (PR_STACK_REVIEW §1) mentions only a one-file pin update, not the DTO field.",
        "rootCause": "Backend PRs bump the published contract without the Android re-pin, and Android's conformance test requires every schema property to exist in the DTO, so an additive field still needs an Android change.",
        "userImpact": "None at runtime (Android decodes 0.14.0 responses: 144 captures, identical outcomes to 0.11.0). Developers cannot build or test Android after merging #14/#15 until the pin, test assertion and DTO are updated.",
        "technicalImpact": "Android check/test tasks fail on the integrated tree; blocks the Android lane's CI-equivalent verification of Baseline B.",
        "dataIntegrityImpact": "NONE",
        "performanceImpact": "NONE",
        "infraCostImpact": "NONE",
        "dependencies": ["FINDING-2500 (Quiet Nearby alternatives without photo attribution; #14 adds primary_photo on the backend)"],
        "recommendedResolution": "Merge #14 and #15 together and, in the same change, re-pin android/contract/CONTRACT_PIN to 0.14.0 (a7aabd87...), update ContractConformanceTest's version assertion, and add `@SerialName(\"primary_photo\") val primaryPhoto: PhotoDto? = null` to QuietAlternativeDto (optionally consume it to resolve FINDING-2500).",
        "alternativeResolution": "Merge only #11 and #13 first (contract 0.12.0, Android-consistent), and hold #14/#15 until the Android re-pin change is ready.",
        "recommendedOwner": "android",
        "regressionTests": ["./gradlew :core:network:verifyContractPin :core:network:testDebugUnitTest on the merged tree",
                            "ContractConformanceTest passes with contract 0.14.0"],
        "acceptanceCriteria": ["verifyContractPin passes on the integrated tree", "ContractConformanceTest 0 failures with 0.14.0"],
        "complexity": "S",
        "blocksSeeding": False,
        "blocksIntegration": True,
        "blocksLaunch": False,
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH", "baseline": "B"},
        "revisionHistory": [{"round": 0, "by": "B (differential)", "change": "created", "reason": "Investigation B merge analysis and harness run"}],
    },
    {
        "id": "NEW-B-002",
        "title": "With backend 0.12.0+ and an Android build from main, presence events after a location withdrawal and re-grant are silently answered 'stale' and never count",
        "affectedFeature": ["Venue presence / crowd contribution"],
        "affectedJourney": ["Withdraw crowd contribution, grant again, visit a venue"],
        "layer": ["contract", "android-data", "backend-service"],
        "severity": "P3",
        "confidence": "HIGH CONFIDENCE",
        "verificationStatus": "STATICALLY VERIFIED",
        "paths": ["backend/app/domains/crowds/presence.py", "backend/app/domains/users/location.py",
                  "backend/migrations/versions/20261229_0014_consent_generation.py",
                  "android/core/network/src/main/kotlin/com/rova/core/network/dto/PresenceDtos.kt",
                  "docs/validation/SPRINT4_5_DEFECT_RESOLUTION_REPORT.md"],
        "lineNumbers": [
            {"path": "backend/app/domains/crowds/presence.py", "start": 82, "end": 86, "ref": "0159176 (obsolete = (event.consent_generation or 1) != authorization.consent_generation)"},
            {"path": "backend/app/domains/users/location.py", "start": 247, "end": 253, "ref": "0159176 (generation + 1 on withdrawal)"},
            {"path": "backend/migrations/versions/20261229_0014_consent_generation.py", "start": 15, "end": 16, "ref": "0159176 (withdrawn accounts start at generation 2)"},
            {"path": "android/core/network/src/main/kotlin/com/rova/core/network/dto/PresenceDtos.kt", "start": 124, "end": 131, "ref": "63bcb0e (PresenceEventInDto has no consent_generation)"},
            {"path": "docs/validation/SPRINT4_5_DEFECT_RESOLUTION_REPORT.md", "start": 38, "end": 38, "ref": "0159176 (DEF-04 limitation)"},
        ],
        "symbol": ["presence.ingest", "location.set_authorization", "PresenceEventInDto"],
        "expectedBehaviour": "Every Android build that talks to the deployed backend stamps presence events with the consent generation, or the backend tells the client it must.",
        "observedBehaviour": "#11 makes the server treat an omitted consent_generation as 1 and answer 200 'stale' (not counted) when it differs from the account's generation, which moves on every withdrawal; migration 0014 sets generation 2 for accounts withdrawn at migration time. Android on main (63bcb0e) has no consent_generation anywhere (git grep: 0 hits); the Android support is in #11 commit c1483b4 (auto-merges cleanly into main). So Baseline B as defined (Android main + backend 68cbe70) silently drops contributions of every account that ever withdrew. The #11 report lists this as a DEF-04 limitation ('deploy the server before the app'). Not exercised at runtime by B.",
        "rootCause": "The compatibility rule (omitted = 1) only works for clients that never withdrew; the Android half of the change lives on the backend PR branch, not on main.",
        "userImpact": "Users who withdrew and re-granted contribution see no error, but their visits never count toward crowd data.",
        "technicalImpact": "Silent loss of opted-in contribution data under Baseline B if the Android build lacks c1483b4.",
        "dataIntegrityImpact": "LOW: contributions discarded, nothing corrupted",
        "performanceImpact": "NONE",
        "infraCostImpact": "NONE",
        "dependencies": ["NEW-B-001 (merge sequence)", "FINDING-4500"],
        "recommendedResolution": "Ship the #11 Android presence changes (c1483b4) in the same integration as backend 0.12.0+, and release the app build before or with the backend, as the stack review requires.",
        "alternativeResolution": "Backend: answer a distinct result (e.g. 'consent_generation_required') for omitted generations on accounts with generation > 1 so clients can detect it.",
        "recommendedOwner": "android",
        "regressionTests": ["Android presence test: withdraw, re-grant, event carries the new generation and is 'recorded'",
                            "Backend: omitted generation on a generation-2 account is answered as documented"],
        "acceptanceCriteria": ["No presence event from the integrated Android build is answered 'stale' solely because consent_generation is missing"],
        "complexity": "S",
        "blocksSeeding": False,
        "blocksIntegration": False,
        "blocksLaunch": False,
        "tags": {"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH", "baseline": "B"},
        "revisionHistory": [{"round": 0, "by": "B (differential)", "change": "created", "reason": "Investigation B contract 0.12.0 review"}],
    },
]
json.dump(N, open(f"{D}/new_findings_candidates.json", "w"), indent=1)

from collections import Counter
print(len(F), Counter(x["baseline_a_classification"] for x in F), Counter(x["baseline_b_classification"] for x in F))
print(Counter(x["resolution_location"] for x in F), sum(x["stash_dependent"] for x in F))
for n in N:
    assert len([k for k in n if k not in ("tags", "revisionHistory")]) == 29, (n["id"], len(n))
print("new", len(N))
