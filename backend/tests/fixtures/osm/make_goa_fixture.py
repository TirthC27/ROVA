"""Regenerate `goa_sample.osm.pbf` (REAL OpenStreetMap data, ODbL 1.0, © OpenStreetMap contributors).

    uv run --group ingest python tests/fixtures/osm/make_goa_fixture.py /path/to/india-latest.osm.pbf

Content: every object of the venue rule set and every association candidate inside two small boxes in North
Goa (Old Goa churches; Aguada-Candolim-Calangute coast), plus the complete Goa state and North Goa district
boundary relations (needed for country/region attribution), with all referenced ways and nodes.
"""

from __future__ import annotations

import sys
from pathlib import Path

import osmium
from osmium import filter as F

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.domains.discovery.venues.classify import association_candidate, classify  # noqa: E402
from app.domains.discovery.venues.config import rules  # noqa: E402

BOXES = [(73.905, 15.495, 73.92, 15.51), (73.76, 15.48, 73.79, 15.56)]  # min_lon, min_lat, max_lon, max_lat
ADMIN = {11251493, 1997193}  # Goa (state, admin_level 4), North Goa (district, admin_level 5)
OUT = Path(__file__).with_name("goa_sample.osm.pbf")


def main(src: str) -> None:
    rs = rules()
    # Pass 1: node locations of candidate objects (nodes directly; ways via their first node).
    node_ok: set[int] = set()
    for n in osmium.FileProcessor(src, osmium.osm.NODE):
        loc = n.location
        if loc.valid() and any(b[0] <= loc.lon <= b[2] and b[1] <= loc.lat <= b[3] for b in BOXES):
            node_ok.add(n.id)
    keep_ways: set[int] = set()
    for w in osmium.FileProcessor(src, osmium.osm.WAY):
        if w.nodes and w.nodes[0].ref in node_ok:
            keep_ways.add(w.id)
    with osmium.BackReferenceWriter(str(OUT), ref_src=src, overwrite=True, remove_tags=False) as wr:
        for o in osmium.FileProcessor(src):
            if o.is_relation():
                if o.id in ADMIN or (
                    any(m.type == "w" and m.ref in keep_ways for m in o.members)
                    and (classify(o.tags, rs) is not None or association_candidate(o.tags, rs))
                ):
                    wr.add(o)
                continue
            inside = o.id in node_ok if o.is_node() else o.id in keep_ways
            if inside and len(o.tags) and (classify(o.tags, rs) is not None or association_candidate(o.tags, rs)):
                wr.add(o)
    print(f"wrote {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    _ = F
    main(sys.argv[1])
