#!/usr/bin/env python3
"""Agent A (audit only): derive Android API requirements and DTO contracts from Kotlin source.

Reads android/core/network sources and writes API_REQUIREMENTS.json and
EXPECTED_DATA_CONTRACTS.json. Static parsing only; nothing is compiled or executed.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
NET = ROOT / "android/core/network/src/main/kotlin/com/rova/core/network"
OUT = ROOT / "docs/audit/full-stack-integration/01-frontend"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"


def rel(p: Path) -> str:
    return str(p.relative_to(ROOT))


def line_of(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def split_top(s: str):
    parts, depth, cur = [], 0, []
    in_str = False
    for ch in s:
        if ch == '"':
            in_str = not in_str
        if not in_str:
            if ch in "(<{[":
                depth += 1
            elif ch in ")>}]":
                depth -= 1
            elif ch == "," and depth == 0:
                parts.append("".join(cur))
                cur = []
                continue
        cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def strip_comments(s: str) -> str:
    # Replace comments with blanks, keeping newlines so line numbers stay correct.
    s = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), s, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", lambda m: " " * len(m.group()), s)


def paren_block(text: str, open_index: int):
    depth = 0
    for i in range(open_index, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[open_index + 1 : i], i
    raise ValueError("unbalanced")


# ---------------------------------------------------------------- DTOs and enums
dtos, enums = {}, {}
for f in sorted(p for p in (NET / "dto").glob("*.kt") if p.name not in ("PatchField.kt", "WireEnum.kt")):
    raw = f.read_text()
    text = strip_comments(raw)
    for m in re.finditer(r"enum class (\w+)\s*\(override val wire: String\)\s*:\s*WireEnum\s*\{(.*?);", text, re.S):
        values = re.findall(r'\b([A-Z0-9_]+)\(\s*(?:"([^"]*)"|UNKNOWN_WIRE)\s*\)', m.group(2))
        enums[m.group(1)] = {
            "wireValues": [w for n, w in values if n != "UNKNOWN"],
            "unknownHandling": "any other string decodes to UNKNOWN; UNKNOWN cannot be encoded",
            "path": rel(f),
            "line": line_of(text, m.start()),
        }
    for m in re.finditer(r"data class (\w+)\s*(?:<[^>]*>)?\s*\(", text):
        name = m.group(1)
        body, end = paren_block(text, m.end() - 1)
        head = text[max(0, m.start() - 250) : m.start()]
        schema = re.findall(r'@SerialName\("([^"]+)"\)\s*$', head.rstrip())
        fields = []
        for p in split_top(body):
            fm = re.search(r"\b(?:override\s+)?va[lr]\s+(\w+)\s*:\s*(.+)$", p, re.S)
            if not fm:
                continue
            kname, rest = fm.group(1), fm.group(2).strip()
            sn = re.search(r'@SerialName\("([^"]+)"\)', p)
            default = None
            depth = 0
            for i, ch in enumerate(rest):
                if ch in "<(":
                    depth += 1
                elif ch in ">)":
                    depth -= 1
                elif ch == "=" and depth == 0:
                    rest, default = rest[:i].strip(), rest[i + 1 :].strip()
                    break
            ktype = " ".join(rest.split())
            nullable = ktype.endswith("?")
            patch = ktype.startswith("PatchField<")
            fields.append({
                "kotlinName": kname,
                "wireName": sn.group(1) if sn else kname,
                "kotlinType": ktype,
                "nullable": nullable,
                "default": default,
                "requiredInResponse": default is None,
                "tristatePatch": patch,
            })
        dtos[name] = {
            "schemaName": schema[0] if schema else None,
            "path": rel(f),
            "line": line_of(text, m.start()),
            "endLine": line_of(text, end),
            "fields": fields,
        }

# ---------------------------------------------------------------- services
svc_path = NET / "service/Services.kt"
svc = strip_comments(svc_path.read_text())
AUTH_CLIENT = {"AuthService", "EnvironmentService", "GeofenceService"}
ops = []
for im in re.finditer(r"interface (\w+Service) \{", svc):
    iname = im.group(1)
    start = im.end()
    depth, i = 1, start
    while depth:
        depth += {"{": 1, "}": -1}.get(svc[i], 0)
        i += 1
    block, offset = svc[start : i - 1], start
    for fm in re.finditer(r"suspend fun (\w+)\s*\(", block):
        fn = fm.group(1)
        params, end = paren_block(block, fm.end() - 1)
        prev = block.rfind("suspend fun ", 0, fm.start())
        prev_end = 0
        if prev >= 0:
            pm = re.compile(r"suspend fun \w+\s*\(").match(block, prev)
            _, pe = paren_block(block, pm.end() - 1)
            prev_end = block.find("\n", pe)
        annos = block[prev_end : fm.start()]
        http = re.search(r'@(GET|POST|PUT|PATCH|DELETE)\("([^"]+)"\)', annos)
        if not http:
            h = re.search(r'@HTTP\(method = "(\w+)", path = "([^"]+)"', annos)
            method, path = h.group(1), h.group(2)
        else:
            method, path = http.group(1), http.group(2)
        ret = re.match(r"\s*:\s*Response<(.+?)>\s*(?:\n|$)", block[end + 1 :])
        ret = ret.group(1) if ret else "?"
        path_p, query, headers, body, parts = [], [], [], None, []
        for p in split_top(params):
            kt = p.split(":", 1)[1].strip() if ":" in p else "?"
            default = None
            if "=" in kt:
                kt, default = [x.strip() for x in kt.rsplit("=", 1)]
            am = re.search(r'@(Path|Query|Header|Part)\(\s*"?([\w\-.]+|RovaHeaders\.\w+)"?\s*\)', p)
            name = re.search(r"(\w+)\s*:", p)
            name = name.group(1) if name else "?"
            if "@Body" in p:
                body = kt
            elif am:
                kind, wire = am.group(1), am.group(2)
                wire = {"RovaHeaders.IDEMPOTENCY_KEY": "Idempotency-Key", "RovaHeaders.RANGE": "Range"}.get(wire, wire)
                entry = {"name": wire, "kotlinName": name, "type": kt, "optional": kt.endswith("?") or default is not None}
                {"Path": path_p, "Query": query, "Header": headers, "Part": parts}[kind].append(entry)
            elif "@Part" in p:
                parts.append({"name": name, "type": kt})
        ops.append({
            "method": method,
            "path": path,
            "operation": fn,
            "service": iname,
            "httpClient": "auth/public (no bearer token, no refresh)" if iname in AUTH_CLIENT else "api (bearer when signed in, single-flight refresh on 401)",
            "multipart": "@Multipart" in annos,
            "idempotencyKey": "@Idempotent" in annos,
            "pathParams": path_p,
            "queryParams": query,
            "headerParams": headers,
            "requestBody": body,
            "multipartParts": parts,
            "responseType": ret,
            "source": {"path": rel(svc_path), "line": line_of(svc, offset + fm.start())},
        })


def type_names(t: str):
    return re.findall(r"\w+", t or "")


def closure(seeds):
    seen, todo = [], list(seeds)
    while todo:
        n = todo.pop(0)
        if n in seen or (n not in dtos and n not in enums):
            continue
        seen.append(n)
        for fl in dtos.get(n, {}).get("fields", []):
            todo.extend(type_names(fl["kotlinType"]))
    return seen


json.dump({"ops": ops, "dtoNames": sorted(dtos), "enumNames": sorted(enums)}, sys.stdout) if "--debug" in sys.argv else None

# ---------------------------------------------------------------- manual annotations
# consumer, UI reach, caching and refresh behaviour were traced by hand in the Android source.
NC = "network only; not cached"
ANNOT = json.loads((Path(__file__).parent / "api_annotations.json").read_text())

GLOBAL = {
    "baseUrl": {
        "config": "AppConfig.apiBaseUrl: live = rova.api.baseUrl.{debug|staging|release}; demo = rova.api.baseUrl.demo (default http://127.0.0.1:8000)",
        "resolution": "ApiBaseUrl.resolve: host root only; optional /api/v1 suffix removed; https required unless DEBUG; unset -> every call returns NotConfigured('api') without I/O",
        "sources": ["android/app/src/main/kotlin/com/rova/app/di/AppConfigModule.kt:31", "android/core/network/src/main/kotlin/com/rova/core/network/ApiBaseUrl.kt:23"],
    },
    "standardHeaders": ["User-Agent", "X-Request-ID", "Idempotency-Key (@Idempotent operations only; reused on retry)", "Authorization: Bearer (API client, when a token exists, including public endpoints)"],
    "timeouts": {"connectSeconds": 15, "readSeconds": 30, "writeSeconds": 30, "callSeconds": 60},
    "httpCache": "none: OkHttp clients are built without .cache(); no ETag handling except the geofence-cell if-none-match header",
    "redirects": "disabled",
    "serialization": {
        "library": "kotlinx.serialization (Json) via Retrofit converter; RovaJson.instance",
        "config": {"ignoreUnknownKeys": True, "explicitNulls": True, "encodeDefaults": False, "coerceInputValues": False, "isLenient": False, "allowSpecialFloatingPointValues": False},
        "naming": "explicit @SerialName snake_case on DTO properties (a few single-word properties use the Kotlin name, which equals the wire name). No naming strategy. Snake/camel differences are mapped, not defects.",
        "consequence": "A response property without a Kotlin default is REQUIRED: if the server omits it (even when nullable) decoding fails and the whole call returns RovaError.Unknown.",
        "source": "android/core/network/src/main/kotlin/com/rova/core/network/RovaJson.kt:19",
    },
    "errorContract": {
        "bodies": ["ErrorResponse{code,message,request_id,field_errors?}", "FastAPI {detail:[{loc,msg,type}]}"],
        "mapping": {"IOException": "Offline", "400/409/422": "Validation", "401 invalid_id_token|id_token_expired|id_token_replayed": "Forbidden", "other 401": "SessionExpired (after one refresh)", "403": "Forbidden(code)", "404": "NotFound", "429": "RateLimited(Retry-After)", "503 *_not_configured": "NotConfigured", "other": "Server(status)", "undecodable body": "Unknown"},
        "source": "android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt:56",
    },
    "cacheFallback": "CachedReads is network-first: a cached copy is returned only after Offline, 429 or 5xx (marked stale). 403/404 delete the cached copy. Retention 7 days. Exceptions that show cache first: GET /destinations/{id} (observeDestination), wishlist and notification tables, profile observe, crowd-alert list.",
    "units": {"distance": "metres (distance_m, radius_m); UI shows km", "coordinates": "WGS84 lat/lon named fields; bbox = min_lon,min_lat,max_lon,max_lat; device coordinates rounded to 3 dp for discovery queries only", "timestamps": "ISO 8601 parsed with Instant/OffsetDateTime; unparseable optional values become null", "openingHoursDay": "0 = Monday", "money": "amount_minor integer + ISO 4217"},
}

api_entries = []
for o in ops:
    key = f"{o['method']} {o['path']}"
    ann = ANNOT.get(key)
    if ann is None:
        raise SystemExit(f"missing annotation: {key}")
    reqs = closure(type_names(o["requestBody"]))
    resps = closure(type_names(o["responseType"]))
    api_entries.append({"key": key, **o, **ann,
                        "requestDtos": reqs, "responseDtos": resps})
extra = set(ANNOT) - {e["key"] for e in api_entries}
if extra:
    raise SystemExit(f"annotations without operation: {extra}")

non_retrofit = [
    {"key": "GET {photo.url | photo.thumbnail_url | photo_url | primary_photo_url}", "consumer": "Coil ImageLoader (RovaApplication.newImageLoader) on the base OkHttp client",
     "auth": "none: the bearer token is never sent", "uiReached": True,
     "expects": "absolute http(s) URL fetchable anonymously; relative URLs are not resolved",
     "source": "android/app/src/main/kotlin/com/rova/app/RovaApplication.kt:39"},
    {"key": "GET {manifest.assets[].url}", "consumer": "PackageDownloader (:core:maps) on the base client; Range resume; sha256 verified",
     "auth": "none (signed URL)", "uiReached": True, "expects": "signed URL with url_expires_at, size_bytes, sha256",
     "source": "android/core/maps/src/main/kotlin/com/rova/core/maps/offline/PackageDownloader.kt:1"},
    {"key": "GET {rova.maps.styleUrl}", "consumer": "MapLibre", "auth": "key inside the configured URL", "uiReached": True,
     "expects": "MapLibre style JSON; unset -> 'not configured' unless an offline package covers the point",
     "source": "android/core/maps/src/main/kotlin/com/rova/core/maps/style/MapStyleResolver.kt:1"},
]

doc = {
    "agent": "A", "snapshotSha": SHA,
    "method": "Static parse of Services.kt and dto/*.kt plus hand-traced consumer annotations. Nothing was compiled or run (no Android SDK).",
    "global": GLOBAL,
    "summary": {
        "retrofitOperations": len(api_entries),
        "reachedByProductionUiOrBackground": sum(1 for e in api_entries if e["uiReached"]),
        "declaredButNotReached": sorted(e["key"] for e in api_entries if not e["uiReached"]),
    },
    "apiRequirements": api_entries,
    "nonRetrofitRequests": non_retrofit,
}
(OUT / "API_REQUIREMENTS.json").write_text(json.dumps(doc, indent=1) + "\n")

# ---------------------------------------------------------------- data contracts
used_in = {}
for e in api_entries:
    for n in e["requestDtos"]:
        used_in.setdefault(n, {"request": [], "response": []})["request"].append(e["key"])
    for n in e["responseDtos"]:
        used_in.setdefault(n, {"request": [], "response": []})["response"].append(e["key"])

mappers = {f: f.read_text() for f in (NET / "mapper").glob("*.kt")}
ids, issued, n = {}, [], 500
for name in sorted(dtos) + sorted(enums):
    ids[name] = f"DTO-{n}"
    n += 1
contracts = []
for name in sorted(dtos):
    d = dtos[name]
    contracts.append({
        "id": ids[name], "name": name, "kind": "object", "schemaName": d["schemaName"],
        "path": d["path"], "lineNumbers": [d["line"], d["endLine"]],
        "usedInRequests": used_in.get(name, {}).get("request", []),
        "usedInResponses": used_in.get(name, {}).get("response", []),
        "domainMappers": sorted(rel(f) for f, t in mappers.items() if re.search(rf"\b{name}\b", t)),
        "fields": d["fields"],
    })
    issued.append({"id": ids[name], "type": "DTO", "name": name, "sourcePath": f"{d['path']}:{d['line']}"})
for name in sorted(enums):
    e = enums[name]
    contracts.append({"id": ids[name], "name": name, "kind": "enum", "path": e["path"], "lineNumbers": [e["line"], e["line"]],
                      "wireValues": e["wireValues"], "unknownHandling": e["unknownHandling"]})
    issued.append({"id": ids[name], "type": "DTO", "name": name, "sourcePath": f"{e['path']}:{e['line']}"})

SEMANTICS = json.loads((Path(__file__).parent / "semantics.json").read_text())
(OUT / "EXPECTED_DATA_CONTRACTS.json").write_text(json.dumps({
    "agent": "A", "snapshotSha": SHA,
    "method": "Static parse of android/core/network/.../dto. requiredInResponse = no Kotlin default (RovaJson explicitNulls=true).",
    "serialization": GLOBAL["serialization"],
    "domainSemantics": SEMANTICS,
    "counts": {"objects": len(dtos), "enums": len(enums)},
    "contracts": contracts,
}, indent=1) + "\n")

(ROOT / ".agents/tasks/rova-full-stack-audit/A/dto_ids.json").write_text(json.dumps(issued))
print(len(api_entries), "operations;", len(dtos), "objects;", len(enums), "enums")
