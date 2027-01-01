"""A small synthetic catalogue around one geofence cell: two published venues, a draft, a record no person has
touched and an inactive one. With the publication filter off the first four are public; with it on, the first two."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass

import pytest

from app.core.config import get_settings
from app.domains.discovery.models import DestinationPhoto, DestinationPublication
from tests import factories as f
from tests.test_geofences import LAT, LON, venue

BBOX = f"{LON - 0.05},{LAT - 0.05},{LON + 0.05},{LAT + 0.05}"
EVERY_DAY = [{"day": day, "open": "00:00", "close": "24:00"} for day in range(7)]


@pytest.fixture(params=[False, True], ids=["filter_off", "filter_on"])
def filtered(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> bool:
    """Runs the test with the publication control off (the default) and on."""
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", request.param)
    return request.param


@pytest.fixture
def filter_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)


async def publish(session, destination_id: uuid.UUID, status: str = "published") -> None:  # noqa: ANN001
    """Writes the record directly; `publication.set_status` has its own tests."""
    await session.rollback()
    row = await session.get(DestinationPublication, destination_id, populate_existing=True)
    if row is None:
        session.add(DestinationPublication(destination_id=destination_id, status=status))
    else:
        row.status = status
    await session.commit()


async def set_hours(session, destination_id: uuid.UUID, hours: list[dict], *, verified: bool = True) -> None:  # noqa: ANN001
    source = await f.source(session, "test-hours")
    await f.raw(
        session,
        "UPDATE destinations SET opening_hours = CAST(:h AS jsonb), hours_source_id = :src, "
        "hours_verified_at = CASE WHEN :v THEN now() END WHERE id = :d",
        h=json.dumps(hours),
        src=source,
        v=verified,
        d=destination_id,
    )
    await session.commit()


async def add_photo(session, destination_id: uuid.UUID, name: str, position: int) -> uuid.UUID:  # noqa: ANN001
    source = await f.source(session, "test-photos", "photos")
    photo = DestinationPhoto(
        destination_id=destination_id,
        url=f"https://media.example.test/{name}.jpg",
        thumbnail_url=f"https://media.example.test/{name}-small.jpg",
        width=1600,
        height=900,
        author=f"TEST {name}",
        license_name="CC BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        attribution_text=f"TEST {name} / CC BY 4.0",
        source_page_url=f"https://media.example.test/{name}",
        position=position,
        source_id=source,
        source_ref=f"test:{name}",
    )
    session.add(photo)
    await session.commit()
    return photo.id


@dataclass
class World:
    shown: str
    second: str
    draft: str
    unrecorded: str
    inactive: str

    def visible(self, filtered: bool) -> set[str]:
        published = {self.shown, self.second}
        return published if filtered else published | {self.draft, self.unrecorded}

    def hidden(self, filtered: bool) -> set[str]:
        return {self.shown, self.second, self.draft, self.unrecorded, self.inactive} - self.visible(filtered)


async def build(session) -> World:  # noqa: ANN001
    shown = await venue(session, "Harbour Beach")
    second = await venue(session, "Harbour Second Beach", lat=LAT + 0.003)
    draft = await venue(session, "Harbour Draft Beach", lat=LAT - 0.003)
    unrecorded = await venue(session, "Harbour New Beach", lat=LAT + 0.006)
    inactive = await venue(session, "Harbour Closed Beach", lat=LAT - 0.006, status="inactive")
    for d, status in ((shown, "published"), (second, "published"), (draft, "draft"), (inactive, "published")):
        await publish(session, d, status)
    return World(*(str(d) for d in (shown, second, draft, unrecorded, inactive)))
