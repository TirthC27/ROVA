"""ROVA venue <-> BestTime venue matching. Pure functions: no database, no HTTP.

BestTime geocodes a name + address to one place and returns it; that place is accepted only when distance,
name, provider type and country agree with the ROVA venue. A beach is never mapped to a resort, shack or hotel
that merely carries the beach's name ("Baga Beach Resort"). Address parts are taken from the ROVA catalogue as they
are; nothing is invented or geocoded.
"""

from __future__ import annotations

import difflib
import math
import re
import unicodedata
from collections.abc import Iterable

from app.domains.crowds.besttime.types import ForecastQuery, MatchDecision, ProviderVenue, RovaVenue

NAME_MAX = 256  # BestTime input limits
ADDRESS_MAX = 1024

# Natural or settlement categories BestTime has no foot-traffic data for (it models visited businesses and POIs).
UNSUPPORTED_CATEGORIES = frozenset(
    {
        "mountain_pass", "valley", "river", "forest", "picnic_site", "village", "mountain_peak", "hill_station",
        "cave", "island", "bay",
    }
)  # fmt: skip

# --- distance ---------------------------------------------------------------------------------------------------

COMPACT_M, MEDIUM_M, LARGE_M, BOUNDARY_CAP_M, BOUNDARY_MARGIN_M = 300.0, 800.0, 1500.0, 5000.0, 300.0
_SIZE: dict[str, float] = {
    **dict.fromkeys(
        ("museum", "art_gallery", "monument", "religious_site", "observation_deck", "landmark", "aquarium", "fort",
         "cultural_attraction"), COMPACT_M,
    ),
    **dict.fromkeys(
        ("castle", "heritage_site", "historic_site", "archaeological_site", "zoo", "theme_park", "water_park",
         "garden", "shopping_mall", "market", "shopping_district", "tourist_attraction", "recreation_area",
         "viewpoint", "waterfall"), MEDIUM_M,
    ),
    **dict.fromkeys(
        ("beach", "national_park", "nature_reserve", "forest", "lake", "island", "bay", "park", "valley",
         "mountain_peak", "natural_attraction", "hill_station", "river", "village"), LARGE_M,
    ),
}  # fmt: skip
# Categories without a size class (mountain_pass, cave, picnic_site) use MEDIUM_M.

MATCH_NAME = 0.85  # name similarity sufficient with an allowed or neutral provider type
PARTIAL_NAME = 0.6  # sufficient only with an allowed specific type and within half the distance limit


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle (haversine) distance in metres."""
    r = 6_371_008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def distance_limit_m(v: RovaVenue) -> float:
    limit = _SIZE.get(v.category, MEDIUM_M)
    if v.has_boundary and v.boundary_area_m2 and v.boundary_area_m2 > 0:
        limit = max(limit, min(math.sqrt(v.boundary_area_m2 / math.pi) + BOUNDARY_MARGIN_M, BOUNDARY_CAP_M))
    return limit


# --- provider types ---------------------------------------------------------------------------------------------

_NATURE = frozenset({"PARK", "TOURIST_DESTINATION", "NATURE_RESERVE", "NATIONAL_PARK", "SCENIC_POINT", "HIKING"})
_WATER = _NATURE | {"SWIMMING", "BOATING", "FISHING"}
_RELIGIOUS = frozenset({"CHURCH", "MOSQUE", "HINDU_TEMPLE", "BUDDHIST_TEMPLE", "TEMPLE", "MORMON_TEMPLE"})
_HERITAGE = _RELIGIOUS | {"TOURIST_DESTINATION", "HISTORICAL", "MONUMENT", "PALACE"}
_SHOPPING = frozenset(
    {"SHOPPING", "SHOPPING_CENTER", "MARKET", "APPAREL", "SOUVENIR_SHOP", "GIFTS", "ANTIQUES", "SPORTING_GOODS",
     "SUPERMARKET", "GROCERY", "TOURIST_DESTINATION"}
)  # fmt: skip
SHOPPING_CATEGORIES = frozenset({"market", "shopping_mall", "shopping_district"})

ALLOWED_TYPES: dict[str, frozenset[str]] = {
    "beach": _NATURE - {"HIKING"} | {"SWIMMING"},
    "island": _WATER | {"FERRY_TERMINAL"},
    "bay": _WATER,
    "lake": _WATER,
    "river": _WATER,
    "waterfall": _WATER,
    "mountain_peak": _NATURE | {"WINTER_SPORTS"},
    "mountain_pass": _NATURE | {"WINTER_SPORTS"},
    "valley": _NATURE,
    "hill_station": _NATURE | {"WINTER_SPORTS"},
    "viewpoint": _NATURE | {"MONUMENT", "LIGHTHOUSE", "BRIDGE"},
    "observation_deck": frozenset({"SCENIC_POINT", "TOURIST_DESTINATION", "MONUMENT", "LIGHTHOUSE", "BRIDGE"}),
    "cave": _NATURE,
    "forest": _NATURE,
    "nature_reserve": _NATURE,
    "national_park": _NATURE,
    "natural_attraction": _WATER,
    "park": _NATURE | {"BOTANICAL_GARDEN"},
    "garden": _NATURE | {"BOTANICAL_GARDEN"},
    "picnic_site": _NATURE,
    "recreation_area": _WATER | {"BOTANICAL_GARDEN"},
    "fort": _HERITAGE | {"MUSEUM", "LIGHTHOUSE"},
    "castle": _HERITAGE | {"MUSEUM"},
    "heritage_site": _HERITAGE | {"MUSEUM"},
    "historic_site": _HERITAGE | {"MUSEUM"},
    "archaeological_site": _HERITAGE | {"MUSEUM"},
    "monument": _HERITAGE,
    "religious_site": _HERITAGE,
    "landmark": _HERITAGE | {"SCENIC_POINT", "LIGHTHOUSE", "BRIDGE", "MUSEUM"},
    "cultural_attraction": _HERITAGE | {"MUSEUM", "ARTS", "PERFORMING_ARTS", "CONCERT_HALL", "VISITOR_CENTER"},
    "tourist_attraction": _HERITAGE | _NATURE | {"MUSEUM", "LIGHTHOUSE", "BRIDGE", "VISITOR_CENTER"},
    "museum": frozenset({"MUSEUM", "ARTS", "HISTORICAL", "TOURIST_DESTINATION", "PALACE", "VISITOR_CENTER"}),
    "art_gallery": frozenset({"ARTS", "MUSEUM", "TOURIST_DESTINATION"}),
    "zoo": frozenset({"ZOO", "AQUARIUM", "PARK", "TOURIST_DESTINATION"}),
    "aquarium": frozenset({"AQUARIUM", "ZOO", "TOURIST_DESTINATION"}),
    "theme_park": frozenset({"AMUSEMENT_PARK", "TOURIST_DESTINATION", "PARK", "FAIRGROUNDS"}),
    "water_park": frozenset({"AMUSEMENT_PARK", "SWIMMING", "TOURIST_DESTINATION", "PARK"}),
    "village": frozenset({"TOURIST_DESTINATION", "HISTORICAL"}),
    "market": _SHOPPING,
    "shopping_mall": _SHOPPING,
    "shopping_district": _SHOPPING,
}
NEUTRAL_TYPES = frozenset({"OTHER"})
# Broad types that cannot be a non-shopping ROVA place (food, drink, lodging, retail, services, transport, ...).
_LODGING_TYPES = frozenset({"HOTEL", "LODGING", "RESORT", "MOTEL", "HOSTEL"})
_SERVICE_TYPES = _LODGING_TYPES | {
    "PHARMACY", "PERSONAL_CARE", "DENTIST", "DOCTOR", "HOSPITAL", "BANKING", "CASH_MACHINE", "VEHICLE",
    "GAS_STATION", "CAR_RENTAL", "AIRPORT", "PUBLIC_TRANSIT", "TRAIN_STATION", "SUBWAY_STATION", "BUS_STATION",
    "GOVERNMENT", "CITY_HALL", "POST_OFFICE", "POLICE", "EMBASSY", "SCHOOL", "UNIVERSITY", "SKILL_INSTRUCTION",
    "CLUBS", "CASINO", "INDUSTRIAL", "REST_AREA", "MOVIE_THEATER",
}  # fmt: skip
INCOMPATIBLE_TYPES = _SERVICE_TYPES | {
    "RESTAURANT", "FAST_FOOD", "BAR", "CAFE", "COFFEE", "TEA", "BAKERY", "BREWERY", "WINERY", "FOOD_AND_DRINK",
    "FOOD_DELIVERY", "SUPERMARKET", "GROCERY", "SHOPPING", "SHOPPING_CENTER", "APPAREL", "SPORTING_GOODS", "GIFTS",
    "SOUVENIR_SHOP", "ANTIQUES", "MARKET", "SPA",
}  # fmt: skip
SHOPPING_INCOMPATIBLE_TYPES = _SERVICE_TYPES
# Words in BestTime's detailed venue_types marking lodging, food or nightlife businesses.
_LODGING_WORDS = ("hotel", "resort", "lodging", "hostel", "motel", "guest_house", "inn", "bed_and_breakfast")
_FOOD_WORDS = ("restaurant", "cafe", "bar", "night_club", "meal_takeaway", "store")


def type_verdict(category: str, venue_type: str | None, venue_types: Iterable[str] = ()) -> str:
    """'allowed' | 'neutral' (OTHER/unknown) | 'unverified' (known type, not expected) | 'incompatible'."""
    shopping = category in SHOPPING_CATEGORIES
    words = _LODGING_WORDS if shopping else _LODGING_WORDS + _FOOD_WORDS
    for detailed in venue_types:
        padded = f"_{detailed.casefold().replace(' ', '_')}_"
        if any(f"_{w}_" in padded for w in words):
            return "incompatible"
    t = (venue_type or "").strip().upper()
    if not t or t in NEUTRAL_TYPES:
        return "neutral"
    if t in ALLOWED_TYPES.get(category, frozenset()):
        return "allowed"
    if t in (SHOPPING_INCOMPATIBLE_TYPES if shopping else INCOMPATIBLE_TYPES):
        return "incompatible"
    return "unverified"


# --- names ------------------------------------------------------------------------------------------------------

COMMERCIAL_WORDS = frozenset(
    {
        "resort", "resorts", "hotel", "hotels", "restaurant", "cafe", "shack", "shacks", "bar", "inn", "villa",
        "villas", "hostel", "spa", "club", "lodge", "guesthouse", "homestay", "residency", "suites", "apartments",
        "store", "shop", "kitchen", "grill", "pub", "bistro", "cottage", "cottages", "stay", "rooms", "tours",
        "rentals",
    }
)  # fmt: skip
_SHOPPING_OK_WORDS = frozenset({"store", "shop"})


def _tokens(value: str | None) -> list[str]:
    """Case-folded tokens; Latin accents removed (NFKD), punctuation dropped. Non-Latin combining marks are kept so
    Devanagari or Tamil names are not conflated."""
    if not value:
        return []
    out: list[str] = []
    prev_latin = False
    for ch in unicodedata.normalize("NFKD", value.casefold()):
        if unicodedata.combining(ch):
            if prev_latin:
                continue
        else:
            prev_latin = ord(ch) < 0x250
        out.append(ch if unicodedata.category(ch)[0] in "LMN" else " ")
    return "".join(out).split()


def _names(v: RovaVenue) -> list[str]:
    seen: list[str] = []
    for n in (v.name, *v.alt_names, *v.localized_names.values()):
        if n and n.strip() and n not in seen:
            seen.append(n)
    return seen


def _place_tokens(v: RovaVenue) -> set[str]:
    out: set[str] = set()
    for part in (v.locality, v.admin_region, v.country_name):
        out.update(_tokens(part))
    return out


def _similarity(a: list[str], b: list[str]) -> float:
    if not a or not b:
        return 0.0
    ratio = difflib.SequenceMatcher(None, " ".join(a), " ".join(b), autojunk=False).ratio()
    sa, sb = set(a), set(b)
    return max(ratio, len(sa & sb) / len(sa | sb))


def name_similarity(names: Iterable[str], candidate: str | None, ignore: set[str] = frozenset()) -> tuple[float, str]:
    """Best similarity of `candidate` to any of `names`: max(difflib ratio, token-set Jaccard). Candidate tokens in
    `ignore` (the venue's locality/region/country) that are not part of the compared name do not count against it."""
    cand = _tokens(candidate)
    best, best_name = 0.0, ""
    for n in names:
        toks = _tokens(n)
        trimmed = [t for t in cand if t not in ignore or t in toks] or cand
        s = _similarity(toks, trimmed)
        if s > best:
            best, best_name = s, n
    return round(best, 4), best_name


def _commercial_extra(v: RovaVenue, provider_name: str | None) -> list[str]:
    own: set[str] = set()
    for n in _names(v):
        own.update(_tokens(n))
    allowed = own | _place_tokens(v)
    words = COMMERCIAL_WORDS - _SHOPPING_OK_WORDS if v.category in SHOPPING_CATEGORIES else COMMERCIAL_WORDS
    return [t for t in _tokens(provider_name) if t not in allowed and t in words]


# --- country ----------------------------------------------------------------------------------------------------

# Names as BestTime/Google print them in addresses, for the 14 target countries and their neighbours.
COUNTRY_NAMES: dict[str, tuple[str, ...]] = {
    "IN": ("india",),
    "US": ("united states", "usa", "united states of america"),
    "GB": ("united kingdom", "uk"),
    "CA": ("canada",),
    "AU": ("australia",),
    "AE": ("united arab emirates", "uae"),
    "SG": ("singapore",),
    "MY": ("malaysia",),
    "PH": ("philippines",),
    "FR": ("france",),
    "DE": ("germany", "deutschland"),
    "NL": ("netherlands", "the netherlands", "nederland"),
    "ES": ("spain", "espana"),
    "IT": ("italy", "italia"),
    "PK": ("pakistan",),
    "NP": ("nepal",),
    "LK": ("sri lanka",),
    "BD": ("bangladesh",),
    "BT": ("bhutan",),
    "MV": ("maldives",),
    "CN": ("china",),
    "MX": ("mexico",),
    "IE": ("ireland",),
    "NZ": ("new zealand",),
    "OM": ("oman",),
    "QA": ("qatar",),
    "SA": ("saudi arabia",),
    "BH": ("bahrain",),
    "KW": ("kuwait",),
    "ID": ("indonesia",),
    "TH": ("thailand",),
    "BN": ("brunei", "brunei darussalam"),
    "VN": ("vietnam", "viet nam"),
    "BE": ("belgium", "belgie", "belgique"),
    "LU": ("luxembourg",),
    "CH": ("switzerland", "schweiz", "suisse", "svizzera"),
    "AT": ("austria", "osterreich"),
    "PL": ("poland",),
    "CZ": ("czechia", "czech republic"),
    "DK": ("denmark",),
    "PT": ("portugal",),
    "AD": ("andorra",),
    "MC": ("monaco",),
    "SM": ("san marino",),
    "VA": ("vatican city",),
    "SI": ("slovenia",),
    "HR": ("croatia",),
    "MT": ("malta",),
}
_COUNTRY_BY_NAME = {n: code for code, names in COUNTRY_NAMES.items() for n in names}


def address_country(address: str | None) -> str | None:
    """ISO code of the country named at the end of a provider address, or None when it names no known country."""
    if not address:
        return None
    last = address.split(",")[-1]
    toks = [t for t in _tokens(last) if not re.fullmatch(r"\d+", t)]
    for size in (4, 3, 2, 1):  # longest suffix first: "united arab emirates" before "emirates"
        if len(toks) >= size and (code := _COUNTRY_BY_NAME.get(" ".join(toks[-size:]))):
            return code
    return None


def _country_ok(v: RovaVenue, address: str | None) -> bool | None:
    code = address_country(address)
    if code is None:
        return None
    own = {(v.country_code or "").upper()}
    own_name = _COUNTRY_BY_NAME.get(" ".join(_tokens(v.country_name)))
    if own_name:
        own.add(own_name)
    return code in own


# --- public API -------------------------------------------------------------------------------------------------


def build_query(v: RovaVenue) -> ForecastQuery | None:
    """Name + address from catalogue fields only. None when neither locality nor admin region is known."""
    name = (v.name or "").strip()
    locality, region = (v.locality or "").strip(), (v.admin_region or "").strip()
    if not name or not (locality or region):
        return None
    parts: list[str] = []
    for p in (locality, region, (v.country_name or "").strip()):
        if p and p.casefold() not in {x.casefold() for x in parts}:
            parts.append(p)
    return ForecastQuery(name=name[:NAME_MAX], address=", ".join(parts)[:ADDRESS_MAX])


def is_eligible(v: RovaVenue) -> tuple[bool, str | None]:
    if v.category in UNSUPPORTED_CATEGORIES:
        return False, "category_not_supported"
    return True, None


def evaluate(v: RovaVenue, p: ProviderVenue) -> MatchDecision:
    """Decide whether BestTime venue `p` is ROVA venue `v`."""
    limit = distance_limit_m(v)
    dist = None if p.lat is None or p.lon is None else distance_m(v.lat, v.lon, p.lat, p.lon)
    sim, best = name_similarity(_names(v), p.name, _place_tokens(v))
    verdict = type_verdict(v.category, p.venue_type, p.venue_types)
    country_ok = _country_ok(v, p.address)
    commercial = _commercial_extra(v, p.name)
    checks: dict[str, object] = {
        "distance_m": None if dist is None else round(dist, 1),
        "distance_limit_m": round(limit, 1),
        "name_similarity": sim,
        "best_name": best,
        "type_verdict": verdict,
        "country_ok": country_ok,
    }
    if commercial:
        checks["commercial_tokens"] = commercial
    type_score = {"allowed": 1.0, "neutral": 0.5, "unverified": 0.3}.get(verdict, 0.0)
    dist_score = 0.0 if dist is None else max(0.0, 1.0 - dist / (2 * limit))
    score = round(0.5 * sim + 0.3 * dist_score + 0.2 * type_score, 4)

    rejected: list[str] = []
    if country_ok is False:
        rejected.append("country_mismatch")
    if verdict == "incompatible":
        rejected.append("incompatible_type")
    if commercial:
        rejected.append("commercial_name")
    if dist is not None and dist > 2 * limit:
        rejected.append("too_far")
    if rejected:
        return MatchDecision("rejected", score, tuple(rejected), checks)

    if dist is not None and dist <= limit:
        if sim >= MATCH_NAME and verdict in ("allowed", "neutral"):
            return MatchDecision("matched", score, ("name_match", f"type_{verdict}", "distance_ok"), checks)
        if sim >= PARTIAL_NAME and verdict == "allowed" and dist <= limit / 2:
            return MatchDecision("matched", score, ("name_partial", "type_allowed", "distance_close"), checks)

    reasons: list[str] = []
    if dist is None:
        reasons.append("no_coordinates")
    elif dist > limit:
        reasons.append("distance_grey_zone")
    if sim < PARTIAL_NAME:
        reasons.append("name_mismatch")
    elif sim < MATCH_NAME:
        reasons.append("name_partial")
    if verdict != "allowed":
        reasons.append("type_unverified")
    if not reasons:  # partial name with an allowed type, but beyond half the limit
        reasons.append("name_partial")
    return MatchDecision("ambiguous", score, tuple(dict.fromkeys(reasons)), checks)


# Category groups for aliasing: two ROVA venues are one real place only within the same group (or when one side is
# a generic attraction category).
_GROUPS: dict[str, str] = {
    **dict.fromkeys(("beach", "island", "bay", "lake", "river", "waterfall"), "water"),
    **dict.fromkeys(
        ("mountain_peak", "mountain_pass", "valley", "hill_station", "viewpoint", "observation_deck", "cave",
         "forest", "nature_reserve", "national_park", "natural_attraction", "park", "garden", "picnic_site",
         "recreation_area"), "nature",
    ),
    **dict.fromkeys(
        ("fort", "castle", "heritage_site", "historic_site", "archaeological_site", "monument", "religious_site",
         "cultural_attraction", "museum", "art_gallery"), "heritage",
    ),
    **dict.fromkeys(("zoo", "aquarium", "theme_park", "water_park"), "leisure"),
    **dict.fromkeys(("market", "shopping_mall", "shopping_district"), "shopping"),
    "village": "settlement",
}  # fmt: skip
GENERIC_CATEGORIES = frozenset({"tourist_attraction", "landmark"})


def compatible(a: str, b: str) -> bool:
    if a == b or a in GENERIC_CATEGORIES or b in GENERIC_CATEGORIES:
        return True
    ga, gb = _GROUPS.get(a), _GROUPS.get(b)
    return ga is not None and ga == gb


SAME_PLACE_M = 300.0  # two rows this close with the same normalised name are one place (FINDING-3501)


def name_keys(names: Iterable[str | None]) -> frozenset[str]:
    """Normalised names for exact comparison (case, Latin accents and punctuation ignored). No fuzzy matching."""
    return frozenset(" ".join(t) for n in names if (t := _tokens(n)))


def are_aliases(a: RovaVenue, b: RovaVenue) -> bool:
    """True when two ROVA venues are the same real place and may therefore share one BestTime venue id."""
    if not compatible(a.category, b.category):
        return False
    if distance_m(a.lat, a.lon, b.lat, b.lon) > max(distance_limit_m(a), distance_limit_m(b)):
        return False
    sim = max(
        max((name_similarity(_names(a), n, _place_tokens(a))[0] for n in _names(b)), default=0.0),
        max((name_similarity(_names(b), n, _place_tokens(b))[0] for n in _names(a)), default=0.0),
    )
    return sim >= MATCH_NAME
