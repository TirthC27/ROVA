"""Agent E: renders API_COMPATIBILITY_MATRIX.md from API_COMPATIBILITY_MATRIX.json (audit artefact)."""

import collections
import json
from pathlib import Path

AUD = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration")
m = json.loads((AUD / "05-contracts/API_COMPATIBILITY_MATRIX.json").read_text())
mm = {x["id"]: x for x in json.loads((AUD / "05-contracts/FIELD_LEVEL_MISMATCHES.json").read_text())["mismatches"]}
E, F = m["endpoints"], m["fields"]
es = collections.Counter(e["status"] for e in E)
fs = collections.Counter(f["status"] for f in F)
never = [f["fieldKey"] for f in F if f["runtime"]["observedInBackendResponses"] == 0 and "response" in f["direction"]]


def rt(e):
    d = e["runtime"]["backendResponsesDecodedByAndroid"]
    parts = []
    ok = d.get("DECODED_AND_MAPPED", 0) + d.get("NO_CONTENT_OK", 0) + d.get("BINARY_OK", 0) + d.get("NOT_MODIFIED_HANDLED_BY_CONSUMER", 0)
    if ok:
        parts.append(f"{ok} decoded")
    if d.get("ERROR_MAPPED"):
        parts.append(f"{d['ERROR_MAPPED']} errors mapped")
    bad = sum(v for k, v in d.items() if k in ("DECODE_FAILED", "MAPPING_FAILED", "EXPECTED_JSON_BUT_NONE", "UNIT_BUT_BODY_PRESENT"))
    if bad:
        parts.append(f"**{bad} failed**")
    return ", ".join(parts) or "none"


def rp(e):
    return "; ".join(f"{r['status']}{' ' + r['code'] if r['code'] else ''}" for r in e["runtime"]["androidRequestReplay"]) or "not replayed"


rows = []
for e in E:
    issues = ", ".join(e["mismatchIds"]) or "-"
    cr = e["runtime"]["cursorRoundTrip"]
    crs = f" page 2: {cr.get('page2Status')}" if cr and cr.get("page2Status") else ""
    rows.append(f"| {e['contractId']} | {e['apiId']} | `{e['method']} {e['path']}` | `{e['androidOperation']}` | "
                f"{'yes' if e['uiReached'] else 'no'} | {e['auth']['backend']} | {e['structuralCheck']} | {rt(e)} | {rp(e)}{crs} | "
                f"{e['status']} | {issues} |")

by_schema = collections.defaultdict(list)
for f in F:
    by_schema[f["schema"]].append(f)

md = f"""# API compatibility matrix (Agent E, Phase 2)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. The machine-readable version is [`API_COMPATIBILITY_MATRIX.json`](API_COMPATIBILITY_MATRIX.json). It holds one record per endpoint contract and one record per material contract field.

The Android side is the 78 Retrofit operations of `android/core/network/.../service/Services.kt`. These are every app-facing operation, as the repository's own conformance test also asserts. The backend side is the schema the audited app generates, which equals `contracts/openapi.yaml` 0.11.0 with 0 differences (TEST-2505).

## 1. How this was compared

1. **Serializer configuration, evaluated before any comparison.**
   - **Android.** `RovaJson` is kotlinx.serialization with these settings: `ignoreUnknownKeys=true`, `explicitNulls=true`, `encodeDefaults=false`, `coerceInputValues=false`, `isLenient=false` (`android/core/network/src/main/kotlin/com/rova/core/network/RovaJson.kt:19-28`).
     - Wire names use explicit `@SerialName` in snake_case.
     - Enums use `WireEnumSerializer`, so an unknown value becomes `UNKNOWN` and is never coerced (`dto/WireEnum.kt`).
     - PATCH bodies use `PatchField`: an absent field is omitted and an explicit `null` is sent as null (`dto/PatchField.kt`).
   - **Backend.** Pydantic v2 `ApiModel(from_attributes=True, populate_by_name=True)` through the FastAPI `response_model` (`backend/app/core/schemas.py:18-19`).
     - There are no aliases. Every declared field is emitted, with null when unset (no `exclude_none`).
     - Datetimes are UTC ISO 8601 with `Z` and microseconds. PATCH handlers use `exclude_unset`.
   - **Consequence.** Snake_case versus camelCase is mapped explicitly, so it is never a mismatch. A response field without a Kotlin default is required on Android. This is safe because the backend always emits it, which the runtime run confirmed.
2. **Structure.** Compiled Android descriptors (TEST-2501) were compared with the generated schema for every field. The checks were name, type, nullability, requiredness against default, and enum wire values. The repository's own `ContractConformanceTest` and `ResponseDecodingTest` also passed on JVM (TEST-2500, 59/59).
3. **Runtime, backend to Android.** 144 real backend responses (TEST-2502, synthetic fixtures) were parsed with the real DTOs and run through the production mappers (TEST-2503).
4. **Runtime, Android to backend.** The 85 requests the compiled Android client encodes for the 78 operations were replayed against the real backend (TEST-2504).
5. **Semantics.** DB representation, Android domain mapping and display were reviewed for material fields: crowd, photos and URLs, pagination, consent and disclosure versions, and errors. The results are recorded in [`FIELD_LEVEL_MISMATCHES.json`](FIELD_LEVEL_MISMATCHES.json).

## 2. Results

| Measure | Count |
|---|---|
| Compared endpoints (Android operations joined with backend routes) | {len(E)} |
| Android operations with no backend route | 0 |
| Endpoint status COMPATIBLE | {es['COMPATIBLE']} |
| Endpoint status COMPATIBLE_WITH_SEMANTIC_ISSUES | {es['COMPATIBLE_WITH_SEMANTIC_ISSUES']} |
| Endpoint status COMPATIBLE_PAGE_1_ONLY (page 2 returns 500, FINDING-1000) | {es['COMPATIBLE_PAGE_1_ONLY']} |
| Endpoint status INCOMPATIBLE (structure, decode or request rejected) | {es.get('INCOMPATIBLE', 0)} |
| Field records (schemas reachable from the 78 operations + error envelope) | {len(F)} in {len(by_schema)} schemas |
| Field records COMPATIBLE | {fs['COMPATIBLE']} |
| Field records with a semantic mismatch | {fs['SEMANTIC_MISMATCH']} |
| Field records with a structural mismatch (name, type, nullability, requiredness, enum) | {fs.get('STRUCTURAL_MISMATCH', 0)} |
| Field-level mismatch records (`FIELD_LEVEL_MISMATCHES.json`) | {len(mm)} |
| Backend responses decoded and mapped / failures | 95 / 0 |
| Android requests accepted / schema-rejected / refused by a business rule | 81 / 0 / 4 (1 is a mismatch: CONTRACT-2701) |

**Verdict on the wire contract.** No structural incompatibility exists between the Android client and the backend at `21b66d1`. Every success payload the backend produced decodes and maps. Every Android-encoded request passes request-schema validation; one is refused on a value (CONTRACT-2701).

The material problems are semantic or operational:

- Cursor page 2 fails on four lists (FINDING-1000). TEST-2506 reproduced it independently for wishlist, my footprints and notifications.
- Quiet alternatives carry no photo attribution (FINDING-2500).
- Absolute URLs depend on an unchecked base-URL setting (FINDING-2502).
- The consent and disclosure versions are placeholders (FINDING-503, FINDING-2501).
- Crowd invariants are undocumented (FINDING-2503).
- Some error codes are dropped in the Android mapping (FINDING-2504).
- Documentation drifts from the implementation (FINDING-1020, FINDING-2505, FINDING-2507).
- There is no runtime check of the contract version (FINDING-2506).

## 3. Endpoint matrix

Column meanings:

- **UI**: the operation is reached from a production screen or background path (Agent A).
- **Structure**: every parameter and the body and response schemas match.
- **Decode**: real backend responses parsed by the Android DTOs and mappers.
- **Replay**: the HTTP status of the Android-encoded request against the backend.

| Contract | API | Operation | Android method | UI | Auth (backend) | Structure | Decode (TEST-2503) | Replay (TEST-2504/2506) | Status | Mismatches |
|---|---|---|---|---|---|---|---|---|---|---|
""" + "\n".join(rows) + f"""

## 4. Field records by schema

Each row counts the field records of one schema. The details, including backend type, nullability and default, the Android kind and default, the DB table and column, the mapper and the runtime observations, are in the JSON.

| Schema | Fields | Compatible | Semantic mismatch | Observed in backend responses | Mismatch IDs |
|---|---|---|---|---|---|
""" + "\n".join(
    f"| `{s}` | {len(v)} | {sum(1 for f in v if f['status'] == 'COMPATIBLE')} | {sum(1 for f in v if f['status'] == 'SEMANTIC_MISMATCH')} | "
    f"{sum(1 for f in v if f['runtime']['observedInBackendResponses'] > 0)} | {', '.join(sorted({i for f in v for i in f['mismatchIds']})) or '-'} |"
    for s, v in sorted(by_schema.items())) + f"""

## 5. Mismatch summary

| ID | Severity | Kind | Title | Findings |
|---|---|---|---|---|
""" + "\n".join(f"| {x['id']} | {x['severity']} | {x['kind']} | {x['title']} | {', '.join(x['findingIds'] + x['relatedFindings'])} |" for x in mm.values()) + f"""

## 6. Checks section 15 asks for, and where each is answered

| Check | Result |
|---|---|
| Methods, prefixes, versions, base URLs | 78/78 method+path pairs identical. Android base URL is the host root with absolute `/api/v1/...` paths (`ApiBaseUrl.kt`); backend prefix `/api/v1` (`main.py:32`); contract 0.11.0 on both sides |
| Auth headers | Bearer on the API client when a session exists; the 3 public auth calls use the client without a token. 10 optional-auth operations are documented as bearer-required (CONTRACT-2710) |
| Content types | JSON everywhere except multipart `POST /media` (Android `createFormData("file", ...)` + `purpose` part; replay 201) and binary `GET /media/{{id}}`, `GET /maps/files/{{token}}` (206 with Range) |
| Query parameter naming, required/optional | Every parameter matched by name and location; repeated `destination_id` and `category` lists accepted (replay 200) |
| JSON naming, aliases | Explicit `@SerialName` = backend field names; no backend aliases on app-facing models |
| Types, integer ranges, floats, booleans | All field types compatible; integer enums (`VoteRequest.value`, `LocalAwarenessVotes.my_vote` = -1/1) are Kotlin `Int` |
| Nullability, missing fields, defaults | Kotlin nullability equals schema nullability for all {len(F)} records; the backend emits all declared fields, so the absence of Kotlin defaults is safe |
| Nested objects, arrays, empty arrays and objects | Empty Explore, quiet-nearby, local-awareness and community lists decoded (fixtures `explore_no_location`, `quiet_nearby_no_candidates`) |
| Unknown fields, unknown enums, enum casing | `ignoreUnknownKeys`; `WireEnum` → UNKNOWN; casing identical (lower snake case, `IN`/`INTL` markets) |
| UUIDs | Strings on Android; malformed path UUID → 422 `validation_failed` → `Validation` |
| Timestamps, UTC, local time | 0 unparseable timestamps in 95 decoded payloads; local `HH:MM` strings for hours and typical openings with `timezone`; weekday 0 = Monday on both sides (`DestinationScreen.kt:442-443` uses `DayOfWeek.entries`) |
| Currency | `Money{{amount_minor:int, currency}}` → `Long` + ISO 4217 |
| Distance units, coordinate order | Metres everywhere; `{{lat,lon}}` objects; `bbox = min_lon,min_lat,max_lon,max_lat` on both sides (`core/geo.py:43-55`, `CommonMappers.kt:228`). `distance_m` on detail is null (FINDING-1029). `distance_unit=mi` is stored but no Android screen uses it |
| Image URL formats, relative or absolute | Destination photos are absolute external URLs; user photos and local map files are absolute URLs built from `api_base_url` (CONTRACT-2702); quiet alternatives have an uncredited bare URL (CONTRACT-2700) |
| Pagination cursors, page numbering, limits | Opaque cursors, no page numbers; limits clamped on Android to the contract maxima (`Pagination.kt:24-38`); page 2 broken on 4 lists (CONTRACT-2703) |
| Error payloads, status codes, no-content, validation errors, rate limits | See [`ERROR_CONTRACT_AUDIT.md`](ERROR_CONTRACT_AUDIT.md) |

## 7. Verification gaps

- **Response fields never present in any capture:** {len(never)}. These are structurally compared only, and runtime-unverified: {', '.join('`' + x + '`' for x in never)}. They are mostly nested items of empty lists, such as prediction windows, ledger entries and OSM references.
- **Android rendering:** UI rendering of every field was not run (TEST-2509 BLOCKED). The Android side was compiled and run on a plain JVM, not through AGP. Two Hilt or Android wiring files were excluded: `di/NetworkModule.kt` and `common/network/ConnectivityMonitor.kt`.
- **Production configuration:** the backend ran in the test configuration, with `ROVA_API_BASE_URL=http://test` and a test location disclosure version. Production values are unknown (FINDING-1018).
"""
(AUD / "05-contracts/API_COMPATIBILITY_MATRIX.md").write_text(md)
print(len(md))
