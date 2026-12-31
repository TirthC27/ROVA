"""Agent E audit harness. NOT an application test.

1. Documented contract vs implementation: contracts/openapi.yaml (0.11.0) parsed and compared with the schema the
   audited app generates (app.openapi()).
2. Cursor contract: for each cursor-paginated operation the Android client pages through (collectAllPages), request
   page 1 with a small limit and send `next_cursor` back unchanged, as the Android client does.
Output: $AUDIT_TMP/E/pages_and_contract.json
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import yaml

from tests import factories as f
from tests.conftest import sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "E" / os.environ["AUDIT_LABEL"] / "pages_and_contract.json"  # Investigation C: one file per ref


def diff(a, b, path="$", out=None, limit=40):
    out = [] if out is None else out
    if len(out) >= limit:
        return out
    if type(a) is not type(b):
        out.append(f"{path}: type {type(a).__name__} != {type(b).__name__}")
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: only in {'yaml' if k in a else 'app'}")
            else:
                diff(a[k], b[k], f"{path}.{k}", out, limit)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"{path}: list length {len(a)} != {len(b)}")
        for i, (x, y) in enumerate(zip(a, b)):
            diff(x, y, f"{path}[{i}]", out, limit)
    elif a != b:
        out.append(f"{path}: {str(a)[:60]!r} != {str(b)[:60]!r}")
    return out


async def test_pages_and_contract(session):
    from app.main import app

    src = Path(os.environ["AUDIT_SRC"])
    documented = yaml.safe_load((src / "contracts" / "openapi.yaml").read_text())
    generated = json.loads(json.dumps(app.openapi()))
    contract = {"documentedVersion": documented["info"]["version"], "generatedVersion": generated["info"]["version"],
                "differences": diff(documented, generated)}

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    pages = []
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        P = "/api/v1"
        COLA = (15.0469, 73.9750)
        place = await f.place(session, "South Goa", *COLA,
                              boundary_wkt="MULTIPOLYGON(((73.8 14.9,74.2 14.9,74.2 15.3,73.8 15.3,73.8 14.9)))")
        dests = []
        for i in range(4):
            dests.append(await f.destination(session, f"Beach {i}", COLA[0] + i * 0.001, COLA[1] + i * 0.001,
                                             place_id=place))
        u = await sign_in(c, "pages-user", name="Pages")
        o = await sign_in(c, "pages-other", name="Other")
        H, O = u["headers"], o["headers"]
        for who in (H, O):
            await c.put(f"{P}/me/consents/community_sharing", headers=who, json={"granted": True, "policy_version": "t"})
        for d in dests:
            await c.put(f"{P}/wishlist/{d}", headers=H)
        for i, d in enumerate(dests[:3]):
            lat = COLA[0] + i * 0.001
            lon = COLA[1] + i * 0.001
            await c.post(f"{P}/footprints", headers=H, json={
                "destination_id": str(d), "current_lat": lat, "current_lon": lon, "accuracy_m": 10,
                "observed_at": datetime.now(UTC).isoformat(), "share_with_community": True})
            await c.post(f"{P}/local-awareness", headers=O, json={
                "category": "food", "title": f"TEST tip {i}", "body": "TEST body", "location_label": "Cola",
                "lat": lat, "lon": lon, "current_lat": lat, "current_lon": lon, "current_accuracy_m": 20})
        for i in range(3):
            await f.raw(session, "insert into notifications (id,user_id,type,title,body,data,deep_link,dedupe_key) "
                        "values (gen_random_uuid(),:u,'crowd_alert','T','B','{}'::jsonb,'rova://notifications',:k)",
                        u=uuid.UUID(u["user"]["id"]), k=f"p{i}")
        await session.commit()
        ll = {"lat": COLA[0], "lon": COLA[1]}
        cases = [
            ("getWishlist", f"{P}/wishlist", {"limit": 1}, H),
            ("listMyFootprints", f"{P}/footprints", {"limit": 1}, H),
            ("listNotifications", f"{P}/notifications", {"limit": 1}, H),
            ("getCommunityFootprints", f"{P}/footprints/community", {**ll, "limit": 1}, O),
            ("getLocalAwareness", f"{P}/local-awareness", {"place_id": str(place), "limit": 1}, H),
            ("listDestinations", f"{P}/destinations", {**ll, "limit": 1}, None),
            ("search", f"{P}/search", {"q": "beach", "limit": 1}, None),
        ]
        for op, url, params, hdr in cases:
            r1 = await c.get(url, params=params, headers=hdr or {})
            b1 = r1.json() if r1.status_code == 200 else {}
            nc = b1.get("next_cursor")
            rec = {"operation": op, "page1Status": r1.status_code, "page1Items": len(b1.get("items", [])),
                   "nextCursorPresent": bool(nc)}
            if nc:
                r2 = await c.get(url, params={**params, "cursor": nc}, headers=hdr or {})
                b2 = r2.json() if "json" in r2.headers.get("content-type", "") else {}
                rec.update({"page2Status": r2.status_code, "page2Code": b2.get("code"),
                            "page2Items": len(b2.get("items", [])) if r2.status_code == 200 else None})
            pages.append(rec)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    # Investigation C: keep the generated schema of this ref for the field recount.
    (OUT.parent / "openapi_generated.json").write_text(json.dumps(generated, indent=1, sort_keys=True))
    OUT.write_text(json.dumps({"agent": "E", "snapshotSha": os.environ["AUDIT_REF_SHA"], "label": os.environ["AUDIT_LABEL"], "contract": contract, "pages": pages}, indent=1))
    print(json.dumps(contract)[:600])
    for p in pages:
        print(p)
