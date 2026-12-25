"""Load and validate the venue rule set (venue_rules.yaml) and the country registry (countries.yaml).

Both files are configuration: categories, OSM tag rules, exclusions, dedup thresholds and per-country admin
levels live there, not in code. Loading fails loudly on anything inconsistent (unknown category in a rule,
unknown extract in a country, an excluded country configured).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CONFIG_DIR = Path(__file__).resolve().parent / "config"
ISO2 = re.compile(r"^[A-Z]{2}$")
CODE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")  # category codes and building values are used in SQL VALUES lists

TagMatch = dict[str, Any]  # key -> str | list[str] | "*" | ABSENT (unless entries only)
ABSENT = "!*"  # in an `unless` entry: the key must not be present


def _norm_match(m: dict[str, Any] | None, where: str, allow_absent: bool = False) -> TagMatch:
    out: TagMatch = {}
    for k, v in (m or {}).items():
        if isinstance(v, bool) or v is None:
            raise ValueError(f"{where}: value for {k!r} must be quoted (YAML turned it into {v!r})")
        vals = v if isinstance(v, list) else [v]
        if ABSENT in [str(x) for x in vals] and not (allow_absent and not isinstance(v, list)):
            raise ValueError(f"{where}: {ABSENT!r} (key absent) is only allowed as the single value in an unless entry")
        out[str(k)] = [str(x) for x in v] if isinstance(v, list) else str(v)
    if allow_absent and out and all(v == ABSENT for v in out.values()):
        raise ValueError(f"{where}: an unless entry needs at least one key that must be present")
    return out


def _norm_unless(u: Any, where: str) -> list[TagMatch] | None:
    """`unless` is one tag match or a list of them (any-of). Within an entry every key must match; ABSENT ("!*")
    requires the key to be missing (e.g. a plain building: `{building: "yes", amenity: "!*"}`)."""
    if not u:
        return None
    items = u if isinstance(u, list) else [u]
    return [_norm_match(x, where, allow_absent=True) for x in items] or None


def matches_any(tags: Any, ms: list[TagMatch] | None) -> bool:
    return bool(ms) and any(matches(tags, m) for m in ms)  # type: ignore[union-attr]


def matches(tags: Any, m: TagMatch) -> bool:
    """`tags` is any mapping-like object with `get` (dict or osmium TagList)."""
    for k, want in m.items():
        have = tags.get(k)
        if want == ABSENT:
            if have is not None:
                return False
            continue
        if have is None:
            return False
        if want == "*":
            continue
        if isinstance(want, list):
            if have not in want:
                return False
        elif have != want:
            return False
    return True


def any_signal(tags: Any, signals: list[str]) -> bool:
    for s in signals:
        if "=" in s:
            k, v = s.split("=", 1)
            if tags.get(k) == v:
                return True
        elif tags.get(s) is not None:
            return True
    return False


@dataclass(frozen=True)
class Category:
    code: str
    label: str
    group: str
    similarity_group: str
    theme: str | None
    max_boundary_km2: float
    sensitive: bool = False


@dataclass(frozen=True)
class Rule:
    category: str
    match: TagMatch
    unless: list[TagMatch] | None = None  # any-of: the rule does not apply if ANY entry matches
    require_any: list[str] | None = None
    subcategory: str | None = None
    subcategory_from: str | None = None
    subcategory_map: dict[str, str] | None = None
    subcategory_default: str | None = None
    sensitive: bool = False
    exclude_name_words: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Exclusion:
    reason: str
    match: TagMatch
    unless: TagMatch | None = None


@dataclass(frozen=True)
class Rules:
    version: int
    categories: dict[str, Category]
    rules: list[Rule]
    exclusions: list[Exclusion]
    primary_name_keys: list[str]
    alt_name_keys: list[str]
    always_languages: list[str]
    stopwords: frozenset[str]
    generic_words: frozenset[str]
    notability_by_area_m2: dict[str, float]
    point_merge_radius_m: float
    polygon_overlap_ratio: float
    cross_source_radius_m: float
    compatible_sets: list[frozenset[str]]
    association_max_area_m2: float
    association_building_values: dict[str, list[str]]
    boundary_min_area_m2: float
    boundary_repair_max_area_change: float
    simplify_tolerance_m: float

    def filter_keys(self) -> list[str]:
        """The first key of every rule's match (sufficient as a pre-filter: a rule needs all its keys)."""
        return sorted({next(iter(r.match)) for r in self.rules})

    def filter_tags(self) -> tuple[list[tuple[str, str]], list[str]]:
        """C++ pre-filter: exact (key, value) pairs of each rule's first key, plus keys matched with "*"."""
        pairs: set[tuple[str, str]] = set()
        star: set[str] = set()
        for r in self.rules:
            k, v = next(iter(r.match.items()))
            if v == "*":
                star.add(k)
            else:
                pairs |= {(k, x) for x in (v if isinstance(v, list) else [v])}
        return sorted(pairs), sorted(star)

    def compatible_pairs(self) -> set[tuple[str, str]]:
        pairs = {(c, c) for c in self.categories}
        for s in self.compatible_sets:
            pairs |= {(a, b) for a in s for b in s}
        return pairs


@dataclass(frozen=True)
class Extract:
    key: str
    url: str
    updates: str | None
    countries: list[str]


@dataclass(frozen=True)
class Country:
    code: str
    name: str
    extract: str
    timezone: str | None
    timezone_by_region: dict[str, str]
    languages: list[str]
    region_levels: list[int]
    district_levels: list[int]
    locality_levels: list[int]
    refresh_days: int
    # OSM place polygons (closed ways/multipolygons tagged place=…) used as locality when no configured
    # admin boundary contains the venue. Containment only; place *nodes* are never used (that would be a guess).
    locality_places: tuple[str, ...] = ("city", "town", "village", "municipality")

    def timezone_for(self, region: str | None) -> str | None:
        if region and region in self.timezone_by_region:
            return self.timezone_by_region[region]
        if self.timezone_by_region and region is None:
            return None  # several zones and the region is unknown: do not guess
        return self.timezone


@dataclass(frozen=True)
class Region:
    key: str
    country: str
    extract: str
    admin_region: str


@dataclass(frozen=True)
class Registry:
    extracts: dict[str, Extract]
    countries: dict[str, Country]
    regions: dict[str, Region]
    excluded: dict[str, str] = field(default_factory=dict)

    def extracts_for(self, codes: list[str]) -> list[Extract]:
        """Smallest set of extracts covering the given countries, in registry order."""
        want = {self.countries[c].extract for c in codes}
        return [e for k, e in self.extracts.items() if k in want]


def _str_list(v: Any, where: str) -> tuple[str, ...]:
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ValueError(f"{where} must be a list of strings")
    return tuple(v)


def rules_digest() -> str:
    """Fingerprint of both configuration files (a rule edit without a version bump still re-processes)."""
    import hashlib

    h = hashlib.sha256()
    for f in sorted(CONFIG_DIR.glob("*.yaml")):
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def load_rules(path: Path | None = None) -> Rules:
    raw = yaml.safe_load((path or CONFIG_DIR / "venue_rules.yaml").read_text(encoding="utf-8"))
    cats = {
        code: Category(
            code=code,
            label=str(c["label"]),
            group=str(c["group"]),
            similarity_group=str(c["similarity_group"]),
            theme=c.get("theme"),
            max_boundary_km2=float(c["max_boundary_km2"]),
            sensitive=bool(c.get("sensitive", False)),
        )
        for code, c in raw["categories"].items()
    }
    for c in cats.values():
        if not CODE.match(c.code) or c.theme not in (None, "beach", "mountain"):
            raise ValueError(f"category {c.code}: code too long or invalid theme")
    rules = []
    for i, r in enumerate(raw["rules"]):
        if r["category"] not in cats:
            raise ValueError(f"rule {i}: unknown category {r['category']}")
        rules.append(
            Rule(
                category=r["category"],
                match=_norm_match(r["match"], f"rule {i}"),
                unless=_norm_unless(r.get("unless"), f"rule {i}"),
                require_any=[str(x) for x in r["require_any"]] if r.get("require_any") else None,
                subcategory=r.get("subcategory"),
                subcategory_from=r.get("subcategory_from"),
                subcategory_map={str(k): str(v) for k, v in (r.get("subcategory_map") or {}).items()} or None,
                subcategory_default=r.get("subcategory_default"),
                sensitive=bool(r.get("sensitive", False)),
                exclude_name_words=frozenset(str(w).lower() for w in r.get("exclude_name_words") or []),
            )
        )
    excl = [
        Exclusion(
            reason=e["reason"],
            match=_norm_match(e["match"], "exclude"),
            unless=_norm_match(e.get("unless"), "") or None,
        )
        for e in raw["exclude"]
    ]
    d, a, b, n = raw["dedup"], raw["association"], raw["boundary"], raw["names"]
    for k in raw.get("notability_by_area_m2") or {}:
        if k not in cats:
            raise ValueError(f"notability_by_area_m2: unknown category {k}")
    sets = [frozenset(s) for s in d["compatible_sets"]]
    for s in sets:
        if unknown := s - set(cats):
            raise ValueError(f"compatible_sets: unknown categories {sorted(unknown)}")
    for k, vals in a["building_values"].items():
        if k not in cats or not all(CODE.match(str(x)) for x in vals):
            raise ValueError(f"association.building_values: unknown category {k} or invalid value")
    return Rules(
        version=int(raw["version"]),
        categories=cats,
        rules=rules,
        exclusions=excl,
        primary_name_keys=list(n["primary_keys"]),
        alt_name_keys=list(n["alt_keys"]),
        always_languages=list(n["always_languages"]),
        stopwords=frozenset(n["stopwords"]),
        generic_words=frozenset(n.get("generic_words") or []),
        notability_by_area_m2={str(k): float(v) for k, v in (raw.get("notability_by_area_m2") or {}).items()},
        point_merge_radius_m=float(d["point_merge_radius_m"]),
        polygon_overlap_ratio=float(d["polygon_overlap_ratio"]),
        cross_source_radius_m=float(d["cross_source_radius_m"]),
        compatible_sets=sets,
        association_max_area_m2=float(a["max_area_m2"]),
        association_building_values={k: list(v) for k, v in a["building_values"].items()},
        boundary_min_area_m2=float(b["min_area_m2"]),
        boundary_repair_max_area_change=float(b["repair_max_area_change"]),
        simplify_tolerance_m=float(b["simplify_tolerance_m"]),
    )


def load_registry(path: Path | None = None) -> Registry:
    raw = yaml.safe_load((path or CONFIG_DIR / "countries.yaml").read_text(encoding="utf-8"))
    excluded = {str(k): str(v) for k, v in (raw.get("excluded_countries") or {}).items()}
    extracts = {
        k: Extract(key=k, url=v["url"], updates=v.get("updates"), countries=list(v["countries"]))
        for k, v in raw["extracts"].items()
    }
    countries: dict[str, Country] = {}
    for code, c in raw["countries"].items():
        if not ISO2.match(code):
            raise ValueError(f"country {code}: not an ISO 3166-1 alpha-2 code")
        if code in excluded:
            raise ValueError(f"country {code} is excluded: {excluded[code]}")
        if c["extract"] not in extracts or code not in extracts[c["extract"]].countries:
            raise ValueError(f"country {code}: extract {c['extract']} missing or does not list the country")
        adm = c.get("admin") or {}
        countries[code] = Country(
            code=code,
            name=str(c["name"]),
            extract=c["extract"],
            timezone=c.get("timezone"),
            timezone_by_region=dict(c.get("timezone_by_region") or {}),
            languages=list(c.get("languages") or []),
            region_levels=[int(x) for x in adm.get("region") or []],
            district_levels=[int(x) for x in adm.get("district") or []],
            locality_levels=[int(x) for x in adm.get("locality") or []],
            refresh_days=int(c.get("refresh_days", 14)),
            locality_places=_str_list(
                c.get("locality_places", ["city", "town", "village", "municipality"]),
                f"country {code}: locality_places",
            ),
        )
    for e in extracts.values():
        for code in e.countries:
            if code in excluded:
                raise ValueError(f"extract {e.key} targets excluded country {code}")
    regions = {
        k: Region(key=k, country=v["country"], extract=v["extract"], admin_region=v["admin_region"])
        for k, v in (raw.get("regions") or {}).items()
    }
    for r in regions.values():
        if r.country not in countries or r.extract not in extracts:
            raise ValueError(f"region {r.key}: unknown country or extract")
    return Registry(extracts=extracts, countries=countries, regions=regions, excluded=excluded)


@lru_cache
def rules() -> Rules:
    return load_rules()


@lru_cache
def registry() -> Registry:
    return load_registry()
