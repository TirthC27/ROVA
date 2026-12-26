"""Venue matching: pure functions, synthetic venues (coordinates near Goa / Paris, offsets in metres)."""

from __future__ import annotations

import math

import pytest

from app.domains.crowds.besttime.matching import (
    UNSUPPORTED_CATEGORIES,
    address_country,
    are_aliases,
    build_query,
    distance_limit_m,
    distance_m,
    evaluate,
    is_eligible,
    name_similarity,
    type_verdict,
)
from app.domains.crowds.besttime.types import ProviderVenue, RovaVenue

BAGA = (15.5553, 73.7517)
AGUADA = (15.4920, 73.7737)


def north(lat: float, lon: float, metres: float) -> tuple[float, float]:
    return lat + metres / 111_195.0, lon


def rova(name: str, category: str, at: tuple[float, float] = BAGA, **kw: object) -> RovaVenue:
    defaults: dict[str, object] = {
        "destination_id": "dst_test",
        "country_code": "IN",
        "country_name": "India",
        "admin_region": "Goa",
        "locality": None,
    }
    defaults.update(kw)
    return RovaVenue(name=name, category=category, lat=at[0], lon=at[1], **defaults)  # type: ignore[arg-type]


def provider(
    name: str,
    at: tuple[float, float] | None,
    venue_type: str | None = "TOURIST_DESTINATION",
    venue_types: tuple[str, ...] = (),
    address: str | None = "Goa, India",
) -> ProviderVenue:
    return ProviderVenue(
        venue_id="ven_TEST",
        name=name,
        address=address,
        lat=at[0] if at else None,
        lon=at[1] if at else None,
        timezone="Asia/Calcutta",
        venue_type=venue_type,
        venue_types=venue_types,
    )


BAGA_BEACH = rova("Baga Beach", "beach", locality="Calangute")


def test_haversine_is_metric() -> None:
    lat, lon = north(*BAGA, 1000)
    assert distance_m(*BAGA, lat, lon) == pytest.approx(1000, abs=1)


def test_baga_beach_resort_hotel_rejected() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach Resort", north(*BAGA, 150), "HOTEL", ("hotel", "lodging")))
    assert d.state == "rejected"
    assert "incompatible_type" in d.reasons and "commercial_name" in d.reasons


def test_baga_beach_shack_restaurant_rejected() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach Shack", north(*BAGA, 60), "RESTAURANT", ("restaurant",)))
    assert d.state == "rejected"
    assert "incompatible_type" in d.reasons and "commercial_name" in d.reasons


def test_commercial_name_alone_rejects_even_with_neutral_type() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach Cottages", north(*BAGA, 60), "OTHER"))
    assert d.state == "rejected" and d.reasons == ("commercial_name",)


def test_lodging_detail_type_rejects_even_when_broad_type_is_allowed() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach", north(*BAGA, 60), "PARK", ("resort_hotel",)))
    assert d.state == "rejected" and "incompatible_type" in d.reasons


def test_aguada_fort_matches_fort_aguada() -> None:
    v = rova("Aguada Fort", "fort", at=AGUADA, locality="Candolim")
    d = evaluate(v, provider("Fort Aguada", north(*AGUADA, 120), "TOURIST_DESTINATION", ("fortress",)))
    assert d.state == "matched", d
    assert d.checks["distance_limit_m"] == 300
    assert d.checks["name_similarity"] == 1.0
    assert d.checks["type_verdict"] == "allowed"
    assert 110 < d.checks["distance_m"] < 130  # type: ignore[operator]


def test_correct_venue_5km_away_rejected_too_far() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach", north(*BAGA, 5000), "PARK"))
    assert d.state == "rejected" and d.reasons == ("too_far",)


def test_similar_name_at_1_3x_limit_is_ambiguous() -> None:
    limit = distance_limit_m(BAGA_BEACH)
    d = evaluate(BAGA_BEACH, provider("Baga Beach", north(*BAGA, 1.3 * limit), "PARK"))
    assert d.state == "ambiguous" and "distance_grey_zone" in d.reasons


def test_restaurant_inside_museum_rejected() -> None:
    v = rova("Goa State Museum", "museum", locality="Panaji")
    d = evaluate(v, provider("Museum Cafe Goa State Museum", north(*BAGA, 20), "RESTAURANT", ("cafe",)))
    assert d.state == "rejected" and "incompatible_type" in d.reasons


def test_other_type_strong_name_close_matched() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach", north(*BAGA, 200), "OTHER"))
    assert d.state == "matched" and d.checks["type_verdict"] == "neutral"


def test_other_type_weak_name_ambiguous() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Shore", north(*BAGA, 200), "OTHER"))
    assert d.state == "ambiguous"
    assert 0.6 <= d.checks["name_similarity"] < 0.85  # type: ignore[operator]
    assert "name_partial" in d.reasons and "type_unverified" in d.reasons


def test_partial_name_matches_only_with_allowed_type_and_close() -> None:
    v = rova("Aguada Fort", "fort", at=AGUADA)
    close = evaluate(v, provider("Aguada Fort Lighthouse", north(*AGUADA, 100), "HISTORICAL"))
    assert close.state == "matched" and close.reasons[0] == "name_partial"
    farther = evaluate(v, provider("Aguada Fort Lighthouse", north(*AGUADA, 250), "HISTORICAL"))
    assert farther.state == "ambiguous"


def test_unverified_type_strong_name_ambiguous() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach", north(*BAGA, 100), "STADIUM"))
    assert d.state == "ambiguous" and d.reasons == ("type_unverified",)


def test_country_mismatch_rejected() -> None:
    v = rova("Eiffel Tower", "landmark", at=(48.8584, 2.2945), country_code="FR", country_name="France",
             admin_region="Île-de-France", locality="Paris")  # fmt: skip
    p = provider("Eiffel Tower", north(48.8584, 2.2945, 50), "TOURIST_DESTINATION",
                 address="3000 Eiffel Tower Dr, Paris, TN 38242 United States")  # fmt: skip
    d = evaluate(v, p)
    assert d.state == "rejected" and "country_mismatch" in d.reasons
    assert d.checks["country_ok"] is False


def test_country_unknown_or_same_does_not_reject() -> None:
    assert address_country("Some Rd, Testville") is None
    assert address_country("Fort Aguada Rd, Candolim, Goa 403515 India") == "IN"
    assert address_country("Sheikh Zayed Rd, Dubai, United Arab Emirates") == "AE"
    d = evaluate(BAGA_BEACH, provider("Baga Beach", north(*BAGA, 100), "PARK", address="Calangute, Goa"))
    assert d.state == "matched" and d.checks["country_ok"] is None


def test_localized_and_alt_name_match() -> None:
    v = rova("Kölner Dom", "religious_site", at=(50.9413, 6.9583), country_code="DE", country_name="Germany",
             admin_region="Nordrhein-Westfalen", locality="Köln", alt_names=("Hohe Domkirche St. Petrus",),
             localized_names={"en": "Cologne Cathedral"})  # fmt: skip
    d = evaluate(v, provider("Cologne Cathedral", north(50.9413, 6.9583, 40), "CHURCH", address="Köln, Germany"))
    assert d.state == "matched" and d.checks["best_name"] == "Cologne Cathedral"
    alt = evaluate(v, provider("Hohe Domkirche Sankt Petrus", north(50.9413, 6.9583, 40), "CHURCH"))
    assert alt.checks["best_name"] == "Hohe Domkirche St. Petrus"


def test_name_similarity_ignores_location_tokens_and_accents() -> None:
    sim, _ = name_similarity(["Basilica of Bom Jesus"], "Basilica of Bom Jesus, Old Goa", {"old", "goa", "india"})
    assert sim == 1.0
    assert name_similarity(["Café de Flore"], "Cafe de Flore")[0] == 1.0


def test_missing_provider_coordinates_ambiguous() -> None:
    d = evaluate(BAGA_BEACH, provider("Baga Beach", None, "PARK"))
    assert d.state == "ambiguous" and "no_coordinates" in d.reasons


def test_boundary_widens_limit_with_cap() -> None:
    small = rova("Big Park", "park", has_boundary=True, boundary_area_m2=math.pi * 3000**2)
    assert distance_limit_m(small) == pytest.approx(3300)
    huge = rova("Huge Park", "national_park", has_boundary=True, boundary_area_m2=math.pi * 50_000**2)
    assert distance_limit_m(huge) == 5000
    tiny = rova("X", "museum", has_boundary=True, boundary_area_m2=100.0)
    assert distance_limit_m(tiny) == pytest.approx(math.sqrt(100 / math.pi) + 300)
    assert distance_limit_m(rova("X", "museum")) == 300


def test_shopping_category_accepts_shopping_types() -> None:
    assert type_verdict("market", "MARKET") == "allowed"
    assert type_verdict("market", "RESTAURANT") == "unverified"
    assert type_verdict("market", "HOTEL") == "incompatible"
    assert type_verdict("beach", "SHOPPING") == "incompatible"
    assert type_verdict("beach", None) == "neutral"
    v = rova("Mapusa Market", "market", locality="Mapusa")
    assert evaluate(v, provider("Mapusa Market Shop", north(*BAGA, 100), "MARKET")).state != "rejected"


def test_build_query_uses_catalogue_parts_only() -> None:
    q = build_query(rova("Baga Beach", "beach", locality="Calangute", admin_region="Goa"))
    assert q is not None and q.name == "Baga Beach" and q.address == "Calangute, Goa, India"
    q2 = build_query(rova("Singapore Zoo", "zoo", country_code="SG", country_name="Singapore",
                          admin_region="Singapore", locality=None))  # fmt: skip
    assert q2 is not None and q2.address == "Singapore"  # duplicates dropped, nothing invented
    q3 = build_query(rova("Baga Beach", "beach", admin_region="Goa", locality="  "))
    assert q3 is not None and q3.address == "Goa, India"


def test_build_query_with_only_country_is_none() -> None:
    assert build_query(rova("Baga Beach", "beach", admin_region=None, locality=None)) is None


def test_eligibility() -> None:
    assert is_eligible(BAGA_BEACH) == (True, None)
    for cat in UNSUPPORTED_CATEGORIES:
        assert is_eligible(rova("X", cat)) == (False, "category_not_supported")


def test_aliases() -> None:
    a = rova("Aguada Fort", "fort", at=AGUADA)
    b = rova("Fort Aguada", "historic_site", at=north(*AGUADA, 150), destination_id="dst_other")
    assert are_aliases(a, b)
    assert not are_aliases(a, rova("Fort Aguada", "fort", at=north(*AGUADA, 2000)))  # too far
    assert not are_aliases(a, rova("Aguada Fort", "beach", at=north(*AGUADA, 100)))  # incompatible group
    assert not are_aliases(a, rova("Reis Magos Fort", "fort", at=north(*AGUADA, 100)))  # different name
    assert are_aliases(a, rova("Aguada Fort", "tourist_attraction", at=north(*AGUADA, 100)))  # generic category
