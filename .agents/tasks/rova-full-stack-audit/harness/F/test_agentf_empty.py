"""Agent F audit probes (not application tests): what a first real user sees under the section 16 conditions.

Copied into the exported snapshot's tests/ directory under /tmp/rova-audit/f so the repository fixtures apply (real
PostGIS 16/3.4 database rova_audit_f, Alembic schema, static JWKS, providers disabled). Every row is synthetic, created
by the repository's TEST factories, and destroyed with the database when the tool call ends. Nothing is seeded
anywhere else. Each probe asserts the behaviour predicted by static reading; observed values are appended to
TMP/F/probe_results.jsonl.
"""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from tests import factories as f
from tests.conftest import consent, sign_in

OUT = Path(os.environ["AUDIT_TMP"]) / "F" / "probe_results.jsonl"
ORIGIN = (15.0469, 73.9750)  # synthetic point in Goa (same coordinates the B probes use)
OUTSIDE = (-33.0, -70.0)  # Chile: no configured catalogue country


def record(probe: str, **data) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("a") as fh:
        fh.write(json.dumps({"probe": probe, **data}, default=str) + "\n")


@pytest.fixture
async def raw_client():
    from app.main import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def fix(lat=ORIGIN[0], lon=ORIGIN[1], acc=20) -> dict:
    return {
        "current_lat": lat,
        "current_lon": lon,
        "accuracy_m": acc,
        "observed_at": (datetime.now(UTC) - timedelta(minutes=1)).isoformat(),
    }


def sections(body: dict) -> dict:
    return {
        s["key"]: {"n": len(s["items"]), "status": s["availability"]["status"], "reason": s["availability"].get("reason")}
        for s in body["sections"]
    }


async def catalogue(session, n: int = 12, photo_every: int = 0) -> list:
    """n synthetic destinations 0.3 to 3.6 km from ORIGIN, OSM-like: no description, no hours, photos optional."""
    ids = []
    for i in range(n):
        ids.append(
            await f.destination(
                session,
                f"F{i:02d}",
                ORIGIN[0] + 0.003 * (i + 1),
                ORIGIN[1],
                "beach" if i % 2 else "viewpoint",
                photo=bool(photo_every and i % photo_every == 0),
            )
        )
    return ids


async def test_f01_fresh_database_everything_empty(raw_client):
    """Fresh migrated database (no catalogue loaded): every discovery surface is empty."""
    q = {"lat": ORIGIN[0], "lon": ORIGIN[1]}
    ex = await raw_client.get("/api/v1/explore", params=q)
    qn = await raw_client.get("/api/v1/quiet-nearby", params={**q, "fetch": "cache"})
    se = await raw_client.get("/api/v1/search", params={"q": "beach"})
    la = await raw_client.get("/api/v1/local-awareness", params=q)
    cf = await raw_client.get("/api/v1/footprints/community", params=q)
    mr = await raw_client.get("/api/v1/maps/regions", params={"q": "goa"})
    record(
        "f01 fresh database",
        explore=(ex.status_code, sections(ex.json())),
        quiet=(qn.status_code, qn.json().get("availability"), len(qn.json().get("alternatives", []))),
        search=(se.status_code, len(se.json()["items"])),
        local_awareness=(la.status_code, len(la.json()["items"]), [c["code"] for c in la.json()["categories"]]),
        community=(cf.status_code, len(cf.json()["items"])),
        map_regions=(mr.status_code, len(mr.json()["items"])),
    )
    assert ex.status_code == 200
    assert all(v["n"] == 0 for v in sections(ex.json()).values())
    assert qn.status_code == 200 and qn.json()["availability"] == "no_candidates"
    assert la.json()["items"] == [] and cf.json()["items"] == [] and mr.json()["items"] == []


async def test_f02_location_denied(raw_client, session):
    """No coordinates and no chosen area: Explore says location_not_provided; feeds that need a location return 422."""
    await catalogue(session, 3)
    ex = await raw_client.get("/api/v1/explore")
    qn = await raw_client.get("/api/v1/quiet-nearby", params={"fetch": "cache"})
    la = await raw_client.get("/api/v1/local-awareness")
    cf = await raw_client.get("/api/v1/footprints/community")
    record(
        "f02 location denied",
        explore=(ex.status_code, sections(ex.json())),
        quiet=(qn.status_code, qn.json().get("code")),
        local_awareness=(la.status_code, la.json().get("code")),
        community=(cf.status_code, cf.json().get("code")),
    )
    assert ex.status_code == 200
    assert {v["reason"] for v in sections(ex.json()).values()} == {"location_not_provided"}
    assert qn.status_code == la.status_code == cf.status_code == 422


async def test_f03_catalogue_without_users_photos_or_text(raw_client, session):
    """OSM-like catalogue, no users: Discover has items, Nearby Favourites is unavailable, Quiet Nearby is
    unverified only, detail has no photo, description or hours."""
    ids = await catalogue(session, 12)
    q = {"lat": ORIGIN[0], "lon": ORIGIN[1]}
    ex = await raw_client.get("/api/v1/explore", params=q)
    qn = await raw_client.get("/api/v1/quiet-nearby", params={**q, "fetch": "cache"})
    dt = await raw_client.get(f"/api/v1/destinations/{ids[0]}")
    cs = await raw_client.get("/api/v1/footprints/community/summary", params={"destination_id": str(ids[0])})
    cc = await raw_client.get("/api/v1/crowds/conditions", params={"destination_id": str(ids[0])})
    d = dt.json()
    qb = qn.json()
    record(
        "f03 catalogue only",
        explore=sections(ex.json()),
        quiet=(qb["availability"], len(qb["alternatives"]), sorted({a.get("verification") for a in qb["alternatives"]}),
               sum(1 for a in qb["alternatives"] if a.get("primary_photo_url"))),
        detail={k: d.get(k) for k in ("description", "primary_photo", "opening_hours", "open_now")}
        | {"photos": len(d.get("photos", [])), "related": len(d.get("related", []))},
        community_summary=cs.json(),
        crowd=cc.json().get("items", cc.json()),
    )
    s = sections(ex.json())
    assert s["nearby_favourites"] == {"n": 0, "status": "unavailable", "reason": "insufficient_community_signal"}
    assert s["discover"]["n"] == 12
    assert qb["availability"] == "unverified_only"
    assert d["photos"] == [] and d["description"] is None
    assert cs.json()["suppressed"] is True


async def test_f04_one_real_user(raw_client, session):
    """One signed-in user who saves a place and shares a verified footprint: nothing community-facing appears
    except the single anonymous footprint; favourites stay unavailable; the summary stays suppressed."""
    ids = await catalogue(session, 6)
    u = await sign_in(raw_client, "f04", "Only User")
    await consent(raw_client, u, "community_sharing")
    assert (await raw_client.put(f"/api/v1/wishlist/{ids[0]}", headers=u["headers"])).status_code == 200
    lat, lon = ORIGIN[0] + 0.003, ORIGIN[1]
    fp = await raw_client.post(
        "/api/v1/footprints",
        headers=u["headers"],
        json={"destination_id": str(ids[0]), **fix(lat, lon), "share_with_community": True, "experience_tags": ["peaceful"],
              "review": "Quiet in the morning."},
    )
    q = {"lat": ORIGIN[0], "lon": ORIGIN[1]}
    ex = await raw_client.get("/api/v1/explore", params=q, headers=u["headers"])
    cf = await raw_client.get("/api/v1/footprints/community", params=q)
    cs = await raw_client.get("/api/v1/footprints/community/summary", params={"destination_id": str(ids[0])})
    item = cf.json()["items"][0] if cf.json()["items"] else {}
    record(
        "f04 one real user",
        footprint=(fp.status_code, fp.json().get("location_verified"), fp.json().get("visibility")),
        explore=sections(ex.json()),
        community=(len(cf.json()["items"]), sorted(item.keys())),
        summary=cs.json(),
    )
    assert fp.status_code == 201
    assert sections(ex.json())["nearby_favourites"]["n"] == 0
    assert len(cf.json()["items"]) == 1
    assert not {"author", "user", "user_id", "display_name"} & set(item.keys())
    assert cs.json()["suppressed"] is True


async def test_f05_cohort_threshold(raw_client, session):
    """Nearby Favourites needs >= community_min_cohort (3) distinct users per destination."""
    ids = await catalogue(session, 4)
    q = {"lat": ORIGIN[0], "lon": ORIGIN[1]}
    seen = {}
    for n in (1, 2, 3):
        u = await sign_in(raw_client, f"f05-{n}", f"Synthetic {n}")
        assert (await raw_client.put(f"/api/v1/wishlist/{ids[1]}", headers=u["headers"])).status_code == 200
        seen[n] = sections((await raw_client.get("/api/v1/explore", params=q)).json())["nearby_favourites"]
    record("f05 cohort threshold", favourites_after_n_distinct_savers=seen)
    assert seen[1]["n"] == 0 and seen[2]["n"] == 0 and seen[3]["n"] == 1


async def test_f06_local_awareness_free_cap_and_expiry(raw_client, session):
    """Free/anonymous readers see the 5 newest tips in an area; expired tips (valid_until passed) disappear."""
    await catalogue(session, 1)
    u = await sign_in(raw_client, "f06", "Tip Author")
    await consent(raw_client, u, "community_sharing")
    made = 0
    for i in range(7):
        r = await raw_client.post(
            "/api/v1/local-awareness",
            headers={**u["headers"], "Idempotency-Key": f"agentf-f06-{i:03d}"},
            json={"category": "transport", "title": f"Tip {i}", "body": "Synthetic tip body.",
                  "lat": ORIGIN[0], "lon": ORIGIN[1], "location_label": "TEST area",
                  "current_lat": ORIGIN[0], "current_lon": ORIGIN[1], "current_accuracy_m": 20},
        )
        made += r.status_code == 201
        if r.status_code != 201:
            record("f06 create failed", status=r.status_code, body=r.json())
            break
    q = {"lat": ORIGIN[0], "lon": ORIGIN[1], "limit": 50}
    before = len((await raw_client.get("/api/v1/local-awareness", params=q)).json()["items"])
    await f.raw(session, "update local_awareness_reports set valid_until = now() - interval '1 minute'")
    await session.commit()
    after = len((await raw_client.get("/api/v1/local-awareness", params=q)).json()["items"])
    record("f06 local awareness", created=made, anonymous_visible=before, visible_after_expiry=after)
    assert made == 7 and before == 5 and after == 0


async def test_f07_search_outside_coverage(raw_client, session):
    """A destination name that is not in the catalogue, and a location outside the catalogue countries."""
    await catalogue(session, 3)
    miss = await raw_client.get("/api/v1/search", params={"q": "Torres del Paine"})
    ex = await raw_client.get("/api/v1/explore", params={"lat": OUTSIDE[0], "lon": OUTSIDE[1]})
    qn = await raw_client.get("/api/v1/quiet-nearby", params={"lat": OUTSIDE[0], "lon": OUTSIDE[1], "fetch": "cache"})
    body = miss.json()
    record(
        "f07 outside coverage",
        search=(miss.status_code, sorted(body.keys()), len(body["items"])),
        explore=sections(ex.json()),
        quiet=(qn.status_code, qn.json().get("availability")),
    )
    assert miss.status_code == 200
    assert sections(ex.json())["discover"]["reason"] == "no_destinations_in_area"
    assert qn.json()["availability"] == "no_candidates"


async def test_f08_editorial_shapes_rejected(raw_client, session):
    """Schema checks for seeding: community footprint without a verified visit; an account with no sign-in
    identity. Expected per Agent C: rejected / allowed but without any sign-in identity."""

    ids = await catalogue(session, 1)
    uid = (await f.raw(session, "insert into users (id, display_name) values (gen_random_uuid(), 'TEST editorial') returning id"))[0][0]
    await session.commit()
    rejected, error = False, None
    try:
        await f.raw(
            session,
            "insert into footprints (id, user_id, destination_id, visited_at, location_verified, visibility) "
            "values (gen_random_uuid(), :u, :d, now(), false, 'community')",
            u=uid,
            d=ids[0],
        )
        await session.commit()
    except Exception as exc:  # noqa: BLE001 - the exception class and text are the evidence
        error = f"{type(exc).__name__}: {str(exc).splitlines()[0][:300]}"
        rejected = "community_requires_verified" in str(exc)
        await session.rollback()
    constraint = await f.raw(
        session,
        "select conname, pg_get_constraintdef(oid) from pg_constraint where conrelid = 'footprints'::regclass "
        "and conname like '%verified%'",
    )
    identities = (await f.raw(session, "select count(*) from auth_identities where user_id = :u", u=uid))[0][0]
    cols = [r[0] for r in await f.raw(
        session, "select column_name from information_schema.columns where table_name='users' order by ordinal_position")]
    record("f08 editorial shapes", unverified_community_footprint_rejected=rejected, error=error, constraint=constraint, identityless_user_identities=identities,
           users_columns=cols)
    assert rejected
