"""Agent R (Phase 5, round 1) reinvestigation probes. AUDIT ONLY.

Synthetic TEST rows in the disposable database rova_audit_r. BestTime is the suite's FakeClient (no network);
Google Play is left unconfigured, as in the default live server. Each probe records what it observed into
$AUDIT_TMP/R/r_probe_results.json and asserts only that the requests completed, so a run reports observations
rather than "passing" a defect.

  r01  FINDING-1002 / FINDING-3500: which Quiet Nearby requests Android sends reach the provider, and what
       distance_m means for the hero request.
  r02  FINDING-5500: can a referral convert when Play billing is not configured (default live server)?
  r03  FINDING-1503 / FINDING-508: can a community footprint be stored unverified, and does the API expose any
       provenance field on CommunityFootprint or LocalAwarenessItem?
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import timedelta
from pathlib import Path

from sqlalchemy import text

from app.core.db import utcnow
from tests import factories as f
from tests.besttime.test_service import GOA, _dest, _reserved, fake  # noqa: F401  (fake is a fixture)
from tests.conftest import sign_in
from tests.test_billing_creators import _approved_creator, _publish_terms, verify

OUT = Path(os.environ.get("AUDIT_TMP", "/tmp")) / "R" / "r_probe_results.json"
QN = "/api/v1/quiet-nearby"
BBOX = f"{GOA[1] - 0.1},{GOA[0] - 0.1},{GOA[1] + 0.1},{GOA[0] + 0.1}"


def _record(name: str, data: dict) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    existing = json.loads(OUT.read_text()) if OUT.exists() else {}
    existing[name] = data
    OUT.write_text(json.dumps(existing, indent=2, sort_keys=True))


def _ops(calls: list) -> dict[str, int]:
    out: dict[str, int] = {}
    for op, _ in calls:
        out[op] = out.get(op, 0) + 1
    return out


async def test_r01_quiet_nearby_android_paths(client, session, fake) -> None:  # noqa: ANN001, F811
    fake.forecast = "unavailable"  # no alternative becomes verified, so enrichment runs to its limit
    origin = await _dest(session, "R Origin Fort")
    for i in range(8):
        await _dest(session, f"R Alt Fort {i}", GOA[0] + 0.01 * (i + 1), GOA[1])
    obs: dict = {}

    # 1. Android hero path, first load (QuietNearbyViewModel.kt:155 DEMAND; CrowdRepositories.kt:96-99).
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    body = r.json()
    obs["hero_first_load"] = {
        "status": r.status_code,
        "provider_calls": _ops(fake.calls),
        "reserved_credits": await _reserved(session),
        "availability": body.get("availability"),
        "alternatives": len(body["alternatives"]),
        "distance_m_equals_distance_from_origin_m": sum(
            1 for a in body["alternatives"] if a["distance_m"] == a["distance_from_origin_m"]
        ),
    }

    # 2. Android pull-to-refresh in the same local hour (QuietNearbyViewModel.kt:183-184 DEMAND).
    n = len(fake.calls)
    r = await client.get(QN, params={"destination_id": str(origin), "fetch": "demand"})
    assert r.status_code == 200, r.text
    obs["hero_refresh_same_hour"] = {"new_provider_calls": len(fake.calls) - n, "reserved_credits": await _reserved(session)}

    # 3. Android without a hero: the exact request it sends (lat/lon plus fetch=demand, CrowdRepositories.kt:101-102).
    n = len(fake.calls)
    r = await client.get(QN, params={"lat": GOA[0], "lon": GOA[1], "fetch": "demand"})
    assert r.status_code == 200, r.text
    body = r.json()
    obs["no_hero_latlon_demand"] = {
        "status": r.status_code,
        "new_provider_calls": len(fake.calls) - n,
        "availability": body.get("availability"),
        "alternatives": len(body["alternatives"]),
        "verification": sorted({a["verification"] for a in body["alternatives"]}),
    }

    # 4. List and map reads.
    n = len(fake.calls)
    statuses = {
        "explore": (await client.get("/api/v1/explore", params={"lat": GOA[0], "lon": GOA[1]})).status_code,
        "destinations": (
            await client.get("/api/v1/destinations", params={"lat": GOA[0], "lon": GOA[1], "radius_m": 5000})
        ).status_code,
        "conditions_bbox": (await client.get("/api/v1/crowds/conditions", params={"bbox": BBOX})).status_code,
    }
    obs["lists_and_map"] = {"statuses": statuses, "new_provider_calls": len(fake.calls) - n}
    _record("r01_quiet_nearby_android_paths", obs)


async def test_r02_referral_conversion_without_play(client, session) -> None:  # noqa: ANN001
    await _publish_terms(session)
    creator, me = await _approved_creator(client, session, "r-creator")
    code = me["creator"]["referral_code"]
    fan = await sign_in(client, "r-fan")
    applied = await client.post("/api/v1/creators/referrals", json={"code": code}, headers=fan["headers"])
    plans = await client.get("/api/v1/billing/plans", headers=fan["headers"])
    v = await verify(client, fan, "tok-r-" + "q" * 20)
    stats = (await client.get("/api/v1/creators/referrals", headers=creator["headers"])).json()
    rewards = (await client.get("/api/v1/creators/rewards", headers=creator["headers"])).json()
    status_rows = await f.raw(session, "select status from referral_attributions")
    plan_items = plans.json().get("items", plans.json()) if plans.status_code == 200 else []
    _record(
        "r02_referral_conversion_without_play",
        {
            "apply_code_status": applied.status_code,
            "plans_status": plans.status_code,
            "plans_purchasable": sorted({str(p.get("purchasable")) for p in plan_items if isinstance(p, dict)}),
            "plans_unavailable_reason": sorted(
                {str(p.get("unavailable_reason")) for p in plan_items if isinstance(p, dict)}
            ),
            "verify_status": v.status_code,
            "verify_code": v.json().get("code"),
            "referral_stats": {"joined": stats.get("joined"), "subscribed": stats.get("subscribed")},
            "points_balance": rewards.get("points_balance"),
            "attribution_statuses": [r[0] for r in status_rows],
        },
    )
    assert applied.status_code == 201, applied.text


async def test_r03_community_provenance(client, session) -> None:  # noqa: ANN001
    from app.main import app

    schemas = app.openapi()["components"]["schemas"]
    props = {
        name: sorted(schemas[name]["properties"]) if name in schemas else None
        for name in ("CommunityFootprint", "LocalAwarenessItem", "LocalAwarenessAuthor")
    }
    user = await sign_in(client, "r-editor")
    uid = uuid.UUID((await client.get("/api/v1/me", headers=user["headers"])).json()["id"])
    did = await f.destination(session, "R Editorial Fort", GOA[0], GOA[1], "fort")
    await session.commit()
    error = None
    try:
        await session.execute(
            text(
                "insert into footprints (id, user_id, destination_id, visited_at, location_verified, visibility, "
                "created_at, updated_at) values (:id, :u, :d, :v, false, 'community', :c, :c)"
            ),
            {"id": uuid.uuid4(), "u": uid, "d": did, "v": utcnow() - timedelta(days=1), "c": utcnow()},
        )
        await session.commit()
    except Exception as exc:  # noqa: BLE001
        msg = str(exc)
        error = {"type": type(exc).__name__, "constraint_named": "ck_footprints_community_requires_verified" in msg}
        await session.rollback()
    rows = await f.raw(session, "select count(*) from footprints")
    _record(
        "r03_community_provenance",
        {
            "openapi_properties": props,
            "provenance_like_fields": {
                k: [p for p in (v or []) if any(s in p for s in ("provenance", "source", "editorial", "account_type"))]
                for k, v in props.items()
            },
            "unverified_community_insert_error": error,
            "footprint_rows_after": rows[0][0],
        },
    )
