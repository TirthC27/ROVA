"""Venue rule set and country registry (pure functions, no database)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.domains.discovery.venues import classify as k
from app.domains.discovery.venues.config import CONFIG_DIR, load_registry, load_rules, registry, rules

R = rules()


def c(tags: dict, langs: tuple[str, ...] = ()) -> k.Venue | k.Rejected | None:
    return k.classify(tags, R, langs)


@pytest.mark.parametrize(
    "tags,category,sub",
    [
        ({"natural": "beach", "name": "TEST Beach"}, "beach", None),
        ({"waterway": "waterfall", "name": "TEST Falls"}, "waterfall", None),
        ({"tourism": "viewpoint", "name": "TEST View"}, "viewpoint", None),
        ({"leisure": "park", "name": "TEST Park"}, "park", None),
        ({"leisure": "garden", "name": "TEST Garden"}, "garden", None),
        ({"boundary": "national_park", "name": "TEST NP"}, "national_park", None),
        ({"boundary": "protected_area", "protect_class": "2", "name": "TEST NP"}, "national_park", None),
        ({"leisure": "nature_reserve", "name": "TEST Reserve"}, "nature_reserve", None),
        ({"tourism": "picnic_site", "name": "TEST Picnic"}, "picnic_site", None),
        ({"historic": "fort", "name": "TEST Fort"}, "fort", None),
        ({"historic": "castle", "castle_type": "fortress", "name": "TEST"}, "fort", "fortress"),
        ({"historic": "castle", "castle_type": "stately", "name": "TEST"}, "castle", "stately"),
        ({"tourism": "museum", "name": "TEST Museum"}, "museum", None),
        ({"tourism": "gallery", "name": "TEST Gallery"}, "art_gallery", None),
        ({"historic": "archaeological_site", "name": "TEST Site"}, "archaeological_site", None),
        ({"historic": "monument", "name": "TEST Monument"}, "monument", None),
        ({"tourism": "zoo", "name": "TEST Zoo"}, "zoo", None),
        ({"tourism": "aquarium", "name": "TEST Aquarium"}, "aquarium", None),
        ({"tourism": "theme_park", "name": "TEST Park"}, "theme_park", None),
        ({"leisure": "water_park", "name": "TEST Splash"}, "water_park", None),
        ({"shop": "mall", "name": "TEST Mall"}, "shopping_mall", None),
        ({"amenity": "marketplace", "name": "TEST Market"}, "market", None),
        ({"man_made": "lighthouse", "name": "TEST Light"}, "landmark", None),
        ({"man_made": "tower", "tower:type": "observation", "name": "TEST Tower"}, "observation_deck", None),
        ({"tourism": "attraction", "name": "TEST Attraction"}, "tourist_attraction", None),
        ({"amenity": "monastery", "name": "TEST Monastery"}, "religious_site", "monastery"),
        (
            {"amenity": "place_of_worship", "religion": "hindu", "wikidata": "Q1", "name": "TEST Temple"},
            "religious_site",
            "temple",
        ),
        (
            {"amenity": "place_of_worship", "religion": "christian", "historic": "yes", "name": "TEST Church"},
            "religious_site",
            "church",
        ),
        (
            {"amenity": "place_of_worship", "religion": "muslim", "tourism": "attraction", "name": "TEST"},
            "religious_site",
            "mosque",
        ),
    ],
)
def test_tag_classification(tags, category, sub):
    v = c(tags)
    assert isinstance(v, k.Venue), v
    assert (v.category, v.subcategory) == (category, sub)


def test_first_matching_rule_wins():
    # A fort that is also tagged as an attraction is a fort; a zoo in a park is a zoo.
    assert c({"historic": "fort", "tourism": "attraction", "name": "TEST"}).category == "fort"
    assert c({"tourism": "zoo", "leisure": "park", "name": "TEST"}).category == "zoo"


@pytest.mark.parametrize(
    "tags,reason",
    [
        ({"leisure": "park", "access": "private", "name": "TEST"}, "private_access"),
        ({"tourism": "attraction", "military": "bunker", "name": "TEST"}, "military"),
        ({"leisure": "park", "landuse": "military", "name": "TEST"}, "military"),
        ({"tourism": "museum", "disused": "yes", "name": "TEST"}, "disused"),
        ({"historic": "castle", "building": "house", "name": "TEST"}, "private_residence"),
        ({"historic": "building", "wikidata": "Q1", "office": "company", "name": "TEST"}, "office"),
        ({"tourism": "viewpoint"}, "no_name"),
        ({"amenity": "place_of_worship", "religion": "christian", "name": "TEST Parish"}, "not_notable"),
        ({"natural": "peak", "name": "TEST Hill"}, "not_notable"),
        ({"tourism": "attraction", "name": "TEST Beach Resort"}, "business_name"),
        ({"tourism": "attraction", "amenity": "restaurant", "name": "TEST Place"}, "food_and_drink"),
    ],
)
def test_exclusions_and_rejections(tags, reason):
    v = c(tags)
    assert isinstance(v, k.Rejected) and v.reason == reason


def test_not_a_candidate():
    assert c({"amenity": "restaurant", "name": "TEST"}) is None
    assert c({"building": "yes"}) is None
    assert c({"historic": "memorial", "memorial": "plaque", "name": "TEST"}) is None  # small plaques excluded


def test_house_museum_is_not_a_private_residence():
    assert c({"tourism": "museum", "building": "house", "name": "TEST House Museum"}).category == "museum"


def test_names_localized_alt_and_missing_english_is_fine():
    v = c(
        {
            "natural": "beach",
            "name": "TEST बागा",
            "name:hi": "बागा",
            "name:ru": "Бага",
            "alt_name": "TEST Baga;TEST Baga Beach",
            "website": "https://example.test",
        },
        ("hi",),
    )
    assert v.name == "TEST बागा"  # no English name needed
    assert v.localized_names == {"hi": "बागा"}  # only configured languages (en + country languages)
    assert v.alt_names == ["TEST Baga", "TEST Baga Beach"]
    assert v.website == "https://example.test"
    assert c({"natural": "beach", "name": "TEST", "website": "javascript:alert(1)"}).website is None


def test_sensitive_destinations_are_not_crowd_contribution_eligible():
    assert c({"amenity": "monastery", "name": "TEST"}).sensitive is True
    assert c({"historic": "memorial", "memorial": "war_memorial", "name": "TEST"}).sensitive is True
    assert c({"natural": "beach", "name": "TEST"}).sensitive is False


def test_name_keys():
    sw = R.stopwords
    assert k.name_key("Basilica of Bom Jesus", sw) == k.name_key("Bom Jésus Basilica", sw)
    assert k.name_key("St. Mary's Church", sw) == k.name_key("st mary s church", sw)  # punctuation -> spaces
    assert k.name_key("Fort Aguada", sw) != k.name_key("Fort Aguada Lighthouse", sw)
    # Devanagari keeps vowel signs (stripping them would conflate different names)
    assert k.name_key("श्री मंगेश मंदिर", sw) == "मंगेश मंदिर श्री"
    v = c({"historic": "fort", "name": "TEST Cabo de Rama Fort"})
    assert "cabo rama test" in v.weak_keys and "cabo fort rama test" in v.name_keys


def test_association_candidates():
    assert k.association_candidate({"building": "yes", "name": "TEST Hall"}, R) == ("yes", ["hall test"])
    assert k.association_candidate({"building": "church"}, R) == ("church", [])
    assert k.association_candidate({"building": "yes"}, R) is None  # unnamed generic building: no evidence
    assert k.association_candidate({"landuse": "residential", "name": "TEST Town"}, R) is None


def test_rules_file_is_consistent_and_validated(tmp_path: Path):
    assert R.filter_keys() and all(r.category in R.categories for r in R.rules)
    bad = tmp_path / "r.yaml"
    bad.write_text((CONFIG_DIR / "venue_rules.yaml").read_text().replace("category: beach,", "category: nope,", 1))
    with pytest.raises(ValueError, match="unknown category"):
        load_rules(bad)


def test_country_registry():
    reg = registry()
    assert sorted(reg.countries) == sorted(
        ["IN", "US", "GB", "CA", "AU", "AE", "SG", "MY", "PH", "FR", "DE", "NL", "ES", "IT"]
    )
    assert "CN" not in reg.countries and "CN" in reg.excluded
    # Malaysia and Singapore share one extract; it is processed once.
    assert [e.key for e in reg.extracts_for(["MY", "SG"])] == ["malaysia-singapore-brunei"]
    assert reg.countries["ES"].timezone_for("Canarias") == "Atlantic/Canary"
    assert reg.countries["ES"].timezone_for("Andalucía") == "Europe/Madrid"
    assert reg.countries["ES"].timezone_for(None) is None  # several zones, region unknown: no guess
    assert reg.countries["US"].timezone_for("California") is None
    assert reg.regions["goa"].country == "IN"


def test_registry_refuses_excluded_country(tmp_path: Path):
    text = (CONFIG_DIR / "countries.yaml").read_text()
    p = tmp_path / "c.yaml"
    p.write_text(text.replace("countries:\n  IN:", "countries:\n  CN: {name: China, extract: india}\n  IN:", 1))
    with pytest.raises(ValueError, match="excluded"):
        load_registry(p)
