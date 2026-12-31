#!/usr/bin/env python3
"""Agent K part 1: build MASTER_FINDINGS.json, MASTER_FEATURE_MATRIX.json and COUNTS.json
from the phase artifacts. Run from anywhere: python3 model.py"""
import copy
import glob
import json
import os
import re
import collections

WT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
AUD = os.path.join(WT, "docs/audit/full-stack-integration")
TMP = os.path.join(WT, ".agents/tasks/rova-full-stack-audit")
K = os.path.join(TMP, "K")
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"

SOURCES = [
    "01-frontend/FRONTEND_FINDINGS.json", "02-backend/BACKEND_FINDINGS.json",
    "03-database/DATABASE_FINDINGS.json", "04-product/PRODUCT_FINDINGS.json",
    "05-contracts/CONTRACT_FINDINGS.json", "06-data-readiness/DATA_READINESS_FINDINGS.json",
    "07-integration/INTEGRATION_FINDINGS.json", "08-performance/PERFORMANCE_FINDINGS.json",
    "09-reliability/RELIABILITY_FINDINGS.json", "10-crowd-intelligence/CROWD_FINDINGS.json",
]


def load(rel, base=AUD):
    with open(os.path.join(base, rel)) as fh:
        return json.load(fh)


def dump(obj, path):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
        fh.write("\n")


def fid(n):
    return f"FINDING-{n}"


def feats(value):
    text = json.dumps(value)
    return sorted(set(re.findall(r"FEAT-\d+", text)), key=lambda s: int(s[5:]))


def journeys(value):
    text = json.dumps(value)
    return sorted(set(re.findall(r"(?:JOURNEY-\d+|S17-\d+)", text)))


# ---------------------------------------------------------------- findings
records = collections.OrderedDict()
for rel in SOURCES:
    for f in load(rel)["findings"]:
        r = copy.deepcopy(f)
        r["sourceFile"] = rel
        records[r["id"]] = r

review = load("12-review/DISPUTED_FINDINGS.json")
for m in review["missedFindings"]:
    if m["id"] not in records:
        r = copy.deepcopy(m)
        r["sourceFile"] = "12-review/DISPUTED_FINDINGS.json"
        records[r["id"]] = r
assert "FINDING-5502" in records and "FINDING-5501" in records
original = copy.deepcopy(records)

round0 = {r["id"]: r for r in review["records"]}
round1 = {r["id"]: r for rnd in review["correctionRounds"] for r in rnd["records"]}

dups = {r["id"]: r["duplicateOf"] for r in review["records"] if r["verdict"] == "DUPLICATE"}
# K consolidation decision (J round 1, REVIEW_VERDICT.md: "22 if 504 merges into 2002").
K_MERGES = {fid(504): fid(2002)}
dups.update(K_MERGES)


def k_note(r, change, reason):
    r.setdefault("revisionHistory", []).append(
        {"round": 2, "by": "K", "change": change, "reason": reason})


def sub(r, field, old, new):
    assert old in r[field], (r["id"], field, old[:60])
    r[field] = r[field].replace(old, new, 1)


# J round 1 "Edits for K (no reinvestigation needed)" applied to the master copy only.
r = records[fid(1002)]
edited = []
for field in ("observedBehaviour", "userImpact"):
    r[field + "_note"] = (
        "Holds only for a cold cache. The no-hero request never triggers a lookup, so its alternatives can be "
        "verified only from readings already cached by other requests (quiet.py:92-117); with a cold cache all "
        "are unverified (TEST-6001). 'BestTime is called only for single-destination demand' is true in the "
        "default configuration; the proactive refresh (workers/tasks.py:139) is off by default (config.py:143).")
k_note(r, "added observedBehaviour_note and userImpact_note", "Agent J round 1 edit 1 for K")
r = records[fid(5500)]
r["observedBehaviour"] = r["observedBehaviour"].replace("creators/service.py:204-224", "creators/service.py:204-227") \
    .replace("LiveBindingsModule.kt:33-57", "LiveBindingsModule.kt:33-59")
k_note(r, "aligned line ranges in observedBehaviour with lineNumbers", "Agent J round 1 edit 2 for K")
r = records[fid(504)]
r["lineNumbers"].append({"path": "android/feature/creator/src/main/kotlin/com/rova/feature/creator/CreatorViewModels.kt",
                         "start": 136, "end": 138})
k_note(r, "added CreatorViewModels.kt:136-138 (social handle requirement)", "Agent J round 1 edit 3 for K")
r = records[fid(508)]
for field in ("recommendedResolution", "observedBehaviour", "dependencies"):
    v = r[field]
    if isinstance(v, str):
        r[field] = v.replace("SEEDING_BLOCKERS.md:21-22 (B0-4)", "SEEDING_BLOCKERS.md:21-22 (B0-4, B0-5)")
    else:
        r[field] = [x.replace("SEEDING_BLOCKERS.md:21-22 (B0-4)", "SEEDING_BLOCKERS.md:21-22 (B0-4, B0-5)") for x in v]
k_note(r, "labelled SEEDING_BLOCKERS.md:21-22 as B0-4, B0-5", "Agent J round 1 edit 4 for K")
r = records[fid(3500)]
qn = next(x["path"] for x in r["lineNumbers"] if x["path"].endswith("QuietNearbyViewModel.kt"))
if qn not in r["paths"]:
    r["paths"].append(qn)
k_note(r, "added QuietNearbyViewModel.kt to paths", "Agent J round 1 edit 5 for K")

FIX_RISKS = {
    fid(3001): "A non-community fallback hero switches Android to the destination_id request, which starts BestTime lookups (up to 12 credits per hero per local hour). Load a fallback hero with fetch=cache until a launch budget is approved, and fix FINDING-3500 first.",
    fid(508): "Editorial items stored as community footprints would render as 'Anonymous traveller'. Expose provenance in CommunityFootprint / LocalAwarenessItem (additive) and change the Android labels before any editorial row is community-visible.",
    fid(1503): "Expose provenance in both DTOs and label it on Android before any editorial row is community-visible.",
    fid(503): "Blocking grants until a policy version exists also blocks community sharing. State this as a product decision.",
    fid(1001): "Do not re-point footprints and wishlist items on merge (it can collide with unique keys). Prefer the read-side fix: the owner's own rows load unfiltered summaries; community feeds stay filtered.",
    fid(1501): "Copies cached under 'public, max-age=86400' outlive the fix by up to a day. Shorten max-age for user media or purge on removal (reuse media.hide_for_review).",
    fid(509): "Limit the empty-key build check to release/live variants so debug, demo and CI builds keep working.",
    fid(1006): "A new hours status value changes the contract. Ship the Android mapping first (WireEnum maps unknown to UNKNOWN).",
    fid(1002): "Raising the BestTime budget increases spend by design. Size it from Quiet Nearby hero lookups as well as destination opens.",
    fid(4001): "Raising limits increases spend by design. Size from hero lookups and destination opens.",
}
for i, text in FIX_RISKS.items():
    records[i]["reviewFixRisk"] = text
records[fid(1004)]["reviewNote"] = "P2 only while the contributor pipeline and second ROVA source are off; treat as P0-class before either is enabled without fixing it."

RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3}


def flag_max(values):
    if any(v is True for v in values):
        return True
    if any(v == "UNKNOWN" for v in values):
        return "UNKNOWN"
    return False


merged_into = collections.defaultdict(list)
for d, c in dups.items():
    merged_into[c].append(d)

canonical = []
for i, r in records.items():
    if i in dups:
        continue
    group = [r] + [records[d] for d in sorted(merged_into.get(i, []))]
    r["duplicateIds"] = sorted(merged_into.get(i, []))
    r["affectedFeatureAll"] = feats([g["affectedFeature"] for g in group])
    r["affectedJourneyAll"] = journeys([g["affectedJourney"] for g in group])
    before = (r["severity"], r["blocksSeeding"], r["blocksIntegration"], r["blocksLaunch"])
    r["severity"] = min((g["severity"] for g in group), key=RANK.get)
    for flag in ("blocksSeeding", "blocksIntegration", "blocksLaunch"):
        r[flag] = flag_max([g[flag] for g in group])
    after = (r["severity"], r["blocksSeeding"], r["blocksIntegration"], r["blocksLaunch"])
    if before != after:
        k_note(r, f"severity/flags {before} -> {after} (highest value across merged duplicates)", "K deduplication rule")
    reviewed = [x for x in (round0.get(i), round1.get(i)) if x]
    if i in ("FINDING-5500",):
        status = "ACCEPTED (raised by reviewer J, confirmed in correction round 1)"
    elif i in ("FINDING-5501", "FINDING-5502"):
        status = "ACCEPTED (raised by reviewer J; no second reviewer)"
    elif i in round1:
        status = "ACCEPTED after correction round 1 (round 0: %s)" % round0.get(i, {}).get("verdict", "not routed")
    elif i in round0:
        status = "ACCEPTED (independently verified, round 0)" if round0[i]["verdict"] == "ACCEPTED" else round0[i]["verdict"]
    else:
        status = "ACCEPTED on owner evidence (not in the reviewer's P2/P3 sample)"
    r["reviewStatus"] = status
    r["independentlyReviewed"] = bool(reviewed) or i == "FINDING-5500"
    canonical.append(r)

canonical.sort(key=lambda r: (RANK[r["severity"]], int(r["id"][8:])))
by_id = {r["id"]: r for r in canonical}


def canon(i):
    return dups.get(i, i)


duplicate_records = []
for d, c in sorted(dups.items()):
    o = original[d]
    duplicate_records.append({
        "id": d, "canonicalId": c, "originalSeverity": o["severity"],
        "canonicalSeverity": by_id[c]["severity"],
        "mergedBy": "K (consolidation)" if d in K_MERGES else "J (independent review)",
        "reason": ("FINDING-504's code-entry gap is the same defect as FINDING-2002; its card-audience half is "
                   "tracked with FINDING-2003 (P2) and FINDING-5502.") if d in K_MERGES
        else "; ".join(round0[d]["reasons"]) if isinstance(round0[d]["reasons"], list) else round0[d]["reasons"],
        "record": o})

sev_counts = collections.Counter(r["severity"] for r in canonical)
master = {
    "agent": "K", "phase": 6, "snapshotSha": SHA,
    "method": "Owner findings files plus reviewer additions; 12-review round 0 and round 1 outcomes applied; "
              "duplicates mapped to canonical IDs keeping the highest severity and flag values and the union of "
              "feature and journey references. Owner files are unchanged.",
    "counts": {
        "inputRecords": len(records), "canonical": len(canonical), "duplicatesMerged": len(duplicate_records),
        "rejected": 0, "unresolved": 0,
        "P0": sev_counts["P0"], "P1": sev_counts["P1"], "P2": sev_counts["P2"], "P3": sev_counts["P3"],
        "independentlyReviewed": sum(r["independentlyReviewed"] for r in canonical),
    },
    "findings": canonical,
    "duplicates": duplicate_records,
    "rejected": {"note": "The independent reviewer rejected no finding in round 0 or round 1.", "findings": []},
    "unresolved": {"note": "No disagreement remained after correction round 1 (1 of 2 rounds used); no "
                           "TMP/review/UNRESOLVED.json was produced. Open product decisions are listed in "
                           "UNRESOLVED_DECISIONS.md and are not review disputes.", "findings": []},
}

# ---------------------------------------------------------------- features
inventory = load("04-product/MASTER_FEATURE_INVENTORY.json")
api = load("02-backend/API_INVENTORY.json")
matrix = load("05-contracts/API_COMPATIBILITY_MATRIX.json")
api_feat = {e["id"]: e["featureId"] for e in api["endpoints"]}
ops_by_feat = collections.defaultdict(list)
for e in matrix["endpoints"]:
    ops_by_feat[str(api_feat.get(e["apiId"]))].append(e)

# Columns: androidUi, androidLogic, androidClient, backendEndpoint, backendLogic, db, content,
# contract, auth, errorHandling, cache, perfRisks, runtime, androidTests, backendTests, overall, also
I, P, M, B, NA, D, U = "IMPLEMENTED", "PARTIAL", "MISSING", "BROKEN", "NOT_APPLICABLE", "DEFERRED", "UNKNOWN"
AV, MS, UG, NR = "AVAILABLE", "MISSING", "USER_GENERATED_ONLY", "NOT_REQUIRED"
CO, SE, P1O, NP = "COMPATIBLE", "SEMANTIC_ISSUES", "PAGE_1_ONLY", "NOT_PRESENT"
RN = "SERVER+ANDROID_NETWORK (partial; UI static)"
RS = "SERVER_ONLY (partial; Android static)"
ST = "STATIC_ONLY"
FV = "IMPLEMENTED BUT UNVERIFIED"
PI, BR = "PARTIALLY INTEGRATED", "BROKEN INTEGRATION"
BM, FM, CM, EX = "BACKEND MISSING", "FRONTEND MISSING", "CONTENT MISSING", "EXTERNAL DEPENDENCY BLOCKED"
IDF, NAP = "INTENTIONALLY DEFERRED", "NOT APPLICABLE"

ROWS = {
 "001": (P, I, I, I, I, I, NR, CO, I, P, I, "splash waits up to about 4 s (static bound)", RS, "app", "test_demo_live.py", PI, []),
 "002": (I, I, NA, NA, NA, NA, NR, NA, NA, NA, NA, "none found", RS, "onboarding", None, FV, []),
 "003": (P, I, I, I, I, I, NR, CO, I, P, NA, "none found", RN, "auth", "test_auth.py", EX, [PI]),
 "004": (P, P, I, I, I, I, NR, CO, I, P, P, "none found", RS, "setup", "test_auth.py, test_location_authorization.py", PI, []),
 "005": (P, P, I, I, I, I, MS, CO, I, P, P, "waits for network despite cache (522)", RN, "explore", "test_discovery.py", PI, [CM]),
 "006": (P, P, I, I, P, I, MS, SE, I, P, P, "about 13 requests per load; blocks on paid lookups (4000, 523)", RN, "quietnearby", "test_crowds.py, besttime/", BR, [EX, CM]),
 "007": (I, I, I, I, I, I, MS, CO, I, I, I, "large downloads (device test needed)", RS, "offlinemaps", "test_maps.py", CM, []),
 "008": (I, P, I, I, P, I, AV, CO, I, P, I, "none found", RN, "search", "test_discovery.py", PI, []),
 "009": (P, P, I, I, I, I, UG, SE, I, P, P, "no refresh while open", RN, "localawareness", "test_engagement.py", PI, [CM]),
 "010": (P, P, I, I, B, I, UG, P1O, I, P, P, "none measured", RN, "footprints", "test_engagement.py", BR, [CM]),
 "011": (D, D, D, D, D, D, D, CO, D, D, D, "Explore hero requests a 50-item page (536)", RS, "hiddengems", "test_discovery.py", IDF, []),
 "012": (I, P, I, I, I, I, MS, SE, I, P, P, "original-size hero photos (527)", RN, "destination", "test_discovery.py", PI, [CM]),
 "013": (P, M, P, I, P, I, MS, NA, I, P, NA, "none (not built)", ST, None, "test_maps.py", FM, [CM]),
 "014": (I, I, I, I, I, P, NR, CO, I, I, I, "none found", RS, "profile", "test_auth.py", FV, []),
 "015": (P, P, I, I, B, I, AV, P1O, I, P, I, "sync starts only when a list screen opens (517)", RN, "wishlist", "test_engagement.py", BR, []),
 "016": (P, P, P, I, P, I, NR, P1O, I, P, P, "none found", RS, "notifications", "test_engagement.py", BR, [FM]),
 "017": (P, P, I, I, I, I, NR, SE, I, P, P, "none found", RS, "settings", "test_auth.py, test_location_authorization.py", PI, []),
 "018": (P, I, I, I, P, I, MS, CO, I, I, I, "none found", RS, "support", "test_engagement.py", PI, [CM]),
 "019": (I, M, I, I, I, I, NR, CO, I, P, I, "none found", RS, "plus, billing", "test_billing_creators.py", FM, [EX]),
 "020": (I, P, I, I, I, I, NR, CO, I, I, I, "none found", RS, "plus, billing", "test_billing_creators.py", EX, []),
 "021": (P, P, P, I, I, I, MS, CO, I, P, I, "none found", RS, "creator", "test_billing_creators.py", BR, [EX]),
 "022": (NA, NA, NA, NA, NA, NA, NA, NA, NA, NA, NA, "none", ST, None, None, NAP, []),
 "2000": (P, P, P, I, I, I, NR, CO, I, P, NA, "none found", RS, "core:location", "test_location_authorization.py", PI, []),
 "2001": (B, B, I, I, P, I, AV, SE, I, P, I, "none found", RS, "search", "test_discovery.py", BR, []),
 "2002": (P, P, M, M, NA, NA, NR, NP, I, P, NA, "none", ST, "core:navigation", None, PI, []),
 "2003": (P, I, I, I, I, I, NR, CO, P, P, P, "splash waits on restore (static)", RN, "core:session", "test_auth.py", PI, []),
 "2004": (I, P, I, I, P, I, NR, CO, I, P, NA, "none found", RS, "settings", "test_auth.py", PI, []),
 "2005": (P, P, I, I, B, I, NR, CO, I, P, NA, "none", RS, "quietnearby", "test_crowds.py", BR, [EX]),
 "2006": (P, M, M, I, P, I, NR, CO, I, NA, NA, "none", ST, None, "test_engagement.py", FM, [EX]),
 "2007": (I, I, I, I, I, I, NR, CO, I, P, NA, "battery impact needs a device", RS, "core:data", "test_presence*.py", EX, []),
 "2008": (P, P, I, I, B, NA, NR, P1O, NA, P, P, "waits for network despite cache (522)", RN, "core:data", "test_sprint4_regressions.py", PI, []),
 "2009": (M, M, P, I, I, I, NR, CO, I, P, NA, "none", RS, None, "test_billing_creators.py", FM, []),
 "2014": (P, M, NA, NA, NA, NA, MS, NA, NA, NA, NA, "none", ST, None, None, FM, [CM]),
 "2015": (I, I, I, I, I, I, MS, CO, I, I, I, "needs a device", ST, "core:maps", "test_maps.py", FV, [CM]),
 "2016": (I, I, NA, NA, NA, NA, NR, NA, NA, I, NA, "none", ST, "core:maps", None, FV, []),
 "2017": (P, P, I, I, I, I, NR, CO, I, P, I, "none found", RS, "footprints", "test_billing_creators.py, test_reward_catalogue.py", PI, []),
 "2018": (I, I, I, I, P, I, MS, CO, I, I, NA, "none", RN, "quietnearby", "test_sprint4_5_crowd.py", EX, [CM]),
 "2010": (M, M, M, M, M, M, MS, NP, NA, NA, NA, "n/a", "ABSENCE CONFIRMED (404)", None, None, BM, [FM, "DATABASE SUPPORT MISSING"]),
 "2011": (NA, NA, NA, NA, NA, NA, NA, NP, NA, NA, NA, "n/a", "ABSENCE CONFIRMED (404)", None, None, NAP, []),
 "2012": (M, M, M, M, M, NA, NR, NP, NA, NA, NA, "n/a", ST, None, None, NAP, []),
 "2013": (M, M, NA, NA, NA, NA, NR, NP, NA, NA, NA, "n/a", ST, None, None, NAP, []),
}

ANDROID_TESTS = {}
for mod in glob.glob(os.path.join(WT, "android/feature/*")) + glob.glob(os.path.join(WT, "android/core/*")) + [os.path.join(WT, "android/app")]:
    n = 0
    for src in ("src/test", "src/testDebug", "src/testDemo"):
        for f in glob.glob(os.path.join(mod, src, "**/*.kt"), recursive=True):
            with open(f, errors="replace") as fh:
                n += len(re.findall(r"@Test\b", fh.read()))
    name = os.path.basename(mod)
    if "/core/" in mod:
        name = "core:" + name
    ANDROID_TESTS[name] = n


def test_text(a, b):
    parts = []
    if a:
        names = [x.strip() for x in a.split(",")]
        n = sum(ANDROID_TESTS[x] for x in names)
        parts.append(f"Android: {n} @Test in {a}, not run by Gradle" + (" (core:network JVM run passed)" if a == "core:network" else ""))
    else:
        parts.append("Android: none found")
    parts.append(f"Backend: {b} (suite passed, TEST-1000)" if b else "Backend: none specific")
    return "; ".join(parts)


inv = {f["id"]: f for f in inventory["features"]}
for f in inventory["notPresentOrExcluded"]:
    inv[f["id"]] = f
assert sorted(inv) == sorted("FEAT-" + k for k in ROWS), set(inv) ^ {"FEAT-" + k for k in ROWS}

related = collections.defaultdict(set)
for r in canonical:
    for f in r["affectedFeatureAll"]:
        related[f].add(r["id"])
for f, rec in inv.items():
    for x in rec.get("relatedFindings", []):
        related[f].add(canon(x))

features = []
for key, row in ROWS.items():
    f = "FEAT-" + key
    (ui, logic, client, be, bl, db, content, contract, auth, err, cache, perf, runtime, at, bt, overall, also) = row
    rec = inv[f]
    ids = sorted(related[f], key=lambda i: (RANK[by_id[i]["severity"]], int(i[8:])))
    entry = rec.get("entryPoints", "none (not present)")
    if isinstance(entry, list):
        entry = "; ".join(entry) or "none (not reachable)"
    priority = by_id[ids[0]]["severity"] if ids else "NONE"
    owners = collections.Counter(by_id[i]["recommendedOwner"] for i in ids if by_id[i]["severity"] == priority)
    owner = owners.most_common(1)[0][0] if owners else "none"
    if f == "FEAT-011":
        priority, owner = "DEFERRED", "product-owner"
    ops = ops_by_feat.get(f, [])
    features.append({
        "id": f, "name": rec["name"], "presence": rec["presence"], "launchScope": rec["launchScope"],
        "entryPoint": entry, "androidUiStatus": ui, "androidBusinessLogicStatus": logic,
        "androidApiClientStatus": client, "backendEndpointStatus": be, "backendBusinessLogicStatus": bl,
        "databaseSupportStatus": db, "requiredContentAvailability": content,
        "apiContractCompatibility": contract,
        "apiOperations": [{"method": o["method"], "path": o["path"], "status": o["status"],
                           "reachedByUi": bool(o["uiReached"])} for o in ops],
        "authSupport": auth, "errorHandlingSupport": err, "cacheCompatibility": cache,
        "performanceRisks": perf, "runtimeVerificationStatus": runtime,
        "automatedTestCoverage": test_text(at, bt),
        "overallIntegrationStatus": overall, "additionalStatuses": also,
        "relatedFindingIds": ids, "recommendedOwner": owner, "priority": priority,
        "hiddenGemsException": "UNDER DEVELOPMENT - INTENTIONALLY DEFERRED" if f == "FEAT-011" else None,
    })
features.sort(key=lambda r: int(r["id"][5:]))

# ---------------------------------------------------------------- counts
counts = collections.OrderedDict()


def count(key, value, formula, source):
    counts[key] = {"value": value, "formula": formula, "source": source}


present = [x for x in features if x["presence"] != "NOT_PRESENT"]
launch = [x for x in features if x["launchScope"] == "LAUNCH"]
count("featureRows", len(features), "len(features) + len(notPresentOrExcluded)", "04-product/MASTER_FEATURE_INVENTORY.json")
count("discoveredFeatures", len(present), "rows with presence != NOT_PRESENT", "04-product/MASTER_FEATURE_INVENTORY.json")
for p in ("PRESENT", "PARTIAL", "DECLARED_ONLY", "NOT_PRESENT"):
    count("presence_" + p, sum(x["presence"] == p for x in features), f"presence == {p}", "MASTER_FEATURE_MATRIX.json")
count("launchFeatures", len(launch), "launchScope == LAUNCH", "MASTER_FEATURE_MATRIX.json")
count("deferredFeatures", sum(x["launchScope"] == "DEFERRED" for x in features), "launchScope == DEFERRED (Hidden Gems)", "MASTER_FEATURE_MATRIX.json")
count("debugFeatures", sum(x["launchScope"] == "NOT_APPLICABLE" for x in features), "launchScope == NOT_APPLICABLE", "MASTER_FEATURE_MATRIX.json")
count("excludedOrUnknownScope", sum(x["launchScope"] in ("EXCLUDED", "UNKNOWN") for x in features), "launchScope in EXCLUDED, UNKNOWN", "MASTER_FEATURE_MATRIX.json")

scr = open(os.path.join(AUD, "01-frontend/SCREEN_INVENTORY.md")).read()
screen_ids = sorted(set(re.findall(r"^\| SCREEN-(\d+)", scr, re.M)), key=int)
routes = [s for s in screen_ids if int(s) < 500]
count("screens", len(screen_ids), "rows '| SCREEN-nnn' (route destinations plus sheets/dialogs)", "01-frontend/SCREEN_INVENTORY.md")
count("routeScreens", len(routes), "SCREEN ids < 500", "01-frontend/SCREEN_INVENTORY.md")
count("sheetsDialogs", len(screen_ids) - len(routes), "SCREEN ids >= 500", "01-frontend/SCREEN_INVENTORY.md")
count("unregisteredRoutes", 3, "SCREEN-025, 043, 044 (Reachability section)", "01-frontend/SCREEN_INVENTORY.md")

ui_lines = open(os.path.join(AUD, "01-frontend/USER_INTERACTIONS.md")).read().splitlines()
inter = 0
prev_table = False
for n, line in enumerate(ui_lines):
    if line.startswith("|") and not line.startswith("|---"):
        header = n + 1 < len(ui_lines) and ui_lines[n + 1].startswith("|---")
        if not header:
            inter += 1
count("userInteractions", inter, "table rows excluding header and separator rows", "01-frontend/USER_INTERACTIONS.md")

s = api["summary"]
count("applicationRoutes", s["applicationRoutes"], "summary.applicationRoutes", "02-backend/API_INVENTORY.json")
count("frameworkRoutes", s["frameworkRoutes"], "summary.frameworkRoutes", "02-backend/API_INVENTORY.json")
count("adminRoutes", s["adminOrReviewer"], "summary.adminOrReviewer", "02-backend/API_INVENTORY.json")
areq = load("01-frontend/API_REQUIREMENTS.json")["summary"]
count("androidOperations", areq["retrofitOperations"], "summary.retrofitOperations", "01-frontend/API_REQUIREMENTS.json")
count("androidOperationsReached", areq["reachedByProductionUiOrBackground"], "summary.reachedByProductionUiOrBackground", "01-frontend/API_REQUIREMENTS.json")
count("androidOperationsUnreached", len(areq["declaredButNotReached"]), "len(summary.declaredButNotReached) (missing frontend integrations)", "01-frontend/API_REQUIREMENTS.json")
count("backendRoutesWithoutAndroidMethod", s["applicationRoutes"] - areq["retrofitOperations"], "applicationRoutes - androidOperations (all intentional, UNUSED_ENDPOINTS.md section 1)", "02-backend + 01-frontend")
count("androidCallsWithoutRoute", 0, "endpoints with no backend route", "05-contracts/MISSING_ENDPOINTS.md section 1 / API_COMPATIBILITY_MATRIX.json")
missing_md = open(os.path.join(AUD, "05-contracts/MISSING_ENDPOINTS.md")).read()
sec2 = missing_md.split("## 2.")[1].split("## 3.")[0]
rows2 = [l for l in sec2.splitlines() if l.startswith("|") and not l.startswith("|---") and not l.startswith("| Need")]
count("dataNeedsWithoutOperation", len(rows2), "rows of MISSING_ENDPOINTS.md section 2", "05-contracts/MISSING_ENDPOINTS.md")
count("dataNeedsWithoutOperationNonDeferred", len([l for l in rows2 if "DEFERRED" not in l]), "section 2 rows not marked DEFERRED", "05-contracts/MISSING_ENDPOINTS.md")

fm = load("05-contracts/FIELD_LEVEL_MISMATCHES.json")["mismatches"]
es = collections.Counter(e["status"] for e in matrix["endpoints"])
fs = collections.Counter(x["status"] for x in matrix["fields"])
count("endpointsCompared", len(matrix["endpoints"]), "len(endpoints)", "05-contracts/API_COMPATIBILITY_MATRIX.json")
for k_ in ("COMPATIBLE", "COMPATIBLE_WITH_SEMANTIC_ISSUES", "COMPATIBLE_PAGE_1_ONLY", "INCOMPATIBLE"):
    count("endpoints_" + k_, es[k_], f"endpoints.status == {k_}", "05-contracts/API_COMPATIBILITY_MATRIX.json")
count("fieldRecords", len(matrix["fields"]), "len(fields)", "05-contracts/API_COMPATIBILITY_MATRIX.json")
count("fieldSemanticMismatch", fs["SEMANTIC_MISMATCH"], "fields.status == SEMANTIC_MISMATCH", "05-contracts/API_COMPATIBILITY_MATRIX.json")
count("fieldStructuralMismatch", fs["STRUCTURAL_MISMATCH"], "fields.status == STRUCTURAL_MISMATCH", "05-contracts/API_COMPATIBILITY_MATRIX.json")
count("contractMismatchRecords", len(fm), "len(mismatches)", "05-contracts/FIELD_LEVEL_MISMATCHES.json")

hg_ops = [o for o in matrix["endpoints"] if "hidden-gems" in o["path"]]
count("launchOps", len(matrix["endpoints"]) - len(hg_ops), "compared operations minus Hidden Gems operation", "05-contracts/API_COMPATIBILITY_MATRIX.json")
count("launchOpsFullyCompatible", sum(o["status"] == "COMPATIBLE" for o in matrix["endpoints"] if o not in hg_ops), "launch operations with status COMPATIBLE", "05-contracts/API_COMPATIBILITY_MATRIX.json")

DB_GAPS = [fid(n) for n in (1502, 1503, 1504, 1505)]
count("dbSchemaGaps", len(DB_GAPS), "canonical findings: " + ", ".join(DB_GAPS), "MASTER_FINDINGS.json")
count("absentPersistence", 4, "rows of 'Not persisted or absent' table (profiles/posts, Local Experiences, search history, travel intent)", "03-database/FEATURE_PERSISTENCE_MATRIX.md")
PERSIST_DEFECTS = [fid(n) for n in (518, 532, 4516)]
count("persistenceDefects", len(PERSIST_DEFECTS), "saved user data lost or not restored: " + ", ".join(PERSIST_DEFECTS), "MASTER_FINDINGS.json")
mock = open(os.path.join(AUD, "01-frontend/MOCK_AND_PLACEHOLDER_AUDIT.md")).read()
ph = mock.split("## Placeholders and interim values")[1].split("\n## ")[0]
ph_rows = [l for l in ph.splitlines() if l.startswith("|") and not l.startswith("|---") and not l.startswith("| Item")]
count("productionScreensFromMockData", 0, "no production screen filled from sample data", "01-frontend/MOCK_AND_PLACEHOLDER_AUDIT.md (Result)")
count("productionPlaceholders", len(ph_rows), "rows of 'Placeholders and interim values in production code'", "01-frontend/MOCK_AND_PLACEHOLDER_AUDIT.md")
count("contentDependencies", 21, "DEP-3000..3020", "06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md")
count("contentMissingFreshLive", 17, "DEP-3000..3016", "06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md")
count("contentMissingAfterRestore", 15, "17 - DEP-3000, DEP-3001", "06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md")
count("contentPresentFresh", 2, "DEP-3018, 3019", "06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md")
count("contentAvailableAfterRestore", 5, "DEP-3000, 3001, 3018, 3019, 3020", "06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md")
count("contentLaunchDenominator", 20, "21 - DEP-3017 (Hidden Gems, deferred)", "06-data-readiness/CONTENT_DEPENDENCY_MATRIX.md")
count("emptyContentSections", 10, "content sections empty to the first user after catalogue restore", "06-data-readiness/EMPTY_EXPERIENCE_AUDIT.md")
count("paidApiRisks", 5, "rows of section 4 'Paid-API consumption risks' (1010, 1011, 524, 4002, 4001)", "08-performance/PAID_API_CONSUMPTION_AUDIT.md")
AUTH = [fid(n) for n in (509, 1018, 1011, 1019, 2504, 2507, 4502, 4503, 4504, 4507, 4514)]
assert all(a in by_id for a in AUTH)
count("authIssues", len(AUTH), "canonical findings: " + ", ".join(AUTH) + " (AUTHENTICATION_AUDIT.md section 1)", "MASTER_FINDINGS.json")

trace = load("07-integration/INTEGRATION_TRACE_MATRIX.json")
j17 = trace["journeys"]
jadd = trace["additionalJourneys"]
ver = collections.Counter(j["verification"]["overall"] for j in j17)
outc = collections.Counter(j["outcome"].split(" (")[0] for j in j17)
count("journeysTotal", len(j17) + len(jadd), "len(journeys) + len(additionalJourneys)", "07-integration/INTEGRATION_TRACE_MATRIX.json")
count("journeys17", len(j17), "len(journeys)", "07-integration/INTEGRATION_TRACE_MATRIX.json")
count("journeysFullyRuntimeVerified", 0, "no journey verified end to end (TEST-3516 BLOCKED)", "07-integration/INTEGRATION_TRACE_MATRIX.json")
count("j17ServerAndNetwork", ver["PARTIAL RUNTIME: SERVER + ANDROID NETWORK/MAPPING"], "verification.overall", "INTEGRATION_TRACE_MATRIX.json")
count("j17ServerOnly", ver["PARTIAL RUNTIME: SERVER ONLY"], "verification.overall", "INTEGRATION_TRACE_MATRIX.json")
count("j17AbsenceConfirmed", ver["ABSENCE CONFIRMED AT RUNTIME (404)"], "verification.overall", "INTEGRATION_TRACE_MATRIX.json")
count("j17StaticOnly", ver["STATIC ONLY"], "verification.overall", "INTEGRATION_TRACE_MATRIX.json")
add_rt = [j for j in jadd if "runtime" in str(j["tracedByG"])]
count("jAddPartialRuntime", len(add_rt), "additionalJourneys with 'runtime' in tracedByG", "INTEGRATION_TRACE_MATRIX.json")
count("jAddStaticOnly", len(jadd) - len(add_rt), "other additionalJourneys (static reading only)", "INTEGRATION_TRACE_MATRIX.json")
count("journeysPartialRuntime", ver["PARTIAL RUNTIME: SERVER + ANDROID NETWORK/MAPPING"] + ver["PARTIAL RUNTIME: SERVER ONLY"] + len(add_rt), "j17ServerAndNetwork + j17ServerOnly + jAddPartialRuntime", "INTEGRATION_TRACE_MATRIX.json")
count("journeysStaticOnly", ver["STATIC ONLY"] + len(jadd) - len(add_rt), "j17StaticOnly + jAddStaticOnly", "INTEGRATION_TRACE_MATRIX.json")
count("journeysDeviceBlocked", len(j17), "all section-17 journeys have device steps BLOCKED (TEST-3516)", "INTEGRATION_TRACE_MATRIX.json")
for k_ in sorted(outc):
    count("outcome_" + k_, outc[k_], f"journeys.outcome == {k_}", "INTEGRATION_TRACE_MATRIX.json")
lj = [j for j in j17 if j["launchScope"] == "LAUNCH"]
count("launchJourneys17", len(lj), "journeys with launchScope LAUNCH", "INTEGRATION_TRACE_MATRIX.json")
count("launchJourneys17ServerAndNetwork", sum(j["verification"]["overall"].startswith("PARTIAL RUNTIME: SERVER + ") for j in lj), "launch journeys with server + Android network runtime", "INTEGRATION_TRACE_MATRIX.json")
count("launchJourneys17Works", sum(j["outcome"] == "WORKS" for j in lj), "launch journeys outcome WORKS (partial runtime)", "INTEGRATION_TRACE_MATRIX.json")

tests = load("11-testing/TEST_RESULTS.json")
have = {t["testId"] for t in tests["tests"]}
added = False
for agent in ("J", "K"):
    jt = load(f"tests/{agent}.json", TMP)
    jt = jt if isinstance(jt, list) else jt["tests"]
    missing = [t for t in jt if t["testId"] not in have]
    if not missing:
        continue
    added = True
    for t in missing:
        t = dict(t)
        t["agent"] = agent
        tests["tests"].append(t)
    c = collections.Counter(t["status"] for t in tests["tests"])
    tests["totals"] = {"records": len(tests["tests"]), "executed": c["PASS"] + c["FAIL"], "PASS": c["PASS"],
                       "FAIL": c["FAIL"], "BLOCKED": c["BLOCKED"], "NOT EXECUTED": c["NOT EXECUTED"],
                       "NOT APPLICABLE": c["NOT APPLICABLE"]}
    jc = collections.Counter(t["status"] for t in missing)
    if isinstance(tests["byAgent"], dict):
        sample = next(iter(tests["byAgent"].values()))
        entry = {k_: 0 for k_ in sample}
        entry.update({"records": len(missing), "executed": jc["PASS"] + jc["FAIL"], "PASS": jc["PASS"],
                      "FAIL": jc["FAIL"], "BLOCKED": jc["BLOCKED"], "NOT EXECUTED": jc["NOT EXECUTED"]})
        tests["byAgent"][agent] = {k_: entry.get(k_, 0) for k_ in sample}
if added:
    dump(tests, os.path.join(AUD, "11-testing/TEST_RESULTS.json"))
tc = collections.Counter(t["status"] for t in tests["tests"])
count("testRecords", len(tests["tests"]), "len(tests) (includes J TEST-5500..5503 and K TEST-6500, added by K)", "11-testing/TEST_RESULTS.json")
count("testsExecuted", tc["PASS"] + tc["FAIL"], "PASS + FAIL", "11-testing/TEST_RESULTS.json")
for k_ in ("PASS", "FAIL", "BLOCKED", "NOT EXECUTED"):
    count("tests_" + k_.replace(" ", "_"), tc[k_], f"status == {k_}", "11-testing/TEST_RESULTS.json")

for k_, v in master["counts"].items():
    count("findings_" + k_, v, f"MASTER_FINDINGS.json counts.{k_}", "MASTER_FINDINGS.json")
own = sum(len(load(r)["findings"]) for r in SOURCES)
count("ownerFindingRecords", own, "sum of len(findings) over the 10 owner files", "01..10 *_FINDINGS.json")
count("reviewerOnlyFindings", len(records) - own, "FINDING-5501, FINDING-5502", "12-review/DISPUTED_FINDINGS.json")
for flag in ("blocksLaunch", "blocksSeeding", "blocksIntegration"):
    for val, lab in ((True, "true"), ("UNKNOWN", "unknown")):
        count(f"{flag}_{lab}", sum(r[flag] is val if val is True else r[flag] == val for r in canonical), f"canonical {flag} == {lab}", "MASTER_FINDINGS.json")
for sv in ("P1", "P2"):
    count(f"blocksLaunch_true_{sv}", sum(r["blocksLaunch"] is True and r["severity"] == sv for r in canonical), f"canonical {sv} with blocksLaunch true", "MASTER_FINDINGS.json")
count("P1_blocksLaunch_unknown", sum(r["severity"] == "P1" and r["blocksLaunch"] == "UNKNOWN" for r in canonical), "canonical P1 with blocksLaunch UNKNOWN", "MASTER_FINDINGS.json")
count("P1_blocksLaunch_false", sum(r["severity"] == "P1" and r["blocksLaunch"] is False for r in canonical), "canonical P1 with blocksLaunch false", "MASTER_FINDINGS.json")

# Feature coverage over launch-scope features (Hidden Gems and debug excluded by construction).
ov = collections.Counter(x["overallIntegrationStatus"] for x in launch)
for k_ in ("FULLY INTEGRATED AND VERIFIED", FV, PI, BR, BM, FM, "DATABASE SUPPORT MISSING", CM, "MOCK DATA ONLY", EX, "UNKNOWN"):
    count("launchOverall_" + k_, ov[k_], f"launch features with overallIntegrationStatus == {k_}", "MASTER_FEATURE_MATRIX.json")


def applicable(key):
    return [x for x in launch if x[key] != NA]


fe = [x for x in launch if x["androidUiStatus"] != NA]
fe_ok = [x for x in fe if x["androidUiStatus"] == I and x["androidBusinessLogicStatus"] == I and x["androidApiClientStatus"] in (I, NA)]
count("cov_frontend_num", len(fe_ok), "launch features with UI and logic IMPLEMENTED and API client IMPLEMENTED or NOT_APPLICABLE", "MASTER_FEATURE_MATRIX.json")
count("cov_frontend_den", len(fe), "launch features with androidUiStatus != NOT_APPLICABLE", "MASTER_FEATURE_MATRIX.json")
be_ = applicable("backendEndpointStatus")
count("cov_backend_num", sum(x["backendEndpointStatus"] == I and x["backendBusinessLogicStatus"] == I for x in be_), "launch features with backend endpoint and logic IMPLEMENTED", "MASTER_FEATURE_MATRIX.json")
count("cov_backend_den", len(be_), "launch features with backendEndpointStatus != NOT_APPLICABLE", "MASTER_FEATURE_MATRIX.json")
db_ = applicable("databaseSupportStatus")
count("cov_db_num", sum(x["databaseSupportStatus"] == I for x in db_), "launch features with databaseSupportStatus IMPLEMENTED", "MASTER_FEATURE_MATRIX.json")
count("cov_db_den", len(db_), "launch features with databaseSupportStatus != NOT_APPLICABLE", "MASTER_FEATURE_MATRIX.json")
connected = [x for x in launch if all(x[k_] == I for k_ in ("androidUiStatus", "androidBusinessLogicStatus", "androidApiClientStatus", "backendEndpointStatus", "backendBusinessLogicStatus", "databaseSupportStatus"))]
count("connectedInCode", len(connected), "launch features with all six Android/backend/DB component statuses IMPLEMENTED (code, not runtime verified): " + ", ".join(x["id"] for x in connected), "MASTER_FEATURE_MATRIX.json")
six = ("androidUiStatus", "androidBusinessLogicStatus", "androidApiClientStatus", "backendEndpointStatus", "backendBusinessLogicStatus", "databaseSupportStatus")
wired = [x for x in launch if all(x[k_] in (I, P, B) for k_ in six)]
count("wiredAllLayers", len(wired), "launch features where none of the six Android/backend/DB statuses is MISSING or NOT_APPLICABLE: " + ", ".join(x["id"] for x in wired), "MASTER_FEATURE_MATRIX.json")
no_be = [x for x in launch if x["backendEndpointStatus"] == M or x["backendBusinessLogicStatus"] == M]
count("launchBackendMissing", len(no_be), "launch features with a backend status MISSING", "MASTER_FEATURE_MATRIX.json")
ui_only = [x for x in launch if x["androidUiStatus"] in (I, P) and x["androidBusinessLogicStatus"] == M]
count("uiOnly", len(ui_only), "launch features with Android UI present and business logic MISSING: " + ", ".join(x["id"] for x in ui_only), "MASTER_FEATURE_MATRIX.json")
tested = [x for x in launch if "Android: none" not in x["automatedTestCoverage"] or "Backend: none" not in x["automatedTestCoverage"]]
count("launchFeaturesWithRepoTests", len(tested), "launch features with at least one repository test module or file mapped", "MASTER_FEATURE_MATRIX.json")
count("androidTestAnnotations", sum(ANDROID_TESTS.values()), "@Test under src/test, src/testDebug, src/testDemo of android/app, core/*, feature/*", "repository source at snapshot")

feature_matrix = {
    "agent": "K", "phase": 6, "snapshotSha": SHA,
    "legend": {
        "componentStatus": [I, P, M, B, NA, D, U],
        "requiredContentAvailability": [AV, MS, UG, NR, NA, D],
        "apiContractCompatibility": [CO, SE, P1O, NA, NP],
        "overallIntegrationStatus": ["FULLY INTEGRATED AND VERIFIED", FV, PI, BR, BM, FM, "DATABASE SUPPORT MISSING",
                                     CM, "MOCK DATA ONLY", EX, IDF, NAP, U],
        "note": "Component statuses describe code at the snapshot. No feature is FULLY INTEGRATED AND VERIFIED "
                "because no Android build or device run was possible.",
    },
    "features": features,
}

dump(master, os.path.join(AUD, "MASTER_FINDINGS.json"))
dump(feature_matrix, os.path.join(AUD, "MASTER_FEATURE_MATRIX.json"))
dump({"agent": "K", "snapshotSha": SHA, "generator": "TMP/K/model.py", "counts": counts}, os.path.join(K, "COUNTS.json"))
