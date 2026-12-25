"""Scheduled venue refresh: due-extract selection/ordering (`scheduled --max-extracts`) and the host wrapper
scripts/venue_refresh.sh (host lock, retries, JSON run log). The wrapper runs with a fake CLI
(ROVA_VENUE_REFRESH_CMD), so no network, download or import happens."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import textwrap
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from app.domains.discovery.venues import schedule
from app.domains.discovery.venues.config import Country, Extract, Registry
from tests import factories as f

BACKEND = Path(__file__).resolve().parents[1]
SCRIPT = BACKEND / "scripts" / "venue_refresh.sh"


def _country(code: str, extract: str, days: int) -> Country:
    return Country(code, code, extract, "UTC", {}, [], [4], [5], [8], days)


REG = Registry(
    extracts={k: Extract(k, f"https://example.test/{k}.osm.pbf", None, [c]) for k, c in
              (("big", "AA"), ("small", "BB"), ("fresh", "CC"), ("new", "DD"), ("oldrules", "EE"), ("mid", "FF"))},
    countries={c: _country(c, k, d) for c, k, d in
               (("AA", "big", 14), ("BB", "small", 14), ("CC", "fresh", 14), ("DD", "new", 14),
                ("EE", "oldrules", 14), ("FF", "mid", 7))},
    regions={},
)  # fmt: skip


def test_order_due_smallest_first_unknown_last_and_limit():
    due = ["a", "b", "c", "d", "e"]
    sizes = {"a": 300, "c": 100, "e": 200}
    assert schedule.order_due(due, sizes) == ["c", "e", "a", "b", "d"]
    assert schedule.order_due(due, sizes, 2) == ["c", "e"]
    assert schedule.order_due(due, sizes, 0) == []
    assert schedule.order_due(due, {}, 10) == due  # registry order when nothing is known


async def test_due_extracts_and_known_sizes(session):
    now = datetime.now(UTC)
    runs = [  # extract, status, rules_version, digest, finished days ago, source_bytes
        ("big", "succeeded", 3, "d3", 20, 900),  # refresh_days elapsed
        ("small", "succeeded", 3, "d3", 15, 100),
        ("small", "failed", 3, "d3", 1, 120),  # latest known size wins, any status
        ("fresh", "succeeded", 3, "d3", 2, 50),  # not due
        ("oldrules", "succeeded", 1, "d1", 1, 500),  # rules version changed
        ("mid", "succeeded", 3, "other", 1, None),  # digest changed, size unknown
    ]
    for key, status, version, digest, ago, size in runs:
        await f.raw(
            session,
            "insert into venue_ingestion_runs (extract_key, countries, mode, status, rules_version, stats,"
            " finished_at, source_bytes) values (:k, '{XX}', 'full', :status, :v, CAST(:st AS jsonb), :t, :b)",
            k=key,
            status=status,
            v=version,
            st=json.dumps({"rules_digest": digest}),
            t=now - timedelta(days=ago),
            b=size,
        )
    await session.commit()
    due = await schedule.due_extracts(session, REG, list(REG.countries), 3, "d3", now)
    assert due == ["big", "small", "new", "oldrules", "mid"]
    sizes = await schedule.known_sizes(session, due)
    assert sizes == {"big": 900, "small": 120, "oldrules": 500}
    assert schedule.order_due(due, sizes) == ["small", "oldrules", "big", "new", "mid"]
    assert schedule.order_due(due, sizes, 1) == ["small"]
    assert await schedule.due_extracts(session, REG, ["CC"], 3, "d3", now) == []


FAKE_CLI = textwrap.dedent("""
    import json, os, sys, time
    argv = sys.argv[1:]
    out = argv[argv.index("--result-file") + 1]
    state = os.environ["FAKE_STATE"]
    with open(os.path.join(state, "calls"), "a") as fh:
        fh.write(" ".join(argv[: argv.index("--result-file")]) + "\\n")
    mode = os.environ.get("FAKE_MODE", "nothing")
    time.sleep(float(os.environ.get("FAKE_SLEEP", "0")))
    def emit(payload, rc):
        open(out, "w").write(json.dumps(payload) + "\\n")
        sys.exit(rc)
    def res(key, status, run_id):
        return {"extract": key, "status": status, "run_id": run_id, "elapsed_s": 1.0}
    if argv[0] == "scheduled":
        if mode == "nothing":
            emit({"command": "scheduled", "due": [], "selected": [], "deferred": [], "results": []}, 0)
        emit({"command": "scheduled", "due": ["x", "y"], "selected": ["x", "y"], "deferred": [],
              "results": [res("x", "failed", 1), res("y", "blocked", None)]}, 1)
    key = argv[argv.index("--extract") + 1]
    n = len(open(os.path.join(state, "calls")).read().splitlines())
    ok = mode == "recover" and n >= 3  # first retry fails, second succeeds
    emit({"command": "run", "results": [res(key, "succeeded" if ok else "failed", n)]}, 0 if ok else 1)
""")


def _env(tmp: Path, **extra: str) -> dict[str, str]:
    (tmp / "state").mkdir(exist_ok=True)
    (tmp / "fake_cli.py").write_text(FAKE_CLI)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("ROVA_VENUE", "FAKE_"))}
    env.update(
        ROVA_DATABASE_URL="postgresql+asyncpg://unused/unused",
        ROVA_VENUE_WORK_DIR=str(tmp / "work"),
        ROVA_VENUE_LOG_DIR=str(tmp / "logs"),
        ROVA_VENUE_REFRESH_CMD=f"{sys.executable} {tmp / 'fake_cli.py'}",
        ROVA_VENUE_REFRESH_BACKOFF_S="0",
        FAKE_STATE=str(tmp / "state"),
        **extra,
    )
    return env


def _summaries(tmp: Path) -> list[dict]:
    return [json.loads(line) for line in (tmp / "logs" / "venue-refresh.jsonl").read_text().splitlines()]


def _wrapper(env: dict[str, str], *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=60)  # noqa: S603


needs_flock = pytest.mark.skipif(shutil.which("flock") is None, reason="flock(1) not installed")


@needs_flock
def test_wrapper_lock_prevents_a_second_concurrent_run(tmp_path):
    env = _env(tmp_path, FAKE_SLEEP="4")
    cmd = [str(SCRIPT), "--max-extracts", "1"]
    first = subprocess.Popen(cmd, env=env, stderr=subprocess.PIPE, text=True)  # noqa: S603
    calls = tmp_path / "state" / "calls"
    for _ in range(200):  # the first run holds the lock once its CLI has started
        if calls.exists():
            break
        time.sleep(0.05)
    second = _wrapper(env)
    assert second.returncode == 0 and "already running" in second.stderr
    _, err = first.communicate(timeout=60)
    assert first.returncode == 0 and "nothing due" in err
    assert calls.read_text().splitlines() == ["scheduled --max-extracts 1"]  # the second run started no CLI
    assert [s["status"] for s in _summaries(tmp_path)] == ["already_running", "nothing_due"]
    # the lock is released afterwards
    third = _wrapper(env)
    assert third.returncode == 0 and "already running" not in third.stderr


@needs_flock
def test_wrapper_retries_failed_extracts_but_never_resource_blocks(tmp_path):
    env = _env(tmp_path, FAKE_MODE="recover")
    r = _wrapper(env, "--max-extracts", "2", "--keep-extract")
    calls = (tmp_path / "state" / "calls").read_text().splitlines()
    assert calls == [
        "scheduled --max-extracts 2 --keep-extract",
        "run --update --extract x --keep-extract",
        "run --update --extract x --keep-extract",
    ]
    assert r.returncode == 3, r.stderr  # x recovered on the second retry; y stays blocked (not retried)
    s = _summaries(tmp_path)[-1]
    assert s["status"] == "blocked" and s["exit_code"] == 3 and s["cli_attempts"] == 3
    assert s["extracts"]["x"]["status"] == "succeeded" and s["extracts"]["x"]["attempts"] == 3
    assert s["extracts"]["x"]["run_ids"] == [1, 2, 3] and s["extracts"]["y"]["attempts"] == 1
    assert s["due"] == ["x", "y"] and s["succeeded"] == 1 and s["blocked"] == 1 and s["failed"] == 0


@needs_flock
def test_wrapper_exits_non_zero_when_an_extract_finally_fails(tmp_path):
    env = _env(tmp_path, FAKE_MODE="fail", ROVA_VENUE_REFRESH_RETRIES="1")
    r = _wrapper(env)
    assert r.returncode == 1
    assert len((tmp_path / "state" / "calls").read_text().splitlines()) == 2  # one retry only
    s = _summaries(tmp_path)[-1]
    assert s["status"] == "failed" and s["failed"] == 1 and s["extracts"]["x"]["attempts"] == 2
    logs = list((tmp_path / "logs").glob("venue-refresh-*.log"))
    assert len(logs) == 1 and "retry 1/1 for x" in logs[0].read_text()


def test_wrapper_requires_database_url(tmp_path):
    env = _env(tmp_path)
    del env["ROVA_DATABASE_URL"]
    r = _wrapper(env)
    assert r.returncode != 0 and "ROVA_DATABASE_URL is required" in r.stderr
