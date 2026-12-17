"""TEST-ONLY data builders. Names are prefixed 'TEST' and never used outside the test suite."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.models import DataSource
from app.domains.discovery.models import Destination, DestinationPhoto, Place
from app.domains.users.models import UserRole


async def source(s: AsyncSession, key: str = "test-fixture", kind: str = "destinations") -> uuid.UUID:
    await s.execute(
        insert(DataSource)
        .values(
            key=key,
            name=f"TEST source {key}",
            kind=kind,
            license_name="TEST-ONLY",
            attribution_text=f"TEST attribution {key}",
        )
        .on_conflict_do_nothing()
    )
    sid = await s.scalar(select(DataSource.id).where(DataSource.key == key))
    assert sid is not None
    return sid


async def destination(
    s: AsyncSession,
    name: str,
    lat: float,
    lon: float,
    category: str = "beach",
    *,
    hidden_gem: bool = False,
    radius: int = 200,
    tz: str | None = "Asia/Kolkata",
    hours: list[dict] | None = None,
    place_id: uuid.UUID | None = None,
    photo: bool = False,
) -> uuid.UUID:
    sid = await source(s)
    d = Destination(
        name=f"TEST {name}",
        category=category,
        location=f"SRID=4326;POINT({lon} {lat})",
        geofence_radius_m=radius,
        country_code="IN",
        timezone=tz,
        is_hidden_gem=hidden_gem,
        source_id=sid,
        source_ref=f"test:{uuid.uuid4()}",
        place_id=place_id,
        opening_hours=hours,
        hours_source_id=sid if hours else None,
        hours_verified_at=datetime.now().astimezone() if hours else None,
    )
    s.add(d)
    await s.flush()
    if photo:
        s.add(
            DestinationPhoto(
                destination_id=d.id,
                url="https://example.test/photo.jpg",
                author="TEST author",
                license_name="CC BY-SA 4.0",
                attribution_text="TEST photo attribution",
                source_id=sid,
                source_ref=f"test-photo:{d.id}",
            )
        )
    await s.commit()
    return d.id


async def place(s: AsyncSession, name: str, lat: float, lon: float, boundary_wkt: str | None = None) -> uuid.UUID:
    sid = await source(s, "test-places", "places")
    p = Place(
        kind="district",
        name=f"TEST {name}",
        admin_name="TEST State",
        country_code="IN",
        location=f"SRID=4326;POINT({lon} {lat})",
        boundary=f"SRID=4326;{boundary_wkt}" if boundary_wkt else None,
        source_id=sid,
        source_ref=f"test:{uuid.uuid4()}",
    )
    s.add(p)
    await s.commit()
    return p.id


async def make_role(s: AsyncSession, user_id: str, role: str = "admin") -> None:
    s.add(UserRole(user_id=uuid.UUID(user_id), role=role))
    await s.commit()


async def raw(s: AsyncSession, sql: str, **params: object) -> list:
    res = await s.execute(text(sql), params)
    return [tuple(r) for r in res.all()] if res.returns_rows else []
