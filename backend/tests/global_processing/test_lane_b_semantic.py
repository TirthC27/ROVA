"""Lane B rules (spec 14-18, 23-26) on invented records."""

from datetime import UTC, datetime

import pytest

from app.domains.discovery.venues.global_processing import pipeline, semantic
from app.domains.discovery.venues.global_processing.assessment import Action, Assessment, Confidence, Dimension
from app.domains.discovery.venues.global_processing.results import SpatialResult
from app.domains.discovery.venues.global_processing.semantic import hours
from tests.global_processing.factory import make_record


def run(spatial=None, **kw):
    record = make_record(**kw)
    return semantic.finalize(record, semantic.assess(record), spatial or SpatialResult())


def head(result, dimension):
    return next(a for a in result.assessments if a.dimension == dimension)


def outcome(**kw):
    row, *_ = pipeline.process_record(make_record(**kw), None, SpatialResult())
    # Identity and spatial stages are absent here, so only this lane's findings are compared.
    return {a for a in row["secondary_flags"] if a != "process.unavailable"}


@pytest.mark.parametrize(
    ("name", "scripts"),
    [
        ("काल्पनिक किल्ला", ["devanagari"]),  # Marathi
        ("काल्पनिक झील का किनारा", ["devanagari"]),  # Hindi
        ("ಕಾಲ್ಪನಿಕ ಬೆಟ್ಟ", ["kannada"]),
        ("حديقة خيالية", ["arabic"]),
        ("Château Imaginé-sur-Mèr", ["latin"]),
        ("Straße zum Öden Tal", ["latin"]),
        ("Mirador del Niño Soñado", ["latin"]),
        ("Invented Fort काल्पनिक किल्ला", ["devanagari", "latin"]),
    ],
)
def test_multilingual_names_are_preserved(name, scripts):
    result = run(name=name)
    assert result.proposed_display_name is None
    assert result.name_scripts == scripts
    assert result.normalised_name
    assert head(result, Dimension.NAME).action == Action.NONE


def test_matching_key_keeps_indic_vowel_signs_and_folds_latin_accents():
    assert run(name="किला").normalised_name != run(name="कल").normalised_name
    assert run(name="Café Rêvé").normalised_name == run(name="cafe reve").normalised_name
    # A zero-width joiner stays in the display name and does not split the matching key.
    joined = run(name="क्\u200dष वन")
    assert joined.proposed_display_name is None and len(joined.normalised_name.split()) == 2


def test_mechanical_defects_get_a_proposed_name_without_case_changes():
    result = run(name="  sunset   POINT,, north\u200b\x07 ")
    assert result.proposed_display_name == "sunset POINT, north"
    assert {"repeated_spaces", "repeated_punctuation", "invisible_characters", "control_characters"} <= set(
        result.name_flags
    )
    assert run(name="CafÃ© Garden").proposed_display_name == "Café Garden"


@pytest.mark.parametrize(
    ("name", "flag", "action"),
    [
        ("Unnamed", "placeholder_name", Action.INVALIDATE),
        ("19.07283, 72.88261", "coordinate_string", Action.INVALIDATE),
        ("*** ???", "symbols_only", Action.INVALIDATE),
        ("Broken \ufffd Name", "broken_unicode", Action.REVIEW),
        ("The Very Long Invented Na...", "truncated_name", Action.REVIEW),
        ("Park", "generic_name", Action.ENRICH),
    ],
)
def test_name_defects(name, flag, action):
    result = run(name=name)
    assert flag in result.name_flags
    assert head(result, Dimension.NAME).action == action


def test_repeated_word_place_names_are_only_flagged():
    result = run(name="Testa Testa Falls")
    assert result.name_flags == ["duplicate_words"] and head(result, Dimension.NAME).action == Action.NONE


def test_taxonomy_is_multidimensional_and_restaurants_are_not_attractions():
    mall = run(category="shopping_mall", name="Invented Mall")
    assert mall.primary_type == "shopping" and "entertainment" in mall.secondary_types
    temple = run(category="religious_site", name="Invented Temple", subcategory="temple")
    assert temple.primary_type == "religious" and "cultural" in temple.secondary_types
    museum = run(category="museum", name="Invented Heritage Museum")
    assert "tourist_attraction" in museum.secondary_types and museum.tourism_relevance == "primary"
    restaurant = run(category="restaurant", name="Invented Kitchen")
    assert restaurant.primary_type == "food_beverage" and restaurant.tourism_relevance == "local"
    assert restaurant.visitor_suitability == "likely_visitor"
    disguised = run(category="tourist_attraction", name="Invented Family Restaurant")
    assert "food_beverage" in disguised.secondary_types and disguised.tourism_relevance == "unknown"
    assert head(disguised, Dimension.CATEGORY).action == Action.REVIEW
    edited = run(category="tourist_attraction", name="Invented Restaurant Hill", editorial_fields=("category",))
    assert head(edited, Dimension.CATEGORY).action == Action.NONE and edited.classification_confidence == "HIGH"


@pytest.mark.parametrize(
    ("category", "name"),
    [
        ("museum", "Invented Poet House"),
        ("tourist_attraction", "Invented Opera House"),
        ("tourist_attraction", "Invented Lighthouse"),
        ("park", "Cottage Park"),
        ("religious_site", "Invented House of Prayer"),
        ("castle", "Invented Palace"),
        ("fort", "Invented Fort House Gate"),
        ("historic_site", "Invented Memorial House"),
    ],
)
def test_residence_words_alone_never_flag_public_places(category, name):
    result = run(category=category, name=name)
    assert result.visitor_suitability == "likely_visitor"
    assert head(result, Dimension.VISITOR).action == Action.NONE


@pytest.mark.parametrize(
    ("category", "subcategory", "country", "name"),
    [
        ("historic_site", "aircraft", "ES", "CASA Z-999"),
        ("historic_site", "city_gate", "ES", "Arco Inventado de la Villa"),
        ("historic_site", "hospital", "DE", "Haus 99"),
        ("historic_site", "ruins", "GB", "Invented Cottage"),
        ("historic_site", "lighthouse", "GB", "Invented Keeper's House"),
        ("tourist_attraction", None, "ES", "Puerta Inventada de la Villa"),
        ("tourist_attraction", None, "ES", "Casa de la Villa"),
        ("tourist_attraction", None, "PH", "Plaza de la Villa"),
        ("tourist_attraction", None, "US", "Invented Haunted House"),
        ("tourist_attraction", None, "HU", "Invented House of Terror"),
        ("tourist_attraction", None, "AU", "Invented Reptile House"),
        ("tourist_attraction", None, "AU", "Invented Nocturnal House"),
        ("tourist_attraction", None, "AU", "Invented Bird House"),
        ("tourist_attraction", None, "GB", "Invented Oil House"),
        ("tourist_attraction", None, "GB", "Invented Ice House"),
        ("tourist_attraction", None, "GB", "Invented Generator House"),
        ("tourist_attraction", None, "GB", "Invented Bell House"),
    ],
)
def test_non_dwellings_are_not_residential_doubts(category, subcategory, country, name):
    result = run(category=category, subcategory=subcategory, country_code=country, name=name)
    assert result.residential_class in (None, "unknown_accessibility")
    assert result.visitor_suitability == "likely_visitor" and not result.sensitive
    assert head(result, Dimension.VISITOR).action == Action.NONE


@pytest.mark.parametrize(
    "name",
    [
        "Invented Escape Room",
        "Invented Bowling Lanes",
        "Invented Trampoline Park",
        "Invented Go-Kart Track",
        "Invented Karting",
        "Invented Kartbahn",
        "Invented Paintball",
        "Invented Laser Tag",
        "Invented Games Arcade",
        "Invented Amusement Arcade",
        "Invented VR Arcade",
        "Invented Playland Arcade",
        "Invented Miniature Golf and Arcade",
        "Arcade",
        "Bowling",
        "Invented Bowling",
        "Invented Ten-pin Bowling Alley",
        "Invented Ridge Bowling Alley",
        "Invented Mini-Golf",
        "Invented Crazy Golf",
        "Invented Axe Throwing",
        "Invented VR Centre",
        "Invented Trampolin",
        "Escaperoom Inventato",
        "Lasergame Invented",
        "Minigolfplatz Inventato",
    ],
)
@pytest.mark.parametrize("category", ["tourist_attraction", "landmark"])
def test_leisure_businesses_are_entertainment_never_primary(category, name):
    result = run(category=category, name=name)
    assert (result.primary_type, result.tourism_relevance) == ("entertainment", "local")
    assert "commercial" in result.secondary_types
    assert head(result, Dimension.CATEGORY).action == Action.NONE


def test_entertainment_words_respect_other_senses_and_decisions():
    for name in ("Invented Bowling Green", "Invented VR Pillar Box", "Casino Inventato"):
        assert run(category="tourist_attraction", name=name).primary_type == "tourist_attraction"
    edited = run(category="tourist_attraction", name="Invented Games Arcade", editorial_fields=("category",))
    assert edited.primary_type == "tourist_attraction"
    both = run(category="tourist_attraction", name="Invented Bowling Bar")
    assert (both.primary_type, both.tourism_relevance) == ("entertainment", "unknown")
    assert head(both, Dimension.CATEGORY).action == Action.REVIEW


@pytest.mark.parametrize(
    "name",
    [
        "Invented Arcade",  # historic or shopping arcade named after a person or place
        "Invented Shopping Arcade",
        "Invented Arcade Building",
        "Invented Arcade Mosaics",
        "Invented Arcade Street",
        "Invented Arcade and Example Railroad Depot",
        "Arcades of the Invented Convent",
        "Invented Bowling Ball Hill",
        "Invented Bowling Rocks",
        "Bowling Memorial",
        "Invented Bowling Cemetery",
    ],
)
@pytest.mark.parametrize("category", ["tourist_attraction", "landmark"])
def test_arcade_and_bowling_in_another_sense_keep_the_source_classification(category, name):
    result = run(category=category, name=name)
    plain = run(category=category, name="Invented Place")
    assert (
        result.primary_type,
        result.tourism_relevance,
        result.secondary_types,
        result.classification_confidence,
    ) == (
        plain.primary_type,
        plain.tourism_relevance,
        plain.secondary_types,
        plain.classification_confidence,
    )
    assert head(result, Dimension.CATEGORY).action == Action.NONE


def test_a_subcategory_overrides_an_ambiguous_leisure_word():
    art = run(category="landmark", subcategory="sculpture", name="Invented Bowling")
    assert art.primary_type == "tourist_attraction"


def test_untitled_artwork_is_not_invalid():
    art = run(category="landmark", subcategory="sculpture", name="Untitled")
    assert art.name_flags == ["generic_name"] and head(art, Dimension.NAME).action == Action.ENRICH
    for kw in ({"name": "Untitled"}, {"name": "Unnamed", "subcategory": "sculpture"}):
        assert run(category="landmark", **kw).name_flags == ["placeholder_name"]


@pytest.mark.parametrize(
    ("country", "name"),
    [("IN", "काल्पनिक निवास"), ("IN", "Invented Niwas"), ("GB", "Invented Cottage"), ("ES", "Casa Inventada")],
)
def test_suspected_residence_is_review_only(country, name):
    result = run(category="tourist_attraction", name=name, country_code=country)
    assert result.residential_class == "suspected_private_residence"
    assert "residential_candidate" in result.secondary_types
    visitor = head(result, Dimension.VISITOR)
    assert (visitor.action, visitor.confidence) == (Action.REVIEW, Confidence.LOW)
    assert name not in visitor.evidence
    assert result.crowd_readiness == "first_party_signal_restricted" and result.sensitive
    assert not any(a.action == Action.RESTRICT for a in result.assessments)


def test_residence_classes():
    assert run(category="museum", name="Invented Villa").residential_class == "museum"
    assert run(category="castle", subcategory="palace", name="Invented Palace").residential_class == "palace"
    manor = run(category="castle", subcategory="manor", name="Invented Manor")
    assert manor.residential_class == "unknown_accessibility" and manor.visitor_suitability == "review_required"
    open_manor = run(category="castle", subcategory="manor", name="Invented Manor", website="https://example.org")
    assert open_manor.visitor_suitability == "likely_visitor"
    haveli = run(category="tourist_attraction", name="Invented Haveli")
    assert haveli.residential_class == "heritage_mansion"
    official = run(category="tourist_attraction", name="Invented Raj Bhavan", opening_hours_raw="Mo 10:00-12:00")
    assert official.residential_class == "official_residence_open"
    society = run(category="religious_site", name="Invented Temple Housing Society")
    assert society.residential_class == "residential_with_public_venue"
    cafe = run(category="tourist_attraction", name="Invented Villa Cafe")
    assert cafe.residential_class == "commercial_in_residential"


def test_manual_decisions_win_and_contradictions_are_shown():
    home = run(category="museum", visitor_suitability="private_residence")
    assert home.residential_class == "confirmed_restricted" and home.access_restriction == "restricted"
    assert head(home, Dimension.ACCESS).action == Action.RESTRICT
    assert "visitor.decision_contradiction" in {a.rule_id for a in home.assessments}
    public = run(category="tourist_attraction", name="Invented Cottage", visitor_suitability="public_visitor")
    assert public.visitor_suitability == "public_visitor"
    public = run(category="tourist_attraction", name="Invented Warehouse", visitor_suitability="public_visitor")
    assert head(public, Dimension.VISITOR).conflicting and head(public, Dimension.VISITOR).action == Action.REVIEW


@pytest.mark.parametrize(
    ("category", "name", "flagged"),
    [
        ("tourist_attraction", "Invented Warehouse", True),
        ("tourist_attraction", "Invented कारखाना", True),
        ("landmark", "Invented Police Station", True),
        ("tourist_attraction", "Invented Factory Tours", False),
        ("historic_site", "Invented Railway Station", False),
        ("museum", "Invented Government Office Museum", False),
        ("tourist_attraction", "Invented University", False),
        ("historic_site", "Invented Factory", False),
    ],
)
def test_non_visitor_detection_and_exceptions(category, name, flagged):
    result = run(category=category, name=name)
    assert (result.visitor_suitability == "unsuitable_candidate") is flagged
    assert not any(a.action == Action.RESTRICT for a in result.assessments)


def test_lifecycle_words_are_not_a_doubt_for_ruins():
    ruins = run(category="archaeological_site", name="Invented Abandoned Village")
    assert ruins.visitor_suitability == "likely_visitor"
    assert run(category="park", name="Invented Park (under construction)").visitor_suitability == "review_required"
    assert run(category="viewpoint", name="Invented Mansion View").visitor_suitability == "likely_visitor"


def test_missing_access_evidence_is_unknown_not_public_or_review():
    access = head(run(), Dimension.ACCESS)
    assert (access.value, access.confidence, access.action) == ("unknown", Confidence.INSUFFICIENT, Action.NONE)


@pytest.mark.parametrize(
    ("raw", "state"),
    [
        (None, "missing"),
        ("24/7", "source_24_7_unverified"),
        ("Mo-Su 09:00-13:00,14:00-18:00", "source_unverified"),
        ("Fr-Sa 18:00-02:00", "source_unverified"),
        ("sunrise-sunset", "source_unverified_unparsed"),
        ("Apr-Sep Mo-Su 09:00-18:00; PH off", "seasonal_unverified"),
        ("closed", "closure_reported"),
        ('Mo off "temporarily closed"', "temporary_closure_reported"),
        ("Mo-Su 09:75-18:00", "malformed"),
        ("ask at the gate", "malformed"),
    ],
)
def test_opening_hours_states(raw, state):
    assert run(opening_hours_raw=raw, timezone="Asia/Kolkata").hours_state == state


def test_long_digit_runs_in_unparsable_hours_terminate():
    # Backtracked exponentially before; a regression shows as a hang.
    assert hours._raw_state("Mo-Fr " + "0900" * 20 + " by appointment") == "malformed"


def test_structured_hours_intervals():
    ok = [{"day": 0, "open": "18:00", "close": "02:00"}, {"day": 0, "open": "09:00", "close": "12:00"}]
    assert hours.interval_problems(ok) == []
    bad = [
        {"day": 7, "open": "09:00", "close": "10:00"},
        {"day": 1, "open": "09:00", "close": "09:00"},
        {"day": 2, "open": "09:00", "close": "12:00"},
        {"day": 2, "open": "11:00", "close": "13:00"},
    ]
    assert hours.interval_problems(bad) == ["empty_interval", "invalid_day", "overlapping_intervals"]


def test_source_timestamp_is_not_verification():
    stamp = datetime(2026, 1, 1, tzinfo=UTC)
    kw = {"opening_hours_raw": "Mo-Su 09:00-17:00", "hours_verified_at": stamp, "timezone": "Asia/Kolkata"}
    imported = run(hours_source_key="osm-destinations", **kw)
    assert imported.hours_state == "source_unverified"
    assert "hours.verification_timestamp" in {a.rule_id for a in imported.assessments}
    assert run(hours_source_key="rova-editorial", **kw).hours_state == "verified"


def _geo_review(record_id):
    return SpatialResult(
        boundary_class="mapped",
        assessments=[
            Assessment(
                destination_id=record_id,
                dimension=Dimension.GEOGRAPHY,
                value="outside_country",
                rule_id="geo.x",
                evidence_source="places",
                action=Action.REVIEW,
            )  # fmt: skip
        ],
    )


def test_content_readiness_and_priority():
    bare = run(category="viewpoint", admin_region="Maharashtra")
    assert bare.content_state == "multiple_requirements" and bare.enrichment_priority == 1
    assert {"description", "photo"} <= set(bare.content_missing)
    full = {"description": "Invented text", "description_source_key": "rova-editorial", "photo_count": 1}
    assert run(**full).content_state == "content_ready"
    assert run(**full).enrichment_priority is None
    assert run(**(full | {"photo_count": 0})).content_state == "photo_required"
    assert run(**(full | {"description_source_key": None})).content_state == "attribution_required"
    assert run(_geo_review(make_record().id), **full).content_state == "geographic_review_required"
    assert run(name="unnamed", **full).content_state == "insufficient_data"


def test_crowd_readiness():
    mapped = SpatialResult(boundary_class="mapped")
    assert run(mapped).crowd_readiness == "first_party_signal_candidate"
    assert run().crowd_readiness == "provider_validation_required"
    assert run(provider_venue_id="synthetic-id").crowd_readiness == "provider_mapping_exists"
    assert run(category="religious_site").crowd_readiness == "first_party_signal_restricted"
    assert run(crowd_contribution_eligible=False).crowd_readiness == "first_party_signal_restricted"
    assert run(_geo_review(make_record().id)).crowd_readiness == "geographic_review_required"
    duplicate = SpatialResult(boundary_class="mapped", duplicate_tier="likely")
    assert run(duplicate).crowd_readiness == "insufficient_evidence"


def test_every_lane_dimension_is_returned_deterministically_without_names():
    record = {"category": "unheard_of", "name": "Zzyzx Quixotic"}
    first, second = run(**record), run(**record)
    assert first == second
    assert {a.dimension for a in first.assessments} == {
        Dimension.NAME, Dimension.CATEGORY, Dimension.TOURISM, Dimension.VISITOR, Dimension.ACCESS,
        Dimension.OPERATIONAL, Dimension.CONTENT, Dimension.CROWD,
    }  # fmt: skip
    assert first.primary_type == "unknown"
    assert all("Zzyzx" not in a.evidence for a in first.assessments)
    assert outcome(category="museum") <= {"content.readiness", "hours.missing"}
