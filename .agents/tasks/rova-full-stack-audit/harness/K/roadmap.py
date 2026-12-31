#!/usr/bin/env python3
"""Agent K part 2: build the roadmap (spec section 27) from MASTER_FINDINGS.json.

Task text is authored here; affected files, layers, acceptance criteria and
regression tests come from the linked findings. Execution steps are computed so
that no two tasks in one step share a file, both change the API contract or both
add a migration. Run from the worktree root. Documentation only.
"""
import json
import os
import sys

A = "docs/audit/full-stack-integration"
OUT_JSON = f"{A}/13-roadmap/IMPLEMENTATION_BATCHES.json"
OUT_MD = f"{A}/13-roadmap/IMPLEMENTATION_BATCHES.md"
OUT_ROADMAP = f"{A}/IMPLEMENTATION_ROADMAP.md"
SNAPSHOT = "21b66d148f5c474e3d59be78e90ea65ceed542bf"

CONTRACT_FILES = ["contracts/openapi.yaml", "android/contract/CONTRACT_PIN"]

BATCHES = [
    ("B0", "Minimum seeding prerequisites", "Workflow 2 (before any content load)"),
    ("B1", "Initial data population", "Workflow 2 (separate seeding workflow)"),
    ("B2", "API contract decisions and compatibility corrections", "Workflow 3"),
    ("B3", "Missing backend capabilities", "Workflow 3"),
    ("B4", "Missing Android integrations", "Workflow 3"),
    ("B5", "Persistence and database corrections", "Workflow 3"),
    ("B6", "Authentication, privacy and user-specific data", "Workflow 3 and owner"),
    ("B7", "Community, content and media", "Workflow 3"),
    ("B8", "Crowd intelligence and quiet recommendations", "Workflow 3 and owner"),
    ("B9", "Caching, prefetch and network coordination", "Workflow 3"),
    ("B10", "Production placeholders and unbuilt claims", "Workflow 3 and owner"),
    ("B11", "Automated contract tests and CI", "Workflow 3"),
    ("B12", "End-to-end integration verification", "Workflow 4"),
    ("B13", "Physical device and launch validation", "Workflow 4"),
]

TASKS = []


def T(tid, title, findings, objective, user, *, related=(), deps=(), decisions=(), inputs=(),
      backend="None", android="None", db="None", compat="No contract or schema change.",
      rollback="Revert the commit.", files=(), complexity=None, contract=False, migration=False,
      cls=None, acceptance=(), tests=(), kind="change", note=""):
    TASKS.append(dict(
        id=tid, batch=tid.split("-")[0], title=title, findingIds=[f"FINDING-{n}" for n in findings],
        relatedFindingIds=[f"FINDING-{n}" for n in related], objective=objective, userImprovement=user,
        dependencies=list(deps), decisions=list(decisions), externalInputs=list(inputs),
        backendChanges=backend, androidChanges=android, dbChanges=db, compatibility=compat,
        rollback=rollback, extraFiles=list(files), complexity=complexity, contractChange=contract,
        addsMigration=migration, classOverride=cls, extraAcceptance=list(acceptance),
        extraTests=list(tests), kind=kind, note=note))


# ---------------------------------------------------------------- B0
T("B0-0", "Record the seeding decisions: content form and launch areas", [3002],
  "Name the launch areas with a places id or boundary each, and choose the content form (D1).",
  "Content is prepared for the places users are actually in.",
  decisions=["D1", "D2"], kind="decision", compat="Documentation only.", cls="MANDATORY",
  rollback="Revise the recorded decision; nothing is deployed.")
T("B0-1", "Restore the catalogue and timezones in the target environment", [1518],
  "Obtain the private catalogue dump and restore venues, places and timezone parts with stable IDs.",
  "Search and discovery return real places.",
  inputs=["Access to the private catalogue dump", "Target database (B-07 hosting)"],
  kind="operations", db="Data load into an empty target database; no schema change.", cls="MANDATORY",
  compat="Restore refuses a database that already has destinations.",
  rollback="Drop and recreate the target database from backup before the restore.",
  files=["backend/scripts/restore_catalogue.sh", "docs/backend/DATABASE_RESTORE.md", "docs/backend/venues/catalogue_baseline/verify_catalogue.sql"])
T("B0-2", "Enrich existing OSM destinations with descriptions and licensed photos", [3000, 1507],
  "Attach Wikidata descriptions and Commons photos to existing destinations by wikidata= link; never create destinations; dry run with per-area counts.",
  "Destinations in the launch areas show photos and descriptions.",
  related=[3501], deps=["B0-0", "B0-1"], inputs=["Owner approval to enable ROVA_WIKIDATA_INGESTION_ENABLED (live HTTP to free services)"],
  backend="New OSM-aware enrichment mode in the ingestion job (match by wikidata tag, or name and distance, before insert).",
  db="Inserts descriptions and destination_photos rows with a data_sources record; no schema change.",
  rollback="Delete the enrichment data source's rows by (source_id, source_ref) in one transaction.",
  files=["backend/app/domains/discovery/ingestion.py"])
T("B0-3", "Stop publishing unchecked OpenStreetMap hours as verified", [1006],
  "Give OSM hours a distinct 'listed' status and source label; keep 'verified' for checked hours.",
  "Opening status is not presented as more certain than it is.",
  cls="MANDATORY", backend="New hours status in discovery and quiet ranking.", android="Render the new status label.",
  compat="Additive enum value; Android already maps unknown enum values to UNKNOWN. Regenerate the contract and re-pin.",
  contract=True, files=CONTRACT_FILES + ["android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt"])
T("B0-4", "Add account type and content provenance, exposed in the API", [1502],
  "account_type (user, editorial, demo) on users and provenance (source_id, source_ref) on seedable content.",
  "Readers can tell editorial content from traveller content.",
  related=[1504, 508], deps=["B0-0"], decisions=["D1"], cls="CONDITIONAL",
  backend="Expose provenance wherever an author is shown.", db="Additive migration: new columns with safe defaults.",
  compat="Additive columns and response fields; existing rows default to 'user'.",
  contract=True, migration=True, rollback="Downgrade the additive migration before any seeded row exists; after seeding, restore from backup.",
  note="Needed only for content options (b) and (c).")
T("B0-5", "Allow labelled editorial tips without claiming a verified visit", [1503],
  "Permit editorial items to be community-visible with verified=false and give editorial tips their own validity rule.",
  "Editorial tips stay visible without pretending a traveller was there.",
  deps=["B0-4", "B7-1"], decisions=["D1"], cls="CONDITIONAL",
  backend="Visibility and validity rules for editorial items.", db="Additive migration relaxing the community-visibility check for editorial rows only.",
  compat="Traveller items keep the verified-visit requirement.", migration=True,
  rollback="Delete editorial rows, then downgrade the migration.",
  note="Needed only for content option (b). Android labelling (B7-1) must ship first.")
T("B0-6", "Build a live-safe seed command", [1504, 1515],
  "Dry run, environment guard, idempotent upsert by source key, coordinate validation, batch rollback and verification report.",
  "Content loads are repeatable and reversible, so users do not see duplicates or broken places.",
  deps=["B0-4"], decisions=["D1"], cls="CONDITIONAL",
  backend="New command under backend/scripts; never reuse app.demo.seed.", db="Unique (data_source_id, source_ref) on seeded tables if not added by B0-4.",
  migration=True, files=["backend/app/demo/seed.py"],
  rollback="Roll back by data-source batch in one transaction.",
  acceptance=["A second run changes 0 rows", "Dry run writes 0 rows", "The command refuses a database whose mode marker it was not told to target"],
  note="Needed only for content options (b) and (c).")
T("B0-7", "Choose an image host and licence record for ROVA-owned images", [1505, 1016],
  "Object storage or a CDN path with licence fields for editorial images; never the API host disk.",
  "Seeded and user photos do not disappear when a server is replaced.",
  decisions=["D9"], inputs=["Hosting and storage choice"], cls="CONDITIONAL",
  backend="Media storage writes to the configured object store; licence fields for editorial images.",
  db="Additive licence columns if ROVA-owned images are used.", migration=True,
  compat="Existing Commons URLs keep working; media URLs stay absolute.",
  rollback="Keep the local-disk adapter selectable until copies are verified.",
  note="Required before launch for user uploads unless a single backed-up persistent volume is guaranteed (FINDING-1016).")
T("B0-8", "Build and publish offline map packages per launch area", [3003],
  "Run the existing map pipeline for each named area and verify GET /maps/regions.",
  "The Offline Maps tab lists downloadable areas.",
  deps=["B0-0"], kind="operations", cls="MANDATORY", inputs=["pmtiles tooling", "Package storage"],
  files=["backend/scripts/build_region_maps.py", "docs/backend/MAPS_PIPELINE.md"],
  rollback="Unpublish the registry rows for the package.")
T("B0-9", "Publish Terms, Privacy, consent versions and creator terms", [1024],
  "Approve and publish the legal texts and their version identifiers.",
  "Users can read what they agree to before using the app.",
  related=[502, 503, 4500, 5500], decisions=["D6", "D8"], kind="decision", cls="MANDATORY",
  inputs=["Legal texts approved by the owner"], files=["docs/BLOCKERS.md"],
  rollback="Publish a new version; keep earlier versions available.")

# ---------------------------------------------------------------- B1
T("B1-1", "Load catalogue enrichment per launch area (Workflow 2)", [],
  "Apply B0-2 to the target environment area by area, with a database backup first.",
  "First users see populated destinations.",
  related=[3000, 1518], deps=["B0-2", "B0-3"], kind="operations", cls="MANDATORY",
  db="Content rows only.", rollback="Delete by data-source batch or restore the pre-load backup.",
  files=["docs/audit/full-stack-integration/14-handoffs/WORKFLOW_2_DATABASE_SEEDING.md"],
  acceptance=["Per area: share of destinations with a description and a credited photo is reported",
              "0 duplicate destinations", "0 photos without author and licence"],
  tests=["Post-seeding verification report (WORKFLOW_2 section 9)"], complexity="M")
T("B1-2", "Load labelled editorial tips (only if D1 = b)", [],
  "About 5 current tips per area across the 3 categories, from reviewed source files, via the seed command.",
  "Local Awareness is not empty on day one, and the source is visible.",
  related=[1503], deps=["B0-5", "B0-6", "B7-1", "B1-1"], decisions=["D1"], kind="operations", cls="CONDITIONAL",
  db="Editorial rows only.", rollback="Batch rollback by data source.",
  files=["docs/audit/full-stack-integration/14-handoffs/WORKFLOW_2_DATABASE_SEEDING.md"],
  acceptance=["Every item is labelled editorial in the API and on screen", "0 rows written to engagement or crowd tables"],
  complexity="S")
T("B1-3", "Verify each launch area after loading", [],
  "Run the post-seeding checks and the public reads for each area centre with paid providers disabled.",
  "Coverage gaps are found before users see them.",
  related=[3001], deps=["B1-1", "B0-8"], kind="verification", cls="MANDATORY",
  files=["docs/audit/full-stack-integration/14-handoffs/WORKFLOW_2_DATABASE_SEEDING.md"],
  acceptance=["GET /explore, /quiet-nearby?fetch=cache, /destinations/{id} and /maps/regions answer for each area centre",
              "verify_no_demo_data.py passes", "0 BestTime calls"], complexity="S")

# ---------------------------------------------------------------- B2
T("B2-0", "Decide and merge the open branches, then re-check affected findings", [2505],
  "Merge or discard PRs #11, #13, #14 and android/initial in one order, regenerate the contract once and re-pin Android (D12).",
  "Fixes already written are not lost or redone.",
  related=[2500, 2507, 502], decisions=["D12"], kind="decision", contract=True,
  files=CONTRACT_FILES + ["docs/android/CONTRACT_COORDINATION.md", "docs/android/API_CONSUMPTION.md"],
  compat="backend/perf-batch2 pins 0.12.0 against a 0.13.0 contract and must be re-pinned (05-contracts/CONTRACT_DRIFT.md).",
  rollback="Revert the merge commit.", complexity="M", cls="MANDATORY",
  acceptance=["One contract version on the integration branch and in CONTRACT_PIN", "Each finding touched by a merged branch is re-checked and updated"])
T("B2-1", "Fix cursor pagination on the four lists", [1000, 1013],
  "Parse cursor timestamps, reject bad cursors with 400 invalid_cursor and keep response headers on 500.",
  "Saved places, footprints, notifications and referrals load past the first page, including on a new device.",
  backend="Cursor parsing in four handlers; central cursor validation.",
  compat="Cursor strings stay opaque; no contract shape change.")
T("B2-2", "Make error codes and contract declarations match behaviour", [1020, 2507, 2503, 1029],
  "Declare real error responses, optional sign-in security, crowd invariants and distance meaning; regenerate the contract.",
  "Fewer client errors from wrong assumptions about responses.",
  deps=["B2-0"], backend="responses= and security declarations; descriptions.",
  android="Treat a crowd level without valid_until as unavailable.", contract=True, files=CONTRACT_FILES,
  compat="Documentation and declarations only; wire format unchanged.")
T("B2-3", "Return 4xx for bad input and agree field limits", [1014, 1021, 1022, 1516],
  "Reject unknown references, explicit nulls and over-wide bboxes; use one review limit; handle level-less readings.",
  "Clearer errors instead of server failures.",
  deps=["B2-0"], backend="Validation in admin, local awareness, engagement and geo code.", contract=True, files=CONTRACT_FILES,
  compat="Tightens validation; a 1-200 review limit is widened or narrowed consistently with Android.")
T("B2-4", "Return the credited photo on quiet alternatives", [2500],
  "Add QuietAlternative.primary_photo (additive) and use it on Android.",
  "Alternative cards show photos without a follow-up request per card.",
  deps=["B2-0"], backend="Return the Photo object.", android="Map primary_photo; drop the detail fan-out.",
  compat="Additive; keep primary_photo_url as deprecated. Already present on backend/perf-batch2.", contract=True,
  files=CONTRACT_FILES)
T("B2-5", "Validate the public base URL and keep Android error codes", [2502, 2504, 2506],
  "Refuse a localhost or non-https base URL in live mode; keep server codes on NotFound and SessionExpired; compare contract versions.",
  "Photos load in production and users get accurate messages.",
  backend="Start-up validation of ROVA_API_BASE_URL.", android="Error mapping and a version check.",
  compat="Android change is additive.")

# ---------------------------------------------------------------- B3
T("B3-1", "Read one tip or footprint by ID", [526],
  "Add GET by id for tips and community footprints and use it for deep links.",
  "Notification and shared links open the item.",
  deps=["B2-0"], backend="Two read operations with the same visibility rules as the lists.", android="Fetch on cache miss.",
  compat="Additive operations in a new minor contract version.", contract=True, files=CONTRACT_FILES)
T("B3-2", "Search that reaches every match, with nearest first", [1012],
  "Order and offset by the full score (or rank a fixed window once).",
  "Load-more stops repeating results and finds the nearest place.",
  backend="Search query ordering.")
T("B3-3", "Use the area boundary for chosen places", [3502],
  "Filter explore and community footprints by the place boundary; add optional place_id to Quiet Nearby.",
  "Choosing South Goa shows South Goa.",
  deps=["B2-0"], backend="ST_Covers filtering with a radius fallback.", android="Send place_id to Quiet Nearby.",
  compat="Additive parameter.", contract=True, files=CONTRACT_FILES)
T("B3-4", "Give operators a way to moderate, answer support and administer", [1017, 1521],
  "Admin bootstrap, moderation and support handling (script or small tool) and delivery of support requests.",
  "Reports and support requests are handled.",
  decisions=["D9"], backend="Scripts or delivery channel; no new infrastructure required.",
  compat="No public contract change.", complexity="M")
T("B3-5", "Category list and alternative-name search (optional)", [1026],
  "Add GET /categories and search alternative and local-language names.",
  "Places are found by local names.",
  deps=["B2-0"], decisions=["D7"], cls="OPTIONAL", backend="New read operation and indexed name search.",
  db="Index on alternative names.", contract=True, migration=True, files=CONTRACT_FILES,
  compat="Additive.", rollback="Drop the index migration and the route.")

# ---------------------------------------------------------------- B4
T("B4-1", "Let users return to device location and grant it from discovery screens", [500, 501, 4508, 4509],
  "Add 'Use current location', offer 'Allow location' where an area is required and explain each location failure.",
  "Users are not stuck in a chosen area and know why verification fails.",
  android="Search, Explore, location and footprint screens.")
T("B4-2", "Keep search and cards usable when the feed is empty or fails", [2010, 2011],
  "Keep header, search and entry cards outside the feed state; add 'Choose area' to the Quiet Nearby empty state.",
  "Empty states are not dead ends.", android="Explore and Quiet Nearby layout.")
T("B4-3", "Report a community footprint from the app", [539],
  "Add a report action on the community footprint detail using the existing endpoint.",
  "Users can report harmful content (needed for user-generated content).",
  android="Report action and repository call.", compat="Uses the existing flag operation.")
T("B4-4", "Link Terms and Privacy from sign-in, Settings and consent prompts", [502],
  "Make the policy labels open the published documents; review android/initial before re-implementing.",
  "Users can read the terms before agreeing.",
  deps=["B0-9", "B2-0"], decisions=["D8"], android="Links on sign-in, Settings and consent screens.")
T("B4-5", "Add referral-code entry", [2002],
  "Call POST /creators/referrals from a setup step or the Settings/Plus dialog.",
  "An invited user can credit the creator.",
  deps=["B0-9"], decisions=["D6"], related=[5500, 507],
  android="Entry field and repository call.",
  note="Release with B4-7: conversion needs a verified paid purchase (FINDING-5500).")
T("B4-6", "Push notifications: integrate FCM or hide the controls", [505],
  "Register a device token and handle deep links, or remove the permission request and alert toggles.",
  "The app does not promise alerts it cannot send.",
  decisions=["D5"], cls="CONDITIONAL", android="FCM integration or control removal.",
  inputs=["Firebase project (if shipping push)"], complexity="L")
T("B4-7", "ROVA Plus purchase: ship Play Billing or hide purchase entry points", [507, 5501],
  "Decide whether Plus is sold at launch; implement live billing or remove the entry points and claims.",
  "Users are not offered something they cannot buy or use.",
  related=[506, 1003], decisions=["D4"], cls="CONDITIONAL", android="Play Billing channel or gated-entry removal.",
  inputs=["Play Console products (if selling)"], complexity="L",
  files=["android/feature/plus/src/main/res/values/strings.xml"])
T("B4-8", "Sync preferences, permissions and saved places after sign-in", [517, 518, 519],
  "Start DataSync, apply server preferences and report permission revocation on resume.",
  "A second device shows the user's saves and settings.",
  android="Session hook, sync start and permission check.")
T("B4-9", "Show crowd level and distance on saved places", [516],
  "Load cache-mode conditions for saved IDs.", "Saved places help choose where to go.",
  android="Wishlist screen; fetch=cache only (no paid calls).")
T("B4-10", "Decide on Explore destination sections", [510],
  "Keep Explore without destination cards, or approve and render a layout for 'discover'.",
  "Explore shows places if the owner wants it to.",
  decisions=["D7"], cls="CONDITIONAL", android="Explore layout only if approved; no redesign without approval.")

# ---------------------------------------------------------------- B5
T("B5-1", "Keep user data when destinations are deactivated or merged", [1001, 1508],
  "Return footprint destinations regardless of status and repoint saves, alerts and footprints on merge.",
  "A catalogue refresh cannot break a user's footprints or lose saves.",
  backend="Footprint reads; merge repointing in venue upsert.",
  db="Additive merged_into column if recorded.", migration=True,
  compat="Archived destinations are returned in the existing shape.")
T("B5-2", "Do not lose queued offline saves on logout or expiry", [4516],
  "Try a bounded sync first, warn when pending changes remain and replay after the same account signs in.",
  "Offline saves are not silently deleted.", android="Cleanup and sync.")
T("B5-3", "Retry submissions without duplicating or rejecting them", [4505, 4513, 1511],
  "Resend the stored first body with the key; expire abandoned in-progress keys; confirm repeat check-ins are intended.",
  "A retry after a bad connection succeeds once.",
  backend="Abandoned-key handling with Retry-After.", android="Persist and resend the original request body.")
T("B5-4", "Keep unfinished drafts across process death", [532],
  "Persist footprint and tip drafts in SavedStateHandle.", "Typing is not lost when Android kills the app.",
  android="View model state.")
T("B5-5", "Database maintenance: verification, counters, retention, indexes, docs", [1007, 1510, 1513, 1514, 1519, 1520],
  "Verify against the venue polygon, recount after deletion, add retention, document rollback and add missing indexes.",
  "Counts stay correct and check-ins respect venue boundaries.",
  backend="Engagement and housekeeping changes; schema document.", db="Index migration; downgrade fix or documented restore.",
  migration=True, rollback="Drop the new indexes; retention deletes are irreversible, so back up first.")

# ---------------------------------------------------------------- B6
T("B6-1", "Configure and deploy production (owner)", [509, 1018],
  "Supply OAuth client IDs, API host, map tiles, secrets and disclosure version; add a release check for empty keys.",
  "Users can sign in.",
  decisions=["D9", "D10"], inputs=["Hosting", "Google OAuth client", "Final application ID"], kind="operations",
  complexity="L", files=["android/config.template.properties"],
  rollback="Redeploy the previous release; configuration is versioned outside the repository.")
T("B6-2", "Bind every consent to published text and version", [503, 4500, 2501, 537],
  "Server supplies the required version; Android sends the version of the text it showed; block grants until published.",
  "Consent records match what users read.",
  deps=["B0-9", "B2-0"], decisions=["D8"], related=[4515],
  backend="Required policy and disclosure versions; reject mismatches.", android="Send the shown version; setup opt-in decision.",
  compat="Additive fields; old clients sending 'pending-b13' are refused only after publication.",
  contract=True, files=CONTRACT_FILES)
T("B6-3", "Hide background location unless venue presence launches", [4501],
  "Remove the permission from the launch manifest (tools:node=\"remove\") or complete the Play declaration and sign-off.",
  "The app asks only for permissions it is approved to use.",
  decisions=["D9"], android="Manifest or build flag.", compat="No contract change.")
T("B6-4", "Survive transient refresh failures and lost responses", [4502, 4514, 1019],
  "Serve cached and public content on a transient refresh failure; stop blind retry of auth POSTs; add a short refresh grace window.",
  "A network blip does not sign users out or show 'session expired'.",
  backend="Refresh reuse grace window.", android="Token refresh and cached reads.",
  compat="Refresh rotation is kept.")
T("B6-5", "Fix rate limiting behind a proxy", [1011, 4503],
  "Trust only real proxy addresses; key refresh and sign-in limits per session and subject.",
  "Users on shared networks are not blocked, and limits cannot be bypassed.",
  backend="Dockerfile proxy settings and limiter keys.", inputs=["Proxy addresses once hosting is chosen"])
T("B6-6", "Complete export, deletion and suspension handling", [1009, 1509, 4504, 4507, 4510, 1027],
  "Full export, scrubbed support rows and idempotency records, confirmable deletion, refuse suspended sign-in, delete export files, hide dead toggles.",
  "Users get all their data, deletion really deletes, and messages are accurate.",
  deps=["B2-0"], backend="Export, deletion and sign-in changes.", android="Deletion confirmation, export cleanup, settings.",
  compat="Additive; 403 account_suspended at sign-in is a new behaviour.", contract=True, files=CONTRACT_FILES)
T("B6-7", "Keep personal data out of logs and report database outages correctly", [4506, 4511, 4512],
  "Hide SQL parameters, map database errors to 503 with Retry-After and serve cache for captive-portal responses.",
  "Private text and location stay out of logs; outages show cached content.",
  backend="Engine and error handlers.", android="Cached-read failure mapping.",
  compat="503 is already handled by Android as a server error.")
T("B6-8", "Accurate privacy wording for crowd contribution", [4515],
  "Replace 'anonymous' with wording approved with the disclosure text.",
  "Users are told how contribution data is linked.",
  deps=["B6-2"], decisions=["D8"], android="Strings.")

# ---------------------------------------------------------------- B7
T("B7-1", "Label editorial content everywhere an author is shown", [],
  "Render an editorial label from API provenance on tips and footprints.",
  "Editorial content is never read as a traveller's visit.",
  related=[1503, 508], deps=["B0-4"], decisions=["D1"], cls="CONDITIONAL",
  android="Community footprint, Local Awareness and detail views.",
  files=["android/feature/footprints/src/main/res/values/strings.xml",
         "android/core/network/src/main/kotlin/com/rova/core/network/dto/EngagementDtos.kt"],
  compat="Reads an additive field; missing provenance means traveller.",
  acceptance=["An editorial item never shows 'Anonymous traveller' or 'Visited <date>'"],
  tests=["UI test with an editorial and a traveller item"], complexity="S")
T("B7-2", "Community profiles and travel posts (only if D1 = c)", [508],
  "Product decision first; new schema, API, screens and moderation if approved.",
  "Users could browse contributor profiles and posts.",
  deps=["B0-4"], decisions=["D1"], cls="CONDITIONAL", backend="New entities and operations.",
  android="New screens.", db="New tables.", contract=True, migration=True, complexity="XL",
  files=CONTRACT_FILES, compat="Additive; new scope beyond ROVA_UI/KIRO_LOCAL.md.",
  note="Not scheduled unless the owner approves new scope. Not required for launch under option (a).")
T("B7-3", "Remove photos from public access when content is removed", [1501],
  "Mark linked media removed on delete or consent revocation and serve approved media only while visible; purge orphans.",
  "Deleted or unshared photos stop being public.",
  backend="Media visibility and cleanup.", db="None expected.", compat="Removed media returns 404.")
T("B7-4", "Let owners see pending photos and pick common phone photos", [512, 533, 538],
  "Authenticated image loading for the API host, on-device downscale and EXIF orientation, specific error codes.",
  "Uploading a photo works and shows it.", android="Coil fetcher, media picker and photo-book renderer.")
T("B7-5", "Tell free users when Local Awareness is capped", [1023],
  "Apply the cap after the category filter or add limited_by_plan.", "Users know more tips exist.",
  deps=["B2-0"], cls="OPTIONAL", backend="Feed response field.", contract=True, files=CONTRACT_FILES,
  compat="Additive field.")
T("B7-6", "Make referral and points promises match who can earn", [2003, 5502, 5500],
  "Show points and Refer a Friend only to eligible creators, or approve a user-to-user flow.",
  "Users are not promised points they cannot earn.",
  decisions=["D6"], android="Explore card and rewards card copy and visibility.",
  compat="No conversion-rule change without a product decision.")

# ---------------------------------------------------------------- B8
T("B8-1", "Show alternative distance from the right origin", [3500],
  "Label distance_from_origin_m as distance from the hero place; keep user distance only for point requests.",
  "Distances on Quiet Nearby are correct.",
  android="Quiet Nearby screen and mapper.", compat="Android only, no contract change.")
T("B8-2", "Never claim 'quieter than' across incompatible sources", [1004],
  "Allow 'verified_low' only for venue-relative and contributor-sample readings.",
  "Quiet claims are comparable.", backend="Quiet ranking rule.", compat="Same enum values.")
T("B8-3", "Choose the launch crowd source and budget", [1002, 4001, 1010],
  "Decide source, keys, limits and whether anonymous users may trigger paid lookups; enforce the decision.",
  "Crowd levels exist where the app says they do, without draining the budget.",
  deps=["B8-2", "B0-0"], decisions=["D3"], related=[3001, 3503], inputs=["Provider account (if BestTime)"],
  backend="Configuration and, if decided, sign-in requirement for fetch=demand.",
  compat="Requiring sign-in for demand changes behaviour for signed-out users.",
  note="Do not enable the contributor pipeline or a second ROVA source before B8-2.")
T("B8-4", "Honest Quiet Nearby hero without community favourites", [3001],
  "Fallback to the nearest destination or a labelled ROVA pick, loaded with fetch=cache until a budget is approved.",
  "Quiet Nearby is useful for the first users.",
  deps=["B8-1", "B2-0"], decisions=["D3"],
  backend="Fallback selection (and a reference-place field if chosen).", android="Labelled hero.",
  contract=True, files=CONTRACT_FILES, compat="Additive; never shown as a community favourite.")
T("B8-5", "Remove duplicate alternatives and search all candidates", [3501, 1506],
  "Skip same-name candidates within about 300 m; include candidates with current data beyond the nearest 200.",
  "Three different quieter places, including ones farther than the first 200.",
  deps=["B0-2"], backend="Quiet ranking and discovery candidate selection.")
T("B8-6", "Qualify and expire crowd values on screen", [513, 514, 515],
  "Show basis and as-of on Quiet Nearby, expire values on resume and compute open state on device.",
  "Users see how fresh and certain each value is.", android="Crowd views and view models.")
T("B8-7", "Crowd predictions and alerts: feed them or remove the claims", [1003, 1005],
  "Remove prediction and alert claims until a source feeds them, or connect an approved source.",
  "Plus and alerts do not promise what cannot happen.",
  decisions=["D3", "D4"], backend="Entitlements or alert evaluation.",
  android="Copy and controls.", files=["android/feature/plus/src/main/res/values/strings.xml"])
T("B8-8", "Match live-crowd copy to the launch source", [3503],
  "Keep or soften the onboarding and Quiet Nearby promise once D3 is decided.",
  "Copy does not overpromise.", deps=["B8-3"], decisions=["D3"], android="Strings.")

# ---------------------------------------------------------------- B9
T("B9-1", "Render cache first and send one demand request only when needed", [4000, 524],
  "Show the cache-mode result first; send fetch=demand only for an expired or missing value.",
  "Quiet Nearby appears quickly and fewer paid lookups run.",
  android="Quiet Nearby and crowd insight view models.", compat="Server guards unchanged.")
T("B9-2", "Reuse valid cached copies and share requests", [522, 523, 535, 536, 527],
  "Emit fresh cached copies first, share in-flight Explore requests, ask for one hero gem and bounded hero images.",
  "Screens open faster and use less data.",
  deps=["B2-4"], android="Cached reads and screen view models.",
  compat="Keep per-item valid_until checks when reusing responses (risk R7).")
T("B9-3", "Refresh open lists and handle errors", [521, 529, 534],
  "Pull to refresh and resume revalidation; retry actions on search and map errors.",
  "Users can refresh and recover.", android="List and search screens.")
T("B9-4", "Count venue demand by distinct users and align timeout docs", [4002, 4003],
  "Count distinct users for hotness and align the documented provider timeout with code and the Android client.",
  "Paid refresh budget follows real interest.", backend="BestTime demand counter; README.",
  compat="No contract change.")

# ---------------------------------------------------------------- B10
T("B10-1", "Remove the 3D terrain claim and control", [506],
  "Take 3D terrain out of Plus copy and the viewer until built.",
  "Plus does not advertise a missing feature.", decisions=["D4"], android="Strings and viewer control.")
T("B10-2", "Label demo data", [525],
  "Draw the demo ribbon whenever simulated_data is true and keep demo wording.",
  "Demo data cannot be mistaken for real data.", android="App shell and display copy.")
T("B10-3", "Launcher icon and help content", [2015, 2013],
  "Ship the brand launcher icon and either help answers or no topic list.",
  "The store listing and Help screen look finished.",
  inputs=["Brand masters", "Help answers"], android="Resources and Help screen.", backend="Help topics if answered.")
T("B10-4", "Status notes, hard-coded strings and search limit", [2016, 530, 528, 531],
  "Fix the status document, move strings to resources, set the search limit to 80 and decide on an inbox badge.",
  "Small polish; localisation becomes possible.", cls="OPTIONAL", android="Strings and search view model.")
T("B10-5", "Confirm Local Experiences scope", [1025],
  "Remove it from the launch proposition or reverse the exclusion.",
  "The listing promises only what exists.", decisions=["D7"], kind="decision", cls="CONDITIONAL")

# ---------------------------------------------------------------- B11
T("B11-1", "Android CI workflow", [],
  "Run unit tests, lint, verifyExcludedFeatures, verifyContractPin and both debug builds on android/** and contracts/**.",
  "Android regressions are caught before release.",
  deps=["B2-0"], cls="RECOMMENDED", kind="test", inputs=["SDK licence acceptance on the runner"],
  files=[".github/workflows/android.yml (new)"], complexity="M", rollback="Delete the workflow.",
  acceptance=["The workflow runs on a pull request and fails on a failing test"])
T("B11-2", "Cross-stack contract tests", [],
  "Backend writes response fixtures, Android decodes them, Android requests replay against the backend, cursors round-trip.",
  "A contract change that breaks the app fails CI.",
  related=[1000, 2500], deps=["B2-0", "B2-1", "B2-4"], cls="RECOMMENDED", kind="test",
  files=["backend/tests/test_contract.py", "contracts/fixtures (new)",
         "android/core/network/src/test/kotlin/com/rova/core/network/contract"], complexity="M",
  acceptance=["11-testing/CONTRACT_TEST_PLAN.md layers L1-L4 run in CI"],
  tests=["CONTRACT_TEST_PLAN.md section 3 fixtures"])
T("B11-3", "Regression tests with each fix", [],
  "Add the tests listed for every B2-B10 task in the same change as the fix; start with MISSING_TEST_COVERAGE.md section 3.",
  "Fixed defects stay fixed.",
  cls="MANDATORY", kind="test", files=["docs/audit/full-stack-integration/11-testing/MISSING_TEST_COVERAGE.md"],
  complexity="M", acceptance=["Each fixed finding has a test that failed before the fix"],
  note="Cross-cutting: ships inside each task, so it has no execution step of its own.")

# ---------------------------------------------------------------- B12 / B13
T("B12-1", "Run the 24 journeys end to end against staging", [],
  "Execute the section 17 journeys with the built app, the staging backend and the launch-area catalogue.",
  "Core journeys are proven to work.",
  deps=[],
  cls="MANDATORY", kind="verification",
  files=["docs/audit/full-stack-integration/14-handoffs/WORKFLOW_4_FINAL_VALIDATION.md"], complexity="L",
  acceptance=["Each launch journey has PASS, FAIL or BLOCKED with evidence", "No launch journey is FAIL"],
  tests=["WORKFLOW_4 section 2"])
T("B13-1", "Device, performance and launch validation", [],
  "Run the device plan on the Nothing Phone (3a) and collect production-readiness evidence.",
  "The app is smooth and reliable on the target device.",
  deps=["B12-1", "B11-1"], cls="MANDATORY", kind="verification",
  inputs=["Nothing Phone (3a)", "Release-configured build"],
  files=["docs/audit/full-stack-integration/14-handoffs/WORKFLOW_4_FINAL_VALIDATION.md"], complexity="L",
  acceptance=["DEVICE_TEST_REQUIREMENTS.md measurements recorded with build, device and refresh rate",
              "All blocksLaunch findings closed or removed from scope by decision"],
  tests=["WORKFLOW_4 sections 4-7"])

# ---------------------------------------------------------------- derivation
SIZE = {"XS": 0, "S": 1, "M": 2, "L": 3, "XL": 4}


def _class(t, canon):
    if t["classOverride"]:
        return t["classOverride"]
    fs = [canon[f] for f in t["findingIds"]]
    if any(f["blocksLaunch"] is True or f["blocksIntegration"] is True or f["blocksSeeding"] is True
           or f["severity"] == "P1" for f in fs):
        return "MANDATORY"
    return "RECOMMENDED" if any(f["severity"] == "P2" for f in fs) else "OPTIONAL"


def build():
    master = json.load(open(f"{A}/MASTER_FINDINGS.json"))
    canon = {f["id"]: f for f in master["findings"]}
    # B12-1 waits for every mandatory change task (B13 and cross-cutting tests excluded).
    b12 = next(t for t in TASKS if t["id"] == "B12-1")
    b12["dependencies"] = [t["id"] for t in TASKS if t["batch"] not in ("B11", "B12", "B13") and
                           _class(t, {f["id"]: f for f in master["findings"]}) == "MANDATORY"]
    ids = [t["id"] for t in TASKS]
    assert len(ids) == len(set(ids)), "duplicate task id"

    primary = {}
    for t in TASKS:
        for f in t["findingIds"]:
            assert f in canon, f"{t['id']}: {f} is not canonical"
            assert f not in primary, f"{f} in {primary.get(f)} and {t['id']}"
            primary[f] = t["id"]
        for f in t["relatedFindingIds"]:
            assert f in canon, f"{t['id']}: related {f} is not canonical"
        for d in t["dependencies"]:
            assert d in ids, f"{t['id']}: unknown dependency {d}"
    missing = sorted(set(canon) - set(primary))
    assert not missing, f"unassigned findings: {missing}"

    out = []
    for t in TASKS:
        fs = [canon[f] for f in t["findingIds"]]
        files, layers, acc, tests = [], [], [], []
        for f in fs:
            for p in f["paths"]:
                if not p.startswith("docs/audit/"):
                    files.append(p)
            layers += f["layer"] if isinstance(f["layer"], list) else [f["layer"]]
            acc += [f"[{f['id']}] {a}" for a in f["acceptanceCriteria"]]
            tests += [f"[{f['id']}] {a}" for a in f["regressionTests"]]
        files += t.pop("extraFiles")
        for p in files:
            if "(new)" not in p:
                assert os.path.exists(p.split(":")[0]) or p.startswith("docs/audit/"), f"{t['id']}: missing {p}"
        t["affectedFiles"] = sorted(set(files))
        if not layers:
            layers = {"operations": ["infrastructure"], "test": ["test"], "verification": ["test"],
                      "decision": ["product"]}.get(t["kind"], ["android-ui", "android-data"])
        t["layers"] = sorted(set(layers))
        t["acceptanceCriteria"] = acc + t.pop("extraAcceptance")
        t["regressionTests"] = tests + t.pop("extraTests")
        if not t["acceptanceCriteria"]:
            t["acceptanceCriteria"] = [t["objective"]]
        if not t["regressionTests"]:
            t["regressionTests"] = ["Verification is the acceptance criteria (no code change)"]
        if t["complexity"] is None:
            sizes = [f["complexity"] for f in fs if f["complexity"] in SIZE]
            t["complexity"] = max(sizes, key=SIZE.get) if sizes else "S"
        t["launchClass"] = _class(t, canon)
        t.pop("classOverride")
        t["productDecisionRequired"] = bool(t["decisions"])
        out.append(t)
    return master, canon, schedule(out)


def conflicts(a, b):
    why = []
    shared = set(a["affectedFiles"]) & set(b["affectedFiles"])
    shared = {s for s in shared if not s.startswith("docs/audit/")}
    if shared:
        why.append("shared files")
    if a["contractChange"] and b["contractChange"]:
        why.append("both change the contract")
    if a["addsMigration"] and b["addsMigration"]:
        why.append("both add a migration")
    return why


def schedule(tasks):
    """Greedy list scheduling: earliest step after all dependencies with no conflict."""
    rank = {"MANDATORY": 0, "CONDITIONAL": 1, "RECOMMENDED": 2, "OPTIONAL": 3}
    by_id = {t["id"]: t for t in tasks}
    steps, step_of = [], {}
    pending = [t for t in tasks if t["id"] != "B11-3"]
    order = {t["id"]: i for i, t in enumerate(tasks)}
    while pending:
        ready = [t for t in pending if all(d in step_of for d in t["dependencies"])]
        assert ready, "dependency cycle: " + ", ".join(t["id"] for t in pending)
        t = sorted(ready, key=lambda x: (rank[x["launchClass"]], order[x["id"]]))[0]
        s = max([step_of[d] + 1 for d in t["dependencies"]], default=0)
        while s < len(steps) and any(conflicts(t, by_id[o]) for o in steps[s]):
            s += 1
        while s >= len(steps):
            steps.append([])
        steps[s].append(t["id"])
        step_of[t["id"]] = s
        pending.remove(t)
    for t in tasks:
        if t["id"] == "B11-3":
            t["executionStep"], t["parallelWith"], t["parallelSafe"] = None, [], False
            continue
        s = step_of[t["id"]]
        t["executionStep"] = s + 1
        t["parallelWith"] = sorted(o for o in steps[s] if o != t["id"])
        t["parallelSafe"] = bool(t["parallelWith"])
    for s in steps:
        for i, x in enumerate(s):
            for y in s[i + 1:]:
                assert not conflicts(by_id[x], by_id[y]), (x, y)
    return tasks


def cell(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def short(ids):
    return ", ".join(i.replace("FINDING-", "") for i in ids) or "-"


def render(master, canon, tasks):
    steps = {}
    for t in tasks:
        if t["executionStep"]:
            steps.setdefault(t["executionStep"], []).append(t["id"])
    classes = {}
    for t in tasks:
        classes[t["launchClass"]] = classes.get(t["launchClass"], 0) + 1
    json.dump({
        "agent": "K", "snapshotSha": SNAPSHOT, "generator": "TMP/harness/K/roadmap.py",
        "rules": {
            "parallel": "Tasks in one execution step share no affected file, at most one changes the API contract and at most one adds a migration. Affected files are where the finding evidence sits; a fix may touch more, so re-check overlap before running tasks together.",
            "launchClass": {"MANDATORY": "launch, seeding or integration blocker, P1, or required to prove readiness",
                            "CONDITIONAL": "applies only under a product decision",
                            "RECOMMENDED": "P2 quality, privacy or reliability work; not a launch blocker",
                            "OPTIONAL": "P3 or polish"},
            "hiddenGems": "UNDER DEVELOPMENT - INTENTIONALLY DEFERRED; no task completes it. FINDING-536 is a launch-screen request-size fix and changes no Hidden Gems behaviour.",
        },
        "counts": {"tasks": len(tasks), "byLaunchClass": classes, "executionSteps": len(steps),
                   "findingsAssigned": sum(len(t["findingIds"]) for t in tasks)},
        "batches": [{"id": b, "title": n, "workflow": w, "tasks": [t["id"] for t in tasks if t["batch"] == b]} for b, n, w in BATCHES],
        "executionSteps": [{"step": s, "tasks": steps[s]} for s in sorted(steps)],
        "tasks": tasks,
    }, open(OUT_JSON, "w"), indent=1, ensure_ascii=False)

    md = ["# Implementation batches", "",
          f"Snapshot `{SNAPSHOT[:7]}` (`main`). Generated by Agent K from `.agents/tasks/rova-full-stack-audit/harness/K/roadmap.py`. Documentation only: nothing here is implemented.", "",
          "The overview, decision gates and execution order are in [`../IMPLEMENTATION_ROADMAP.md`](../IMPLEMENTATION_ROADMAP.md). `IMPLEMENTATION_BATCHES.json` holds the same tasks.", "",
          "**Affected files** are the files where the linked findings' evidence sits, plus named targets. A fix may touch more. **Hidden Gems** has no task here: it is UNDER DEVELOPMENT — INTENTIONALLY DEFERRED.", ""]
    for b, n, w in BATCHES:
        md += [f"## {b}. {n}", "", f"Run by: {w}.", ""]
        for t in [x for x in tasks if x["batch"] == b]:
            step = t["executionStep"] if t["executionStep"] else "inside each fix task"
            md += [f"### {t['id']} {t['title']}", "",
                   "| Attribute | Value |", "|---|---|",
                   f"| Findings | {', '.join(t['findingIds']) or 'none (see related)'} |",
                   f"| Related findings | {', '.join(t['relatedFindingIds']) or '-'} |",
                   f"| Objective | {cell(t['objective'])} |",
                   f"| User-visible improvement | {cell(t['userImprovement'])} |",
                   f"| Launch class | {t['launchClass']} |",
                   f"| Layers | {', '.join(t['layers'])} |",
                   f"| Depends on | {', '.join(t['dependencies']) or '-'} |",
                   f"| Product decision required | {'yes: ' + ', '.join(t['decisions']) if t['decisions'] else 'no'} |",
                   f"| External inputs | {cell('; '.join(t['externalInputs'])) or '-'} |",
                   f"| Backend changes | {cell(t['backendChanges'])} |",
                   f"| Android changes | {cell(t['androidChanges'])} |",
                   f"| Database changes | {cell(t['dbChanges'])} |",
                   f"| Contract change / migration | {'yes' if t['contractChange'] else 'no'} / {'yes' if t['addsMigration'] else 'no'} |",
                   f"| Compatibility | {cell(t['compatibility'])} |",
                   f"| Rollback | {cell(t['rollback'])} |",
                   f"| Complexity | {t['complexity']} |",
                   f"| Execution step | {step} |",
                   f"| Parallel-safe | {'yes, with ' + ', '.join(t['parallelWith']) if t['parallelSafe'] else 'no other task in its step' if t['executionStep'] else 'ships with each fix'} |"]
            if t["note"]:
                md.append(f"| Note | {cell(t['note'])} |")
            md += ["", "Affected files:", ""]
            md += [f"- `{p}`" for p in t["affectedFiles"]] or ["- none"]
            md += ["", "Acceptance criteria:", ""] + [f"- {a}" for a in t["acceptanceCriteria"]]
            md += ["", "Regression tests:", ""] + [f"- {a}" for a in t["regressionTests"]] + [""]
    open(OUT_MD, "w").write("\n".join(md))

    by_id = {t["id"]: t for t in tasks}
    rm = ["# Implementation roadmap", "",
          f"Snapshot `{SNAPSHOT[:7]}` (`main`). Generated by Agent K (Phase 6). Documentation only: nothing is implemented, seeded or deployed.", "",
          "Full task records: [`13-roadmap/IMPLEMENTATION_BATCHES.md`](13-roadmap/IMPLEMENTATION_BATCHES.md) and `13-roadmap/IMPLEMENTATION_BATCHES.json`.", "",
          "## How to read it", "",
          f"- {len(tasks)} tasks in batches B0 to B13. Each of the {len(canon)} canonical findings belongs to exactly one task.",
          "- Batch numbers group work by theme. **Execution steps** give the order: a task runs after its dependencies, so some B4 to B8 work can start before B2 finishes.",
          "- MANDATORY: blocks launch, seeding or integration, is P1, or is needed to prove readiness. CONDITIONAL: applies only under a product decision. RECOMMENDED: P2 work that does not block launch. OPTIONAL: P3 or polish.",
          "- Steps are logical order, not calendar time. No duration estimate is given.", "",
          "| Launch class | Tasks |", "|---|---|"]
    rm += [f"| {c} | {classes.get(c, 0)} |" for c in ["MANDATORY", "CONDITIONAL", "RECOMMENDED", "OPTIONAL"]]
    rm += ["", "## Decision gates", "",
           "Decisions are described in [`UNRESOLVED_DECISIONS.md`](UNRESOLVED_DECISIONS.md).", "",
           "| Decision | Tasks waiting |", "|---|---|"]
    for d in [f"D{i}" for i in range(1, 13)]:
        waiting = [t["id"] for t in tasks if d in t["decisions"]]
        rm.append(f"| {d} | {', '.join(waiting) or 'none (no task changes)'} |")
    rm += ["", "D11 (minSdk) changes no task: the roadmap keeps minSdk 26 (ADR-A003) until the owner decides otherwise.", "",
           "## Batches", "",
           "| Batch | Content | Run by | Tasks | Mandatory | Findings |", "|---|---|---|---|---|---|"]
    for b, n, w in BATCHES:
        ts = [t for t in tasks if t["batch"] == b]
        rm.append(f"| {b} | {n} | {w} | {', '.join(t['id'] for t in ts)} | {sum(t['launchClass'] == 'MANDATORY' for t in ts)} | {sum(len(t['findingIds']) for t in ts)} |")
    rm += ["", "## Mandatory launch work", "",
           "| Task | Title | Findings | Depends on | Step | Size |", "|---|---|---|---|---|---|"]
    for t in sorted([t for t in tasks if t["launchClass"] == "MANDATORY"], key=lambda x: (x["executionStep"] or 99, x["id"])):
        rm.append(f"| {t['id']} | {cell(t['title'])} | {short(t['findingIds'])} | {', '.join(t['dependencies']) or '-'} | {t['executionStep'] or 'each fix'} | {t['complexity']} |")
    rm += ["", "Conditional tasks become mandatory if the decision keeps the feature. P1 items behind a decision: B0-4 (FINDING-1502), B0-5 (1503), B4-6 (505), B4-7 (507), B7-2 (508). B8-3 (1002), B8-4 (3001) and B8-7 (1003) are listed above and also wait for a decision.", "",
           "## Optional and recommended improvements", "",
           "| Task | Class | Title | Findings |", "|---|---|---|---|"]
    for t in [t for t in tasks if t["launchClass"] in ("RECOMMENDED", "OPTIONAL", "CONDITIONAL")]:
        rm.append(f"| {t['id']} | {t['launchClass']} | {cell(t['title'])} | {short(t['findingIds'])} |")
    rm += ["", "## Execution order and concurrency", "",
           "Tasks in one step can run at the same time: they share no affected file, at most one of them changes the API contract, and at most one adds a migration. Re-check file overlap before starting, because a fix can touch files beyond its evidence.", "",
           "| Step | Tasks that can run together |", "|---|---|"]
    rm += [f"| {s} | {', '.join(steps[s])} |" for s in sorted(steps)]
    rm += ["", "Contract changes are serialised: each regenerates `contracts/openapi.yaml` and re-pins `android/contract/CONTRACT_PIN`, so the next one starts from the merged result. Migrations are serialised to keep one Alembic head.", "",
           "## Order constraints from the review", "",
           "- B8-1 (distance, FINDING-3500) ships before or with the B8-4 fallback hero, which loads with `fetch=cache`.",
           "- B7-1 (editorial label) ships before B0-5 and B1-2 make editorial items visible.",
           "- B0-9 (terms) precedes B4-5 (referral entry); referrals convert only when B4-7 ships billing.",
           "- B8-2 (FINDING-1004) precedes enabling any crowd source in B8-3.", "",
           "## Protected decisions and safeguards", "",
           "- Crowd reads default to `fetch=cache`; `fetch=demand` only for one destination the user opened.",
           "- Keep the PostgreSQL credit ledger, hard caps, shared venue cache, single flight and hourly Quiet Nearby marker.",
           "- Keep the generated contract plus Android pin, additive-only changes within 0.x, and tab state retention on Android.",
           "- No new infrastructure (Redis, Kafka, Celery, Kubernetes, search engines) is required by any task.",
           "- No task uses a paid provider in tests. BestTime stays disabled until D3.", "",
           "## Hidden Gems", "",
           "**UNDER DEVELOPMENT — INTENTIONALLY DEFERRED.** No task completes, removes or changes it. See [`14-handoffs/HIDDEN_GEMS_DEVELOPMENT_STATUS.md`](14-handoffs/HIDDEN_GEMS_DEVELOPMENT_STATUS.md).", ""]
    open(OUT_ROADMAP, "w").write("\n".join(rm))
    print("tasks", len(tasks), classes, "steps", len(steps), "assigned", sum(len(t["findingIds"]) for t in tasks))
    for s in sorted(steps):
        print(s, steps[s])


if __name__ == "__main__":
    os.makedirs(f"{A}/13-roadmap", exist_ok=True)
    render(*build())
