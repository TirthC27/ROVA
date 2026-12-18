// Offline render verification for a ROVA map package.
// Serves ONLY the package files (PMTiles, style, glyphs, sprites, maplibre bundle) from a local server, blocks
// every other network request, renders in headless Chromium with MapLibre GL JS and writes PNG screenshots.
//   node scripts/render_offline_map.mjs <package_dir> <out_dir> <node_modules_dir>
// package_dir must contain: basemap.pmtiles, style-light.json, glyphs/ (unzipped), sprites/ (unzipped),
// optionally terrain.pmtiles.
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

const [pkgDir, outDir, nm] = process.argv.slice(2);
const require = createRequire(path.join(nm, "noop.js"));
const { chromium } = require("playwright");
fs.mkdirSync(outDir, { recursive: true });

const mlDist = path.join(nm, "maplibre-gl/dist");
const files = { "/pmtiles.js": path.join(nm, "pmtiles/dist/pmtiles.js") };
for (const f of fs.readdirSync(mlDist)) files[`/ml/${f}`] = path.join(mlDist, f);
const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url.split("?")[0]);
  const p = files[url] ?? path.join(pkgDir, url);
  if (!p.startsWith(pkgDir) && !Object.values(files).includes(p)) return res.writeHead(403).end();
  if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) return res.writeHead(404).end();
  const size = fs.statSync(p).size;
  const range = req.headers.range?.match(/bytes=(\d+)-(\d*)/);
  if (range) {
    const start = +range[1], end = range[2] ? +range[2] : size - 1;
    res.writeHead(206, { "Content-Range": `bytes ${start}-${end}/${size}`, "Content-Length": end - start + 1,
                         "Accept-Ranges": "bytes" });
    return fs.createReadStream(p, { start, end }).pipe(res);
  }
  const type = p.endsWith(".mjs") || p.endsWith(".js") ? "text/javascript" : p.endsWith(".json") ? "application/json"
    : p.endsWith(".css") ? "text/css" : p.endsWith(".html") ? "text/html" : p.endsWith(".png") ? "image/png"
    : "application/octet-stream";
  res.writeHead(200, { "Content-Length": size, "Content-Type": type }).end(fs.readFileSync(p));
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;
const style = JSON.parse(fs.readFileSync(path.join(pkgDir, "style-light.json"), "utf8"));
style.sources.protomaps.url = `pmtiles://${base}/basemap.pmtiles`;
style.glyphs = `${base}/glyphs/{fontstack}/{range}.pbf`;
style.sprite = `${base}/sprites/light`;
const hasTerrain = fs.existsSync(path.join(pkgDir, "terrain.pmtiles"));
if (hasTerrain) {
  style.sources.terrain = { type: "raster-dem", url: `pmtiles://${base}/terrain.pmtiles`, encoding: "terrarium",
                            tileSize: 512 };
  style.layers.splice(1, 0, { id: "hillshade", type: "hillshade", source: "terrain" });
}
fs.writeFileSync(path.join(pkgDir, "_render_style.json"), JSON.stringify(style));
fs.writeFileSync(path.join(pkgDir, "_render.html"), `<!doctype html><html><head>
<link rel="stylesheet" href="/ml/maplibre-gl.css"><script src="/pmtiles.js"></script>
<style>html,body,#m{margin:0;width:1024px;height:768px}</style></head><body><div id="m"></div>
<script type="module">
import * as ml from "/ml/maplibre-gl.mjs"; const maplibregl = ml.default ?? ml; window.maplibregl = maplibregl;
const protocol = new pmtiles.Protocol(); maplibregl.addProtocol("pmtiles", protocol.tile);
window.errors = []; window.renderView = (v) => new Promise((res) => {
  if (!window.map) { window.map = new maplibregl.Map({container: "m", style: "/_render_style.json", ...v,
      attributionControl: {compact: false}, canvasContextAttributes: {preserveDrawingBuffer: true}});
    map.on("error", (e) => errors.push(String(e.error && e.error.message || e))); }
  else { map.jumpTo(v); }
  if (v.terrain) map.once("load", () => map.setTerrain({source: "terrain", exaggeration: 1.5}));
  map.once("idle", () => res({ loaded: map.loaded(), tiles: map.areTilesLoaded() }));
});
</script></body></html>`);

const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader"] });
const page = await browser.newPage({ viewport: { width: 1024, height: 768 } });
const external = [];
await page.route("**/*", (route) => {
  const u = route.request().url();
  if (u.startsWith(base)) return route.continue();
  external.push(u);
  return route.abort();
});
await page.goto(`${base}/_render.html`);
await page.waitForFunction(() => typeof window.renderView === "function", null, { timeout: 30000 });
const views = [
  { name: "goa-z9", center: [74.05, 15.35], zoom: 8.6 },
  { name: "panaji-z14", center: [73.8278, 15.4989], zoom: 14 },
  { name: "palolem-z15", center: [74.0232, 15.01], zoom: 15 },
];
if (hasTerrain) views.push({ name: "western-ghats-3d", center: [74.25, 15.32], zoom: 11.5, pitch: 70, bearing: 60,
                             terrain: true });
const results = [];
for (const v of views) {
  const st = await page.evaluate((view) => window.renderView(view), v);
  await page.waitForTimeout(500);
  const file = path.join(outDir, `${v.name}.png`);
  await page.screenshot({ path: file });
  const stats = await page.evaluate(() => {
    const feats = map.queryRenderedFeatures();
    const layers = {}; for (const f of feats) layers[f.sourceLayer || f.layer.id] = (layers[f.sourceLayer || f.layer.id] || 0) + 1;
    return { features: feats.length, layers };
  });
  results.push({ view: v.name, ...st, ...stats, png: file, bytes: fs.statSync(file).size });
}
const errors = await page.evaluate(() => window.errors);
console.log(JSON.stringify({ external_requests_blocked: external, errors, results }, null, 1));
await browser.close();
server.close();
