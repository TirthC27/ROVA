"""Spec 15, 16, 25: analytical venue types from the existing category (the original category is never changed),
tourism relevance, and the recognition references the catalogue retains. Original OSM tags are not retained."""

from __future__ import annotations

from dataclasses import dataclass

from app.domains.discovery.venues.geo_validation import category_problems
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.semantic.common import finding
from app.domains.discovery.venues.global_processing.semantic.rules import config, terms


@dataclass(frozen=True)
class Classification:
    primary: str
    secondary: list[str]
    relevance: str
    confidence: Confidence
    rule_id: str
    assessments: list[Assessment]


def _ambiguous_leisure_word(r: InputRecord, text: str) -> str | None:
    """An ambiguous leisure word that the record's context shows to mean a leisure business."""
    if r.subcategory:
        return None
    for word, rule in config()["ambiguous_entertainment_words"].items():
        path = ("ambiguous_entertainment_words", word)
        if f" {word} " not in f" {text} ":
            continue
        if text == word or terms(*path, "facility_cues").find(text):
            return word
        if not rule["cue_required"] and not terms(*path, "other_senses").find(text):
            return word
    return None


def classify(r: InputRecord, folded: str) -> Classification:
    cfg = config()
    sub = f"{r.category}/{r.subcategory}" if r.subcategory else r.category
    evidence = f"category:{sub}"
    mapped = cfg["categories"].get(r.category)
    source = "destinations.category"
    if mapped is None:
        known = not category_problems(r.category)
        rule = "category.unmapped" if known else "category.unknown"
        found = [
            finding(r, Dimension.CATEGORY, "unmapped_category", rule, source, action=Action.REVIEW),
            finding(r, Dimension.TOURISM, "unknown", "tourism.no_category", source),
        ]
        return Classification("unknown", [], "unknown", Confidence.INSUFFICIENT, rule, found)

    primary, secondary, relevance = mapped[0], [*mapped[1], *cfg["subtypes"].get(sub, [])], mapped[2]
    secondary += [t for t in cfg["secondary_words"] if terms("secondary_words", t).find(folded)]
    editorial = "category" in r.editorial_fields
    confidence = Confidence.HIGH if editorial else Confidence.MEDIUM
    rule = "category.editorial" if editorial else "category.mapped"
    value, action, conflicting = "consistent_with_source", Action.NONE, ()
    if sub in cfg["vague_subtypes"] and not editorial:
        value, confidence, rule = "vague_subtype", Confidence.LOW, "category.vague_subtype"
    if r.category in cfg["commercial_categories"] and not editorial:
        # "Guest house"/"coffee house" are business words here even though they are not dwellings.
        hit = next(((t, w) for t in cfg["commercial_words"] if (w := terms("commercial_words", t).find(folded))), None)
        if hit:
            kind, word = hit
            value, confidence, rule = "name_conflicts_category", Confidence.LOW, "category.commercial_name"
            action, conflicting = Action.REVIEW, (f"name_term:{word}",)
            secondary += [kind]
            relevance = "unknown"
        leisure = terms("entertainment_exceptions").strip(folded)
        if word := terms("entertainment_words").find(leisure) or _ambiguous_leisure_word(r, leisure):
            secondary += [*([primary] if primary != "tourist_attraction" else []), "commercial"]
            primary, confidence, rule = "entertainment", Confidence.LOW, "category.entertainment_name"
            conflicting = (*conflicting, f"name_term:{word}")
            if not hit:  # a food or shop word already holds the record for review
                value, relevance = "name_conflicts_category", "local"
    if r.category == "village":
        value, action, rule = "geographic_label", Action.REVIEW, "category.geographic_label"

    references = [
        name
        for name, present in (
            ("website", r.website),
            ("source_url", r.source_url),
            ("source_ref", r.source_ref),
            ("heritage_category", r.category == "heritage_site" or r.subcategory == "protected_building"),
            ("notable_by_area", "notable_by_area" in r.boundary_flags),
        )
        if present
    ]
    found = [
        finding(r, Dimension.CATEGORY, value, rule, source, evidence, confidence, action, conflicting),
        finding(
            r, Dimension.TOURISM, relevance, "tourism.category", source, evidence,
            Confidence.INSUFFICIENT if relevance == "unknown" else confidence, conflicting=conflicting,
        ),
        # Identification references for later enrichment. Their absence says nothing about importance.
        finding(
            r, Dimension.TOURISM, "references_present" if references else "none_recorded", "recognition.references",
            "destinations", ";".join(references),
            Confidence.MEDIUM if references else Confidence.INSUFFICIENT,
        ),
    ]  # fmt: skip
    secondary = [t for t in dict.fromkeys(secondary) if t != primary]
    return Classification(primary, secondary, relevance, confidence, rule, found)
