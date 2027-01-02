"""Spec 16-18: visitor suitability, access restriction, residential and non-visitor detection.

Name words never restrict a record: only an existing manual decision does. Words and categories together produce
suspects for review. No access tags are retained, so most records have insufficient access evidence."""

from __future__ import annotations

from dataclasses import dataclass

from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.semantic.common import finding
from app.domains.discovery.venues.global_processing.semantic.rules import config, terms
from app.domains.discovery.venues.hygiene import VisitorSuitability

_PUBLIC_CATEGORY = frozenset({"museum", "art_gallery", "cultural_attraction", "zoo", "aquarium"})


@dataclass(frozen=True)
class Access:
    suitability: str
    restriction: str
    residential_class: str | None
    assessments: list[Assessment]


@dataclass(frozen=True)
class _Doubt:
    rule_id: str
    suitability: str
    restriction: str
    confidence: Confidence
    evidence: str


def _residential(r: InputRecord, folded: str) -> tuple[str | None, _Doubt | None]:
    """(spec 17 class, doubt needing review)."""
    cfg = config()["residential"]
    sub = f"{r.category}/{r.subcategory}"
    text = terms("residential", "public_phrases").strip(folded)
    text = terms("residential", "town_phrases", r.country_code).strip(text)
    word = terms("residential", "words", "any").find(text) or terms("residential", "words", r.country_code).find(text)
    apartment = terms("residential", "apartment_words").find(folded)
    mansion = terms("residential", "mansion_words").find(text)
    palace = terms("residential", "palace_words").find(folded)
    official = terms("residential", "official_words").find(folded)
    visitor_word = terms("residential", "visitor_words").find(folded)
    dwelling = sub in cfg["dwelling_subtypes"]
    non_dwelling = r.subcategory in cfg["non_dwelling_subtypes"]
    if not (word or apartment or mansion or palace or official or dwelling):
        return None, None

    public = r.category in _PUBLIC_CATEGORY or visitor_word or r.visitor_suitability == "public_visitor"
    # A website or published hours suggest visitors, but do not prove it.
    hinted = bool(r.website or r.opening_hours_raw or r.opening_hours)
    if official:
        cls = "official_residence_open" if public or hinted else "unknown_accessibility"
    elif r.category == "museum":
        return "museum", None
    elif public:
        if apartment:
            return "residential_with_public_venue", None
        return ("palace" if palace else "public_historic_residence"), None
    elif apartment and r.category not in cfg["doubt_categories"]:
        return "residential_with_public_venue", None
    elif palace:
        return "palace", None
    elif mansion and r.category in (*cfg["doubt_categories"], "castle"):
        cls = "heritage_mansion"
    elif dwelling:
        cls = "unknown_accessibility"
    elif r.category in cfg["doubt_categories"]:
        if r.category in config()["commercial_categories"] and any(
            terms("commercial_words", t).find(folded) for t in config()["commercial_words"]
        ):
            cls = "commercial_in_residential"
        elif hinted or non_dwelling or r.category == "heritage_site":
            cls = "unknown_accessibility"
        else:
            cls = "suspected_private_residence"
    else:
        return None, None  # "house"/"cottage" in a park, temple or beach name is not a dwelling doubt
    if hinted or non_dwelling:
        return cls, None
    evidence = f"name_term:{apartment or mansion or word or official}" if not dwelling else f"category:{sub}"
    suspect = cls == "suspected_private_residence"
    return cls, _Doubt(
        f"residential.{cls}", "review_required", "suspected_restricted" if suspect else "unknown",
        Confidence.MEDIUM if dwelling else Confidence.LOW, evidence,
    )  # fmt: skip


def _non_visitor(r: InputRecord, folded: str) -> _Doubt | None:
    cfg = config()["non_visitor"]
    for state in cfg["lifecycle_words"]:
        # Ruins and memorials are destinations because something was abandoned or destroyed.
        if state in ("abandoned", "demolished") and r.category in cfg["heritage_categories"]:
            continue
        if word := terms("non_visitor", "lifecycle_words", state).find(folded):
            return _Doubt(
                f"lifecycle.{state}", "review_required", "unknown", Confidence.LOW, f"name_term:{word}"
            )  # fmt: skip
    if r.category not in cfg["doubt_categories"] or terms("non_visitor", "exception_words").find(folded):
        return None
    for kind in cfg["words"]:
        if word := terms("non_visitor", "words", kind).find(folded):
            return _Doubt(
                f"non_visitor.{kind}", "unsuitable_candidate", "suspected_restricted", Confidence.LOW,
                f"name_term:{word}",
            )  # fmt: skip
    return None


def assess(r: InputRecord, folded: str, relevance: str) -> Access:
    cls, residential = _residential(r, folded)
    doubts = [d for d in (residential, _non_visitor(r, folded)) if d]
    if phrase := terms("residential", "private_phrases").find(folded):
        doubts.insert(
            0,
            _Doubt("access.private_wording", "review_required", "suspected_restricted", Confidence.MEDIUM,
                   f"name_term:{phrase}"),
        )  # fmt: skip
    manual = r.visitor_suitability
    column = "destination_publication.visitor_suitability"
    signals = tuple(f"{d.rule_id}:{d.evidence}" for d in doubts)
    found: list[Assessment] = []

    if manual in (VisitorSuitability.PRIVATE_RESIDENCE, VisitorSuitability.NOT_VISITOR):
        home = manual == VisitorSuitability.PRIVATE_RESIDENCE
        suitability, restriction = str(manual), "restricted"
        cls = "confirmed_restricted" if home else cls
        against = (f"category:{r.category}",) if r.category in _PUBLIC_CATEGORY else ()
        found.append(
            finding(r, Dimension.VISITOR, suitability, "visitor.manual_decision", column, f"decision:{manual}",
                    Confidence.HIGH, Action.RESTRICT, against),
        )  # fmt: skip
        found.append(
            finding(r, Dimension.ACCESS, restriction, "access.manual_decision", column, f"decision:{manual}",
                    Confidence.HIGH, Action.RESTRICT, against),
        )  # fmt: skip
        if against:
            found.append(
                finding(r, Dimension.VISITOR, suitability, "visitor.decision_contradiction", column, "",
                        Confidence.MEDIUM, Action.REVIEW, against),
            )  # fmt: skip
    elif manual == VisitorSuitability.PUBLIC_VISITOR:
        suitability, restriction = "public_visitor", "public_confirmed"
        action = Action.REVIEW if doubts else Action.NONE  # the decision stands; the contradiction is shown
        found.append(
            finding(r, Dimension.VISITOR, suitability, "visitor.manual_decision", column, f"decision:{manual}",
                    Confidence.HIGH, action, signals),
        )  # fmt: skip
        found.append(
            finding(r, Dimension.ACCESS, restriction, "access.manual_decision", column, f"decision:{manual}",
                    Confidence.HIGH, conflicting=signals),
        )  # fmt: skip
    elif doubts:
        first = doubts[0]
        suitability, restriction = first.suitability, first.restriction
        source = "destinations.category" if first.evidence.startswith("category:") else "destinations.name"
        for d in doubts:
            found.append(
                finding(r, Dimension.VISITOR, d.suitability, d.rule_id, source, d.evidence, d.confidence,
                        Action.REVIEW),
            )  # fmt: skip
        found.append(
            finding(r, Dimension.ACCESS, restriction, first.rule_id, source, first.evidence,
                    Confidence.INSUFFICIENT if restriction == "unknown" else first.confidence, Action.REVIEW),
        )  # fmt: skip
    else:
        likely = relevance in ("primary", "possible", "local")
        suitability, restriction = ("likely_visitor" if likely else "unknown"), "unknown"
        found.append(
            finding(r, Dimension.VISITOR, suitability, "visitor.category_typical" if likely else "visitor.no_evidence",
                    "destinations.category", f"category:{r.category}",
                    Confidence.LOW if likely else Confidence.INSUFFICIENT),
        )  # fmt: skip
        raw = (r.opening_hours_raw or "").casefold()
        if "appointment" in raw or "members" in raw or "permit" in raw:
            restriction = "conditional"
            found.append(
                finding(r, Dimension.ACCESS, restriction, "access.conditional_hours",
                        "destinations.opening_hours_raw", "appointment_or_permit", Confidence.LOW),
            )  # fmt: skip
        else:
            found.append(
                finding(r, Dimension.ACCESS, "unknown", "access.no_evidence", "destinations",
                        "access_tags_not_retained"),
            )  # fmt: skip
    return Access(suitability, restriction, cls, found)
