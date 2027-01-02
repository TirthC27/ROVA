"""Spec 14: non-destructive name quality. The original name is never changed; a display name is only proposed for
mechanical defects (whitespace, control characters, repeated punctuation, reversible mis-decoding). No case changes,
no translation, no transliteration."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from app.domains.discovery.venues.classify import name_key
from app.domains.discovery.venues.config import rules as venue_rules
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.semantic.common import finding
from app.domains.discovery.venues.global_processing.semantic.rules import config, fold, terms

# Bidirectional overrides/isolates, zero-width space, BOM. ZWJ/ZWNJ and LRM/RLM are kept: Indic and Arabic use them.
_INVISIBLE = re.compile("[\u200b\u2060\ufeff\u202a-\u202e\u2066-\u2069]")
_SPACES = re.compile(r"[ \t\r\n\v\f\u2028\u2029\u3000]+")
_MOJIBAKE = re.compile("Ã[\x80-\xbf€‚ƒ„…†‡ˆ‰Š‹ŒŽ‘’“”•–—˜™š›œžŸ¡-¿]|â€|à[¤¥²³]|Ø§|Ù„")
_COORDS = re.compile(
    r"^\s*[NSEW]?\s*-?\d{1,3}\.\d{3,}\s*°?\s*[NSEW]?\s*[,;/ ]\s*[NSEW]?\s*-?\d{1,3}\.\d{3,}\s*°?\s*[NSEW]?\s*$"
    r"|^\s*\d{1,3}\s*°\s*\d{1,2}\s*['′]"
)
_PUNCT = re.compile(r"([,;:])(?:\s*\1)+|([!?])\2{2,}")
_ALT = re.compile(r"\s[/|]\s|;|\([^()]{2,}\)|\[[^\[\]]{2,}\]")
_SCRIPTS = (
    "LATIN", "DEVANAGARI", "BENGALI", "GURMUKHI", "GUJARATI", "ORIYA", "TAMIL", "TELUGU", "KANNADA", "MALAYALAM",
    "SINHALA", "ARABIC", "HEBREW", "CYRILLIC", "GREEK", "ARMENIAN", "GEORGIAN", "THAI", "CJK", "HIRAGANA",
    "KATAKANA", "HANGUL",
)  # fmt: skip

# flag -> (action, confidence), in order of severity: the first flag present is the headline.
_FLAGS: dict[str, tuple[Action, Confidence]] = {
    "empty_name": (Action.INVALIDATE, Confidence.HIGH),
    "placeholder_name": (Action.INVALIDATE, Confidence.HIGH),
    "coordinate_string": (Action.INVALIDATE, Confidence.HIGH),
    "symbols_only": (Action.INVALIDATE, Confidence.HIGH),
    "broken_unicode": (Action.REVIEW, Confidence.HIGH),
    "mojibake": (Action.REVIEW, Confidence.MEDIUM),
    "truncated_name": (Action.REVIEW, Confidence.MEDIUM),
    "digits_only": (Action.REVIEW, Confidence.LOW),
    "control_characters": (Action.ENRICH, Confidence.HIGH),
    "invisible_characters": (Action.ENRICH, Confidence.HIGH),
    "repeated_punctuation": (Action.ENRICH, Confidence.MEDIUM),
    "repeated_spaces": (Action.ENRICH, Confidence.HIGH),
    "leading_trailing_whitespace": (Action.ENRICH, Confidence.HIGH),
    "generic_name": (Action.ENRICH, Confidence.MEDIUM),
    "duplicate_words": (Action.NONE, Confidence.LOW),
    "embedded_alternative_name": (Action.NONE, Confidence.LOW),
    "mixed_script": (Action.NONE, Confidence.HIGH),
}


@dataclass(frozen=True)
class NameCheck:
    normalised: str | None
    proposed: str | None
    flags: list[str]
    scripts: list[str]
    folded: str  # ordered folded words of the cleaned name, for word rules
    assessments: list[Assessment]


def scripts_of(value: str) -> list[str]:
    found = set()
    for ch in value:
        if ch.isalpha():
            if ch < "\u0250":
                found.add("latin")
            else:
                name = unicodedata.name(ch, "")
                found.add(next((s.lower() for s in _SCRIPTS if s in name), "other"))
    return sorted(found)


def _repair(value: str) -> str | None:
    for codec in ("cp1252", "latin-1"):
        try:
            return value.encode(codec).decode("utf-8")
        except UnicodeError:
            continue
    return None


def check(r: InputRecord) -> NameCheck:
    original = r.name or ""
    flags: set[str] = set()
    value = original
    if "\ufffd" in value or any(unicodedata.category(c) in ("Cs", "Cn", "Co") for c in value):
        flags.add("broken_unicode")
    if any(unicodedata.category(c) == "Cc" for c in value):
        flags.add("control_characters")
        value = "".join(" " if unicodedata.category(c) == "Cc" else c for c in value)
    if _INVISIBLE.search(value):
        flags.add("invisible_characters")
        value = _INVISIBLE.sub("", value)
    if _MOJIBAKE.search(value):
        flags.add("mojibake")
        value = _repair(value) or value
    if value != value.strip():
        flags.add("leading_trailing_whitespace")
    value = value.strip()
    if (spaced := _SPACES.sub(" ", value)) != value:
        flags.add("repeated_spaces")
        value = spaced
    if (punct := _PUNCT.sub(lambda m: m.group(1) or m.group(2), value)) != value:
        flags.add("repeated_punctuation")
        value = punct
    value = unicodedata.normalize("NFC", value)

    folded = fold(value)
    letters = any(c.isalpha() for c in value)
    if not value:
        flags.add("empty_name")
    elif (bare := value.casefold().strip(" .-_?!")) in _placeholders():
        artwork = r.subcategory in config()["names"]["artwork_subtypes"] and bare in config()["names"]["artwork_titles"]
        flags.add("generic_name" if artwork else "placeholder_name")
    elif _COORDS.match(value):
        flags.add("coordinate_string")
    elif not letters:
        flags.add("digits_only" if any(c.isdigit() for c in value) else "symbols_only")
    if folded in terms("names", "generic").words or any(folded == k for k, _ in terms("names", "generic").phrases):
        flags.add("generic_name")
    if value and (
        value.endswith(("…", "...", ",", "&", " -", "("))
        or value.count("(") > value.count(")")
        or len(original) >= config()["names"]["importer_max_length"]
    ):
        flags.add("truncated_name")
    words = value.casefold().split()
    if any(a == b and a.isalpha() for a, b in zip(words, words[1:], strict=False)):
        flags.add("duplicate_words")
    if _ALT.search(value):
        flags.add("embedded_alternative_name")
    scripts = scripts_of(value)
    if len(scripts) > 1:
        flags.add("mixed_script")

    ordered = [f for f in _FLAGS if f in flags]
    unusable = any(_FLAGS[f][0] == Action.INVALIDATE for f in ordered)  # nothing to propose
    proposed = value if value and value != original and not unusable else None
    found = [
        finding(
            r, Dimension.NAME, flag, f"name.{flag}", "destinations.name",
            f"length:{len(original)}" if flag == "truncated_name" else "", _FLAGS[flag][1], _FLAGS[flag][0],
        )
        for flag in ordered
    ]  # fmt: skip
    if not found or found[0].action == Action.NONE:
        scripted = f"scripts:{','.join(scripts)}"
        found.insert(0, finding(r, Dimension.NAME, "ok", "name.ok", "destinations.name", scripted, Confidence.MEDIUM))
    joined = value.replace("\u200c", "").replace("\u200d", "")
    # A name made only of stopwords keeps its words: an empty key would lose it.
    key = (name_key(joined, venue_rules().stopwords) or name_key(joined, frozenset())) if value else None
    return NameCheck(key, proposed, ordered, scripts, folded, found)


def _placeholders() -> frozenset[str]:
    return frozenset(p.casefold() for p in config()["names"]["placeholders"])
