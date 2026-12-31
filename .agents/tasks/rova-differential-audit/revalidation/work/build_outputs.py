#!/usr/bin/env python3
"""Builds the revalidation outputs of ROVA_FULL_STACK_DIFFERENTIAL_AUDIT (round 0, full revalidation; round 1 corrections).

Reads (read-only): baseline audit docs, investigation outputs A-F. Writes only to OUT.
"""
import collections
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from reval_data import (CLASSES, SV, AR, PR, RCI, RES_LOC, OVERRIDE, STASH, P1, PRIORITY, MY_EVIDENCE,  # noqa: E402
                        RATIONALE, MERGED_CANDIDATE_EVIDENCE)
from new_findings_spec import SPECS, MERGED_INTO_BASELINE, CANDIDATE_TO_FINAL  # noqa: E402

REVIEW1 = ".agents/tasks/rova-differential-audit/review/review-round-1.md"
ROUND1_MATRIX = [{"round": 1, "review": REVIEW1, "items": ["FINDING-1501", "FINDING-1002"],
                  "changes": ["FINDING-1501: corrected the git ancestry result of the evidence entry merged from candidate NEW-A-004 (R1-01); reworded resolution_location and the rationale to say the partial fix sits in commits already in main's history whose backend hunks 9302111 removed",
                              "FINDING-1002: replaced the generic stash_note with a specific one for b9abaf9 (note N1); stash_dependent stays false"],
                  "unchanged": "classifications, severities, blocker statuses, stash_dependent flags and all summary counts"}]

ROOT = "/projects/sandbox/ROVA/.worktrees"
BASE = f"{ROOT}/full-stack-audit/docs/audit/full-stack-integration"
INT = f"{ROOT}/differential-audit/.agents/tasks/rova-differential-audit"
INV = f"{INT}/investigations"
OUT = f"{ROOT}/differential-audit/docs/audit/full-stack-integration-differential"
MAIN, SNAP = "63bcb0e525d6ff1c9c148ea19a058875fc01ead7", "b9abaf998bfbf47975dfe195301a2f554248bf9d"
GEN = "2027-01-01"

baseline = json.load(open(f"{BASE}/MASTER_FINDINGS.json"))
bf = {f["id"]: f for f in baseline["findings"]}
assert len(bf) == 130
order = sorted(bf, key=lambda i: int(i.split("-")[1]))


# ------------------------------------------------------------------ investigations
def norm(x, e):
    if x == "A":
        a, b = e["proposed_classification"], e["baseline_b"]["proposed_classification"]
        ra, rb = e["resolution_location"], e["baseline_b"].get("resolution_location")
    elif x == "B":
        a, b, ra, rb = e["baseline_a_classification"], e["baseline_b_classification"], e["resolution_location"], e["resolution_location"]
    elif x == "C":
        a, b = e["baseline_A"]["classification"], e["baseline_B"]["classification"]
        ra, rb = e["baseline_A"].get("resolution_location"), e["baseline_B"].get("resolution_location")
    elif x == "D":
        a, b = e["baseline_A_classification"], e["baseline_B_classification"]
        ra, rb = e["baseline_A_resolution_location"], e["baseline_B_resolution_location"]
    elif x == "E":
        a, b, ra, rb = e["baseline_A_classification"], e["baseline_B_classification"], e["resolution_location"], e["resolution_location"]
    else:
        a, b = e["proposed_classification_baseline_a"], e["proposed_classification_baseline_b"]
        ra, rb = e["resolution_location"], e["resolution_location"]
    notes = (e.get("notes") or "").strip()
    if x == "C" and isinstance(e.get("baseline_B"), dict) and e["baseline_B"].get("notes"):
        notes = (notes + " Baseline B: " + e["baseline_B"]["notes"]).strip()
    return {"investigation": x, "baseline_a": a, "baseline_b": b, "resolution_a": ra, "resolution_b": rb,
            "notes": notes, "evidence": e["evidence"]}


cov = collections.defaultdict(list)
for x in "ABCDEF":
    for e in json.load(open(f"{INV}/{x}/finding_evidence.json")):
        assert e["finding_id"] in bf, e["finding_id"]
        cov[e["finding_id"]].append(norm(x, e))
assert set(cov) == set(bf), set(bf) ^ set(cov)

RUNTIME_MARKERS = ("run_probes", "run_ref", "run.sh", "audit_run", "drun", "f_run", "pytest", "probe", "junit",
                   "run_kotlin", "decode_results", "captures", "catalog.json", "web_fetch", "replay")


def basis(evs):
    txt = " ".join((e.get("command", "") + " " + e.get("path", "")) for e in evs).lower()
    return "RUNTIME RE-RUN + STATIC" if any(m in txt for m in RUNTIME_MARKERS) else "STATIC"


# ------------------------------------------------------------------ reconciliation matrix
entries = []
disagreements = {}
for fid in order:
    f = bf[fid]
    srcs = cov[fid]
    as_, bs_ = {s["baseline_a"] for s in srcs}, {s["baseline_b"] for s in srcs}
    if fid in OVERRIDE:
        a, b = OVERRIDE[fid]
        if len(as_) > 1 or len(bs_) > 1:
            disagreements[fid] = ({s["investigation"]: s["baseline_a"] for s in srcs}, {s["investigation"]: s["baseline_b"] for s in srcs})
    else:
        assert len(as_) == 1 and len(bs_) == 1, (fid, as_, bs_)
        a, b = as_.pop(), bs_.pop()
    assert a in CLASSES and b in CLASSES
    evid = []
    for s in srcs:
        for e in s["evidence"]:
            d = dict(e)
            d["source"] = f"investigation {s['investigation']}"
            evid.append(d)
    evid += MERGED_CANDIDATE_EVIDENCE.get(fid, [])
    evid += MY_EVIDENCE.get(fid, [])
    if fid in RATIONALE:
        rationale = RATIONALE[fid]
    else:
        who = (f"investigation {srcs[0]['investigation']}" if len(srcs) == 1
               else f"investigations {', '.join(s['investigation'] for s in srcs)} agree")
        parts = [f"{a} on Baseline A; {b} on Baseline B ({who})."]
        for s in srcs:
            if s["notes"]:
                parts.append(f"[{s['investigation']}] {s['notes']}")
        if len(parts) == 1:
            parts.append("Evidence: " + "; ".join(f"{e['ref']} {e['path']}: {e['result']}" for e in evid[:3]))
        rationale = " ".join(parts)
    sd, snote = STASH.get(fid, (False, "No difference expected under b9abaf9's backend for this conclusion (investigations' b9abaf9 checks, or the cited code is Android-only or identical there)."))
    sev = f["severity"]
    cur_a = "NONE" if a == AR else sev
    cur_b = "NONE" if b == AR else sev
    bl = f["blocksLaunch"]
    entries.append({
        "finding_id": fid,
        "title": f["title"],
        "baseline_severity": sev,
        "classification": a,
        "classification_baseline_b": b,
        "current_severity": cur_a,
        "current_severity_baseline_b": cur_b,
        "resolution_location": RES_LOC.get(fid, "none"),
        "evidence": evid,
        "evidence_basis": basis(evid),
        "investigation_sources": [{"investigation": s["investigation"], "baseline_a": s["baseline_a"], "baseline_b": s["baseline_b"],
                                   "resolution_location_a": s["resolution_a"], "resolution_location_b": s["resolution_b"]} for s in srcs],
        "stash_dependent": sd,
        "stash_note": snote,
        "rationale": rationale,
        "baseline_blocksLaunch": bl,
        "blocksLaunch_baseline_a": (False if (bl is True and a == AR) else bl),
        "blocksLaunch_baseline_b": (False if (bl is True and b == AR) else bl),
        "priority_finding": fid in PRIORITY,
        "independently_rechecked_in_this_step": fid in MY_EVIDENCE,
    })

ca = collections.Counter(e["classification"] for e in entries)
cb = collections.Counter(e["classification_baseline_b"] for e in entries)
assert sum(ca.values()) == 130 and sum(cb.values()) == 130


def by_class(key):
    return {c: sorted([e["finding_id"] for e in entries if e[key] == c], key=lambda i: int(i[8:])) for c in CLASSES}


def sev_state(key, sevkey):
    out = {}
    for s in ("P1", "P2", "P3"):
        out[s] = dict(collections.Counter(e[key] for e in entries if e["baseline_severity"] == s))
    return out


summary = {
    "total": 130,
    "definitions": {
        "classification": "Baseline A (CURRENT): Android main 63bcb0e + backend main (contract 0.11.0). One value per finding.",
        "classification_baseline_b": "Baseline B (INTENDED, Addendum 1): Android main 63bcb0e + backend/perf-batch3 68cbe70 (contract 0.14.0; stack #11 -> #13 -> #14 -> #15). One value per finding.",
        "resolution_location": "Where a resolution exists in the repository, independent of baseline: 'main', a PR head, or 'none'.",
        "current_severity": "Baseline severity of the remaining defect; 'NONE' when ALREADY RESOLVED. No severity was raised or lowered for a remaining defect in this step.",
        "stash_dependent": "Per Addendum 1 the owner's 'local backend stash' is the backend of origin/snapshot/rova-pre-integration-audit b9abaf9, which was inspected. true = the classification or applicability would differ if b9abaf9's backend were used. No conclusion depends on material that was unavailable to this audit; the stash/b9abaf9 equivalence itself is owner-reported and cannot be verified from the repository.",
        "evidence_basis": "Mechanical label: 'RUNTIME RE-RUN + STATIC' when at least one evidence entry is a run (probe, pytest, Kotlin harness, capture, web fetch) in this differential audit; otherwise 'STATIC'. Android evidence is static everywhere (no Android SDK).",
    },
    "counts_baseline_a": {c: ca.get(c, 0) for c in CLASSES},
    "counts_baseline_b": {c: cb.get(c, 0) for c in CLASSES},
    "ids_baseline_a": {k: v for k, v in by_class("classification").items() if v and k != SV},
    "ids_baseline_b": {k: v for k, v in by_class("classification_baseline_b").items() if v and k != SV},
    "by_baseline_severity_baseline_a": sev_state("classification", "current_severity"),
    "by_baseline_severity_baseline_b": sev_state("classification_baseline_b", "current_severity_baseline_b"),
    "remaining_by_severity": {
        "baseline_a": dict(collections.Counter(e["current_severity"] for e in entries if e["current_severity"] != "NONE")),
        "baseline_b": dict(collections.Counter(e["current_severity_baseline_b"] for e in entries if e["current_severity_baseline_b"] != "NONE")),
    },
    "stash_dependent_count": sum(e["stash_dependent"] for e in entries),
    "stash_dependent_ids": [e["finding_id"] for e in entries if e["stash_dependent"]],
    "investigation_disagreements_resolved": sorted(disagreements, key=lambda i: int(i[8:])),
    "independently_rechecked_in_this_step": sum(e["independently_rechecked_in_this_step"] for e in entries),
    "priority_findings_rechecked": sorted([e["finding_id"] for e in entries if e["priority_finding"] and e["independently_rechecked_in_this_step"]], key=lambda i: int(i[8:])),
    "priority_findings_total": len(PRIORITY),
    "evidence_basis_counts": dict(collections.Counter(e["evidence_basis"] for e in entries)),
    "investigation_coverage": {x: sum(1 for e in entries for s in e["investigation_sources"] if s["investigation"] == x) for x in "ABCDEF"},
}
assert set(summary["priority_findings_rechecked"]) == PRIORITY, PRIORITY - set(summary["priority_findings_rechecked"])

matrix = {
    "workflow": "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT",
    "step": "revalidation (round 0, full revalidation; round 1 corrections)",
    "generated": GEN,
    "revisionHistory": ROUND1_MATRIX,
    "refs": {"baseline_audit": "21b66d148f5c474e3d59be78e90ea65ceed542bf", "android_main": MAIN, "backend_main": MAIN,
             "pr11": "01591766666ec505863aa6c17e4ec2107327f310", "pr13": "2d9e6a3be0fac2ec48547545c4093f94f31e2847",
             "pr14": "a3d73203371a510a58e9de069fb4e3c9dd10beea", "pr15": "68cbe7066c9447a27caf8f0f661b6d67c69d3500",
             "snapshot_historical": SNAP},
    "sources": ["docs/audit/full-stack-integration/MASTER_FINDINGS.json (baseline, read-only)",
                ".agents/tasks/rova-differential-audit/investigations/{A..F}/finding_evidence.json",
                "own read-only checks listed in .agents/tasks/rova-differential-audit/revalidation/RUN_LOG.md"],
    "hiddenGems": "UNDER DEVELOPMENT - INTENTIONALLY DEFERRED. No Hidden Gems incompleteness is classified as a defect or launch blocker.",
    "summary": summary,
    "findings": entries,
}

# ------------------------------------------------------------------ new findings
cands = {}
for x in "ABCDEF":
    for c in json.load(open(f"{INV}/{x}/new_findings_candidates.json")):
        cands[c["id"]] = (x, c)
assert set(cands) == set(CANDIDATE_TO_FINAL), set(cands) ^ set(CANDIDATE_TO_FINAL)
used_ids = set(bf) | {d["id"] for d in baseline["duplicates"]}


def as_list(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def remap(v):
    if isinstance(v, str):
        for k, n in CANDIDATE_TO_FINAL.items():
            v = v.replace(k, n)
    return v


FIELDS29 = ["id", "title", "affectedFeature", "affectedJourney", "layer", "severity", "confidence", "verificationStatus",
            "paths", "lineNumbers", "symbol", "expectedBehaviour", "observedBehaviour", "rootCause", "userImpact",
            "technicalImpact", "dataIntegrityImpact", "performanceImpact", "infraCostImpact", "dependencies",
            "recommendedResolution", "alternativeResolution", "recommendedOwner", "regressionTests", "acceptanceCriteria",
            "complexity", "blocksSeeding", "blocksIntegration", "blocksLaunch"]
LAYERS = {"android-ui", "android-logic", "android-data", "android-network", "contract", "backend-api", "backend-service",
          "database", "external-provider", "infrastructure", "content", "docs", "test"}
new_records = []
for s in SPECS:
    assert s["id"] not in used_ids
    inv, base = cands[s["base"]]
    rec = {}
    merged = [cands[m] for m in s["merged"]]
    rec["id"] = s["id"]
    rec["title"] = base["title"]
    rec["affectedFeature"] = s["affectedFeature"]
    rec["affectedJourney"] = s["affectedJourney"]
    layers = []
    for c in [base] + [m[1] for m in merged]:
        for l in as_list(c["layer"]):
            if l in LAYERS and l not in layers:
                layers.append(l)
    rec["layer"] = layers
    rec["severity"] = s["severity"]
    rec["confidence"] = s["confidence"]
    rec["verificationStatus"] = s["verificationStatus"]
    paths, lines, syms, tests, acc = [], [], [], [], []
    for c in [base] + [m[1] for m in merged]:
        for p in as_list(c["paths"]):
            if p not in paths:
                paths.append(p)
        for ln in as_list(c["lineNumbers"]):
            if ln not in lines:
                lines.append(ln)
        for y in as_list(c["symbol"]):
            if y not in syms:
                syms.append(y)
        for t in as_list(c["regressionTests"]):
            if t not in tests:
                tests.append(t)
        for t in as_list(c["acceptanceCriteria"]):
            if t not in acc:
                acc.append(t)
    rec["paths"], rec["lineNumbers"], rec["symbol"] = paths, lines, syms
    rec["expectedBehaviour"] = base["expectedBehaviour"]
    obs = f"[candidate {s['base']}, investigation {inv}] " + remap(base["observedBehaviour"])
    for mid, (minv, m) in zip(s["merged"], merged):
        obs += f" [candidate {mid}, investigation {minv}] " + remap(m["observedBehaviour"])
    obs += remap(s.get("addObserved", ""))
    rec["observedBehaviour"] = obs
    for k in ["rootCause", "userImpact", "technicalImpact", "dataIntegrityImpact", "performanceImpact", "infraCostImpact",
              "recommendedResolution"]:
        rec[k] = remap(base[k] if isinstance(base[k], str) else json.dumps(base[k]))
    alt = base.get("alternativeResolution") or "NONE"
    rec["alternativeResolution"] = remap(alt)
    deps = []
    for d in as_list(base.get("dependencies")) + s["extraDependencies"]:
        d = remap(d)
        if d not in deps and d != s["id"]:
            deps.append(d)
    rec["dependencies"] = deps
    rec["recommendedOwner"] = s["owner"]
    rec["regressionTests"] = [remap(t) for t in tests]
    rec["acceptanceCriteria"] = [remap(t) for t in acc]
    rec["complexity"] = s["complexity"]
    rec["blocksSeeding"] = s["blocksSeeding"]
    rec["blocksIntegration"] = s["blocksIntegration"]
    rec["blocksLaunch"] = s["blocksLaunch"]
    assert all(k in rec for k in FIELDS29)
    rec["tags"] = s["tags"]
    rec["revisionHistory"] = [{"round": 0, "by": f"investigation {inv}", "change": "created as candidate", "reason": s["base"]}] + \
        [{"round": 0, "by": f"investigation {mi}", "change": "created as candidate", "reason": mid} for mid, (mi, _) in zip(s["merged"], merged)] + \
        [{"round": 0, "by": "revalidation", "change": "deduplicated, verified and assigned final ID",
          "reason": "merged candidates: " + (", ".join([s["base"]] + s["merged"]))}] + s.get("extraRevisions", [])
    rec["baselineApplicability"] = {"A": "A" in s["baselines"], "B": "B" in s["baselines"]}
    rec["sourceCandidates"] = [s["base"]] + s["merged"]
    rec["stash_dependent"] = s["stash_dependent"]
    if s.get("stash_note"):
        rec["stash_note"] = s["stash_note"]
    if isinstance(base.get("evidence"), (list, str)):
        rec["candidateEvidence"] = base["evidence"]
    new_records.append(rec)

sev_new = collections.Counter(r["severity"] for r in new_records)
new_doc = {
    "workflow": "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT",
    "step": "revalidation (round 0; round 1 corrections)",
    "generated": GEN,
    "idScheme": "FINDING-<number>. Baseline ranges (00-preflight/SHARED_AUDIT_SPECIFICATION.md section 3) end at K 6500-6999; differential findings use 7000-7499. None of these IDs exists among the 130 canonical or 19 duplicate baseline IDs.",
    "schema": "29 fields of the shared specification section 4, plus tags, revisionHistory, baselineApplicability, sourceCandidates, stash_dependent, stash_note (optional) and candidateEvidence (optional).",
    "counts": {"candidates": len(cands), "final": len(new_records), "mergedIntoNewFindings": sum(len(s["merged"]) for s in SPECS),
               "mergedIntoBaselineFindings": len(MERGED_INTO_BASELINE), "rejected": 0,
               "P0": sev_new.get("P0", 0), "P1": sev_new.get("P1", 0), "P2": sev_new.get("P2", 0), "P3": sev_new.get("P3", 0),
               "baselineA": sum(r["baselineApplicability"]["A"] for r in new_records),
               "baselineBOnly": sum(1 for r in new_records if not r["baselineApplicability"]["A"]),
               "blocksLaunch": sum(r["blocksLaunch"] is True for r in new_records),
               "blocksIntegration": sum(r["blocksIntegration"] is True for r in new_records)},
    "candidateMapping": {k: CANDIDATE_TO_FINAL[k] for k in sorted(CANDIDATE_TO_FINAL)},
    "mergedIntoBaseline": {k: {"into": v[0], "reason": v[1]} for k, v in MERGED_INTO_BASELINE.items()},
    "findings": new_records,
}
assert new_doc["counts"]["final"] + new_doc["counts"]["mergedIntoNewFindings"] + new_doc["counts"]["mergedIntoBaselineFindings"] == len(cands)

# ------------------------------------------------------------------ launch blockers
BLOCKERS17 = ["FINDING-500", "FINDING-502", "FINDING-503", "FINDING-506", "FINDING-509", "FINDING-539", "FINDING-1000",
              "FINDING-1001", "FINDING-1002", "FINDING-1003", "FINDING-1018", "FINDING-1501", "FINDING-2002",
              "FINDING-3000", "FINDING-3500", "FINDING-4501", "FINDING-2015"]
CONDITIONAL6 = ["FINDING-505", "FINDING-507", "FINDING-508", "FINDING-1502", "FINDING-1503", "FINDING-3001"]
assert sorted(BLOCKERS17) == sorted(i for i in bf if bf[i]["blocksLaunch"] is True)
emap = {e["finding_id"]: e for e in entries}
REMAINING = {
    "FINDING-500": "Android: 'Use current location' action that clears the saved area; decide whether sign-out clears it.",
    "FINDING-502": "None for the finding. Residual: keep the hosted legal page sources under version control (rova-landing/ is not on main); consent prompts have no links; Terms acceptance is FINDING-7000.",
    "FINDING-503": "Product owner: publish versioned consent text; app and server use the published version instead of 'pending-b13'.",
    "FINDING-506": "Product owner: remove 3D terrain from Plus copy and control until implemented.",
    "FINDING-509": "Supply live configuration values and add a release-build check.",
    "FINDING-539": "Android: report action on community footprint detail calling the existing flags endpoint.",
    "FINDING-1000": "Baseline A: merge PR #11 (or port its cursor helpers). Baseline B: none.",
    "FINDING-1001": "Backend: return footprint destinations regardless of status; re-point on merge. Not on any PR.",
    "FINDING-1002": "Product owner: launch crowd source and budget decision.",
    "FINDING-1003": "Product owner: remove predictions from Plus or approve a history source.",
    "FINDING-1018": "Owner: deploy and configure production (sign-in, billing, push, secrets, disclosure version, FORWARDED_ALLOW_IPS).",
    "FINDING-1501": "Backend: re-apply the cab2a85 discard hunks onto the stack and extend them to consent revocation; not on main or any PR.",
    "FINDING-2002": "Android: referral-code entry calling the existing repository method; needs FINDING-1024 terms and FINDING-507 billing to convert.",
    "FINDING-3000": "Seeding prerequisite B0: enrich launch-area destinations with licensed photos and descriptions.",
    "FINDING-3500": "Android: render distance_from_origin_m with qn_distance_from when the request used destination_id.",
    "FINDING-4501": "Product owner: decide whether venue presence ships; otherwise remove the permission from the launch manifest.",
    "FINDING-2015": "Owner: supply brand masters. Main adds a live-release brand gate meant to fail live release and staging builds while placeholders exist (gate not run here).",
}


def bstatus(cls):
    return "RESOLVED" if cls == AR else "STILL BLOCKING"


blockers = []
for fid in BLOCKERS17:
    e = emap[fid]
    blockers.append({
        "finding_id": fid, "title": e["title"], "baseline_severity": e["baseline_severity"],
        "recommended_owner": bf[fid]["recommendedOwner"],
        "baseline_a": {"classification": e["classification"], "blocker_status": bstatus(e["classification"]), "current_severity": e["current_severity"]},
        "baseline_b": {"classification": e["classification_baseline_b"], "blocker_status": bstatus(e["classification_baseline_b"]), "current_severity": e["current_severity_baseline_b"]},
        "resolution_location": e["resolution_location"], "stash_dependent": e["stash_dependent"],
        "evidence_basis": e["evidence_basis"], "rationale": e["rationale"], "remaining_work": REMAINING[fid],
    })
cond = []
for fid in CONDITIONAL6:
    e = emap[fid]
    cond.append({"finding_id": fid, "title": e["title"], "baseline_severity": e["baseline_severity"],
                 "baseline_a": {"classification": e["classification"], "blocker_status": "CONDITIONAL (blocks launch unless a product decision removes it from scope)"},
                 "baseline_b": {"classification": e["classification_baseline_b"], "blocker_status": "CONDITIONAL (blocks launch unless a product decision removes it from scope)"},
                 "stash_dependent": e["stash_dependent"], "rationale": e["rationale"]})
newb = [{"finding_id": r["id"], "title": r["title"], "severity": r["severity"], "recommended_owner": r["recommendedOwner"],
         "applies_to": [k for k, v in r["baselineApplicability"].items() if v], "verification": r["verificationStatus"],
         "reason": "Published Terms 2.1 (sections 2.1 and 2.4, effective 31 December 2026) require an account-creation step in which users accept the Terms and confirm they are 18 or older, with a stored record of the accepted version and time; neither the app nor the API has that step or record. Either the flow is built or the owner changes the published Terms."}
        for r in new_records if r["blocksLaunch"] is True]
not_blocking = [{"finding_id": r["id"], "title": r["title"], "severity": r["severity"],
                 "applies_to": [k for k, v in r["baselineApplicability"].items() if v],
                 "blocksIntegration": r["blocksIntegration"],
                 "why_not_launch_blocking": {
                     "FINDING-7004": "Affects only Baseline B, and only accounts that withdrew and re-granted venue detection; venue presence itself is gated by FINDING-4501. Blocks integration: the Android consent_generation change must ship with or before any 0.12.0+ backend.",
                     "FINDING-7005": "Build-time gate on the merged tree; fixed by the Android re-pin and DTO field in the same change as #14/#15. Blocks integration, not users.",
                 }.get(r["id"], "P2/P3 defect with no launch-blocking user, data or compliance impact by itself.")}
                for r in new_records if r["blocksLaunch"] is not True]
bA = collections.Counter(b["baseline_a"]["blocker_status"] for b in blockers)
bB = collections.Counter(b["baseline_b"]["blocker_status"] for b in blockers)
lb = {
    "workflow": "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT", "step": "revalidation (round 0; round 1 corrections)", "generated": GEN,
    "revisionHistory": [{"round": 1, "review": REVIEW1, "items": ["FINDING-1501"],
                         "changes": ["FINDING-1501: resolution_location and rationale reworded (review R1-01): the partial fix sits in commits already in main's history whose backend hunks 9302111 removed"],
                         "unchanged": "all blocker statuses, classifications and counts"}],
    "source": "docs/audit/full-stack-integration/P0_P1_LAUNCH_BLOCKERS.md ('Blocks launch' table, 17 findings) and MASTER_FINDINGS.json blocksLaunch",
    "summary": {
        "baselineBlockers": len(BLOCKERS17),
        "baselineA": {"stillBlocking": bA["STILL BLOCKING"], "resolved": bA["RESOLVED"],
                      "resolvedIds": [b["finding_id"] for b in blockers if b["baseline_a"]["blocker_status"] == "RESOLVED"],
                      "newBlockers": len([n for n in newb if "A" in n["applies_to"]]),
                      "currentTotal": bA["STILL BLOCKING"] + len([n for n in newb if "A" in n["applies_to"]])},
        "baselineB": {"stillBlocking": bB["STILL BLOCKING"], "resolved": bB["RESOLVED"],
                      "resolvedIds": [b["finding_id"] for b in blockers if b["baseline_b"]["blocker_status"] == "RESOLVED"],
                      "newBlockers": len([n for n in newb if "B" in n["applies_to"]]),
                      "currentTotal": bB["STILL BLOCKING"] + len([n for n in newb if "B" in n["applies_to"]])},
        "newBlockerIds": [n["finding_id"] for n in newb],
        "conditionalBaseline": len(CONDITIONAL6),
        "conditionalStillOpen": {"baselineA": sum(c["baseline_a"]["classification"] != AR for c in cond),
                                 "baselineB": sum(c["baseline_b"]["classification"] != AR for c in cond)},
        "P0": 0,
        "stashDependentBlockers": [b["finding_id"] for b in blockers if b["stash_dependent"]],
        "notes": "Blocker status follows the finding classification: ALREADY RESOLVED -> RESOLVED; every other class -> STILL BLOCKING. FINDING-502 is resolved at the static level (no device tap test). No P0 exists in the baseline or among new findings.",
    },
    "blockers": blockers, "conditional": cond, "newBlockers": newb, "newFindingsNotBlockingLaunch": not_blocking,
    "hiddenGems": "UNDER DEVELOPMENT - INTENTIONALLY DEFERRED; no Hidden Gems item is a launch blocker.",
}

# ------------------------------------------------------------------ coverage
fm = json.load(open(f"{BASE}/MASTER_FEATURE_MATRIX.json"))["features"]
COLS = ["androidUiStatus", "androidBusinessLogicStatus", "androidApiClientStatus", "backendEndpointStatus",
        "backendBusinessLogicStatus", "databaseSupportStatus", "requiredContentAvailability", "apiContractCompatibility",
        "authSupport", "errorHandlingSupport", "cacheCompatibility", "overallIntegrationStatus"]
base_rows = {f["id"]: {c: f[c] for c in COLS} | {"launchScope": f["launchScope"], "automatedTestCoverage": f["automatedTestCoverage"],
                                                  "additionalStatuses": f["additionalStatuses"], "name": f["name"]} for f in fm}
CH_A = [
    ("FEAT-005", "cacheCompatibility", "PARTIAL", "IMPLEMENTED", "Investigation A: Explore reads are cache-first with server-given validity (CachedReads.stream, DeviceAreaMemo) on 63bcb0e."),
    ("FEAT-2014", "androidUiStatus", "PARTIAL", "IMPLEMENTED", "Investigation A and this step: Terms, Privacy, Refunds, Community guidelines and Contact open from sign-in and Settings (LegalLinks.kt; FINDING-502 resolved)."),
    ("FEAT-2014", "androidBusinessLogicStatus", "MISSING", "IMPLEMENTED", "Same: link handlers exist (openUri)."),
    ("FEAT-2014", "requiredContentAvailability", "MISSING", "AVAILABLE", "Published pages reachable at https://its-rova.app on 2027-01-01 (A TEST-A-05, re-fetched here); sources are not in the repository."),
    ("FEAT-2014", "overallIntegrationStatus", "FRONTEND MISSING", "IMPLEMENTED BUT UNVERIFIED", "UI, logic and content present; no device run, so not verified."),
]
CH_B_EXTRA = [
    ("FEAT-2007", "androidApiClientStatus", "IMPLEMENTED", "PARTIAL", "Investigation A/C: Android main sends no consent_generation; 0.12.0+ answers 'stale' after a withdrawal and re-grant (FINDING-7004)."),
    ("FEAT-2007", "apiContractCompatibility", "COMPATIBLE", "SEMANTIC_ISSUES", "C matrix: POST /crowds/presence and GET /me/location-authorization are COMPATIBLE_WITH_SEMANTIC_ISSUES on pr15 (CONTRACT-C-01)."),
    ("FEAT-015", "backendBusinessLogicStatus", "BROKEN", "PARTIAL", "PR #11 fixes cursor page 2 (FINDING-1000, B probes p01-p04); dead-row saves (FINDING-1508) remain."),
    ("FEAT-015", "apiContractCompatibility", "PAGE_1_ONLY", "SEMANTIC_ISSUES", "C matrix: GET /wishlist COMPATIBLE_PAGE_1_ONLY on main -> COMPATIBLE_WITH_SEMANTIC_ISSUES on pr15."),
    ("FEAT-015", "overallIntegrationStatus", "BROKEN INTEGRATION", "PARTIALLY INTEGRATED", "The page-2 failure that made it broken is fixed; FINDING-516, 517, 1508, 4516 remain."),
    ("FEAT-016", "apiContractCompatibility", "PAGE_1_ONLY", "COMPATIBLE", "C matrix: GET /notifications COMPATIBLE on pr15; the other inbox and preference operations are COMPATIBLE."),
    ("FEAT-016", "overallIntegrationStatus", "BROKEN INTEGRATION", "PARTIALLY INTEGRATED", "Inbox pages load on #11+; push delivery stays missing (additional status FRONTEND MISSING kept, FINDING-505)."),
    ("FEAT-010", "apiContractCompatibility", "PAGE_1_ONLY", "SEMANTIC_ISSUES", "C matrix: GET /footprints COMPATIBLE_PAGE_1_ONLY on main -> COMPATIBLE_WITH_SEMANTIC_ISSUES on pr15. Backend logic stays BROKEN (FINDING-1001) and overall stays BROKEN INTEGRATION."),
    ("FEAT-2008", "backendBusinessLogicStatus", "BROKEN", "PARTIAL", "Cursor pagination (FINDING-1000) and database-outage mapping (FINDING-4511) fixed by PR #11; search paging (FINDING-1012) still repeats results."),
    ("FEAT-2008", "apiContractCompatibility", "PAGE_1_ONLY", "COMPATIBLE", "The four page-1-only operations are COMPATIBLE or semantic for other reasons on pr15; none is page-1-only."),
]


def apply(rows, changes):
    rows = copy.deepcopy(rows)
    for fid, col, old, new, _ in changes:
        assert rows[fid][col] == old, (fid, col, rows[fid][col], old)
        rows[fid][col] = new
    return rows


rows0 = base_rows
rowsA = apply(rows0, CH_A)
rowsB = apply(rowsA, CH_B_EXTRA)


def launch(rows):
    return [k for k, r in rows.items() if r["launchScope"] == "LAUNCH"]


def pct(n, d):
    return round(100 * n / d) if d else None


def cov_dims(rows, label):
    L = launch(rows)
    fe_den = [k for k in L if rows[k]["androidUiStatus"] != "NOT_APPLICABLE"]
    fe_num = [k for k in fe_den if rows[k]["androidUiStatus"] == "IMPLEMENTED" and rows[k]["androidBusinessLogicStatus"] == "IMPLEMENTED"
              and rows[k]["androidApiClientStatus"] in ("IMPLEMENTED", "NOT_APPLICABLE")]
    be_den = [k for k in L if rows[k]["backendEndpointStatus"] != "NOT_APPLICABLE"]
    be_num = [k for k in be_den if rows[k]["backendEndpointStatus"] == "IMPLEMENTED" and rows[k]["backendBusinessLogicStatus"] == "IMPLEMENTED"]
    db_den = [k for k in L if rows[k]["databaseSupportStatus"] != "NOT_APPLICABLE"]
    db_num = [k for k in db_den if rows[k]["databaseSupportStatus"] == "IMPLEMENTED"]
    tests = [k for k in L if "Android: none" not in rows[k]["automatedTestCoverage"] or "Backend: none" not in rows[k]["automatedTestCoverage"]]
    six = ["androidUiStatus", "androidBusinessLogicStatus", "androidApiClientStatus", "backendEndpointStatus", "backendBusinessLogicStatus", "databaseSupportStatus"]
    connected = [k for k in L if all(rows[k][c] == "IMPLEMENTED" for c in six)]
    wired = [k for k in L if all(rows[k][c] not in ("MISSING", "NOT_APPLICABLE") for c in six)]
    ui_only = [k for k in L if rows[k]["androidUiStatus"] not in ("MISSING", "NOT_APPLICABLE") and rows[k]["androidBusinessLogicStatus"] == "MISSING"]
    be_missing = [k for k in L if rows[k]["backendEndpointStatus"] == "MISSING" or rows[k]["backendBusinessLogicStatus"] == "MISSING"]
    overall = dict(collections.Counter(rows[k]["overallIntegrationStatus"] for k in L))
    return {"frontend": (fe_num, fe_den), "backend": (be_num, be_den), "database": (db_num, db_den), "tests": (tests, L),
            "connectedInCode": connected, "wiredAllLayers": wired, "uiOnly": ui_only, "launchBackendMissing": be_missing,
            "overall": overall, "launch": L}


c0, cA, cB = cov_dims(rows0, "21b66d1"), cov_dims(rowsA, "A"), cov_dims(rowsB, "B")
# Reproduce the published baseline values before trusting the formulas.
assert (len(c0["frontend"][0]), len(c0["frontend"][1])) == (7, 35)
assert (len(c0["backend"][0]), len(c0["backend"][1])) == (18, 32)
assert (len(c0["database"][0]), len(c0["database"][1])) == (29, 30)
assert (len(c0["tests"][0]), len(c0["tests"][1])) == (34, 35)
assert len(c0["connectedInCode"]) == 3 and len(c0["wiredAllLayers"]) == 26 and len(c0["uiOnly"]) == 4 and len(c0["launchBackendMissing"]) == 1

capi = json.load(open(f"{INV}/C/api_compatibility_matrix.json"))
ep_main, ep_b = collections.Counter(), collections.Counter()
hg_main = hg_b = None
for e in capi["endpoints"]:
    s_main = e["statusByBackendRef"]["main"]["status"]
    s_b = e["statusByBackendRef"]["pr15"]["status"]
    ep_main[s_main] += 1
    ep_b[s_b] += 1
    if e["operation"] == "GET /api/v1/explore/hidden-gems":
        hg_main, hg_b = s_main, s_b
assert sum(ep_main.values()) == 78 and hg_main == "COMPATIBLE" and hg_b == "COMPATIBLE"
api0 = (47, 77)
apiA = (ep_main["COMPATIBLE"] - 1, 77)
apiB = (ep_b["COMPATIBLE"] - 1, 77)


def fig(nd):
    n, d = (len(nd[0]), len(nd[1])) if isinstance(nd[0], list) else nd
    return {"numerator": n, "denominator": d, "percent": pct(n, d)}


def ids(x):
    return sorted(x, key=lambda k: int(k.split("-")[1]))


dims = [
    {"dimension": "Frontend implementation",
     "formula": "launch features (launchScope == LAUNCH; Hidden Gems FEAT-011 is DEFERRED and debug FEAT-022 NOT_APPLICABLE, so both excluded) with androidUiStatus == IMPLEMENTED and androidBusinessLogicStatus == IMPLEMENTED and androidApiClientStatus in {IMPLEMENTED, NOT_APPLICABLE} / launch features with androidUiStatus != NOT_APPLICABLE",
     "baseline_21b66d1": fig(c0["frontend"]), "baseline_a": fig(cA["frontend"]), "baseline_b": fig(cB["frontend"]),
     "numerator_rows": {"baseline_21b66d1": ids(c0["frontend"][0]), "baseline_a": ids(cA["frontend"][0]), "baseline_b": ids(cB["frontend"][0])},
     "denominator_rows": ids(cA["frontend"][1]),
     "limits": "Static (no Android SDK). PARTIAL counts as not complete. A: +FEAT-2014. B: +FEAT-2014, -FEAT-2007 (API client PARTIAL without consent_generation)."},
    {"dimension": "Backend capability",
     "formula": "launch features with backendEndpointStatus == IMPLEMENTED and backendBusinessLogicStatus == IMPLEMENTED / launch features with backendEndpointStatus != NOT_APPLICABLE",
     "baseline_21b66d1": fig(c0["backend"]), "baseline_a": fig(cA["backend"]), "baseline_b": fig(cB["backend"]),
     "numerator_rows": {"baseline_21b66d1": ids(c0["backend"][0]), "baseline_a": ids(cA["backend"][0]), "baseline_b": ids(cB["backend"][0])},
     "denominator_rows": ids(cA["backend"][1]),
     "limits": "Backend main is byte-identical to 21b66d1, so A equals the baseline. In B, FEAT-015 and FEAT-2008 move from BROKEN to PARTIAL, which does not change the count. Server runtime probes on main and #11-#15 (B, C, D, E, F)."},
    {"dimension": "API contract compatibility (operations)",
     "formula": "Android Retrofit operations with endpoint status COMPATIBLE / compared operations (78) minus the Hidden Gems operation (GET /api/v1/explore/hidden-gems, COMPATIBLE in every ref) = 77",
     "baseline_21b66d1": fig(api0), "baseline_a": fig(apiA), "baseline_b": fig(apiB),
     "endpoint_status_counts": {"baseline_21b66d1": {"COMPATIBLE": 48, "COMPATIBLE_WITH_SEMANTIC_ISSUES": 26, "COMPATIBLE_PAGE_1_ONLY": 4, "INCOMPATIBLE": 0},
                                "baseline_a": dict(ep_main), "baseline_b": dict(ep_b)},
     "limits": "Source: investigations/C/api_compatibility_matrix.json (real backend serializers on disposable PostgreSQL, real Android DTOs compiled on plain JVM). Structural compatibility is 78 of 78 on every ref. In B, 4 page-1-only operations are fixed and 4 operations lose the CONTRACT-2710 issue (PR #11), while POST /crowds/presence and GET /me/location-authorization gain CONTRACT-C-01."},
    {"dimension": "API contract compatibility (field records, supporting figure)",
     "formula": "field records = properties in the union of component schemas reachable from the 78 Android operations' request bodies and 2xx JSON responses (plus ErrorResponse, FieldError) and the compiled Android descriptors, joined by wire name",
     "baseline_21b66d1": {"records": 705, "structurallyCompatible": 705, "semanticMismatch": 19},
     "baseline_a": {"records": capi["summary"]["fieldRecords"]["main"], "structurallyCompatible": capi["summary"]["structural"]["main"]["COMPATIBLE"], "semanticMismatch": capi["summary"]["fieldStatusMain"]["SEMANTIC_MISMATCH"],
                    "changedVsBaseline": capi["summary"]["baseline705VsMain"]["changedRecords"]},
     "baseline_b": {"records": capi["summary"]["fieldRecords"]["pr15"], "structurallyCompatible": capi["summary"]["structural"]["pr15"]["COMPATIBLE"],
                    "backendOnlyFields": capi["summary"]["structural"]["pr15"]["BACKEND_ONLY_FIELD"], "semanticMismatch": capi["summary"]["fieldStatus_0_14_0"]["SEMANTIC_MISMATCH"]},
     "limits": "The baseline 705-field assessment still describes Baseline A exactly (0 added, removed or changed; Android descriptors identical to 21b66d1). Baseline B adds 4 backend-only fields that the 63bcb0e app ignores."},
    {"dimension": "Database support",
     "formula": "launch features with databaseSupportStatus == IMPLEMENTED / launch features with databaseSupportStatus != NOT_APPLICABLE",
     "baseline_21b66d1": fig(c0["database"]), "baseline_a": fig(cA["database"]), "baseline_b": fig(cB["database"]),
     "numerator_rows": {"baseline_a": ids(cA["database"][0])}, "denominator_rows": ids(cA["database"][1]),
     "limits": "FEAT-014 stays PARTIAL (no profile fields, FINDING-1502). The stack adds only user_consents.generation, trigger_counters, besttime_venues.week_hours and one index (D). Excludes profiles/posts (not approved scope)."},
    {"dimension": "Content readiness (fresh live database)",
     "formula": "content dependencies present / 20 (DEP-3000..3020 minus DEP-3017 Hidden Gems curation)",
     "baseline_21b66d1": fig((2, 20)), "baseline_a": fig((2, 20)), "baseline_b": fig((2, 20)),
     "numerator_rows": {"baseline_a": ["DEP-3018", "DEP-3019"], "baseline_b": ["DEP-3018", "DEP-3019"]},
     "limits": "No content was seeded or loaded. D: a fresh database has 0 destinations, places, data sources, users and timezone areas on main, #14 and #15. DEP-3016 (Terms, Privacy, consent version) is partly met: the Terms and Privacy pages are published outside the repository, but consent still records 'pending-b13', so it stays missing. DEP-3014 (creator terms) still missing."},
    {"dimension": "Content readiness (catalogue restored)",
     "formula": "content dependencies present or derived / 20",
     "baseline_21b66d1": fig((5, 20)), "baseline_a": fig((5, 20)), "baseline_b": fig((5, 20)),
     "numerator_rows": {"baseline_a": ["DEP-3000", "DEP-3001", "DEP-3018", "DEP-3019", "DEP-3020"]},
     "limits": "Based on the baseline's committed catalogue reports; the canonical dump restore is BLOCKED (private repository), as in the baseline."},
    {"dimension": "End-to-end verification",
     "formula": "launch section-17 journeys verified end to end (Android UI through backend and back on a device or emulator) / launch section-17 journeys",
     "baseline_21b66d1": fig((0, 21)), "baseline_a": fig((0, 21)), "baseline_b": fig((0, 21)),
     "limits": "No Android SDK, emulator or device in this sandbox (rechecked by A, C, E). Server plus Android network-layer runs exist (C harness G reproduced 35 of 37 live checks on main and pr15), which is partial evidence only."},
    {"dimension": "Automated test coverage (presence of tests)",
     "formula": "launch features with at least one mapped repository test module or file / launch features",
     "baseline_21b66d1": fig(c0["tests"]), "baseline_a": fig(cA["tests"]), "baseline_b": fig(cB["tests"]),
     "missing_rows": ids(set(cA["tests"][1]) - set(cA["tests"][0])),
     "supporting_counts": {"androidTestAnnotations_unitSourceSets": {"baseline_21b66d1": 796, "63bcb0e": 967, "63bcb0e_excluding_app": 952},
                           "androidTestAnnotations_androidTest": {"baseline_21b66d1": 13, "63bcb0e": 21},
                           "ownerReportedExecutedUnitTests": "1,001 tests, 0 failures, 8 skipped, excluding :app (external evidence, not reproduced)",
                           "executedInThisDifferentialAudit": "A: 79 existing tests of :core:model, :core:common, :core:network on plain JVM (pass); C/B: 59 :core:network repository tests plus the baseline Kotlin DTO harness (62 tests) on main and merged trees; no :app or feature module test ran"},
     "limits": "Presence of tests, not line or branch coverage. FEAT-2014 still has no test (no test references LegalLinks). The 967 annotation count uses the baseline formula (@Test under src/test, src/testDebug, src/testDemo of android/app, core/*, feature/*); executed counts can exceed annotations when Gradle runs a module per variant."},
]

other = {
    "overallIntegrationStatus_launchFeatures": {"baseline_21b66d1": c0["overall"], "baseline_a": cA["overall"], "baseline_b": cB["overall"],
                                                "formula": "count of launch features (35) per overallIntegrationStatus"},
    "connectedInCode": {"formula": "launch features with all six Android/backend/DB component statuses IMPLEMENTED (code, not runtime verified)",
                        "baseline_21b66d1": ids(c0["connectedInCode"]), "baseline_a": ids(cA["connectedInCode"]), "baseline_b": ids(cB["connectedInCode"])},
    "wiredAllLayers": {"formula": "launch features where none of the six Android/backend/DB statuses is MISSING or NOT_APPLICABLE",
                       "baseline_21b66d1": len(c0["wiredAllLayers"]), "baseline_a": len(cA["wiredAllLayers"]), "baseline_b": len(cB["wiredAllLayers"])},
    "uiOnly": {"formula": "launch features with Android UI present (not MISSING/NOT_APPLICABLE) and Android business logic MISSING",
               "baseline_21b66d1": ids(c0["uiOnly"]), "baseline_a": ids(cA["uiOnly"]), "baseline_b": ids(cB["uiOnly"])},
    "launchBackendMissing": {"formula": "launch features with backendEndpointStatus or backendBusinessLogicStatus MISSING",
                             "baseline_21b66d1": ids(c0["launchBackendMissing"]), "baseline_a": ids(cA["launchBackendMissing"]), "baseline_b": ids(cB["launchBackendMissing"])},
    "missingFrontendIntegrations": {"formula": "Android Retrofit operations with no production caller (baseline: 01-frontend/API_REQUIREMENTS.json declaredButNotReached)",
                                    "baseline_21b66d1": 13, "baseline_a": 12, "baseline_b": 12,
                                    "changed": "GET /api/v1/media/{media_id} is now reached (OwnerMediaFetcherFactory, ContributionMedia.kt:247). The other 12 have no feature or app caller of their repository method on 63bcb0e (git grep, this step); Services.kt is unchanged since 21b66d1.",
                                    "still_unreached": ["DELETE /api/v1/devices/push-token", "GET /api/v1/creators/applications", "GET /api/v1/crowds/heatmap", "GET /api/v1/crowds/typical-week",
                                                        "GET /api/v1/destinations/{destination_id}/boundary", "GET /api/v1/footprints/community/summary", "GET /api/v1/maps/files/{token}",
                                                        "GET /api/v1/maps/terrain/manifest", "GET /api/v1/me/preferences", "POST /api/v1/creators/referrals",
                                                        "POST /api/v1/footprints/{footprint_id}/flags", "PUT /api/v1/devices/push-token"]},
}
coverage = {
    "workflow": "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT", "step": "revalidation (round 0)", "generated": GEN,
    "method": "Start from the baseline MASTER_FEATURE_MATRIX.json rows (21b66d1); apply only the cell changes listed in cellChanges, each with evidence; recompute every figure with the baseline formulas (K/model.py, COUNTS.json). The script first reproduces the published baseline values (7/35, 18/32, 29/30, 34/35, connectedInCode 3, wiredAllLayers 26, uiOnly 4, launchBackendMissing 1) and stops if any differs.",
    "baselines": {"baseline_21b66d1": "published baseline audit", "baseline_a": "Android main 63bcb0e + backend main (0.11.0)", "baseline_b": "Android main 63bcb0e + backend 68cbe70 (0.14.0)"},
    "launchFeatures": len(cA["launch"]), "hiddenGems": "FEAT-011 UNDER DEVELOPMENT - INTENTIONALLY DEFERRED; excluded from every denominator.",
    "dimensions": dims, "otherMatrixFigures": other,
    "cellChanges": {"baseline_a": [{"feature": f, "column": c, "from": o, "to": n, "evidence": r} for f, c, o, n, r in CH_A],
                    "baseline_b_additional": [{"feature": f, "column": c, "from": o, "to": n, "evidence": r} for f, c, o, n, r in CH_B_EXTRA]},
    "noArbitraryReadinessPercentage": "No overall readiness percentage is reported; unknown is not counted as working.",
}

# ------------------------------------------------------------------ disputed conclusions
def dsrc(fid):
    return {s["investigation"]: {"baseline_a": s["baseline_a"], "baseline_b": s["baseline_b"]} for s in cov[fid]}


disputes = [
    {"id": "DC-01", "subject": "FINDING-512 classification", "type": "investigations disagree", "positions": [
        {"by": "investigation A", "position": "PARTIALLY RESOLVED (main): footprint photos authenticated; tip photos still load the bare URL."},
        {"by": "investigation C", "position": "ALREADY RESOLVED (main): OwnerMediaFetcherFactory plus authenticated getPhoto 200."},
        {"by": "investigation F", "position": "REQUIRES RUNTIME VERIFICATION: fix present but not executed."}],
     "investigation_values": dsrc("FINDING-512"),
     "resolution": "PARTIALLY RESOLVED (main) on both baselines.",
     "counter_evidence": "ContributionCards.kt:141/187/201 on 63bcb0e passes local = true for tip cards, so AsyncImage receives the raw URL; LocalAwarenessTipDialog.kt:199 does the same; the backend returns photo_url to the owner for pending tip media (local_awareness.py:106, media/service.py:109-113). C's evidence covers footprints only. F's runtime concern applies to device rendering, which is a limit, not a reason to withhold the static classification the baseline used for the defect.",
     "affects_launch_or_seeding": "No (P2; baseline blocksIntegration true remains for the tip half)."},
    {"id": "DC-02", "subject": "FINDING-2010 classification", "type": "investigations disagree", "positions": [
        {"by": "investigation A", "position": "STILL VALID: search and area controls still inside ExploreContent."},
        {"by": "investigation F", "position": "INSUFFICIENT EVIDENCE: Explore behaviour is A's scope; static reading suggests the defect persists; not confirmed by F."}],
     "investigation_values": dsrc("FINDING-2010"), "resolution": "STILL VALID on both baselines (owner investigation A's evidence).",
     "counter_evidence": "F's entry is a scope hand-off and contains no contrary observation.", "affects_launch_or_seeding": "No."},
    {"id": "DC-03", "subject": "FINDING-3002 classification", "type": "investigations disagree", "positions": [
        {"by": "investigation D", "position": "STILL VALID: only 'the first market is India' on main and 68cbe70."},
        {"by": "investigation F", "position": "INSUFFICIENT EVIDENCE: the stack touched the docs; contents not reviewed by F."}],
     "investigation_values": dsrc("FINDING-3002"), "resolution": "STILL VALID on both baselines.",
     "counter_evidence": "D's git grep ran on 68cbe70, which contains every stack change to those docs.", "affects_launch_or_seeding": "Blocks seeding scope sizing (unchanged from baseline)."},
    {"id": "DC-04", "subject": "FINDING-4508 classification", "type": "investigations disagree", "positions": [
        {"by": "investigation A", "position": "STILL VALID: deviceArea() maps every non-Available fix to null in three ViewModels."},
        {"by": "investigation F", "position": "INSUFFICIENT EVIDENCE: discovery screens are A's scope."}],
     "investigation_values": dsrc("FINDING-4508"), "resolution": "STILL VALID on both baselines.",
     "counter_evidence": "F's entry is a scope hand-off and agrees that results 'still appear to map to areaRequired'.", "affects_launch_or_seeding": "No."},
    {"id": "DC-05", "subject": "FINDING-4503 Baseline B classification", "type": "investigations disagree", "positions": [
        {"by": "investigation B", "position": "STILL VALID on B: probe i11 identical on #11-#15; limits keyed only by IP."},
        {"by": "investigation E", "position": "PARTIALLY RESOLVED on B (PR #11): the forged X-Forwarded-For route no longer chooses the bucket."}],
     "investigation_values": dsrc("FINDING-4503"), "resolution": "STILL VALID on both baselines.",
     "counter_evidence": "The acceptance criterion ('A valid refresh succeeds while the same IP has produced 60 invalid refreshes') fails at runtime on #15 in both B's and E's runs. The forged-header route is tracked by FINDING-1011, classified ALREADY RESOLVED on Baseline B, so counting it again here would double-credit one fix. If the reviewer prefers E's reading, the only change is 4503 B: STILL VALID -> PARTIALLY RESOLVED (counts B: STILL VALID -1, PARTIALLY RESOLVED +1).",
     "affects_launch_or_seeding": "No (P2)."},
    {"id": "DC-06", "subject": "FINDING-4506 Baseline B classification", "type": "investigations disagree", "positions": [
        {"by": "investigation B", "position": "ALREADY RESOLVED on B (PR #11): runtime probe i10 shows no SQL parameters or user data in the 500 log on #11-#15; hide_parameters=True."},
        {"by": "investigation F", "position": "STILL VALID on B: JsonFormatter.REDACT_KEYS still defined but not applied; full traceback logged (static)."}],
     "investigation_values": dsrc("FINDING-4506"), "resolution": "ALREADY RESOLVED on Baseline B (PR #11); STILL VALID on Baseline A.",
     "counter_evidence": "The acceptance criterion ('No user free text, user id or coordinate appears in error logs for the TEST-4509 request') was checked at runtime by B and passes on #11-#15; this step confirmed hide_parameters=True in core/db.py on 0159176 and 68cbe70. F's observation is the secondary clean-up item of the recommended resolution and shows no leaked value.",
     "affects_launch_or_seeding": "No (P2)."},
    {"id": "DC-07", "subject": "FINDING-526 stash_dependent flag", "type": "evidence contested", "positions": [
        {"by": "investigation A", "position": "stash_dependent true: b9abaf9's backend was not checked for the tip/footprint GET-by-id route."},
        {"by": "investigations C and F", "position": "stash_dependent false."}],
     "resolution": "stash_dependent false.",
     "counter_evidence": "This step read b9abaf9's contracts/openapi.yaml: /api/v1/local-awareness/{report_id} has DELETE only and /api/v1/footprints/{footprint_id} PATCH and DELETE only, the same as main and 68cbe70.",
     "affects_launch_or_seeding": "No."},
    {"id": "DC-08", "subject": "FINDING-1520 Baseline B resolution location", "type": "investigations differ in detail", "positions": [
        {"by": "investigation D", "position": "PARTIALLY RESOLVED, PR #14."},
        {"by": "investigation F", "position": "PARTIALLY RESOLVED, 'PR #14/#15 (docs)'."}],
     "resolution": "PARTIALLY RESOLVED in PR #14 (a3d7320); #15 only moves the row.",
     "counter_evidence": "git show of DATABASE_SCHEMA.md: 0 matches on main and #11; trigger_counters only on #13; besttime_venues.week_hours first on a3d7320 (line 157), line 158 on 68cbe70. Both investigations classify the finding PARTIALLY RESOLVED on B; note that only one of the 11 tables appears, through one column.",
     "affects_launch_or_seeding": "No (P3 docs)."},
    {"id": "DC-09", "subject": "Expected merge conflicts between the PR stack and main / android/ui-refresh", "type": "orchestrator expectation contradicted by evidence", "positions": [
        {"by": "SOURCE_RECONCILIATION.md (orchestrator)", "position": "Combining the stack with main will conflict in android/ (contract pin, DTOs); the stack carries minSdk 26."},
        {"by": "investigations B, C, D", "position": "git merge-tree --write-tree of main with #11, #13, #14 and #15 reports 0 conflicted files; minSdk 33 survives the 3-way merge; the problems are semantic (pin 0.12.0 vs contract 0.14.0, primary_photo missing in the DTO, consent_generation)."}],
     "resolution": "Zero textual conflicts; semantic breaks recorded as FINDING-7004 and FINDING-7005.",
     "counter_evidence": "Re-run in this step: git merge-tree --write-tree --name-only 63bcb0e 68cbe70 exits 0 and prints only the tree id (revalidation/work/merge_tree_main_vs_68cbe70.txt).",
     "affects_launch_or_seeding": "Affects the recommended merge sequence (integration), not launch directly."},
    {"id": "DC-10", "subject": "Number of conflicted files when merging b9abaf9 into main", "type": "count correction", "positions": [
        {"by": "investigation B (merge_sequence_evidence.md table and REPORT.md)", "position": "20 conflicted files."},
        {"by": "investigation B raw output (evidence/merge_tree_outputs.txt) and this step's re-run", "position": "21 conflicted files (19 android/, backend/app/domains/crowds/router.py, contracts/openapi.sha256)."}],
     "resolution": "21 conflicted files.",
     "counter_evidence": "git merge-tree --write-tree --name-only 63bcb0e b9abaf9 exits 1 with 21 CONFLICT lines and 21 distinct paths (revalidation/work/merge_tree_main_vs_b9abaf9.txt).",
     "affects_launch_or_seeding": "No; b9abaf9 is historical and must not be merged."},
    {"id": "DC-11", "subject": "NEW-A-004 (cab2a85 photo-deletion fix dropped) as a separate P1 launch blocker", "type": "deduplication", "positions": [
        {"by": "investigation A", "position": "New P1 finding with blocksLaunch true, dependent on FINDING-1501."},
        {"by": "revalidation", "position": "Same user-visible defect and same fix as FINDING-1501 (P1, blocksLaunch true, STILL VALID on both baselines); a second blocker would double-count one defect."}],
     "resolution": "Merged into FINDING-1501; the dropped-fix history, the new 'Remove photo' path and the published Terms section 13.6 are recorded in its evidence and rationale.",
     "counter_evidence": "FINDING-1501's recommended resolution already covers detachment ('serve approved media publicly only while a visible community item references it'). B, D and F also cite the dropped cab2a85 fix under FINDING-1501.",
     "affects_launch_or_seeding": "Launch blocker count: unchanged by the merge (FINDING-1501 already blocks)."},
    {"id": "DC-12", "subject": "NEW-F-002 (export omits creator application name and email) as a new finding", "type": "deduplication", "positions": [
        {"by": "investigation F", "position": "New P3 finding, related to FINDING-1009."},
        {"by": "revalidation", "position": "Same root cause (export allow-list) and acceptance criterion as FINDING-1009."}],
     "resolution": "Merged into FINDING-1009 as evidence.", "counter_evidence": "FINDING-1009 acceptance criterion: 'Export lists all user-linked data'.",
     "affects_launch_or_seeding": "No."},
    {"id": "DC-13", "subject": "Severity of the consent_generation defect (FINDING-7004)", "type": "severity differs between candidates", "positions": [
        {"by": "investigation A (NEW-A-006)", "position": "P2"}, {"by": "investigation B (NEW-B-002)", "position": "P3"},
        {"by": "investigation C (NEW-C-001)", "position": "P2, runtime verified (P-CG probe)"}],
     "resolution": "P2, Baseline B only, blocksIntegration true.",
     "counter_evidence": "Contributions of every account that ever withdrew are silently discarded (data loss of crowd contributions, no user signal), which fits P2 'recoverable but material' rather than P3 cleanup.",
     "affects_launch_or_seeding": "No; affects the merge and release order."},
    {"id": "DC-14", "subject": "Severity of the creator-handle rule (FINDING-7003)", "type": "severity differs between candidates", "positions": [
        {"by": "investigation C (NEW-C-003)", "position": "P3"}, {"by": "investigation F (NEW-F-001)", "position": "P2"}],
     "resolution": "P2.",
     "counter_evidence": "Applicants with only one of the two platforms cannot apply at all although the server accepts them; that makes part of a launch feature unavailable for a user group, more than a minor inconsistency. Product decision still decides the intended rule.",
     "affects_launch_or_seeding": "No."},
    {"id": "DC-15", "subject": "Availability of PostgreSQL/PostGIS for runtime checks", "type": "environment record corrected", "positions": [
        {"by": "setup/SOURCE_STATE.md", "position": "PostgreSQL and PostGIS absent; database runtime checks blocked."},
        {"by": "investigations B, C, D, E, F", "position": "PostgreSQL 16.10 + PostGIS 3.4 provisioned per run through micromamba (baseline runner pattern), used with synthetic fixtures and dropped afterwards."}],
     "resolution": "Database runtime checks were possible and were run; SOURCE_STATE's statement applied only to the system PATH.",
     "counter_evidence": "Investigation testing records list per-run clusters on ports 55442-55446 and their deletion.",
     "affects_launch_or_seeding": "No."},
    {"id": "DC-16", "subject": "Owner-reported Android facts", "type": "external evidence vs repository counts", "positions": [
        {"by": "owner (Addendum 1)", "position": "minSdk 33 across all 39 modules; 1,001 unit tests, 0 failures, 8 skipped (excluding :app); Android build PASS."},
        {"by": "repository (this step and A)", "position": "android/settings.gradle.kts includes 38 Gradle modules plus the build-logic included build (39 if counted); RovaSdk.MIN = 33 is applied by the convention plugins; 967 @Test annotations in unit source sets (952 excluding :app)."}],
     "resolution": "No contradiction: 38 modules + build-logic = 39; executed test counts can exceed annotation counts when modules run per variant. Build PASS and 1,001 tests remain external evidence; not reproduced (no Android SDK).",
     "counter_evidence": "n/a", "affects_launch_or_seeding": "No; Android unit tests do not prove integration in any case."},
]
REVIEWER_FINDINGS = [
    {"review_round": 1, "review": REVIEW1, "id": "R1-01", "item": "FINDING-1501", "severity": "blocking", "disposition": "FIXED",
     "reviewer_position": "The evidence entry merged from NEW-A-004 said 'cab2a85 not an ancestor of main or any stack head'; git merge-base --is-ancestor cab2a85 63bcb0e succeeds (also 9302111, b9abaf9), and it contradicts investigation F's entry.",
     "revalidation_position": "Agreed. Re-ran git merge-base --is-ancestor cab2a85 against 63bcb0e, 9302111, b9abaf9 (ancestor) and 0159176, 2d9e6a3, a3d7320, 68cbe70, 21b66d1 (not an ancestor), git show --stat 9302111 (removes media/service.py -27, engagement/router.py, discovery/local_awareness.py) and the 'async def discard' count (0 on 63bcb0e, 9302111 and the four stack heads; 1 on cab2a85, 6a19585, 18f170a, b9abaf9).",
     "change": "Evidence result corrected in the matrix and in reval_data.py; resolution_location (matrix, LAUNCH_BLOCKERS_REVALIDATION.json/.md) and the rationale reworded to say the partial fix sits in commits already in main's history whose backend hunks 9302111 removed, so remediation restores those hunks rather than merging cab2a85.",
     "unchanged": "classification STILL VALID on both baselines, severity P1, STILL BLOCKING on both baselines, stash_dependent true"},
    {"review_round": 1, "review": REVIEW1, "id": "N1", "item": "FINDING-1002, FINDING-1003", "severity": "non-blocking note", "disposition": "FINDING-1002 ADOPTED; FINDING-1003 KEPT (both positions recorded)",
     "reviewer_position": "FINDING-1002's generic stash note is not true for b9abaf9 (no BestTime module there, no legacy flag on POST /crowds/observations, Android main sends no coordinate observations); FINDING-1003's stash_dependent true is cautious rather than necessary, and over-marking hides nothing.",
     "revalidation_position": "FINDING-1002: agreed and verified (b9abaf9: 0 backend paths named besttime, 0 'besttime_' matches; crowds/router.py:57-73 and engine.py:59-64; no submitCrowdObservations operation in android/ production code on 63bcb0e); stash_note replaced, stash_dependent stays false. FINDING-1003: kept true. The finding's cited mechanism (predictions gated by legacy_coordinate_observations_enabled) does not exist on b9abaf9, B's probe p21 could not run there (KeyError), so prediction behaviour under the stash is unmeasured; the user-visible outcome is probably the same because Android main sends no observations, but that is inference, not a measurement.",
     "change": "FINDING-1002 stash_note only.", "unchanged": "FINDING-1003 entry; stash_dependent_ids and all counts"},
    {"review_round": 1, "review": REVIEW1, "id": "N2", "item": "FINDING-7000", "severity": "non-blocking note", "disposition": "ADOPTED",
     "reviewer_position": "The published-Terms quotes can also be cited from cab2a85:rova-landing/content/legal/terms.md lines 70 and 76 (v2.0).",
     "revalidation_position": "Verified: line 70 is section 2.1 (18 and over), line 76 is section 2.4 (acceptance and record of the accepted version); the file header says version 2.0, and the file is absent on 63bcb0e because 9302111 removed rova-landing/.",
     "change": "Citation appended to FINDING-7000 observedBehaviour in NEW_FINDINGS.json, with a round-1 revisionHistory entry.",
     "unchanged": "severity P1, blocksLaunch true, stash_dependent false"},
]
dispute_doc = {"workflow": "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT", "step": "revalidation (round 0; round 1 corrections)", "generated": GEN,
               "count": len(disputes), "investigationDisagreementsOnClassification": sorted(disagreements, key=lambda i: int(i[8:])),
               "reviewerFindings": REVIEWER_FINDINGS, "conclusions": disputes}
assert set(dispute_doc["investigationDisagreementsOnClassification"]) == {"FINDING-512", "FINDING-2010", "FINDING-3002", "FINDING-4508", "FINDING-4503", "FINDING-4506"}

# ------------------------------------------------------------------ write
os.makedirs(OUT, exist_ok=True)


def dump(name, obj):
    with open(os.path.join(OUT, name), "w") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
        fh.write("\n")


dump("FINDING_RECONCILIATION_MATRIX.json", matrix)
dump("NEW_FINDINGS.json", new_doc)
dump("LAUNCH_BLOCKERS_REVALIDATION.json", lb)
dump("COVERAGE_RECALCULATION.json", coverage)
dump("DISPUTED_CONCLUSIONS.json", dispute_doc)


# ------------------------------------------------------------------ markdown
def frac(d):
    return f"{d['numerator']} of {d['denominator']} ({d['percent']}%)"


md = ["# Launch blockers revalidation", "",
      "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT, revalidation step (round 0; round 1 correction for review R1-01 on FINDING-1501, no status or count changed). Generated from `LAUNCH_BLOCKERS_REVALIDATION.json`; the counts below come from that file.", "",
      "- **Baseline A (current):** Android main 63bcb0e + backend main (contract 0.11.0).",
      "- **Baseline B (intended):** Android main 63bcb0e + backend 68cbe70 (contract 0.14.0, stack #11 → #13 → #14 → #15).", "",
      "## Summary", "",
      "| | Baseline A | Baseline B |", "|---|---|---|",
      f"| Baseline blockers still blocking | {lb['summary']['baselineA']['stillBlocking']} of 17 | {lb['summary']['baselineB']['stillBlocking']} of 17 |",
      f"| Baseline blockers resolved | {lb['summary']['baselineA']['resolved']} ({', '.join(lb['summary']['baselineA']['resolvedIds'])}) | {lb['summary']['baselineB']['resolved']} ({', '.join(lb['summary']['baselineB']['resolvedIds'])}) |",
      f"| New launch blockers | {lb['summary']['baselineA']['newBlockers']} ({', '.join(lb['summary']['newBlockerIds'])}) | {lb['summary']['baselineB']['newBlockers']} ({', '.join(lb['summary']['newBlockerIds'])}) |",
      f"| Current launch blockers | **{lb['summary']['baselineA']['currentTotal']}** | **{lb['summary']['baselineB']['currentTotal']}** |",
      f"| Conditional blockers (product decision) still open | {lb['summary']['conditionalStillOpen']['baselineA']} of 6 | {lb['summary']['conditionalStillOpen']['baselineB']} of 6 |", "",
      "No P0 exists in the baseline or among the new findings. FINDING-502 is resolved at the static level: the links exist and the pages are served, but no device tap test ran. Stash-dependent blockers (would differ under b9abaf9's backend): "
      + (", ".join(lb["summary"]["stashDependentBlockers"]) or "none") + ".", "",
      "## The 17 baseline blockers", "",
      "| Finding | Sev | Title | Baseline A | Baseline B | Resolution exists | Remaining work |", "|---|---|---|---|---|---|---|"]
for b in blockers:
    md.append(f"| {b['finding_id']} | {b['baseline_severity']} | {b['title']} | {b['baseline_a']['blocker_status']} ({b['baseline_a']['classification']}) | {b['baseline_b']['blocker_status']} ({b['baseline_b']['classification']}) | {b['resolution_location']} | {b['remaining_work']} |")
md += ["", "## Conditional blockers (block launch unless a product decision removes them from scope)", "",
       "| Finding | Sev | Title | Baseline A | Baseline B |", "|---|---|---|---|---|"]
for c in cond:
    md.append(f"| {c['finding_id']} | {c['baseline_severity']} | {c['title']} | {c['baseline_a']['classification']} | {c['baseline_b']['classification']} |")
md += ["", "## New launch blockers", "", "| Finding | Sev | Title | Applies to | Reason |", "|---|---|---|---|---|"]
for n in newb:
    md.append(f"| {n['finding_id']} | {n['severity']} | {n['title']} | {', '.join(n['applies_to'])} | {n['reason']} |")
md += ["", "## New findings that do not block launch", "", "| Finding | Sev | Applies to | Blocks integration | Why not a launch blocker |", "|---|---|---|---|---|"]
for n in not_blocking:
    md.append(f"| {n['finding_id']} | {n['severity']} | {', '.join(n['applies_to'])} | {n['blocksIntegration']} | {n['why_not_launch_blocking']} |")
md += ["", "## Per-blocker evidence", ""]
for b in blockers:
    md.append(f"- **{b['finding_id']}** ({b['evidence_basis']}): {b['rationale']}")
md += ["", "Hidden Gems remains UNDER DEVELOPMENT — INTENTIONALLY DEFERRED; no Hidden Gems item is a launch blocker.", ""]
open(os.path.join(OUT, "LAUNCH_BLOCKERS_REVALIDATION.md"), "w").write("\n".join(md))

cm = ["# Coverage recalculation", "",
      "ROVA_FULL_STACK_DIFFERENTIAL_AUDIT, revalidation step (round 0). Generated from `COVERAGE_RECALCULATION.json`.", "",
      "Method: start from the baseline `MASTER_FEATURE_MATRIX.json` rows, apply only the evidence-backed cell changes listed below, and recompute with the baseline formulas. The generator first reproduces every published baseline value and stops if one differs. Launch features: 35. Hidden Gems (FEAT-011) is UNDER DEVELOPMENT — INTENTIONALLY DEFERRED and excluded from every denominator. No overall readiness percentage is reported.", "",
      "| Dimension | Formula | Baseline 21b66d1 | Baseline A | Baseline B | Limits |", "|---|---|---|---|---|---|"]
for d in dims:
    if "numerator" in d["baseline_a"]:
        cm.append(f"| {d['dimension']} | {d['formula']} | {frac(d['baseline_21b66d1'])} | {frac(d['baseline_a'])} | {frac(d['baseline_b'])} | {d['limits']} |")
    else:
        a0, aa, ab = d["baseline_21b66d1"], d["baseline_a"], d["baseline_b"]
        cm.append(f"| {d['dimension']} | {d['formula']} | {a0['records']} records, {a0['structurallyCompatible']} structural, {a0['semanticMismatch']} semantic | {aa['records']} records, {aa['structurallyCompatible']} structural, {aa['semanticMismatch']} semantic, {aa['changedVsBaseline']} changed | {ab['records']} records ({ab['backendOnlyFields']} backend-only), {ab['structurallyCompatible']} structural, {ab['semanticMismatch']} semantic | {d['limits']} |")
cm += ["", "## Rows counted", ""]
for d in dims:
    if "numerator_rows" in d:
        den = f"denominator {len(d['denominator_rows'])} rows {d['denominator_rows']}" if d.get("denominator_rows") else "denominator: 20 content dependencies (DEP-3000..3020 without DEP-3017)"
        cm.append(f"- **{d['dimension']}**: numerator {json.dumps(d['numerator_rows'])}; {den}.")
    if "missing_rows" in d:
        cm.append(f"- **{d['dimension']}**: launch features without a mapped test: {d['missing_rows']}.")
cm += ["", "## Other matrix figures", "", "| Figure | Formula | Baseline 21b66d1 | Baseline A | Baseline B |", "|---|---|---|---|---|"]
for k, v in other.items():
    def show(x):
        if isinstance(x, list):
            return f"{len(x)} ({', '.join(x)})" if x else "0"
        if isinstance(x, dict):
            return "; ".join(f"{a}: {b}" for a, b in sorted(x.items()))
        return str(x)
    cm.append(f"| {k} | {v['formula']} | {show(v['baseline_21b66d1'])} | {show(v['baseline_a'])} | {show(v['baseline_b'])} |")
cm += ["", f"Missing frontend integrations detail: {other['missingFrontendIntegrations']['changed']}", "",
       "## Cell changes applied", "", "| Baseline | Feature | Column | From | To | Evidence |", "|---|---|---|---|---|---|"]
for f, c, o, n, r in CH_A:
    cm.append(f"| A and B | {f} | {c} | {o} | {n} | {r} |")
for f, c, o, n, r in CH_B_EXTRA:
    cm.append(f"| B only | {f} | {c} | {o} | {n} | {r} |")
cm += ["", "Every other cell keeps its baseline value: backend, contracts, deploy and validation on main are byte-identical to 21b66d1, and investigation A found no other Android column change. Android columns are static (no Android SDK); the owner-reported build PASS and 1,001 unit tests are external evidence and do not prove integration.", ""]
open(os.path.join(OUT, "COVERAGE_RECALCULATION.md"), "w").write("\n".join(cm))

print(json.dumps({"A": summary["counts_baseline_a"], "B": summary["counts_baseline_b"], "new": new_doc["counts"],
                  "blockers": lb["summary"]["baselineA"] | {"B": lb["summary"]["baselineB"]},
                  "disputes": len(disputes), "stash": summary["stash_dependent_ids"],
                  "cov": {d["dimension"]: (d["baseline_a"], d["baseline_b"]) for d in dims if "numerator" in d["baseline_a"]},
                  "overall": other["overallIntegrationStatus_launchFeatures"]}, indent=1))
