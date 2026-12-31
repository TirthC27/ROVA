"""Agent C: write DATABASE_FINDINGS.json, tests/C.json, C/NEW_IDS.json and the generated database inventory."""

import json
import re
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
TMP = WT / ".agents/tasks/rova-full-stack-audit"
AUD = WT / "docs/audit/full-stack-integration/03-database"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
AUD.mkdir(parents=True, exist_ok=True)

E = "backend/app/domains/engagement/router.py"
S = "backend/app/domains/discovery/service.py"
DR = "backend/app/domains/discovery/router.py"
EM = "backend/app/domains/engagement/models.py"
DM = "backend/app/domains/discovery/models.py"
UM = "backend/app/domains/users/models.py"
US = "backend/app/domains/users/service.py"
CM = "backend/app/core/models.py"
MS = "backend/app/domains/media/service.py"
MR = "backend/app/domains/media/router.py"
LA = "backend/app/domains/discovery/local_awareness.py"
UP = "backend/app/domains/discovery/venues/upsert.py"
M1 = "backend/migrations/versions/20261217_0001_initial_schema.py"
M2 = "backend/migrations/versions/20261217_0002_integrity_and_reference_data.py"
M3 = "backend/migrations/versions/20261217_0003_demo_live_mode_media_uploads.py"


def L(path, start, end=None):
    return {"path": path, "start": start, "end": end or start}


F = []


def finding(n, title, feat, journey, layer, sev, conf, ver, lines, symbol, expected, observed, cause, user, tech, data,
            perf, cost, deps, fix, alt, owner, tests, accept, size, seed, integ, launch, crowd=False, gems=False,
            scope="LAUNCH"):
    F.append({
        "id": f"FINDING-{n}", "title": title, "affectedFeature": feat, "affectedJourney": journey, "layer": layer,
        "severity": sev, "confidence": conf, "verificationStatus": ver,
        "paths": sorted({x["path"] for x in lines}), "lineNumbers": lines, "symbol": symbol,
        "expectedBehaviour": expected, "observedBehaviour": observed, "rootCause": cause, "userImpact": user,
        "technicalImpact": tech, "dataIntegrityImpact": data, "performanceImpact": perf, "infraCostImpact": cost,
        "dependencies": deps, "recommendedResolution": fix, "alternativeResolution": alt, "recommendedOwner": owner,
        "regressionTests": tests, "acceptanceCriteria": accept, "complexity": size, "blocksSeeding": seed,
        "blocksIntegration": integ, "blocksLaunch": launch,
        "tags": {"crowd": crowd, "hiddenGems": gems, "launchScope": scope},
        "revisionHistory": [{"round": 0, "by": "C", "change": "created", "reason": "Phase 1 database audit"}],
    })


finding(1500, "Listing or editing footprints returns HTTP 500 once a destination they reference is deactivated",
        ["FEAT-010", "FEAT-014"], ["S17-14", "S17-13"], ["backend-service", "database"], "P1", "CONFIRMED",
        "RUNTIME VERIFIED", [L(E, 182), L(E, 62, 66), L(S, 125, 137)], ["_footprint_out", "_summaries", "base_query"],
        "A user's footprint history stays readable after a destination is soft-deleted (status inactive).",
        "After PATCH /internal/admin/destinations/{id} {status: inactive}, GET /api/v1/footprints returned 500 (200 "
        "before) and PATCH /api/v1/footprints/{id} returned 500. GET /wishlist and /me/export returned 200. Test "
        "TEST-1507 (probe inactive_destination_reads).",
        "_summaries() loads destinations through base_query(), which filters status='active'; _footprint_out() then "
        "indexes sums[r.destination_id] and raises KeyError.",
        "The whole footprint page fails, not only the affected item. The same code serves every page that contains "
        "such a footprint.",
        "Destinations become inactive through the admin endpoint and through the venue refresh "
        "(inactive_reason 'source_removed' or 'merged'), so this will occur on a maintained catalogue.",
        "No rows are lost; they are unreadable through the API.", "NONE", "NONE", ["TEST-1507"],
        "Load destination summaries for the user's own footprints without the status filter (or return the footprint "
        "with a nullable/flagged destination). Keep community feeds filtered to active destinations.",
        "Repoint user rows to the surviving destination on merge (covers merges only, not removals).", "backend",
        ["Deactivate a destination that has a footprint; list, patch and delete the footprint."],
        ["GET and PATCH /footprints return 200 for footprints at inactive destinations."], "S", False, False, True)

finding(1501, "Photos stay publicly downloadable after their footprint or tip is deleted or sharing consent is revoked",
        ["FEAT-010", "FEAT-009", "FEAT-017"], ["S17-14", "S17-15"], ["backend-service", "database"], "P1",
        "CONFIRMED", "RUNTIME VERIFIED",
        [L(MS, 109, 115), L(MR, 81, 89), L(E, 347, 355), L(US, 99, 110), L(LA, 370, 376)],
        ["photo_url", "get_photo", "delete_footprint", "set_consent"],
        "Deleting content, or withdrawing community_sharing consent, withdraws public access to its photo.",
        "Anonymous GET /api/v1/media/{id} returned 200 after DELETE /footprints/{id} (media row still 'approved'). "
        "After community_sharing was revoked (footprint set private, tip status 'removed') anonymous GET of both "
        "photos returned 200. Tests TEST-1508. Deleting a tip (LocalAwareness remove) also leaves the media row (static).",
        "Access to media depends only on media_uploads.status. No delete, revocation or visibility path changes it, "
        "and no job purges unattached uploads.",
        "A user who deletes a post or stops sharing believes the photo is gone while anyone holding its URL can "
        "still fetch it (the URL was served to anonymous viewers in feeds).",
        "Orphaned media rows and files accumulate.", "Personal photos outlive the content and consent that "
        "justified publishing them until the account is deleted.", "NONE",
        "Orphaned files grow storage on the API host volume.", ["TEST-1508"],
        "On footprint/tip delete and on consent revocation, mark the linked media 'removed' (or delete row and "
        "file); serve approved media publicly only while a visible community item references it; purge uploads never "
        "attached after a grace period.", "Check the referencing row's visibility inside GET /media/{id}.",
        "backend", ["Delete/revoke, then anonymous GET of the photo must 404.", "Owner-private footprint photo."],
        ["No anonymous 200 for a photo whose content is deleted or private."], "M", False, False, True)

finding(1502, "Schema cannot represent the intended initial profiles: no profile fields and no account-type marker",
        ["FEAT-014", "FEAT-004", "FEAT-010"], ["S17-15", "S17-17", "S17-24"], ["database", "content"], "P1",
        "CONFIRMED", "RUNTIME VERIFIED",
        [L(UM, 29, 51), L(UM, 54, 68), L(UM, 92, 105), L(CM, 144, 166),
         L("backend/app/domains/engagement/schemas.py", 72, 86)],
        ["User", "UserPreferences", "AuthIdentity", "MediaUpload", "CommunityFootprint"],
        "Seeding about 100 initial profiles requires fields for what a profile shows and a way to label editorial or "
        "demonstration accounts apart from real contributors (spec sections 4 and 16).",
        "users holds display_name(60), status, market, onboarding_completed_at. No handle, bio, avatar, home "
        "region or account type; travel interest is only travel_theme beach|mountain. auth_identities.provider "
        "accepts only google|demo and live mode refuses demo identities; media purpose 'avatar' is rejected. Users "
        "without an identity can be inserted. Community footprints are anonymous by contract, so a profile is "
        "visible only as the author name on Local Awareness tips. TEST-1509.",
        "The product model has accounts, not public profiles.",
        "Initial profiles would not be visible as people anywhere except tip author names.",
        "No public profile read model or endpoint exists.",
        "Editorial or demonstration accounts would be indistinguishable from real users in the database.", "NONE",
        "NONE", ["TEST-1509"],
        "Product owner decides what a profile is at launch. Minimum prerequisite before seeding: an account_type "
        "(user|editorial|demo) on users, exposed wherever an author is shown; add avatar/bio/handle only if a public "
        "profile is in launch scope.",
        "Do not seed profiles; seed only clearly attributed editorial content on destinations.", "product-owner",
        ["Migration up/down with rows", "Live startup accepts editorial accounts and still refuses demo artefacts."],
        ["Every seeded account is identifiable as editorial or demo in data and UI."], "M", True, False, "UNKNOWN")

finding(1503, "Community content model cannot hold editorial seed content without claiming verified visits",
        ["FEAT-010", "FEAT-009"], ["S17-14", "S17-23", "S17-24"], ["database", "content"], "P1", "CONFIRMED",
        "RUNTIME VERIFIED",
        [L(EM, 41, 76), L(DM, 235, 262), L(LA, 59), L(LA, 271)],
        ["Footprint", "LocalAwarenessReport", "VALIDITY"],
        "Travel posts and community content for initial population can be stored truthfully and stay available.",
        "Community-visible footprints require location_verified=true (ck_footprints_community_requires_verified "
        "rejected an unverified insert, TEST-1509). There is no post entity, title, multiple images, comments, likes "
        "or follows; review is varchar(200). Local Awareness rows carry location_verified and expire "
        "valid_until = now + 30 days (all 13 seeded demo tips expire within 30 days, TEST-1512).",
        "The only public user content types are verified check-ins and short-lived practical tips.",
        "Without new support the community surfaces are empty on day one, or show content falsely marked "
        "'verified'.", "Seeding through current tables forces fabricated verification.",
        "Setting location_verified=true for content with no visit misstates provenance, which the spec forbids.",
        "NONE", "NONE", ["TEST-1509", "TEST-1512"],
        "Decide the initial community content form. Minimum prerequisite: a content provenance column "
        "(user|editorial|demo) that permits non-verified editorial items to be community-visible with "
        "verified=false, and an explicit validity rule for editorial tips.",
        "Populate only destination descriptions and licensed photos, and leave community feeds with honest empty "
        "states.", "product-owner",
        ["Editorial item visible with verified=false", "User items still require verification."],
        ["No seeded row claims a verified visit.", "Seeded content does not silently expire."], "M", True, False,
        "UNKNOWN")

finding(1504, "No seed provenance key or live-safe seeding path for user-type content",
        ["FEAT-010", "FEAT-009", "FEAT-014"], ["S17-23", "S17-24"], ["database", "infrastructure"], "P2",
        "CONFIRMED", "STATICALLY VERIFIED",
        [L("backend/app/demo/seed.py", 127, 140), L("backend/app/core/mode.py", 20, 27), L(EM, 41, 76)],
        ["_check_target", "DEMO_CHECKS"],
        "Seeding is deterministic, idempotent, verifiable and reversible (spec section 16).",
        "destinations, places and destination_photos have (source_id, source_ref) keys. users, footprints, "
        "local_awareness_reports and media_uploads have no source or batch key. The only seed command, app.demo.seed, "
        "truncates tables and refuses non-demo mode; live mode refuses demo artefacts.",
        "Seeding was built for the demo environment only.", "NONE directly.",
        "A re-run cannot detect existing rows; a rollback cannot select seeded rows.",
        "Duplicate or irremovable seed content.", "NONE", "NONE", ["FINDING-1502", "FINDING-1503"],
        "Before seeding, add a provenance/batch key (data_source_id + source_ref, unique) to the content tables the "
        "seed writes, and a dedicated import command with dry run.",
        "Keep a deterministic UUIDv5 manifest outside the database and delete by id.", "database",
        ["Run import twice: no new rows.", "Rollback by batch removes exactly the batch."],
        ["Every seeded row is selectable by batch."], "M", True, False, False)

finding(1505, "No managed storage or licence record for editorial images and user photos",
        ["FEAT-012", "FEAT-010", "FEAT-009"], ["S17-03", "S17-24"], ["database", "infrastructure", "content"], "P2",
        "HIGH CONFIDENCE", "STATICALLY VERIFIED",
        [L(DM, 199, 218), L(CM, 144, 166), L(MS, 62, 90), L("docs/backend/CREDENTIALS_SETUP.md", 96, 98)],
        ["DestinationPhoto", "MediaUpload", "store_upload"],
        "Seed images have a durable home and recorded licence and attribution.",
        "destination_photos stores only external URLs (author, licence, attribution NOT NULL) and no API or command "
        "uploads a curated image; rows come from Wikimedia ingestion or the demo seed. media_uploads has no author, "
        "licence or source column and allows only footprint|local_awareness. User photos are written to the API "
        "host's local directory even when ROVA_STORAGE_BACKEND=s3 (documented: S3 for media not implemented).",
        "Media storage was built for user uploads on a single host.",
        "Seeded or uploaded photos can be lost if the host volume is lost, and curated destination imagery has no "
        "supported route.", "A second API instance would not see files written by the first.",
        "No licence trail for non-destination images.", "NONE", "Volume size and backup needed for media.",
        [], "Decide image hosting for seed content; record provenance for any editorial image; back up the media "
        "volume or implement object storage before running more than one API host.",
        "Use only externally hosted, licensed destination photos for the initial population.", "infrastructure",
        ["Upload, restart/redeploy, fetch."], ["Every seeded image has licence, author and a durable URL."], "M",
        True, False, "UNKNOWN")

finding(1506, "Nearby Favourites, Discover and Quiet Nearby only consider the 200 nearest destinations",
        ["FEAT-005", "FEAT-006"], ["S17-03", "S17-06", "S17-10"], ["backend-service", "database"], "P2", "CONFIRMED",
        "RUNTIME VERIFIED", [L(DR, 110, 112), L("backend/app/domains/crowds/quiet.py", 57), L(S, 416, 444)],
        ["explore", "candidates", "nearby"],
        "Ranking by community signal or crowd covers every destination inside the requested radius.",
        "With 220 destinations about 0 to 1.2 km away and one destination 4,980 m away saved by 4 users "
        "(cohort 3), Explore with radius 25 km returned no favourites and reason insufficient_community_signal "
        "(TEST-1513). Quiet Nearby uses the same nearest-200 query (static).",
        "A distance-ordered LIMIT 200 is applied before ranking.",
        "In dense areas popular or quieter places beyond the nearest 200 never appear and the section can claim "
        "there is no signal.", "Result quality depends on venue density.", "NONE",
        "Raising the limit raises per-request cost.", "NONE", ["TEST-1513"],
        "Select favourite candidates by joining the saves/footprints aggregate within the radius; for Quiet Nearby "
        "add candidates that have current crowd data within the radius.",
        "Raise the cap after measuring venue density per radius in the real catalogue.", "backend",
        ["Favourite beyond 200 nearer venues is returned."], ["Favourites are independent of filler density."], "S",
        False, False, "UNKNOWN", crowd=True)

finding(1507, "Wikidata ingestion run after the OSM catalogue creates duplicate destinations",
        ["FEAT-005", "FEAT-008", "FEAT-012"], ["S17-03", "S17-11"], ["backend-service", "database", "content"], "P2",
        "CONFIRMED", "RUNTIME VERIFIED",
        [L("backend/app/domains/discovery/ingestion.py", 297, 306), L(DM, 67, 147)], ["ingest_bbox"],
        "One real place maps to one destination whatever the import order.",
        "With an OSM destination present, ingest_bbox (mocked HTTP) with a Wikidata item of the same name and "
        "coordinates left 2 active rows (TEST-1514). The demo snapshot also yields 4 same-name pairs within 500 m "
        "(TEST-1512).",
        "Upsert matches only (source_id, source_ref). The OSM pipeline links existing Wikidata rows; the Wikidata "
        "job has no reverse match and the schema has no cross-source identity.",
        "Duplicate cards, search results and quiet alternatives; saves and footprints split across copies.",
        "Duplicates need manual merging once users attach data.", "Split community and crowd signals.", "NONE",
        "NONE", ["TEST-1514"],
        "Keep Wikidata ingestion disabled on databases that hold the OSM catalogue, or match by wikidata tag / "
        "name and distance before insert.", "Post-import duplicate report with manual merge.", "backend",
        ["Ingest the same place in both orders: one active row."], ["No same-name pair within 300 m after import."],
        "M", "UNKNOWN", False, False)

finding(1508, "Deactivated or merged destinations leave saves, alerts and footprints on the dead row",
        ["FEAT-015", "FEAT-006", "FEAT-010"], ["S17-13"], ["database", "backend-service"], "P2", "HIGH CONFIDENCE",
        "STATICALLY VERIFIED", [L(UP, 236, 244), L(UP, 374, 387), L(S, 125, 137)],
        ["write_destinations", "deactivate_missing", "base_query"],
        "When a place is merged into another, the user's saved item, alert and footprints follow it.",
        "No code repoints wishlist_items, crowd_alert_subscriptions, footprints or local_awareness_reports to a "
        "surviving destination, and destinations has no survivor column. Runtime: a saved inactive destination is "
        "returned by GET /wishlist as saved=true with destination=null (TEST-1507); the merge path itself was not "
        "executed.", "Soft deactivation stores a reason but no successor.",
        "Saved places turn into empty entries and alerts stop firing without notice.",
        "User rows reference inactive destinations indefinitely.", "Split history between old and new rows.", "NONE",
        "NONE", ["FINDING-1500", "TEST-1507"],
        "Record merged_into on deactivation and repoint user rows in the same transaction; define UI text for "
        "removed places.", "Return the inactive destination with a 'no longer listed' flag.", "database",
        ["Merge a saved destination and read wishlist, alerts, footprints."],
        ["Saved items resolve to the surviving place."], "M", False, False, False)

finding(1509, "Account deletion keeps support messages with contact email, and cached response bodies for 48 hours",
        ["FEAT-017", "FEAT-018"], [], ["database", "backend-service"], "P2", "CONFIRMED", "RUNTIME VERIFIED",
        [L(US, 209, 216), L(US, 252), L("backend/app/core/idempotency.py", 100, 104),
         L("backend/app/workers/tasks.py", 110, 115)], ["delete_account", "run_idempotent", "housekeeping"],
        "'Permanently delete my account and personal data' removes or anonymises personal free text.",
        "After POST /me/delete: the user's support_requests row remained (user_id NULL, contact_email and message "
        "intact) and the idempotency_keys row scoped to the user still held the footprint response including the "
        "review text (TEST-1510). The docstring lists only purchases, billing events and the audit event as "
        "retained. audit_events also keeps the user UUID (documented).",
        "support_requests uses ON DELETE SET NULL with no scrub; idempotency rows have no user foreign key.",
        "Personal data the user expects to be erased persists (support rows indefinitely).", "NONE",
        "Deletion promise and data inventory disagree.", "NONE", "NONE", ["TEST-1510"],
        "Scrub contact_email/message (or delete) on account deletion, delete idempotency rows with scope=user id, "
        "and add a support retention period.", "Declare support retention in the privacy policy.", "product-owner",
        ["Delete account then query both tables."], ["No personal free text remains, or retention is disclosed."],
        "S", False, False, "UNKNOWN")

finding(1510, "Reaction and vote counters are not recomputed when the reacting account is deleted",
        ["FEAT-010", "FEAT-009", "FEAT-017"], [], ["database", "backend-service"], "P3", "CONFIRMED",
        "RUNTIME VERIFIED", [L(US, 252), L(EM, 79, 85), L(LA, 290, 298)], ["delete_account", "_recount"],
        "Displayed counts equal the number of reaction/vote rows.",
        "After deleting the account that reacted and voted: footprint helpful_count=1 with 0 reaction rows and tip "
        "upvotes=1 with 0 vote rows (TEST-1511).", "Cascade removes rows; denormalised counters are not updated.",
        "Slightly inflated counts.", "Counters drift until another reaction or vote recounts.",
        "Displayed engagement exceeds real engagement.", "NONE", "NONE", ["TEST-1511"],
        "Recount affected footprints and tips inside delete_account.", "Database trigger on delete.", "backend",
        ["Delete a reacting account and compare counters."], ["Counters match rows."], "S", False, False, False)

finding(1511, "Repeated footprint or tip submissions without an Idempotency-Key create duplicate rows",
        ["FEAT-010", "FEAT-009"], ["S17-14", "S17-21"], ["database", "backend-api"], "P3", "CONFIRMED",
        "RUNTIME VERIFIED", [L(E, 234, 279), L(EM, 41, 76)], ["create_footprint", "Footprint"],
        "An accidental resubmission does not create a second public item.",
        "Two identical POST /footprints without the header created 2 rows; with the header, 1 row and a replay "
        "(TEST-1505, TEST-1506). No unique or time-window constraint exists. Android declares createFootprint "
        "@Idempotent; whether a user retry reuses the key was not verified.",
        "Protection relies on the client header only.", "Possible duplicate cards in feeds.", "NONE",
        "Duplicate rows.", "NONE", "NONE", ["TEST-1506"],
        "Confirm the client reuses the key on retry; if repeat check-ins are not intended, add a per "
        "user/destination/time-window guard.", "NONE", "backend",
        ["Retry after timeout yields one row."], ["One row per logical submission."], "S", False, False, False)

finding(1512, "Opening hours parsed from OpenStreetMap are stored and served as 'verified'",
        ["FEAT-012", "FEAT-006"], ["S17-06", "S17-07"], ["database", "backend-service"], "P2", "MEDIUM CONFIDENCE",
        "STATICALLY VERIFIED", [L(UP, 211, 212), L(S, 224, 249), L(DM, 79, 82), L(DM, 98),
                                L("backend/app/domains/crowds/quiet.py", 143, 145)],
        ["_select", "opening_hours"],
        "A 'verified' label and verified_at mean someone or something checked the hours.",
        "The importer sets hours_verified_at=now() whenever the OSM opening_hours tag parses; the API then returns "
        "status 'verified' with that timestamp, and Quiet Nearby shows 'Open now (verified hours)'. "
        "GOA_DATA_VALIDATION.md defines this as strict-subset parsing.", "'Verified' is used for 'parsed'.",
        "Users may travel to a closed place trusting a verified label.",
        "Import time overwrites the meaning of verification time.",
        "Unverified community-map data carries a verification claim.", "NONE", "NONE", [],
        "Product owner decides the label; if kept, expose source and source age (source_updated_at) and avoid the "
        "word 'verified' for unchecked OSM values.", "Keep behaviour and disclose the definition in the UI.",
        "product-owner", ["Imported OSM hours carry the agreed status."],
        ["Label matches the actual verification performed."], "S", False, False, "UNKNOWN", crowd=True)

finding(1513, "No retention for predictions, notifications, push deliveries, dead jobs, support rows or orphan media",
        ["FEAT-006", "FEAT-016", "FEAT-018"], [], ["database", "infrastructure"], "P3", "HIGH CONFIDENCE",
        "STATICALLY VERIFIED",
        [L("backend/app/workers/tasks.py", 44, 68), L("backend/app/workers/tasks.py", 110, 115),
         L("backend/app/domains/crowds/engine.py", 406, 450)], ["housekeeping", "crowd_train", "train_destination"],
        "Append-style tables have a retention rule.",
        "Daily crowd_train inserts a crowd_prediction_models row per destination with data and up to 48 "
        "crowd_predictions per ready model; no code deletes them. notifications, push_deliveries, failed/dead jobs, "
        "support_requests and unattached media_uploads are never purged (searched for delete statements).",
        "housekeeping covers only idempotency keys, ID tokens, refresh tokens and succeeded jobs.", "NONE today.",
        "Unbounded growth.", "NONE", "Index and query cost grows over time; not measured.",
        "Storage and backup size grow.", [], "Add retention periods to the housekeeping job.", "NONE", "backend",
        ["Housekeeping removes expired rows only."], ["Each listed table has a documented retention."], "S", False,
        False, False, crowd=True)

finding(1514, "Migration downgrade fails on a database with data although documentation says every downgrade works",
        [], [], ["database", "docs"], "P3", "CONFIRMED", "RUNTIME VERIFIED",
        [L(M2, 148, 155), L(M3, 158), L("docs/backend/DATABASE_SCHEMA.md", 1, 4)], ["downgrade"],
        "Rollback works on a populated database, or its limits are documented.",
        "With one destination present, 'alembic downgrade base' failed: DELETE FROM destination_categories violates "
        "fk_destinations_category (TEST-1524). On a demo-seeded database it failed at 0003: DELETE on points_ledger "
        "is not allowed (append-only) (TEST-1516). CI-style downgrade on an empty database passes (TEST-1502).",
        "0002 and 0003 downgrades delete reference data and demo users without handling dependants or the "
        "append-only trigger.", "NONE directly.", "Rollback plans cannot rely on downgrade.",
        "NONE (each migration runs in its own transaction; the database stops at an intermediate revision).", "NONE",
        "NONE", ["TEST-1524", "TEST-1516"],
        "Document backup-restore as the rollback method for populated databases, or fix the two downgrades.", "NONE",
        "database", ["Downgrade with data."], ["Documented rollback path verified on populated data."], "S", False,
        False, False)

finding(1515, "Out-of-range coordinates are silently coerced and no constraint checks coordinate validity",
        ["FEAT-005", "FEAT-012"], [], ["database"], "P3", "CONFIRMED", "RUNTIME VERIFIED",
        [L(M1, 595, 660), L("backend/app/core/geo.py", 13, 14)], ["destinations.location", "point"],
        "An invalid or swapped coordinate is rejected.",
        "POINT(15 174) was accepted and stored as POINT(15 6); a swapped in-range POINT(15 74) was accepted "
        "(TEST-1515). API query parameters reject lat 91 and NaN with 422.",
        "geography coerces out-of-range values; there is no CHECK on range or country bounds.",
        "A bad import row would appear at a wrong location.", "Silent data corruption from importers.",
        "Wrong coordinates cannot be detected later.", "NONE", "NONE", ["TEST-1515"],
        "Validate ranges in importers and in the future seed command before insert.",
        "Add a CHECK on a geometry cast.", "database", ["Importer rejects out-of-range rows."],
        ["No coerced coordinate reaches destinations."], "S", False, False, False)

finding(1516, "A bbox wider than 180 degrees is accepted and returns an empty result",
        ["FEAT-012"], ["S17-12"], ["backend-api", "database"], "P3", "CONFIRMED", "RUNTIME VERIFIED",
        [L("backend/app/core/geo.py", 25, 26), L("backend/app/core/geo.py", 43, 56)], ["parse_bbox", "bbox_envelope"],
        "An impossible viewport is rejected or returns the places inside it.",
        "bbox=-100,15.0,100,15.02 and -180,15.0,180,15.01 returned 200 with 0 items although a destination lies "
        "inside (TEST-1517); the 4 deg2 area limit allows them.",
        "The envelope is cast to geography, whose edges take the shorter way round.",
        "Unlikely from a phone viewport.", "Misleading empty response.", "NONE", "NONE", "NONE", ["TEST-1517"],
        "Reject width over 180 degrees in parse_bbox.", "NONE", "backend", ["Wide bbox returns 422."],
        ["No silent empty result."], "S", False, False, False)

finding(1517, "Search ignores alternative and localised destination names",
        ["FEAT-008"], ["S17-11"], ["database", "backend-service"], "P3", "CONFIRMED", "RUNTIME VERIFIED",
        [L(S, 481, 512), L(M1, 664, 670)], ["search"],
        "A place is findable by its alternative or local-language name.",
        "A destination with alt_names and localized_names returned 0 hits for either (TEST-1518).",
        "Only lower(name) is queried and indexed.", "No result for valid local names.", "NONE", "NONE", "NONE",
        "NONE", ["TEST-1518"], "Include alternative names in a trigram-indexed search expression.", "NONE",
        "database", ["Search by alt and localised name."], ["Both return the destination."], "M", False, False, False)

finding(1518, "A fresh database has no places, destinations, photos or timezone areas; load order constrains seeding",
        ["FEAT-005", "FEAT-008", "FEAT-012", "FEAT-007"], ["S17-23"], ["database", "infrastructure", "content"], "P2",
        "CONFIRMED", "RUNTIME VERIFIED",
        [L("backend/scripts/restore_catalogue.sh", 24, 30), L(DM, 188, 196),
         L("backend/app/domains/discovery/venues/timezones.py", 1, 10)], ["TimezoneArea", "restore_catalogue.sh"],
        "The deployment steps that fill reference content are defined before seeding starts.",
        "After upgrade head: destinations 0, places 0, data_sources 0, timezone_areas 0, users 0 (TEST-1500). "
        "Content needs destination ids, so the catalogue (venue pipeline plus 'venue_ingest.py timezones', or the "
        "baseline dump from a private repository) must load first; restore_catalogue.sh refuses a database that "
        "already has destinations. Map tables are also empty.",
        "Catalogue data is deliberately outside migrations.", "An unpopulated deployment shows empty Explore.",
        "Without timezones, open-now is unknown for affected rows.", "Content keyed to ids from a later-replaced "
        "catalogue would be orphaned.", "Timezone load peaks near 1.5 GB memory (module docstring).",
        "Catalogue import needs compute and disk.", ["TEST-1500"],
        "Workflow 2 should load the catalogue and timezones first, verify counts, then seed content.", "NONE",
        "infrastructure", ["Post-load verification counts."], ["Catalogue present before content seeding."], "M",
        True, False, "UNKNOWN")

finding(1519, "Several foreign keys have no supporting index", ["FEAT-017"], [], ["database"], "P3", "CONFIRMED",
        "RUNTIME VERIFIED", [L(EM, 79, 98), L(DM, 266, 290)],
        ["FootprintReaction", "FootprintFlag", "LocalAwarenessVote", "LocalAwarenessFlag"],
        "Cascades and lookups on user or destination deletion use indexes.",
        "The migrated catalog has 28 foreign keys without a leading non-partial index, including user_id on "
        "footprint_reactions, footprint_flags, local_awareness_votes and local_awareness_flags, and "
        "wishlist_items.destination_id only in a partial index (schema_catalog.json, TEST-1501).",
        "Composite primary keys lead with the content id.", "NONE today.",
        "Account deletion scans these tables.", "NONE", "Grows with data; not measured.", "NONE", [],
        "Add indexes for the user_id columns when the tables grow.", "NONE", "database",
        ["EXPLAIN of cascade lookups."], ["Index scan on user_id."], "S", False, False, False)

finding(1520, "Database schema document omits the reward and BestTime tables", ["FEAT-021", "FEAT-006"], [],
        ["docs"], "P3", "CONFIRMED", "STATICALLY VERIFIED",
        [L("docs/backend/DATABASE_SCHEMA.md", 1, 4), L("docs/backend/DATABASE_SCHEMA.md", 60)], [],
        "The schema document covers the schema at head.",
        "DATABASE_SCHEMA.md names no reward_catalogue, reward_orders, reward_events or besttime_* table (11 "
        "tables). The reward tables also have no ORM model, so alembic check does not compare them.",
        "Document not updated for migrations 0006 and 0011.", "NONE.", "Reviewers can miss tables.", "NONE", "NONE",
        "NONE", [], "Update the document.", "NONE", "backend", ["NONE"], ["All tables listed."], "S", False, False,
        False)

finding(1521, "Support requests are stored but nothing delivers them or exposes them to an operator",
        ["FEAT-018"], [], ["database", "backend-service"], "P2", "HIGH CONFIDENCE", "STATICALLY VERIFIED",
        [L("backend/app/domains/support/router.py", 63, 97), L(US, 202, 204)], ["create", "SupportRequest"],
        "A submitted support request reaches someone who can answer it and update its status.",
        "POST /support inserts a support_requests row with status 'open'. No route, job, notification or script in "
        "backend/app reads the table except the owner's data export; status in_progress/closed is never written.",
        "Only the write side was built.", "Users get a success response and may never receive a reply.",
        "Operators would need direct SQL access.", "Status never changes.", "NONE", "NONE", [],
        "Product owner names the handling channel; add delivery (email or admin list) before launch.",
        "Document a manual SQL triage procedure with an owner.", "product-owner",
        ["A created request appears in the chosen channel."], ["Each request is seen and can be closed."], "S",
        False, False, "UNKNOWN")

(AUD / "DATABASE_FINDINGS.json").write_text(
    json.dumps({"agent": "C", "snapshotSha": SHA, "findings": F}, indent=1) + "\n")

# ---------------------------------------------------------------- tests
H = "bash .agents/tasks/rova-full-stack-audit/tools/audit_run.sh C -- bash .agents/tasks/rova-full-stack-audit/harness/C/"
ENV = "Kiro cloud sandbox; Python 3.12.13; PostgreSQL 16.10; PostGIS 3.4.3; disposable rova_audit_c on port 55433; external providers disabled"
T = []


def test(tid, purpose, script, expected, actual, status, evidence, data="Synthetic rows on the disposable database",
         deps=("tools/audit_run.sh",), cmd=None):
    T.append({"testId": tid, "purpose": purpose, "command": cmd if cmd is not None else H + script,
              "environment": ENV, "dependencies": list(deps), "testDataSource": data, "expected": expected,
              "actual": actual, "status": status, "evidence": "TMP/C/" + evidence})


R, R2 = "run.sh", "run2.sh"
test("TEST-1500", "Fresh initialization from an empty database", R, "upgrade head succeeds", "Head 0013; 13 revisions; reference rows only", "PASS", "run.log T1; schema_catalog.json", "Empty database")
test("TEST-1501", "ORM metadata matches migrated schema (alembic check)", R, "No new upgrade operations", "No new upgrade operations; expression indexes not comparable (warnings)", "PASS", "run.log T2", "Empty database")
test("TEST-1502", "Downgrade base then upgrade head on an empty database", R, "Clean removal and identical schema", "0 leftover tables/functions/schemas; catalog identical; alembic check clean", "PASS", "run.log T3", "Empty database")
test("TEST-1503", "Upgrade from 0003 and 0007 with rows (0004, 0008, 0010 data steps)", R, "Upgrades succeed; data handled as documented", "Old consent rows deleted; OSM ref back-filled; synthetic country place removed; footprint and destination preserved", "PASS", "upgrade_path.log")
test("TEST-1524", "Downgrade base with one destination present", R, "Downgrade succeeds", "ForeignKeyViolationError on DELETE FROM destination_categories", "FAIL", "upgrade_path.log")
test("TEST-1505", "Idempotency-Key replay and wishlist idempotency/tombstone", R, "One row per logical action", "Keyed footprint: 1 row, replay header; double save: 1 row; tombstone then revive", "PASS", "probes.json")
test("TEST-1506", "Identical footprint posted twice without Idempotency-Key", R, "One row", "2 rows", "FAIL", "probes.json")
test("TEST-1507", "Reads after a referenced destination is deactivated", R, "200 on footprint list and patch", "List 500, patch 500; wishlist 200 with destination null; export 200", "FAIL", "probes.json")
test("TEST-1508", "Photo access after content delete and consent revocation", R, "Anonymous GET returns 404", "200 after footprint delete and after revocation", "FAIL", "probes.json")
test("TEST-1509", "Account-deletion cascades for plain and creator accounts, and content constraints", R, "Deletion succeeds; personal rows and files removed; constraints enforce documented rules", "Both deletions 200; creator, ledger, referral, reward rows removed; file removed; constraints reject unverified community footprint, avatar purpose, editorial provider", "PASS", "probes.json")
test("TEST-1510", "Personal free text after account deletion", "run2.sh", "No support text or cached bodies remain", "1 support row with email and message; 1 idempotency body containing review text", "FAIL", "probes2.json")
test("TEST-1511", "Counters after deleting the reacting account", R, "Counters equal rows", "helpful_count 1 / 0 rows; upvotes 1 / 0 rows", "FAIL", "probes.json")
test("TEST-1512", "Demo seed on a freshly migrated database and leak check", R, "Seed succeeds; leak check flags demo data", "303 destinations, 76 with photo, 115 descriptions, 5 with hours; 4 same-name pairs within 500 m; 13/13 tips expire within 30 days; verify_no_demo_data exit 1 as expected", "PASS", "demo_seed.json; demo_stats.txt; demo_verify.json", "Committed demo snapshot plus simulated users")
test("TEST-1513", "Favourite outside the 200 nearest destinations", R, "Returned in Nearby Favourites", "Not returned; insufficient_community_signal", "FAIL", "probes.json")
test("TEST-1514", "Wikidata ingestion of a place already imported from OSM (mocked transport)", R, "One active destination", "2 active rows", "FAIL", "probes.json", "Synthetic SPARQL response via httpx.MockTransport")
test("TEST-1515", "Coordinate order, API validation and out-of-range storage", R, "lon=X lat=Y; invalid input rejected everywhere", "Order correct; API 422 for lat 91 and NaN; database accepted and coerced POINT(15 174) to POINT(15 6)", "FAIL", "probes.json")
test("TEST-1517", "Bounding boxes wider than 180 degrees", R, "422 or matching items", "200 with 0 items", "FAIL", "probes.json")
test("TEST-1518", "Search by alternative and localised name", R, "Destination returned", "0 hits for both", "FAIL", "probes.json")
test("TEST-1519", "Spatial index use by the app's nearby, bbox, geofence, tip and quiet queries", R, "GiST index scans", "Bitmap Index Scan on the location GiST indexes with 30,303 destinations; legacy observation match plans a Seq Scan", "PASS", "explain.json; plan_*.txt", "Demo seed plus 30,000 random points")
test("TEST-1520", "Trigram index usable for destination search predicate", "search_plan.sh", "Index can serve % and LIKE", "BitmapOr on ix_destinations_name_trgm with enable_seqscan=off; planner picks Seq Scan at 30,000 rows", "PASS", "search_plan.log", "30,000 synthetic names")
test("TEST-1516", "Downgrade base of a demo-seeded database", R, "Downgrade succeeds", "Stopped at 0003: DELETE on points_ledger is not allowed (append-only)", "FAIL", "alembic_down_demo.log", "Demo seed")
test("TEST-1521", "Check constraints, defaults and indexes: ORM create_all versus migrations", "run2.sh", "No material difference", "Two constraints differ only in cast syntax; three bigint ids are identity in migrations and serial in ORM", "PASS", "orm_drift.json", "Empty database")
test("TEST-1522", "Restore and verify the canonical venue catalogue baseline", "", "Restored catalogue matches checksums", "Not run: dump is in a private repository and was not downloaded", "BLOCKED", "", "Private catalogue dump", cmd="backend/scripts/restore_catalogue.sh <dump>")
test("TEST-1523", "State of any configured, shared or production database", "", "Applied revision and data known", "Not run: audit rules forbid connecting", "NOT EXECUTED", "", "NONE", cmd="NONE")
for t in T:
    if t["evidence"] == "TMP/C/":
        t["evidence"] = "NONE"
(TMP / "tests/C.json").write_text(json.dumps({"agent": "C", "snapshotSha": SHA, "tests": T}, indent=1) + "\n")

# ---------------------------------------------------------------- inventory
cat = json.loads((TMP / "C/schema_catalog.json").read_text())
INFO = json.loads((TMP / "C/table_info.json").read_text())
code = {str(p.relative_to(WT)): p.read_text() for p in (WT / "backend/app").rglob("*.py")}
classes = {}
for path, src in code.items():
    for m in re.finditer(r"^class (\w+)\(Base\):.*?__tablename__ = \"(\w+)\"", src, re.S | re.M):
        classes[m.group(2)] = (m.group(1), path)


def refs(table):
    cls, model_path = classes.get(table, (None, None))
    readers, writers = [], []
    for path, src in code.items():
        if path.endswith("models.py") or path == "backend/app/models.py":
            continue
        pats = [rf"\b{table}\b"] + ([rf"\b{cls}\b", rf"\b{cls}Row\b"] if cls else [])
        if table == "footprints":
            pats = [r"\bFootprintRow\b", r"\bFootprint\b", r"\bfootprints\b"]
        if not any(re.search(p, src) for p in pats):
            continue
        readers.append(path)
        names = [n for n in (cls, "FootprintRow" if table == "footprints" else None) if n]
        w = [rf"\b(insert|update|delete)\(\s*{n}\b" for n in names] + [rf"\b{n}\(\s*\n?\s*\w+=" for n in names]
        w.append(rf"(?i)\b(insert\s+into|update|delete\s+from)\s+{table}\b")
        if any(re.search(p, src) for p in w):
            writers.append(path)
    return (cls, model_path, sorted(readers), sorted(writers))


entries, new_ids, n = [], [], 1500
for t in cat["tables"]:
    if t["name"] == "alembic_version":
        continue
    fq = f"{t['schema']}.{t['name']}"
    info = INFO[t["name"]]
    cls, mp, readers, writers = refs(t["name"])
    did = f"DB-{n}"
    n += 1
    cons = t["constraints"]
    entries.append({
        "id": did, "schema": t["schema"], "table": t["name"], "purpose": info[0], "featureIds": info[1],
        "sensitivity": info[2], "retention": info[3], "ormModel": cls, "ormPath": mp,
        "createdBy": info[4], "columns": t["columns"],
        "primaryKey": [c["definition"] for c in cons if c["type"] == "p"],
        "foreignKeys": [c["definition"] for c in cons if c["type"] == "f"],
        "uniqueConstraints": [f"{c['name']}: {c['definition']}" for c in cons if c["type"] == "u"],
        "checkConstraints": [f"{c['name']}: {c['definition']}" for c in cons if c["type"] == "c"],
        "indexes": t["indexes"], "triggers": t["triggers"], "referencedBy": readers,
        "detectedWriteSites": writers, "verification": "RUNTIME VERIFIED (schema); code references STATICALLY VERIFIED",
    })
    new_ids.append({"id": did, "type": "DB", "name": fq, "sourcePath": mp or f"backend/migrations/versions ({info[4]})"})

(AUD / "DATABASE_INVENTORY.json").write_text(json.dumps({
    "agent": "C", "snapshotSha": SHA,
    "verifiedRuntime": {"postgres": cat["postgres"], "postgis": cat["postgis"], "alembicRevision": cat["alembicRevision"],
                        "extensions": cat["extensions"], "schemas": cat["schemas"],
                        "database": "disposable rova_audit_c; no shared or production database inspected",
                        "rowCountsAfterMigration": cat["rowCountsAfterMigration"]},
    "note": "detectedWriteSites is a text search for insert/update/delete/constructor calls; attribute-assignment "
            "updates are not detected. venue_staging holds per-run tables created by the importer, none at rest.",
    "tableCount": len(entries), "spatialColumns": cat["spatialColumns"], "functions": cat["functions"],
    "foreignKeysWithoutLeadingIndex": cat["foreignKeysWithoutLeadingIndex"], "tables": entries}, indent=1) + "\n")

for f in F:
    new_ids.append({"id": f["id"], "type": "FINDING", "name": f["title"], "sourcePath": f["paths"][0]})
for t in T:
    new_ids.append({"id": t["testId"], "type": "TEST", "name": t["purpose"], "sourcePath": ".agents/tasks/rova-full-stack-audit/tests/C.json"})
(TMP / "C/NEW_IDS.json").write_text(json.dumps({"agent": "C", "issued": new_ids}, indent=1) + "\n")

# markdown table of tables, appended into DATABASE_INVENTORY.md by gen_docs
rows = ["| ID | Table | Purpose | Cols | FKs | Unique/Check | Indexes | Sensitivity | Retention |",
        "|---|---|---|---|---|---|---|---|---|"]
for e in entries:
    rows.append(f"| {e['id']} | `{'' if e['schema'] == 'public' else e['schema'] + '.'}{e['table']}` | {e['purpose']} | "
                f"{len(e['columns'])} | {len(e['foreignKeys'])} | {len(e['uniqueConstraints'])}/{len(e['checkConstraints'])} | "
                f"{len(e['indexes'])} | {e['sensitivity']} | {e['retention']} |")
(TMP / "C/table_rows.md").write_text("\n".join(rows) + "\n")
from collections import Counter

print("findings", len(F), Counter(f["severity"] for f in F))
print("tests", len(T), Counter(t["status"] for t in T))
print("tables", len(entries))
