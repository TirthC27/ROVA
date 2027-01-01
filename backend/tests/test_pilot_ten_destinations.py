"""Batch 3 synthetic pilot: ten invented destinations in the four launch clusters, taken through the editorial import
command (`scripts/venue_curate.py`), a catalogue refresh, publication and rollback on real PostGIS.

Inputs are the CSV files in tests/fixtures/pilot/. Set ROVA_PILOT_RESULT to a path to get the evidence as JSON."""

from __future__ import annotations

import asyncio
import contextlib
import csv
import io
import json
import subprocess
import sys
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from app.core.config import get_settings
from app.core.db import get_sessionmaker
from app.domains.discovery import service as discovery_service
from app.domains.discovery.venues import curation, pipeline, review
from app.domains.discovery.venues.curation_contract import TEMPLATE_COLUMNS
from tests import factories as f
from tests.conftest import sign_in
from tests.fixtures.pilot import evidence
from tests.fixtures.pilot.world import ADDED_BY_REFRESH, BYSTANDER, EXISTING, NEW, REGISTRY, world
from tests.test_curation_import import HOST, dump, no_network  # noqa: F401  (autouse: refuses any HTTP request)

pytest.importorskip("osmium")

BACKEND = Path(__file__).resolve().parents[1]
FIXTURES = BACKEND / "tests/fixtures/pilot"
API = "/api/v1"
KEYS = [f"PILOT-{n:02d}" for n in range(1, 11)]
STEPS = (
    "clean_initial_state",
    "input_parsing",
    "dry_run",
    "controlled_application",
    "transaction_integrity",
    "independent_verification",
    "repeat_zero_changes",
    "additional_photo_insertion",
    "explicit_field_clearing",
    "catalogue_refresh",
    "editorial_overrides_preserved",
    "rollback",
    "reapply_after_rollback",
    "publication_and_unpublication",
    "publication_rollback",
    "operator_publication_tool",
    "rollback_refuses_later_changes",
    "final_state_comparison",
)
CURATED = ("destinations", "destination_publication", "destination_photos", "destination_duplicate_reviews",
           "launch_areas", "curation_batches", "curation_changes")  # fmt: skip
USER_DATA = ("users", "wishlist_items", "footprints", "sensitive.crowd_observations", "besttime_venue_mappings",
             "besttime_usage")  # fmt: skip
SOURCE_COLUMNS = ("name", "category", "website", "opening_hours", "locality", "alt_names", "description",
                  "status", "editorial_fields", "lat", "lon", "admin_region", "hours_source",
                  "crowd_contribution_eligible", "geofence_radius_m", "photos")  # fmt: skip


class Evidence:
    def __init__(self) -> None:
        self.steps: dict[str, dict[str, Any]] = {name: {"result": "not_run"} for name in STEPS}
        self.failures: list[str] = []

    @contextlib.contextmanager
    def step(self, name: str, *, carry_on: bool = False) -> Iterator[dict[str, Any]]:
        """`carry_on`: a failed assertion is recorded and the later steps still run; the test fails at the end."""
        counts: dict[str, Any] = {}
        try:
            yield counts
        except AssertionError as exc:
            self.steps[name] = {"result": "fail", "reason": str(exc).splitlines()[0], **counts}
            self.failures.append(f"{name}: {exc}")
            if not carry_on:
                raise
        except BaseException:
            self.steps[name] = {"result": "fail", **counts}
            raise
        else:
            self.steps[name] = {"result": "pass", **counts}


def cli(*args: str) -> tuple[int, dict[str, Any]]:
    done = subprocess.run(  # noqa: S603
        [sys.executable, str(BACKEND / "scripts/venue_curate.py"), *args],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.stdout, done.stderr
    return done.returncode, json.loads(done.stdout)


async def curate(*args: str) -> tuple[int, dict[str, Any]]:
    return await asyncio.to_thread(cli, *args)


def admin_tool(*args: str) -> dict[str, Any]:
    done = subprocess.run(  # noqa: S603
        [sys.executable, str(BACKEND / "scripts/publication_admin.py"), *args],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(done.stdout)


def sheet(name: str) -> str:
    return str(FIXTURES / f"{name}.csv")


async def apply(name: str, recovery: Path) -> tuple[int, dict[str, Any]]:
    return await curate(
        sheet(name), "--apply", "--actor", "pilot-editor", "--recovery-dir", str(recovery), "--photo-host", HOST
    )


async def applied(name: str, recovery: Path) -> dict[str, Any]:
    code, result = await apply(name, recovery)
    assert (code, result["status"]) == (0, "applied"), result
    return result


async def rolled_back(batch: str) -> None:
    code, result = await curate("--rollback", batch, "--actor", "pilot-editor")
    found = sorted({(c["table"], *c["columns"]) for c in result.get("conflicts", [])})
    assert (code, result["status"]) == (0, "rolled_back"), f"{result['status']}, conflicts: {found}"


async def refresh(tmp_path: Path, v: int, name: str) -> dict[str, Any]:
    pbf = world(v).write(tmp_path / f"{name}.osm")
    options = pipeline.Options(extract="test", pbf=str(pbf), work_dir=str(tmp_path / "work"))
    result = await pipeline.run(options, progress=lambda _m: None, reg=REGISTRY)
    assert result["status"] == "succeeded", result
    return result


async def records(session) -> dict[str, dict[str, Any]]:  # noqa: ANN001
    """Every destination keyed by its OSM object ("way/11") or, for a created record, its editorial reference."""
    await session.rollback()
    rows = await f.raw(
        session,
        "SELECT coalesce(osm_type || '/' || osm_id, source_ref), to_jsonb(d) || jsonb_build_object("
        "'lat', round(ST_Y(location::geometry)::numeric, 5), 'lon', round(ST_X(location::geometry)::numeric, 5), "
        "'hours_source', (SELECT key FROM data_sources WHERE id = d.hours_source_id), "
        "'photos', (SELECT count(*) FROM destination_photos p WHERE p.destination_id = d.id)) FROM destinations d",
    )
    await session.rollback()
    return dict(rows)


def ref(key: str) -> str:
    return "{}/{}".format(*EXISTING[key]) if key in EXISTING else key


def data(record: dict[str, Any]) -> dict[str, Any]:
    return {c: record[c] for c in SOURCE_COLUMNS}


async def visible(client, ids: dict[str, str]) -> set[str]:  # noqa: ANN001
    """Import keys whose detail page is served."""
    out = set()
    for key, ident in ids.items():
        status = (await client.get(f"{API}/destinations/{ident}")).status_code
        assert status in (200, 404), (key, status)
        if status == 200:
            out.add(key)
    return out


async def listed(client, lat: float, lon: float) -> set[str]:  # noqa: ANN001
    r = await client.get(f"{API}/destinations", params={"lat": lat, "lon": lon, "radius_m": 30_000, "limit": 50})
    assert r.status_code == 200, r.text
    return {i["id"] for i in r.json()["items"]}


async def searched(client) -> set[str]:  # noqa: ANN001
    r = await client.get(f"{API}/search", params={"q": "Synthetic", "type": "destination", "limit": 50})
    assert r.status_code == 200, r.text
    return {i["destination"]["id"] for i in r.json()["items"]}


async def user_data(client, session, ident: str) -> None:  # noqa: ANN001
    """Relationships of a pilot destination that no import, refresh or rollback may touch."""
    user = await sign_in(client)
    uid = uuid.UUID((await client.get(f"{API}/me", headers=user["headers"])).json()["id"])
    await f.raw(
        session,
        "INSERT INTO wishlist_items (user_id, destination_id) VALUES (:u, :d)",
        u=uid,
        d=ident,
    )
    await f.raw(
        session,
        "INSERT INTO footprints (id, user_id, destination_id, visited_at, location_verified) "
        "VALUES (:i, :u, :d, now(), true)",
        i=uuid.uuid4(),
        u=uid,
        d=ident,
    )
    await f.raw(
        session,
        "INSERT INTO sensitive.crowd_observations (destination_id, window_start, contributor_hash, accuracy_m) "
        "VALUES (:d, now(), decode('00', 'hex'), 10)",
        d=ident,
    )
    await f.raw(session, "INSERT INTO besttime_venue_mappings (destination_id) VALUES (:d)", d=ident)
    await session.commit()


async def test_ten_destination_pilot(client, session, tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    log = Evidence()
    try:
        await run_pilot(log, client, session, tmp_path, monkeypatch)
    finally:
        evidence.record("ROVA_PILOT_RESULT", "steps", log.steps)
    assert not log.failures, log.failures


async def run_pilot(log: Evidence, client, session, tmp_path: Path, monkeypatch) -> None:  # noqa: ANN001
    recovery = tmp_path / "recovery"

    with log.step("clean_initial_state") as e:
        start = await dump(session, "destinations", "data_sources", *CURATED, *USER_DATA)
        assert not any(start.values()), {k: len(v) for k, v in start.items() if v}
        e["tables_checked_empty"] = len(start)

    await refresh(tmp_path, 1, "v1")
    seeded = await records(session)
    assert set(seeded) == {*(ref(k) for k in EXISTING), "{}/{}".format(*BYSTANDER)}
    await user_data(client, session, seeded[ref("PILOT-01")]["id"])
    unrelated = await dump(session, *USER_DATA)
    refs_sql = "SELECT osm_type, osm_id, destination_id::text FROM destination_osm_refs"
    refs = set(await f.raw(session, refs_sql))
    [(places,)] = await f.raw(session, "SELECT count(*) FROM places")
    baseline = await dump(session, *CURATED)

    with log.step("input_parsing") as e:
        parsed = {
            name: curation.parse((FIXTURES / f"{name}.csv").read_bytes())
            for name in ("01_apply", "02_add_photos", "03_clear", "04_publish", "05_unpublish")
        }
        assert all(not row.errors for rows in parsed.values() for row in rows)
        assert [r.import_key for r in parsed["01_apply"]] == KEYS
        assert {r.values["cluster_code"] for r in parsed["01_apply"]} == {
            "MUM-SOUTH",
            "MUM-BANDRA-JUHU",
            "BLR-CENTRAL",
            "BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR",
        }
        e["files"] = len(parsed)
        e["rows"] = sum(len(rows) for rows in parsed.values())
        e["destinations"] = len(parsed["01_apply"])

    with log.step("dry_run") as e:
        code, preview = await curate(sheet("01_apply"), "--photo-host", HOST)
        assert (code, preview["status"], preview["batch_id"]) == (0, "ok", None), preview
        assert preview["summary"] == {
            "rows": 10,
            "create": 3,
            "change": 7,
            "unchanged": 0,
            "error": 0,
            "warnings": preview["summary"]["warnings"],
        }
        assert await dump(session, *CURATED) == baseline
        assert not recovery.exists()
        e["rows_previewed"] = 10
        e["field_changes_previewed"] = sum(len(r["changes"]) for r in preview["rows"])
        e["persistent_changes"] = 0

    with log.step("transaction_integrity") as e:
        # One bad row among ten good ones: nothing is written.
        with (FIXTURES / "01_apply.csv").open(newline="", encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        rows[-1]["category"] = "castle_of_clouds"
        out = io.StringIO()
        writer = csv.DictWriter(out, TEMPLATE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
        bad = tmp_path / "one-bad-row.csv"
        bad.write_text(out.getvalue(), encoding="utf-8")
        code, result = await curate(
            str(bad), "--apply", "--actor", "pilot-editor", "--recovery-dir", str(recovery), "--photo-host", HOST
        )
        assert (code, result["status"], result["summary"]["error"]) == (1, "invalid", 1), result
        assert await dump(session, *CURATED) == baseline

        # A failure after every row was written but before the commit: nothing is written either.
        def disk_full(*_: object) -> None:
            raise OSError("synthetic: no space left on device")

        with monkeypatch.context() as patch:
            patch.setattr(curation, "_write_private", disk_full)
            async with get_sessionmaker()() as s:
                with pytest.raises(OSError, match="synthetic"):
                    await curation.run_import(
                        s,
                        (FIXTURES / "01_apply.csv").read_bytes(),
                        "01_apply.csv",
                        apply=True,
                        actor="pilot-editor",
                        recovery_dir=recovery,
                        photo_hosts=[HOST],
                    )
        assert await dump(session, *CURATED) == baseline
        e["failures_injected"] = 2
        e["rows_persisted_after_failure"] = 0

    with log.step("controlled_application") as e:
        first = await applied("01_apply", recovery)
        ids = {r["import_key"]: r["destination_id"] for r in first["rows"]}
        assert sorted(ids) == KEYS and len(set(ids.values())) == 10
        assert all(ids[k] == seeded[ref(k)]["id"] for k in EXISTING)  # stable identifiers
        assert Path(first["recovery_file"]).parent == recovery
        e.update(first["summary"])
        e["recovery_file_written"] = True

    with log.step("independent_verification") as e:
        code, checked = await curate(sheet("01_apply"), "--verify")
        assert (code, checked["status"], checked["summary"]["mismatches"]) == (0, "ok", 0), checked
        # Not the importer's own verification: read the stored rows directly.
        now = await records(session)
        walk = now[ref("PILOT-01")]
        assert (walk["name"], walk["locality"], walk["alt_names"]) == (
            "Synthetic Harbour Walk",
            "Synthetic Fort Quarter",
            ["Old Harbour Walk"],
        )
        assert walk["hours_source"] == "rova-editorial-hours" and walk["photos"] == 1
        assert now[ref("PILOT-07")]["category"] == "tourist_attraction"
        assert now[ref("PILOT-05")]["crowd_contribution_eligible"] is False
        assert [(now[k]["status"], now[k]["lat"], now[k]["lon"]) for k in NEW] == [
            ("inactive", 18.94, 72.835),
            ("inactive", 12.975, 77.607),
            ("inactive", 12.942, 77.575),
        ]
        statuses = await f.raw(
            session,
            "SELECT status, count(*), count(DISTINCT launch_area_code) FROM destination_publication GROUP BY status",
        )
        assert statuses == [("draft", 10, 4)]
        assert now["{}/{}".format(*BYSTANDER)] == seeded["{}/{}".format(*BYSTANDER)]
        assert await dump(session, *USER_DATA) == unrelated
        e["verify_mismatches"] = 0
        e["publication_records_draft"] = 10
        e["launch_areas"] = 4

    with log.step("repeat_zero_changes") as e:
        state = await dump(session, *CURATED)
        code, again = await apply("01_apply", recovery)
        assert (code, again["status"], again["batch_id"]) == (0, "no_changes", None), again
        assert again["summary"]["unchanged"] == 10
        assert await dump(session, *CURATED) == state
        e["rows_unchanged"] = 10
        e["material_changes"] = 0
        e["new_batches"] = 0

    with log.step("additional_photo_insertion") as e:
        photos = await applied("02_add_photos", recovery)
        stored = await f.raw(
            session,
            "SELECT destination_id::text, source_ref, position FROM destination_photos ORDER BY destination_id, 3",
        )
        await session.rollback()
        by_id = {i: [(r, p) for d, r, p in stored if d == i] for i in ids.values()}
        assert by_id[ids["PILOT-01"]] == [(f"pilot/promenade-{n}", n - 1) for n in (1, 2, 3)]
        assert by_id[ids["PILOT-03"]] == [("pilot/fort-walk-1", 0), ("pilot/fort-walk-2", 1)]
        code, again = await apply("02_add_photos", recovery)
        assert again["status"] == "no_changes"
        e["photos_added"] = 3
        e["photos_total"] = len(stored)
        e["repeat_status"] = again["status"]

    with log.step("explicit_field_clearing") as e:
        before = await records(session)
        cleared = await applied("03_clear", recovery)
        after = await records(session)
        walk, museum, garden = (after[ref(k)] for k in ("PILOT-01", "PILOT-02", "PILOT-06"))
        assert walk["photos"] == before[ref("PILOT-01")]["photos"] - 1
        assert museum["description"] is None and museum["description_source_id"] is None
        assert before[ref("PILOT-06")]["opening_hours"] and garden["opening_hours"] is None
        assert museum["opening_hours"] == before[ref("PILOT-02")]["opening_hours"]  # not named, not cleared
        assert garden["description"] == before[ref("PILOT-06")]["description"]
        assert walk["description"] == before[ref("PILOT-01")]["description"]
        untouched = set(after) - {ref(k) for k in ("PILOT-01", "PILOT-02", "PILOT-06")}
        assert all(after[k] == before[k] for k in untouched)
        code, again = await apply("03_clear", recovery)
        assert again["status"] == "no_changes"
        e["fields_cleared"] = 3
        e["other_records_changed"] = 0

    managed = await records(session)
    with log.step("catalogue_refresh") as e:
        result = await refresh(tmp_path, 2, "v2")
        now = await records(session)
        added = set(now) - set(managed)
        assert added == {"{}/{}".format(*ADDED_BY_REFRESH)}
        assert not set(managed) - set(now)
        assert {k: now[k]["id"] for k in managed} == {k: managed[k]["id"] for k in managed}
        e["records_added"] = len(added)
        e["records_updated"] = result["counters"]["updated"]

    with log.step("editorial_overrides_preserved") as e:
        walk, museum, garden, gallery, botanic = (
            now[ref(k)] for k in ("PILOT-01", "PILOT-02", "PILOT-06", "PILOT-07", "PILOT-09")
        )
        assert walk["name"] == "Synthetic Harbour Walk"  # OSM renamed it
        assert botanic["opening_hours"] == managed[ref("PILOT-09")]["opening_hours"]  # OSM added other hours
        assert botanic["hours_source"] == "rova-editorial-hours"
        assert garden["opening_hours"] is None  # cleared hours stay cleared although OSM changed them
        assert gallery["category"] == "tourist_attraction"
        assert museum["description"] is None
        assert (walk["description"], walk["photos"]) == (
            managed[ref("PILOT-01")]["description"],
            managed[ref("PILOT-01")]["photos"],
        )
        # Fields nobody manages follow the source.
        assert garden["website"] == "https://example.test/garden/2"
        assert gallery["name"] == "Synthetic Science Gallery Renamed"
        assert museum["opening_hours"] != managed[ref("PILOT-02")]["opening_hours"]
        assert all(now[k] == managed[k] for k in NEW)
        e["overrides_checked"] = 6
        e["unmanaged_fields_updated"] = 3

    with log.step("rollback") as e:
        for batch in (cleared, photos, first):  # newest first
            await rolled_back(batch["batch_id"])
        await refresh(tmp_path, 2, "v2-after-rollback")  # source values that the protected fields had skipped
        undone = await records(session)
        for key in EXISTING:
            record, before = undone[ref(key)], seeded[ref(key)]
            assert record["editorial_fields"] == [] and record["description"] is None and record["photos"] == 0, key
            assert (record["lat"], record["lon"], record["locality"], record["alt_names"]) == (
                before["lat"],
                before["lon"],
                before["locality"],
                before["alt_names"],
            ), key
        assert undone[ref("PILOT-01")]["name"] == "Synthetic Harbour Promenade Renamed"
        assert undone[ref("PILOT-07")]["category"] == seeded[ref("PILOT-07")]["category"] == "museum"
        assert undone[ref("PILOT-06")]["opening_hours"][0]["open"] == "07:00"
        assert undone[ref("PILOT-09")]["opening_hours"][0]["open"] == "05:00"
        assert undone[ref("PILOT-05")]["crowd_contribution_eligible"] is False  # from the source, not the import
        # Created records are kept, inactive and unpublished; photos, drafts of catalogue records and pairs are gone.
        assert [undone[k]["status"] for k in NEW] == ["inactive"] * 3
        assert await f.raw(session, "SELECT status, count(*) FROM destination_publication GROUP BY 1") == [
            ("unpublished", 3)
        ]
        assert await f.raw(session, "SELECT count(*) FROM destination_photos") == [(0,)]
        assert await f.raw(session, "SELECT status, count(*) FROM curation_batches GROUP BY 1") == [("rolled_back", 3)]
        [(areas,)] = await f.raw(session, "SELECT count(*) FROM launch_areas")
        assert await dump(session, *USER_DATA) == unrelated
        e["batches_rolled_back"] = 3
        e["existing_records_restored"] = len(EXISTING)
        e["created_records_left_inactive"] = 3
        e["launch_area_rows_left"] = areas  # rollback does not remove launch area labels

    with log.step("reapply_after_rollback") as e:
        for name in ("01_apply", "02_add_photos", "03_clear"):
            last = await applied(name, recovery)
        now = await records(session)
        assert {k: now[ref(k)]["id"] for k in KEYS} == ids and len(now) == 12  # no duplicate of a created record
        assert now[ref("PILOT-01")]["name"] == "Synthetic Harbour Walk" and now[ref("PILOT-01")]["photos"] == 2
        assert await f.raw(session, "SELECT status, count(*) FROM destination_publication GROUP BY 1") == [
            ("draft", 10)
        ]
        await session.rollback()
        assert last["status"] == "applied"
        e["files_reapplied"] = 3
        e["duplicate_records_created"] = 0

    with log.step("publication_and_unpublication") as e:
        monkeypatch.setattr(get_settings(), "publication_filter_enabled", True)
        assert await visible(client, ids) == set()
        assert not await listed(client, 18.93, 72.83) and not await searched(client)
        e["visible_while_draft"] = 0

        # Drafts cannot be published before a person records visitor suitability and the geographic check.
        code, refused = await apply("04_publish", recovery)
        assert (code, refused["status"], refused["summary"]["error"]) == (1, "invalid", 10), refused
        assert {err["code"] for r in refused["rows"] for err in r["errors"]} == {"publication_blocked"}
        e["publish_refused_without_review"] = 10
        for ident in ids.values():
            async with get_sessionmaker()() as s:
                await review.record_review(
                    s, uuid.UUID(ident), "pilot-editor", suitability="public_visitor", geo_checked=True
                )
                await s.commit()

        published = await applied("04_publish", recovery)
        assert await visible(client, ids) == set(KEYS)
        near = await listed(client, 18.93, 72.83) | await listed(client, 19.07, 72.82)
        near |= await listed(client, 12.96, 77.59)
        assert near == set(ids.values())  # the bystander and the new venue stay private
        # Search ranks are cached per process (ROVA_SEARCH_CACHE_SECONDS, 600 s): a new publication shows up when
        # the entry expires. A withdrawal is immediate, checked below without a reset.
        e["cached_search_results_before_expiry"] = len(await searched(client))
        discovery_service.reset_search_cache()
        assert await searched(client) == set(ids.values())
        code, again = await apply("04_publish", recovery)
        assert again["status"] == "no_changes", again
        e["published"] = 10
        e["visible_when_published"] = 10
        e["unpublished_catalogue_records_visible"] = 0

        unpublished = await applied("05_unpublish", recovery)
        hidden = {"PILOT-04", "PILOT-08"}
        assert await visible(client, ids) == set(KEYS) - hidden
        assert not {ids[k] for k in hidden} & (await searched(client))
        assert not {ids[k] for k in hidden} & (await listed(client, 19.07, 72.82) | await listed(client, 12.96, 77.59))
        e["unpublished"] = len(hidden)
        e["visible_after_unpublish"] = 8

        # Compatibility mode (filter off): a catalogue venue stays public, a withdrawn created record does not.
        with monkeypatch.context() as patch:
            patch.setattr(get_settings(), "publication_filter_enabled", False)
            assert await visible(client, {k: ids[k] for k in hidden}) == {"PILOT-04"}
        e["filter_off_unpublished_catalogue_venue_visible"] = True
        e["filter_off_unpublished_created_record_visible"] = False

    with log.step("publication_rollback", carry_on=True) as e:
        await rolled_back(unpublished["batch_id"])
        assert await visible(client, ids) == set(KEYS)
        e["visible_after_rolling_back_unpublish"] = 10
        await rolled_back(published["batch_id"])
        assert await visible(client, ids) == set()
        now = await records(session)
        assert [now[k]["status"] for k in NEW] == ["inactive"] * 3
        assert await f.raw(session, "SELECT status, count(*) FROM destination_publication GROUP BY 1") == [
            ("draft", 10)
        ]
        await session.rollback()
        e["visible_after_rolling_back_publish"] = 0

    with log.step("operator_publication_tool") as e:
        ident, before = ids["PILOT-04"], await visible(client, ids)
        for command, expected in (
            ("unpublish", before - {"PILOT-04"}),
            ("publish", before | {"PILOT-04"}),
            ("unpublish", before - {"PILOT-04"}),
        ):
            await asyncio.to_thread(admin_tool, command, ident, "--actor", "pilot-editor")
            assert await visible(client, ids) == expected, command
        e["commands_checked"] = 3

    with log.step("rollback_refuses_later_changes") as e:
        # The reviews recorded above changed the publication records the first batch of the re-application created.
        [(batch,)] = await f.raw(
            session, "SELECT id::text FROM curation_batches WHERE status = 'applied' ORDER BY applied_at LIMIT 1"
        )
        await session.rollback()
        state = await dump(session, *CURATED)
        code, refused = await curate("--rollback", batch, "--actor", "pilot-editor")
        assert (code, refused["status"]) == (1, "conflict"), refused
        assert await dump(session, *CURATED) == state
        e["conflicts_reported"] = len(refused["conflicts"])
        e["changes_written"] = 0

    with log.step("final_state_comparison") as e:
        final = await records(session)
        bystander = "{}/{}".format(*BYSTANDER)
        assert data(final[bystander]) == data(seeded[bystander])
        assert all(final[k]["id"] == seeded[k]["id"] for k in seeded)  # nothing deleted or re-identified
        assert len(final) == len(seeded) + 3 + 1
        assert await dump(session, *USER_DATA) == unrelated
        assert refs <= set(await f.raw(session, refs_sql))  # every OSM identity still points at the same record
        assert await f.raw(session, "SELECT count(*) FROM places") == [(places,)]
        assert await f.raw(session, "SELECT count(*) FROM besttime_usage") == [(0,)]
        batches = dict(await f.raw(session, "SELECT status, count(*) FROM curation_batches GROUP BY 1"))
        e["destinations_initial"] = len(seeded)
        e["destinations_final"] = len(final)
        e["destinations_deleted"] = 0
        e["unrelated_tables_identical"] = len(USER_DATA)
        e["provider_calls"] = 0
        e["batches"] = batches
