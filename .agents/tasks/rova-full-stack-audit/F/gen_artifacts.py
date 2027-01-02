"""Agent F: writes DATA_READINESS_FINDINGS.json, TMP/tests/F.json and TMP/F/NEW_IDS.json (run with python3)."""

import json
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
AUD = WT / "docs/audit/full-stack-integration/06-data-readiness"
TMP = WT / ".agents/tasks/rova-full-stack-audit"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
RUN = ("bash .agents/tasks/rova-full-stack-audit/tools/audit_run.sh F -- bash -c 'cp \"$AUDIT_TMP/harness/F/test_agentf_empty.py\" "
       "tests/ && pytest -p no:cacheprovider -q -rfEs tests/test_agentf_empty.py --junitxml=\"$AUDIT_TMP/F/probes_junit.xml\"'")
ENV = ("Kiro cloud sandbox; audit harness export of 21b66d1; PostgreSQL 16 + PostGIS 3.4 from conda-forge; disposable database "
       "rova_audit_f on 127.0.0.1:55435 under /tmp/rova-audit/f (server stopped and data discarded when the tool call ended); "
       "BestTime disabled with empty keys, Wikidata ingestion disabled, storage local, proxies pointed at a closed port")
DATA = "Synthetic rows created inside the test by backend/tests/factories.py (names prefixed 'TEST') and test sign-ins with the static JWKS; nothing outside rova_audit_f"
EVID = "TMP/F/probe_results.jsonl (probe '{p}'), TMP/F/probes.log, TMP/F/probes_junit.xml"
NOTE = (" PASS means the observed behaviour matched the behaviour predicted by static reading; it does not mean the user "
        "experience is acceptable.")

probes = [
    ("TEST-3000", "f01 fresh database", "test_f01_fresh_database_everything_empty",
     "What a first user sees on a freshly migrated database (no catalogue loaded) at a Goa coordinate",
     "Every discovery and community surface empty",
     "Explore 200 with nearby_favourites 0 (insufficient_community_signal) and discover 0 (no_destinations_in_area); "
     "Quiet Nearby 200 availability no_candidates, 0 alternatives; search 'beach' 0 items; Local Awareness 0 items (categories "
     "transport, expenses, food present); community footprints 0; map regions 'goa' 0"),
    ("TEST-3001", "f02 location denied", "test_f02_location_denied",
     "Location denied and no area chosen",
     "Explore returns empty sections with location_not_provided; Quiet Nearby, Local Awareness and community footprints return 422",
     "Explore 200, both sections reason location_not_provided; Quiet Nearby, Local Awareness, community footprints 422 location_required"),
    ("TEST-3002", "f03 catalogue only", "test_f03_catalogue_without_users_photos_or_text",
     "OSM-like catalogue (12 destinations, no photo, description or hours) and no users",
     "Discover filled; Nearby Favourites unavailable; Quiet Nearby unverified_only; detail without photo/description; summary suppressed; crowd unavailable",
     "Explore nearby_favourites 0 (insufficient_community_signal), discover 12; Quiet Nearby unverified_only with 10 alternatives, all "
     "verification=unverified, 0 with primary_photo_url; detail description null, primary_photo null, photos 0, opening_hours.status "
     "unknown, related 5; community summary suppressed=true; crowd condition status unavailable, reason no_recent_data"),
    ("TEST-3003", "f04 one real user", "test_f04_one_real_user",
     "One real user saves a destination and shares one verified footprint",
     "Only the anonymous footprint appears; favourites stay unavailable; summary suppressed",
     "Footprint 201 location_verified=true visibility=community; Explore nearby_favourites 0; community feed 1 item whose keys "
     "contain no author or user field; summary suppressed=true"),
    ("TEST-3004", "f05 cohort threshold", "test_f05_cohort_threshold",
     "How many distinct users must save a destination before Nearby Favourites shows it",
     "0 items after 1 and 2 savers, 1 item after 3 (community_min_cohort = 3)",
     "After 1 saver: 0 (insufficient_community_signal); after 2: 0; after 3: 1 item, available"),
    ("TEST-3005", "f06 local awareness", "test_f06_local_awareness_free_cap_and_expiry",
     "Free/anonymous Local Awareness cap and the 30-day expiry",
     "7 tips created; anonymous reader sees 5; after valid_until passes, 0",
     "created 7, anonymous_visible 5, visible_after_expiry 0"),
    ("TEST-3006", "f07 outside coverage", "test_f07_search_outside_coverage",
     "Search for a place outside the catalogue and a location outside the catalogue countries (Chile)",
     "Search 0 items; Explore discover no_destinations_in_area; Quiet Nearby no_candidates",
     "Search 200 with 0 items; Explore discover reason no_destinations_in_area; Quiet Nearby 200 no_candidates"),
    ("TEST-3007", "f08 editorial shapes", "test_f08_editorial_shapes_rejected",
     "Can an editorial account and an editorial (non-visited) community footprint be stored?",
     "Account row without sign-in identity is accepted; unverified community footprint rejected by ck_footprints_community_requires_verified",
     "users insert accepted with 0 auth_identities; footprint insert rejected: CheckViolationError ck_footprints_community_requires_verified "
     "CHECK ((visibility = 'private') OR location_verified); users columns: id, display_name, status, market, onboarding_completed_at, "
     "created_at, updated_at"),
]
tests = []
for tid, p, fn, purpose, exp, act in probes:
    tests.append({
        "testId": tid, "purpose": purpose + f" (pytest {fn})", "command": RUN, "environment": ENV,
        "dependencies": ["backend/tests/conftest.py", "backend/tests/factories.py", "TMP/harness/F/test_agentf_empty.py"],
        "testDataSource": DATA, "expected": exp, "actual": act + "." + NOTE, "status": "PASS", "evidence": EVID.format(p=p),
    })
tests[0]["actual"] += (" Suite run: 8 passed, 0 failed, 0 skipped in 6.10 s (final run). Two earlier runs failed because of defects in "
                       "the probe code itself (Idempotency-Key shorter than 8 characters; raw insert without an id); the probes were "
                       "corrected and the suite re-run; no application behaviour changed between runs.")
tests += [
    {"testId": "TEST-3008", "purpose": "Restore the canonical venue catalogue baseline and measure photo, description and hours coverage per launch area",
     "command": "bash backend/scripts/restore_catalogue.sh (not run)", "environment": "n/a", "dependencies": ["rova_catalogue_2026-12-26.dump"],
     "testDataSource": "Private release TirthC27/ROVA-DEV-DATA catalogue-2026-12-26 (not accessed)",
     "expected": "Per-area counts of destinations with photo, description and parsed hours", "actual": "Not run: the dump is in a private repository that the audit may not download (KNOWN_LIMITATIONS; Agent C TEST-1522 also BLOCKED). Documented counts were used instead (docs/backend/DATABASE_RESTORE.md: destination_photos 0).",
     "status": "BLOCKED", "evidence": "docs/backend/DATABASE_RESTORE.md:18, docs/backend/venues/catalogue_baseline/rebuild_2026-12-26.json:324"},
    {"testId": "TEST-3009", "purpose": "Render the empty, unverified and photo-unavailable states on Android for the TEST-3000..3007 server responses",
     "command": "sh ./gradlew :feature:explore:testDebugUnitTest :feature:quietnearby:testDebugUnitTest :feature:localawareness:testDebugUnitTest :feature:footprints:testDebugUnitTest (not run)",
     "environment": "n/a", "dependencies": ["Android SDK"], "testDataSource": "n/a",
     "expected": "Each screen shows its designed empty or unavailable state", "actual": "Not run: no Android SDK in the sandbox (ENVIRONMENT_CAPABILITIES section 1). Android behaviour in the reports is from static reading.",
     "status": "BLOCKED", "evidence": "docs/audit/full-stack-integration/00-preflight/ENVIRONMENT_CAPABILITIES.md"},
]
(TMP / "tests").mkdir(exist_ok=True)
(TMP / "tests/F.json").write_text(json.dumps({"agent": "F", "snapshotSha": SHA, "tests": tests}, indent=1, ensure_ascii=False) + "\n")


def finding(**k):
    base = {
        "affectedJourney": [], "performanceImpact": "NONE", "infraCostImpact": "NONE", "alternativeResolution": "NONE",
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
        "revisionHistory": [{"round": 0, "by": "F", "change": "created", "reason": "Phase 2 data readiness audit"}],
    }
    base.update(k)
    order = ["id", "title", "affectedFeature", "affectedJourney", "layer", "severity", "confidence", "verificationStatus", "paths",
             "lineNumbers", "symbol", "expectedBehaviour", "observedBehaviour", "rootCause", "userImpact", "technicalImpact",
             "dataIntegrityImpact", "performanceImpact", "infraCostImpact", "dependencies", "recommendedResolution",
             "alternativeResolution", "recommendedOwner", "regressionTests", "acceptanceCriteria", "complexity", "blocksSeeding",
             "blocksIntegration", "blocksLaunch", "tags", "revisionHistory"]
    missing = [o for o in order if o not in base]
    assert not missing, missing
    return {o: base[o] for o in order}


L = lambda p, s, e: {"path": p, "start": s, "end": e}  # noqa: E731
findings = [
    finding(
        id="FINDING-3000",
        title="The launch destination catalogue has no photos and no descriptions; the only enrichment path is disabled and duplicates OSM venues",
        affectedFeature=["FEAT-005", "FEAT-006", "FEAT-012", "FEAT-015"],
        affectedJourney=["JOURNEY-2006", "JOURNEY-2007", "JOURNEY-2010", "JOURNEY-2023"],
        layer=["content", "database", "backend-service"],
        severity="P1", confidence="HIGH CONFIDENCE", verificationStatus="STATICALLY VERIFIED",
        paths=["docs/backend/DATABASE_RESTORE.md", "docs/backend/venues/catalogue_baseline/rebuild_2026-12-26.json",
               "backend/app/domains/discovery/ingestion.py", "backend/app/core/config.py", "backend/app/domains/discovery/venues/open_data.py",
               "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdFacts.kt"],
        lineNumbers=[L("docs/backend/DATABASE_RESTORE.md", 18, 18), L("docs/backend/DATABASE_RESTORE.md", 50, 50),
                     L("docs/backend/venues/catalogue_baseline/rebuild_2026-12-26.json", 324, 324),
                     L("backend/app/domains/discovery/ingestion.py", 1, 8), L("backend/app/domains/discovery/ingestion.py", 283, 317),
                     L("backend/app/core/config.py", 156, 156),
                     L("android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdFacts.kt", 49, 49)],
        symbol=["DestinationPhoto", "Destination.description", "ingest_bbox", "ingest_job", "Settings.wikidata_ingestion_enabled", "Photo.hasCredit"],
        expectedBehaviour="Destinations a launch user can open (Quiet Nearby alternatives, related places, search results, map) carry a licensed photo and a short description, as the 'destination information and imagery' launch proposition requires.",
        observedBehaviour=(
            "The canonical catalogue baseline (1,199,311 OSM venues, 14 countries) holds destination_photos = 0 (DATABASE_RESTORE.md:18,50; "
            "rebuild_2026-12-26.json:324). The OSM venue pipeline never writes photos or descriptions (venues/*.py set only opening_hours_raw "
            "and parsed hours; open_data.py lists photos and descriptions as non-OSM). Descriptions and photos come only from the Wikidata/"
            "Commons job (ingestion.py), which is off by default (config.py:156) and, run after the OSM catalogue, creates duplicate "
            "destinations (FINDING-1507, TEST-1514). The only photo-bearing data is the demo Goa snapshot (71 to 76 Commons photos for 303 "
            "destinations), loaded only by app.demo.seed, which refuses non-demo databases. Runtime: TEST-3002 shows an OSM-like destination "
            "with photos 0, description null, opening_hours.status unknown, and Quiet Nearby alternatives with 0 photo URLs. Android shows "
            "photos only with a credit (CrowdFacts.kt:49), so every card falls back to 'photo unavailable'. Dump contents were not inspected "
            "(TEST-3008 BLOCKED); the counts are the repository's own measurements."),
        rootCause="Catalogue identity and geometry come from OSM, which has no imagery or prose; the separate enrichment source was approved (BLOCKERS B-08) but never run against the OSM catalogue and lacks OSM-aware matching.",
        userImpact="The first real user sees destination cards, detail pages and Quiet Nearby alternatives without any image or description in every launch area. The app looks unfinished.",
        technicalImpact="Quiet Nearby fetches destination detail for each alternative without a credited photo (FINDING-523); with no photos these requests always come back empty.",
        dataIntegrityImpact="Running the existing Wikidata job on the OSM catalogue creates duplicate destinations (FINDING-1507), splitting saves, footprints and crowd data across two rows for one place.",
        performanceImpact="Extra detail requests per Quiet Nearby load that cannot find a photo (FINDING-523).",
        infraCostImpact="NONE for the data itself (Commons and Wikidata are free). Hosting copies of images would add storage and egress cost (see IMAGE_STORAGE_REQUIREMENTS.md).",
        dependencies=["FINDING-1507", "FINDING-1518", "FINDING-523", "FINDING-527", "FINDING-3002", "TEST-3002", "TEST-3008", "DEP-3002", "DEP-3003"],
        recommendedResolution=(
            "Seeding prerequisite (roadmap B0): for the launch areas only, enrich existing OSM destinations with Wikidata descriptions and "
            "Commons photos by matching on the OSM 'wikidata=' tag (destinations already store the OSM object; the importer already resolves "
            "wikidata links in venues/upsert.py), writing photos to the existing destination_photos table with its licence fields, and never "
            "inserting new destinations from Wikidata. Run as a controlled import with dry run and per-area counts. Do not invent descriptions."),
        alternativeResolution="ROVA-authored editorial descriptions and ROVA-owned or licensed photos for a curated launch set, stored with provenance (needs an image host, FINDING-1505).",
        recommendedOwner="backend",
        regressionTests=["Enrichment of an area that already holds the OSM catalogue creates 0 new destinations",
                         "Every inserted photo has author, licence name, attribution text and source page",
                         "Re-running the enrichment is idempotent (unique destination_id, source_id, source_ref)"],
        acceptanceCriteria=["Per launch area, the share of active destinations with at least one credited photo and with a description is reported before and after",
                            "0 duplicate destinations created", "No photo without licence and author is stored"],
        complexity="M", blocksSeeding=True, blocksIntegration=False, blocksLaunch=True,
    ),
    finding(
        id="FINDING-3001",
        title="Community-signal surfaces stay empty for the first users and cannot be filled truthfully by seeding",
        affectedFeature=["FEAT-006", "FEAT-012", "FEAT-010", "FEAT-005"],
        affectedJourney=["JOURNEY-2001", "JOURNEY-2006", "JOURNEY-2010", "JOURNEY-2014", "JOURNEY-2023"],
        layer=["content", "backend-service", "android-logic"],
        severity="P1", confidence="CONFIRMED", verificationStatus="RUNTIME VERIFIED",
        paths=["backend/app/domains/discovery/router.py", "backend/app/core/config.py", "backend/app/domains/engagement/router.py",
               "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt"],
        lineNumbers=[L("backend/app/domains/discovery/router.py", 110, 122), L("backend/app/core/config.py", 147, 147),
                     L("backend/app/domains/engagement/router.py", 463, 475),
                     L("android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", 212, 215),
                     L("android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", 407, 408)],
        symbol=["explore", "favourite_counts", "Settings.community_min_cohort", "community_summary", "QuietNearbyViewModel.load", "carousel"],
        expectedBehaviour="Quiet Nearby opens on a reference place (hero) with crowd insights, navigate and save, and destination detail shows a community summary, from the first session in a launch area.",
        observedBehaviour=(
            "Nearby Favourites needs at least community_min_cohort = 3 distinct users with a live save or visible community footprint per "
            "destination (config.py:147; router.py:110-122). TEST-3004: 0 items after 1 and 2 savers, 1 after 3. TEST-3002 (catalogue, no "
            "users) and TEST-3003 (one real user who saved a place and shared a verified footprint): nearby_favourites 0, reason "
            "insufficient_community_signal; community summary suppressed. Android picks the Quiet Nearby hero only from nearby_favourites "
            "(QuietNearbyViewModel.kt:212-215) and the carousel is hero plus favourites with credited photos, at most 3 (:407-408). With no "
            "favourites, the hero, its crowd insights, navigate and save controls are absent and the screen shows at most 3 'unverified' "
            "alternatives (TEST-3002: availability unverified_only). Confirms the open question in FINDING-511 and extends FINDING-1506. "
            "The only way to fill these from a seed is to insert saves or verified footprints from accounts that never travelled, which is "
            "fabricated engagement (spec section 4)."),
        rootCause="The hero and the summary are defined only by organic community signal with a privacy cohort of 3; there is no editorial or non-community fallback.",
        userImpact="In every launch area, Quiet Nearby (a bottom-navigation tab) opens without a hero place until 3 different users have saved the same nearby place. Destination detail never shows a community summary early on.",
        technicalImpact="Seeding cannot fix it without violating the content rules; a product decision is required.",
        dataIntegrityImpact="If seeded with synthetic saves or footprints, favourites and summaries would report engagement that did not happen.",
        dependencies=["FINDING-511", "FINDING-1506", "FINDING-1503", "FINDING-2008", "TEST-3002", "TEST-3003", "TEST-3004", "DEP-3007", "DEP-3010"],
        recommendedResolution=(
            "Product owner decision before Workflow 3: keep organic signal for 'Nearby Favourites', and give the Quiet Nearby hero a "
            "non-community fallback that is honest, for example the nearest destination or an editorially chosen reference place per "
            "launch area labelled as ROVA's pick (not as a community favourite). Do not seed saves, footprints or reactions to pass the cohort."),
        alternativeResolution="Accept the empty hero at launch and design an explicit 'be the first' state for Quiet Nearby.",
        recommendedOwner="product-owner",
        regressionTests=["Quiet Nearby with a catalogue and zero users shows a hero via the agreed fallback, labelled with its basis",
                         "Nearby Favourites remains empty below 3 distinct users"],
        acceptanceCriteria=["No launch area shows Quiet Nearby without a hero when destinations exist within the radius",
                            "No seeded row exists in wishlist_items, footprints or footprint_reactions in production"],
        complexity="M", blocksSeeding=False, blocksIntegration="UNKNOWN", blocksLaunch="UNKNOWN",
    ),
    finding(
        id="FINDING-3002",
        title="Launch geography is not defined anywhere, so seeding scope, image coverage and map packages cannot be sized",
        affectedFeature=["FEAT-005", "FEAT-006", "FEAT-007", "FEAT-009", "FEAT-010", "FEAT-012"],
        affectedJourney=["JOURNEY-2001", "JOURNEY-2011", "JOURNEY-2012"],
        layer=["content", "docs"],
        severity="P2", confidence="HIGH CONFIDENCE", verificationStatus="DOCUMENTATION ONLY",
        paths=["docs/backend/INFRASTRUCTURE_COST_POLICY.md", "docs/backend/venues/COVERAGE_REPORT.md", "docs/backend/GOA_DATA_VALIDATION.md",
               "backend/app/domains/discovery/venues/config/countries.yaml", "docs/DEVELOPMENT_STATUS.md"],
        lineNumbers=[L("docs/backend/INFRASTRUCTURE_COST_POLICY.md", 140, 140), L("docs/backend/venues/COVERAGE_REPORT.md", 11, 27),
                     L("docs/DEVELOPMENT_STATUS.md", 46, 46)],
        symbol=["countries.yaml"],
        expectedBehaviour="An approved list of launch areas (country, region or city) against which content, imagery and offline map coverage are measured.",
        observedBehaviour=(
            "The repository states only that 'the first market is India' (INFRASTRUCTURE_COST_POLICY.md:140). The catalogue covers 14 "
            "countries (1,199,216 to 1,199,311 venues; COVERAGE_REPORT.md:11-27). All curated content, photos, validation and map packages "
            "exist only for Goa (GOA_DATA_VALIDATION.md; DEVELOPMENT_STATUS.md:46). No document names the launch areas. TEST-3006: a location "
            "outside the catalogue gets 'no_destinations_in_area' and no Quiet Nearby candidates; inside it, content density depends entirely on the area chosen."),
        rootCause="Product scope decision not recorded.",
        userImpact="Without it, a seeding workflow either covers Goa only (users elsewhere in India see an unpopulated app) or spreads thin content across 14 countries.",
        technicalImpact="Content counts, photo enrichment, map package builds and verification queries all need an area list as input.",
        dataIntegrityImpact="NONE",
        dependencies=["FINDING-3000", "FINDING-3003", "TEST-3006"],
        recommendedResolution="Product owner names the launch areas (for example: Goa's three districts first, then named Indian regions) and the order. Workflow 2 sizes all content per area from that list.",
        recommendedOwner="product-owner",
        regressionTests=["Post-seeding verification query reports content counts per named launch area"],
        acceptanceCriteria=["A committed launch-area list exists with a place_id or boundary per area"],
        complexity="S", blocksSeeding=True, blocksIntegration=False, blocksLaunch="UNKNOWN",
    ),
    finding(
        id="FINDING-3003",
        title="Offline Maps tab lists nothing until operator-built map packages are published for each launch area",
        affectedFeature=["FEAT-007", "FEAT-013"],
        affectedJourney=["JOURNEY-2023"],
        layer=["content", "infrastructure", "backend-service"],
        severity="P2", confidence="CONFIRMED", verificationStatus="RUNTIME VERIFIED",
        paths=["backend/app/domains/maps/router.py", "docs/backend/MAPS_PIPELINE.md", "docs/audit/full-stack-integration/00-preflight/ENVIRONMENT_CAPABILITIES.md"],
        lineNumbers=[L("backend/app/domains/maps/router.py", 102, 122), L("docs/backend/MAPS_PIPELINE.md", 18, 40)],
        symbol=["list_regions", "build_region_maps.py"],
        expectedBehaviour="A user in a launch area can find and download its offline map region.",
        observedBehaviour=(
            "GET /maps/regions lists only regions with at least one published package (router.py:118-121). After migration, map_regions, "
            "map_packages and map_package_assets are empty (Agent C TEST-1500); TEST-3000: q=goa returned 0 items. Packages are built by "
            "scripts/build_region_maps.py with pmtiles from Protomaps and Mapterhorn sources (MAPS_PIPELINE.md); pmtiles is not installed "
            "here, so no build was attempted. Map packages have been built only for Goa regions in demo."),
        rootCause="Map packages are operator-produced content, not part of migrations or the catalogue baseline.",
        userImpact="The Offline Maps bottom-navigation tab shows no downloadable region in every launch area until packages are built and published.",
        technicalImpact="Package build, storage (local or S3/R2) and publication are a separate pipeline per region.",
        dataIntegrityImpact="NONE",
        infraCostImpact="Object storage and egress for packages (Goa state measured at 13.0 MiB 2D plus 9.5 MiB terrain, MAPS_PIPELINE.md). Not estimated further.",
        dependencies=["FINDING-3002", "TEST-3000", "TEST-1500"],
        recommendedResolution="Treat map packages as launch content in Workflow 2's checklist: build and publish packages for each named launch area with the existing pipeline, then verify GET /maps/regions per area.",
        recommendedOwner="infrastructure",
        regressionTests=["GET /maps/regions?q=<area> returns the area with a published package after the build"],
        acceptanceCriteria=["Every named launch area has a published 2D package; terrain packages only if Plus terrain is sold"],
        complexity="M", blocksSeeding=False, blocksIntegration=False, blocksLaunch="UNKNOWN",
    ),
]
doc = {"agent": "F", "snapshotSha": SHA, "findings": findings}
(AUD / "DATA_READINESS_FINDINGS.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")

deps = [
    ("DEP-3000", "Destination catalogue (destinations, places, OSM refs)"), ("DEP-3001", "Timezone areas"),
    ("DEP-3002", "Licensed destination photos"), ("DEP-3003", "Destination descriptions"), ("DEP-3004", "Opening hours"),
    ("DEP-3005", "Current crowd data"), ("DEP-3006", "Crowd prediction history"), ("DEP-3007", "Community favourites signal (>= 3 distinct users)"),
    ("DEP-3008", "Local Awareness tips"), ("DEP-3009", "Community footprints"), ("DEP-3010", "Community summaries (>= 3 users)"),
    ("DEP-3011", "Offline map regions and packages"), ("DEP-3012", "Contributor and editorial profiles"), ("DEP-3013", "Help topic answers"),
    ("DEP-3014", "Published creator programme terms"), ("DEP-3015", "Reward items beyond Plus"), ("DEP-3016", "Published Terms, Privacy policy and consent policy version"),
    ("DEP-3017", "Hidden Gems curation (deferred)"), ("DEP-3018", "Plans catalogue"), ("DEP-3019", "Destination and Local Awareness categories"),
    ("DEP-3020", "Related destinations (derived)"),
]
issued = [{"id": f["id"], "type": "FINDING", "name": f["title"], "sourcePath": "docs/audit/full-stack-integration/06-data-readiness/DATA_READINESS_FINDINGS.json"} for f in findings]
issued += [{"id": t["testId"], "type": "TEST", "name": t["purpose"][:120], "sourcePath": ".agents/tasks/rova-full-stack-audit/tests/F.json"} for t in tests]
issued += [{"id": i, "type": "DEP", "name": n, "sourcePath": "docs/audit/full-stack-integration/06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md"} for i, n in deps]
(TMP / "F/NEW_IDS.json").write_text(json.dumps({"agent": "F", "issued": issued}, indent=1, ensure_ascii=False) + "\n")
print(len(findings), "findings;", len(tests), "tests;", len(issued), "ids")
