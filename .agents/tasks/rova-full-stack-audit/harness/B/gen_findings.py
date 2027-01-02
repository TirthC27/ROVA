"""Agent B: BACKEND_FINDINGS.json, tests/B.json and NEW_IDS.json."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

WT = Path(__file__).resolve().parents[5]
TMP = WT / ".agents/tasks/rova-full-stack-audit"
AUD = WT / "docs/audit/full-stack-integration/02-backend"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
APP = "backend/app/"
D = APP + "domains/"

F: list[dict] = []


def lr(path, start, end=None):
    return {"path": path, "start": start, "end": end or start}


def f(n, title, feat, journey, layer, sev, conf, ver, lines, symbol, expected, observed, cause, user, tech, data, perf,
      cost, deps, fix, alt, owner, tests, accept, cx, seed, integ, launch, crowd=False, gems=False, scope="LAUNCH"):
    F.append({
        "id": f"FINDING-{n}", "title": title, "affectedFeature": feat, "affectedJourney": journey, "layer": layer,
        "severity": sev, "confidence": conf, "verificationStatus": ver,
        "paths": sorted({x["path"] for x in lines}), "lineNumbers": lines, "symbol": symbol,
        "expectedBehaviour": expected, "observedBehaviour": observed, "rootCause": cause, "userImpact": user,
        "technicalImpact": tech, "dataIntegrityImpact": data, "performanceImpact": perf, "infraCostImpact": cost,
        "dependencies": deps, "recommendedResolution": fix, "alternativeResolution": alt, "recommendedOwner": owner,
        "regressionTests": tests, "acceptanceCriteria": accept, "complexity": cx, "blocksSeeding": seed,
        "blocksIntegration": integ, "blocksLaunch": launch,
        "tags": {"crowd": crowd, "hiddenGems": gems, "launchScope": scope},
        "revisionHistory": [{"round": 0, "by": "B", "change": "created", "reason": "Phase 1 backend audit"}],
    })


RV, SV = "RUNTIME VERIFIED", "STATICALLY VERIFIED"
ENG = D + "engagement/router.py"

f(1000, "Cursor pagination returns HTTP 500 on page 2 for wishlist, my footprints, notifications and creator referrals",
  ["FEAT-015", "FEAT-010", "FEAT-016", "FEAT-021"], ["S17-13", "S17-14", "S17-16", "S17-24"],
  ["backend-api"], "P1", "CONFIRMED", RV,
  [lr(ENG, 85, 94), lr(ENG, 292, 298), lr(D + "notifications/router.py", 80, 86), lr(D + "creators/router.py", 306, 312)],
  ["get_wishlist", "my_footprints", "list_notifications", "referrals"],
  "Following next_cursor returns the next page.",
  "TEST-1010 to TEST-1013: page 1 = 200 with next_cursor; page 2 = 500 internal_error. PostgreSQL error: 'operator does not exist: timestamp with time zone < character varying'. TEST-1014: the rewards ledger, whose cursor is an integer, pages correctly.",
  "The cursor stores the timestamp with isoformat() and the query compares the column with that string (c['t']) without datetime.fromisoformat(), which local_awareness.py does. asyncpg binds it as varchar.",
  "Users with more saved places than the page size (default 50), footprints (20), notifications (30) or referrals (30) cannot load the rest; wishlist sync of a long list fails.",
  "Four list endpoints fail deterministically; no existing test follows their cursor.",
  "No corruption. Offline sync can stay partial.", "NONE", "NONE", [],
  "Parse cursor timestamps with datetime.fromisoformat and reject bad values with 400 invalid_cursor, in the four handlers.",
  "Shared cursor helper that types and validates each field.", "backend",
  ["Follow next_cursor to the end for all four endpoints with more rows than limit", "Wishlist `since` sync across two pages"],
  ["Every page returns 200", "Union of pages equals the full set with no duplicates"], "S", False, True, True)

f(1001, "GET /footprints fails permanently for a user once any visited destination is deactivated",
  ["FEAT-010"], ["S17-14", "S17-24"], ["backend-api", "database"], "P1", "CONFIRMED", RV,
  [lr(ENG, 62, 67), lr(ENG, 182), lr(D + "discovery/venues/upsert.py", 378, 388)],
  ["_footprint_out", "_summaries"],
  "A user's history stays readable when the catalogue changes.",
  "TEST-1015: after setting the visited destination inactive, GET /footprints = 500 (KeyError on the destination id).",
  "_summaries() only returns active destinations; _footprint_out() indexes sums[r.destination_id] without a fallback. The venue refresh marks removed or merged venues inactive and does not move their footprints.",
  "My Footprints stops loading entirely. The Android profile footprint count depends on the same call (to confirm by Agent A).",
  "POST/PATCH responses for such rows would fail the same way.",
  "Footprints on merged venues stay attached to the inactive duplicate.", "NONE", "NONE", [],
  "Return footprint destinations regardless of status (or a minimal archived summary) and re-point footprints and wishlist items to the surviving destination on merge.",
  "Filter out footprints whose destination is inactive (hides user content).", "backend",
  ["List footprints after deactivating one destination", "Venue merge keeps user items visible"],
  ["GET /footprints returns 200 with all entries"], "S", False, False, True)

f(1002, "With default live configuration no destination has a current crowd reading",
  ["FEAT-006", "FEAT-012", "FEAT-005"], ["S17-07", "S17-08", "S17-09", "S17-10", "S17-23"],
  ["backend-service", "external-provider", "infrastructure"], "P1", "HIGH CONFIDENCE", SV,
  [lr(APP + "core/config.py", 79), lr(APP + "core/config.py", 102), lr(APP + "core/config.py", 107, 136), lr(D + "crowds/engine.py", 311, 360)],
  ["Settings.besttime_enabled", "Settings.legacy_coordinate_observations_enabled", "Settings.presence_public_enabled", "conditions_for"],
  "The launch proposition 'understand how crowded a destination is' has a configured data source with enough budget.",
  "The only producers of current readings are: BestTime (disabled by default, keys required, paid), authorized operator sources (none contracted, BLOCKERS B-12), and contributor aggregates (the coordinate route is disabled; venue presence never writes crowd_conditions and is not publicly shown). Lists only read caches, so BestTime data appears only after someone opens a destination. Default budget: 200 credits/month total, 1 credit per live check, 2 per new venue forecast.",
  "Product and safety decisions (Sprint 2/3) left every producer off or budget-capped.",
  "Users see 'unavailable' on nearly every destination; Quiet Nearby cannot say which places are quieter.",
  "Honest 'unavailable' states work, so this is a capability gap and not wrong data.", "NONE", "NONE",
  "Enabling BestTime at launch volume needs a larger paid budget; the 200-credit cap limits spend.",
  ["DEP-1005"], "Product owner decides the launch crowd source and budget (BestTime keys and limits, or an authorized source) before launch; size the budget from expected venue views.",
  "Launch with crowd features clearly labelled unavailable outside a small curated set.", "product-owner",
  ["Staging run with a fake provider showing list/detail crowd states"],
  ["An approved source and budget exist", "Stated share of launch-area destinations shows a reading or a labelled typical week"],
  "M", False, False, True, crowd=True)

f(1003, "Plus crowd predictions are sold as a feature but cannot be produced in live",
  ["FEAT-006", "FEAT-019"], ["S17-07", "S17-09"], ["backend-service"], "P1", "HIGH CONFIDENCE", SV,
  [lr(APP + "workers/tasks.py", 52, 63), lr(D + "crowds/engine.py", 60, 104), lr(D + "crowds/router.py", 76, 90), lr(D + "billing/service.py", 147)],
  ["crowd_train", "train_destination", "ingest_observations", "entitlements_view"],
  "A paid feature can return data after a reasonable history period.",
  "Models train only on crowd_aggregates, written only from crowd_observations, written only by POST /crowds/observations, which is disabled by default (503). Entitlements return features.crowd_predictions=true; the captured Plus call returned unavailable/insufficient_history (TEST-1007). Demo mode produces predictions from simulated data.",
  "Sprint 3 replaced coordinate observations with presence events, which do not feed the prediction pipeline.",
  "Plus subscribers never receive the forecast they paid for.",
  "Training job always finds no rows in live.", "NONE", "NONE", "NONE", ["DEP-1005"],
  "Product decision: remove crowd predictions from Plus entitlements and copy until a history source exists, or feed predictions from an approved source.",
  "Derive a clearly labelled 'typical week' from BestTime for Plus (already free via /crowds/typical-week).", "product-owner",
  ["Entitlement feature list matches producible features in default live config"],
  ["Plus copy and features list only capabilities that can return data"], "M", False, False, True, crowd=True)

f(1004, "Quiet Nearby calls a place 'verified_quieter' by comparing levels that are relative to each venue's own history",
  ["FEAT-006"], ["S17-06", "S17-10"], ["backend-service"], "P2", "HIGH CONFIDENCE", RV,
  [lr(D + "crowds/quiet.py", 87, 104), lr(D + "crowds/engine.py", 106, 157), lr("docs/backend/CROWD_METHODOLOGY.md", 27, 29)],
  ["rank", "aggregate_window"],
  "A quieter claim compares comparable measures.",
  "TEST-1016: origin 'moderate' and alternative 'low', both rova_contributor_sample, returned verification=verified_quieter with text 'Low crowd now vs moderate at your selected place'. The engine defines that level as a percentile of the same venue's last 28 days. The code excludes only provider_live from cross-venue comparison.",
  "The comparability rule treats contributor percentiles like absolute levels.",
  "A busy venue at its own usual low could be recommended as quieter than a small venue at its own moderate.",
  "Ranking and reason text overstate certainty. The existing test test_quiet_nearby_verified_and_unverified asserts this behaviour.",
  "NONE", "NONE", "NONE", [],
  "Treat rova_contributor_sample like provider_live: allow 'verified_low' only, never 'quieter than'. Not reachable by default in live today (FINDING-1002); becomes P0-class if that pipeline is enabled.",
  "Restrict comparisons to authorized_source count/capacity readings.", "backend",
  ["Cross-venue comparison with contributor basis yields verified_low"],
  ["No 'quieter' claim is made from venue-relative levels"], "S", False, False, "UNKNOWN", crowd=True)

f(1005, "Crowd alerts are accepted but never fire from BestTime readings",
  ["FEAT-016", "FEAT-006"], ["S17-07"], ["backend-service"], "P2", "CONFIRMED", RV,
  [lr(D + "crowds/engine.py", 488, 512), lr(D + "crowds/router.py", 574, 614)],
  ["evaluate_alerts", "create_alert"],
  "A subscription fires when the published condition reaches the trigger level.",
  "TEST-1025: GET /crowds/conditions published level=low (basis provider_live) for the subscribed venue; evaluate_alerts created 0 alerts. With no other source configured, no alert can fire.",
  "evaluate_alerts joins the crowd_conditions table only; BestTime readings live in the BestTime cache and are merged at read time.",
  "Users opt in and wait for a notification that will not come.",
  "Alert text also says 'based on recent ROVA contributor data' for any basis.", "NONE", "NONE",
  "Polling BestTime for subscribed venues would cost credits.", ["FINDING-1002"],
  "Hide crowd alerts until a source that feeds them exists, or evaluate cached provider_live readings (no new calls) and say so in the UI.",
  "Keep the feature and refuse subscriptions for venues with no alert-capable source.", "product-owner",
  ["Alert fires from each published basis or subscription is refused"],
  ["Every accepted subscription has a path to fire"], "M", False, False, "UNKNOWN", crowd=True)

f(1006, "Opening hours imported from OpenStreetMap are published as 'verified'",
  ["FEAT-012", "FEAT-006"], ["S17-07", "S17-10"], ["backend-service", "database"], "P2", "HIGH CONFIDENCE", SV,
  [lr(D + "discovery/venues/upsert.py", 211, 212), lr(D + "discovery/venues/upsert.py", 316, 320), lr(D + "discovery/service.py", 224, 248), lr(D + "crowds/quiet.py", 83), lr(D + "crowds/quiet.py", 144, 145)],
  ["_select", "opening_hours", "rank"],
  "'verified' and 'Open now (verified hours)' are used only for hours someone checked.",
  "The venue pipeline sets hours_verified_at=now() for any parsed OSM opening_hours value; the API then returns status=verified, verified_at=import time, and Quiet Nearby uses it to exclude 'closed' places and to add 'Open now (verified hours)'.",
  "Import time is written into the verification timestamp.",
  "Users may trust unchecked community-mapped hours and travel to a closed place, or miss an open one.",
  "The schema description of VenueInfo.opening_hours_raw says OSM hours are unverified, contradicting the status field.",
  "Verification timestamp is not a verification.", "NONE", "NONE", [],
  "Add a distinct status (e.g. 'listed') and source label for OSM hours; keep 'verified' for checked hours. This is a contract change to agree with Android.",
  "Keep the field but change the user-facing wording to 'Hours from OpenStreetMap'.", "product-owner",
  ["Pipeline import yields a non-verified status"], ["No unchecked hours are labelled verified"], "M", False, False, "UNKNOWN")

f(1007, "Footprint location verification ignores the venue boundary polygon",
  ["FEAT-010"], ["S17-14"], ["backend-service"], "P2", "CONFIRMED", RV,
  [lr(ENG, 249, 253)], ["create_footprint"],
  "A visitor inside a mapped venue boundary is location-verified.",
  "TEST-1023: a fix inside the polygon but 600 m from the representative point returned location_verified=false.",
  "Verification is distance to destinations.location <= geofence_radius_m (200 m, 400 m beaches/reserves) + accuracy.",
  "Visitors to large parks, forts, beaches or reserves cannot share a community footprint from much of the site.",
  "Presence uses polygons, footprints do not.", "NONE", "NONE", "NONE", [],
  "Verify against ST_DWithin(boundary, fix, accuracy) when a boundary exists, else the radius.", "NONE", "backend",
  ["Check-in inside polygon far from centroid", "Check-in outside polygon and radius"],
  ["Inside-boundary fixes verify"], "S", False, False, False)

f(1008, "Approved user photos stay publicly downloadable after the footprint or tip is deleted or sharing is revoked",
  ["FEAT-010", "FEAT-009", "FEAT-017"], ["S17-14"], ["backend-api", "backend-service"], "P2", "CONFIRMED", RV,
  [lr(D + "media/router.py", 74, 89), lr(D + "media/service.py", 109, 116), lr(ENG, 340, 358), lr(D + "users/service.py", 98, 112)],
  ["get_photo", "photo_url", "delete_footprint", "set_consent"],
  "Deleting or unsharing content removes public access to its photo.",
  "TEST-1027: after community_sharing was revoked and after the footprint was deleted, an anonymous GET /media/{id} returned 200 with Cache-Control public, max-age=86400.",
  "Access depends only on the media row's moderation status; content deletion never touches the upload. Unattached uploads are never purged. Only account deletion removes files.",
  "A photo the user withdrew remains retrievable by anyone holding its URL.",
  "Orphan files accumulate.", "Orphan media rows and files.", "NONE", "Unbounded storage growth over time.", [],
  "On delete/unshare, remove or privatise the upload; make get_photo require a visible parent for anonymous callers; purge unattached uploads.",
  "NONE", "backend",
  ["Anonymous fetch after delete/unshare returns 404", "Replaced footprint photo is removed"],
  ["Withdrawn photos are not publicly served"], "M", False, False, "UNKNOWN")

f(1009, "Account data export omits reward orders (shipping addresses, book photos) and uploaded photos",
  ["FEAT-017"], [], ["backend-service"], "P2", "CONFIRMED", RV,
  [lr(D + "users/service.py", 136, 206)], ["export_user_data"],
  "The export contains the personal data held for the user.",
  "TEST-1020: export keys are creator_applications, crowd_alerts, entitlements, footprints, local_awareness_reports, notification_preferences, notifications, points_ledger, profile, purchases, support_requests, wishlist. reward_orders, media uploads, votes, reactions, flags and support message bodies are absent.",
  "export_user_data was not extended when rewards and media were added.",
  "An incomplete answer to a data access request (DPDP/GDPR exposure to be judged by the owner).",
  "NONE", "NONE", "NONE", "NONE", [],
  "Add reward orders, media metadata with download links, votes, reactions, flags and support messages.", "NONE",
  "backend", ["Export includes every table with a user foreign key"], ["Export lists all user-linked data"], "S",
  False, False, "UNKNOWN")

f(1010, "Anonymous callers can trigger paid BestTime requests and use up the shared credit budget",
  ["FEAT-006"], ["S17-07"], ["backend-api", "external-provider"], "P2", "CONFIRMED", RV,
  [lr(D + "crowds/router.py", 163, 204), lr(D + "crowds/router.py", 234, 248), lr(D + "crowds/router.py", 470, 510), lr(D + "crowds/besttime/service.py", 588, 601)],
  ["get_conditions", "typical_week", "quiet_nearby", "_abuse_ok"],
  "Spend is attributable and no single anonymous source can deny live data to everyone.",
  "TEST-1024: GET /crowds/conditions?fetch=demand without a token reached the (fake) provider's forecast_new. Limits: 30 triggers/h per IP (bypassable, FINDING-1011), global 50/day and 200/month.",
  "Demand endpoints use optional authentication.",
  "Once the budget is spent, real users get budget_limited until the next day or month.",
  "Hard ledger cap prevents uncontrolled spend.", "NONE", "NONE",
  "Bounded by the ledger (default 200 credits/month); an attacker can consume all of it.", ["FINDING-1011"],
  "Require a signed-in user for fetch=demand (or a much lower anonymous share) once a budget is set. Changes behaviour for signed-out users, so needs product approval.",
  "Keep anonymous access with a separate small anonymous budget bucket.", "product-owner",
  ["Anonymous demand cannot exceed its share"], ["Signed-in users keep access after anonymous abuse"], "S",
  False, False, "UNKNOWN", crowd=True)

f(1011, "Per-IP rate limits can be bypassed with a forged X-Forwarded-For header in the shipped container command",
  ["FEAT-003", "FEAT-006", "FEAT-018"], [], ["infrastructure", "backend-api"], "P2", "HIGH CONFIDENCE", SV,
  [lr("backend/Dockerfile", 20), lr(APP + "core/ratelimit.py", 80, 82)], ["client_ip", "CMD"],
  "The client address used for limits cannot be chosen by the client.",
  "CMD runs uvicorn --proxy-headers --forwarded-allow-ips=*. In uvicorn 0.58.0 (installed from uv.lock), '*' makes ProxyHeadersMiddleware take the first X-Forwarded-For entry, which the client controls. Behaviour not exercised against a running server.",
  "Every peer is trusted as a proxy.",
  "Abuse of sign-in, support and provider-trigger limits.",
  "Limits for /auth/*, /support, /geofences, /crowds/presence reads and BestTime IP triggers are advisory.",
  "Support table spam possible.", "NONE", "Raises provider and storage abuse risk.", ["DEP-1005"],
  "Set --forwarded-allow-ips to the real proxy addresses when hosting is chosen (B-07), or take the address the proxy appends.",
  "Enforce limits at the edge proxy.", "infrastructure",
  ["Spoofed X-Forwarded-For does not change the limit key"], ["Limit key equals the proxy-observed address"], "S",
  False, False, "UNKNOWN")

f(1012, "Search pagination repeats results and can never return the nearest match",
  ["FEAT-008"], ["S17-11"], ["backend-service"], "P2", "CONFIRMED", RV,
  [lr(D + "discovery/service.py", 481, 513), lr(D + "discovery/router.py", 364, 367)], ["search"],
  "Pages partition one stable ranking.",
  "TEST-1018: 5 matching destinations, limit 2: the pages returned 5 rows with only 4 unique; the destination at the user's location (which should rank first) never appeared.",
  "SQL takes the top offset+limit by trigram similarity only; prefix and proximity boosts are applied afterwards and the list is re-sliced, so later pages rank a different candidate set.",
  "Duplicates in results; nearby places missing.", "Ranking differs between pages.", "NONE", "NONE", "NONE", [],
  "Compute the full score in SQL and order/offset by it (or rank a fixed candidate window of 200 once and page inside it).",
  "NONE", "backend", ["Page through results with proximity boost and compare with a single large page"],
  ["No duplicates or omissions across pages"], "S", False, False, False)

f(1013, "Malformed cursors cause HTTP 500, and 500 responses drop the X-ROVA-Mode and X-Request-Id headers",
  ["FEAT-008", "FEAT-012", "FEAT-010", "FEAT-015"], [], ["backend-api"], "P3", "CONFIRMED", RV,
  [lr(D + "discovery/router.py", 241), lr(D + "discovery/router.py", 365), lr(ENG, 413), lr(APP + "core/errors.py", 110, 112), lr(APP + "core/middleware.py", 72, 88)],
  ["decode_cursor", "_unhandled", "RequestContextMiddleware"],
  "Invalid cursors give 400 invalid_cursor; every response carries the documented headers.",
  "TEST-1017: well-formed base64 JSON with wrong keys or types gave 500 on /search, /destinations, /footprints/community and /wishlist; a negative search offset gave 200. The 500 responses had neither header (the request_id is still in the body).",
  "Cursor fields are read without validation; the catch-all exception handler runs outside the request middleware.",
  "Only corrupted or hand-made cursors; a client that requires X-ROVA-Mode would mis-handle every 500.",
  "Error noise.", "NONE", "NONE", "NONE", ["FINDING-1000"],
  "Validate cursor fields centrally; add the headers in the 500 handler.", "NONE", "backend",
  ["Fuzz cursors on all paginated routes"], ["No 500 from cursor input", "500 responses carry both headers"], "S",
  False, False, False)

f(1014, "Unknown references and explicit nulls produce HTTP 500 instead of a 4xx",
  ["FEAT-009", "FEAT-012", "FEAT-020"], [], ["backend-api"], "P3", "CONFIRMED", RV,
  [lr(D + "discovery/local_awareness.py", 249, 263), lr(D + "admin/router.py", 288, 310), lr(D + "admin/router.py", 447, 462)],
  ["create", "update_destination", "grant"],
  "Invalid input is rejected with 404/422.",
  "TEST-1019: POST /local-awareness with an unknown destination_id = 500 (foreign key violation). TEST-1022: admin PATCH {is_hidden_gem:null} = 500 (not-null); grant for an unknown user_id = 500.",
  "References are not checked before insert; optional fields accept null and are written through.",
  "A tip posted from a stale destination fails with a generic error and the client may retry it.",
  "Unhandled exceptions.", "No bad rows stored.", "NONE", "NONE", [],
  "Check destination/user existence and reject explicit null.", "NONE", "backend",
  ["Unknown destination_id returns 404", "Null admin flag returns 422"], ["No 500 for these inputs"], "S", False, False, False)

f(1015, "No backend model for contributor, editorial or demonstration profiles with travel posts",
  ["FEAT-010", "FEAT-014"], ["S17-14", "S17-15", "S17-17", "S17-23"], ["database", "backend-api", "content"],
  "P1", "HIGH CONFIDENCE", SV,
  [lr(D + "users/models.py", 29, 43), lr(D + "users/schemas.py", 90, 105), lr(D + "engagement/models.py", 69), lr(D + "engagement/schemas.py", 72, 86)],
  ["User", "MeUpdate", "Footprint", "CommunityFootprint"],
  "The planned initial population (about 100 profiles with posts and images, clearly labelled) can be represented truthfully.",
  "A user has only display_name. Accounts are created only by Google or demo sign-in. There is no username, avatar, bio, interests, profile type or public profile endpoint. Community content is the anonymous footprint: at most 100 characters of review (200 on edit), one photo, and the database requires location_verified=true for community visibility. No posts, captions beyond that, multiple images, comments, follows or likes exist. Local Awareness tips also require a location-verified signed-in author.",
  "The approved design is anonymous, location-verified footprints (ROVA_UI), not social profiles.",
  "The planned seeded community cannot be shown; seeded footprints would have to claim a verification that never happened.",
  "Workflow 2 cannot import profiles and posts without schema and API work.",
  "Forcing seed data into footprints would fabricate verified visits, which the brief forbids.", "NONE", "NONE", [],
  "Product owner decides what initial content means: (a) editorial destination content (descriptions, licensed photos) without fake travellers, or (b) a labelled editorial/demo content type that is separate from verified footprints (new schema and API).",
  "NONE", "product-owner", ["Seeded content is labelled and never marked location_verified"],
  ["A written decision; if (b), schema, API and labelling exist before seeding"], "L", True, "UNKNOWN", "UNKNOWN")

f(1016, "User photos are written to the API server's local disk even when object storage is configured",
  ["FEAT-010", "FEAT-009"], ["S17-14", "S17-24"], ["infrastructure", "backend-service"], "P2", "HIGH CONFIDENCE", SV,
  [lr(D + "media/service.py", 62, 90), lr(APP + "core/storage.py", 76, 81), lr(APP + "core/config.py", 172, 173)],
  ["store_upload", "local_path"],
  "Uploaded content survives redeploys and is visible from every API instance.",
  "store_upload always writes under ROVA_LOCAL_STORAGE_DIR (default ./var/storage); storage_backend=s3 is used only for map packages. BLOCKERS B-18 records that S3 for media is not built. No production deployment defines a persistent volume.",
  "Media storage not yet built.",
  "Photos can disappear after a redeploy or be missing on some instances.",
  "Limits the API to one instance with a persistent disk.", "Database rows can outlive files.", "NONE",
  "Disk or object storage cost depending on choice.", ["DEP-1007"],
  "Before launch either guarantee a persistent volume with backups (single instance) or add S3/R2 media storage.",
  "NONE", "infrastructure", ["Upload survives container replacement in staging"], ["Documented durable storage for media"],
  "M", "UNKNOWN", False, "UNKNOWN")

f(1017, "Moderation, admin, support and ingestion have no operational path except direct SQL",
  ["FEAT-010", "FEAT-009", "FEAT-018", "FEAT-006"], ["S17-14"], ["backend-api", "infrastructure"], "P2", "HIGH CONFIDENCE", SV,
  [lr(D + "admin/router.py", 1, 40), lr(APP + "core/config.py", 189), lr(APP + "core/models.py", 94, 108), lr(D + "support/router.py", 55, 97)],
  ["admin router", "media_auto_approve", "ServiceApiKey"],
  "Someone can approve photos, read support requests and issue keys on day one.",
  "Photos stay pending (invisible to others) until a reviewer calls the admin API; there is no admin UI. No code creates an admin role outside the demo seed, or a service key at all. Support requests are stored and no endpoint or job reads or emails them.",
  "Internal API only; bootstrap tooling not written.",
  "User photos never appear to others; support messages go unanswered.",
  "Operations depend on manual database access.", "NONE", "NONE", "NONE", [],
  "Define the launch operating procedure: admin bootstrap command, moderation and support handling (script or small tool), key issuance.",
  "Documented SQL runbook.", "infrastructure",
  ["Bootstrap an admin on an empty database and approve a photo"], ["Named owner and documented procedure"], "M",
  "UNKNOWN", False, "UNKNOWN")

f(1018, "Production is not deployed or configured: sign-in, billing, push, secrets and disclosure version are open",
  ["FEAT-003", "FEAT-019", "FEAT-016", "FEAT-004"], ["S17-01", "S17-22"], ["infrastructure", "external-provider"],
  "P1", "CONFIRMED", "DOCUMENTATION ONLY",
  [lr("docs/BLOCKERS.md", 10, 16), lr("docs/BLOCKERS.md", 27), lr(APP + "core/config.py", 245, 296)],
  ["Settings.missing_dependencies"],
  "Live has every configuration needed for core flows.",
  "BLOCKERS B-01 (Google client ID), B-02/B-03 (Play, Pub/Sub), B-04 (FCM), B-05 (secrets), B-06 (contacts), B-07 (hosting, object storage), B-13 (privacy text and disclosure version), B-31 (ODbL database URL) are open. Unconfigured dependencies return 503 *_not_configured by design (TEST-1000 covers this).",
  "Owner actions not yet taken; deployment was out of scope by instruction.",
  "In live no one can sign in, so saved places, footprints, alerts and Plus are unreachable.",
  "No production environment exists to verify against.", "NONE", "NONE", "Hosting, storage and provider costs still to be approved.",
  ["DEP-1001", "DEP-1002", "DEP-1003", "DEP-1004", "DEP-1006"],
  "Owner resolves the listed blockers; verify with GET /internal/admin/diagnostics missing_configuration before launch.",
  "NONE", "product-owner", ["diagnostics.missing_configuration empty for launch features in staging"],
  ["Sign-in, saved places and browsing work in a staging live-mode environment"], "L", False, False, True)

f(1019, "A retried token refresh after a lost response signs the user out",
  ["FEAT-003"], ["S17-21", "S17-22"], ["backend-service", "contract"], "P2", "CONFIRMED", RV,
  [lr(D + "auth/service.py", 84, 108), lr("docs/backend/AUTHENTICATION.md", 41, 49)], ["rotate_refresh"],
  "A network interruption does not end the session.",
  "TEST-1021: the same refresh token sent twice: 200, then 401 refresh_token_reused; the new access token then gets 401 session_revoked. This is the documented single-use rotation.",
  "Reuse detection has no grace window.",
  "Forced re-sign-in on poor connectivity or concurrent refresh.", "Android must serialise refresh calls.", "NONE", "NONE", "NONE", [],
  "Keep rotation; Android serialises refresh. Consider a short grace window returning the same successor token.",
  "Accept the behaviour and document it for Android.", "product-owner",
  ["Retry within the grace window keeps the session", "Reuse after the window revokes"],
  ["Decision recorded"], "S", False, False, False)

f(1020, "OpenAPI error responses do not match the implementation",
  ["FEAT-003", "FEAT-010"], [], ["contract", "backend-api", "docs"], "P3", "CONFIRMED", RV,
  [lr("contracts/openapi.yaml", 1), lr(D + "auth/router.py", 14)], ["responses=E"],
  "Every status a route returns is documented with ErrorResponse.",
  "Six operations (auth/demo, auth/google, auth/refresh, creators/rewards/orders and two admin reward routes) declare FastAPI's HTTPValidationError for 422 while the server returns ErrorResponse. 400 invalid_cursor and several 404/409/503 codes are undeclared (TEST-1007 observed examples). 13 admin responses are untyped objects.",
  "Route responses= maps are incomplete.",
  "None directly.", "Generated clients may mis-parse errors.", "NONE", "NONE", "NONE", [],
  "Complete responses= declarations and regenerate the contract.", "NONE", "contract",
  ["Schema test asserting no HTTPValidationError"], ["Contract lists actual error statuses"], "S", False, False, False)

f(1021, "Footprint review limit differs between create (100) and update (200)",
  ["FEAT-010"], ["S17-14"], ["contract"], "P3", "CONFIRMED", SV,
  [lr(D + "engagement/schemas.py", 38), lr(D + "engagement/schemas.py", 47)], ["FootprintCreate", "FootprintUpdate"],
  "One length rule.", "FootprintCreate.review max_length=100; FootprintUpdate.review max_length=200; column is 200.",
  "Schemas edited separately.", "Text accepted on edit is rejected on create.", "Client validation is ambiguous.", "NONE",
  "NONE", "NONE", [], "Agree one limit and apply it to both.", "NONE", "contract",
  ["Both reject the same length"], ["Single limit in contract"], "S", False, False, False)

f(1022, "Authorized source readings with a visitor count but no capacity are accepted and never published",
  ["FEAT-006"], [], ["backend-service"], "P3", "HIGH CONFIDENCE", SV,
  [lr(D + "crowds/router.py", 655, 660), lr(D + "crowds/engine.py", 171, 178), lr(D + "crowds/engine.py", 224, 240)],
  ["ingest_readings", "_source_level", "refresh_conditions"],
  "A reading counted as accepted affects the published condition or is rejected.",
  "ingest_readings accepts visitor_count without capacity or level; _source_level returns None for it, so refresh_conditions ignores the reading.",
  "Validation and publication rules differ.", "Operator data silently missing.", "Source believes data was published.",
  "Stored but unused rows.", "NONE", "NONE", [], "Require capacity or level, or publish the count with an unknown level.",
  "NONE", "backend", ["Count-only reading is rejected or published"], ["Accepted count equals publishable readings"], "S",
  False, False, False, crowd=True)

f(1023, "Free Local Awareness cap is applied before the category filter with no truncation signal",
  ["FEAT-009"], [], ["backend-api", "contract"], "P3", "HIGH CONFIDENCE", SV,
  [lr(D + "discovery/local_awareness.py", 176, 187)], ["feed"],
  "The client can tell 'no tips' from 'more tips with Plus'.",
  "Free and anonymous callers get only the 5 newest area entries, then category filtering; the response has no flag or total, so a category can look empty while older tips exist. The cap itself is documented.",
  "Intentional paywall without a response field.", "Misleading empty state.", "Client cannot show an accurate message.",
  "NONE", "NONE", "NONE", [], "Add a field such as limited_by_plan to the feed response.",
  "Android always labels the free feed as the latest 5.", "product-owner", ["Free feed exposes the limit"],
  ["Empty category is distinguishable from a capped one"], "S", False, False, False)

f(1024, "'Refer a Friend' has no working path in live: codes exist only for approved creators and applications are refused",
  ["FEAT-021"], ["S17-16"], ["backend-api", "content"], "P2", "CONFIRMED", RV,
  [lr(D + "creators/router.py", 206, 210), lr(D + "creators/service.py", 170, 180), lr("docs/BLOCKERS.md", 31)],
  ["apply", "attach_referral"],
  "A user who opens Refer a Friend can get and share a code, or is told who can.",
  "Referral codes are issued only on creator approval. Until terms are published (B-17) POST /creators/applications returns 503 creator_terms_not_published (observed in TEST-1007), so no code can exist. There is no ordinary user-to-user referral.",
  "Creator-only design plus unpublished terms.", "Referral entry point leads nowhere.", "Referral endpoints unused in live.",
  "NONE", "NONE", "NONE", [], "Publish terms, or hide the referral entry until then; clarify audience (CC-12).",
  "NONE", "product-owner", ["Live-mode application succeeds once terms are set"], ["Entry point matches available behaviour"],
  "S", False, False, "UNKNOWN")

f(1025, "Local Experiences: the audit brief lists it as launch proposition, the approved repository spec excludes it",
  ["FEAT-005"], ["S17-05"], ["docs", "backend-api"], "P3", "CONFIRMED", "DOCUMENTATION ONLY",
  [lr("ROVA_UI/KIRO_LOCAL.md", 28, 31), lr("docs/android/EXCLUDED_FEATURES_CHECKLIST.md", 5), lr("docs/BLOCKERS.md", 41)],
  ["Explicit exclusions"],
  "One agreed launch scope.",
  "No backend route, model or table for Local Experiences. ROVA_UI/KIRO_LOCAL.md forbids building, stubbing or creating APIs for it; Local Awareness replaces the card.",
  "Scope documents disagree.", "None if the repository decision stands.", "NONE", "NONE", "NONE", "NONE", [],
  "Product owner confirms Local Experiences is out of launch scope (and removes it from the launch proposition), or reverses the exclusion.",
  "NONE", "product-owner", [], ["Decision recorded"], "S", False, False, "UNKNOWN", scope="UNKNOWN")

f(1026, "Discovery API has no category list and search ignores alternative and local-language names",
  ["FEAT-008", "FEAT-012"], ["S17-11", "S17-12"], ["backend-api"], "P3", "HIGH CONFIDENCE", SV,
  [lr(D + "discovery/service.py", 481, 505), lr(D + "discovery/router.py", 214, 232)], ["search", "list_destinations"],
  "Clients can build category filters from the server and find venues by common names.",
  "GET /destinations filters by category code but no endpoint lists codes or labels. search() matches lower(name) only, not alt_names or localized_names that the catalogue stores.",
  "Not implemented.", "Hard-coded filter lists; some places cannot be found by the name users know.",
  "Client duplicates server reference data.", "NONE", "NONE", "NONE", [],
  "Add GET /categories and include alternative names in search (indexed).", "Ship a pinned category list in Android.",
  "backend", ["Search by an alt name", "Category list matches table"], ["Filters and search work from server data"],
  "M", False, False, False)

f(1027, "Some notification preferences have no producer and creator rejection sends no notification",
  ["FEAT-016", "FEAT-021"], [], ["backend-service"], "P3", "HIGH CONFIDENCE", SV,
  [lr(D + "notifications/models.py", 56, 58), lr(D + "creators/service.py", 118, 148)], ["NotificationPreferences", "reject"],
  "Every toggle controls something.",
  "Only crowd_alert, creator_application (approval) and creator_reward notifications are created. community_activity and subscription_updates affect nothing.",
  "Producers not implemented.", "Toggles that do nothing.", "NONE", "NONE", "NONE", "NONE", [],
  "Hide the two toggles until producers exist.", "Implement the producers.", "product-owner",
  ["Each visible preference has a producing test"], ["No inert toggles"], "S", False, False, False)

f(1028, "Wishlist returns saved entries with destination=null after a destination is deactivated",
  ["FEAT-015"], ["S17-13"], ["backend-api", "contract"], "P3", "CONFIRMED", RV,
  [lr(ENG, 97, 108), lr(D + "engagement/schemas.py", 17, 21)], ["get_wishlist", "WishlistEntry"],
  "destination is null only for tombstones, as documented.",
  "TEST-1015: saved=true, destination=null for the deactivated destination.",
  "_summaries() drops inactive destinations.", "Blank or missing card; a client assuming non-null may fail (Agent E to check).",
  "Contract violation.", "NONE", "NONE", "NONE", ["FINDING-1001"],
  "Fix together with FINDING-1001 (archived summary), or document the case.", "NONE", "backend",
  ["Wishlist after deactivation"], ["Behaviour matches the contract"], "S", False, "UNKNOWN", False)

f(1029, "Destination distance fields do not mean distance from the user",
  ["FEAT-012"], ["S17-07"], ["contract", "backend-api"], "P3", "CONFIRMED", RV,
  [lr(D + "discovery/router.py", 333, 344), lr(D + "discovery/service.py", 252, 317), lr(D + "discovery/schemas.py", 59)],
  ["get_destination", "destination_detail"],
  "distance_m is from the supplied coordinate, or the client can tell otherwise.",
  "GET /destinations/{id} takes no coordinate: distance_m is null and related[].distance_m is measured from the viewed destination (TEST-1007 capture shows distance_m null on detail).",
  "base_query is centred on the destination for related items.",
  "A client showing related distance_m as 'x km away' from the user would be wrong.", "Client must compute distance itself.",
  "NONE", "NONE", "NONE", [], "Document the meaning, or accept optional lat/lon on detail.", "NONE", "contract",
  ["Contract test for distance semantics"], ["Android labels distances correctly"], "S", False, False, False)

(AUD / "BACKEND_FINDINGS.json").write_text(json.dumps({"agent": "B", "snapshotSha": SHA, "findings": F}, indent=1))

# --- test records -----------------------------------------------------------------------------------------------
H = "bash .agents/tasks/rova-full-stack-audit/tools/audit_run.sh B"
ENV = "Kiro cloud sandbox; Python 3.12.13; PostgreSQL 16 + PostGIS 3.4; external providers disabled by the harness; disposable database rova_audit_b on 127.0.0.1:55432"
SYN = "Synthetic fixtures from backend/tests and the Agent B probe file; no real data"
T: list[dict] = []


def t(n, purpose, cmd, expected, actual, status, evidence, data=SYN, env=ENV, deps=("backend/uv.lock", "PostGIS")):
    T.append({"testId": f"TEST-{n}", "purpose": purpose, "command": cmd, "environment": env, "dependencies": list(deps),
              "testDataSource": data, "expected": expected, "actual": actual, "status": status, "evidence": evidence})


t(1000, "Existing backend unit and integration suite", f"{H} -- pytest -p no:cacheprovider -q -rfEs --junitxml=$AUDIT_TMP/B/pytest_junit.xml",
  "All selected tests pass", "545 selected: 540 passed, 5 skipped, 2 deselected, 0 failed (123.6 s)", "PASS",
  "TMP/B/pytest_full.log, TMP/B/pytest_junit.xml")
t(1001, "Catalogue validation tests (5 skipped inside TEST-1000)", "tests/test_catalogue_geofences.py, tests/test_sprint4_5_catalogue.py",
  "Run against a restored venue catalogue", "Skipped: ROVA_CATALOGUE_DATABASE_URL not set and the dump is not available", "BLOCKED",
  "TMP/B/pytest_full.log skip reasons", data="Restored venue catalogue (not available)")
t(1002, "Deselected perf and live tests", "pytest -m 'perf or live' (not run)", "Out of scope here",
  "2 deselected by pyproject addopts. Live calls external APIs (forbidden); perf belongs to Agent H", "NOT EXECUTED",
  "backend/pyproject.toml addopts")
t(1003, "Lint", f"{H} --no-db -- ruff check --no-cache app tests scripts migrations", "No violations", "All checks passed!", "PASS",
  "Session output", data="None")
t(1004, "Committed OpenAPI contract matches the app", f"{H} --no-db -- python scripts/export_openapi.py --check",
  "Up to date", "contract up to date: 1c0c4f33...68aa openapi.yaml version=0.11.0", "PASS", "Session output", data="None")
t(1005, "Route documentation matches the app", f"{H} --no-db -- python scripts/gen_api_docs.py --check", "Up to date",
  "API_ROUTES.md up to date", "PASS", "Session output", data="None")
t(1006, "Enumerate registered routes and generate OpenAPI", f"{H} --no-db -- python TMP/harness/B/dump_app.py",
  "Route list and schema produced without starting lifespan or workers", "115 APIRoutes (113 in schema), 3 framework routes",
  "PASS", "TMP/B/routes.json, TMP/B/openapi.json", data="None")
t(1007, "Capture actual serialized responses for every application route", f"{H} -- bash -c 'cp TMP/harness/B/test_agentb_capture.py tests/ && pytest -q -s tests/test_agentb_capture.py'",
  "Every route answers", "1 passed; 139 requests captured; 115/115 routes exercised (first two attempts stopped on harness fixture errors: an e-mail domain rejected by EmailStr)",
  "PASS", "TMP/B/captured.json, TMP/B/capture.log")

PROBE = f"{H} -- bash -c 'cp TMP/harness/B/test_agentb_probes.py tests/ && pytest -q tests/test_agentb_probes.py -k <probe>'"
LOG = "TMP/B/probe_results.jsonl, TMP/B/probes.log"
for n, name, expected, actual, status in [
    (1010, "p01 wishlist page 2", "200", "page1 200, page2 500", "FAIL"),
    (1011, "p02 my footprints page 2", "200", "page1 200, page2 500", "FAIL"),
    (1012, "p03 notifications page 2", "200", "page1 200, page2 500", "FAIL"),
    (1013, "p04 creator referrals page 2", "200", "page1 200, page2 500", "FAIL"),
    (1014, "p05 rewards ledger page 2 (control)", "200", "page1 200, page2 200", "PASS"),
    (1015, "p07 lists after destination deactivated", "GET /footprints 200", "footprints 500; wishlist 200 with destination null", "FAIL"),
    (1016, "p09 cross-venue relative comparison", "no verified_quieter", "verified_quieter", "FAIL"),
    (1017, "p10 malformed cursors (5 cases)", "400 on each", "500, 200 (negative offset), 500, 500, 500", "FAIL"),
    (1018, "p11 search pagination", "5 unique results over pages", "5 rows, 4 unique, nearest never returned", "FAIL"),
    (1019, "p14 tip with unknown destination_id", "4xx", "500", "FAIL"),
    (1020, "p15 data export completeness", "reward orders and media present", "both absent", "FAIL"),
    (1021, "p16 refresh token sent twice (documents behaviour)", "401 then session revoked", "200, 401 refresh_token_reused, 401 session_revoked", "PASS"),
    (1022, "p17 admin invalid input", "4xx", "500 and 500", "FAIL"),
    (1023, "p18 footprint inside venue polygon", "location_verified true", "false", "FAIL"),
    (1024, "p19 anonymous fetch=demand reaches provider (documents behaviour; fake provider)", "200 and one fake call", "200, forecast_new called once (first run failed because the fixture lacked a locality)", "PASS"),
    (1025, "p20 alert from provider_live reading", "1 alert", "level low published, 0 alerts (first run failed on a wrong table name in the probe)", "FAIL"),
    (1026, "p21 legacy observation route default", "disabled", "disabled", "PASS"),
    (1027, "p22 photo access after unshare and delete", "404, 404", "200, 200", "FAIL"),
    (1028, "p23 creator with referrals deletes account (control)", "200", "200", "PASS"),
]:
    log = {1024: "TMP/B/probes_p19_p20.log", 1025: "TMP/B/probes_p19_p20.log", 1027: "TMP/B/probes_p22_p23.log", 1028: "TMP/B/probes_p22_p23.log"}.get(n, "TMP/B/probes.log")
    t(n, f"Audit probe {name}", PROBE.replace("<probe>", name.split()[0]), expected, actual, status, f"TMP/B/probe_results.jsonl, {log}")
t(1030, "Real external integrations (Google, Play, Pub/Sub, FCM, BestTime, S3/R2) and Redis rate-limit store", "-",
  "Verified against the real service", "Not run: paid or credentialed providers are forbidden; no Redis server", "BLOCKED",
  "00-preflight/ENVIRONMENT_CAPABILITIES.md", data="-")
(TMP / "tests").mkdir(exist_ok=True)
(TMP / "tests/B.json").write_text(json.dumps({"agent": "B", "snapshotSha": SHA, "tests": T}, indent=1))

# --- ids --------------------------------------------------------------------------------------------------------
DEPS = ["PostgreSQL/PostGIS", "Google JWKS (sign-in)", "Google Play Developer API", "Google Pub/Sub RTDN",
        "Firebase Cloud Messaging", "BestTime", "S3-compatible object storage (R2)", "Local filesystem storage",
        "Redis (optional)", "Wikidata SPARQL", "Wikimedia Commons", "OSM Nominatim", "Geofabrik OSM extracts",
        "timezone-boundary-builder", "Protomaps builds + pmtiles CLI", "Mapterhorn terrain"]
# Order above defines DEP-1000...DEP-1015.
issued = json.loads((TMP / "B/ids_api_dto.json").read_text())
issued += [{"id": f"DEP-{1000 + i}", "type": "DEP", "name": n, "sourcePath": "docs/audit/full-stack-integration/02-backend/EXTERNAL_DEPENDENCIES.md"} for i, n in enumerate(DEPS)]
issued += [{"id": x["id"], "type": "FINDING", "name": x["title"], "sourcePath": x["paths"][0]} for x in F]
issued += [{"id": x["testId"], "type": "TEST", "name": x["purpose"], "sourcePath": "TMP/tests/B.json"} for x in T]
(TMP / "B/NEW_IDS.json").write_text(json.dumps({"agent": "B", "issued": issued}, indent=1))

# --- validation ----------------------------------------------------------------------------------------------
keys = set(F[0])
assert all(set(x) == keys for x in F)
bad = []
for x in F:
    for ln in x["lineNumbers"]:
        p = WT / ln["path"]
        if not p.exists() or ln["end"] > len(p.read_text().splitlines()) or ln["start"] > ln["end"]:
            bad.append((x["id"], ln))
    for d in x["dependencies"]:
        if d.startswith("FINDING-") and d not in {y["id"] for y in F}:
            bad.append((x["id"], d))
print("findings", len(F), dict(sorted(Counter(x["severity"] for x in F).items())), "bad refs", bad)
print("tests", len(T), dict(Counter(x["status"] for x in T)))
print("blocks seeding", [x["id"] for x in F if x["blocksSeeding"] is True])
print("blocks launch", [x["id"] for x in F if x["blocksLaunch"] is True])
print("blocks integration", [x["id"] for x in F if x["blocksIntegration"] is True])
