"""Processed classification import (synthetic release on real PostGIS): identity and checksum gates, dry run, apply,
verify, repeat, rollback, processing version, human precedence and the duplicate relationship kinds."""

from __future__ import annotations

import importlib.util
import json
import stat
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from app.core.db import get_sessionmaker
from app.domains.discovery.models import DestinationClassification
from app.domains.discovery.venues import curation, processed, review
from app.domains.discovery.venues.curation import CurationError
from app.domains.discovery.venues.hygiene import DuplicateState, VisitorSuitability
from tests import processed_release as rel
from tests.hygiene_data import destination, osm_ref

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def script(name: str):  # noqa: ANN201
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


async def place(session, name: str, step: int = 0, category: str = "tourist_attraction", **values: object) -> uuid.UUID:  # noqa: ANN001
    return await destination(session, name, 19.0 + 0.002 * step, 72.8, category, content_hash="a" * 32, **values)


async def dump(session, table: str) -> list:  # noqa: ANN001
    order = "id" if table in ("destinations", "destination_duplicate_reviews") else "destination_id"
    rows = await session.scalars(text(f"SELECT to_jsonb(t) FROM {table} t ORDER BY {order}"))  # noqa: S608
    out = list(rows)
    await session.rollback()
    return out


async def run(release: processed.Release, mode: str, tmp_path: Path) -> dict:
    async with get_sessionmaker()() as s:
        return await processed.run_import(s, release, mode=mode, actor="OPS", recovery_dir=tmp_path / "recovery")


async def verify(release: processed.Release) -> dict:
    async with get_sessionmaker()() as s:
        return await processed.verify(s, release)


async def rollback(batch_id: str, **kwargs: object) -> dict:
    async with get_sessionmaker()() as s:
        return await curation.rollback(s, uuid.UUID(batch_id), actor="OPS", **kwargs)


def load(built: tuple[Path, Path], **scope: object) -> processed.Release:
    return processed.read_release(built[0], baseline_dir=built[1], **scope)


async def stored(session) -> dict[uuid.UUID, tuple]:  # noqa: ANN001
    rows = await session.execute(text("SELECT destination_id, hold_reason, run_id FROM destination_classifications"))
    out = {r[0]: (r[1], r[2]) for r in rows}
    await session.rollback()
    return out


def test_the_hold_policy() -> None:
    hold = processed.recommendation_hold
    assert hold("suspected_private_residence", "suspected_restricted", "LOW") == "suspected_residence"
    assert hold(None, "suspected_restricted", "MEDIUM") == "suspected_restricted"
    assert hold(None, "suspected_restricted", "LOW") is None  # a word in a name only flags
    for cls in ("palace", "heritage_mansion", "unknown_accessibility", "museum", None):
        assert hold(cls, "unknown", "LOW") is None, cls
    assert hold(None, "conditional", "MEDIUM") is None


async def test_import_verify_repeat_and_rollback(session, tmp_path: Path) -> None:  # noqa: ANN001
    plain = await place(session, "Synthetic Sunset Point")
    home = await place(session, "Synthetic Orchid Villa", 1, "historic_site")
    office = await place(session, "Synthetic Collector Office", 2)
    private = await place(session, "Synthetic Private Property Gate", 3)
    records = {
        plain: {},
        home: rel.suspected_residence(),
        office: rel.restricted("non_visitor.government", "LOW"),
        private: rel.restricted("access.private_wording", "MEDIUM"),
    }
    release = load(await rel.build(session, tmp_path, records))
    before = await dump(session, "destinations")

    checked = await run(release, "validate", tmp_path)
    assert checked["status"] == "ok" and checked["summary"]["matched"] == 4
    dry = await run(release, "dry_run", tmp_path)
    assert dry["status"] == "ok" and dry["summary"]["classifications_written"] == 4 and dry["batch_id"] is None
    assert await stored(session) == {}
    assert (await verify(release))["summary"]["mismatches"] == 4

    applied = await run(release, "apply", tmp_path)
    assert applied["status"] == "applied"
    summary = applied["summary"]
    assert (summary["held_suspected_residence"], summary["held_suspected_restricted"]) == (1, 1)
    assert (summary["suspected_residences"], summary["suspected_restricted"], summary["conflicts"]) == (1, 3, 0)
    assert await stored(session) == {
        plain: (None, "gvp-test-1"),
        home: ("suspected_residence", "gvp-test-1"),
        office: (None, "gvp-test-1"),
        private: ("suspected_restricted", "gvp-test-1"),
    }
    assert (await verify(release))["status"] == "ok"
    # Nothing of the catalogue or the human review is written.
    assert await dump(session, "destinations") == before
    assert await dump(session, "destination_publication") == []
    batch = (await session.execute(text("SELECT summary FROM curation_batches"))).scalar_one()
    assert (batch["kind"], batch["run_id"], batch["rule_versions"]) == (
        processed.KIND,
        "gvp-test-1",
        [rel.RULES, rel.OLD_RULES],
    )
    await session.rollback()
    recovery = Path(applied["recovery_file"])
    assert json.loads(recovery.read_text())["state"] == "committed"
    assert stat.S_IMODE(recovery.stat().st_mode) == 0o600

    again = await run(release, "apply", tmp_path)
    assert again["status"] == "no_changes" and again["batch_id"] is None
    assert len((await session.scalars(text("SELECT id FROM curation_batches"))).all()) == 1
    await session.rollback()

    # A newer processing run: the versions move on, one hold is lifted by the new classification.
    newer = load(await rel.build(session, tmp_path / "v2", records | {private: {}}, run_id="gvp-test-2"))
    second = await run(newer, "apply", tmp_path)
    assert second["summary"]["classifications_written"] == 4
    assert (await stored(session))[private] == (None, "gvp-test-2")
    assert (await verify(release))["status"] == "mismatch"
    # The older batch cannot be undone from under the newer one.
    refused = await rollback(applied["batch_id"])
    assert refused["status"] == "conflict" and len(refused["conflicts"]) == 4

    assert (await rollback(second["batch_id"], dry_run=True))["status"] == "ok"
    assert (await stored(session))[private] == (None, "gvp-test-2")
    assert (await rollback(second["batch_id"]))["status"] == "rolled_back"
    assert (await stored(session))[private] == ("suspected_restricted", "gvp-test-1")
    assert (await verify(release))["status"] == "ok"
    assert (await rollback(applied["batch_id"]))["status"] == "rolled_back"
    assert await stored(session) == {}
    assert await dump(session, "destinations") == before


async def test_nothing_is_applied_to_another_catalogue_or_a_damaged_release(session, tmp_path: Path) -> None:  # noqa: ANN001
    known = await place(session, "Synthetic Garden")
    moved = await place(session, "Synthetic Lake", 1)
    absent = uuid.uuid4()
    built = await rel.build(session, tmp_path, {known: {}, moved: {"source_ref": "test:other"}, absent: {}})
    for mode in ("validate", "apply"):
        result = await run(load(built), mode, tmp_path)
        assert result["status"] == "invalid"
        assert {(p["destination_id"], p["problem"]) for p in result["problems"]} == {
            (str(moved), "source_mismatch"),
            (str(absent), "missing"),
        }
    assert await stored(session) == {}
    assert (await session.scalars(text("SELECT id FROM curation_batches"))).all() == []
    await session.rollback()

    release, baseline = await rel.build(session, tmp_path / "good", {known: {}})
    with pytest.raises(CurationError) as other_dump:
        processed.read_release(release, baseline_dir=tmp_path)  # no committed checksum for that dump
    assert other_dump.value.code == "catalogue_mismatch"
    data = release / "05_CLASSIFICATION/ROVA_VISITOR_SUITABILITY.parquet"
    data.write_bytes(data.read_bytes() + b"x")
    with pytest.raises(CurationError) as damaged:
        processed.read_release(release, baseline_dir=baseline)
    assert damaged.value.code == "release_checksum"
    manifest = release / "06_REPORTS/PROCESSING_MANIFEST.json"
    manifest.write_text(json.dumps(json.loads(manifest.read_text()) | {"complete": False}))
    with pytest.raises(CurationError) as partial:
        processed.read_release(release, baseline_dir=baseline)
    assert partial.value.code == "release_incomplete"


async def test_the_v11_layout_and_the_regional_handoff_are_one_release(session, tmp_path: Path) -> None:  # noqa: ANN001
    held = await place(session, "Synthetic Shore Villa")
    inside = await place(session, "Synthetic Fort", 1)
    outside = await place(session, "Synthetic Fort Gate", 2)
    records = {held: rel.suspected_residence(), inside: {}}
    # `outside` is only the other side of a pair: the handoff holds no record of it.
    parents = [rel.child(inside, outside, "contains_name_related")]
    release, baseline = await rel.build(session, tmp_path, records, parents=parents, source_in_manifest=False)
    with pytest.raises(CurationError) as absent:
        processed.read_release(release, baseline_dir=baseline)  # a partner without a record in a full release
    assert absent.value.code == "release_inconsistent"
    release, baseline = await rel.build(
        session, tmp_path / "full", records | {outside: {}}, parents=parents, source_in_manifest=False
    )
    full = processed.read_release(release, baseline_dir=baseline)
    assert full.info["source_dump_sha256"] == rel.DUMP_SHA

    release, baseline = await rel.build(session, tmp_path / "handoff", records | {outside: {}}, parents=parents)
    handoff = processed.read_release(rel.regional(release, baseline), baseline_dir=baseline)
    assert (handoff.records, handoff.pairs) == (full.records, full.pairs)
    result = await run(handoff, "apply", tmp_path)
    assert result["status"] == "applied"
    # Importing the full release of the same run afterwards changes nothing.
    assert (await run(full, "apply", tmp_path))["status"] == "no_changes"

    stated = release.parent / "regional/ROVA_REGIONAL_01_ALL.zip"
    stated.write_bytes(stated.read_bytes() + b"x")
    with pytest.raises(CurationError) as damaged:
        processed.read_release(stated.parent, baseline_dir=baseline)
    assert damaged.value.code == "release_checksum"

    other = tmp_path / "full/release/07_RECOVERY/versions_and_checksums.json"
    other.write_text(json.dumps(json.loads(other.read_text()) | {"rule_version": "gp-other"}))
    with pytest.raises(CurationError) as mixed:
        processed.read_release(other.parents[1], baseline_dir=tmp_path / "full/baseline")
    assert mixed.value.code == "release_inconsistent"


async def test_a_human_decision_is_never_overwritten(session, tmp_path: Path) -> None:  # noqa: ANN001
    heritage = await place(session, "Synthetic Governor Residence", 0, "historic_site")
    home = await place(session, "Synthetic Palm Cottage", 1)
    pending = await place(session, "Synthetic River House", 2)
    await review.record_review(session, heritage, "ED1", suitability=VisitorSuitability.PUBLIC_VISITOR)
    await review.record_review(session, home, "ED1", suitability=VisitorSuitability.PRIVATE_RESIDENCE)
    await session.commit()
    decisions = await dump(session, "destination_publication")
    mansion = await place(session, "Synthetic Old Mansion", 3, "castle")
    manor = await place(session, "Synthetic Manor", 4, "castle")
    doubtful = {"visitor_suitability": "review_required", "residential_class": "heritage_mansion"}
    records = {heritage: rel.suspected_residence(), home: {}, pending: rel.suspected_residence(), mansion: doubtful}
    records[manor] = {"residential_class": "unknown_accessibility"}
    result = await run(load(await rel.build(session, tmp_path, records)), "apply", tmp_path)

    summary = result["summary"]
    assert summary["conflicts"] == 2  # held against "public visitor", "likely visitor" against "private residence"
    assert summary["suitability_decisions_preserved"] == 2
    assert (summary["held_suspected_residence"], summary["holds_released_by_review"]) == (1, 1)
    assert await dump(session, "destination_publication") == decisions

    cli = script("venue_hygiene")
    async with get_sessionmaker()() as s:
        queue = await cli.run(s, cli.parser().parse_args(["queue", "--held"]))
    assert [q["id"] for q in queue["queue"]] == [str(pending)]
    async with get_sessionmaker()() as s:
        flagged = await cli.run(s, cli.parser().parse_args(["queue"]))
    # Flagged for review without a hold: suitability not accepted, or a residence of unknown accessibility.
    assert sorted(q["id"] for q in flagged["queue"]) == sorted(map(str, (pending, mansion, manor)))


async def test_duplicate_relationships_are_told_apart_and_nothing_is_merged(session, tmp_path: Path) -> None:  # noqa: ANN001
    ids = [await place(session, f"Synthetic Place {n}", n) for n in range(8)]
    first, copy, branch, other_branch, fort, gate, park, kiosk = ids
    old = await place(session, "Synthetic Old Record", 8, status="inactive", inactive_reason="merged",
                      osm_type="node", osm_id=501)  # fmt: skip
    survivor = await place(session, "Synthetic New Record", 9)
    await osm_ref(session, "node", 501, survivor)
    decided_a, decided_b = await place(session, "Synthetic Twin A", 10), await place(session, "Synthetic Twin B", 11)
    await review.decide_duplicate(session, decided_a, decided_b, DuplicateState.DISTINCT, "ED1")
    await session.commit()
    records = {i: {} for i in (*ids, old, survivor, decided_a, decided_b)}
    built = await rel.build(
        session,
        tmp_path,
        records,
        candidates=[
            rel.pair(first, copy),
            rel.pair(branch, other_branch, "common_name", "different_website", tier="review"),
            rel.pair(old, survivor),
            rel.pair(decided_a, decided_b),
        ],
        parents=[rel.child(fort, gate, "contains_name_related"), rel.child(park, kiosk, "contains")],
    )
    release = load(built)
    before = await dump(session, "destinations")

    result = await run(release, "apply", tmp_path)
    assert result["summary"]["relationships"] == {
        "overlapping_distinct": 1,
        "parent_child": 1,
        "probable_duplicate": 2,
        "separate_branch": 1,
        "source_identity_merge": 1,
    }
    assert result["summary"]["duplicate_pairs_queued"] == 3
    assert result["summary"]["duplicate_decisions_preserved"] == 1
    rows = await session.execute(
        text("SELECT destination_a, destination_b, state, evidence FROM destination_duplicate_reviews")
    )
    reviews = {frozenset((a, b)): (state, evidence) for a, b, state, evidence in rows}
    await session.rollback()
    assert set(reviews) == {
        frozenset(p) for p in ((first, copy), (branch, other_branch), (fort, gate), (decided_a, decided_b))
    }
    assert reviews[frozenset((decided_a, decided_b))][0] == "distinct"
    assert reviews[frozenset((fort, gate))][1]["child"] == str(gate)
    assert reviews[frozenset((branch, other_branch))][1]["relationship"] == "separate_branch"
    assert await dump(session, "destinations") == before  # nothing merged, deactivated or deleted
    assert (await verify(release))["status"] == "ok"

    # A person decides one queued pair; the rollback keeps that decision and removes the rest.
    await review.decide_duplicate(session, first, copy, DuplicateState.DUPLICATE, "ED1", primary=first)
    await session.commit()
    undone = await rollback(result["batch_id"])
    assert (undone["status"], undone["decisions_kept"]) == ("rolled_back", 1)
    left = await dump(session, "destination_duplicate_reviews")
    assert sorted(r["state"] for r in left) == ["distinct", "duplicate"]


async def test_scope_is_a_union_of_regions_and_the_city(session, tmp_path: Path) -> None:  # noqa: ANN001
    mumbai = await place(session, "Synthetic West", admin_region="Synthetic State")
    city = await place(session, "Synthetic South", 1, admin_region="Other State")
    outside = await place(session, "Synthetic North", 2, admin_region="Third State")
    built = await rel.build(
        session,
        tmp_path,
        {mumbai: {}, city: {"in_bengaluru_city": True}, outside: {}},
        candidates=[rel.pair(mumbai, outside)],
    )
    release = load(built, country="IN", regions=["Synthetic State"], bengaluru=True)
    assert set(release.records) == {mumbai, city}
    assert set(release.identities) == {mumbai, city, outside}  # the partner is verified, not classified
    assert (await run(release, "apply", tmp_path))["summary"]["matched"] == 2
    assert set(await stored(session)) == {mumbai, city}
    assert await session.get(DestinationClassification, outside) is None
    with pytest.raises(CurationError):
        load(built, country="FR")


async def test_command_line(session, tmp_path: Path, monkeypatch, capsys) -> None:  # noqa: ANN001
    ident = await place(session, "Synthetic Lawn")
    release, baseline = await rel.build(session, tmp_path, {ident: {}})
    monkeypatch.setattr(processed, "BASELINE_DIR", baseline)
    cli = script("venue_curate")
    base = ["--classification", str(release)]
    applying = ["--apply", "--actor", "OPS", "--recovery-dir", str(tmp_path / "recovery")]

    async def call(*args: str) -> tuple[int, dict]:
        code = await cli.main(list(args))
        return code, json.loads(capsys.readouterr().out)

    for mode, command in ((["--validate"], "classification_validate"), ([], "classification_dry_run")):
        code, out = await call(*base, *mode)
        assert (code, out["command"], out["status"]) == (0, command, "ok")
    assert await stored(session) == {}
    assert (await call(*base, "--verify"))[0] == 1
    code, applied = await call(*base, *applying)
    assert (code, applied["status"]) == (0, "applied")
    assert (await call(*base, "--verify"))[0] == 0
    code, out = await call("--rollback", applied["batch_id"], "--actor", "OPS")
    assert (code, out["status"]) == (0, "rolled_back")
    assert (await call(*base, "--apply"))[1]["code"] == "actor_required"
    for bad in (["--validate", "x.csv"], ["x.csv", "--region", "Goa"], [*base, "x.csv"]):
        with pytest.raises(SystemExit):
            await cli.main(bad)
