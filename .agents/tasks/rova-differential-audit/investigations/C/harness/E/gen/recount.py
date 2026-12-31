"""Investigation C: recompute the field-level compatibility records and diff the contracts (audit artefact).

Re-implements the record algorithm of the baseline generator (harness/E/gen/gen_matrix.py, lines 263-371 of the
baseline copy): a field record is every property of every component schema reachable from the request bodies and
2xx JSON responses of the Android client's Retrofit operations, plus ErrorResponse and FieldError, joined by wire name
with the compiled Android descriptor of the same serial name (union of both sides). Structural checks: presence on both
sides, type, nullability, requiredness against Kotlin default, enum wire values.

Inputs (all produced by this investigation):
  E/kotlin_out/android_descriptors.json           compiled Android descriptors at 63bcb0e (DescriptorDumpTest)
  E/<label>/openapi_generated.json                app.openapi() of each backend ref (equal to its contracts/openapi.yaml)
  baseline 05-contracts/API_COMPATIBILITY_MATRIX.json and the baseline android_descriptors.json (21b66d1), read-only
Outputs: E/recount/*.json
"""

from __future__ import annotations

import collections
import json
from pathlib import Path

C = Path("/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/investigations/C")
BASE_WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
BASE_MATRIX = BASE_WT / "docs/audit/full-stack-integration/05-contracts/API_COMPATIBILITY_MATRIX.json"
BASE_DESC = BASE_WT / ".agents/tasks/rova-full-stack-audit/E/kotlin_out/android_descriptors.json"
BASE_OPENAPI = BASE_WT / ".agents/tasks/rova-full-stack-audit/B/openapi.json"
OUT = C / "E" / "recount"
LABELS = ["main", "pr11", "pr13", "pr14", "pr15"]
SHA = {"main": "63bcb0e", "pr11": "0159176", "pr13": "2d9e6a3", "pr14": "a3d7320", "pr15": "68cbe70"}


def load(p):
    return json.loads(Path(p).read_text())


def resolve(s):
    nullable = False
    if "anyOf" in s:
        opts = [o for o in s["anyOf"] if o.get("type") != "null"]
        nullable = len(opts) != len(s["anyOf"])
        s = opts[0] if len(opts) == 1 else {"anyOf": opts}
    return s, nullable


def type_of(s):
    if "$ref" in s:
        return "ref:" + s["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in s:
        return "union"
    t = s.get("type")
    if t == "array":
        return "array<" + type_of(resolve(s.get("items", {}))[0]) + ">"
    if t == "object" and "additionalProperties" in s:
        return "map"
    if t == "string" and s.get("format"):
        return f"string({s['format']})"
    if "const" in s:
        return {"str": "string", "bool": "boolean", "int": "integer", "float": "number"}[type(s["const"]).__name__] + "(const)"
    return t or "any"


def android_kind(t):
    sn, kind = t["serialName"], t["kind"]
    if sn.startswith("rova.enum."):
        return "enum:" + sn[len("rova.enum."):]
    if kind == "LIST":
        return "array<" + android_kind(t["items"]) + ">"
    if kind == "MAP":
        return "map"
    if kind == "CLASS":
        return "json-object" if sn.startswith("kotlinx.serialization.json") else "ref:" + sn
    if sn.startswith("kotlinx.serialization.json"):
        return "json-element"
    return kind.lower()


def compatible_type(b, a):
    b0 = b.split("(")[0]
    if b.endswith("(const)") and b0 == "string" and a.startswith("enum:"):
        return True
    if b.startswith("ref:"):
        return a == b
    if b.startswith("array<"):
        return a.startswith("array<") and compatible_type(b[6:-1], a[6:-1])
    if b0 == "string":
        return a in ("string",) or a.startswith("enum:")
    if b0 == "integer":
        return a in ("int", "long")
    if b0 == "number":
        return a in ("double", "float")
    if b0 == "boolean":
        return a == "boolean"
    if b0 in ("map", "object"):
        return a in ("map", "json-object")
    if b0 in ("union", "any"):
        return a in ("json-element", "json-object") or a.startswith("ref:")
    return False


CONSTRAINT_KEYS = ("minimum", "maximum", "minLength", "maxLength", "pattern", "maxItems", "minItems")


def prop_shape(ps, required):
    shape, nullable = resolve(ps)
    return {"type": type_of(shape), "nullable": nullable, "required": required,
            "default": ps.get("default", "(none)") if "default" in ps else "(none)",
            "enum": shape.get("enum"), "constraints": {k: shape[k] for k in CONSTRAINT_KEYS if k in shape}}


def build_records(oapi, desc):
    schemas = oapi["components"]["schemas"]

    def op_spec(method, path):
        return oapi["paths"].get(path, {}).get(method.lower())

    def success(op):
        for code, r in op.get("responses", {}).items():
            if code.startswith("2"):
                return code, r
        return None, None

    def collect_refs(s, acc, seen=None):
        seen = set() if seen is None else seen
        s, _ = resolve(s) if isinstance(s, dict) else (s, False)
        if not isinstance(s, dict):
            return
        if "$ref" in s:
            n = s["$ref"].rsplit("/", 1)[-1]
            if n in seen:
                return
            seen.add(n)
            acc.add(n)
            for ps in schemas.get(n, {}).get("properties", {}).values():
                collect_refs(ps, acc, seen)
            return
        for k in ("items", "additionalProperties"):
            if isinstance(s.get(k), dict):
                collect_refs(s[k], acc, seen)
        for o in s.get("anyOf", []):
            collect_refs(o, acc, seen)

    ops_using = collections.defaultdict(set)
    directions = collections.defaultdict(set)
    missing_ops = []
    for o in desc["operations"]:
        op = op_spec(o["method"], o["path"])
        key = f"{o['method']} {o['path']}"
        if not op:
            missing_ops.append(key)
            continue
        for direction, sch in (
            ("request", op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")),
            ("response", ((success(op)[1] or {}).get("content", {}).get("application/json", {}).get("schema"))),
        ):
            if sch:
                acc = set()
                collect_refs(sch, acc)
                for n in acc:
                    ops_using[n].add(key)
                    directions[n].add(direction)
    for n in ("ErrorResponse", "FieldError", "HTTPValidationError", "ValidationError"):
        directions[n].add("error")
        ops_using[n].add("(all operations: error body)")

    cls = desc["classes"]
    records = []
    for name in sorted(set(ops_using) | {"ErrorResponse", "FieldError"}):
        sch = schemas.get(name)
        if sch is None or "properties" not in sch:
            continue
        req = set(sch.get("required", []))
        a_fields = {f["wireName"]: f for f in cls.get(name, {}).get("fields", [])}
        for wire in sorted(set(sch["properties"]) | set(a_fields)):
            ps = sch["properties"].get(wire)
            af = a_fields.get(wire)
            rec = {"fieldKey": f"{name}.{wire}", "schema": name, "wireName": wire,
                   "direction": sorted(directions[name]), "usedBy": sorted(ops_using[name]),
                   "backend": prop_shape(ps, wire in req) if ps is not None else None,
                   "android": None}
            if af is not None:
                rec["android"] = {"kind": android_kind(af["type"]), "nullable": af["type"]["nullable"],
                                  "hasDefault": af["hasDefault"], "enumWireValues": af["type"].get("wireValues")}
            checks = {}
            b, a = rec["backend"], rec["android"]
            if b and a:
                checks["presentBothSides"] = "PASS"
                checks["type"] = "PASS" if compatible_type(b["type"], a["kind"]) else "FAIL"
                checks["nullability"] = "PASS" if b["nullable"] == a["nullable"] or b["type"] in ("any",) else "FAIL"
                checks["requiredness"] = "PASS" if (b["required"] and not a["hasDefault"]) or (not b["required"] and a["hasDefault"]) else (
                    "PASS (response: server always emits the field)" if "request" not in rec["direction"] and not a["hasDefault"] else "FAIL")
                if b["enum"] is not None and not b["type"].startswith("string") and a["enumWireValues"] is None:
                    checks["enumValues"] = "PASS (integer enum; Android Int, values not constrained client side)"
                elif b["enum"] is not None or (a["enumWireValues"] is not None):
                    checks["enumValues"] = "PASS" if set(b["enum"] or []) == set(a["enumWireValues"] or []) else "FAIL"
                if a["kind"].startswith("enum:"):
                    checks["unknownEnumValue"] = "PASS (WireEnum -> UNKNOWN, never coerced)"
            elif b and not a:
                checks["presentBothSides"] = "BACKEND_ONLY"
            else:
                checks["presentBothSides"] = "ANDROID_ONLY"
            rec["checks"] = checks
            rec["structuralStatus"] = "COMPATIBLE" if all(str(v).startswith("PASS") for v in checks.values()) else (
                "BACKEND_ONLY_FIELD" if checks.get("presentBothSides") == "BACKEND_ONLY" else
                "ANDROID_ONLY_FIELD" if checks.get("presentBothSides") == "ANDROID_ONLY" else "STRUCTURAL_MISMATCH")
            records.append(rec)
    return records, missing_ops


def classify_record_drift(rec):
    """Effect of a backend-only or mismatching record on the 63bcb0e Android client."""
    st, d, b, a = rec["structuralStatus"], rec["direction"], rec["backend"], rec["android"]
    if st == "COMPATIBLE":
        return "COMPATIBLE"
    if st == "BACKEND_ONLY_FIELD":
        if "request" in d and b["required"]:
            return "BREAKING (new required request field the app does not send)"
        if "request" in d:
            return "COMPATIBLE_BY_SHAPE (optional request field the app does not send; check semantics)"
        return "COMPATIBLE_BY_SHAPE (response field ignored: ignoreUnknownKeys=true)"
    if st == "ANDROID_ONLY_FIELD":
        if "response" in d and not a["hasDefault"]:
            return "BREAKING (Android requires a field the backend no longer sends)"
        return "COMPATIBLE_BY_SHAPE (Android-only field with default / request-only)"
    return "BREAKING (structural mismatch: " + ", ".join(k for k, v in rec["checks"].items() if not str(v).startswith("PASS")) + ")"


def diff_contracts(old, new):
    """Operation-by-operation and schema-by-schema differences between two generated OpenAPI documents."""
    out = {"operationsAdded": [], "operationsRemoved": [], "operationChanges": [], "schemasAdded": [],
           "schemasRemoved": [], "schemaChanges": []}
    def ops(o):
        return {f"{m.upper()} {p}": spec for p, item in o["paths"].items() for m, spec in item.items()
                if m in ("get", "post", "put", "patch", "delete")}
    oo, no = ops(old), ops(new)
    out["operationsAdded"] = sorted(set(no) - set(oo))
    out["operationsRemoved"] = sorted(set(oo) - set(no))
    for k in sorted(set(oo) & set(no)):
        a, b = oo[k], no[k]
        ch = {}
        if a.get("security") != b.get("security"):
            ch["security"] = {"old": a.get("security"), "new": b.get("security")}
        pa = {(p["in"], p["name"]): p for p in a.get("parameters", [])}
        pb = {(p["in"], p["name"]): p for p in b.get("parameters", [])}
        for pk in sorted(set(pa) | set(pb)):
            x, y = pa.get(pk), pb.get(pk)
            if x is None:
                ch.setdefault("parametersAdded", []).append({"in": pk[0], "name": pk[1], "required": y.get("required", False)})
            elif y is None:
                ch.setdefault("parametersRemoved", []).append({"in": pk[0], "name": pk[1]})
            else:
                xs, ys = dict(x), dict(y)
                xs.pop("description", None); ys.pop("description", None)
                for s_ in (xs, ys):
                    if isinstance(s_.get("schema"), dict):
                        s_["schema"] = {k2: v2 for k2, v2 in s_["schema"].items() if k2 != "description"}
                if xs != ys:
                    ch.setdefault("parametersChanged", []).append({"in": pk[0], "name": pk[1], "old": xs, "new": ys})
        ra, rb = set(a.get("responses", {})), set(b.get("responses", {}))
        if ra != rb:
            ch["responseCodes"] = {"added": sorted(rb - ra), "removed": sorted(ra - rb)}
        if a.get("requestBody") != b.get("requestBody"):
            ch["requestBody"] = {"old": a.get("requestBody"), "new": b.get("requestBody")}
        if (a.get("description") or "") != (b.get("description") or ""):
            ch["descriptionChanged"] = True
        if ch:
            out["operationChanges"].append({"operation": k, **ch})
    so, sn = old["components"]["schemas"], new["components"]["schemas"]
    out["schemasAdded"] = sorted(set(sn) - set(so))
    out["schemasRemoved"] = sorted(set(so) - set(sn))
    for name in sorted(set(so) & set(sn)):
        a, b = so[name], sn[name]
        pa, pb = a.get("properties", {}), b.get("properties", {})
        ra, rb = set(a.get("required", [])), set(b.get("required", []))
        ch = {}
        for f in sorted(set(pa) | set(pb)):
            if f not in pa:
                ch.setdefault("fieldsAdded", []).append({"field": f, **prop_shape(pb[f], f in rb)})
            elif f not in pb:
                ch.setdefault("fieldsRemoved", []).append({"field": f})
            else:
                x, y = prop_shape(pa[f], f in ra), prop_shape(pb[f], f in rb)
                if x != y:
                    ch.setdefault("fieldsChanged", []).append({"field": f, "old": x, "new": y})
                elif (pa[f].get("description") or "") != (pb[f].get("description") or ""):
                    ch.setdefault("fieldDescriptionsChanged", []).append(f)
        if a.get("additionalProperties") != b.get("additionalProperties"):
            ch["additionalProperties"] = {"old": a.get("additionalProperties"), "new": b.get("additionalProperties")}
        if ch:
            out["schemaChanges"].append({"schema": name, **ch})
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    desc = load(C / "E/kotlin_out/android_descriptors.json")
    base_desc = load(BASE_DESC)
    oapis = {L: load(C / "E" / L / "openapi_generated.json") for L in LABELS}
    summary = {"androidSourceSha": "63bcb0e525d6ff1c9c148ea19a058875fc01ead7",
               "androidOperations": len(desc["operations"]), "perRef": {}}
    recs_by = {}
    for L in LABELS:
        recs, missing = build_records(oapis[L], desc)
        for r in recs:
            r["driftEffect"] = classify_record_drift(r)
        recs_by[L] = recs
        (OUT / f"field_records_{L}.json").write_text(json.dumps(recs, indent=1, sort_keys=True))
        st = collections.Counter(r["structuralStatus"] for r in recs)
        summary["perRef"][L] = {
            "refSha": SHA[L], "contractVersion": oapis[L]["info"]["version"],
            "androidOperationsWithoutBackendRoute": missing,
            "fieldRecords": len(recs), "schemas": len({r["schema"] for r in recs}),
            "structuralStatus": dict(st),
            "driftEffect": dict(collections.Counter(r["driftEffect"].split(" (")[0] for r in recs)),
            "nonCompatibleRecords": [{"fieldKey": r["fieldKey"], "status": r["structuralStatus"],
                                      "direction": r["direction"], "effect": r["driftEffect"]}
                                     for r in recs if r["structuralStatus"] != "COMPATIBLE"],
        }
    # Baseline 705 records versus the main recount.
    bm = load(BASE_MATRIX)
    bf = {f["fieldKey"]: f for f in bm["fields"]}
    mf = {r["fieldKey"]: r for r in recs_by["main"]}
    changed = []
    for k in sorted(set(bf) & set(mf)):
        b, m = bf[k], mf[k]
        bb = {x: (b["backend"] or {}).get(x) for x in ("type", "nullable", "required", "default", "enum", "constraints")} if b["backend"] else None
        mb = {x: (m["backend"] or {}).get(x) for x in ("type", "nullable", "required", "default", "enum", "constraints")} if m["backend"] else None
        ba = {x: (b["android"] or {}).get(x) for x in ("kind", "nullable", "hasDefault", "enumWireValues")} if b["android"] else None
        ma = {x: (m["android"] or {}).get(x) for x in ("kind", "nullable", "hasDefault", "enumWireValues")} if m["android"] else None
        if bb != mb or ba != ma or sorted(b["direction"]) != m["direction"] or sorted(b["usedBy"]) != m["usedBy"]:
            changed.append({"fieldKey": k, "baseline": {"backend": bb, "android": ba, "direction": b["direction"], "usedBy": b["usedBy"]},
                            "main": {"backend": mb, "android": ma, "direction": m["direction"], "usedBy": m["usedBy"]}})
    base_vs_main = {"baselineRecords": len(bf), "baselineSchemas": len({f["schema"] for f in bm["fields"]}),
                    "mainRecords": len(mf), "mainSchemas": len({r["schema"] for r in recs_by["main"]}),
                    "onlyInBaseline": sorted(set(bf) - set(mf)), "onlyInMain": sorted(set(mf) - set(bf)),
                    "changedRecords": changed,
                    "baselineStatus": dict(collections.Counter(f["status"] for f in bm["fields"])),
                    "baselineOpenapiEqualsMainGenerated": load(BASE_OPENAPI) == oapis["main"]}
    (OUT / "baseline_705_vs_main.json").write_text(json.dumps(base_vs_main, indent=1))
    summary["baselineVsMain"] = {k: (len(v) if isinstance(v, list) else v) for k, v in base_vs_main.items()}
    # Android descriptors 21b66d1 vs 63bcb0e (DTO level).
    dd = {"operations": {}, "classes": {}}
    bo = {f"{o['method']} {o['path']}": o for o in base_desc["operations"]}
    mo = {f"{o['method']} {o['path']}": o for o in desc["operations"]}
    dd["operations"] = {"added": sorted(set(mo) - set(bo)), "removed": sorted(set(bo) - set(mo)),
                        "changed": sorted(k for k in set(bo) & set(mo) if bo[k] != mo[k])}
    bc, mc = base_desc["classes"], desc["classes"]
    dd["classes"] = {"added": sorted(set(mc) - set(bc)), "removed": sorted(set(bc) - set(mc)), "changed": []}
    for n in sorted(set(bc) & set(mc)):
        if bc[n] != mc[n]:
            bfl = {f["wireName"]: f for f in bc[n].get("fields", [])}
            mfl = {f["wireName"]: f for f in mc[n].get("fields", [])}
            dd["classes"]["changed"].append({"class": n, "fieldsAdded": sorted(set(mfl) - set(bfl)),
                                             "fieldsRemoved": sorted(set(bfl) - set(mfl)),
                                             "fieldsChanged": [{"field": f, "baseline": bfl[f], "main": mfl[f]}
                                                               for f in sorted(set(bfl) & set(mfl)) if bfl[f] != mfl[f]]})
    dd["identical"] = base_desc["operations"] == desc["operations"] and base_desc["classes"] == desc["classes"]
    (OUT / "android_descriptors_21b66d1_vs_63bcb0e.json").write_text(json.dumps(dd, indent=1))
    summary["androidDescriptorsIdenticalToBaseline"] = dd["identical"]
    summary["androidDescriptorClassCount"] = len(mc)
    # Contract chain diffs.
    chain = [("main", "pr11"), ("pr11", "pr13"), ("pr13", "pr14"), ("pr14", "pr15"), ("main", "pr15")]
    diffs = {}
    for a, b in chain:
        diffs[f"{oapis[a]['info']['version']}({a})->{oapis[b]['info']['version']}({b})"] = diff_contracts(oapis[a], oapis[b])
    (OUT / "contract_chain_diff.json").write_text(json.dumps(diffs, indent=1, default=str))
    summary["contractChain"] = {k: {x: len(v) for x, v in d.items()} for k, d in diffs.items()}
    (OUT / "counts.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1)[:6000])


if __name__ == "__main__":
    main()
