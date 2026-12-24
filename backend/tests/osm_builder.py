"""TEST-ONLY synthetic OpenStreetMap XML builder for pipeline tests. Every name starts with 'TEST'; the data is
written to temporary files and loaded only into the test database."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import quoteattr


@dataclass
class Osm:
    nodes: dict[int, tuple[float, float, dict[str, str], int]] = field(default_factory=dict)
    ways: dict[int, tuple[list[int], dict[str, str], int]] = field(default_factory=dict)
    relations: dict[int, tuple[list[tuple[str, int, str]], dict[str, str], int]] = field(default_factory=dict)
    _next_node: int = 900_000

    def node(self, nid: int, lon: float, lat: float, version: int = 1, **tags: str) -> int:
        self.nodes[nid] = (lon, lat, _t(tags), version)
        return nid

    def ring(self, wid: int, coords: list[tuple[float, float]], version: int = 1, **tags: str) -> int:
        """Closed way through new untagged nodes."""
        ids = []
        for lon, lat in coords:
            self._next_node += 1
            self.nodes[self._next_node] = (lon, lat, {}, 1)
            ids.append(self._next_node)
        self.ways[wid] = ([*ids, ids[0]], _t(tags), version)
        return wid

    def box(self, wid: int, lon: float, lat: float, d: float, version: int = 1, **tags: str) -> int:
        return self.ring(
            wid, [(lon - d, lat - d), (lon + d, lat - d), (lon + d, lat + d), (lon - d, lat + d)], version, **tags
        )

    def relation(self, rid: int, members: list[tuple[str, int, str]], version: int = 1, **tags: str) -> int:
        self.relations[rid] = (members, _t(tags), version)
        return rid

    def write(self, path: Path) -> Path:
        out = ["<?xml version='1.0' encoding='UTF-8'?>", '<osm version="0.6" generator="ROVA TEST">']
        ts = 'timestamp="2026-12-01T00:00:00Z"'
        for nid in sorted(self.nodes):
            lon, lat, tags, v = self.nodes[nid]
            out.append(f'<node id="{nid}" lat="{lat}" lon="{lon}" version="{v}" {ts}>{_tags(tags)}</node>')
        for wid in sorted(self.ways):
            refs, tags, v = self.ways[wid]
            nds = "".join(f'<nd ref="{r}"/>' for r in refs)
            out.append(f'<way id="{wid}" version="{v}" {ts}>{nds}{_tags(tags)}</way>')
        for rid in sorted(self.relations):
            members, tags, v = self.relations[rid]
            ms = "".join(f'<member type="{t}" ref="{r}" role="{ro}"/>' for t, r, ro in members)
            out.append(f'<relation id="{rid}" version="{v}" {ts}>{ms}{_tags(tags)}</relation>')
        out.append("</osm>")
        path.write_text("\n".join(out), encoding="utf-8")
        return path


def _t(tags: dict[str, str]) -> dict[str, str]:
    return {k.replace("__", ":"): v for k, v in tags.items()}


def _tags(tags: dict[str, str]) -> str:
    return "".join(f"<tag k={quoteattr(k)} v={quoteattr(v)}/>" for k, v in tags.items())


def base_world() -> Osm:
    """A synthetic country (ISO IN), one state and one town, far from any real venue data."""
    o = Osm()
    o.ring(9000, [(70.0, 10.0), (71.0, 10.0), (71.0, 11.0), (70.0, 11.0)])
    o.relation(
        1000,
        [("way", 9000, "outer")],
        type="boundary",
        boundary="administrative",
        admin_level="2",
        name="TEST Country",
        **{"ISO3166-1": "IN"},
    )
    o.ring(9001, [(70.0, 10.0), (70.6, 10.0), (70.6, 10.6), (70.0, 10.6)])
    o.relation(
        1001,
        [("way", 9001, "outer")],
        type="boundary",
        boundary="administrative",
        admin_level="4",
        name="TEST State",
        **{"ISO3166-2": "IN-TS"},
    )
    o.ring(9002, [(70.1, 10.1), (70.2, 10.1), (70.2, 10.2), (70.1, 10.2)])
    o.relation(
        1002, [("way", 9002, "outer")], type="boundary", boundary="administrative", admin_level="8", name="TEST Town"
    )
    return o
