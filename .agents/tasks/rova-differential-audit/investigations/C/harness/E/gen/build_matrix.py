"""Investigation C: builds investigations/C/api_compatibility_matrix.json from this investigation's own runs.

Per endpoint (the 78 Android operations), per DTO (component schema) and per field: contract 0.11.0 definition,
backend serializer on main (generated schema == contract, runtime observation in captures), Android DTO on main
(compiled descriptor), decode result with its evidence file, and the status at 0.12.0 (#11/#13), 0.13.0 (#14) and
0.14.0 (#15). Baseline (21b66d1) statuses and mismatch ids are copied for reference only; every current status below
is recomputed from E/recount, E/kotlin_out/decode_results_*.json, E/*/request_replay.json, E/*/pages_and_contract.json,
E/*/drift_probes.json and E/kotlin_out/wire_replay_*.json.
"""

from __future__ import annotations

import collections
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import recount as rc  # noqa: E402

C = rc.C
E = C / "E"
LABELS = rc.LABELS
VERSION = {"main": "0.11.0", "pr11": "0.12.0", "pr13": "0.12.0", "pr14": "0.13.0", "pr15": "0.14.0"}
REFS = {
    "main": "63bcb0e525d6ff1c9c148ea19a058875fc01ead7 (origin/main; backend byte-identical to 21b66d1)",
    "pr11": "01591766666ec505863aa6c17e4ec2107327f310 (PR #11 fix/sprint4-5-validation-defects)",
    "pr13": "2d9e6a3be0fac2ec48547545c4093f94f31e2847 (PR #13 backend/p0-connection-lifecycle)",
    "pr14": "a3d73203371a510a58e9de069fb4e3c9dd10beea (PR #14 backend/perf-batch2)",
    "pr15": "68cbe7066c9447a27caf8f0f661b6d67c69d3500 (PR #15 backend/perf-batch3; Baseline B backend)",
}

# Baseline mismatch records, revalidated by this investigation (finding_evidence.json holds the evidence).
# open_on: the backend refs on which the mismatch still holds with the 63bcb0e Android client.
MISMATCH = {
    "CONTRACT-2700": {"title": "QuietAlternative has no credited photo the 63bcb0e app can use",
                      "open_on": LABELS, "note": "0.13.0 adds QuietAlternative.primary_photo; the 63bcb0e DTO has no such field, so it is ignored"},
    "CONTRACT-2701": {"title": "Setup crowd-contribution grant sends 'pending-b13' (422 disclosure_version_outdated)", "open_on": LABELS},
    "CONTRACT-2702": {"title": "Absolute URLs depend on unvalidated ROVA_API_BASE_URL (default http://localhost:8000)", "open_on": LABELS},
    "CONTRACT-2703": {"title": "Cursor page 2 returns 500 (wishlist, my footprints, notifications; referrals static)",
                      "open_on": ["main"], "note": "fixed by PR #11 cursor_time/cursor_uuid (runtime 200 on #11-#15)"},
    "CONTRACT-2704": {"title": "Consent policy_version 'pending-b13' accepted by the server", "open_on": LABELS},
    "CONTRACT-2705": {"title": "Crowd invariants not stated in the contract", "open_on": LABELS},
    "CONTRACT-2706": {"title": "Android error mapping drops codes (invalid_referral_code -> NotFound)", "open_on": LABELS},
    "CONTRACT-2707": {"title": "HTTPValidationError declared for 422 on six operations", "open_on": LABELS},
    "CONTRACT-2708": {"title": "Android contract documents quote pin 0.7.0", "open_on": LABELS},
    "CONTRACT-2709": {"title": "No runtime contract-version check", "open_on": LABELS},
    "CONTRACT-2710": {"title": "Optional-sign-in operations documented as bearer-required",
                      "open_on": ["main"], "note": "PR #11 eade6e5 declares the anonymous alternative on 10 operations"},
    # New in this investigation (drift against the PR stack).
    "CONTRACT-C-01": {"title": "consent_generation (0.12.0): events the 63bcb0e app sends after a withdrawal and re-grant are answered 'stale'",
                      "open_on": ["pr11", "pr13", "pr14", "pr15"], "new": True, "candidate": "NEW-C-001"},
    "CONTRACT-C-02": {"title": "Merged contract 0.13.0/0.14.0 versus Android pin 0.12.0 and the conformance test (QuietAlternative.primary_photo missing from DTO)",
                      "open_on": ["pr14", "pr15"], "new": True, "candidate": "NEW-C-002"},
}
NEW_MISMATCH_FIELDS = {
    "CONTRACT-C-01": ["LocationAuthorization.consent_generation", "PresenceEventIn.consent_generation",
                      "PresenceEventResult.consent_generation"],
    "CONTRACT-C-02": ["QuietAlternative.primary_photo"],
}
NEW_MISMATCH_OPS = {
    "CONTRACT-C-01": ["POST /api/v1/crowds/presence", "GET /api/v1/me/location-authorization",
                      "PUT /api/v1/me/location-authorization"],
    "CONTRACT-C-02": ["GET /api/v1/quiet-nearby"],
}


def load(p):
    return json.loads(Path(p).read_text())


def observe(caps, oapi):
    schemas = oapi["components"]["schemas"]
    obs = collections.defaultdict(lambda: {"seen": 0, "nonNull": 0, "null": 0})

    def walk(value, s, depth=0):
        if depth > 12:
            return
        s, _ = rc.resolve(s)
        if "$ref" in s:
            name = s["$ref"].rsplit("/", 1)[-1]
            sch = schemas.get(name, {})
            if isinstance(value, dict):
                for k, v in value.items():
                    o = obs[(name, k)]
                    o["seen"] += 1
                    o["null" if v is None else "nonNull"] += 1
                    ps = sch.get("properties", {}).get(k)
                    if ps is not None and v is not None:
                        walk(v, ps, depth + 1)
            return
        if s.get("type") == "array" and isinstance(value, list):
            for v in value:
                walk(v, s.get("items", {}), depth + 1)

    for cap in caps["captures"]:
        if not (200 <= cap["status"] < 300) or not isinstance(cap["response"], (dict, list)):
            continue
        m, p = cap["op"].split(" ", 1)
        op = oapi["paths"].get(p, {}).get(m.lower())
        if not op:
            continue
        for code, r in op.get("responses", {}).items():
            if code.startswith("2"):
                sch = r.get("content", {}).get("application/json", {}).get("schema")
                if sch:
                    walk(cap["response"], sch)
                break
    return obs


def main():
    desc = load(E / "kotlin_out/android_descriptors.json")
    base = load(rc.BASE_MATRIX)
    base_ep = {f"{e['method']} {e['path']}": e for e in base["endpoints"]}
    base_f = {f["fieldKey"]: f for f in base["fields"]}
    oapi = {L: load(E / L / "openapi_generated.json") for L in LABELS}
    caps = {L: load(E / L / "backend_captures.json") for L in LABELS}
    decode = {L: load(E / f"kotlin_out/decode_results_{L}.json") for L in LABELS}
    replay = {L: load(E / L / "request_replay.json")["results"] for L in LABELS}
    pages = {L: {p["operation"]: p for p in load(E / L / "pages_and_contract.json")["pages"]} for L in LABELS}
    contract_eq = {L: load(E / L / "pages_and_contract.json")["contract"] for L in LABELS}
    wire = {L: load(E / f"kotlin_out/wire_replay_{L}.json") for L in ("main", "pr15")}
    chain = load(E / "recount/contract_chain_diff.json")
    recs = {L: {r["fieldKey"]: r for r in load(E / f"recount/field_records_{L}.json")} for L in LABELS}
    obs = {L: observe(caps[L], oapi[L]) for L in ("main", "pr15")}

    def open_ids(ids, label):
        return sorted(i for i in ids if label in MISMATCH.get(i, {"open_on": LABELS})["open_on"])

    # ------------------------------------------------------------------ endpoints
    op_changes = collections.defaultdict(dict)
    for key, d in chain.items():
        if key.startswith("0.11.0(main)->0.14.0"):
            continue
        for ch in d["operationChanges"]:
            op_changes[ch["operation"]][key] = {k: v for k, v in ch.items() if k not in ("operation", "requestBody")}
    endpoints = []
    for o in sorted(desc["operations"], key=lambda x: (x["path"], x["method"])):
        key = f"{o['method']} {o['path']}"
        spec = oapi["main"]["paths"].get(o["path"], {}).get(o["method"].lower(), {})
        b = base_ep.get(key, {})
        rec = {
            "operation": key, "androidOperation": o["operation"], "service": o["service"],
            "baselineContractId": b.get("contractId"),
            "contract_0_11_0": {
                "operationId": spec.get("operationId"), "security": spec.get("security"),
                "parameters": [{"in": p["in"], "name": p["name"], "required": p.get("required", False)} for p in spec.get("parameters", [])],
                "requestBody": list(spec.get("requestBody", {}).get("content", {}).keys()),
                "responseCodes": sorted(spec.get("responses", {})),
            },
            "backendSerializerMain": {"generatedSchemaEqualsContract": contract_eq["main"]["differences"] == [],
                                      "capturedResponses": sum(1 for c in caps["main"]["captures"] if c["op"] == key),
                                      "capturedStatuses": dict(collections.Counter(str(c["status"]) for c in caps["main"]["captures"] if c["op"] == key)),
                                      "evidence": "E/main/backend_captures.json; E/main/pages_and_contract.json"},
            "androidMain": {"params": [{"in": p["in"], "name": p["name"], "kotlinType": p["kotlinType"]} for p in o["params"]],
                            "bodyType": o["bodyType"], "responseType": o["responseType"],
                            "evidence": "E/kotlin_out/android_descriptors.json (compiled 63bcb0e :core:network)"},
            "decode": {}, "replay": {}, "pagination": {}, "wireGzipReplay": {}, "contractChanges": op_changes.get(key, {}),
            "baseline21b66d1": {"status": b.get("status"), "mismatchIds": b.get("mismatchIds", []), "findingIds": b.get("findingIds", [])},
        }
        for L in LABELS:
            d = [x for x in decode[L] if x["op"] == key]
            rec["decode"][L] = {"outcomes": dict(collections.Counter(x["outcome"] for x in d)),
                                "failures": [x.get("detail", "") for x in d if x["outcome"] in ("DECODE_FAILED", "MAPPING_FAILED", "MAPPER_REFUSED")],
                                "evidence": f"E/kotlin_out/decode_results_{L}.json"}
            r = [x for x in replay[L] if x["operation"] == o["operation"]]
            rec["replay"][L] = [{"note": x["note"], "status": x["status"], "classification": x["classification"], "code": x["code"]} for x in r]
            if o["operation"] in pages[L]:
                p = pages[L][o["operation"]]
                rec["pagination"][L] = {"page1": p["page1Status"], "page2": p.get("page2Status"), "page2Code": p.get("page2Code")}
        for L in ("main", "pr15"):
            w = [x for x in wire[L] if x["op"] == key]
            if w:
                rec["wireGzipReplay"][L] = [{k: x.get(k) for k in ("note", "status", "requestAcceptEncoding", "wireContentEncoding",
                                                                   "wireEtag", "wireCacheControl", "contentEncodingSeenByApp",
                                                                   "wireBytes", "bodyCharsSeenByApp", "outcome", "rovaError")} for x in w]
        mids = list(b.get("mismatchIds", []))
        for mid, opsl in NEW_MISMATCH_OPS.items():
            if key in opsl:
                mids.append(mid)
        status = {}
        for L in LABELS:
            dec_ok = not rec["decode"][L]["failures"]
            schema_rejected = any(x["classification"] == "REQUEST_SCHEMA_REJECTED" and not x["note"].startswith("C:") for x in replay[L] if x["operation"] == o["operation"])
            page2_500 = rec["pagination"].get(L, {}).get("page2") == 500 or (key == "GET /api/v1/creators/referrals" and L == "main")
            oi = open_ids(mids, L)
            if not dec_ok or schema_rejected:
                s = "INCOMPATIBLE"
            elif page2_500:
                s = "COMPATIBLE_PAGE_1_ONLY"
            elif oi:
                s = "COMPATIBLE_WITH_SEMANTIC_ISSUES"
            else:
                s = "COMPATIBLE"
            status[L] = {"status": s, "openMismatchIds": oi}
        rec["statusByBackendRef"] = status
        rec["statusBaselineA"] = status["main"]["status"]
        rec["statusBaselineB"] = status["pr15"]["status"]
        if key == "GET /api/v1/creators/referrals":
            rec["notes"] = ("Page 2 not re-run here (the replay user is not a creator: 403 not_a_creator). Main: same code as "
                            "21b66d1 (creators/router.py:305-311 compares the raw cursor string); #11+: cursor_time() at "
                            "creators/router.py:316 (static).")
        endpoints.append(rec)

    # ------------------------------------------------------------------ fields
    fields = []
    all_keys = sorted(set().union(*[set(recs[L]) for L in LABELS]))
    for k in all_keys:
        m = recs["main"].get(k)
        anyr = m or next(recs[L][k] for L in LABELS if k in recs[L])
        bf = base_f.get(k)
        mids = list(bf["mismatchIds"]) if bf else []
        for mid, fl in NEW_MISMATCH_FIELDS.items():
            if k in fl:
                mids.append(mid)
        o_main = obs["main"].get((anyr["schema"], anyr["wireName"]))
        o_15 = obs["pr15"].get((anyr["schema"], anyr["wireName"]))
        rec = {
            "fieldKey": k, "schema": anyr["schema"], "wireName": anyr["wireName"], "direction": anyr["direction"],
            "usedBy": anyr["usedBy"],
            "contract_0_11_0": m["backend"] if m else None,
            "backendSerializerMain": ({"emission": "Pydantic response_model, every declared field emitted, null when unset (no exclude_none)",
                                       "observedInMainCaptures": dict(o_main) if o_main else {"seen": 0}} if m and m["backend"] else None),
            "androidDtoMain": anyr["android"],
            "structuralChecksMain": m["checks"] if m else None,
            "decodeResult": None,
            "baseline21b66d1": {"status": bf["status"], "mismatchIds": bf["mismatchIds"], "findingIds": bf["findingIds"]} if bf else None,
        }
        if "response" in anyr["direction"]:
            used = [u for u in anyr["usedBy"] if u.startswith(("GET", "POST", "PUT", "PATCH", "DELETE"))]
            dec = collections.Counter()
            for u in used:
                for x in decode["main"]:
                    if x["op"] == u:
                        dec[x["outcome"]] += 1
            rec["decodeResult"] = {"main": {"responsesOfUsingOperations": dict(dec),
                                            "fieldObservedNonNull": (o_main or {}).get("nonNull", 0),
                                            "evidence": "E/kotlin_out/decode_results_main.json + E/main/backend_captures.json"},
                                   "pr15": {"fieldObservedNonNull": (o_15 or {}).get("nonNull", 0),
                                            "evidence": "E/kotlin_out/decode_results_pr15.json + E/pr15/backend_captures.json"}}
        elif "request" in anyr["direction"]:
            rec["decodeResult"] = {"main": "request field: Android-encoded requests replayed (E/main/request_replay.json)"}
        for L, v in (("pr11", "0.12.0"), ("pr14", "0.13.0"), ("pr15", "0.14.0")):
            r = recs[L].get(k)
            oi = open_ids(mids, L)
            rec[f"status_{v.replace('.', '_')}"] = {
                "ref": L, "structural": r["structuralStatus"] if r else "NOT_IN_SCHEMA",
                "effectOn63bcb0eApp": r["driftEffect"] if r else "field absent from this contract",
                "openMismatchIds": oi,
                "status": ("STRUCTURAL_MISMATCH" if r and r["structuralStatus"] == "STRUCTURAL_MISMATCH" else
                           "SEMANTIC_MISMATCH" if oi else
                           "BACKEND_ONLY_FIELD (ignored by 63bcb0e)" if r and r["structuralStatus"] == "BACKEND_ONLY_FIELD" else
                           "COMPATIBLE" if r else "NOT_IN_SCHEMA"),
            }
        oi = open_ids(mids, "main")
        rec["statusMain_0_11_0"] = ("STRUCTURAL_MISMATCH" if m and m["structuralStatus"] == "STRUCTURAL_MISMATCH" else
                                    "SEMANTIC_MISMATCH" if m and oi else "COMPATIBLE" if m else "NOT_IN_SCHEMA")
        rec["openMismatchIdsMain"] = oi if m else []
        fields.append(rec)

    # ------------------------------------------------------------------ DTOs (schemas)
    dtos = []
    for name in sorted({f["schema"] for f in fields}):
        fs = [f for f in fields if f["schema"] == name]
        dtos.append({
            "schema": name, "androidSerialName": name if name in desc["classes"] else None,
            "direction": sorted({d for f in fs for d in f["direction"]}), "usedBy": sorted({u for f in fs for u in f["usedBy"]}),
            "fieldsMain": sum(1 for f in fs if f["contract_0_11_0"] is not None or f["androidDtoMain"] is not None and f["statusMain_0_11_0"] != "NOT_IN_SCHEMA"),
            "statusMain_0_11_0": dict(collections.Counter(f["statusMain_0_11_0"] for f in fs)),
            "status_0_12_0": dict(collections.Counter(f["status_0_12_0"]["status"] for f in fs)),
            "status_0_13_0": dict(collections.Counter(f["status_0_13_0"]["status"] for f in fs)),
            "status_0_14_0": dict(collections.Counter(f["status_0_14_0"]["status"] for f in fs)),
        })

    counts = load(E / "recount/counts.json")
    summary = {
        "fieldRecords": {L: counts["perRef"][L]["fieldRecords"] for L in LABELS},
        "schemas": {L: counts["perRef"][L]["schemas"] for L in LABELS},
        "structural": {L: counts["perRef"][L]["structuralStatus"] for L in LABELS},
        "baseline705VsMain": counts["baselineVsMain"],
        "androidDescriptorsIdenticalTo21b66d1": counts["androidDescriptorsIdenticalToBaseline"],
        "fieldStatusMain": dict(collections.Counter(f["statusMain_0_11_0"] for f in fields)),
        "fieldStatus_0_12_0": dict(collections.Counter(f["status_0_12_0"]["status"] for f in fields)),
        "fieldStatus_0_13_0": dict(collections.Counter(f["status_0_13_0"]["status"] for f in fields)),
        "fieldStatus_0_14_0": dict(collections.Counter(f["status_0_14_0"]["status"] for f in fields)),
        "endpointStatusBaselineA": dict(collections.Counter(e["statusBaselineA"] for e in endpoints)),
        "endpointStatusBaselineB": dict(collections.Counter(e["statusBaselineB"] for e in endpoints)),
        "endpointStatusByRef": {L: dict(collections.Counter(e["statusByBackendRef"][L]["status"] for e in endpoints)) for L in LABELS},
        "decode": {L: dict(collections.Counter(x["outcome"] for x in decode[L])) for L in LABELS},
        "replay": {L: dict(collections.Counter(x["classification"] for x in replay[L])) for L in LABELS},
        "generatedSchemaEqualsContract": {L: {"documented": contract_eq[L]["documentedVersion"], "generated": contract_eq[L]["generatedVersion"],
                                              "differences": len(contract_eq[L]["differences"])} for L in LABELS},
    }
    doc = {
        "investigation": "C (API contract 0.11.0 compatibility verification), ROVA_FULL_STACK_DIFFERENTIAL_AUDIT",
        "generatedAtUtc": datetime.now(UTC).isoformat(),
        "androidSource": "main 63bcb0e525d6ff1c9c148ea19a058875fc01ead7 (compiled :core:model, :core:common, :core:network on plain Kotlin/JVM; no Android SDK)",
        "backendRefs": REFS,
        "baselines": {"A": "Android main 63bcb0e + backend main (contract 0.11.0)",
                      "B": "Android main 63bcb0e + backend PR #15 68cbe70 (contract 0.14.0; stacks #11 -> #13 -> #14 -> #15)"},
        "method": [
            "Each backend ref was exported (git archive HEAD of a detached worktree .worktrees/diffaudit-c-<ref>) and run in-process (httpx ASGITransport) against a disposable PostgreSQL 16 + PostGIS 3.4 on 127.0.0.1:55443 with synthetic TEST fixtures; BestTime disabled with empty keys and a dead base URL; all proxies pointed at a closed port.",
            "Backend responses (144 per ref) were decoded by the compiled 63bcb0e Android DTOs with RovaJson and run through the production mappers; 88 Android-encoded requests (85 baseline cases + 3 production-mapper creator-application cases) were replayed against each backend ref.",
            "Field records were recomputed with the baseline algorithm (schemas reachable from the 78 operations' request bodies and 2xx JSON responses, plus ErrorResponse and FieldError, joined with the compiled descriptors by serial name).",
            "Baseline B wire check: the bytes and headers #15 sends (gzip, weak ETag, Cache-Control, 304) were served by MockWebServer to the production OkHttp stack (TestApi = RovaHttpClients) and decoded.",
        ],
        "statusVocabulary": {
            "endpoint": ["COMPATIBLE", "COMPATIBLE_WITH_SEMANTIC_ISSUES", "COMPATIBLE_PAGE_1_ONLY", "INCOMPATIBLE"],
            "field": ["COMPATIBLE", "SEMANTIC_MISMATCH", "BACKEND_ONLY_FIELD (ignored by 63bcb0e)", "STRUCTURAL_MISMATCH", "NOT_IN_SCHEMA"],
        },
        "mismatchRecords": MISMATCH,
        "summary": summary,
        "endpoints": endpoints,
        "dtos": dtos,
        "fields": fields,
    }
    (C / "api_compatibility_matrix.json").write_text(json.dumps(doc, indent=1, default=str))
    print(json.dumps(summary, indent=1)[:5000])


if __name__ == "__main__":
    main()
