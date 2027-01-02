"""Reproducible demo database seed / reset (Goa).

    ROVA_MODE=demo ROVA_DATABASE_URL=.../rova_demo uv run python -m app.demo.seed --reset [--with-maps]

Safety: refuses unless ROVA_MODE=demo, the database name contains "demo" (override only for tests) and the
database is not stamped `live`. Real open data (OSM boundaries, Wikidata destinations, Commons photos, Protomaps /
Mapterhorn map packages) is loaded from committed snapshots; users, crowds, tips, footprints, notifications,
referrals and payments are simulated and marked as such.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import uuid
from datetime import timedelta
from pathlib import Path

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import dispose_engine, get_sessionmaker, utcnow
from app.core.models import DataSource, DeploymentMarker
from app.demo import content, simulation
from app.domains.billing.demo_play import DemoPlayClient
from app.domains.billing.models import Plan, PlanProviderProduct
from app.domains.billing.service import billing_account_id, verify_purchase
from app.domains.creators import service as creators
from app.domains.creators.models import CreatorApplication, CreatorProgramme
from app.domains.crowds import engine
from app.domains.crowds.models import CrowdAlertSubscription
from app.domains.discovery.ingestion import SOURCES as INGEST_SOURCES
from app.domains.discovery.models import (
    Destination,
    DestinationPhoto,
    LocalAwarenessReport,
    LocalAwarenessVote,
)
from app.domains.discovery.osm_ingestion import OSM_SOURCE
from app.domains.engagement.models import Footprint, FootprintReaction, WishlistItem
from app.domains.maps import osm_regions
from app.domains.notifications.service import create_notification
from app.domains.users import eligibility
from app.domains.users.models import (
    LOCATION_PURPOSE,
    AccountEligibility,
    AuthIdentity,
    User,
    UserConsent,
    UserPreferences,
    UserRole,
)

DATA = Path(__file__).parent / "data"
TIP_MEDIA = {
    "Cash only here": ("Palolem_Shops_(87405919).jpeg", "Alexandre Ultré", "3.0"),
    "Taxi overcharge": ("Madgaon_Railway_station_Entrance.jpg", "iMahesh", "4.0"),
    "Shacks open late": ("Cola_Beach_Bay_South_Goa_Jan19_DSC06186.jpg", "Timothy A. Gonsalves", "4.0"),
    "ATM queue at weekends": ("Sunset_at_Agonda_Beach.jpg", "Mahabalaindia", "4.0"),
}
KEEP = {
    "alembic_version",
    "plans",
    "destination_categories",
    "local_awareness_categories",
    "creator_programme",
    "spatial_ref_sys",
    "deployment_marker",
    "reward_catalogue",
}
# Approved reward catalogue as created by migration 0006 (docs/backend/REWARD_FULFILMENT.md: four fixed codes, only
# Plus enabled initially, no stock for physical rewards). A demo reset keeps the table (orders reference it) and
# restores these rows, so stock/enabled/limit changes made while using the demo do not survive a reset.
REWARD_CATALOGUE = [  # code, title, price, conditions, enabled, stock
    ("plus", "ROVA Plus", 1500, "One month of ROVA Plus. Existing paid benefits are preserved.", True, None),
    (
        "bag",
        "ROVA Travel Bag",
        5000,
        "Olive travel backpack. Shipping address and stock confirmation required.",
        False,
        0,
    ),
    (
        "book",
        "ROVA Travel Book",
        10000,
        "Your photos · Up to 25 pages. Review your layout and confirm shipping before production.",
        False,
        0,
    ),
    (
        "hotel",
        "ROVA 1-Night Hotel Stay",
        20000,
        "One night at a participating property. Subject to date, occupancy, value limit and manual confirmation.",
        False,
        0,
    ),
]
DEMO_SOURCE = dict(
    key="rova-demo-simulation",
    name="ROVA demo (simulated)",
    kind="community",
    license_name="Simulated demo data",
    attribution_text="Simulated demo data - not real activity",
    is_simulated=True,
)
DEMO_TERMS = "DEMO-DRAFT-NOT-APPROVED"
ACCOUNTS = [  # key, display name, plus?, creator?, onboarding done?
    ("traveller", "Asha (demo)", False, False, True),
    ("plus", "Rohan (demo)", True, False, True),
    ("creator", "Tirth (demo)", False, True, True),
    ("newcomer", None, False, False, False),
    ("admin", "Moderator (demo)", False, False, True),
]
CONSENTS = ("community_sharing", "crowd_alerts", "push_notifications")


class SeedRefused(RuntimeError):
    pass


def _check_target(allow_any_db: bool) -> None:
    s = get_settings()
    if not s.is_demo:
        raise SeedRefused("ROVA_MODE must be 'demo' to seed demo data.")
    db = make_url(s.database_url).database or ""
    if "demo" not in db and not allow_any_db:
        raise SeedRefused(f"Refusing to seed database '{db}': its name must contain 'demo'.")


async def reset(session: AsyncSession) -> None:
    marker = await session.scalar(select(DeploymentMarker.mode).where(DeploymentMarker.id == 1))
    if marker == "live":
        raise SeedRefused("Database is stamped 'live'; demo seed refused.")
    rows = (
        await session.execute(
            text("select schemaname||'.'||tablename from pg_tables where schemaname in ('public','sensitive')")
        )
    ).scalars()
    tables = [t for t in rows if t.split(".")[1] not in KEEP]
    await session.execute(text("SET LOCAL rova.ledger_maintenance = 'on'"))
    await session.execute(text(f"TRUNCATE {', '.join(tables)} RESTART IDENTITY CASCADE"))
    await session.execute(insert(DeploymentMarker).values(id=1, mode="demo").on_conflict_do_nothing())
    await session.execute(update(CreatorProgramme).values(capacity=100, terms_version=DEMO_TERMS, terms_url=None))
    await restore_reward_catalogue(session)


async def restore_reward_catalogue(session: AsyncSession) -> None:
    """Reset `reward_catalogue` to the migration-defined rows (reference data, never truncated)."""
    for code, title, price, conditions, enabled, stock in REWARD_CATALOGUE:
        await session.execute(
            text("""
                INSERT INTO reward_catalogue (code, title, price, conditions, enabled, stock, per_user, policy,
                                              hotel_offer)
                VALUES (:code, :title, :price, :conditions, :enabled, :stock, NULL, 'append', NULL)
                ON CONFLICT (code) DO UPDATE SET title = EXCLUDED.title, price = EXCLUDED.price,
                    conditions = EXCLUDED.conditions, enabled = EXCLUDED.enabled, stock = EXCLUDED.stock,
                    per_user = NULL, policy = 'append', hotel_offer = NULL
            """),
            dict(code=code, title=title, price=price, conditions=conditions, enabled=enabled, stock=stock),
        )


async def _source(session: AsyncSession, key: str, values: dict) -> uuid.UUID:
    await session.execute(insert(DataSource).values(key=key, **values).on_conflict_do_nothing())
    sid = await session.scalar(select(DataSource.id).where(DataSource.key == key))
    assert sid is not None
    return sid


async def load_open_data(session: AsyncSession) -> dict[str, uuid.UUID]:
    b = json.loads((DATA / "goa_boundaries.json").read_text())
    specs = [s for s in osm_regions.GOA]
    geo = {
        s.osm_relation: next(r["geojson"] for r in b["regions"] if r["osm_ref"] == f"relation/{s.osm_relation}")
        for s in specs
    }
    place_ids = await osm_regions.upsert_regions(session, specs, geo)
    by_ref = {f"relation/{s.osm_relation}": place_ids[s.slug] for s in specs}
    wd = await _source(session, "wikidata", {k: v for k, v in INGEST_SOURCES["wikidata"].items()})
    cm = await _source(session, "wikimedia-commons", {k: v for k, v in INGEST_SOURCES["wikimedia-commons"].items()})
    osm = await _source(session, OSM_SOURCE["key"], {k: v for k, v in OSM_SOURCE.items() if k != "key"})
    src_ids = {"wikidata": wd, OSM_SOURCE["key"]: osm}
    d = json.loads((DATA / "goa_destinations.json").read_text())
    ids: dict[str, uuid.UUID] = {}
    for it in d["destinations"]:
        src = src_ids[it.get("source") or "wikidata"]
        hours_src = src_ids.get(it.get("hours_source") or "")
        hours = it.get("opening_hours") if hours_src else None
        dest = Destination(
            name=it["name"],
            category=it["category"],
            description=it["description"],
            description_source_id=src if it["description"] else None,
            location=f"SRID=4326;POINT({it['lon']} {it['lat']})",
            country_code=it["country_code"],
            timezone=it["timezone"],
            source_id=src,
            source_ref=it["qid"],
            source_url=it["source_url"],
            place_id=by_ref.get(it["district_ref"]),
            geofence_radius_m=400 if it["category"] in ("beach", "nature_reserve", "river") else 200,
            opening_hours=hours,
            hours_source_id=hours_src if hours else None,
            hours_verified_at=None,  # nobody reviewed the snapshot's hours (T07, FINDING-1006)
        )
        session.add(dest)
        await session.flush()
        ids.setdefault(it["name"], dest.id)  # Wikidata rows come first in the snapshot and win name lookups
        if it["photo"]:
            session.add(DestinationPhoto(destination_id=dest.id, source_id=cm, position=0, **it["photo"]))
    return ids


async def _user(
    session: AsyncSession, subject: str, name: str | None, onboarded: bool, created_days_ago: int = 30
) -> uuid.UUID:
    u = User(
        display_name=name,
        onboarding_completed_at=utcnow() if onboarded else None,
        market="IN",
        created_at=utcnow() - timedelta(days=created_days_ago),
    )
    session.add(u)
    await session.flush()
    session.add(AuthIdentity(user_id=u.id, provider="demo", subject=subject, email=None, email_verified=False))
    # Synthetic accounts are eligible adults. No Terms record: nobody accepted anything.
    session.add(
        AccountEligibility(
            user_id=u.id,
            confirmed_at=utcnow(),
            minimum_age=eligibility.MINIMUM_AGE,
            reference_time_zone=eligibility.REFERENCE_TIME_ZONE,
        )
    )
    session.add(UserPreferences(user_id=u.id, travel_theme="beach", appearance="system"))
    if onboarded:
        for p in CONSENTS:
            session.add(UserConsent(user_id=u.id, purpose=p, granted=True, policy_version="demo"))
        # Unified location authorization under the current (demo) disclosure; `newcomer` goes through the flow.
        session.add(
            UserConsent(
                user_id=u.id,
                purpose=LOCATION_PURPOSE,
                granted=True,
                policy_version=get_settings().required_location_disclosure,
            )
        )
    await session.flush()
    return u.id


def _token(user_id: uuid.UUID, product: str, qty: int, nonce: str) -> str:
    return f"demo:{billing_account_id(user_id)}:{product}:{qty}:{nonce}"


async def attach_tip_photo(session: AsyncSession, report: LocalAwarenessReport) -> None:
    """Attach licensed local photos only to the matching private seed reports."""
    from app.domains.media.service import store_upload

    fixture = TIP_MEDIA.get(report.title)
    if not fixture or report.photo_upload_id or not get_settings().is_demo:
        return
    filename, author, version = fixture
    upload = await store_upload(
        session, report.author_user_id, "local_awareness", (DATA / "awareness" / filename).read_bytes()
    )
    report.photo_upload_id = upload.id
    report.body += (
        f"\n\nPhoto: {author} · CC BY-SA {version}"
        f"\nhttps://commons.wikimedia.org/wiki/File:{filename}"
        f"\nhttps://creativecommons.org/licenses/by-sa/{version}/"
    )


async def seed(session: AsyncSession, with_maps: bool = False, build_date: str = "20261216") -> dict:
    rng = random.Random(20261217)
    await reset(session)
    demo_src = await _source(session, DEMO_SOURCE["key"], {k: v for k, v in DEMO_SOURCE.items() if k != "key"})
    dest_ids = await load_open_data(session)
    names = sorted(dest_ids)

    # Simulated editorial curation of Hidden Gems (demo only; live curation is an admin action).
    gem_candidates = [n for n in names if n not in content.FAMOUS]
    rows = (
        await session.execute(
            select(Destination.name, Destination.category).where(Destination.name.in_(gem_candidates))
        )
    ).all()
    gems = [n for n, c in rows if c in ("beach", "island", "waterfall", "lake", "cave", "mountain_peak", "bay")][:10]
    await session.execute(update(Destination).where(Destination.name.in_(gems)).values(is_hidden_gem=True))

    # Accounts
    acc: dict[str, uuid.UUID] = {}
    for key, name, *_rest in ACCOUNTS:
        acc[key] = await _user(
            session, key, name, onboarded=key != "newcomer", created_days_ago=3 if key == "newcomer" else 60
        )
    session.add(UserRole(user_id=acc["admin"], role="admin"))
    community = [
        await _user(
            session, f"community-{i:03d}", f"Traveller {i:03d} (demo)", True, created_days_ago=rng.randint(1, 12)
        )
        for i in range(60)
    ]

    # Simulated payment products
    for code, product in (
        ("plus_monthly_in", "demo.plus_monthly_in"),
        ("plus_monthly_intl", "demo.plus_monthly_intl"),
        ("trip_pass_in", "demo.trip_pass_in_day"),
    ):
        plan_id = await session.scalar(select(Plan.id).where(Plan.code == code))
        session.add(PlanProviderProduct(plan_id=plan_id, provider="demo", product_id=product, base_plan_id=""))
    await session.flush()
    play = DemoPlayClient()
    await verify_purchase(
        session,
        play,
        acc["plus"],
        "demo",
        "subscription",
        "demo.plus_monthly_in",
        _token(acc["plus"], "demo.plus_monthly_in", 1, "seedplus01"),
        None,
    )

    # Creator with referrals: 40 joined, 26 paid monthly, 4 bought Trip Passes (do not count toward 2,500)
    app_row = CreatorApplication(
        user_id=acc["creator"],
        full_name="Tirth Demo",
        contact_email="creator@demo.invalid",
        instagram_handle="rova.demo.creator",
        audience_range="10k_50k",
        terms_version=DEMO_TERMS,
    )
    session.add(app_row)
    await session.flush()
    creator = await creators.approve(session, app_row.id, acc["admin"], "demo seed", None)
    for i, uid in enumerate(community[:40]):
        await creators.attach_referral(session, uid, creator.referral_code)
        if i < 26:
            await verify_purchase(
                session,
                play,
                uid,
                "demo",
                "subscription",
                "demo.plus_monthly_in",
                _token(uid, "demo.plus_monthly_in", 1, f"seedref{i:04d}"),
                None,
            )
        elif i < 30:
            await verify_purchase(
                session,
                play,
                uid,
                "demo",
                "trip_pass",
                "demo.trip_pass_in_day",
                _token(uid, "demo.trip_pass_in_day", 3 + i % 4, f"seedtrip{i:04d}"),
                None,
            )
    for uid in community[40:45]:  # pending applicants for the admin review demo
        session.add(
            CreatorApplication(
                user_id=uid,
                full_name="Applicant (demo)",
                contact_email="applicant@demo.invalid",
                x_handle="rova_demo_applicant",
                audience_range="1k_10k",
                terms_version=DEMO_TERMS,
            )
        )

    # Footprints (community + personal), reactions, creator points via the real award rule
    from app.domains.engagement.router import _maybe_award

    fps = []
    for i in range(45):
        uid = community[i % len(community)] if i < 39 else acc["creator"]
        tags, review = content.FOOTPRINT_REVIEWS[i % len(content.FOOTPRINT_REVIEWS)]
        fp = Footprint(
            user_id=uid,
            destination_id=dest_ids[names[(i * 7) % len(names)]],
            visited_at=utcnow() - timedelta(days=rng.randint(0, 20), hours=rng.randint(0, 12)),
            location_verified=True,
            visibility="community",
            experience_tags=tags,
            review=review,
        )
        session.add(fp)
        fps.append(fp)
    for j, n in enumerate(["Cola Beach", "Palolem Beach", "Fort Aguada", "Agonda Beach", "Chapora Fort"]):
        if n in dest_ids:
            fp = Footprint(
                user_id=acc["traveller"],
                destination_id=dest_ids[n],
                visited_at=utcnow() - timedelta(days=2 + j * 3),
                location_verified=j != 4,
                visibility="community" if j < 2 else "private",
                experience_tags=["peaceful"],
                review="My demo footprint." if j < 2 else None,
            )
            session.add(fp)
    await session.flush()
    for fp in fps:
        if fp.user_id == acc["creator"]:
            await _maybe_award(session, fp)
        for uid in rng.sample(community, rng.randint(0, 6)):
            if uid != fp.user_id:
                session.add(
                    FootprintReaction(footprint_id=fp.id, user_id=uid, kind=rng.choice(["same_experience", "helpful"]))
                )
    await session.flush()
    await session.execute(
        text("""update footprints f set
        same_experience_count = (select count(*) from footprint_reactions r
                                 where r.footprint_id=f.id and r.kind='same_experience'),
        helpful_count = (select count(*) from footprint_reactions r where r.footprint_id=f.id and r.kind='helpful')""")
    )

    # Local Awareness tips (place = containing district)
    for i, (cat, title, body, label, lat, lon, hours) in enumerate(content.LOCAL_AWARENESS):
        pid = await session.scalar(
            text("""select id from places where kind <> 'state' and boundary is not null
            and st_dwithin(boundary, st_setsrid(st_makepoint(:lon,:lat),4326)::geography, 1000)
            order by st_area(boundary) limit 1"""),
            {"lat": lat, "lon": lon},
        )
        rep = LocalAwarenessReport(
            author_user_id=community[45 + i % 15],
            category=cat,
            place_id=pid,
            location_label=label,
            location=f"SRID=4326;POINT({round(lon, 3)} {round(lat, 3)})",
            title=title,
            body=body,
            location_verified=True,
            created_at=utcnow() - timedelta(hours=hours),
            valid_until=utcnow() - timedelta(hours=hours) + timedelta(days=30),
        )
        session.add(rep)
        await attach_tip_photo(session, rep)
        await session.flush()
        for uid in rng.sample(community[:45], rng.randint(2, 14)):
            session.add(LocalAwarenessVote(report_id=rep.id, user_id=uid, value=1 if rng.random() < 0.85 else -1))
    await session.flush()
    await session.execute(
        text("""update local_awareness_reports r set
        upvotes = (select count(*) from local_awareness_votes v where v.report_id=r.id and v.value=1),
        downvotes = (select count(*) from local_awareness_votes v where v.report_id=r.id and v.value=-1)""")
    )

    # Personal history for the returning Plus account. No public review or points award.
    for index, place in enumerate(("Agonda Beach", "Cola Beach")):
        if place in dest_ids:
            session.add(
                Footprint(
                    user_id=acc["plus"],
                    destination_id=dest_ids[place],
                    visited_at=utcnow() - timedelta(days=4 + index * 5),
                    location_verified=False,
                    visibility="private",
                    experience_tags=["peaceful"],
                )
            )

    # Wishlist + alerts for the traveller
    for n in ["Cola Beach", "Agonda Beach", "Dudhsagar Falls", "Cabo de Rama", "Butterfly Beach", "Arambol Beach"]:
        if n in dest_ids:
            session.add(WishlistItem(user_id=acc["traveller"], destination_id=dest_ids[n]))
    for key in ("plus", "creator"):
        for name in ("Cola Beach", "Agonda Beach", "Palolem Beach"):
            if name in dest_ids:
                session.add(WishlistItem(user_id=acc[key], destination_id=dest_ids[name]))
    # Community saves for well-known places, so Explore "Nearby Favourites" (>= community_min_cohort distinct
    # users) and the Quiet Nearby hero have real community signal in both South and North Goa.
    for n in content.COMMUNITY_FAVOURITES:
        if n in dest_ids:
            for uid in rng.sample(community, rng.randint(4, 12)):
                session.add(WishlistItem(user_id=uid, destination_id=dest_ids[n]))
    for n, lvl in (("Cola Beach", "low"), ("Baga Beach", "high")):
        if n in dest_ids:
            session.add(CrowdAlertSubscription(user_id=acc["traveller"], destination_id=dest_ids[n], trigger_level=lvl))

    # Simulated crowds: history -> real engine (predictions trained + validated) -> current windows
    cats = dict((await session.execute(select(Destination.id, Destination.category))).all())
    sim_names = [
        n
        for n in names
        if cats[dest_ids[n]] in ("beach", "fort", "religious_site", "waterfall", "island", "heritage_site", "museum")
    ]
    # Famous places and community favourites always have simulated data; the honest gaps fall elsewhere.
    keep = content.FAMOUS | set(content.COMMUNITY_FAVOURITES)
    sim_names = [n for n in sim_names if n in keep] + [n for n in sim_names if n not in keep]
    profiles = {
        dest_ids[n]: (cats[dest_ids[n]], 1.2 if n in content.FAMOUS else rng.uniform(0.25, 0.8))
        for n in sim_names[: max(1, int(len(sim_names) * 0.7))]
    }  # ~30% kept without data (honest gaps)
    if "Rajbag Beach" in dest_ids:
        profiles[dest_ids["Rajbag Beach"]] = ("beach", 0.85)
    hist = await simulation.seed_history(session, profiles)
    trained = {"ready": 0}
    for d in profiles:
        r = await engine.train_destination(session, d)
        trained[r.status] = trained.get(r.status, 0) + 1
    await simulation.tick(session)
    wm = get_settings().crowd_window_minutes
    cur = engine.window_floor(utcnow(), wm)
    for i in (1, 2):
        await engine.aggregate_window(session, cur - timedelta(minutes=wm * i))
    conditions = await engine.refresh_conditions(session)

    # Notifications
    await create_notification(
        session,
        acc["traveller"],
        "crowd_alert",
        "Cola Beach is quiet right now",
        "Crowds are lower than usual (simulated demo data).",
        deep_link=f"rova://destinations/{dest_ids.get('Cola Beach')}",
        dedupe_key="demo-1",
    )
    await create_notification(
        session,
        acc["traveller"],
        "community",
        "Your footprint was helpful",
        "3 travellers found your Cola Beach footprint helpful.",
        deep_link="rova://notifications",
        dedupe_key="demo-2",
    )
    await create_notification(
        session,
        acc["plus"],
        "subscription",
        "Welcome to ROVA Plus",
        "Hidden Gems, 3D terrain and crowd forecasts are unlocked (simulated payment).",
        deep_link="rova://plus",
        dedupe_key="demo-3",
    )

    maps = {}
    if with_maps:
        from app.domains.maps import packaging

        for spec in osm_regions.GOA:
            maps[spec.slug] = await packaging.build_and_register(session, spec.slug, build_date, version=1)

    await session.commit()
    summary = {
        "destinations": int(await session.scalar(text("select count(*) from destinations"))),
        "photos": int(await session.scalar(text("select count(*) from destination_photos"))),
        "hidden_gems": len(gems),
        "community_users": len(community),
        "simulated_crowd_destinations": len(profiles),
        "aggregate_rows": hist,
        "prediction_models": trained,
        "conditions": conditions,
        "local_awareness": len(content.LOCAL_AWARENESS),
        "footprints": int(await session.scalar(select(func.count()).select_from(Footprint))),
        "referrals_joined": 40,
        "referrals_paid_monthly": 26,
        "map_packages": maps,
        "demo_source": str(demo_src),
        "accounts": list(acc),
    }
    return summary


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", required=True, help="Wipe and re-create all demo data")
    ap.add_argument("--with-maps", action="store_true", help="Build/register real Goa map packages (needs pmtiles)")
    ap.add_argument("--build-date", default="20261216", help="Protomaps build date for map packages")
    ap.add_argument("--allow-any-db", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    _check_target(a.allow_any_db)
    try:
        async with get_sessionmaker()() as s:
            print(json.dumps(await seed(s, a.with_maps, a.build_date), indent=1, default=str))
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
