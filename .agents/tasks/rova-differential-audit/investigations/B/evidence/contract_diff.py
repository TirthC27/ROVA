"""Investigation B: operation- and field-level diff of contracts/openapi.yaml between refs (read via git show).

Usage: python contract_diff.py <out.json> <label>=<ref> [<label>=<ref> ...]   (consecutive pairs are compared)
Classification is from the point of view of an existing client built against the older version:
  BREAKING   the old client can fail (removed operation/property it reads, new required input, tightened auth,
             type change, removed enum value it may send, new enum value in a response)
  COMPATIBLE additive or relaxing change
Enum additions in responses are tagged BREAKING-IF-STRICT: harmless only if the client tolerates unknown values.
"""

from __future__ import annotations

import json
import subprocess
import sys

import yaml

REPO = "/projects/sandbox/ROVA/.worktrees/differential-audit"
METHODS = ("get", "put", "post", "delete", "patch", "head", "options")


def load(ref: str) -> dict:
    raw = subprocess.run(["git", "-C", REPO, "show", f"{ref}:contracts/openapi.yaml"], check=True,
                         capture_output=True, text=True).stdout
    return yaml.safe_load(raw)


def refname(s: dict | None) -> str | None:
    if isinstance(s, dict) and "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    return None


def walk_refs(node, out: set[str]) -> None:
    if isinstance(node, dict):
        r = refname(node)
        if r:
            out.add(r)
        for v in node.values():
            walk_refs(v, out)
    elif isinstance(node, list):
        for v in node:
            walk_refs(v, out)


def closure(spec: dict, roots: set[str]) -> set[str]:
    schemas = spec.get("components", {}).get("schemas", {})
    seen: set[str] = set()
    todo = list(roots)
    while todo:
        n = todo.pop()
        if n in seen or n not in schemas:
            continue
        seen.add(n)
        nxt: set[str] = set()
        walk_refs(schemas[n], nxt)
        todo.extend(nxt - seen)
    return seen


def usage(spec: dict) -> tuple[set[str], set[str]]:
    req, resp = set(), set()
    for p, item in spec.get("paths", {}).items():
        for m, op in item.items():
            if m not in METHODS:
                continue
            walk_refs(op.get("requestBody", {}), req)
            walk_refs(op.get("parameters", []), req)
            walk_refs(op.get("responses", {}), resp)
    return closure(spec, req), closure(spec, resp)


def ops(spec: dict) -> dict:
    out = {}
    for p, item in spec.get("paths", {}).items():
        for m, op in item.items():
            if m in METHODS:
                out[f"{m.upper()} {p}"] = op
    return out


def typ(s: dict) -> str:
    if not isinstance(s, dict):
        return str(s)
    if "$ref" in s:
        return "ref:" + refname(s)
    if "anyOf" in s:
        return "anyOf[" + ",".join(sorted(typ(x) for x in s["anyOf"])) + "]"
    if "allOf" in s:
        return "allOf[" + ",".join(sorted(typ(x) for x in s["allOf"])) + "]"
    if "oneOf" in s:
        return "oneOf[" + ",".join(sorted(typ(x) for x in s["oneOf"])) + "]"
    t = s.get("type", "any")
    if t == "array":
        return "array<" + typ(s.get("items", {})) + ">"
    return str(t) + (f"({s['format']})" if "format" in s else "")


def nullable(s: dict) -> bool:
    return isinstance(s, dict) and ("anyOf" in s and any(x.get("type") == "null" for x in s["anyOf"]))


def enum_of(s: dict) -> list | None:
    if not isinstance(s, dict):
        return None
    if "enum" in s:
        return s["enum"]
    for k in ("anyOf", "oneOf"):
        for x in s.get(k, []):
            if isinstance(x, dict) and "enum" in x:
                return x["enum"]
    return None


def sec(op: dict, spec: dict) -> str:
    s = op.get("security", spec.get("security"))
    if s is None:
        return "none"
    if s == [{}] or s == []:
        return "none" if s == [] else "optional?"
    has_empty = any(x == {} for x in s)
    return "optional" if has_empty else "required"


def diff_pair(a: dict, b: dict, la: str, lb: str) -> dict:
    changes: list[dict] = []
    oa, ob = ops(a), ops(b)
    a_req, a_resp = usage(a)
    b_req, b_resp = usage(b)

    def add(kind, where, detail, cls, side):
        changes.append({"kind": kind, "where": where, "detail": detail, "class": cls, "side": side})

    for k in sorted(set(oa) - set(ob)):
        add("operation_removed", k, oa[k].get("operationId"), "BREAKING", "both")
    for k in sorted(set(ob) - set(oa)):
        add("operation_added", k, ob[k].get("operationId"), "COMPATIBLE", "both")
    for k in sorted(set(oa) & set(ob)):
        x, y = oa[k], ob[k]
        sx, sy = sec(x, a), sec(y, b)
        if sx != sy:
            tightened = sy == "required" and sx != "required"
            add("security_changed", k, f"{sx} -> {sy}", "BREAKING" if tightened else "COMPATIBLE", "request")
        px = {(p.get("in"), p.get("name")): p for p in x.get("parameters", []) if "name" in p}
        py = {(p.get("in"), p.get("name")): p for p in y.get("parameters", []) if "name" in p}
        for pk in sorted(set(py) - set(px)):
            req = py[pk].get("required", False)
            add("parameter_added", k, f"{pk[0]}:{pk[1]} required={req}", "BREAKING" if req else "COMPATIBLE", "request")
        for pk in sorted(set(px) - set(py)):
            add("parameter_removed", k, f"{pk[0]}:{pk[1]}", "COMPATIBLE", "request")
        for pk in sorted(set(px) & set(py)):
            p0, p1 = px[pk], py[pk]
            if p0.get("required", False) != p1.get("required", False):
                add("parameter_required_changed", k, f"{pk[1]}: {p0.get('required', False)} -> {p1.get('required', False)}",
                    "BREAKING" if p1.get("required") else "COMPATIBLE", "request")
            s0, s1 = p0.get("schema", {}), p1.get("schema", {})
            if typ(s0) != typ(s1):
                add("parameter_type_changed", k, f"{pk[1]}: {typ(s0)} -> {typ(s1)}", "BREAKING", "request")
            for attr in ("default", "maximum", "minimum", "maxLength", "minLength", "pattern"):
                v0 = s0.get(attr) if isinstance(s0, dict) else None
                v1 = s1.get(attr) if isinstance(s1, dict) else None
                if v0 != v1:
                    narrower = (attr in ("maximum", "maxLength") and v1 is not None and (v0 is None or v1 < v0)) or \
                               (attr in ("minimum", "minLength") and v1 is not None and (v0 is None or v1 > v0)) or \
                               attr == "pattern"
                    add("parameter_constraint_changed", k, f"{pk[1]}.{attr}: {v0} -> {v1}",
                        "BREAKING" if narrower else ("BEHAVIOUR" if attr == "default" else "COMPATIBLE"), "request")
            e0, e1 = enum_of(s0) or [], enum_of(s1) or []
            if set(e0) != set(e1):
                rem = sorted(set(e0) - set(e1))
                add("parameter_enum_changed", k, f"{pk[1]}: +{sorted(set(e1) - set(e0))} -{rem}",
                    "BREAKING" if rem else "COMPATIBLE", "request")
        rx = refname(x.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema"))
        ry = refname(y.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema"))
        if rx != ry:
            add("request_body_changed", k, f"{rx} -> {ry}", "BREAKING" if rx and ry else "REVIEW", "request")
        cx, cy = set(map(str, x.get("responses", {}))), set(map(str, y.get("responses", {})))
        for c in sorted(cy - cx):
            add("response_code_added", k, c, "COMPATIBLE" if c.startswith(("4", "5")) or c == "304" else "REVIEW", "response")
        for c in sorted(cx - cy):
            add("response_code_removed", k, c, "COMPATIBLE", "response")
        for c in sorted(cx & cy):
            s0 = refname(x["responses"][c].get("content", {}).get("application/json", {}).get("schema"))
            s1 = refname(y["responses"][c].get("content", {}).get("application/json", {}).get("schema"))
            if s0 != s1:
                add("response_schema_changed", k, f"{c}: {s0} -> {s1}", "BREAKING", "response")
            h0 = set(x["responses"][c].get("headers", {}) or {})
            h1 = set(y["responses"][c].get("headers", {}) or {})
            if h0 != h1:
                add("response_headers_changed", k, f"{c}: +{sorted(h1 - h0)} -{sorted(h0 - h1)}", "COMPATIBLE", "response")
    sa, sb = a.get("components", {}).get("schemas", {}), b.get("components", {}).get("schemas", {})
    for n in sorted(set(sb) - set(sa)):
        add("schema_added", n, "", "COMPATIBLE", "both")
    for n in sorted(set(sa) - set(sb)):
        add("schema_removed", n, "", "BREAKING" if n in a_resp | a_req else "COMPATIBLE", "both")
    for n in sorted(set(sa) & set(sb)):
        x, y = sa[n], sb[n]
        in_req, in_resp = n in (a_req | b_req), n in (a_resp | b_resp)
        side = "request+response" if in_req and in_resp else ("request" if in_req else ("response" if in_resp else "unused"))
        px, py = x.get("properties", {}) or {}, y.get("properties", {}) or {}
        rqx, rqy = set(x.get("required", []) or []), set(y.get("required", []) or [])
        for f in sorted(set(py) - set(px)):
            if in_req and f in rqy:
                cls = "BREAKING"
            else:
                cls = "COMPATIBLE"
            add("property_added", f"{n}.{f}", f"{typ(py[f])} required={f in rqy}", cls, side)
        for f in sorted(set(px) - set(py)):
            cls = "BREAKING" if in_resp else "COMPATIBLE"
            add("property_removed", f"{n}.{f}", typ(px[f]), cls, side)
        for f in sorted(set(px) & set(py)):
            t0, t1 = typ(px[f]), typ(py[f])
            if t0 != t1:
                add("property_type_changed", f"{n}.{f}", f"{t0} -> {t1}", "BREAKING", side)
            if nullable(px[f]) != nullable(py[f]):
                became = nullable(py[f])
                add("property_nullability_changed", f"{n}.{f}", f"nullable {nullable(px[f])} -> {became}",
                    "BREAKING" if (became and in_resp) or (not became and in_req) else "COMPATIBLE", side)
            if (f in rqx) != (f in rqy):
                now_req = f in rqy
                cls = "BREAKING" if (now_req and in_req) or (not now_req and in_resp) else "COMPATIBLE"
                add("property_required_changed", f"{n}.{f}", f"required {f in rqx} -> {now_req}", cls, side)
            e0, e1 = enum_of(px[f]) or [], enum_of(py[f]) or []
            if set(map(str, e0)) != set(map(str, e1)):
                added = sorted(set(map(str, e1)) - set(map(str, e0)))
                removed = sorted(set(map(str, e0)) - set(map(str, e1)))
                cls = "BREAKING" if (removed and in_req) else ("BREAKING-IF-STRICT" if added and in_resp else "COMPATIBLE")
                add("property_enum_changed", f"{n}.{f}", f"+{added} -{removed}", cls, side)
            for attr in ("default", "maximum", "minimum", "maxLength", "minLength", "maxItems"):
                v0, v1 = px[f].get(attr), py[f].get(attr)
                if v0 != v1:
                    add("property_constraint_changed", f"{n}.{f}", f"{attr}: {v0} -> {v1}", "REVIEW", side)
        e0, e1 = enum_of(x) or [], enum_of(y) or []
        if set(map(str, e0)) != set(map(str, e1)):
            added = sorted(set(map(str, e1)) - set(map(str, e0)))
            removed = sorted(set(map(str, e0)) - set(map(str, e1)))
            cls = "BREAKING" if (removed and in_req) else ("BREAKING-IF-STRICT" if added and in_resp else "COMPATIBLE")
            add("schema_enum_changed", n, f"+{added} -{removed}", cls, side)
    counts: dict[str, int] = {}
    for c in changes:
        counts[c["class"]] = counts.get(c["class"], 0) + 1
    return {"from": la, "to": lb, "from_version": a["info"]["version"], "to_version": b["info"]["version"],
            "operations_from": len(oa), "operations_to": len(ob), "counts": counts, "changes": changes}


def main() -> None:
    out = sys.argv[1]
    pairs = [x.split("=", 1) for x in sys.argv[2:]]
    specs = [(label, ref, load(ref)) for label, ref in pairs]
    result = []
    for (la, ra, a), (lb, rb, b) in zip(specs, specs[1:]):
        d = diff_pair(a, b, f"{la}@{ra}", f"{lb}@{rb}")
        result.append(d)
    # cumulative 0.11.0 -> last
    if len(specs) > 2:
        result.append(diff_pair(specs[0][2], specs[-1][2], f"{specs[0][0]}@{specs[0][1]}", f"{specs[-1][0]}@{specs[-1][1]}"))
    with open(out, "w") as fh:
        json.dump(result, fh, indent=1)
    for d in result:
        print(f"== {d['from']} ({d['from_version']}) -> {d['to']} ({d['to_version']}): ops {d['operations_from']} -> "
              f"{d['operations_to']}; {d['counts']}")
        for c in d["changes"]:
            print(f"   [{c['class']}] {c['kind']} {c['where']} {c['detail']} ({c['side']})")


if __name__ == "__main__":
    main()
