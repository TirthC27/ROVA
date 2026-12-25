"""The single OSM venue ingestion pipeline: one extract (optionally one region) per run.

    select extract -> check disk/memory -> download (resumable, MD5-verified) -> pass A filter -> pass B
    geometry -> staging (validate, attribute, dedupe, associate) -> resolve stable ids -> upsert -> deactivate
    missing -> report -> clean up files this run created

Modes: `full` (import or refresh), `update` (skip when the source sequence has not advanced since the last
successful run), `dry_run` (everything except writes to destinations/places/refs).

Safety:
* A PostgreSQL advisory lock allows one run per extract at a time. A `running` row found while holding the lock
  belongs to a dead process and is marked `failed` (interrupted); its staging tables are dropped.
* Writes are idempotent (upsert by stable id, content hash), batched and committed per batch, so an interrupted
  run can simply be restarted. Deactivation runs only after a complete pass.
* Runs in its own process with its own connections; the API is never blocked by long transactions.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re
import resource
import shutil
import socket
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from app.core.config import get_settings
from app.core.db import utcnow
from app.domains.discovery.models import DestinationCategory, VenueIngestionRun
from app.domains.discovery.venues import staging, upsert
from app.domains.discovery.venues.config import Country, Extract, Registry, Rules, registry, rules
from app.domains.discovery.venues.extract import PassStats, filter_pass, geometry_pass

log = logging.getLogger("rova.venues")
USER_AGENT = "ROVA-backend/0.1 (https://github.com/TirthC27/ROVA; venue ingestion)"
LOCK_NS = 7_000_001
DISK_FACTOR = 1.25  # extract + filtered file + headroom
DISK_MARGIN = 2 * 1024**3
MIN_MEM_AVAILABLE = 2 * 1024**3


class ResourceConstraint(RuntimeError):
    """The environment cannot safely process this extract. Message states the exact constraint."""


class AlreadyRunning(RuntimeError):
    pass


@dataclass
class Options:
    extract: str
    region: str | None = None
    mode: str = "full"  # full | update | dry_run
    pbf: str | None = None  # use an existing local file (never deleted by the pipeline)
    work_dir: str = "./var/osm"
    keep_extract: bool = False
    force: bool = False
    allow_mass_deactivation: bool = False
    keep_staging: bool = False  # diagnostics: leave venue_staging.*_<run> tables for inspection


def _mem_available() -> int | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except OSError:
        return None
    return None


def _peak_rss() -> int:
    self_kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    kb = max(self_kb, resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)
    return kb * 1024


def _cpu_s(since: dict[str, float] | None = None) -> dict[str, float]:
    """User/system CPU seconds of this process plus waited-for children, minus a snapshot taken at run start
    (one process can run several extracts)."""
    me, ch = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    now = {"cpu_user_s": me.ru_utime + ch.ru_utime, "cpu_system_s": me.ru_stime + ch.ru_stime}
    return {k: round(v - (since or {}).get(k, 0.0), 1) for k, v in now.items()}


async def remote_state(ex: Extract, client: httpx.AsyncClient) -> dict[str, Any]:
    """Geofabrik replication state (sequence number + timestamp) and the extract's size and MD5."""
    out: dict[str, Any] = {}
    if ex.updates:
        r = await client.get(f"{ex.updates}/state.txt")
        r.raise_for_status()
        for line in r.text.splitlines():
            if line.startswith("sequenceNumber="):
                out["sequence"] = int(line.split("=", 1)[1])
            elif line.startswith("timestamp="):
                out["timestamp"] = datetime.fromisoformat(
                    line.split("=", 1)[1].replace("\\:", ":").replace("Z", "+00:00")
                )
    h = await client.head(ex.url, follow_redirects=True)
    h.raise_for_status()
    # `-latest` redirects to a dated file; pin it so a resumed download cannot mix two versions.
    out["url"] = str(h.url)
    out["bytes"] = int(h.headers.get("content-length", 0)) or None
    m = await client.get(out["url"] + ".md5", follow_redirects=True)
    if m.status_code == 200 and re.match(r"^[0-9a-f]{32}\b", m.text):
        out["md5"] = m.text[:32]
    return out


def check_resources(work_dir: Path, need_bytes: int | None) -> dict[str, Any]:
    work_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(work_dir).free
    mem = _mem_available()
    info = {"disk_free_bytes": free, "mem_available_bytes": mem, "cpus": os.cpu_count()}
    if need_bytes is not None:
        required = int(need_bytes * DISK_FACTOR) + DISK_MARGIN
        info["disk_required_bytes"] = required
        if free < required:
            raise ResourceConstraint(
                f"disk: {free / 1e9:.1f} GB free in {work_dir}, {required / 1e9:.1f} GB "
                f"required for a {need_bytes / 1e9:.1f} GB extract"
            )
    if mem is not None and mem < MIN_MEM_AVAILABLE:
        raise ResourceConstraint(f"memory: {mem / 1e9:.1f} GB available, {MIN_MEM_AVAILABLE / 1e9:.0f} GB required")
    return info


DOWNLOAD_CHUNK = 64 * 1024**2
SLOW_WINDOW_S = 30
SLOW_MIN_BPS = 1_000_000


class SlowTransfer(httpx.TransportError):
    """A connection that stays below SLOW_MIN_BPS for SLOW_WINDOW_S is dropped and the range is resumed."""


async def download(
    url: str,
    dest: Path,
    expected_md5: str | None,
    client: httpx.AsyncClient,
    progress: Callable[[str], None],
    total: int | None = None,
    attempts: int = 6,
) -> tuple[int, str, float]:
    """Resumable download to `dest.part` in sequential 256 MB HTTP Range requests (short requests survive
    proxies that slow down long transfers), each retried with backoff on network errors. Verified with
    Geofabrik's MD5, then renamed. A partial file survives an interrupted process and is resumed next time."""
    part = dest.with_suffix(dest.suffix + ".part")
    t0 = time.monotonic()
    last_report = 0.0
    while True:
        pos = part.stat().st_size if part.exists() else 0
        if total is not None and pos >= total:
            break
        end = pos + DOWNLOAD_CHUNK - 1 if total is not None else None
        headers = {"Range": f"bytes={pos}-{'' if end is None else min(end, total - 1)}"}  # type: ignore[operator]
        for attempt in range(1, attempts + 1):
            pos = part.stat().st_size if part.exists() else 0  # a dropped attempt may have written bytes
            if total is not None:
                headers = {"Range": f"bytes={pos}-{min(pos + DOWNLOAD_CHUNK, total) - 1}"}
            try:
                async with client.stream("GET", url, headers=headers, follow_redirects=True) as r:
                    if r.status_code == 416:
                        total = pos
                        break
                    if r.status_code == 200:
                        pos, total = 0, int(r.headers.get("content-length", 0)) or None  # no range support
                    elif r.status_code != 206:
                        r.raise_for_status()
                    elif total is None and "/" in r.headers.get("content-range", ""):
                        total = int(r.headers["content-range"].rsplit("/", 1)[1])
                    with part.open("ab" if pos else "wb") as f:
                        w0, b0 = time.monotonic(), 0
                        async for chunk in r.aiter_bytes(1 << 20):
                            f.write(chunk)
                            b0 += len(chunk)
                            if (el := time.monotonic() - w0) > SLOW_WINDOW_S:
                                if b0 / el < SLOW_MIN_BPS:
                                    raise SlowTransfer(f"{b0 / el / 1e6:.2f} MB/s")
                                w0, b0 = time.monotonic(), 0
                break
            except httpx.TransportError as exc:
                if attempt == attempts:
                    raise
                progress(f"download interrupted ({type(exc).__name__} {exc}); retry {attempt}/{attempts - 1}")
                await asyncio.sleep(1 if isinstance(exc, SlowTransfer) else min(60, 5 * 2**attempt))
        if time.monotonic() - last_report > 60:
            progress(f"download: {part.stat().st_size / 1e6:.0f} of {(total or 0) / 1e6:.0f} MB")
            last_report = time.monotonic()
        if total is None or part.stat().st_size >= total:
            break
    md5 = hashlib.md5(usedforsecurity=False)
    with part.open("rb") as f:
        while b := f.read(1 << 22):
            md5.update(b)
    digest = md5.hexdigest()
    if expected_md5 and digest != expected_md5:
        part.unlink()
        raise RuntimeError(f"MD5 mismatch for {url}: got {digest}, expected {expected_md5}")
    part.rename(dest)
    return dest.stat().st_size, digest, time.monotonic() - t0


def pbf_header(path: str) -> dict[str, Any]:
    import osmium

    r = osmium.io.Reader(path, osmium.osm.NOTHING)
    try:
        h = r.header()
        seq = h.get("osmosis_replication_sequence_number")
        ts = h.get("osmosis_replication_timestamp") or h.get("timestamp")
    finally:
        r.close()
    return {
        "sequence": int(seq) if seq and seq.isdigit() else None,
        "timestamp": datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None,
    }


async def _lock(conn: AsyncConnection, key: str) -> bool:
    return bool(
        (await conn.execute(text("SELECT pg_try_advisory_lock(:ns, hashtext(:k))"), {"ns": LOCK_NS, "k": key})).scalar()
    )


async def last_success(conn: AsyncConnection, extract: str, region: str | None) -> Any:
    """Latest successful run row (a Core row: a Connection, not a Session, executes the query)."""
    q = select(VenueIngestionRun).where(
        VenueIngestionRun.extract_key == extract, VenueIngestionRun.status == "succeeded"
    )
    q = q.where(VenueIngestionRun.region_key.is_(None) if region is None else VenueIngestionRun.region_key == region)
    return (await conn.execute(q.order_by(VenueIngestionRun.finished_at.desc()).limit(1))).first()


async def _db_bytes(conn: AsyncConnection) -> dict[str, int]:
    rows = (
        await conn.execute(
            text("""
        SELECT 'database', pg_database_size(current_database())
        UNION ALL SELECT 'destinations_total', pg_total_relation_size('destinations')
        UNION ALL SELECT 'destinations_indexes', pg_indexes_size('destinations')
        UNION ALL SELECT 'destinations_location_gist', pg_relation_size('idx_destinations_location')
        UNION ALL SELECT 'destination_osm_refs_total', pg_total_relation_size('destination_osm_refs')
        UNION ALL SELECT 'places_total', pg_total_relation_size('places')""")
        )
    ).all()
    return {k: int(v) for k, v in rows}


async def _staging_bytes(conn: AsyncConnection, run: int) -> int:
    return int(
        (
            await conn.execute(
                text(
                    "SELECT coalesce(sum(pg_total_relation_size(format('%I.%I', schemaname, tablename))), 0) "
                    "FROM pg_tables WHERE schemaname = 'venue_staging' AND tablename LIKE :p"
                ),
                {"p": f"%\\_{int(run)}"},
            )
        ).scalar()
    )


async def _next_batch(it: Any) -> Any:
    return await asyncio.to_thread(next, it, None)


async def run(
    opts: Options,
    progress: Callable[[str], None] = print,
    engine: AsyncEngine | None = None,
    reg: Registry | None = None,
    rs: Rules | None = None,
) -> dict[str, Any]:
    reg, rs = reg or registry(), rs or rules()
    ex = reg.extracts[opts.extract]
    region = reg.regions[opts.region] if opts.region else None
    if region and region.extract != ex.key:
        raise ValueError(f"region {region.key} uses extract {region.extract}, not {ex.key}")
    countries: list[Country] = [reg.countries[c] for c in ([region.country] if region else ex.countries)]
    own_engine = engine is None
    engine = engine or create_async_engine(
        get_settings().database_url,
        pool_size=3,
        max_overflow=0,
        connect_args={"server_settings": {"application_name": "rova-venues"}},
    )
    work = Path(opts.work_dir).resolve()
    timings: dict[str, float] = {}
    st: Counter = Counter()
    created_files: list[Path] = []
    t_start = time.monotonic()
    cpu0 = _cpu_s()
    try:
        async with engine.connect() as lockc, engine.connect() as conn:
            await lockc.commit()
            if not await _lock(lockc, ex.key):
                raise AlreadyRunning(f"another import of extract {ex.key} is running")
            # The session-level advisory lock outlives the transaction. Ending it keeps this connection "idle"
            # instead of "idle in transaction" with a snapshot (backend_xmin) held for the whole run, which
            # stopped vacuum and page pruning from removing the dead row versions the write phase creates.
            await lockc.commit()
            known = set((await conn.execute(select(DestinationCategory.code))).scalars())
            if missing := sorted(set(rs.categories) - known):
                raise RuntimeError(f"categories missing in the database (run migrations): {missing}")
            interrupted = (
                (
                    await conn.execute(
                        update(VenueIngestionRun)
                        .where(VenueIngestionRun.extract_key == ex.key, VenueIngestionRun.status == "running")
                        .values(
                            status="failed", error="interrupted (process ended before completion)", finished_at=utcnow()
                        )
                        .returning(VenueIngestionRun.id)
                    )
                )
                .scalars()
                .all()
            )
            running = set(
                (
                    await conn.execute(select(VenueIngestionRun.id).where(VenueIngestionRun.status == "running"))
                ).scalars()
            )
            dropped = await staging.drop_orphans(conn, keep=running)
            await conn.commit()
            if interrupted or dropped:
                progress(f"recovered: runs {list(interrupted)} marked interrupted; dropped staging {dropped}")

            async with httpx.AsyncClient(
                timeout=httpx.Timeout(60, read=120), headers={"User-Agent": USER_AGENT}
            ) as client:
                remote = {} if opts.pbf else await remote_state(ex, client)
                prev = await last_success(conn, ex.key, opts.region)
                if (
                    opts.mode == "update"
                    and not opts.force
                    and prev
                    and prev.source_sequence is not None
                    and remote.get("sequence") is not None
                    and remote["sequence"] <= prev.source_sequence
                    and prev.rules_version == rs.version  # a new rule set always re-processes the extract
                    and (prev.stats or {}).get("rules_digest") in (None, _rules_digest())
                ):
                    await conn.execute(
                        VenueIngestionRun.__table__.insert().values(
                            extract_key=ex.key,
                            region_key=opts.region,
                            countries=[c.code for c in countries],
                            mode="update",
                            status="skipped",
                            source_url=ex.url,
                            source_sequence=remote.get("sequence"),
                            source_timestamp=remote.get("timestamp"),
                            rules_version=rs.version,
                            finished_at=utcnow(),
                            stats={"reason": "source not newer than last successful run", "last_success_run": prev.id},
                        )
                    )
                    await conn.commit()
                    progress(f"{ex.key}: up to date (sequence {remote['sequence']}), skipped")
                    return {"status": "skipped", "extract": ex.key}
                res_info = check_resources(work, None if opts.pbf else remote.get("bytes"))
                run_id = int(
                    (
                        await conn.execute(
                            VenueIngestionRun.__table__.insert()
                            .values(
                                extract_key=ex.key,
                                region_key=opts.region,
                                countries=[c.code for c in countries],
                                mode=opts.mode,
                                status="running",
                                source_url=opts.pbf or ex.url,
                                rules_version=rs.version,
                                heartbeat_at=utcnow(),
                            )
                            .returning(VenueIngestionRun.id)
                        )
                    ).scalar_one()
                )
                await conn.commit()
                progress(f"run {run_id}: {ex.key}{' / ' + opts.region if opts.region else ''} ({opts.mode})")

                async def heartbeat() -> None:
                    await conn.execute(
                        update(VenueIngestionRun).where(VenueIngestionRun.id == run_id).values(heartbeat_at=utcnow())
                    )
                    await conn.commit()

                try:
                    t0 = time.monotonic()
                    if opts.pbf:
                        pbf = Path(opts.pbf).resolve()
                        size, md5 = pbf.stat().st_size, None
                    else:
                        stamp = remote.get("sequence") or datetime.now(UTC).strftime("%Y%m%d")
                        pbf = work / f"{ex.key}-{stamp}.osm.pbf"
                        if pbf.exists():
                            size, md5 = pbf.stat().st_size, None
                            progress(f"reusing downloaded {pbf.name}")
                        else:
                            size, md5, secs = await download(
                                remote.get("url", ex.url),
                                pbf,
                                remote.get("md5"),
                                client,
                                progress,
                                total=remote.get("bytes"),
                            )
                            progress(f"downloaded {size / 1e6:.0f} MB in {secs:.0f}s")
                        if not opts.keep_extract:
                            created_files.append(pbf)
                    timings["download"] = time.monotonic() - t0
                    head = pbf_header(str(pbf))
                    await conn.execute(
                        update(VenueIngestionRun)
                        .where(VenueIngestionRun.id == run_id)
                        .values(
                            source_sequence=head["sequence"] or remote.get("sequence"),
                            source_timestamp=head["timestamp"] or remote.get("timestamp"),
                            source_bytes=size,
                            source_md5=md5,
                        )
                    )
                    await conn.commit()

                    admin_levels = {"2"} | {
                        str(lvl)
                        for c in countries
                        for lvl in (*c.region_levels, *c.district_levels, *c.locality_levels)
                    }
                    langs = sorted({lang for c in countries for lang in c.languages})
                    stage_rejected = region is not None or len(ex.countries) > 1
                    place_types = tuple(sorted({p for c in countries for p in c.locality_places}))
                    # Checkpoint name: same source file + same rules/admin levels => same filtered files.
                    fp = hashlib.sha256(
                        f"{pbf.name}|{size}|{int(pbf.stat().st_mtime)}|{_rules_digest()}|{sorted(admin_levels)}|"
                        f"{langs}|{stage_rejected}|{place_types}".encode()
                    ).hexdigest()[:12]
                    prefix = work / f"{ex.key}-{fp}.filtered"
                    created_files += [Path(f"{prefix}.{n}.osm.pbf") for n in ("a1", "a1s", "a2", "a3")]
                    ps = PassStats()
                    staging.SLOW.clear()
                    t0 = time.monotonic()
                    filtered = await asyncio.to_thread(
                        filter_pass,
                        str(pbf),
                        str(prefix),
                        rs,
                        admin_levels,
                        langs,
                        ps,
                        progress,
                        stage_rejected,
                        place_types,
                    )
                    timings["pass_a_filter"] = time.monotonic() - t0
                    filtered_bytes = sum(Path(f).stat().st_size for f in filtered)
                    progress(f"filtered extract: {filtered_bytes / 1e6:.1f} MB ({timings['pass_a_filter']:.0f}s)")
                    await heartbeat()

                    t0 = time.monotonic()
                    await staging.drop(conn, run_id)
                    await staging.create(conn, run_id)
                    await conn.commit()
                    n = 0
                    for fpath in filtered:
                        it = geometry_pass(fpath, rs, admin_levels, langs, ps, place_types=place_types)
                        while (item := await _next_batch(it)) is not None:
                            kind, records = item
                            await staging.copy(conn, run_id, kind, records)
                            n += 1
                            if n % 50 == 0:
                                await conn.commit()
                                await heartbeat()
                    await conn.commit()
                    timings["pass_b_geometry_and_load"] = time.monotonic() - t0
                    progress(f"staged {dict(ps.records)} ({timings['pass_b_geometry_and_load']:.0f}s)")

                    for name, step in (
                        ("validate_geometry", lambda: staging.prepare_geometry(conn, run_id, rs, st)),
                        (
                            "assign_admin",
                            lambda: staging.assign_admin(
                                conn,
                                run_id,
                                countries,
                                region.admin_region if region else None,
                                st,
                                configured=list(reg.countries),
                            ),
                        ),
                        ("deduplicate", lambda: staging.deduplicate(conn, run_id, rs, st)),
                        ("associate", lambda: staging.associate(conn, run_id, rs, st)),
                        ("finalize", lambda: staging.finalize(conn, run_id, countries, st)),
                    ):
                        t0 = time.monotonic()
                        await step()
                        await conn.commit()
                        timings[name] = time.monotonic() - t0
                        progress(f"{name}: {timings[name]:.0f}s")
                        await heartbeat()

                    osm_src, bsrc, wd_src = await upsert.source_ids(conn)
                    await conn.commit()
                    t0 = time.monotonic()
                    await upsert.resolve_ids(conn, run_id, rs, osm_src, wd_src, st)
                    await conn.commit()
                    timings["resolve_ids"] = time.monotonic() - t0
                    summary = await staging.summary(conn, run_id)
                    summary["link_kinds"] = dict(
                        (
                            await conn.execute(
                                text(
                                    f"SELECT link_kind, count(*) FROM {staging.t(run_id, 'v')} WHERE reject IS NULL "
                                    "AND primary_sid IS NULL GROUP BY 1"
                                )
                            )
                        ).all()
                    )
                    staging_bytes = await _staging_bytes(conn, run_id)
                    if opts.mode != "dry_run":
                        t0 = time.monotonic()
                        await upsert.upsert_places(
                            conn, run_id, countries, region.admin_region if region else None, bsrc, st
                        )
                        await conn.commit()
                        timings["write_places"] = time.monotonic() - t0
                        t1 = time.monotonic()
                        await upsert.write_destinations(conn, run_id, osm_src, bsrc, st, heartbeat)
                        timings["write_destinations"] = time.monotonic() - t1
                        await upsert.deactivate_missing(
                            conn,
                            run_id,
                            osm_src,
                            [c.code for c in countries],
                            region.admin_region if region else None,
                            opts.allow_mass_deactivation,
                            st,
                        )
                        await conn.execute(
                            text("UPDATE data_sources SET last_success_at = now() WHERE id IN (:a, :b)"),
                            {"a": osm_src, "b": bsrc},
                        )
                        await conn.commit()
                        timings["write"] = time.monotonic() - t0
                        await conn.execute(text("ANALYZE destinations"))
                        await conn.commit()
                    stats = {
                        "extract": ex.key,
                        "region": opts.region,
                        "countries": [c.code for c in countries],
                        "host": {"hostname": socket.gethostname(), **res_info},
                        "source": {
                            "url": ex.url if not opts.pbf else str(pbf),
                            "bytes": size,
                            "sequence": head["sequence"],
                            "timestamp": head["timestamp"].isoformat() if head["timestamp"] else None,
                        },
                        "filtered_bytes": filtered_bytes,
                        "staging_bytes": staging_bytes,
                        "peak_temp_disk_bytes": (size if created_files and pbf in created_files else 0)
                        + filtered_bytes,
                        "peak_rss_bytes": _peak_rss(),
                        **_cpu_s(cpu0),
                        "timings_s": {k: round(v, 1) for k, v in timings.items()},
                        "extract_passes": ps.as_dict(),
                        "rejected_staged_per_country": stage_rejected,
                        "rules_digest": _rules_digest(),
                        "write_settings": _write_settings(),
                        "staging": summary,
                        "counters": dict(st),
                        "db_bytes_after": await _db_bytes(conn),
                        "slow_statements": list(staging.SLOW),
                    }
                    stats["timings_s"]["total"] = round(time.monotonic() - t_start, 1)
                    if not opts.keep_staging:
                        await staging.drop(conn, run_id)
                    await conn.execute(
                        update(VenueIngestionRun)
                        .where(VenueIngestionRun.id == run_id)
                        .values(
                            status="dry_run" if opts.mode == "dry_run" else "succeeded",
                            finished_at=utcnow(),
                            stats=_jsonable(stats),
                        )
                    )
                    await conn.commit()
                    for f in created_files:
                        f.unlink(missing_ok=True)
                    progress(
                        f"run {run_id} {'dry run' if opts.mode == 'dry_run' else 'succeeded'} in "
                        f"{stats['timings_s']['total']:.0f}s"
                    )
                    return {"status": "succeeded", "run_id": run_id, **stats}
                except BaseException as exc:
                    await conn.rollback()
                    await staging.drop(conn, run_id)
                    await conn.execute(
                        update(VenueIngestionRun)
                        .where(VenueIngestionRun.id == run_id)
                        .values(
                            status="failed",
                            finished_at=utcnow(),
                            error=f"{type(exc).__name__}: {exc}"[:4000],
                            stats=_jsonable(
                                {
                                    "counters": dict(st),
                                    "timings_s": timings,
                                    "peak_rss_bytes": _peak_rss(),
                                    **_cpu_s(cpu0),
                                }
                            ),
                        )
                    )
                    await conn.commit()
                    # Keep the downloaded extract and completed filtered files as checkpoints for the retry
                    # (partial files only ever exist as *.tmp and are removed).
                    for f in work.glob(f"{ex.key}-*.filtered.*.tmp.osm.pbf"):
                        f.unlink(missing_ok=True)
                    raise
    finally:
        if own_engine:
            await engine.dispose()


def _write_settings() -> dict[str, Any]:
    cfg = get_settings()
    return {
        "batch": cfg.venue_write_batch,
        "pause_ms": cfg.venue_write_pause_ms,
        "async_commit": cfg.venue_write_async_commit,
    }


def _rules_digest() -> str:
    from app.domains.discovery.venues.config import rules_digest

    return rules_digest()


def _jsonable(o: Any) -> Any:
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [_jsonable(v) for v in o]
    if isinstance(o, datetime):
        return o.isoformat()
    if isinstance(o, int | float | str | bool) or o is None:
        return o
    return str(o)
