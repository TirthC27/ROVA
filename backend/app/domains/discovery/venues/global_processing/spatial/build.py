"""Run the spatial steps once per (rules, code, catalogue, countries); each finished step or batch is recorded and
not repeated."""

from __future__ import annotations

import asyncio
import json
import re
import time
import uuid
from collections.abc import Callable, Sequence

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, AsyncSession

from app.domains.discovery.venues.config import rules
from app.domains.discovery.venues.duplicates import _MEASURE_SQL, REVIEW_RADIUS_M, identity_conflicts, names_of
from app.domains.discovery.venues.geo_validation import COASTAL_TOLERANCE_M
from app.domains.discovery.venues.global_processing import guard, versioning
from app.domains.discovery.venues.global_processing.spatial import grouping, results, sql
from app.domains.discovery.venues.global_processing.spatial.rules import spatial_rules

BATCHES = 32
PARALLEL = 6
PAGE = 10_000


def website_key(url: str | None) -> str | None:
    if not url:
        return None
    key = re.sub(r"^(https?://)?(www\.)?", "", url.strip().lower()).split("#")[0].rstrip("/")
    return key or None


async def copy(conn: AsyncConnection, schema: str, table: str, columns: Sequence[str], records: list[tuple]) -> None:
    """Bulk insert. The caller has already run a statement on `conn`, so this is part of its transaction."""
    if records:
        raw = await conn.get_raw_connection()
        await raw.driver_connection.copy_records_to_table(
            table, schema_name=schema, columns=list(columns), records=records
        )


class Builder:
    def __init__(
        self, engine: AsyncEngine, schema: str, countries: Sequence[str] | None, progress: Callable[[str], None]
    ) -> None:
        self.engine = engine
        self.s = guard.check_schema(schema)
        self.countries = sorted(countries) if countries else None
        self.progress = progress
        self.done: set[str] = set()
        self.stats: dict = {"seconds": {}}

    def q(self, statement: str):  # noqa: ANN201
        return text(statement.format(s=self.s) if "{s}" in statement else statement)

    async def prepare(self) -> None:
        async with self.engine.begin() as conn:
            source = (await conn.execute(text(sql.SOURCE_SIGNATURE))).scalar_one()
            signature = json.dumps([versioning.spatial_version(), self.countries, source])
            for statement in sql.TABLES.format(s=self.s).split(";"):
                await conn.execute(text(statement))
            old = (
                await conn.execute(self.q("SELECT value FROM {s}.sp_meta WHERE key = 'signature'"))
            ).scalar_one_or_none()
            if old != signature:
                if old is not None:
                    for name in sql.TABLE_NAMES:
                        await conn.execute(text(f"DROP TABLE {self.s}.sp_{name}"))
                    for statement in sql.TABLES.format(s=self.s).split(";"):
                        await conn.execute(text(statement))
                await conn.execute(self.q("INSERT INTO {s}.sp_meta VALUES ('signature', :v)"), {"v": signature})
            self.done = set((await conn.execute(self.q("SELECT step FROM {s}.sp_step"))).scalars())

    async def step(self, name: str, work) -> None:  # noqa: ANN001
        """`work(conn) -> row count` in one transaction with its completion mark."""
        if name in self.done:
            return
        started = time.monotonic()
        async with self.engine.begin() as conn:
            await conn.execute(text("SET LOCAL jit = off"))
            rows = await work(conn)
            await conn.execute(
                self.q("INSERT INTO {s}.sp_step VALUES (:step, :rows, :seconds)"),
                {"step": name, "rows": rows, "seconds": time.monotonic() - started},
            )
        self.done.add(name)

    async def statement(self, name: str, statement: str, params: dict | None = None) -> None:
        async def work(conn: AsyncConnection) -> int:
            return (await conn.execute(self.q(statement), params or {})).rowcount

        await self.step(name, work)

    async def batched(self, name: str, statement: str, params: dict) -> None:
        gate = asyncio.Semaphore(PARALLEL)

        async def one(batch: int) -> None:
            async with gate:
                await self.statement(f"{name}:{batch}", statement, params | {"batch": batch, "batches": BATCHES})

        outcomes = await asyncio.gather(*(one(i) for i in range(BATCHES)), return_exceptions=True)
        for error in outcomes:
            if isinstance(error, BaseException):
                raise error

    async def timed(self, name: str, work) -> None:  # noqa: ANN001
        started = time.monotonic()
        await work
        self.stats["seconds"][name] = round(time.monotonic() - started, 1)
        self.progress(f"spatial: {name} done in {self.stats['seconds'][name]} s")

    async def keys(self) -> None:
        """sp_dest and sp_name: name keys of every destination (all countries: neighbours may be foreign)."""

        async def work(conn: AsyncConnection) -> int:
            r, after, total = rules(), None, 0
            while page := (await conn.execute(text(sql.DEST_PAGE), {"after": after, "n": PAGE})).all():
                dest, keys = [], []
                for did, cc, status, category, sub, name, alt, localized, site, area, manual, bounded in page:
                    values = [name, *(alt or []), *(localized or {}).values()]
                    names = names_of(values, r)
                    weak = {" ".join(sorted(w)) for w in names.weak}
                    every = sorted(names.full | weak)
                    primary = names_of([name], r).full
                    dest.append(
                        (did, cc, status, category, sub, every, sorted(names.full), sorted(names.tokens),
                         next(iter(primary), ""), website_key(site), area, manual, bounded, len(set(values)))
                    )  # fmt: skip
                    if status == "active":
                        keys += [(k, did) for k in every]
                await copy(conn, self.s, "sp_dest",
                           ("id", "cc", "status", "category", "subcategory", "keys", "full_keys", "tokens",
                            "keytext", "website", "area", "manual", "has_boundary", "name_count"), dest)  # fmt: skip
                await copy(conn, self.s, "sp_name", ("key", "id"), keys)
                total += len(page)
                after = page[-1][0]
            return total

        await self.step("keys", work)

    async def geometry(self) -> None:
        await self.batched("parts", sql.PARTS, {})
        await self.statement("admin", sql.ADMIN)

        async def indexes(conn: AsyncConnection) -> int:
            for statement in sql.INDEXES:
                await conn.execute(self.q(statement))
            for name in ("dest", "part", "admin", "name"):  # sp_same is indexed before it is filled
                await conn.execute(self.q(f"ANALYZE {{s}}.sp_{name}"))
            return 0

        await self.step("indexes", indexes)
        await self.statement("same", sql.SAME)
        await self.statement("key_count", sql.KEY_COUNT)
        await self.statement("web_count", sql.WEB_COUNT)

        async def statistics(conn: AsyncConnection) -> int:
            for name in ("same", "key_count", "web_count"):  # filled after the first ANALYZE
                await conn.execute(self.q(f"ANALYZE {{s}}.sp_{name}"))
            return 0

        await self.step("statistics", statistics)

    async def pairs(self) -> None:
        r, cfg = rules(), spatial_rules()["duplicates"]
        await self.batched(
            "name_pairs",
            sql.NAME_PAIRS,
            {"common": cfg["common_name_min_count"], "radius": REVIEW_RADIUS_M, "countries": self.countries},
        )
        await self.batched(
            "near_pairs",
            sql.NEAR_PAIRS,
            {
                "radius": r.cross_source_radius_m,
                "trigram": cfg["trigram_prefilter"],
                "web_max": cfg["website_max_uses"],
                "countries": self.countries,
            },
        )

    async def parents(self) -> None:
        cfg = spatial_rules()["parent_child"]
        flat = [(p, c) for p, children in cfg["rules"].items() for c in children]
        tolerance = cfg["edge_tolerance_m"]
        await self.batched(
            "parents",
            sql.PARENT,
            {
                "parents": [p for p, _ in flat],
                "children": [c for _, c in flat],
                "tolerance": tolerance,
                "degrees": tolerance / 20_000,  # covers the tolerance up to about 79 degrees latitude
                "countries": self.countries,
            },
        )

    async def candidates(self) -> None:
        await self.step("candidates", self._candidates)

    async def _shared_source(self, conn: AsyncConnection) -> set[tuple[uuid.UUID, uuid.UUID]]:
        limit = spatial_rules()["duplicates"]["shared_source_max_group"]
        out = set()
        async with AsyncSession(bind=conn, join_transaction_mode="create_savepoint") as session:
            for _, ids in await identity_conflicts(session):
                if len(ids) <= limit:
                    out |= {(a, b) for i, a in enumerate(sorted(set(ids))) for b in sorted(set(ids))[i + 1 :]}
        return out

    async def _candidates(self, conn: AsyncConnection) -> int:
        """Measure every generated pair, judge it with the existing rules, cap, group and store."""
        r, cfg = rules(), spatial_rules()["duplicates"]
        common = set(
            (await conn.execute(self.q("SELECT key FROM {s}.sp_key_count WHERE n >= :n"),
                                {"n": cfg["common_name_min_count"]})).scalars()
        )  # fmt: skip
        reviewed = {(a, b): (state, child) for a, b, state, child in await conn.execute(text(sql.REVIEWED))}
        shared = await self._shared_source(conn)
        identical = {
            (a, b)
            for a, b, kind in await conn.execute(self.q(sql.SAME_PAIRS), {"max": cfg["shared_source_max_group"]})
            if kind == "geometry"
        }
        pairs = {(a, b) for a, b in await conn.execute(self.q("SELECT a, b FROM {s}.sp_pair"))}
        pairs |= shared | identical
        pairs |= {p for p, (state, _) in reviewed.items() if state == "duplicate"}
        pairs -= {p for p, (state, _) in reviewed.items() if state in ("distinct", "parent_child")}
        ordered = sorted(pairs)
        found: list[grouping.Candidate] = []
        sides: dict[uuid.UUID, grouping.Side] = {}
        country: dict[uuid.UUID, str] = {}
        for start in range(0, len(ordered), PAGE):
            page = ordered[start : start + PAGE]
            ids = list({i for pair in page for i in pair})
            info, full_keys = {}, {}
            for (did, name, alt, localized, category, sub, site, manual, bounded, area, count, full, cc) in (
                await conn.execute(self.q(sql.SIDES), {"ids": ids})
            ):  # fmt: skip
                names = names_of([name, *(alt or []), *(localized or {}).values()], r)
                info[did] = grouping.Side(
                    id=did, names=names, category=category, subcategory=sub, website=site,
                    rank=(manual, bounded, area or 0.0, site is not None, count),
                )  # fmt: skip
                full_keys[did] = set(full)
                country[did] = cc
            measured = await conn.execute(_MEASURE_SQL, {"a": [p[0] for p in page], "b": [p[1] for p in page]})
            for a, b, point_m, edge_m, overlap, a_holds_b, b_holds_a, area_a, area_b in measured:
                if a not in info or b not in info or point_m is None:
                    continue
                candidate = grouping.judge(
                    info[a], info[b], point_m=point_m, edge_m=edge_m, overlap=overlap, a_holds_b=a_holds_b,
                    b_holds_a=b_holds_a, area_a=area_a, area_b=area_b,
                    common_name=bool(full_keys[a] & full_keys[b] & common),
                    shared_source=(a, b) in shared, identical_geometry=(a, b) in identical, r=r,
                )  # fmt: skip
                if candidate is None and reviewed.get((a, b), ("",))[0] == "duplicate":
                    candidate = grouping.Candidate(
                        first=a, second=b, tier="likely", confidence="HIGH", matching={},
                        point_m=point_m, edge_m=edge_m, overlap=overlap,
                    )  # fmt: skip
                if candidate:
                    if reviewed.get((a, b), ("",))[0] == "duplicate":
                        candidate.matching["reviewed_duplicate"] = True
                    found.append(candidate)
                    sides[a], sides[b] = info[a], info[b]
        kept, dropped = grouping.cap(found)
        member_group: dict[uuid.UUID, str] = {}
        group_rows = []
        by_pair = {(c.first, c.second): c for c in kept}
        order = ("LOW", "MEDIUM", "HIGH")
        for members in grouping.groups(kept):
            gid = grouping.group_id(members)
            confidence = min(
                (by_pair[(a, b)].confidence for i, a in enumerate(members) for b in members[i + 1 :]),
                key=order.index,
            )
            best = grouping.canonical(members, {m: sides[m].rank for m in members})
            group_rows.append((gid, [str(m) for m in members], None if best is None else str(best), confidence))
            member_group.update(dict.fromkeys(members, gid))
        candidate_rows = [
            (grouping.candidate_id(c.first, c.second),
             member_group.get(c.first) if member_group.get(c.first) == member_group.get(c.second) else None,
             c.first, c.second, country[c.first], c.tier, c.confidence,
             json.dumps(c.matching, sort_keys=True), c.conflicting, c.point_m, c.edge_m, c.overlap)
            for c in kept
        ]  # fmt: skip
        await copy(conn, self.s, "sp_candidate",
                   ("candidate_id", "group_id", "a", "b", "cc", "tier", "confidence", "matching", "conflicting",
                    "point_m", "edge_m", "overlap"), candidate_rows)  # fmt: skip
        await copy(conn, self.s, "sp_group", ("group_id", "members", "canonical", "confidence"), group_rows)
        # A likely duplicate is one place, not a part of it.
        likely = [(c.first, c.second) for c in kept if c.tier == "likely"]
        blocked = likely + [p for p, (state, _) in reviewed.items() if state in ("distinct", "parent_child")]
        if blocked:
            await conn.execute(
                self.q(
                    "DELETE FROM {s}.sp_parent s USING unnest(CAST(:a AS uuid[]), CAST(:b AS uuid[])) u(a, b) "
                    "WHERE (s.child = u.a AND s.parent = u.b) OR (s.child = u.b AND s.parent = u.a)"
                ),
                {"a": [p[0] for p in blocked], "b": [p[1] for p in blocked]},
            )
        # Existing reviewed relationships are kept as they are and replace any suggestion for that child.
        for (a, b), (state, child) in sorted(reviewed.items()):
            if state != "parent_child" or child not in (str(a), str(b)):
                continue
            kid, parent = (a, b) if child == str(a) else (b, a)
            await conn.execute(
                self.q(
                    "INSERT INTO {s}.sp_parent SELECT :c, :p, cc, 'reviewed_parent_child', 'HIGH', :e "
                    "FROM {s}.sp_dest WHERE id = :c ON CONFLICT (child) DO UPDATE SET parent = :p, "
                    "relationship = 'reviewed_parent_child', confidence = 'HIGH', evidence = :e"
                ),
                {"c": kid, "p": parent, "e": '{"source":"destination_duplicate_reviews"}'},
            )
        self.stats["pairs_dropped_by_cap"] = dropped
        return len(candidate_rows)

    async def run(self) -> dict:
        await self.prepare()
        await self.timed("name_keys", self.keys())
        await self.timed("geometry_index", self.geometry())
        await self.timed(
            "geography_checks",
            self.batched("geo", sql.GEO, {"countries": self.countries, "tol": COASTAL_TOLERANCE_M}),
        )
        await self.timed("pair_generation", self.pairs())
        await self.timed("parent_child", self.parents())
        await self.timed("candidates", self.candidates())
        await self.timed("results", self.step("results", lambda conn: results.assemble(conn, self.s)))
        async with self.engine.connect() as conn:
            for name, statement in {
                "pairs_generated": "SELECT count(*) FROM {s}.sp_pair",
                "candidates": "SELECT count(*) FROM {s}.sp_candidate",
                "likely_candidates": "SELECT count(*) FROM {s}.sp_candidate WHERE tier = 'likely'",
                "groups": "SELECT count(*) FROM {s}.sp_group",
                "parent_child": "SELECT count(*) FROM {s}.sp_parent",
                "assessed": "SELECT count(*) FROM {s}.sp_result",
            }.items():
                self.stats[name] = (await conn.execute(self.q(statement))).scalar_one()
        return self.stats
