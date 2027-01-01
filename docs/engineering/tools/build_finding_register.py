#!/usr/bin/env python3
"""Build docs/engineering/FINDING_REGISTER.json from the published audit branches.

Reads every source with `git show <pinned sha>:<path>`, so it needs only a clone with
the audit commits fetched (`git fetch origin`). It never changes application files.

Run from the repository root:
    python3 docs/engineering/tools/build_finding_register.py

Rules applied:
- Source finding IDs are preserved unchanged. IDs that are not globally unique are
  namespaced with their source prefix (BAA:, RDI:, ANDPERF:) in `registerId`.
- An entry that repeats another is kept with `duplicateOf` pointing at the canonical entry;
  nothing is dropped.
- Status is kept per baseline: A (current: main) and B (intended: main Android +
  backend PR stack #11 -> #13 -> #14 -> #15, contract 0.14.0).
- `evidence` records what the status rests on. Statuses that come only from a source
  document or commit message are marked SOURCE_CLAIM, never as verified.
"""
import json
import re
import subprocess
import sys
from collections import Counter, OrderedDict

SOURCES = OrderedDict([
    ("FSIA", {"name": "Baseline full-stack integration audit", "pr": 16,
              "branch": "audit/full-stack-integration", "sha": "8f5d93f",
              "audited": "21b66d1", "root": "docs/audit/full-stack-integration"}),
    ("DIFF", {"name": "Differential full-stack integration audit", "pr": 17,
              "branch": "audit/differential-63bcb0e", "sha": "b3920fe",
              "audited": "63bcb0e (A) and 68cbe70 (B)",
              "root": "docs/audit/full-stack-integration-differential"}),
    ("BAA", {"name": "Backend architecture audit 2026-12-29", "pr": 12,
             "branch": "docs/backend-architecture-audit", "sha": "00106ad", "audited": "21b66d1",
             "root": "docs/audit/BACKEND_ARCHITECTURE_AUDIT_2026-12-29.md"}),
    ("RDI", {"name": "Regional destination and crowd intelligence audit", "pr": 18,
             "branch": "docs/regional-destination-intelligence", "sha": "611dd8d",
             "audited": "63bcb0e", "root": "docs/audit/regional-destination-intelligence"}),
    ("ANDPERF", {"name": "Android performance implementation status", "pr": None,
                 "branch": "snapshot/rova-pre-integration-audit", "sha": "b9abaf9",
                 "audited": "18f170a + working tree (carried into 63bcb0e per owner)",
                 "root": "docs/android/performance/IMPLEMENTATION_STATUS.md"}),
])


def show(sha, path):
    return subprocess.check_output(["git", "show", f"{sha}:{path}"]).decode("utf-8")


def js(sha, path):
    return json.loads(show(sha, path))


def first_sentence(text, limit=170):
    text = re.sub(r"\s+", " ", re.sub(r"\*\*", "", text)).strip()
    m = re.match(r"(.+?[.;])(\s|$)", text)
    s = m.group(1) if m and len(m.group(1)) <= limit else text
    return s if len(s) <= limit else s[: limit - 1].rstrip() + "…"


NORMALIZED = {
    "STILL VALID": "open", "OPEN": "open", "NEW - OPEN": "open", "REQUIRES COMBINED IMPLEMENTATION": "open",
    "ALREADY RESOLVED": "resolved", "RESOLVED": "resolved", "PARTIALLY RESOLVED": "partial",
    "CLAIMED RESOLVED": "claimed-resolved", "CLAIMED PARTIALLY RESOLVED": "claimed-partial",
    "BLOCKED": "open", "UNKNOWN": "unknown", "NOT ASSESSED": "not-assessed", "DEFERRED": "deferred",
    "INFORMATIONAL": "informational", "NOT APPLICABLE": "not-applicable", "DUPLICATE": "duplicate",
}


def status(classification, basis, where=None, note=None):
    d = {"classification": classification, "state": NORMALIZED[classification], "evidence": basis}
    if where:
        d["resolutionLocation"] = where
    if note:
        d["note"] = note
    return d


ROADMAP = {  # from IMPLEMENTATION_HANDOFF_0.14.0.md section 5
    "FINDING-7004": "S1", "FINDING-1000": "S1", "FINDING-1010": "S1", "FINDING-1011": "S1",
    "FINDING-4506": "S1", "FINDING-4511": "S1", "FINDING-2507": "S1",
    "FINDING-7005": "S3", "FINDING-7010": "S3", "FINDING-2500": "S3", "FINDING-523": "S3",
    "FINDING-1501": "S4", "FINDING-1001": "S4", "FINDING-7000": "S5",
    "FINDING-500": "S6", "FINDING-539": "S6", "FINDING-2002": "S6", "FINDING-3500": "S6",
    "FINDING-503": "S6", "FINDING-506": "S6", "FINDING-4501": "S6",
    "FINDING-509": "S7", "FINDING-1018": "S7", "FINDING-2015": "S7", "FINDING-1002": "S7",
    "FINDING-1003": "S7", "FINDING-3000": "S8",
}


def build():
    S = SOURCES
    entries = []
    fsia = js(S["FSIA"]["sha"], S["FSIA"]["root"] + "/MASTER_FINDINGS.json")
    droot = S["DIFF"]["root"]
    matrix = {r["finding_id"]: r for r in js(S["DIFF"]["sha"], droot + "/FINDING_RECONCILIATION_MATRIX.json")["findings"]}
    newf = js(S["DIFF"]["sha"], droot + "/NEW_FINDINGS.json")["findings"]
    lb = js(S["DIFF"]["sha"], droot + "/LAUNCH_BLOCKERS_REVALIDATION.json")
    blockA = {b["finding_id"] for b in lb["blockers"] if b["baseline_a"]["classification"] != "ALREADY RESOLVED"} | set(lb["summary"]["newBlockerIds"])
    blockB = {b["finding_id"] for b in lb["blockers"] if b["baseline_b"]["classification"] != "ALREADY RESOLVED"} | set(lb["summary"]["newBlockerIds"])
    conditional = {c["finding_id"] if isinstance(c, dict) else c for c in lb.get("conditional", [])}

    # 1. Baseline canonical findings (130), reconciled by the differential audit.
    for f in fsia["findings"]:
        r = matrix[f["id"]]
        entries.append({
            "registerId": f["id"], "sourceId": f["id"], "source": "FSIA",
            "title": f["title"], "severity": {"original": f["severity"],
                                             "currentA": r["current_severity"], "currentB": r["current_severity_baseline_b"]},
            "layer": f["layer"], "features": f.get("affectedFeatureAll") or f["affectedFeature"],
            "hiddenGems": bool(f.get("tags", {}).get("hiddenGems")),
            "statusA": status(r["classification"], "AUDIT_RECONCILED:" + r["evidence_basis"],
                              r["resolution_location"] if r["classification"] != "STILL VALID" else None),
            "statusB": status(r["classification_baseline_b"], "AUDIT_RECONCILED:" + r["evidence_basis"],
                              r["resolution_location"] if r["classification_baseline_b"] != "STILL VALID" else None),
            "launchBlocker": {"A": f["id"] in blockA, "B": f["id"] in blockB,
                              "conditional": f["id"] in conditional},
            "blocksSeeding": f["blocksSeeding"], "stashDependent": r["stash_dependent"] in (True, "True"),
            "originalVerification": f["verificationStatus"], "confidence": f["confidence"],
            "recommendedOwner": f["recommendedOwner"], "roadmapStep": ROADMAP.get(f["id"]),
            "duplicateOf": None, "relatedIds": [],
            "sourceRef": f"{S['FSIA']['branch']}@{S['FSIA']['sha']}:{S['FSIA']['root']}/MASTER_FINDINGS.json",
        })
    # 1b. The 19 records merged as duplicates by the baseline review; kept, not dropped.
    for d in fsia["duplicates"]:
        rec = d["record"]
        entries.append({
            "registerId": d["id"], "sourceId": d["id"], "source": "FSIA", "title": rec["title"],
            "severity": {"original": d["originalSeverity"]}, "layer": rec.get("layer"),
            "features": rec.get("affectedFeature"), "hiddenGems": bool(rec.get("tags", {}).get("hiddenGems")),
            "statusA": status("DUPLICATE", "AUDIT_REVIEW", note=d["reason"][:300]),
            "statusB": status("DUPLICATE", "AUDIT_REVIEW"),
            "launchBlocker": {"A": False, "B": False, "conditional": False},
            "duplicateOf": d["canonicalId"], "relatedIds": [],
            "sourceRef": f"{S['FSIA']['branch']}@{S['FSIA']['sha']}:{S['FSIA']['root']}/MASTER_FINDINGS.json#duplicates",
        })
    # 2. New differential findings (11).
    for f in newf:
        app = f["baselineApplicability"]
        entries.append({
            "registerId": f["id"], "sourceId": f["id"], "source": "DIFF", "title": f["title"],
            "severity": {"original": f["severity"], "currentA": f["severity"] if app["A"] else None,
                         "currentB": f["severity"] if app["B"] else None},
            "layer": f["layer"], "features": f["affectedFeature"],
            "hiddenGems": bool(f.get("tags", {}).get("hiddenGems")),
            "statusA": status("NEW - OPEN" if app["A"] else "NOT APPLICABLE", "AUDIT_REVIEWED:" + f["verificationStatus"]),
            "statusB": status("NEW - OPEN" if app["B"] else "NOT APPLICABLE", "AUDIT_REVIEWED:" + f["verificationStatus"]),
            "launchBlocker": {"A": f["id"] in blockA, "B": f["id"] in blockB, "conditional": False},
            "blocksSeeding": f["blocksSeeding"], "stashDependent": f.get("stash_dependent") in (True, "True"),
            "originalVerification": f["verificationStatus"], "confidence": f["confidence"],
            "recommendedOwner": f["recommendedOwner"], "roadmapStep": ROADMAP.get(f["id"]),
            "duplicateOf": None, "relatedIds": [],
            "sourceRef": f"{S['DIFF']['branch']}@{S['DIFF']['sha']}:{droot}/NEW_FINDINGS.json",
        })
    entries += baa_entries()
    entries += rdi_entries()
    entries += andperf_entries()
    link_overlaps(entries)
    return entries


# ---- PR #12 backend architecture audit (F-01..F-37). Statuses are mapped by hand; see BAA_MAP.
# basis: AUDIT_RECONCILED (inherits a reconciled FINDING), STATIC_CHECK (file presence checked
# on the ref), SOURCE_CLAIM (PR/commit/doc statement only, not independently verified).
BAA_MAP = {
    "F-01": ("RESOLVED", "STATIC_CHECK", "RESOLVED", "STATIC_CHECK", "main: demoPerf variant in android/app/build.gradle.kts (ANDPERF P0-01)", []),
    "F-02": ("CLAIMED RESOLVED", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "main: ANDPERF P1-01 'Done'", ["ANDPERF:P1-01"]),
    "F-03": ("CLAIMED RESOLVED", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "main: ANDPERF P0-07 'Done'", ["ANDPERF:P0-07"]),
    "F-04": ("PARTIALLY RESOLVED", "AUDIT_RECONCILED", "PARTIALLY RESOLVED", "AUDIT_RECONCILED", "main (see FINDING-522)", ["FINDING-522", "ANDPERF:P1-03"]),
    "F-05": ("STILL VALID", "AUDIT_RECONCILED", "REQUIRES COMBINED IMPLEMENTATION", "AUDIT_RECONCILED", "PR #14 adds primary_photo; Android must consume it (FINDING-2500, 7005)", ["FINDING-2500", "FINDING-523", "FINDING-7005"]),
    "F-06": ("UNKNOWN", "SOURCE_CLAIM", "UNKNOWN", "SOURCE_CLAIM", "ANDPERF P1-05/P1-08 report Quiet Nearby request and GPS changes; not re-checked", ["ANDPERF:P1-05", "ANDPERF:P1-08"]),
    "F-07": ("CLAIMED RESOLVED", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "main: ANDPERF P1-07 'Done'", ["ANDPERF:P1-07"]),
    "F-08": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED PARTIALLY RESOLVED", "SOURCE_CLAIM", "PR #14 CPU commits (96eb626, c9e876b, b2640e3)", []),
    "F-09": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "PR #13 3d0da1c", []),
    "F-10": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "PR #13 3d0da1c", []),
    "F-11": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "PR #14 0f1ece1", []),
    "F-12": ("STILL VALID", "SOURCE_CLAIM", "UNKNOWN", "SOURCE_CLAIM", None, []),
    "F-13": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED PARTIALLY RESOLVED", "SOURCE_CLAIM", "PR #13 3d0da1c bounds the pool", []),
    "F-14": ("STILL VALID", "SOURCE_CLAIM", "UNKNOWN", "SOURCE_CLAIM", None, []),
    "F-15": ("STILL VALID", "AUDIT_RECONCILED", "RESOLVED", "AUDIT_RECONCILED", "PR #15 9cc43b3 gzip (decoded in differential investigation C)", []),
    "F-16": ("STILL VALID", "AUDIT_RECONCILED", "RESOLVED", "AUDIT_RECONCILED", "PR #15 9cc43b3 ETag/304 on detail and boundary (contract 0.14.0)", []),
    "F-17": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED PARTIALLY RESOLVED", "SOURCE_CLAIM", "PR #14 4c09537; PR #15 635fc69, 37ddb67", []),
    "F-18": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED PARTIALLY RESOLVED", "SOURCE_CLAIM", "PR #14 96eb626", []),
    "F-19": ("INFORMATIONAL", "SOURCE_CLAIM", "INFORMATIONAL", "SOURCE_CLAIM", None, []),
    "F-20": ("STILL VALID", "SOURCE_CLAIM", "STILL VALID", "SOURCE_CLAIM", None, ["FINDING-1513"]),
    "F-21": ("STILL VALID", "SOURCE_CLAIM", "UNKNOWN", "SOURCE_CLAIM", "PR #14 0c2a3f0 changes reservations; effect on the lock not checked", []),
    "F-22": ("STILL VALID", "SOURCE_CLAIM", "STILL VALID", "SOURCE_CLAIM", "PRODUCTION_READINESS_2026-12-30.md (#15) lists backups as missing before launch", ["FINDING-1018"]),
    "F-23": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "PR #14 96eb626 process-local snapshot", []),
    "F-24": ("INFORMATIONAL", "SOURCE_CLAIM", "INFORMATIONAL", "SOURCE_CLAIM", None, []),
    "F-25": ("INFORMATIONAL", "SOURCE_CLAIM", "INFORMATIONAL", "SOURCE_CLAIM", None, []),
    "F-26": ("INFORMATIONAL", "SOURCE_CLAIM", "INFORMATIONAL", "SOURCE_CLAIM", None, []),
    "F-27": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "PR #13 cd9341c; PR #14 af83e2c, 0c2a3f0", ["RDI:COST-07"]),
    "F-28": (None, None, None, None, None, []),  # duplicate of FINDING-1011
    "F-29": (None, None, None, None, None, []),  # duplicate of FINDING-1010
    "F-30": ("STILL VALID", "SOURCE_CLAIM", "STILL VALID", "SOURCE_CLAIM", "PRODUCTION_READINESS (#15): proxy rate limits for anonymous reads missing", []),
    "F-31": ("STILL VALID", "SOURCE_CLAIM", "CLAIMED RESOLVED", "SOURCE_CLAIM", "PRODUCTION_READINESS (#15): body limits ready in code (DEF-10)", []),
    "F-32": ("STILL VALID", "SOURCE_CLAIM", "UNKNOWN", "SOURCE_CLAIM", None, []),
    "F-33": ("STILL VALID", "SOURCE_CLAIM", "STILL VALID", "SOURCE_CLAIM", "design limit", []),
    "F-34": ("DEFERRED", "SOURCE_CLAIM", "DEFERRED", "SOURCE_CLAIM", "future scope (visit intention), not a launch defect", []),
    "F-35": ("DEFERRED", "SOURCE_CLAIM", "DEFERRED", "SOURCE_CLAIM", "future scope (demand redistribution), not a launch defect", []),
    "F-36": (None, None, None, None, None, []),  # duplicate of FINDING-1002
    "F-37": ("INFORMATIONAL", "SOURCE_CLAIM", "INFORMATIONAL", "SOURCE_CLAIM", None, []),
}
BAA_DUP = {"F-28": "FINDING-1011", "F-29": "FINDING-1010", "F-36": "FINDING-1002"}


def baa_entries():
    s = SOURCES["BAA"]
    text = show(s["sha"], s["root"])
    out = []
    for m in re.finditer(r"^\*\*(F-\d{2})\. (.+?)\*\*\s*(.*)$", text, re.M):
        fid, title, sev = m.group(1), m.group(2).rstrip("."), first_sentence(m.group(3), 80)
        a, ab, b, bb, where, rel = BAA_MAP[fid]
        e = {"registerId": "BAA:" + fid, "sourceId": fid, "source": "BAA", "title": title,
             "severity": {"original": sev}, "layer": ["backend"] if int(fid[2:]) >= 8 else ["android"],
             "launchBlocker": {"A": False, "B": False, "conditional": False},
             "duplicateOf": BAA_DUP.get(fid), "relatedIds": rel,
             "sourceRef": f"{s['branch']}@{s['sha']}:{s['root']}"}
        if fid in BAA_DUP:
            e["statusA"] = e["statusB"] = status("DUPLICATE", "SOURCE_CLAIM", note="Inherits " + BAA_DUP[fid])
        else:
            e["statusA"] = status(a, ab, where if a not in ("STILL VALID",) else None)
            e["statusB"] = status(b, bb, where)
        out.append(e)
    return out


# ---- PR #18 regional destination intelligence audit.
RDI_DUP = {  # the regional audit itself states these are the same defect (MASTER_AUDIT_REPORT §4, J-10, J-11)
    "QA-02": "FINDING-1004", "CI-05": "FINDING-1004", "QA-04": "FINDING-3500", "QA-05": "FINDING-3501",
    "QA-11": "FINDING-4000", "UX-01": "FINDING-510", "CAT-08": "FINDING-1006", "BT-008": "FINDING-1010",
    "COST-07": "FINDING-1010", "BT-010": "FINDING-524",
}
RDI_REL = {
    "CAT-01": ["FINDING-3000", "FINDING-1518"], "LOC-012": ["FINDING-7004"], "BT-008": ["FINDING-1011"], "CAT-04": ["FINDING-1026"], "CAT-06": ["FINDING-1507", "FINDING-3000"],
    "CAT-07": ["FINDING-3501"], "BT-003": ["FINDING-3501"], "LOC-008": ["FINDING-3501"],
    "LOC-005": ["FINDING-4501"], "UX-02": ["FINDING-3001"], "UX-10": ["FINDING-3000"], "CI-06": ["RDI:QA-03"],
    "QA-03": ["RDI:CI-06"], "CI-07": ["FINDING-514"], "BT-001": ["FINDING-1002"], "COST-03": ["FINDING-1002", "FINDING-4001"],
    "QA-01": ["FINDING-1002"], "UX-08": ["FINDING-3002"], "BT-002": ["RDI:CI-09"], "CI-09": ["RDI:BT-002"],
}
RDI_B = {  # Baseline B statements made by the regional audit itself
    "QA-11": ("PARTIALLY RESOLVED", "perf-batch3 adds an 18 s deadline; calls stay sequential"),
    "BT-008": ("RESOLVED", "protections exist on #11, #13, #14"), "COST-07": ("RESOLVED", "fixed on #11 (DEF-02, DEF-03)"),
    "LOC-012": ("CLAIMED RESOLVED", "backend guard exists on #11; Android must then send consent_generation (FINDING-7004)"),
}
RDI_TABLES = [
    ("05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md", "CI"), ("05-crowd-intelligence/DATA_FRESHNESS_MODEL.md", "CI"),
    ("08-costs/BESTTIME_COST_MODEL.md", "COST"), ("08-costs/BUDGET_PROTECTION_AUDIT.md", "COST"),
    ("06-recommendations/QUIET_ALTERNATIVE_AUDIT.md", "QA"), ("10-experience/FIRST_USER_EXPERIENCE_AUDIT.md", "UX"),
]


def rdi_entries():
    s = SOURCES["RDI"]
    root, sha = s["root"], s["sha"]
    rows = OrderedDict()
    cat = js(sha, root + "/01-catalogue/CATALOGUE_FINDINGS.json")
    for f in cat["findings"]:
        rows[f["id"]] = (f["title"], f["severity"], f.get("evidenceClass") or f.get("class") or "see source", "01-catalogue/CATALOGUE_FINDINGS.json", None)
    bt = js(sha, root + "/03-besttime/BESTTIME_FINDINGS.json")
    for f in bt["findings"]:
        rows[f["id"]] = (f["title"], f["severity"], f.get("evidenceClass") or f.get("class") or "see source", "03-besttime/BESTTIME_FINDINGS.json", None)
    loc = js(sha, root + "/04-location/LOCATION_FINDINGS.json")
    for f in loc["findings"]:
        rows[f["id"]] = (f["title"], f["severity"], f["evidenceClass"], "04-location/LOCATION_FINDINGS.json", f.get("productDecision"))
    for path, prefix in RDI_TABLES:
        for line in show(sha, f"{root}/{path}").splitlines():
            m = re.match(rf"^\| ({prefix}-\d+) \| (.+)\|\s*$", line)
            if not m or m.group(1) in rows:
                continue
            cells = [c.strip() for c in m.group(2).split("|")]
            rows[m.group(1)] = (first_sentence(cells[0]), None, cells[-1], path, None)
    verdicts = {}
    for j in js(sha, root + "/11-review/DISPUTED_FINDINGS.json")["findings"]:
        if j.get("sourceFindingId"):
            for sid in re.findall(r"[A-Z]{2,4}-\d+", str(j["sourceFindingId"])):
                verdicts.setdefault(sid, []).append(f"{j['id']} {j['verdict']}")
    out = []
    for rid, (title, sev, cls, path, pd) in rows.items():
        cls = ", ".join(cls) if isinstance(cls, list) else str(cls)
        dup = RDI_DUP.get(rid)
        e = {"registerId": "RDI:" + rid, "sourceId": rid, "source": "RDI", "title": title,
             "severity": {"original": sev or "not assigned by source"}, "layer": [rid.split("-")[0].lower()],
             "originalVerification": cls, "reviewVerdicts": verdicts.get(rid, []),
             "productDecisionRequired": bool(pd),
             "launchBlocker": {"A": False, "B": False, "conditional": False},
             "duplicateOf": dup, "relatedIds": RDI_REL.get(rid, []),
             "sourceRef": f"{s['branch']}@{sha}:{root}/{path}"}
        if dup:
            e["statusA"] = status("DUPLICATE", "SOURCE_CLAIM", note="Same defect as " + dup + " per the regional audit")
            e["statusB"] = status("DUPLICATE", "SOURCE_CLAIM", note=(RDI_B.get(rid) or (None, None))[1])
        elif str(sev).lower() == "info":
            e["statusA"] = status("INFORMATIONAL", "SOURCE_AUDIT:" + cls[:60])
            e["statusB"] = status("INFORMATIONAL", "SOURCE_AUDIT:" + cls[:60])
        else:
            e["statusA"] = status("OPEN", "SOURCE_AUDIT:" + cls[:60])
        if not dup and str(sev).lower() != "info":
            b = RDI_B.get(rid)
            e["statusB"] = status(b[0], "SOURCE_CLAIM", note=b[1]) if b else status("NOT ASSESSED", "none",
                                  note="The regional audit assessed main (63bcb0e) only")
        out.append(e)
    return out


STATIC_ANDPERF = {
    "P0-01": "demoPerf build type present in android/app/build.gradle.kts on 63bcb0e",
    "minSdk 26 to 33": "RovaSdk.MIN = 33 in android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt on 63bcb0e",
}


# ---- Android performance roadmap (snapshot branch; code carried into main per owner report).
def andperf_entries():
    s = SOURCES["ANDPERF"]
    text = show(s["sha"], s["root"])
    sec = text.split("## 1. Roadmap items", 1)[1].split("## 2.", 1)[0]
    out = []
    for line in sec.splitlines():
        m = re.match(r"^\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*(.+?)\s*\|$", line)
        if not m or m.group(1).strip() in ("Item", "---"):
            continue
        item, subject, st = m.group(1).strip(), m.group(2).strip(), re.sub(r"\*\*", "", m.group(3).strip())
        if st.startswith("Done"):
            cls = "CLAIMED RESOLVED"
        elif st.startswith("Blocked"):
            cls = "BLOCKED"
        elif st.startswith("Deferred"):
            cls = "DEFERRED"
        else:
            cls = "OPEN"
        is_ids = re.fullmatch(r"[A-Z]+\d*-\d+[a-z]?(\s*(,|to)\s*[A-Z]+\d*-\d+[a-z]?|,\s*P3)*", item) is not None
        grouped = " to " in item or not is_ids
        for one in [item] if grouped else [i.strip() for i in item.split(",")]:
            rid = "ANDPERF:" + re.sub(r"[\s,]+", "_", one)
            basis = ("SOURCE_CLAIM: IMPLEMENTATION_STATUS.md 'Done'; owner reports all six batches are in 63bcb0e"
                     if cls == "CLAIMED RESOLVED" else "SOURCE_CLAIM: IMPLEMENTATION_STATUS.md")
            if one in STATIC_ANDPERF:
                cls, basis = "RESOLVED", "STATIC_CHECK: " + STATIC_ANDPERF[one]
            title = subject or ("Not done: " + item if cls == "OPEN" and not subject else item)
            if not is_ids:
                title = item + (" (" + subject.strip("`") + ")" if subject else "")
            st_obj = status(cls, basis, note=first_sentence(st, 160))
            out.append({"registerId": rid, "sourceId": one, "source": "ANDPERF",
                        "title": title, "severity": {"original": "roadmap item"}, "layer": ["android"],
                        "statusA": st_obj, "statusB": dict(st_obj),
                        "launchBlocker": {"A": False, "B": False, "conditional": False},
                        "duplicateOf": None, "relatedIds": [],
                        "sourceRef": f"{s['branch']}@{s['sha']}:{s['root']}"})
    return out


def link_overlaps(entries):
    by = {e["registerId"]: e for e in entries}
    for e in entries:
        for target in [e.get("duplicateOf")] + e.get("relatedIds", []):
            if target and target in by:
                t = by[target]
                if e["registerId"] not in t["relatedIds"]:
                    t["relatedIds"].append(e["registerId"])


def counts(entries):
    canon = [e for e in entries if not e.get("duplicateOf")]
    c = OrderedDict()
    c["entries"] = len(entries)
    c["canonical"] = len(canon)
    c["duplicatesLinked"] = len(entries) - len(canon)
    c["bySource"] = dict(Counter(e["source"] for e in entries))
    c["canonicalBySource"] = dict(Counter(e["source"] for e in canon))
    for base in ("A", "B"):
        c["status" + base] = dict(Counter(e["status" + base]["classification"] for e in canon))
        c["state" + base] = dict(Counter(e["status" + base]["state"] for e in canon))
        c["launchBlockers" + base] = sorted(e["registerId"] for e in canon if e["launchBlocker"][base])
    c["conditionalBlockers"] = sorted(e["registerId"] for e in canon if e["launchBlocker"]["conditional"])
    ia = [e for e in canon if e["source"] in ("FSIA", "DIFF")]
    for base in ("A", "B"):
        open_ = [e for e in ia if e["status" + base]["classification"] not in ("ALREADY RESOLVED", "NOT APPLICABLE")]
        c["integrationAuditOpen" + base] = dict(Counter(e["severity"]["current" + base] for e in open_))
    c["evidenceBasis"] = dict(Counter(e["statusB"]["evidence"].split(":")[0].split(" ")[0] for e in canon))
    c["hiddenGemsTagged"] = sorted(e["registerId"] for e in entries if e.get("hiddenGems"))
    return c


def md_cell(x):
    return str(x if x is not None else "").replace("|", "\\|").replace("\n", " ")


def render_md(doc):
    c, E = doc["counts"], doc["entries"]
    canon = [e for e in E if not e.get("duplicateOf")]
    L = ["# ROVA finding register", "",
         "Generated from the audit branches by `docs/engineering/tools/build_finding_register.py`; do not edit by hand.",
         "Machine-readable form: `FINDING_REGISTER.json`. Source locations: `AUDIT_INDEX.md`. Work order: `IMPLEMENTATION_TRACKER.md`.", "",
         "## Baselines", "",
         "- **A (current):** " + doc["baselines"]["A"],
         "- **B (intended):** " + doc["baselines"]["B"], "",
         "## Evidence key", "", "| Basis | Meaning |", "|---|---|"]
    L += [f"| `{k}` | {v} |" for k, v in doc["evidenceKey"].items()]
    L += ["", "A status with basis `SOURCE_CLAIM` is not verified. Only `AUDIT_*` and `STATIC_CHECK` rest on checked evidence.", "",
          "## Counts", "",
          f"{c['entries']} entries: {c['canonical']} canonical and {c['duplicatesLinked']} linked duplicates (kept, not deleted).", "",
          "| Source | Entries | Canonical |", "|---|---|---|"]
    for k, v in c["bySource"].items():
        L.append(f"| {k}: {SOURCES[k]['name']} | {v} | {c['canonicalBySource'].get(k, 0)} |")
    states = sorted({st for b in "AB" for st in c["state" + b]})
    L += ["", "Canonical entries by normalized state:", "", "| State | A (current) | B (intended) |", "|---|---|---|"]
    L += [f"| {st} | {c['stateA'].get(st, 0)} | {c['stateB'].get(st, 0)} |" for st in states]
    L += ["", "Open integration-audit findings (PR #16 baseline plus PR #17 new findings), by current severity:", "",
          "| Severity | A | B |", "|---|---|---|"]
    for sev in ("P0", "P1", "P2", "P3"):
        L.append(f"| {sev} | {c['integrationAuditOpenA'].get(sev, 0)} | {c['integrationAuditOpenB'].get(sev, 0)} |")
    L += ["", f"## Launch blockers", "",
          f"A: {len(c['launchBlockersA'])}. B: {len(c['launchBlockersB'])}. Conditional on a product decision (both): {', '.join(c['conditionalBlockers'])}.", "",
          "| Finding | Title | Sev (B) | A | B | Step | Owner |", "|---|---|---|---|---|---|---|"]
    by = {e["registerId"]: e for e in E}
    for rid in sorted(set(c["launchBlockersA"]) | set(c["launchBlockersB"]), key=lambda x: int(x.split("-")[1])):
        e = by[rid]
        L.append(f"| {rid} | {md_cell(e['title'])} | {e['severity'].get('currentB') if e['launchBlocker']['B'] else e['severity']['original'] + ' (resolved on B)'} | {'BLOCKING' if e['launchBlocker']['A'] else 'resolved'} | "
                 f"{'BLOCKING' if e['launchBlocker']['B'] else 'resolved'} | {e.get('roadmapStep') or ''} | {e.get('recommendedOwner') or ''} |")
    for src in SOURCES:
        rows = [e for e in E if e["source"] == src]
        s = SOURCES[src]
        L += ["", f"## {src}: {s['name']}" + (f" (PR #{s['pr']})" if s["pr"] else ""), "",
              f"`{s['branch']}` @ `{s['sha']}`, path `{s['root']}`. Audited: {s['audited']}.", "",
              "| ID | Title | Severity | A | B | Evidence (B) | Step | Duplicate of / related |", "|---|---|---|---|---|---|---|---|"]
        for e in rows:
            rel = ("= " + e["duplicateOf"]) if e.get("duplicateOf") else ", ".join(e["relatedIds"][:4])
            sev = e["severity"].get("currentB") or e["severity"].get("original")
            L.append(f"| {e['registerId']} | {md_cell(e['title'])} | {md_cell(sev)} | {e['statusA']['classification']} | "
                     f"{e['statusB']['classification']} | {md_cell(e['statusB']['evidence'].split(':')[0])} | {e.get('roadmapStep') or ''} | {md_cell(rel)} |")
    with open("docs/engineering/FINDING_REGISTER.md", "w") as fh:
        fh.write("\n".join(L) + "\n")


def main():
    entries = build()
    ids = [e["registerId"] for e in entries]
    dup = [i for i, n in Counter(ids).items() if n > 1]
    if dup:
        sys.exit(f"duplicate registerIds: {dup}")
    known = set(ids)
    dangling = sorted({t for e in entries for t in [e.get("duplicateOf")] + e["relatedIds"] if t and t not in known})
    if dangling:
        sys.exit(f"dangling references: {dangling}")
    doc = OrderedDict([
        ("schemaVersion", 1),
        ("generatedBy", "docs/engineering/tools/build_finding_register.py"),
        ("baselines", {"A": "current: main @ 63bcb0e, Android and backend at contract 0.11.0",
                       "B": "intended: main Android @ 63bcb0e + backend/perf-batch3 @ 68cbe70 (PR #11 -> #13 -> #14 -> #15), contract 0.14.0"}),
        ("sources", SOURCES),
        ("evidenceKey", {
            "AUDIT_RECONCILED": "classified by the differential audit (PR #17) after independent review; suffix is its evidence basis",
            "AUDIT_REVIEWED": "new finding recorded and independently reviewed in PR #17",
            "AUDIT_REVIEW": "merged as a duplicate by the PR #16 independent review",
            "STATIC_CHECK": "checked by file inspection on the named ref while building this register",
            "SOURCE_AUDIT": "status as reported by the named source audit; not re-checked here",
            "SOURCE_CLAIM": "stated in a source document, PR report or commit message; NOT independently verified",
            "none": "no evidence for this baseline"}),
        ("counts", counts(entries)),
        ("entries", entries),
    ])
    with open("docs/engineering/FINDING_REGISTER.json", "w") as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    render_md(doc)
    print(json.dumps(doc["counts"], indent=1))


if __name__ == "__main__":
    main()
