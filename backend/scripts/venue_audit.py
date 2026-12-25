"""Venue coverage audit for one extract: why are objects imported, rejected or not considered at all?

    uv run --group ingest python scripts/venue_audit.py --pbf india.osm.pbf --country IN \\
        --out ../docs/backend/venues/india_audit.json

1. Spot checks: well-known destinations (list per country below) are looked up by name in the extract. For each
   match the audit prints the OSM tags that matter, the classification result under the current rule set, and
   whether the object is in the database.
2. Uncovered tag values: for named objects that no rule matches, the most frequent values of tourism-relevant
   keys, with how many also carry a wikidata/wikipedia tag (a sign that a rule may be missing).
3. Rejected-as-not-notable objects per category: which other signals they carry (heritage:*, wikimedia_commons,
   website...), to check whether the notability rules ignore real evidence.

The extract includes a border margin (neighbouring countries), so section 2/3 counts are slightly higher than
the country itself. Reads the extract once, streaming; no database writes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.discovery.venues.classify import Rejected, Venue, classify, name_key  # noqa: E402
from app.domains.discovery.venues.config import registry, rules  # noqa: E402

# OSM spellings differ from common English names; aliases are other names for the same place.
ALIASES = {
    "Amer Fort": ["Amber Fort", "Amer Palace"],
    "Kandariya Mahadeva Temple": ["Kandariya Mahadev Temple"],
    "Sanchi Stupa": ["Great Stupa"],
    "Lalbagh Botanical Garden": ["Lalbagh Botanical Gardens", "Lal Bagh"],
    "Ranthambore National Park": ["Ranthambhore National Park"],
    "Kedarnath Temple": ["Kedarnath Mandir"],
}
SPOT = {
    "IN": [
        "Taj Mahal",
        "Red Fort",
        "Qutub Minar",
        "India Gate",
        "Humayun's Tomb",
        "Lotus Temple",
        "Swaminarayan Akshardham",
        "Gateway of India",
        "Hawa Mahal",
        "Amer Fort",
        "City Palace",
        "Mehrangarh",
        "Jaisalmer Fort",
        "Harmandir Sahib",
        "Meenakshi Amman Temple",
        "Brihadeeswara Temple",
        "Konark Sun Temple",
        "Jagannath Temple",
        "Kashi Vishwanath Temple",
        "Victoria Memorial",
        "Howrah Bridge",
        "Charminar",
        "Golconda Fort",
        "Mysore Palace",
        "Virupaksha Temple",
        "Ajanta Caves",
        "Ellora Caves",
        "Elephanta Caves",
        "Kandariya Mahadeva Temple",
        "Sanchi Stupa",
        "Mahabodhi Temple",
        "Marine Drive",
        "Juhu Beach",
        "Marina Beach",
        "Kovalam Beach",
        "Radhanagar Beach",
        "Varkala Beach",
        "Dal Lake",
        "Pangong Tso",
        "Naini Lake",
        "Rock Garden",
        "Lalbagh Botanical Garden",
        "Cubbon Park",
        "Jim Corbett National Park",
        "Kaziranga National Park",
        "Ranthambore National Park",
        "Gir National Park",
        "Statue of Unity",
        "Ramanathaswamy Temple",
        "Venkateswara Temple",
        "Somnath Temple",
        "Vaishno Devi",
        "Kedarnath Temple",
        "Badrinath Temple",
        "Jantar Mantar",
        "Fatehpur Sikri",
        "Agra Fort",
        "Chittorgarh Fort",
        "Gwalior Fort",
        "Shore Temple",
        "Sun Temple Modhera",
        "Rani ki Vav",
        "Nahargarh Fort",
        "Bara Imambara",
        "Lingaraj Temple",
        "Chilika Lake",
        "Loktak Lake",
        "Hussain Sagar",
        "Bekal Fort",
        "Athirappilly Falls",
        "Jog Falls",
        "Nohkalikai Falls",
        "Rohtang Pass",
        "Tsomgo Lake",
        "Living Root Bridge",
    ],
    "MY": ["Petronas Twin Towers", "Batu Caves", "Menara Kuala Lumpur", "Taman Negara", "Kinabalu"],
}
KEYS = [
    "tourism",
    "historic",
    "leisure",
    "natural",
    "heritage",
    "man_made",
    "waterway",
    "boundary",
    "amenity",
    "landuse",
    "place",
]
AMENITY_INTEREST = {
    "place_of_worship",
    "marketplace",
    "arts_centre",
    "planetarium",
    "monastery",
    "fountain",
    "clock",
    "theatre",
    "library",
    "townhall",
}
TYPES = {"n": "node", "w": "way", "r": "relation"}
SIGNALS = [
    "wikidata",
    "wikipedia",
    "heritage",
    "heritage:operator",
    "ref:ASI",
    "wikimedia_commons",
    "website",
    "image",
    "start_date",
    "tourism",
    "historic",
    "name:en",
    "description",
    "building",
]


def tokens(s: str) -> set[str]:
    return set((name_key(s, frozenset()) or "").split())


def main() -> None:
    import osmium
    from osmium import filter as F

    ap = argparse.ArgumentParser()
    ap.add_argument("--pbf", required=True)
    ap.add_argument("--country", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rs = rules()
    langs = registry().countries[a.country].languages
    spots = {q: [tokens(x) for x in [q, *ALIASES.get(q, [])]] for q in SPOT.get(a.country, [])}
    found: dict[str, list[dict]] = defaultdict(list)
    uncovered: dict[str, Counter] = defaultdict(Counter)
    uncovered_wd: dict[str, Counter] = defaultdict(Counter)
    nn_signals: dict[str, Counter] = defaultdict(Counter)
    nn_total: Counter = Counter()
    outcome: Counter = Counter()
    fp = osmium.FileProcessor(a.pbf).with_filter(F.KeyFilter(*KEYS, "name", "name:en"))
    for o in fp:
        t = o.tags
        name = t.get("name") or t.get("name:en")
        res = classify(t, rs, langs)
        kind = "venue" if isinstance(res, Venue) else (f"rejected:{res.reason}" if res else "not_a_candidate")
        if res is not None:
            outcome[kind] += 1
        if name and spots:
            names = [t.get(k) for k in ("name", "name:en", "alt_name", "official_name", "int_name") if t.get(k)]
            for q, qts in spots.items():
                if any(qt <= tokens(n) and len(tokens(n)) <= len(qt) + 3 for n in names for qt in qts):
                    found[q].append(
                        {
                            "ref": f"{TYPES[o.type_str()]}/{o.id}",
                            "name": t.get("name"),
                            "name_en": t.get("name:en"),
                            "tags": {
                                k: t.get(k)
                                for k in KEYS
                                + ["wikidata", "heritage:operator", "building", "water", "religion", "memorial"]
                                if t.get(k)
                            },
                            "classification": kind if not isinstance(res, Venue) else f"venue:{res.category}",
                        }
                    )
        if not name:
            continue
        if res is None:
            for k in KEYS:
                v = t.get(k)
                if (
                    v is None
                    or (k == "amenity" and v not in AMENITY_INTEREST)
                    or k in ("landuse", "place")
                    and not (t.get("wikidata") or t.get("tourism"))
                ):
                    continue
                uncovered[k][v] += 1
                if t.get("wikidata") or t.get("wikipedia"):
                    uncovered_wd[k][v] += 1
        elif isinstance(res, Rejected) and res.reason == "not_notable":
            nn_total[res.category] += 1
            for s_ in SIGNALS:
                if t.get(s_) is not None:
                    nn_signals[res.category][s_] += 1
            for k in t:
                if k.k.startswith(("heritage:", "ref:")):
                    nn_signals[res.category][k.k] += 1

    async def in_db() -> dict[str, bool]:
        refs = sorted({m["ref"] for ms in found.values() for m in ms})
        out: dict[str, bool] = {}
        async with get_sessionmaker()() as s:
            for r in refs:
                ot, oid = r.split("/")
                out[r] = bool(
                    await s.scalar(
                        text(
                            "SELECT 1 FROM destination_osm_refs x JOIN destinations d ON d.id = x.destination_id "
                            "WHERE x.osm_type = :t AND x.osm_id = :i AND d.status = 'active'"
                        ),
                        {"t": ot, "i": int(oid)},
                    )
                )
        await dispose_engine()
        return out

    db = asyncio.run(in_db())
    spot_rows = []
    for q in spots:
        ms = found.get(q, [])
        for m in ms:
            m["in_database"] = db.get(m["ref"], False)
        spot_rows.append(
            {"query": q, "osm_matches": len(ms), "imported": any(m["in_database"] for m in ms), "matches": ms[:6]}
        )
    report = {
        "country": a.country,
        "pbf": a.pbf,
        "classification_outcomes": dict(outcome.most_common()),
        "spot_checks": spot_rows,
        "spot_summary": {
            "total": len(spot_rows),
            "imported": sum(r["imported"] for r in spot_rows),
            "not_in_osm_by_name": sum(r["osm_matches"] == 0 for r in spot_rows),
        },
        "uncovered_named_values": {
            k: [
                {"value": v, "count": n, "with_wikidata_or_wikipedia": uncovered_wd[k][v]} for v, n in c.most_common(40)
            ]
            for k, c in uncovered.items()
        },
        "not_notable_signals": {c: {"total": nn_total[c], **dict(nn_signals[c].most_common(25))} for c in nn_total},
    }
    Path(a.out).write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps(report["spot_summary"]))


if __name__ == "__main__":
    main()
