"""Build an optional ROVA street graph from a small, licensed OSM XML extract.

Usage: py build_routes.py district.osm routes.tsv
Preserve the ODbL attribution. For pedestrian and driving preview only.
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

root = ET.parse(sys.argv[1]).getroot()
bounds = root.find("bounds")
if bounds is None:
    raise ValueError("An explicit coverage rectangle is required")
s, w, n, e = [float(bounds.attrib[k]) for k in ("minlat", "minlon", "maxlat", "maxlon")]
nodes = {}
for node in root.iter("node"):
    a = node.attrib
    lat, lon = float(a["lat"]), float(a["lon"])
    tags = {t.get("k"): t.get("v") for t in node.findall("tag")}
    if s <= lat <= n and w <= lon <= e and not tags.get("barrier"):
        nodes[a["id"]] = (lat, lon)

speeds = dict(motorway=80, trunk=55, primary=40, secondary=35, tertiary=30, residential=20,
              living_street=10, unclassified=20, service=12, pedestrian=0, footway=0, steps=0)
# Exclude restricted ways from driving previews until turn-aware routing is supported.
restricted = {m.get("ref") for r in root.iter("relation")
              if any(t.get("k") == "restriction" for t in r.findall("tag"))
              for m in r.findall("member") if m.get("type") == "way" and m.get("role") == "from"}
edges = set()
for way in root.iter("way"):
    tag = {t.get("k"): t.get("v") for t in way.findall("tag")}
    road = tag.get("highway", "").removesuffix("_link")
    if road not in speeds or tag.get("area") == "yes" or tag.get("access") in ("private", "no", "customers"):
        continue
    speed = speeds[road]
    if way.get("id") in restricted or any(tag.get(k) in ("private", "no", "customers", "destination")
                                         for k in ("motorcar", "motor_vehicle", "vehicle")):
        speed = 0
    limit = tag.get("maxspeed", "")
    if limit.isdigit():
        speed = min(speed, int(limit))
    walk = road not in ("motorway", "trunk") and tag.get("foot") not in ("private", "no")
    direction = tag.get("oneway", "yes" if road == "motorway" or tag.get("junction") == "roundabout" else "no")
    refs = [nd.get("ref") for nd in way.findall("nd")]
    for a, b in zip(refs, refs[1:]):
        if a not in nodes or b not in nodes or a == b:
            continue
        for src, dst, allowed in [(a, b, direction != "-1"), (b, a, direction in ("no", "false", "0"))]:
            car = speed if allowed else 0
            if car or walk:
                edges.add((src, dst, car, int(walk)))
with Path(sys.argv[2]).open("w", encoding="utf8", newline="\n") as out:
    print("ROVA1", s, w, n, e, sep="\t", file=out)
    for key in sorted({k for edge in edges for k in edge[:2]}):
        print("N", key, *nodes[key], sep="\t", file=out)
    for edge in sorted(edges):
        print("E", *edge, sep="\t", file=out)
print(len(edges), "directed edges")
