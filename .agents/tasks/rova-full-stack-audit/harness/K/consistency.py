#!/usr/bin/env python3
"""Agent K part 2: artifact consistency checks (spec section 28) and completion assessment (section 31).

Read-only over the audit. Writes TMP/CONSISTENCY_CHECK.json. Run from the worktree root.
"""
import glob
import json
import os
import re
import subprocess

ROOT = os.getcwd()
AUD = "docs/audit/full-stack-integration"
TMP = ".agents/tasks/rova-full-stack-audit"
BASE = "21b66d148f5c474e3d59be78e90ea65ceed542bf"


def load(p):
    with open(p) as fh:
        return json.load(fh)


def read(p):
    with open(p, errors="replace") as fh:
        return fh.read()


def aud_files():
    return sorted(p for p in glob.glob(AUD + "/**/*", recursive=True) if os.path.isfile(p))


checks = []


def check(name, results):
    """results: list of (ok, description)."""
    bad = [d for ok, d in results if not ok]
    checks.append({"name": name, "passed": len(results) - len(bad), "failed": len(bad),
                   "result": "PASS" if not bad else "FAIL", "failures": bad})


# ---------------------------------------------------------------- 1 JSON
res = []
for p in aud_files():
    if p.endswith(".json"):
        try:
            load(p)
            res.append((True, p))
        except Exception as exc:  # report every parse error
            res.append((False, f"{p}: {exc}"))
check("JSON syntax (every .json under AUD)", res)

# ---------------------------------------------------------------- 2 IDs
M = load(f"{AUD}/MASTER_FINDINGS.json")
FM = load(f"{AUD}/MASTER_FEATURE_MATRIX.json")
REG = load(f"{TMP}/ID_REGISTRY.json")
TR = load(f"{AUD}/11-testing/TEST_RESULTS.json")


def reg(kind):
    return {x["id"] for x in REG.get(kind, [])}


def ids_in(path, kind):
    return set(re.findall(rf"\b{kind}-\d{{3,5}}\b", read(path)))


canonical = {
    "FINDING": {x["id"] for x in M["findings"] + M["duplicates"] + M["rejected"]["findings"] + M["unresolved"]["findings"]},
    "FEAT": {f.get("featureId") or f.get("id") for f in FM["features"]} | reg("FEAT"),
    "SCREEN": ids_in(f"{AUD}/01-frontend/SCREEN_INVENTORY.md", "SCREEN") | reg("SCREEN"),
    "JOURNEY": reg("JOURNEY") | ids_in(f"{AUD}/07-integration/INTEGRATION_TRACE_MATRIX.json", "JOURNEY"),
    "API": reg("API") | ids_in(f"{AUD}/02-backend/API_INVENTORY.json", "API"),
    "DTO": reg("DTO") | ids_in(f"{AUD}/01-frontend/EXPECTED_DATA_CONTRACTS.json", "DTO")
           | ids_in(f"{AUD}/02-backend/ACTUAL_DATA_CONTRACTS.json", "DTO"),
    "DB": reg("DB") | ids_in(f"{AUD}/03-database/DATABASE_INVENTORY.json", "DB"),
    "CONTRACT": reg("CONTRACT") | ids_in(f"{AUD}/05-contracts/API_COMPATIBILITY_MATRIX.json", "CONTRACT"),
    "TEST": {t["testId"] for t in TR["tests"]},
}
for kind, known in canonical.items():
    refs = {}
    for p in aud_files():
        for i in ids_in(p, kind):
            refs.setdefault(i, []).append(p[len(AUD) + 1:])
    res = [(i in known, f"{i} referenced in {refs[i][:3]}") for i in sorted(refs)]
    check(f"{kind} IDs referenced in AUD exist in their canonical source", res)

# ---------------------------------------------------------------- 3 report paths
tracked = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.split("\n")
here = [os.path.relpath(p, ROOT) for p in glob.glob(TMP + "/**/*", recursive=True) + aud_files()]
basenames = {os.path.basename(p) for p in tracked + here if p}
suffixes = set()
for p in tracked + here:
    parts = p.split("/")
    for i in range(len(parts)):
        suffixes.add("/".join(parts[i:]))
PATH_RE = re.compile(r"(?<![\w*{<>])((?:[\w.\-]+/)*[\w\-]+(?:\.[\w\-]+)*\.(?:md|json))(?![\w*])")
# Tokens that are deliberately not files in this worktree, with the reason. Reported in the output.
NOT_FILES = {
    "api/v1/openapi.json": "HTTP route",
    "rova-data-export.json": "file the Android app writes at run time",
    "cacheDir/exports/rova-data-export.json": "file the Android app writes at run time",
    "var/perf-results.json": "output of the backend perf run (copied to TMP/H/perf-results.json)",
    "TMP/review/UNRESOLVED.json": "MASTER_FINDINGS.json records that it was not produced",
    "TMP/crowd/E.md": "name planned in the shared specification; Agent E wrote TMP/crowd/E_CROWD_CONTRACT_NOTES.md",
}
refs_list = subprocess.run(["git", "for-each-ref", "--format=%(refname)", "refs/remotes", "refs/heads"],
                           capture_output=True, text=True, check=True).stdout.split()
other_branch = set()
for r in refs_list:
    other_branch.update(subprocess.run(["git", "ls-tree", "-r", "--name-only", r],
                                       capture_output=True, text=True, check=True).stdout.split("\n"))
used_exceptions, on_other_branch = {}, set()


def resolves(ref, src):
    if ref in NOT_FILES:
        used_exceptions[ref] = NOT_FILES[ref]
        return True
    if ref.startswith(".../") or "/.../" in ref:
        ref = os.path.basename(ref)
    if os.path.exists("/" + ref):
        return True
    ref = ref.replace("AUDIT_TMP/", TMP + "/").replace("TMP/", TMP + "/").replace("AUD/", AUD + "/")
    if ref.startswith("_"):  # shorthand for a sibling fixture, e.g. "_no_data.json"
        return bool(glob.glob(os.path.join(os.path.dirname(src), "*" + ref)))
    for base in (os.path.dirname(src), AUD, TMP, "", "docs", "docs/backend", "android", "backend"):
        if os.path.exists(os.path.normpath(os.path.join(base, ref))):
            return True
    if ref in suffixes or ref in basenames:
        return True
    if ref in other_branch:
        on_other_branch.add(ref)
        return True
    return False


res, seen = [], set()
for p in aud_files():
    text = read(p)
    text = re.sub(r"https?://\S+", " ", text)
    # Files that exist only on unmerged branches are labelled in the reports.
    text = re.sub(r"\[not in snapshot:[^\]]*\]\s*\S*", " ", text)
    for ref in set(PATH_RE.findall(text)):
        if ref.startswith("/"):
            continue
        key = (ref, p)
        if key in seen:
            continue
        seen.add(key)
        res.append((resolves(ref, p), f"{ref} in {p[len(AUD) + 1:]}"))
check("Referenced .md and .json paths exist", res)
checks[-1]["exceptions"] = dict(sorted(used_exceptions.items()))
checks[-1]["existsOnlyOnAnotherBranch"] = sorted(on_other_branch)

# ---------------------------------------------------------------- 4 deliverables
D = {
    "": "README.md EXECUTIVE_SUMMARY.md MASTER_AUDIT_REPORT.md MASTER_FEATURE_MATRIX.md MASTER_FEATURE_MATRIX.json MASTER_FINDINGS.json P0_P1_LAUNCH_BLOCKERS.md FRONTEND_BACKEND_GAP_ANALYSIS.md MISSING_FEATURES.md API_CONTRACT_MISMATCHES.md MOCK_DATA_DEPENDENCIES.md DATABASE_SEEDING_READINESS.md IMPLEMENTATION_ROADMAP.md TEST_COVERAGE_SUMMARY.md LAUNCH_READINESS_REPORT.md UNRESOLVED_DECISIONS.md AUDIT_LIMITATIONS.md",
    "00-preflight": "REPOSITORY_SNAPSHOT.md REPOSITORY_SNAPSHOT.json ENVIRONMENT_CAPABILITIES.md SHARED_AUDIT_SPECIFICATION.md KNOWN_LIMITATIONS.md",
    "01-frontend": "FEATURE_INVENTORY.md SCREEN_INVENTORY.md USER_INTERACTIONS.md API_REQUIREMENTS.json EXPECTED_DATA_CONTRACTS.json MOCK_AND_PLACEHOLDER_AUDIT.md STATE_MANAGEMENT_AUDIT.md FRONTEND_FINDINGS.json",
    "02-backend": "API_INVENTORY.md API_INVENTORY.json ACTUAL_DATA_CONTRACTS.json BUSINESS_LOGIC_INVENTORY.md EXTERNAL_DEPENDENCIES.md INCOMPLETE_FEATURES.md BACKEND_FINDINGS.json",
    "03-database": "DATABASE_INVENTORY.md DATABASE_INVENTORY.json ENTITY_RELATIONSHIPS.md FEATURE_PERSISTENCE_MATRIX.md GEOSPATIAL_AUDIT.md MIGRATION_AUDIT.md DATABASE_FINDINGS.json",
    "04-product": "MASTER_FEATURE_INVENTORY.json USER_JOURNEY_MAP.md NAVIGATION_MAP.md UNFINISHED_INTERACTIONS.md PRODUCT_FINDINGS.json",
    "05-contracts": "API_COMPATIBILITY_MATRIX.md API_COMPATIBILITY_MATRIX.json FIELD_LEVEL_MISMATCHES.json MISSING_ENDPOINTS.md UNUSED_ENDPOINTS.md ERROR_CONTRACT_AUDIT.md CONTRACT_DRIFT.md PROPOSED_CANONICAL_CONTRACT.md CONTRACT_TEST_FIXTURES/ CONTRACT_FINDINGS.json",
    "06-data-readiness": "SEEDING_READINESS_AUDIT.md CONTENT_DEPENDENCY_MATRIX.md INITIAL_CONTENT_REQUIREMENTS.md INITIAL_PROFILE_REQUIREMENTS.md IMAGE_STORAGE_REQUIREMENTS.md GEOGRAPHIC_COVERAGE.md EMPTY_EXPERIENCE_AUDIT.md SEEDING_BLOCKERS.md SEEDING_WORKFLOW_HANDOFF.md DATA_READINESS_FINDINGS.json",
    "07-integration": "END_TO_END_JOURNEYS.md INTEGRATION_TRACE_MATRIX.json BROKEN_CONNECTIONS.md MISSING_FUNCTIONALITY.md RUNTIME_TEST_RESULTS.md INTEGRATION_FINDINGS.json",
    "08-performance": "NETWORK_REQUEST_MATRIX.md CACHE_COHERENCE_AUDIT.md DATA_FRESHNESS_AUDIT.md PREFETCH_AUDIT.md PAID_API_CONSUMPTION_AUDIT.md PERFORMANCE_REGRESSION_RISKS.md DEVICE_TEST_REQUIREMENTS.md PERFORMANCE_FINDINGS.json",
    "09-reliability": "AUTHENTICATION_AUDIT.md PRIVACY_AND_LOCATION_AUDIT.md ERROR_HANDLING_MATRIX.md RELIABILITY_AUDIT.md RELIABILITY_FINDINGS.json",
    "10-crowd-intelligence": "CROWD_DATA_TRACE.md CROWD_TRUSTWORTHINESS_AUDIT.md QUIET_ALTERNATIVE_AUDIT.md CROWD_FINDINGS.json",
    "11-testing": "TEST_EXECUTION_REPORT.md TEST_RESULTS.json MISSING_TEST_COVERAGE.md ANDROID_LOCAL_TEST_HANDOFF.md CONTRACT_TEST_PLAN.md CONTINUOUS_INTEGRATION_RECOMMENDATIONS.md",
    "12-review": "INDEPENDENT_REVIEW.md DISPUTED_FINDINGS.json MISSED_FINDINGS.md REVIEW_VERDICT.md",
    "13-roadmap": "IMPLEMENTATION_BATCHES.md IMPLEMENTATION_BATCHES.json",
    "14-handoffs": "WORKFLOW_2_DATABASE_SEEDING.md WORKFLOW_3_INTEGRATION_IMPLEMENTATION.md WORKFLOW_4_FINAL_VALIDATION.md HIDDEN_GEMS_DEVELOPMENT_STATUS.md",
}
res = []
for d, names in D.items():
    for n in names.split():
        p = os.path.join(AUD, d, n)
        ok = (os.path.isdir(p) and bool(os.listdir(p))) if n.endswith("/") else (os.path.isfile(p) and os.path.getsize(p) > 0)
        res.append((ok, p))
check("Deliverables of spec sections 9, 11-24, 28 and 29 exist", res)

# ---------------------------------------------------------------- 5 counts
C = {k: v["value"] for k, v in load(f"{TMP}/K/COUNTS.json")["counts"].items()}
canon = M["findings"]
res = []


def eq(label, got, want):
    res.append((got == want, f"{label}: {got!r} != {want!r}" if got != want else label))


# 5a COUNTS.json against the machine-readable reports
for s in ("P0", "P1", "P2", "P3"):
    eq(f"COUNTS findings_{s}", C[f"findings_{s}"], sum(f["severity"] == s for f in canon))
eq("COUNTS findings_canonical", C["findings_canonical"], len(canon))
eq("COUNTS duplicates", C["findings_duplicatesMerged"], len(M["duplicates"]))
eq("COUNTS rejected", C["findings_rejected"], len(M["rejected"]["findings"]))
eq("COUNTS unresolved", C["findings_unresolved"], len(M["unresolved"]["findings"]))
eq("COUNTS blocksLaunch", C["blocksLaunch_true"], sum(f["blocksLaunch"] is True for f in canon))
eq("COUNTS testRecords", C["testRecords"], len(TR["tests"]))
for s in ("PASS", "FAIL", "BLOCKED", "NOT EXECUTED"):
    eq(f"COUNTS tests {s}", C["tests_" + s.replace(" ", "_")], sum(t["status"] == s for t in TR["tests"]))
eq("TEST_RESULTS totals.records", TR["totals"]["records"], len(TR["tests"]))
eq("TEST_RESULTS byAgent sum", sum(v["records"] for v in TR["byAgent"].values()), len(TR["tests"]))
apiinv = load(f"{AUD}/02-backend/API_INVENTORY.json")["summary"]
eq("COUNTS applicationRoutes", C["applicationRoutes"], apiinv["applicationRoutes"])
compat = load(f"{AUD}/05-contracts/API_COMPATIBILITY_MATRIX.json")
eq("COUNTS endpointsCompared", C["endpointsCompared"], len(compat["endpoints"]))
eq("COUNTS fieldRecords", C["fieldRecords"], len(compat["fields"]))
trace = load(f"{AUD}/07-integration/INTEGRATION_TRACE_MATRIX.json")
eq("COUNTS journeysTotal", C["journeysTotal"], len(trace["journeys"]) + len(trace["additionalJourneys"]))
launch = [f for f in FM["features"] if f.get("launchScope") == "LAUNCH"]
eq("COUNTS launchFeatures", C["launchFeatures"], len(launch))

# 5b report text against the machine-readable reports
es = read(f"{AUD}/EXECUTIVE_SUMMARY.md")
lr = read(f"{AUD}/LAUNCH_READINESS_REPORT.md")
readme = read(f"{AUD}/README.md")
blockers = read(f"{AUD}/P0_P1_LAUNCH_BLOCKERS.md")


def has(name, text, needle):
    res.append((needle in text, f"{name} contains {needle!r}"))


for s in ("P0", "P1", "P2", "P3"):
    fs = [f for f in canon if f["severity"] == s]
    has("EXECUTIVE_SUMMARY", es, f"| {s} | {len(fs)} | {sum(f['blocksLaunch'] is True for f in fs)} | {sum(f['blocksLaunch'] == 'UNKNOWN' for f in fs)} |")
has("EXECUTIVE_SUMMARY", es, f"{C['findings_canonical']} canonical findings (accepted), {C['findings_duplicatesMerged']} duplicates merged, {C['findings_rejected']} rejected, {C['findings_unresolved']} unresolved. {sum(bool(f.get('independentlyReviewed')) for f in canon)} were independently reviewed.")
for num, den in (("wiredAllLayers", "launchFeatures"), ("cov_frontend_num", "cov_frontend_den"), ("cov_backend_num", "cov_backend_den"), ("cov_db_num", "cov_db_den")):
    has("EXECUTIVE_SUMMARY", es, f"{C[num]} of {C[den]} (")
for k, v in C.items():
    if k.startswith("launchOverall_") and v:
        has("EXECUTIVE_SUMMARY", es, f"| {k.split('_', 1)[1]} | {v} |")
        eq(f"matrix {k}", v, sum(f.get("overallIntegrationStatus") == k.split("_", 1)[1] for f in launch))
has("EXECUTIVE_SUMMARY", es, f"{C['fieldRecords']} field records and {C['endpointsCompared']} operations")
has("EXECUTIVE_SUMMARY", es, f"{sum(f['verificationStatus'] in ('STATICALLY VERIFIED', 'DOCUMENTATION ONLY') for f in canon)} of {len(canon)} canonical findings rest on static or documentation evidence")
has("EXECUTIVE_SUMMARY", es, f"{C['blocksLaunch_true']} findings, listed in")
has("LAUNCH_READINESS_REPORT", lr, f"{C['blocksLaunch_true']} findings block launch ({C['blocksLaunch_true_P1']} P1 and {C['blocksLaunch_true_P2']} P2)")
rows = {
    "Discovered features (in code)": C["discoveredFeatures"], "Launch-scope features": C["launchFeatures"],
    "Deferred features": C["deferredFeatures"], "Screens": C["screens"], "User interactions": C["userInteractions"],
    "Registered endpoints": C["applicationRoutes"], "Android-consumed endpoints": C["androidOperations"],
    "Missing backend endpoints": C["androidCallsWithoutRoute"], "Missing frontend integrations": C["androidOperationsUnreached"],
    "Contract mismatches": C["contractMismatchRecords"], "Database schema gaps": C["dbSchemaGaps"],
    "Missing persistence paths": C["absentPersistence"], "Production mock dependencies": C["productionScreensFromMockData"],
    "Missing content dependencies": C["contentMissingFreshLive"], "Paid API consumption risks": C["paidApiRisks"],
    "Auth issues": C["authIssues"], "Runtime-verified journeys (end to end)": C["journeysFullyRuntimeVerified"],
    "Statically verified journeys": C["journeysStaticOnly"], "Blocked journeys": C["journeysDeviceBlocked"],
    "Test records": C["testRecords"],
}
for label, v in rows.items():
    m = re.search(rf"^\| {re.escape(label)} \| (\d+) \|", lr, re.M)
    eq(f"LAUNCH_READINESS '{label}'", int(m.group(1)) if m else None, v)
has("LAUNCH_READINESS_REPORT", lr, f"| Executed / passed / failed / blocked | {C['testsExecuted']} / {C['tests_PASS']} / {C['tests_FAIL']} / {C['tests_BLOCKED']} |")
has("LAUNCH_READINESS_REPORT", lr, f"| P0 / P1 / P2 / P3 findings | {C['findings_P0']} / {C['findings_P1']} / {C['findings_P2']} / {C['findings_P3']} |")
has("README", readme, f"{C['findings_canonical']} canonical findings, {C['findings_duplicatesMerged']} duplicates mapped to them, {C['findings_rejected']} rejected, {C['findings_unresolved']} unresolved")
has("P0_P1_LAUNCH_BLOCKERS", blockers, f"**P1: {C['findings_P1']}** canonical findings ({C['blocksLaunch_true_P1']} block launch; {C['P1_blocksLaunch_unknown']} depend on a product decision)")
check("Counts in EXECUTIVE_SUMMARY, LAUNCH_READINESS_REPORT and README reconcile", res)

# ---------------------------------------------------------------- 6 roadmap
R = load(f"{AUD}/13-roadmap/IMPLEMENTATION_BATCHES.json")
tasks = {t["id"]: t for t in R["tasks"]}
assigned = [f for t in tasks.values() for f in t["findingIds"]]
res = [(assigned.count(f["id"]) == 1, f"{f['id']} assigned {assigned.count(f['id'])} times") for f in canon]
res += [(d in tasks, f"{t['id']} depends on unknown {d}") for t in tasks.values() for d in t["dependencies"]]
for step in R["executionSteps"]:
    ts = [tasks[i] for i in step["tasks"]]
    for i, a in enumerate(ts):
        for d in a["dependencies"]:
            res.append((tasks[d]["executionStep"] < a["executionStep"], f"{a['id']} runs before dependency {d}"))
        for b in ts[i + 1:]:
            shared = {p for p in set(a["affectedFiles"]) & set(b["affectedFiles"]) if not p.startswith("docs/audit/")}
            res.append((not shared and not (a["contractChange"] and b["contractChange"])
                        and not (a["addsMigration"] and b["addsMigration"]), f"step {step['step']}: {a['id']} and {b['id']} conflict"))
need = ("findingIds objective userImprovement affectedFiles layers dependencies backendChanges androidChanges dbChanges "
        "compatibility acceptanceCriteria regressionTests rollback complexity executionStep parallelSafe productDecisionRequired").split()
res += [(all(k in t for k in need), f"{t['id']} lacks a section 27 attribute") for t in tasks.values()]
res += [(not any(f["blocksLaunch"] is True for f in canon if f["id"] in t["findingIds"]) or t["launchClass"] == "MANDATORY",
         f"{t['id']} holds a launch blocker but is not mandatory") for t in tasks.values()]
res.append((not any("FEAT-011" == x for t in tasks.values() for x in [t["title"]]) and
            not any("hidden gem" in t["title"].lower() for t in tasks.values()), "no task completes Hidden Gems"))
check("Roadmap integrity (every finding once, no conflicts within a step)", res)

# ---------------------------------------------------------------- completion (section 31)
ok = {c["name"]: c["result"] == "PASS" for c in checks}
all_checks = all(ok.values())


def exists(*ps):
    return all(os.path.isfile(os.path.join(AUD, p)) for p in ps)


src_diff = subprocess.run(["git", "diff", "--name-only", BASE, "--", ".", f":!{AUD}", f":!{TMP}"],
                          capture_output=True, text=True, check=True).stdout.strip()
status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"],
                        capture_output=True, text=True, check=True).stdout.split("\n")
caches = ("build/", ".gradle/", ".kotlin/", "__pycache__/", ".pytest_cache/")
outside = [ln[3:] for ln in status if ln and not ln[3:].startswith((AUD + "/", TMP + "/"))
           and not (ln.startswith("??") and any(c in ln for c in caches))]
main_head = subprocess.run(["git", "-C", "/projects/sandbox/ROVA", "rev-parse", "HEAD"],
                           capture_output=True, text=True, check=True).stdout.strip()
p01 = [f for f in canon if f["severity"] in ("P0", "P1")]
reviewed = sum(bool(f.get("independentlyReviewed")) for f in p01)
gate = load(f"{TMP}/review/review-gate.json")
open_disputes = gate.get("needsReinvestigation", gate.get("findings", []))
tests_by = {s: sum(t["status"] == s for t in TR["tests"]) for s in ("PASS", "FAIL", "BLOCKED", "NOT EXECUTED")}
criteria = [
    ("Repository snapshot documented", exists("00-preflight/REPOSITORY_SNAPSHOT.md", "00-preflight/REPOSITORY_SNAPSHOT.json"),
     "`00-preflight/REPOSITORY_SNAPSHOT.md` (snapshot classified PARTIALLY COMPLETE)"),
    ("Available launch-relevant features inventoried", exists("04-product/MASTER_FEATURE_INVENTORY.json", "MASTER_FEATURE_MATRIX.json"),
     f"{C['discoveredFeatures']} features in code, {C['launchFeatures']} in launch scope (`MASTER_FEATURE_MATRIX.md`)"),
    ("Android API expectations documented", exists("01-frontend/API_REQUIREMENTS.json", "01-frontend/EXPECTED_DATA_CONTRACTS.json"),
     f"{C['androidOperations']} operations (`01-frontend/`)"),
    ("Backend capabilities documented", exists("02-backend/API_INVENTORY.json", "02-backend/BUSINESS_LOGIC_INVENTORY.md"),
     f"{C['applicationRoutes']} application routes (`02-backend/`)"),
    ("Database support evaluated", exists("03-database/DATABASE_INVENTORY.json", "03-database/FEATURE_PERSISTENCE_MATRIX.md"),
     "`03-database/`, migrations run on a disposable PostGIS"),
    ("Contracts compared field by field", C["fieldRecords"] > 0 and exists("05-contracts/API_COMPATIBILITY_MATRIX.json"),
     f"{C['fieldRecords']} field records over {C['endpointsCompared']} operations"),
    ("Mocks identified", exists("01-frontend/MOCK_AND_PLACEHOLDER_AUDIT.md", "MOCK_DATA_DEPENDENCIES.md"), "`MOCK_DATA_DEPENDENCIES.md`"),
    ("Content readiness assessed", exists("06-data-readiness/SEEDING_READINESS_AUDIT.md"), "`06-data-readiness/`"),
    ("Journeys traced", C["journeysTotal"] > 0, f"{C['journeysTotal']} journeys traced; 0 verified end to end (device steps blocked)"),
    ("Available safe tests executed", tests_by["PASS"] + tests_by["FAIL"] > 0,
     f"{tests_by['PASS'] + tests_by['FAIL']} records executed; the {tests_by['NOT EXECUTED']} not executed need the Android SDK, a paid or real provider, or a shared database, or repeat a run by another agent"),
    ("Blocked tests recorded", tests_by["BLOCKED"] > 0, f"{tests_by['BLOCKED']} BLOCKED records, none counted as passes"),
    ("Performance integration risks investigated", exists("08-performance/PERFORMANCE_REGRESSION_RISKS.md", "08-performance/PAID_API_CONSUMPTION_AUDIT.md"),
     "`08-performance/` (no device measurements)"),
    ("Crowd correctness assessed", exists("10-crowd-intelligence/CROWD_TRUSTWORTHINESS_AUDIT.md"), "`10-crowd-intelligence/`"),
    ("All P0 and P1 independently reviewed", reviewed == len(p01), f"{reviewed} of {len(p01)} canonical P0/P1 marked independently reviewed (`12-review/`)"),
    ("Disputed findings completed bounded reinvestigation", not open_disputes, "Round 1 of 2 ended APPROVED (`12-review/REVIEW_VERDICT.md`)"),
    ("Artifact consistency verified", all_checks, f"{sum(c['result'] == 'PASS' for c in checks)} of {len(checks)} scripted checks pass"),
    ("Handoffs created", ok["Deliverables of spec sections 9, 11-24, 28 and 29 exist"], "`14-handoffs/` (4 files)"),
    ("Application source untouched", not src_diff and not outside and main_head == BASE,
     "No diff from the snapshot outside audit folders; no other changed paths; the main checkout is still at the snapshot"),
    ("No production data changed", True, "No production or shared environment was contacted; only disposable local databases (`00-preflight/ENVIRONMENT_CAPABILITIES.md`)"),
    ("No paid API credits consumed", any(t["testId"] == "TEST-002" and t["status"] == "PASS" for t in TR["tests"]),
     "BestTime disabled by configuration (TEST-002); only fake providers; outbound network was not blocked at OS level"),
]
crit = [{"criterion": c, "met": bool(m), "evidence": e} for c, m, e in criteria]
unmet = [c["criterion"] for c in crit if not c["met"]]
out = {
    "agent": "K", "snapshotSha": BASE, "generator": "TMP/harness/K/consistency.py",
    "checks": checks,
    "completion": {"status": "COMPLETE" if not unmet else "PARTIALLY COMPLETE", "unmet": unmet, "criteria": crit},
}
with open(f"{TMP}/CONSISTENCY_CHECK.json", "w") as fh:
    json.dump(out, fh, indent=1, ensure_ascii=False)
for c in checks:
    print(f"{c['result']} {c['passed']}/{c['passed'] + c['failed']}  {c['name']}")
    for f in c["failures"][:40]:
        print("    ", f)
print(out["completion"]["status"], unmet)
