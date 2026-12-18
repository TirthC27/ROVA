"""End-to-end offline map check through the public API (what the Android app does):

1. demo sign-in (or --token for live), 2. GET /maps/regions?q=<region>, 3. GET manifest (+ terrain if Plus),
4. download every asset with 1 MiB HTTP Range chunks (resumable), 5. verify size + SHA-256,
6. unpack glyphs/sprites, 7. render offline with scripts/render_offline_map.mjs (no network).

    uv run python scripts/verify_offline_download.py --region "South Goa" --account plus --out /tmp/pkg \
        --node-modules /path/to/node_modules
Runs the API in-process (ASGI) against ROVA_DATABASE_URL, or against --base-url for a running server.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
CHUNK = 1 << 20


async def download(c: httpx.AsyncClient, url: str, dest: Path, size: int) -> int:
    requests = 0
    with dest.open("wb") as f:
        pos = 0
        while pos < size:
            r = await c.get(url, headers={"Range": f"bytes={pos}-{min(pos + CHUNK, size) - 1}"})
            if r.status_code not in (200, 206):
                raise RuntimeError(f"download failed {r.status_code}: {r.text[:200]}")
            f.write(r.content)
            pos += len(r.content)
            requests += 1
    return requests


async def run(a: argparse.Namespace) -> dict:
    if a.base_url:
        client = httpx.AsyncClient(base_url=a.base_url, timeout=120)
    else:
        from app.main import app

        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", timeout=120)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    report: dict = {"region": a.region, "assets": []}
    async with client as c:
        if a.token:
            h = {"Authorization": f"Bearer {a.token}"}
        else:
            r = await c.post("/api/v1/auth/demo", json={"account": a.account})
            r.raise_for_status()
            h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        c.headers.update(h)
        regions = (await c.get("/api/v1/maps/regions", params={"q": a.region})).json()["items"]
        region = next(x for x in regions if x["name"].lower() == a.region.lower())
        manifests = [(await c.get(f"/api/v1/maps/regions/{region['id']}/manifest")).json()]
        t = await c.get("/api/v1/maps/terrain/manifest", params={"region_id": region["id"]})
        if t.status_code == 200 and t.json()["manifest"]:
            manifests.append(t.json()["manifest"])
        report["terrain_status"] = t.status_code
        for m in manifests:
            for asset in m["assets"]:
                name = {
                    "tiles": "basemap.pmtiles" if m["kind"] == "basemap_2d" else "terrain.pmtiles",
                    "glyphs": "glyphs.zip",
                    "sprite": "sprites.zip",
                }.get(asset["role"], f"style-{asset['details'].get('flavor', 'light')}.json")
                url = asset["url"].removeprefix("http://test")
                dest = out / name
                n = await download(c, url, dest, asset["size_bytes"])
                digest = hashlib.sha256(dest.read_bytes()).hexdigest()
                report["assets"].append(
                    {
                        "file": name,
                        "bytes": dest.stat().st_size,
                        "range_requests": n,
                        "sha256_ok": digest == asset["sha256"],
                    }
                )
    for z, d in (("glyphs.zip", "glyphs"), ("sprites.zip", "sprites")):
        with zipfile.ZipFile(out / z) as zf:
            zf.extractall(out / d)
    if a.node_modules:
        r = subprocess.run(
            [
                "node",
                str(Path(__file__).with_name("render_offline_map.mjs")),
                str(out.resolve()),  # noqa: S603,S607
                str((out / "render").resolve()),
                a.node_modules,
            ],
            capture_output=True,
            text=True,
            timeout=600,
        )
        txt = r.stdout
        report["render"] = json.loads(txt[txt.index("{") :]) if "{" in txt else {"error": r.stderr[-500:]}
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="South Goa")
    ap.add_argument("--account", default="plus")
    ap.add_argument("--token")
    ap.add_argument("--base-url")
    ap.add_argument("--out", required=True)
    ap.add_argument("--node-modules")
    print(json.dumps(asyncio.run(run(ap.parse_args())), indent=1))


if __name__ == "__main__":
    main()
