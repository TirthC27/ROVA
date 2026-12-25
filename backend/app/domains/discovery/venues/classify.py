"""OSM tags -> ROVA venue classification, names and normalized attributes. Pure functions, no I/O.

Every decision comes from the rule set in `config/venue_rules.yaml`. Nothing is invented: a missing
attribute stays None. An object without any name is rejected (`no_name`) because a venue cannot be presented
without fabricating a name; a missing English name or a missing boundary never rejects a venue.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from app.domains.discovery.venues.config import Rules, any_signal, matches, matches_any

LANG_KEY = re.compile(r"^name:([a-z]{2,3}(?:-[A-Za-z]{2,8})?)$")
URL = re.compile(r"^https?://[^\s<>\"']{3,}$", re.I)
QID = re.compile(r"^Q[1-9]\d{0,11}$")
MAX_ALT = 10


@dataclass
class Venue:
    category: str
    subcategory: str | None
    sensitive: bool
    name: str
    localized_names: dict[str, str] = field(default_factory=dict)
    alt_names: list[str] = field(default_factory=list)
    name_keys: list[str] = field(default_factory=list)
    weak_keys: list[str] = field(default_factory=list)  # name keys without category nouns (same-category only)
    website: str | None = None
    opening_hours_raw: str | None = None
    wikidata: str | None = None
    addr_city: str | None = None


@dataclass(frozen=True)
class Rejected:
    reason: str
    category: str | None = None


def _clean(v: str | None, n: int) -> str | None:
    if v is None:
        return None
    v = " ".join(v.split())
    return v[:n] if v else None


def name_key(value: str, stopwords: frozenset[str]) -> str | None:
    """Token-set key: case-folded, Latin accents removed, punctuation and stopwords dropped, tokens sorted.
    Non-Latin scripts keep their combining marks (stripping Devanagari vowel signs would conflate names)."""
    out: list[str] = []
    prev_latin = False
    for ch in unicodedata.normalize("NFKD", value.casefold()):
        if unicodedata.combining(ch):
            if prev_latin:
                continue
        else:
            prev_latin = ord(ch) < 0x250
        out.append(ch if unicodedata.category(ch)[0] in "LMN" else " ")
    tokens = {t for t in "".join(out).split() if t not in stopwords}
    return " ".join(sorted(tokens)) or None


def _split(v: str) -> list[str]:
    return [p.strip() for p in v.split(";") if p.strip()]


def match_rule(tags: Any, rules: Rules, ignore_notability: bool = False) -> tuple[Any, str | None]:
    """First matching rule, or (None, category) when an object matched a rule's tags but lacked the rule's
    notability signals (the category of the first such rule is returned for reporting)."""
    not_notable = None
    for r in rules.rules:
        if not matches(tags, r.match):
            continue
        if matches_any(tags, r.unless):
            continue
        if r.require_any and not ignore_notability and not any_signal(tags, r.require_any):
            not_notable = not_notable or r.category
            continue
        return r, None
    return None, not_notable


def classify(
    tags: Any, rules: Rules, languages: list[str] | tuple[str, ...] = (), ignore_notability: bool = False
) -> Venue | Rejected | None:
    """None: not a candidate at all (no rule touches it). Rejected: candidate filtered out, with a reason.
    `ignore_notability` builds the full venue for a `not_notable` object whose notability is decided later
    from its geometry (notability_by_area_m2)."""
    rule, not_notable = match_rule(tags, rules, ignore_notability)
    if rule is None:
        return Rejected("not_notable", not_notable) if not_notable else None
    for e in rules.exclusions:
        if matches(tags, e.match) and not (e.unless and matches(tags, e.unless)):
            return Rejected(e.reason, rule.category)
    name = next((v for k in rules.primary_name_keys if (v := _clean(tags.get(k), 200))), None)
    if name is None:
        return Rejected("no_name", rule.category)
    if rule.exclude_name_words and set((name_key(name, frozenset()) or "").split()) & rule.exclude_name_words:
        return Rejected("business_name", rule.category)

    sub = rule.subcategory
    if rule.subcategory_from:
        raw = tags.get(rule.subcategory_from)
        if raw is not None and rule.subcategory_map is not None:
            sub = rule.subcategory_map.get(raw, rule.subcategory_default)
        elif raw is not None:
            sub = raw
        else:
            sub = rule.subcategory_default
        if sub is not None:
            sub = re.sub(r"[^a-z0-9_]+", "_", sub.lower()).strip("_")[:48] or None

    langs = set(rules.always_languages) | set(languages)
    localized: dict[str, str] = {}
    for k, v in (tags if isinstance(tags, dict) else {t.k: t.v for t in tags}).items():
        m = LANG_KEY.match(k)
        if m and m.group(1).split("-")[0] in langs and (cv := _clean(v, 200)):
            localized[m.group(1)] = cv
    alts: list[str] = []
    for k in rules.alt_name_keys:
        for a in _split(tags.get(k) or ""):
            a = _clean(a, 200) or ""
            if a and a != name and a not in alts:
                alts.append(a)
    alts = alts[:MAX_ALT]
    keys: list[str] = []
    for n in [name, localized.get("en"), *alts]:
        if n and (nk := name_key(n, rules.stopwords)) and nk not in keys:
            keys.append(nk)
    weak: list[str] = []
    for k in keys:
        w = " ".join(tok for tok in k.split() if tok not in rules.generic_words)
        if w and w not in weak:
            weak.append(w)

    website = next((v for k in ("website", "contact:website", "url") if (v := tags.get(k))), None)
    website = website.strip() if website and URL.match(website.strip()) and len(website.strip()) <= 500 else None
    qid = tags.get("wikidata")
    return Venue(
        category=rule.category,
        subcategory=sub,
        sensitive=rule.sensitive or rules.categories[rule.category].sensitive,
        name=name,
        localized_names=localized,
        alt_names=alts,
        name_keys=keys,
        weak_keys=weak,
        website=website,
        opening_hours_raw=_clean(tags.get("opening_hours"), 255),
        wikidata=qid if qid and QID.match(qid) else None,
        addr_city=_clean(tags.get("addr:city"), 200),
    )


def association_candidate(tags: Any, rules: Rules) -> tuple[str | None, list[str]] | None:
    """A non-venue polygon that may serve as a Type B boundary: a named outline (any building/site), or an
    unnamed building whose value fits some venue category. Returns (building value, name keys) or None."""
    building = tags.get("building")
    name = tags.get("name")
    site_like = (
        building
        or tags.get("landuse") == "religious"
        or any(tags.get(k) for k in ("amenity", "historic", "tourism", "leisure", "man_made"))
    )
    if not site_like:
        return None
    if name:
        keys = [k for v in (name, tags.get("name:en")) if v and (k := name_key(v, rules.stopwords))]
        return building, list(dict.fromkeys(keys))
    if building and any(building in vals for vals in rules.association_building_values.values()):
        return building, []
    return None
