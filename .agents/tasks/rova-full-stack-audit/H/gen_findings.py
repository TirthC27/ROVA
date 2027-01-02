"""Generates AUD/08-performance/PERFORMANCE_FINDINGS.json, TMP/tests/H.json and TMP/H/NEW_IDS.json (Agent H)."""

import json
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
AUD = WT / "docs/audit/full-stack-integration/08-performance"
TMP = WT / ".agents/tasks/rova-full-stack-audit"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
QN_VM = "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt"
CI_VM = "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdInsightsViewModel.kt"
HTTP = "android/core/network/src/main/kotlin/com/rova/core/network/http/RovaHttpClients.kt"
SAFE = "android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt"
CR = "backend/app/domains/crowds/router.py"
SVC = "backend/app/domains/crowds/besttime/service.py"
CFG = "backend/app/core/config.py"
CRED = "backend/app/domains/crowds/besttime/credits.py"
POLICY = "docs/backend/INFRASTRUCTURE_COST_POLICY.md"
BTREADME = "docs/backend/besttime/README.md"
S2 = "docs/backend/besttime/SPRINT2_REPORT.md"


def L(path, start, end=None):
    return {"path": path, "start": start, "end": end or start}


def finding(**k):
    base = {
        "affectedJourney": [], "dataIntegrityImpact": "NONE", "alternativeResolution": "NONE",
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
        "revisionHistory": [{"round": 0, "by": "H", "change": "created", "reason": "Phase 3 performance audit"}],
    }
    base.update(k)
    order = ["id", "title", "affectedFeature", "affectedJourney", "layer", "severity", "confidence",
             "verificationStatus", "paths", "lineNumbers", "symbol", "expectedBehaviour", "observedBehaviour",
             "rootCause", "userImpact", "technicalImpact", "dataIntegrityImpact", "performanceImpact",
             "infraCostImpact", "dependencies", "recommendedResolution", "alternativeResolution", "recommendedOwner",
             "regressionTests", "acceptanceCriteria", "complexity", "blocksSeeding", "blocksIntegration",
             "blocksLaunch", "tags", "revisionHistory"]
    assert set(order) == set(base), set(order) ^ set(base)
    return {key: base[key] for key in order}


F = [
    finding(
        id="FINDING-4000",
        title="Quiet Nearby waits for sequential paid-provider calls before it shows anything on first open, and "
              "the worst case exceeds the Android 30 s read timeout",
        affectedFeature=["FEAT-006"],
        affectedJourney=["JOURNEY-2006", "JOURNEY-2010", "JOURNEY-2018", "JOURNEY-2019", "JOURNEY-2021"],
        layer=["android-logic", "backend-service", "external-provider"],
        severity="P2", confidence="HIGH CONFIDENCE", verificationStatus="STATICALLY VERIFIED",
        paths=[QN_VM, CR, SVC, CFG, HTTP, SAFE, S2],
        lineNumbers=[L(QN_VM, 188, 233), L(CR, 470, 505), L(SVC, 1058, 1079), L(SVC, 405, 406), L(CFG, 111, 112),
                     L(HTTP, 27, 30), L(SAFE, 72, 73), L(S2, 156)],
        symbol=["QuietNearbyViewModel.load", "quiet_nearby", "besttime.enrich", "besttime.ensure_fresh",
                "RovaHttpClients.READ_TIMEOUT", "safeApiCall"],
        expectedBehaviour="Tapping the Quiet Nearby tab shows the hero and cached alternatives at once; any provider "
                          "enrichment refines the screen afterwards and never delays the first render or exceeds the "
                          "client timeout.",
        observedBehaviour=(
            "Android: load() awaits GET /explore, then GET /quiet-nearby?destination_id=<hero>&fetch=demand, and only "
            "then publishes content; the first open shows the loading state until both return (lines 202, 216, "
            "226-233). Backend: with demand, the origin's ensure_fresh and up to 3 alternative enrichments run "
            "sequentially inside the request (router.py:486-505, service.enrich), bounded by the 12-credit cap, i.e. "
            "at most 4 venues x (forecast_new + live) = 8 provider calls. TEST-4006 (fake provider, fixed 0.4 s per "
            "call, all alternatives unverified): 8 sequential calls, request took 3,319 ms in the sandbox; the same "
            "request again in the same hour took 17 ms (hour marker and cache). TEST-4001 replay of the Android "
            "sequence: the first open made 2 forecast_new + 2 live calls (stopped at the first quiet alternative). "
            "Static estimate with the repository's own measured BestTime latencies (SPRINT2_REPORT.md:156: forecast "
            "median 1.0 s, range 0.35-19.1 s, n=30; live 268-646 ms, n=10): about 5-7 s for 4 uncached venues at "
            "median latency and about 79 s at the documented maxima; the per-call timeout is 40 s (config.py:111). "
            "Android's read timeout is 30 s (RovaHttpClients.kt:28); an IOException becomes RovaError.Offline "
            "(SafeApiCall.kt:72-73), so after 30 s the alternatives section shows as unavailable while the server "
            "keeps spending the reserved credits. The path is reached only when Explore returns a Nearby Favourite "
            "hero (needs 3 distinct savers, FINDING-511/3001), so it is rare on an empty launch database and common "
            "once favourites exist."),
        rootCause="Provider enrichment is synchronous inside GET /quiet-nearby, and the Android load path renders "
                  "only after that response, unlike CrowdInsightsViewModel.loadCrowd which shows the cached value first.",
        userImpact="First open of a primary bottom tab can show a skeleton for several seconds (static estimate) and, "
                   "in the worst case, end with 'alternatives unavailable' on a working connection.",
        technicalImpact="Request latency is the sum of up to 8 provider round trips; the client may time out while the "
                        "server completes and charges the calls.",
        performanceImpact="Navigation latency on first Quiet Nearby open and on each pull-to-refresh/retry that is "
                          "not already covered by the hourly marker.",
        infraCostImpact="No extra credits beyond the existing 12-credit cap; a client timeout wastes the result of "
                        "credits already spent until the next request reads the cache.",
        dependencies=["TEST-4006", "TEST-4001", "FINDING-524", "FINDING-522", "FINDING-511", "FINDING-4003"],
        recommendedResolution="Android: load Quiet Nearby with fetch=cache and render, then send the single "
                              "fetch=demand request in the background and merge its result (the pattern already used by "
                              "CrowdInsightsViewModel.loadCrowd). Keep every server guard unchanged.",
        alternativeResolution="Backend: return the cache-mode answer immediately and run the bounded enrichment as a "
                              "PostgreSQL background job keyed by the existing hourly marker; clients pick the result up "
                              "on the next read. More moving parts; no new infrastructure.",
        recommendedOwner="android",
        regressionTests=["Unit test: QuietNearbyViewModel publishes Content before the demand response completes "
                         "(fake repository with a delayed demand call).",
                         "Backend test: GET /quiet-nearby fetch=cache never calls the provider (exists: "
                         "test_quiet_nearby_fetch_cache_spends_and_writes_nothing).",
                         "Device test: first Quiet Nearby open with a throttled 3G profile (DEVICE_TEST_REQUIREMENTS.md QN-1)."],
        acceptanceCriteria=["First Quiet Nearby content is visible after the cache-mode response alone.",
                            "No more than one fetch=demand request per Quiet Nearby load.",
                            "A demand request that outlasts the client timeout never replaces visible content with an "
                            "error state."],
        complexity="S", blocksSeeding=False, blocksIntegration=False, blocksLaunch=False,
        tags={"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    ),
    finding(
        id="FINDING-4001",
        title="Default BestTime limits run out after about 15-16 first-time crowd lookups: one user or IP is "
              "request-limited after 15 per hour, and the shared daily budget stops live crowd data for everyone "
              "after 16",
        affectedFeature=["FEAT-006", "FEAT-012"],
        affectedJourney=["JOURNEY-2007", "JOURNEY-2006", "JOURNEY-2010"],
        layer=["backend-service", "external-provider", "infrastructure"],
        severity="P2", confidence="CONFIRMED", verificationStatus="RUNTIME VERIFIED",
        paths=[CFG, CRED, SVC, POLICY],
        lineNumbers=[L(CFG, 128, 136), L(CRED, 56, 59), L(SVC, 588, 600), L(SVC, 646), L(SVC, 905),
                     L(POLICY, 406, 408), L(POLICY, 355, 356)],
        symbol=["Settings.besttime_forecast_daily_limit", "Settings.besttime_user_daily_triggers",
                "Settings.besttime_ip_hourly_triggers", "credits.COSTS", "service._abuse_ok"],
        expectedBehaviour="Launch traffic can open crowd information for the launch areas without cutting off live "
                          "crowd data for all users early in the day; limits are sized by an approved production budget.",
        observedBehaviour=(
            "Defaults are the Sprint 2 validation allowance (config.py:128 says so): forecast bucket 50/day and "
            "100/month, total 200/month, 30 billable triggers per user per day and per IP per hour. A first lookup of "
            "a not-yet-mapped venue costs forecast_new (2) + live (1) = 3 credits and 2 abuse-limit hits. TEST-4002: "
            "one signed-in user on one IP opened the crowd sheet of 25 distinct venues: 15 got data (30 calls, 45 "
            "credits), opens 16-25 returned unavailable/request_limited. TEST-4003 (abuse limits raised, 5 users): "
            "open 17 returned budget_limited after 50 credits; a later user asking for an already matched venue whose "
            "live reading had expired also got budget_limited (typical week shown). Static: the 100-credit monthly "
            "forecast bucket covers about 33 first-time lookups, or 100 hourly live refreshes, per month. The cost "
            "policy lists raising these limits for launch as open (INFRASTRUCTURE_COST_POLICY.md:408)."),
        rootCause="Production BestTime budget and abuse limits are not decided; the validation allowance is the default.",
        userImpact="If BestTime is enabled at launch with defaults, 'live' crowd information disappears for every user "
                   "after a handful of new venue lookups per day; users sharing an IP (mobile carrier NAT, hotel Wi-Fi) "
                   "share one 30-trigger hourly allowance.",
        technicalImpact="Hard caps work as designed (no overspend); the risk is availability, not overspend.",
        performanceImpact="NONE",
        infraCostImpact="Bounded by the caps. Raising them is a paid-credit decision (free credits first, then a paid "
                        "plan per INFRASTRUCTURE_COST_POLICY.md).",
        dependencies=["TEST-4002", "TEST-4003", "FINDING-1002", "FINDING-1010", "FINDING-1011"],
        recommendedResolution="Product owner: approve a launch BestTime budget sized to the named launch areas "
                              "(FINDING-3002), and per-user/per-IP trigger limits that count one demand request rather "
                              "than each billable operation. Keep the ledger, caps and alerts as they are.",
        alternativeResolution="Keep the caps and pre-match the launch-area venues once in a controlled, budgeted run "
                              "(paid, needs approval) so routine opens cost only live calls (1 credit).",
        recommendedOwner="product-owner",
        regressionTests=["Backend test: N distinct first-time demands under the approved limits reach the expected "
                         "count before budget_limited (TEST-4003 procedure).",
                         "Backend test: a demand that needs two billable operations counts once against the user limit "
                         "(if that change is approved)."],
        acceptanceCriteria=["Approved production values for every ROVA_BESTTIME_*_LIMIT and trigger setting are "
                            "documented and deployed.",
                            "Budget alerts (50/75/90/100 %) reach an operator."],
        complexity="S", blocksSeeding=False, blocksIntegration=False, blocksLaunch=False,
        tags={"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    ),
    finding(
        id="FINDING-4002",
        title="Every fetch=demand request, including cache hits and repeats by one user, counts toward a venue's "
              "'hot' status, which drives paid typical-week refreshes and the optional proactive live plan",
        affectedFeature=["FEAT-006", "FEAT-012"],
        affectedJourney=["JOURNEY-2007", "JOURNEY-2018"],
        layer=["backend-service", "external-provider"],
        severity="P3", confidence="CONFIRMED", verificationStatus="RUNTIME VERIFIED",
        paths=[SVC, CFG],
        lineNumbers=[L(SVC, 566, 583), L(SVC, 941, 947), L(SVC, 976, 983), L(SVC, 826, 831), L(SVC, 1119, 1155),
                     L(CFG, 115, 117), L(CFG, 143, 144)],
        symbol=["service.record_demand", "service.demand_7d", "service.week_refresh_due", "service.proactive_candidates"],
        expectedBehaviour="Venue popularity reflects distinct demand, so one user reopening a sheet cannot change how "
                          "often ROVA pays to refresh that venue.",
        observedBehaviour="ensure_fresh() calls record_demand() before any cache check (service.py:947). TEST-4005: one "
                          "user opened the same venue's crowd sheet 60 times; the provider was called once for "
                          "forecast_new and twice for live (cache worked), but besttime_demand_daily recorded 60 requests, "
                          "above the 50-in-7-days 'hot' threshold. Hotness is used in two places (static): the typical-week "
                          "refresh interval (7 instead of 14 days, 2 credits per refresh), which only runs for "
                          "GET /crowds/typical-week?fetch=demand, a call the Android app never makes today; and the "
                          "proactive live plan (up to besttime_proactive_hours_per_day = 8 live calls per day per hot venue), "
                          "which is disabled by default. With the current app and defaults, the inflated counter "
                          "therefore costs nothing; it becomes a paid amplifier when either path is switched on.",
        rootCause="The demand counter counts requests, not distinct users or provider-eligible demand.",
        userImpact="NONE directly.",
        technicalImpact="Hotness, used for paid refresh decisions, can be inflated by one client, by Android's repeated "
                        "demand on Quiet Nearby refresh (FINDING-524) or by scripted anonymous calls (FINDING-1010).",
        performanceImpact="NONE",
        infraCostImpact="None with the current Android app and default settings. If a typical-week screen ships: at most "
                        "one extra 2-credit refresh per venue per 14 days. If besttime_proactive_live_enabled is turned "
                        "on: up to 8 live credits per hot venue per day (static).",
        dependencies=["TEST-4005", "FINDING-524", "FINDING-1010"],
        recommendedResolution="Count distinct users (or distinct user-hours) per venue per day for hotness, or record "
                              "demand only when the request reached a provider-eligible state.",
        recommendedOwner="backend",
        regressionTests=["Backend test: 60 demands from one user leave the venue below the hot threshold.",
                         "Backend test: 50 demands from 50 users mark it hot."],
        acceptanceCriteria=["Hot status cannot be reached by a single account or IP."],
        complexity="S", blocksSeeding=False, blocksIntegration=False, blocksLaunch=False,
        tags={"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    ),
    finding(
        id="FINDING-4003",
        title="BestTime documentation gives a 20 s provider timeout; the code default is 40 s, longer than the "
              "Android 30 s read timeout",
        affectedFeature=["FEAT-006", "FEAT-012"],
        affectedJourney=["JOURNEY-2006", "JOURNEY-2007"],
        layer=["docs", "backend-service"],
        severity="P3", confidence="CONFIRMED", verificationStatus="STATICALLY VERIFIED",
        paths=[BTREADME, CFG, HTTP],
        lineNumbers=[L(BTREADME, 164), L(CFG, 111), L(HTTP, 27, 30)],
        symbol=["Settings.besttime_timeout_seconds", "RovaHttpClients.READ_TIMEOUT"],
        expectedBehaviour="The documented provider timeout matches the code, and a single provider call cannot outlast "
                          "the client's read timeout.",
        observedBehaviour="docs/backend/besttime/README.md:164 lists BESTTIME_TIMEOUT_SECONDS default 20; config.py:111 "
                          "defaults to 40.0 (comment: new forecasts measured up to 19 s). TEST-4006 recorded the runtime "
                          "default as 40.0. Android READ_TIMEOUT is 30 s and CALL_TIMEOUT 60 s.",
        rootCause="Documentation not updated when the default changed.",
        userImpact="NONE directly; contributes to FINDING-4000.",
        technicalImpact="Operators tuning timeouts from the README get a different behaviour than documented.",
        performanceImpact="One slow forecast_new can hold a crowd-sheet or Quiet Nearby request past the client timeout.",
        infraCostImpact="NONE",
        dependencies=["TEST-4006", "FINDING-4000"],
        recommendedResolution="Align the README with config.py and state the relation to the Android client timeouts.",
        recommendedOwner="backend",
        regressionTests=["Docs check: README defaults table matches Settings defaults (could be generated)."],
        acceptanceCriteria=["README and config.py agree."],
        complexity="S", blocksSeeding=False, blocksIntegration=False, blocksLaunch=False,
        tags={"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    ),
]

AUD.mkdir(parents=True, exist_ok=True)
(AUD / "PERFORMANCE_FINDINGS.json").write_text(json.dumps(
    {"agent": "H", "snapshotSha": SHA, "findings": F,
     "referencedFindings": {
         "note": "Earlier findings that this audit re-checked and cites instead of re-filing (performance evidence "
                 "added in 08-performance/*.md).",
         "ids": ["FINDING-514", "FINDING-515", "FINDING-521", "FINDING-522", "FINDING-523", "FINDING-524",
                 "FINDING-527", "FINDING-535", "FINDING-536", "FINDING-1010", "FINDING-1011", "FINDING-1506",
                 "FINDING-2500", "FINDING-2503"]}}, indent=2, ensure_ascii=False) + "\n")

CMD = ("bash .agents/tasks/rova-full-stack-audit/tools/audit_run.sh H -- bash "
       "/projects/sandbox/ROVA/.worktrees/full-stack-audit/.agents/tasks/rova-full-stack-audit/harness/H/run.sh")
ENV = ("Kiro cloud sandbox; audit_run.sh export of 21b66d1; Python 3.12.13; PostgreSQL 16.10 / PostGIS 3.4 (conda-forge); "
       "disposable database rova_audit_h on 127.0.0.1:55437, dropped at the end; BestTime base URL closed, repository "
       "FakeClient/PerVenueClient installed with service.set_client(); in-process ASGI client (httpx.ASGITransport)")
DATA = "Synthetic TEST destinations, users, wishlist saves and crowd rows created by the harness; fake provider responses from backend/tests/besttime/fixtures"
EVID = "TMP/H/measurements.jsonl (probe {p}); TMP/H/harness.log; TMP/H/harness_junit.xml"


def t(tid, purpose, probe, expected, actual, status="PASS", command=None, env=ENV, data=DATA, deps=None, evidence=None):
    return {"testId": tid, "purpose": purpose, "command": command or f"{CMD}  (pytest test {probe})", "environment": env,
            "dependencies": deps or ["tools/audit_run.sh", "harness/H/test_agenth_perf.py",
                                     "backend/tests/besttime/test_service.py (FakeClient, PerVenueClient, fake fixture)"],
            "testDataSource": data, "expected": expected, "actual": actual, "status": status,
            "evidence": evidence or EVID.format(p=probe.split("_")[1][0].upper() + probe.split("_")[1][1:])}


T = [
    t("TEST-4000", "SQL statements, response bytes and sandbox timing for every Android-used read endpoint at 20 and 200 "
      "destinations (N+1 check)", "test_h01_query_counts_per_endpoint",
      "Statement counts do not grow with the number of destinations (batched queries, as read in discovery/service.py summaries())",
      "21 endpoints; statement counts identical at 20 and 200 destinations (e.g. /explore 13 anonymous, 18 signed-in Plus; "
      "/destinations/{id} 17/20; /quiet-nearby cache 13; /crowds/conditions 2). No N+1. Bytes at 200: /explore 19,564; "
      "/explore/hidden-gems limit=50 19,964 vs limit=1 1,470; /crowds/conditions bbox 60,879."),
    t("TEST-4001", "Replay the Android request sequence (startup, Explore, Quiet Nearby first open with carousel and photo "
      "fan-out, 3 pull-to-refreshes, 3 crowd-sheet opens, then the next hour) with the provider enabled (fake)",
      "test_h02_journey_replay_provider_calls",
      "Paid calls only on the first Quiet Nearby demand and after the hour changes; refreshes and repeated sheet opens within the hour served from cache",
      "First open: 2 forecast_new + 2 live (6 credits), 86 SQL statements for /explore + /quiet-nearby demand; 3 refreshes "
      "and 3 sheet opens: 0 provider calls; after the hour: 1 forecast_new + 2 live (4 credits). Total 10 credits."),
    t("TEST-4002", "One user on one IP opens the crowd sheet of 25 distinct, unmapped venues (default abuse limits)",
      "test_h03a_single_user_distinct_destinations",
      "Request limited after 15 venues (2 billable triggers each, 30 per user/day and per IP/hour)",
      "15 venues served (30 provider calls, 45 credits); opens 16-25 unavailable/request_limited."),
    t("TEST-4003", "Shared daily budget: 25 distinct first-time venue lookups from 5 users with abuse limits raised",
      "test_h03b_shared_daily_budget",
      "budget_limited from the 17th first-time lookup (16 x 3 = 48 credits, 17th forecast reaches 50)",
      "Open 17 returned budget_limited after 50 credits; a later user on an already matched venue with expired live data got budget_limited with the typical week."),
    t("TEST-4004", "Provider failures and user retries: forecast server error retried 5 times; live timeout after send "
      "retried 5 times; 8 distinct venues while every forecast fails", "test_h05_failures_and_retries",
      "One call per venue, then cooldown or backoff (30 min); circuit opens after 5 failures; a timeout after send counts its reserved credit",
      "Forecast error: 6 requests, 1 call, reason provider_outage each time. Live timeout: 1 live call counted 1 credit (status unknown), 5 retries made no call. 8 failing venues: 5 calls, then the circuit blocked the rest."),
    t("TEST-4005", "Same venue opened repeatedly: provider calls and demand counter", "test_h04_repeated_opens_same_destination",
      "1 forecast_new + 1 live within the hour; 1 more live after the live reading expires; demand counter counts every request",
      "5 opens: 1 forecast_new + 1 live; after expiry: +1 live; 60 opens by one user: 60 demand requests recorded (hot threshold 50)."),
    t("TEST-4006", "Latency structure of demand requests with a fake provider that takes 0.4 s per call",
      "test_h06_demand_latency_structure",
      "Quiet Nearby demand with only unverified alternatives runs up to 8 provider calls sequentially (12-credit cap); a repeat in the same hour is cache-only",
      "8 sequential calls, 3,319 ms (sandbox); repeat 17 ms; crowd-sheet demand for an unmapped venue: 2 calls, 831 ms. besttime_timeout_seconds default 40.0, max_concurrency 4."),
    t("TEST-4007", "Simultaneous users: 8 users on 8 distinct venues, then 8 users on one venue (fake 0.5 s per call)",
      "test_h07_simultaneous_users_distinct_destinations",
      "At most 4 provider calls in flight per process; one upstream call per venue for simultaneous users; DB connections not held while waiting on the provider",
      "Max 4 concurrent forecast calls; wall 1,575 ms (sandbox); pool connections checked out at call end 0-1 (size 10 + overflow 10); 8 users on one venue: 1 forecast_new + 1 live."),
    t("TEST-4008", "Freshness values on the wire and in settings", "test_h08_freshness_values",
      "Discovery lists 300 s, crowd/quiet/heatmap/community lists 120 s; contributor estimate valid 60 min after its window; BestTime live until the end of the local hour (max 60 min); source readings 5-240 min",
      "explore and destinations max_age 300 (stale_after - generated_at = 300 s, as_of null); conditions, heatmap, quiet-nearby, local-awareness, community footprints 120; destination detail and search carry no freshness; contributor estimate 60.0 min; BestTime live as_of = hour start, valid_until = hour end; valid_for_minutes 4 and 241 rejected, 5 and 240 accepted; an item crowd valid for 60 s inside an Explore response with stale_after +300 s; an expired row served as unavailable/stale."),
    t("TEST-4009", "With the provider enabled (fake), every list, map, search, prefetch and cache-mode read the app makes",
      "test_h09_non_demand_paths_make_no_paid_calls",
      "0 provider calls for 15 non-demand reads; typical-week demand (never sent by Android) may call",
      "15 reads (explore, hidden gems limit 50, destinations, detail, search, conditions ids and bbox, heatmap, quiet-nearby cache and lat/lon demand, typical-week cache, local awareness, community, presence, predictions): 0 provider calls. typical-week fetch=demand: 1 forecast_new."),
    t("TEST-4010", "Duplicate demand requests: sequential repeat (client retry after a lost response) and concurrent resend",
      "test_h10_duplicate_and_resent_requests",
      "One forecast_new and one live in both cases",
      "Sequential: 1 forecast_new + 1 live; concurrent: 1 forecast_new + 1 live."),
    t("TEST-4011", "Side observation for the crowd owner (G): free alias rule on names that differ only by a number, 33 m apart",
      "test_h11_alias_rule_numbered_names",
      "Distinct numbered places (for example 'Bastion 1' and 'Bastion 2') are not treated as the same place",
      "are_aliases returned true for 'Fort Number 00'/'Fort Number 01', 'Fort Number 00'/'Fort Number 17' and 'Bastion 1'/'Bastion 2'; false for 'Reis Magos'/'Aguada'. Handed to G as a hypothesis (TMP/H/crowd_notes_for_G.md); no H finding filed.",
      status="FAIL"),
    t("TEST-4012", "Repository performance benchmark (tests/test_perf.py, 50,000 synthetic destinations); TEST-1002 had not run it",
      "perf", "Benchmark passes and uses the GiST index",
      "1 passed in 10.85 s. uses_gist_index true; SQL radius 25 km 1.344 ms; GET /destinations r=25 km p50 6.12 ms p95 7.94 ms; GET /quiet-nearby r=15 km p50 6.87 ms p95 7.46 ms; GET /crowds/conditions bbox 0.5 deg p50 4.12 ms p95 4.79 ms (n=120 each, in-process, sandbox).",
      command="bash .agents/tasks/rova-full-stack-audit/tools/audit_run.sh H -- bash -c 'python -m pytest -p no:cacheprovider -q -m perf -s tests/test_perf.py > \"$AUDIT_TMP/H/perf.log\" 2>&1; cp var/perf-results.json \"$AUDIT_TMP/H/perf-results.json\"; psql -h 127.0.0.1 -p 55437 -U rova -d postgres -qc \"drop database if exists rova_audit_h\"'",
      data="Synthetic rows generated by tests/test_perf.py", deps=["tools/audit_run.sh", "backend/tests/test_perf.py"],
      evidence="TMP/H/perf.log; TMP/H/perf-results.json"),
    t("TEST-4013", "Android startup, tab-switch frame timing, dropped frames, memory and process recreation on a device or emulator",
      "device", "Measured on Nothing Phone (3a)", "Not run: no Android SDK, emulator, /dev/kvm or device in this sandbox (ENVIRONMENT_CAPABILITIES.md §1).",
      status="BLOCKED", command="none (see DEVICE_TEST_REQUIREMENTS.md)", env="Kiro cloud sandbox without Android SDK",
      data="none", deps=["Android SDK", "device"], evidence="ENVIRONMENT_CAPABILITIES.md; DEVICE_TEST_REQUIREMENTS.md"),
    t("TEST-4014", "Count Android HTTP requests per journey at runtime (OkHttp EventListener or debug log)", "device",
      "Runtime counts match NETWORK_REQUEST_MATRIX.md static counts",
      "Not run: the app cannot be built or started here. Counts in NETWORK_REQUEST_MATRIX.md are static, with the server side replayed in TEST-4001.",
      status="BLOCKED", command="none (see DEVICE_TEST_REQUIREMENTS.md NET-1)", env="Kiro cloud sandbox without Android SDK",
      data="none", deps=["Android SDK", "device"], evidence="DEVICE_TEST_REQUIREMENTS.md"),
    t("TEST-4015", "Image payload sizes for destination photos (thumbnail and original)", "images",
      "Byte sizes per card and hero image",
      "Not run: the catalogue has 0 photos in the snapshot (F, FINDING-3000), the restored catalogue is unavailable, and fetching Wikimedia files from this sandbox was not attempted.",
      status="BLOCKED", command="none", env="Kiro cloud sandbox", data="none", deps=["catalogue with photos", "device or proxy"],
      evidence="DEVICE_TEST_REQUIREMENTS.md IMG-1"),
    t("TEST-4016", "Real BestTime latency and credit cost", "provider", "n/a",
      "Not executed: paid provider calls are forbidden in this audit. Figures quoted from docs/backend/besttime/SPRINT2_REPORT.md:156 are documentation, not measurements of this audit.",
      status="NOT EXECUTED", command="none", env="n/a", data="none", deps=["BestTime account (forbidden)"],
      evidence="docs/backend/besttime/SPRINT2_REPORT.md:152-157"),
]
for x in T:
    if x["testId"] == "TEST-4000":
        x["evidence"] += ("; harness history: run 1 had a harness defect (sign-in rate limit in H03b) and run 2 measured "
                          "the 20-destination case after seeding 200 (loop bug); both fixed, the recorded numbers are from "
                          "the final run (12 passed)")
(TMP / "tests").mkdir(exist_ok=True)
(TMP / "tests/H.json").write_text(json.dumps({"agent": "H", "snapshotSha": SHA, "tests": T}, indent=2) + "\n")

issued = [{"id": x["id"], "type": "FINDING", "name": x["title"], "sourcePath": x["paths"][0]} for x in F]
issued += [{"id": x["testId"], "type": "TEST", "name": x["purpose"][:120],
            "sourcePath": ".agents/tasks/rova-full-stack-audit/harness/H/test_agenth_perf.py"} for x in T]
(TMP / "H/NEW_IDS.json").write_text(json.dumps({"agent": "H", "issued": issued}, indent=2) + "\n")
print(len(F), "findings;", len(T), "tests")
