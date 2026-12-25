"""Streaming extraction from an OSM .osm.pbf extract with pyosmium (the only OSM toolchain in ROVA).

Pass A (filter) reads the full extract three times with C++ tag filters, so only candidate objects reach
Python, and writes them with every referenced way and node into a small filtered PBF (BackReferenceWriter):
  A1  objects carrying a rule key (venue candidates) and administrative boundary relations
  A2  named building ways/relations (Type B association candidates)
  A3  unnamed buildings whose `building` value fits a venue category (Type B candidates)
Pass B (geometry) reads only the filtered file with a node-location index and the area assembler, and yields
records in bounded batches. Nothing country-sized is held in Python memory.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from app.domains.discovery.osm_ingestion import parse_opening_hours
from app.domains.discovery.venues.classify import Rejected, Venue, association_candidate, classify
from app.domains.discovery.venues.config import Rules

TYPE = {"n": "node", "w": "way", "r": "relation"}
SITE_KEYS = ("building",)


@dataclass
class PassStats:
    seconds: dict[str, float] = field(default_factory=dict)
    candidates: Counter = field(default_factory=Counter)  # node/way/relation
    rejected: Counter = field(default_factory=Counter)  # reason
    rejected_by_category: Counter = field(default_factory=Counter)  # "category:reason"
    association_candidates: int = 0
    admin_relations: int = 0
    geometry_errors: Counter = field(default_factory=Counter)
    records: Counter = field(default_factory=Counter)
    reused_checkpoints: int = 0
    place_areas: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "seconds": {k: round(v, 1) for k, v in self.seconds.items()},
            "candidates": dict(self.candidates),
            "rejected": dict(self.rejected.most_common()),
            "rejected_by_category": dict(self.rejected_by_category.most_common()),
            "association_candidates": self.association_candidates,
            "admin_relations": self.admin_relations,
            "geometry_errors": dict(self.geometry_errors),
            "records": dict(self.records),
            "reused_checkpoints": self.reused_checkpoints,
            "place_areas": self.place_areas,
        }


def _closed_or_mp(o: Any) -> bool:
    if o.is_way():
        return o.is_closed()
    return o.is_relation() and o.tags.get("type") in ("multipolygon", "boundary")


PLACE_LEVEL = 100  # pseudo admin level for place polygons in staging
WAY_OFFSET, REL_OFFSET = 10**13, 2 * 10**13  # place polygon ids in the admin staging table


def filter_pass(
    src: str,
    dst_prefix: str,
    rules: Rules,
    admin_levels: set[str],
    languages: list[str],
    stats: PassStats,
    progress: Callable[[str], None] = print,
    stage_rejected: bool = True,
    place_types: tuple[str, ...] = (),
) -> list[str]:
    """`stage_rejected`: also write rejected candidates (with geometry) so rejections can be attributed to a
    country/region. Off for single-country extracts, where rejections are counted per extract instead (this
    keeps millions of unnamed or non-notable lakes, e.g. in Canada and the US, out of the filtered file).
    Polygons that may become notable by area are always written.

    Writes one filtered file per pass (BackReferenceWriter needs ID-ordered input) and returns the paths.
    Each file is written as `<name>.tmp.osm.pbf` and renamed when complete, so an existing final file is a valid
    checkpoint: a restarted run of the same source reuses it instead of reading the extract again."""
    import os

    import osmium
    from osmium import filter as F

    pairs, star = rules.filter_tags()
    pair_set = set(pairs)
    pair_keys = sorted({k for k, _ in pairs})
    building_values = sorted({v for vals in rules.association_building_values.values() for v in vals})
    names = ["a1", "a1s", "a2", "a3"]
    out = [f"{dst_prefix}.{n}.osm.pbf" for n in names]
    W = osmium.osm.WAY | osmium.osm.RELATION

    def venue_pass(o: Any, w: Any, skip_pairs: bool) -> None:
        tags = o.tags
        if skip_pairs and (any((k, tags.get(k)) in pair_set for k in pair_keys) or tags.get("place") in place_types):
            return  # handled by the exact-pair pass
        if tags.get("place") in place_types and tags.get("name") and _closed_or_mp(o):
            w.add(o)  # locality polygon (may also be a venue; pass B decides both)
            stats.place_areas += 1
            return
        if o.is_relation() and tags.get("boundary") == "administrative":
            if not skip_pairs and tags.get("admin_level") in admin_levels:
                w.add(o)
                stats.admin_relations += 1
            return
        res = classify(tags, rules, languages)
        if isinstance(res, Venue):
            w.add(o)
            stats.candidates[o.type_str()] += 1
            return
        if isinstance(res, Rejected):
            stats.rejected[res.reason] += 1
            stats.rejected_by_category[f"{res.category}:{res.reason}"] += 1
            area_candidate = (
                res.reason == "not_notable" and res.category in rules.notability_by_area_m2 and _closed_or_mp(o)
            )
            if stage_rejected or area_candidate:
                w.add(o)
                return
            if _closed_or_mp(o) and association_candidate(tags, rules):
                w.add(o)  # e.g. a non-notable temple outline around a notable temple node
                stats.association_candidates += 1
            return
        if _closed_or_mp(o) and association_candidate(tags, rules):
            w.add(o)
            stats.association_candidates += 1

    def assoc_pass(o: Any, w: Any, skip_named: bool) -> None:
        tags = o.tags
        if any(tags.get(k) is not None for k in rules.filter_keys()):
            return  # handled by the venue passes
        if skip_named and tags.get("name") is not None:
            return  # handled by the named pass
        if _closed_or_mp(o) and association_candidate(tags, rules):
            w.add(o)
            stats.association_candidates += 1

    plan = [
        (
            osmium.FileProcessor(src).with_filter(
                F.TagFilter(*pairs, ("boundary", "administrative"), *[("place", p) for p in place_types])
            ),
            lambda o, w: venue_pass(o, w, False),
        ),
        (osmium.FileProcessor(src).with_filter(F.KeyFilter(*star)), lambda o, w: venue_pass(o, w, True)),
        (
            osmium.FileProcessor(src, W).with_filter(F.KeyFilter("building")).with_filter(F.KeyFilter("name")),
            lambda o, w: assoc_pass(o, w, False),
        ),
        (
            osmium.FileProcessor(src, W).with_filter(F.TagFilter(*[("building", v) for v in building_values])),
            lambda o, w: assoc_pass(o, w, True),
        ),
    ]
    for name, path, (proc, fn) in zip(names, out, plan, strict=True):
        t0 = time.monotonic()
        if os.path.exists(path):
            stats.seconds[f"pass_{name}"] = 0.0
            progress(f"pass {name}: reusing checkpoint {os.path.basename(path)}")
            stats.reused_checkpoints += 1
            continue
        tmp = path.removesuffix(".osm.pbf") + ".tmp.osm.pbf"  # osmium picks the format from the suffix
        with osmium.BackReferenceWriter(tmp, ref_src=src, overwrite=True, remove_tags=True) as w:
            for o in proc:
                fn(o, w)
        os.replace(tmp, path)
        stats.seconds[f"pass_{name}"] = time.monotonic() - t0
        progress(
            f"pass {name}: {time.monotonic() - t0:.0f}s ({sum(stats.candidates.values())} venue candidates, "
            f"{stats.association_candidates} association candidates so far)"
        )
    return out


# Record layouts (tuples, in staging column order; see staging.py).
# venue: osm_type, osm_id, version, ts, gkind, wkb, category, subcategory, sensitive, name, localized(json),
#        alt_names, name_keys, weak_keys, website, hours_raw, hours_json, wikidata, addr_city, filtered
# assoc: osm_type, osm_id, building, name_keys, wkb
# admin: osm_id, admin_level, name, iso2, name_en, sub_iso (ISO3166-2 country prefix), wkb
# member: relation_id, way_id


def geometry_pass(
    path: str,
    rules: Rules,
    admin_levels: set[str],
    languages: list[str],
    stats: PassStats,
    batch: int = 5000,
    place_types: tuple[str, ...] = (),
) -> Iterator[tuple[str, list[tuple]]]:
    """Yields ("venue"|"assoc"|"admin"|"member", records) batches."""
    import osmium
    from osmium import filter as F

    wkb = osmium.geom.WKBFactory()
    buf: dict[str, list[tuple]] = {"venue": [], "assoc": [], "admin": [], "member": []}
    t0 = time.monotonic()

    def push(kind: str, rec: tuple) -> Iterator[tuple[str, list[tuple]]]:
        buf[kind].append(rec)
        stats.records[kind] += 1
        if len(buf[kind]) >= batch:
            out, buf[kind] = buf[kind], []
            yield kind, out

    def venue_rec(
        o: Any, otype: str, oid: int, v: Venue | Rejected, gkind: str, geom: bytes | None, filtered: str | None = None
    ) -> tuple:
        if isinstance(v, Rejected):
            nm = (o.tags.get("name") or "")[:200]
            return (
                otype,
                oid,
                getattr(o, "version", None) or None,
                None,
                gkind,
                geom,
                v.category or "unknown",
                None,
                False,
                nm,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                None,
                v.reason,
            )
        hours = parse_opening_hours(v.opening_hours_raw)
        ts = getattr(o, "timestamp", None)
        return (
            otype,
            oid,
            getattr(o, "version", None) or None,
            ts,
            gkind,
            geom,
            v.category,
            v.subcategory,
            v.sensitive,
            v.name,
            json.dumps(v.localized_names, ensure_ascii=False) if v.localized_names else None,
            v.alt_names or None,
            v.name_keys or None,
            v.weak_keys or None,
            v.website,
            v.opening_hours_raw,
            json.dumps(hours) if hours else None,
            v.wikidata,
            v.addr_city,
            filtered,
        )

    fp = osmium.FileProcessor(path).with_locations().with_areas().with_filter(F.EmptyTagFilter())
    for o in fp:
        tags = o.tags
        try:
            if o.is_area():
                otype, oid = ("way", o.orig_id()) if o.from_way() else ("relation", o.orig_id())
                if not o.from_way() and tags.get("boundary") == "administrative":
                    if tags.get("admin_level") in admin_levels:
                        iso = tags.get("ISO3166-1") or tags.get("ISO3166-1:alpha2")
                        yield from push(
                            "admin",
                            (
                                oid,
                                int(tags.get("admin_level")),
                                (tags.get("name") or "")[:200] or None,
                                iso.upper()[:2] if iso else None,
                                (tags.get("name:en") or "")[:200] or None,
                                (tags.get("ISO3166-2") or "")[:2].upper() or None,
                                bytes.fromhex(wkb.create_multipolygon(o)),
                            ),
                        )
                    continue
                res = classify(tags, rules, languages)
                geom = bytes.fromhex(wkb.create_multipolygon(o))
                if tags.get("place") in place_types and tags.get("name"):
                    pid = (WAY_OFFSET if o.from_way() else REL_OFFSET) + oid
                    yield from push(
                        "admin",
                        (
                            pid,
                            PLACE_LEVEL,
                            tags.get("name")[:200],
                            None,
                            (tags.get("name:en") or "")[:200] or None,
                            None,
                            geom,
                        ),
                    )
                if (
                    isinstance(res, Rejected)
                    and res.reason == "not_notable"
                    and res.category in rules.notability_by_area_m2
                    and isinstance(full := classify(tags, rules, languages, ignore_notability=True), Venue)
                ):
                    # Full record; staging reinstates it if its footprint is large enough.
                    yield from push("venue", venue_rec(o, otype, oid, full, "area", geom, filtered="not_notable"))
                elif res is not None:
                    yield from push("venue", venue_rec(o, otype, oid, res, "area", geom))
                if not isinstance(res, Venue):
                    # Includes rejected venue polygons: a non-notable temple outline can still be the
                    # boundary of a notable temple node inside it.
                    cand = association_candidate(tags, rules)
                    if cand is not None:
                        yield from push("assoc", (otype, oid, cand[0], cand[1] or None, geom))
                continue
            if o.is_node():
                res = classify(tags, rules, languages)
                if res is not None:
                    yield from push(
                        "venue", venue_rec(o, "node", o.id, res, "point", bytes.fromhex(wkb.create_point(o)))
                    )
            elif o.is_way():
                res = classify(tags, rules, languages)
                if res is not None:
                    # Fallback geometry; the assembled area (if any) supersedes it in staging.
                    yield from push(
                        "venue", venue_rec(o, "way", o.id, res, "line", bytes.fromhex(wkb.create_linestring(o)))
                    )
            elif o.is_relation():
                if tags.get("boundary") == "administrative":
                    continue
                res = classify(tags, rules, languages)
                if res is not None:
                    yield from push("venue", venue_rec(o, "relation", o.id, res, "none", None))
                if isinstance(res, Venue):
                    for m in o.members:
                        if m.type == "w":
                            yield from push("member", (o.id, m.ref))
        except Exception as exc:  # noqa: BLE001 - invalid geometry is counted, never fatal
            stats.geometry_errors[type(exc).__name__] += 1
    for kind, rows in buf.items():
        if rows:
            yield kind, rows
    stats.seconds["pass_b"] = stats.seconds.get("pass_b", 0.0) + time.monotonic() - t0
