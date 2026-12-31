"""Agent E: builds the machine-readable contract deliverables from the harness outputs (audit artefact).

Inputs (all produced at snapshot 21b66d1):
  TMP/E/kotlin_out/android_descriptors.json   compiled Android DTO descriptors and Retrofit operations (TEST-2501)
  TMP/E/kotlin_out/decode_results.json        backend payloads decoded by Android DTOs + mappers (TEST-2503)
  TMP/E/kotlin_out/android_requests.json      exact Android requests (TEST-2504 input)
  TMP/E/backend_captures.json                 real backend responses (TEST-2502)
  TMP/E/request_replay.json                   Android requests replayed to the backend (TEST-2504)
  TMP/E/pages_and_contract.json               documented contract equality and cursor round trips (TEST-2505/2506)
  TMP/B/openapi.json                          schema generated from the app (equal to contracts/openapi.yaml)
  AUD/01..03 Phase 1 artefacts (API IDs, DTO IDs, DB tables)
Outputs: AUD/05-contracts/*.json, CONTRACT_TEST_FIXTURES/, TMP/E/NEW_IDS.json, TMP/E/counts.json
"""

from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import curated  # noqa: E402

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
T = WT / ".agents/tasks/rova-full-stack-audit"
AUD = WT / "docs/audit/full-stack-integration"
OUT = AUD / "05-contracts"
FIX = OUT / "CONTRACT_TEST_FIXTURES"
SHA = curated.SHA


def load(p):
    return json.loads(Path(p).read_text())


desc = load(T / "E/kotlin_out/android_descriptors.json")
decode = load(T / "E/kotlin_out/decode_results.json")
areq = load(T / "E/kotlin_out/android_requests.json")
caps = load(T / "E/backend_captures.json")
replay = load(T / "E/request_replay.json")["results"]
pages = load(T / "E/pages_and_contract.json")
oapi = load(T / "B/openapi.json")
schemas = oapi["components"]["schemas"]
api_inv = load(AUD / "02-backend/API_INVENTORY.json")
a_req = load(AUD / "01-frontend/API_REQUIREMENTS.json")
a_dtos = load(AUD / "01-frontend/EXPECTED_DATA_CONTRACTS.json")
b_dtos = load(AUD / "02-backend/ACTUAL_DATA_CONTRACTS.json")["dtos"]
db = load(AUD / "03-database/DATABASE_INVENTORY.json")

api_by_key = {(e["method"], e["path"]): e for e in api_inv["endpoints"]}
areq_by_key = {(r["method"], r["path"]): r for r in a_req["apiRequirements"]}
a_dto_by_schema = {d["schemaName"]: d for d in a_dtos["contracts"] if d.get("schemaName")}
tables = {t["table"]: t for t in db["tables"]}

# ------------------------------------------------------------------ schema helpers


def resolve(s):
    """Returns (shape dict, nullable)."""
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


# ------------------------------------------------------------------ DB mapping (schema -> table; field -> column)
TABLE = {
    "DestinationSummary": "destinations", "DestinationDetail": "destinations", "PlaceRef": "places",
    "Photo": "destination_photos", "CrowdCondition": "crowd_conditions", "TypicalNow": "besttime_venues",
    "OpeningHours": "destinations", "WeeklyHours": "destinations", "VenueInfo": "destinations",
    "BoundaryInfo": "destinations", "Footprint": "footprints", "CommunityFootprint": "footprints",
    "LocalAwarenessItem": "local_awareness_reports", "LocalAwarenessCreate": "local_awareness_reports",
    "FootprintCreate": "footprints", "FootprintUpdate": "footprints", "WishlistEntry": "wishlist_items",
    "AlertSubscription": "crowd_alert_subscriptions", "AlertCreate": "crowd_alert_subscriptions",
    "NotificationOut": "notifications", "NotificationPrefs": "notification_preferences",
    "NotificationPrefsUpdate": "notification_preferences", "Preferences": "user_preferences",
    "PreferencesUpdate": "user_preferences", "Me": "users", "MeUpdate": "users", "Consent": "user_consents",
    "ConsentUpdate": "user_consents", "LocationAuthorization": "user_consents",
    "LocationAuthorizationUpdate": "user_consents", "MediaOut": "media_uploads", "MapRegion": "map_regions",
    "MapRegionDetail": "map_regions", "PackageSummary": "map_packages", "ManifestAsset": "map_package_assets",
    "SupportCreate": "support_requests", "SupportCreated": "support_requests", "Plan": "plans",
    "ApplicationOut": "creator_applications", "ApplicationCreate": "creator_applications",
    "CreatorProfile": "creators", "ReferralItem": "referral_attributions", "LedgerEntry": "points_ledger",
    "PresenceEventIn": "presence_events", "PresenceEventResult": "venue_presence", "CommunityPresence": "venue_presence",
    "HeatCell": "crowd_conditions", "ProviderHeatCell": "besttime_venues", "TypicalWeekResponse": "besttime_venues",
    "PredictionResponse": "crowd_prediction_models", "PredictionWindow": "crowd_predictions",
    "LocalAwarenessVotes": "local_awareness_votes", "ReactionCounts": "footprints", "PushTokenIn": "push_tokens",
    "EntitlementGrant": "entitlements", "app__domains__discovery__schemas__Attribution": "data_sources",
}
COLUMN_OVERRIDES = {
    ("DestinationSummary", "location"): ("destinations", "location"),
    ("DestinationSummary", "primary_photo"): ("destination_photos", "(first photo row)"),
    ("DestinationSummary", "crowd"): ("crowd_conditions | besttime_venues", "(composed by engine.conditions_for)"),
    ("DestinationSummary", "category_label"): ("destination_categories", "label"),
    ("DestinationSummary", "place"): ("places", "(place_id FK)"),
    ("DestinationSummary", "distance_m"): ("(computed)", "ST_Distance from query point"),
    ("DestinationSummary", "boundary_type"): ("destinations", "boundary_type"),
    ("DestinationDetail", "in_wishlist"): ("wishlist_items", "(row exists for viewer)"),
    ("DestinationDetail", "opening_hours"): ("destinations", "opening_hours (jsonb), hours_verified_at, hours_source_id"),
    ("DestinationDetail", "photos"): ("destination_photos", "(rows)"),
    ("CrowdCondition", "relative_busyness"): ("besttime_venues", "live->>'live_busyness'"),
    ("CrowdCondition", "retrieved_at"): ("besttime_venues", "live_fetched_at / week_fetched_at"),
    ("CrowdCondition", "typical"): ("besttime_venues", "week (jsonb), week_fetched_at"),
    ("CrowdCondition", "source"): ("(derived)", "'rova' for crowd_conditions rows, 'besttime' for besttime_venues"),
    ("Photo", "attribution"): ("destination_photos", "license_name, attribution_text, source_id -> data_sources"),
    ("OpeningHours", "weekly"): ("destinations", "opening_hours (jsonb)"),
    ("OpeningHours", "verified_at"): ("destinations", "hours_verified_at"),
    ("OpeningHours", "status"): ("(derived)", "verified when hours_source_id and hours_verified_at are set"),
    ("Footprint", "photo_url"): ("media_uploads", "(composed from api_base_url + id)"),
    ("CommunityFootprint", "photo_url"): ("media_uploads", "(composed from api_base_url + id)"),
    ("LocalAwarenessItem", "photo_url"): ("media_uploads", "(composed from api_base_url + id)"),
    ("MediaOut", "url"): ("media_uploads", "(composed from api_base_url + id)"),
    ("ManifestAsset", "url"): ("map_package_assets", "(signed URL from storage_key)"),
    ("CommunityFootprint", "visited_on"): ("footprints", "visited_at (date part)"),
    ("CommunityFootprint", "verified"): ("footprints", "location_verified"),
    ("LocationAuthorizationUpdate", "disclosure_version"): ("user_consents", "policy_version"),
    ("QuietAlternative", "primary_photo_url"): ("destination_photos", "thumbnail_url or url (attribution columns not sent)"),
    ("WishlistEntry", "destination"): ("destinations", "(joined; null when inactive)"),
}


def db_for(schema, field):
    if (schema, field) in COLUMN_OVERRIDES:
        t, c = COLUMN_OVERRIDES[(schema, field)]
        return {"table": t, "column": c, "type": "", "nullable": "", "basis": "manual mapping"}
    t = TABLE.get(schema)
    if t and t in tables:
        for col in tables[t]["columns"]:
            if col["name"] == field:
                return {"table": t, "column": col["name"], "type": col["type"], "nullable": col["nullable"],
                        "basis": "name match in DATABASE_INVENTORY.json"}
        return {"table": t, "column": "", "type": "", "nullable": "",
                "basis": "table mapped; no column of this name (derived, renamed or composed)"}
    return {"table": "", "column": "", "type": "", "nullable": "", "basis": "not persisted as such (response composition or request-only)"}


# ------------------------------------------------------------------ runtime observation of fields in captures
observed = collections.defaultdict(lambda: {"seen": 0, "nonNull": 0, "null": 0, "samples": set()})


def walk(value, s, depth=0):
    if depth > 12:
        return
    s, _ = resolve(s)
    if "$ref" in s:
        name = s["$ref"].rsplit("/", 1)[-1]
        sch = schemas.get(name, {})
        if isinstance(value, dict):
            for k, v in value.items():
                ps = sch.get("properties", {}).get(k)
                o = observed[(name, k)]
                o["seen"] += 1
                if v is None:
                    o["null"] += 1
                else:
                    o["nonNull"] += 1
                    if isinstance(v, (str, int, float, bool)) and len(o["samples"]) < 4:
                        o["samples"].add(str(v)[:60])
                if ps is not None and v is not None:
                    walk(v, ps, depth + 1)
        return
    if s.get("type") == "array" and isinstance(value, list):
        for v in value:
            walk(v, s.get("items", {}), depth + 1)


def op_spec(method, path):
    return oapi["paths"].get(path, {}).get(method.lower())


def success(op):
    for code, r in op.get("responses", {}).items():
        if code.startswith("2"):
            return code, r
    return None, None


for cap in caps["captures"]:
    if not (200 <= cap["status"] < 300) or not isinstance(cap["response"], (dict, list)):
        continue
    m, p = cap["op"].split(" ", 1)
    op = op_spec(m, p)
    if not op:
        continue
    _, r = success(op)
    sch = (r or {}).get("content", {}).get("application/json", {}).get("schema")
    if sch:
        walk(cap["response"], sch)
for rq in areq:  # request bodies as Android sends them
    op = op_spec(rq["method"], rq["path"].replace("00000000-0000-4000-8000-0000000000", "X"))
    # paths in recordings carry placeholder ids; match by Retrofit template instead
for o in desc["operations"]:
    pass

# ------------------------------------------------------------------ field records
mm_by_field = collections.defaultdict(list)
for mm in curated.MISMATCHES:
    for sf in mm["fields"]:
        mm_by_field[tuple(sf)].append(mm)

ops_using_schema = collections.defaultdict(set)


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


directions = collections.defaultdict(set)
for o in desc["operations"]:
    op = op_spec(o["method"], o["path"])
    key = f"{o['method']} {o['path']}"
    if not op:
        continue
    acc = set()
    body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
    if body:
        collect_refs(body, acc)
        for n in acc:
            ops_using_schema[n].add(key)
            directions[n].add("request")
    acc = set()
    _, r = success(op)
    rs = (r or {}).get("content", {}).get("application/json", {}).get("schema")
    if rs:
        collect_refs(rs, acc)
        for n in acc:
            ops_using_schema[n].add(key)
            directions[n].add("response")
for n in ("ErrorResponse", "FieldError", "HTTPValidationError", "ValidationError"):
    directions[n].add("error")
    ops_using_schema[n].add("(all operations: error body)")

fields = []
cls = desc["classes"]
for name in sorted(set(ops_using_schema) | {"ErrorResponse", "FieldError"}):
    sch = schemas.get(name)
    if sch is None or "properties" not in sch:
        continue
    req = set(sch.get("required", []))
    a_fields = {f["wireName"]: f for f in cls.get(name, {}).get("fields", [])}
    for wire in sorted(set(sch["properties"]) | set(a_fields)):
        ps = sch["properties"].get(wire)
        af = a_fields.get(wire)
        rec = {"fieldKey": f"{name}.{wire}", "schema": name, "wireName": wire,
               "direction": sorted(directions[name]), "usedBy": sorted(ops_using_schema[name])}
        if ps is not None:
            shape, nullable = resolve(ps)
            rec["backend"] = {"type": type_of(shape), "nullable": nullable, "required": wire in req,
                              "default": ps.get("default", None) if "default" in ps else "(none)",
                              "enum": shape.get("enum"), "constraints": {k: shape[k] for k in ("minimum", "maximum", "minLength", "maxLength", "pattern", "maxItems", "minItems") if k in shape},
                              "serialization": "always emitted by Pydantic response_model (no exclude_none); null when unset"}
        else:
            rec["backend"] = None
        if af is not None:
            ak = android_kind(af["type"])
            rec["android"] = {"dto": a_dto_by_schema.get(name, {}).get("name", ""), "dtoId": a_dto_by_schema.get(name, {}).get("id", ""),
                              "kind": ak, "nullable": af["type"]["nullable"], "hasDefault": af["hasDefault"],
                              "enumWireValues": af["type"].get("wireValues")}
        else:
            rec["android"] = None
        rec["documentedContract"] = {"source": "contracts/openapi.yaml 0.11.0", "equalsGeneratedSchema": pages["contract"]["differences"] == []}
        rec["backendDtoId"] = b_dtos.get(name, {}).get("dtoId", "")
        rec["db"] = db_for(name, wire)
        rec["androidDomainMapper"] = a_dto_by_schema.get(name, {}).get("domainMappers", [])
        o = observed.get((name, wire))
        rec["runtime"] = {"observedInBackendResponses": o["seen"] if o else 0, "nonNull": o["nonNull"] if o else 0,
                          "null": o["null"] if o else 0, "samples": sorted(o["samples"]) if o else []}
        checks = {}
        if rec["backend"] and rec["android"]:
            b, a = rec["backend"], rec["android"]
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
        else:
            checks["presentBothSides"] = "FAIL"
        rec["checks"] = checks
        structural_ok = all(str(v).startswith("PASS") for v in checks.values())
        mms = mm_by_field.get((name, wire), [])
        rec["mismatchIds"] = [m["id"] for m in mms]
        rec["findingIds"] = sorted({f for m in mms for f in m["findingIds"] + m["relatedFindings"]})
        if not structural_ok:
            rec["status"] = "STRUCTURAL_MISMATCH"
        elif mms:
            rec["status"] = "SEMANTIC_MISMATCH"
        else:
            rec["status"] = "COMPATIBLE"
        fields.append(rec)

# ------------------------------------------------------------------ endpoint records
dec_by_op = collections.defaultdict(list)
for d in decode:
    dec_by_op[d["op"]].append(d)
rep_by_op = collections.defaultdict(list)
for r in replay:
    rep_by_op[r["operation"]].append(r)
page_by_op = {p["operation"]: p for p in pages["pages"]}

ops_sorted = sorted(desc["operations"], key=lambda o: (o["path"], o["method"]))
endpoints = []
contract_ids = {}
for i, o in enumerate(ops_sorted):
    cid = f"CONTRACT-{2500 + i}"
    key = f"{o['method']} {o['path']}"
    contract_ids[key] = cid
    op = op_spec(o["method"], o["path"]) or {}
    inv = api_by_key.get((o["method"], o["path"]), {})
    ar = areq_by_key.get((o["method"], o["path"]), {})
    bparams = {(p["in"], p["name"]): p for p in op.get("parameters", [])}
    aparams = {(p["in"], p["name"]): p for p in o["params"] if p["in"] != "multipart"}
    prm = []
    for k in sorted(set(bparams) | set(aparams)):
        bp, ap = bparams.get(k), aparams.get(k)
        bshape = resolve(bp["schema"])[0] if bp and "schema" in bp else {}
        entry = {"in": k[0], "name": k[1],
                 "android": {"kotlinType": ap["kotlinType"], "wireValues": ap.get("wireValues")} if ap else None,
                 "backend": {"required": bp.get("required", False), "type": type_of(bshape), "enum": bshape.get("enum"),
                             "constraints": {x: bshape[x] for x in ("minimum", "maximum", "minLength", "maxLength", "pattern", "maxItems") if x in bshape}} if bp else None}
        if bp and ap:
            st = "COMPATIBLE"
            if bshape.get("enum") and ap.get("wireValues") and set(bshape["enum"]) != set(ap["wireValues"]):
                st = "ENUM_MISMATCH"
        elif ap and not bp:
            st = "TRANSPORT_HEADER" if k[0] == "header" and k[1] in ("Range", "Authorization") else "ANDROID_ONLY"
        else:
            st = "BACKEND_ONLY (not sent by Android)"
        entry["status"] = st
        prm.append(entry)
    body_schema = None
    b = op.get("requestBody", {}).get("content", {})
    if "application/json" in b:
        body_schema = b["application/json"]["schema"].get("$ref", "").rsplit("/", 1)[-1]
    elif "multipart/form-data" in b:
        body_schema = "multipart/form-data"
    code, r = success(op)
    resp_schema = None
    if r:
        c = r.get("content", {})
        if "application/json" in c:
            s = c["application/json"]["schema"]
            resp_schema = s.get("$ref", "").rsplit("/", 1)[-1] or type_of(s)
        elif c:
            resp_schema = "binary:" + ",".join(c)
    issues = sorted({m["id"] for m in curated.MISMATCHES if key in m["endpoints"]})
    finding_refs = sorted({f for m in curated.MISMATCHES if key in m["endpoints"] for f in m["findingIds"] + m["relatedFindings"]})
    dec = dec_by_op.get(key, [])
    outcomes = collections.Counter(d["outcome"] for d in dec)
    reps = rep_by_op.get(o["operation"], [])
    sec = op.get("security", [])
    rec = {
        "contractId": cid, "apiId": inv.get("id", ""), "androidOperation": o["operation"], "service": o["service"],
        "method": o["method"], "path": o["path"], "backendClassification": inv.get("classification", ""),
        "uiReached": ar.get("uiReached"), "screens": ar.get("screens", []),
        "auth": {"backend": inv.get("authentication", ""), "documented": "bearer" if any("BearerAuth" in x for x in sec) else ("optional bearer" if sec else "none"),
                 "androidClient": "auth/public client (no bearer, no refresh)" if o["service"] == "AuthService" else "API client (bearer when a session exists; single-flight refresh on 401 token_expired)"},
        "idempotency": {"android": o["idempotent"], "backendHeader": ("header", "Idempotency-Key") in bparams},
        "parameters": prm,
        "requestBody": {"android": (o["bodyDescriptor"] or {}).get("serialName") if o["bodyDescriptor"] else ("multipart" if any(p["in"] == "multipart" for p in o["params"]) else None),
                        "backend": body_schema},
        "response": {"successStatus": code, "android": (o["responseDescriptor"] or {}).get("serialName") or (o["responseDescriptor"] or {}).get("kind"),
                     "backend": resp_schema},
        "runtime": {"backendResponsesDecodedByAndroid": dict(outcomes),
                    "androidRequestReplay": [{"note": x["note"], "status": x["status"], "classification": x["classification"], "code": x["code"]} for x in reps],
                    "cursorRoundTrip": page_by_op.get(o["operation"])},
        "mismatchIds": issues, "findingIds": finding_refs,
    }
    structural = all(p["status"] in ("COMPATIBLE", "TRANSPORT_HEADER", "BACKEND_ONLY (not sent by Android)") for p in prm)
    structural &= (rec["requestBody"]["android"] or None) == (body_schema if body_schema != "multipart/form-data" else "multipart") or (body_schema is None and rec["requestBody"]["android"] is None)
    decode_fail = any(x in outcomes for x in ("DECODE_FAILED", "MAPPING_FAILED", "EXPECTED_JSON_BUT_NONE", "UNIT_BUT_BODY_PRESENT"))
    schema_rej = any(x["classification"] == "REQUEST_SCHEMA_REJECTED" for x in reps)
    pr = page_by_op.get(o["operation"])
    if not structural or decode_fail or schema_rej:
        status = "INCOMPATIBLE"
    elif (pr and pr.get("page2Status", 200) >= 500) or "CONTRACT-2703" in issues:
        status = "COMPATIBLE_PAGE_1_ONLY"
    elif issues:
        status = "COMPATIBLE_WITH_SEMANTIC_ISSUES"
    else:
        status = "COMPATIBLE"
    rec["structuralCheck"] = "PASS" if structural else "FAIL"
    rec["status"] = status
    rec["verification"] = ("RUNTIME VERIFIED" if (dec or reps) else "STATICALLY VERIFIED")
    endpoints.append(rec)

# ------------------------------------------------------------------ write deliverables
OUT.mkdir(parents=True, exist_ok=True)
FIX.mkdir(parents=True, exist_ok=True)
fs = collections.Counter(f["status"] for f in fields)
es = collections.Counter(e["status"] for e in endpoints)
matrix = {
    "agent": "E", "snapshotSha": SHA,
    "method": "Endpoint records join compiled Android Retrofit operations (TEST-2501) with the schema generated by the audited app (equal to contracts/openapi.yaml 0.11.0, TEST-2505) and Phase 1 IDs. Field records cover every property of every schema reachable from the 78 Android operations plus the error envelope, compared on wire name, type, nullability, requiredness and enum values; runtime columns come from real backend responses decoded by the real Android DTOs (TEST-2503) and Android-encoded requests replayed to the backend (TEST-2504). DB columns: name match against DATABASE_INVENTORY.json or a manual mapping (basis recorded).",
    "serialization": {
        "android": "kotlinx.serialization RovaJson: ignoreUnknownKeys=true, explicitNulls=true, encodeDefaults=false, coerceInputValues=false, isLenient=false; explicit @SerialName snake_case; WireEnum serializer maps unknown values to UNKNOWN; PatchField tri-state PATCH (android/core/network/.../RovaJson.kt:19-28, dto/WireEnum.kt, dto/PatchField.kt)",
        "backend": "Pydantic v2 ApiModel(from_attributes, populate_by_name) via FastAPI response_model; no aliases; Optional fields always emitted (null); datetimes UTC ISO 8601 with Z and microseconds; PATCH uses exclude_unset (backend/app/core/schemas.py:18-19)",
        "consequence": "A response field without a Kotlin default must be present; the backend always emits every declared field, so requiredness differences are safe in responses (verified at runtime).",
    },
    "counts": {"androidOperations": len(desc["operations"]), "comparedEndpoints": len(endpoints), "endpointStatus": dict(es),
               "fieldRecords": len(fields), "fieldStatus": dict(fs), "schemas": len({f['schema'] for f in fields})},
    "endpoints": endpoints, "fields": fields,
}
(OUT / "API_COMPATIBILITY_MATRIX.json").write_text(json.dumps(matrix, indent=1, default=list))

mism = {"agent": "E", "snapshotSha": SHA, "mismatches": []}
for m in curated.MISMATCHES:
    x = dict(m)
    x["fields"] = [f"{a}.{b}" for a, b in m["fields"]]
    x["endpointContractIds"] = [contract_ids[e] for e in m["endpoints"] if e in contract_ids]
    mism["mismatches"].append(x)
(OUT / "FIELD_LEVEL_MISMATCHES.json").write_text(json.dumps(mism, indent=1))

KEYS = ["id", "title", "affectedFeature", "affectedJourney", "layer", "severity", "confidence", "verificationStatus", "paths",
        "lineNumbers", "symbol", "expectedBehaviour", "observedBehaviour", "rootCause", "userImpact", "technicalImpact",
        "dataIntegrityImpact", "performanceImpact", "infraCostImpact", "dependencies", "recommendedResolution",
        "alternativeResolution", "recommendedOwner", "regressionTests", "acceptanceCriteria", "complexity", "blocksSeeding",
        "blocksIntegration", "blocksLaunch", "tags", "revisionHistory"]
for f in curated.FINDINGS:
    missing = [k for k in KEYS if k not in f]
    assert not missing, (f["id"], missing)
    for lp in f["lineNumbers"]:
        p = WT / lp["path"]
        assert p.is_file(), lp
        n = len(p.read_text(errors="replace").splitlines())
        assert 1 <= lp["start"] <= lp["end"] <= n, (lp, n)
(OUT / "CONTRACT_FINDINGS.json").write_text(json.dumps({"agent": "E", "snapshotSha": SHA,
    "verifiedPhase1Findings": curated.VERIFIED_PHASE1,
    "findings": [{k: f[k] for k in KEYS} for f in curated.FINDINGS]}, indent=1))

# ------------------------------------------------------------------ fixtures (synthetic, redacted, from real runs)
def pick(op, note=None, status=None):
    for c in caps["captures"]:
        if c["op"] == op and (note is None or c["note"] == note) and (status is None or c["status"] == status):
            return c
    return None


fixtures = {
    "crowd_conditions_all_states.json": pick("GET /api/v1/crowds/conditions", "all crowd states"),
    "explore_with_location.json": pick("GET /api/v1/explore", ""),
    "explore_no_location.json": pick("GET /api/v1/explore", "no location"),
    "explore_no_coverage.json": pick("GET /api/v1/explore", "no coverage"),
    "destination_detail_observed_crowd.json": pick("GET /api/v1/destinations/{destination_id}", "d1"),
    "destination_detail_provider_live.json": pick("GET /api/v1/destinations/{destination_id}", "d3"),
    "destination_detail_typical_only.json": pick("GET /api/v1/destinations/{destination_id}", "d4"),
    "destination_detail_no_data.json": pick("GET /api/v1/destinations/{destination_id}", "d9"),
    "destinations_page.json": pick("GET /api/v1/destinations", ""),
    "quiet_nearby_by_destination.json": pick("GET /api/v1/quiet-nearby", ""),
    "quiet_nearby_no_candidates.json": pick("GET /api/v1/quiet-nearby", "no candidates"),
    "search_results.json": pick("GET /api/v1/search", ""),
    "wishlist_since_with_tombstone.json": pick("GET /api/v1/wishlist", "since sync with tombstone"),
    "community_footprints.json": pick("GET /api/v1/footprints/community", ""),
    "local_awareness_feed.json": pick("GET /api/v1/local-awareness", ""),
    "typical_week.json": pick("GET /api/v1/crowds/typical-week", ""),
    "media_upload_pending.json": pick("POST /api/v1/media", ""),
    "environment_live.json": pick("GET /api/v1/environment"),
}
errors = [c for c in caps["captures"] if c["status"] >= 400]
for name, c in fixtures.items():
    if c is not None:
        (FIX / name).write_text(json.dumps({"source": "TEST-2502 real backend response (synthetic TEST fixtures, redacted)",
                                            "op": c["op"], "note": c["note"], "status": c["status"],
                                            "headers": c["headers"], "body": c["response"]}, indent=1))
(FIX / "error_envelopes.json").write_text(json.dumps({"source": "TEST-2502; Android mapping from TEST-2508",
    "cases": [{"op": c["op"], "note": c["note"], "status": c["status"], "headers": c["headers"], "body": c["response"],
               "androidRovaError": next((d.get("rovaError") for d in decode if d["op"] == c["op"] and d["note"] == c["note"] and d["status"] == c["status"]), None)}
              for c in errors]}, indent=1))
(FIX / "android_requests.json").write_text(json.dumps({"source": "TEST-2504 input: requests encoded by the compiled Android client (placeholders replaced at replay)",
                                                       "requests": areq}, indent=1))
(FIX / "android_request_replay_results.json").write_text(json.dumps({"source": "TEST-2504", "results": replay}, indent=1))
(FIX / "decode_results.json").write_text(json.dumps({"source": "TEST-2503", "results": decode}, indent=1))

# ------------------------------------------------------------------ IDs and counts
issued = [{"id": e["contractId"], "type": "CONTRACT", "name": f"{e['method']} {e['path']} ({e['androidOperation']})",
           "sourcePath": "android/core/network/src/main/kotlin/com/rova/core/network/service/Services.kt"} for e in endpoints]
issued += [{"id": m["id"], "type": "CONTRACT", "name": m["title"], "sourcePath": "docs/audit/full-stack-integration/05-contracts/FIELD_LEVEL_MISMATCHES.json"} for m in curated.MISMATCHES]
issued += [{"id": f["id"], "type": "FINDING", "name": f["title"], "sourcePath": f["paths"][0]} for f in curated.FINDINGS]
issued += [{"id": f"TEST-{n}", "type": "TEST", "name": t, "sourcePath": ".agents/tasks/rova-full-stack-audit/tests/E.json"} for n, t in [
    (2500, "Android :core:network unit tests on plain Kotlin/JVM"), (2501, "Android DTO descriptor and Retrofit dump"),
    (2502, "Backend response capture"), (2503, "Backend payloads decoded by Android DTOs and mappers"),
    (2504, "Android requests replayed to backend"), (2505, "Documented contract vs generated schema"),
    (2506, "Cursor round trip"), (2507, "Crowd state semantics"), (2508, "Error envelope mapping"),
    (2509, "Android UI rendering of contract fields on device")]]
(T / "E" / "NEW_IDS.json").write_text(json.dumps({"agent": "E", "issued": issued}, indent=1))

counts = {
    "endpoints": dict(es), "comparedEndpoints": len(endpoints), "fieldRecords": len(fields), "fieldStatus": dict(fs),
    "schemas": matrix["counts"]["schemas"], "mismatches": len(curated.MISMATCHES),
    "mismatchesBySeverity": dict(collections.Counter(m["severity"] for m in curated.MISMATCHES)),
    "findingsBySeverity": dict(collections.Counter(f["severity"] for f in curated.FINDINGS)),
    "decodeOutcomes": dict(collections.Counter(d["outcome"] for d in decode)),
    "replay": dict(collections.Counter(r["classification"] for r in replay)), "replayTotal": len(replay),
    "captures": len(caps["captures"]), "backendRoutes": len(api_inv["endpoints"]),
    "unusedBackendRoutes": len([e for e in api_inv["endpoints"] if (e["method"], e["path"]) not in {(o["method"], o["path"]) for o in desc["operations"]}]),
    "androidNotReached": a_req["summary"]["declaredButNotReached"],
    "structuralFieldFailures": [f["fieldKey"] for f in fields if f["status"] == "STRUCTURAL_MISMATCH"],
    "fieldsNeverObserved": len([f for f in fields if f["runtime"]["observedInBackendResponses"] == 0 and "response" in f["direction"]]),
}
(T / "E" / "counts.json").write_text(json.dumps(counts, indent=1))
print(json.dumps(counts, indent=1)[:3000])
