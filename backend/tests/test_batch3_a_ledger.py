"""The deletion ledger copies: mirror, damaged and missing entries, and the reconcile command."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.domains.users import deletion
from app.ops import status
from tests.conftest import BACKEND, sign_in
from tests.test_batch2_deletion import cleanup, request_deletion, status_of


@pytest.fixture
def dirs(monkeypatch, tmp_path) -> tuple[Path, Path]:
    monkeypatch.setattr(get_settings(), "local_storage_dir", str(tmp_path / "storage"))
    monkeypatch.setattr(get_settings(), "deletion_ledger_mirror_dir", str(tmp_path / "mirror"))
    return tmp_path / "storage" / deletion.LEDGER_DIR, tmp_path / "mirror"


def entry(completed: bool = True) -> dict:
    return {
        "user_id": str(uuid.uuid4()),
        "requested_at": "2026-01-01T00:00:00+00:00",
        "deadline_at": "2026-01-31T00:00:00+00:00",
        "completed_at": "2026-01-31T01:00:00+00:00" if completed else None,
    }


async def test_deletion_is_written_to_both_copies_and_waits_for_the_mirror(client, session, dirs, monkeypatch):
    primary, mirror = dirs
    mirror.write_text("")  # the mirror cannot be written
    u = await sign_in(client, "mirrored")
    await request_deletion(client, u, days_ago=31)
    assert await cleanup() == (0, 1)
    assert await status_of(session, u) == "deleting"
    mirror.unlink()
    assert await cleanup() == (1, 0)
    name = f"{u['user']['id']}.json"
    assert (primary / name).is_file() and (mirror / name).is_file()


def test_a_damaged_copy_is_read_from_the_other_and_replaced(dirs):
    primary, mirror = dirs
    one = entry()
    deletion.preserve(one)
    (primary / f"{one['user_id']}.json").write_text("{not json")
    read = deletion.read_ledger(deletion.ledger_dirs())
    assert read.entries == [one] and len(read.corrupt) == 1 and read.unrecovered == []
    deletion.preserve(one)  # a damaged entry is replaced, a good one is kept
    assert deletion.read_ledger([primary]).entries == [one]
    assert deletion.write_entry(mirror, {**one, "requested_at": "2000-01-01T00:00:00+00:00"}) is False


@pytest.mark.parametrize(
    "damage",
    [
        "",
        "[]",
        '{"user_id": "x"}',
        json.dumps({**entry(), "requested_at": "yesterday"}),
        json.dumps(entry()),  # a valid entry under another account's name
        "\udcff",
    ],
)
def test_invalid_entries_are_reported_not_returned(dirs, damage):
    primary, _ = dirs
    primary.mkdir(parents=True)
    (primary / f"{uuid.uuid4()}.json").write_bytes(damage.encode("utf-8", "surrogateescape"))
    read = deletion.read_ledger(deletion.ledger_dirs())
    assert read.entries == [] and len(read.unrecovered) == 1
    assert deletion.preserved_entries() == []


def test_a_completed_entry_wins_over_a_pending_export(dirs, tmp_path):
    done = entry()
    export = tmp_path / "export.jsonl"
    export.write_text(json.dumps({**done, "completed_at": None}) + "\n")
    deletion.preserve(done)
    read = deletion.read_ledger([export, deletion.ledger_dirs()[0], tmp_path / "gone"])
    assert read.entries == [done] and read.missing_dirs == [str(tmp_path / "gone")]


async def test_cleanup_job_records_ledger_damage_without_ids(dirs, caplog, session):
    primary, _ = dirs
    primary.mkdir(parents=True)
    damaged = str(uuid.uuid4())
    (primary / f"{damaged}.json").write_text("{")
    with caplog.at_level(logging.ERROR, logger="rova.accounts"):
        await deletion.account_cleanup(session, {})
    result = status.read_ledger_status(get_settings())
    assert (result["ok"], result["corrupt"], result["entries"], result["missing_sources"]) == (False, 1, 0, 1)
    assert any(r.msg == "deletion_ledger_corrupt" for r in caplog.records)
    assert damaged not in caplog.text and damaged not in json.dumps(result)


def reconcile_cli(*sources: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "ROVA_LOCAL_STORAGE_DIR": get_settings().local_storage_dir}
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "app.domains.users.deletion", "reconcile", *map(str, sources)],
        cwd=BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )


def test_reconcile_command_takes_several_sources_and_fails_on_missing_or_damaged_input(dirs, tmp_path):
    primary, mirror = dirs
    deletion.preserve(entry())
    ok = reconcile_cli(primary, mirror)
    assert ok.returncode == 0 and ok.stdout.strip() == "scheduled=0", ok.stderr
    gone = reconcile_cli(primary, tmp_path / "gone")
    assert gone.returncode != 0 and "missing_sources=1" in gone.stderr
    bad = tmp_path / "bad.jsonl"
    bad.write_text("nonsense\n")
    damaged = reconcile_cli(primary, bad)
    assert damaged.returncode != 0 and "corrupt=1" in damaged.stderr
