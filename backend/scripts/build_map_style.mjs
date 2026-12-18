// Generate offline MapLibre styles for a ROVA map package from @protomaps/basemaps.
//   node scripts/build_map_style.mjs <out_dir> <flavor: light|dark> [lang=en]
// Placeholders (replaced on device by the Android app after download):
//   {ROVA_TILES}  -> pmtiles://file:///.../basemap.pmtiles
//   {ROVA_GLYPHS} -> file:///.../glyphs/{fontstack}/{range}.pbf
//   {ROVA_SPRITE} -> file:///.../sprites/<flavor>
import { writeFileSync, mkdirSync } from "node:fs";
import { layers, namedFlavor } from "@protomaps/basemaps";

const [outDir, flavor = "light", lang = "en"] = process.argv.slice(2);
mkdirSync(outDir, { recursive: true });
const style = {
  version: 8,
  name: `ROVA offline ${flavor}`,
  glyphs: "{ROVA_GLYPHS}",
  sprite: "{ROVA_SPRITE}",
  sources: {
    protomaps: {
      type: "vector",
      url: "{ROVA_TILES}",
      attribution: "© OpenStreetMap contributors · Protomaps",
    },
  },
  layers: layers("protomaps", namedFlavor(flavor), { lang }),
};
writeFileSync(`${outDir}/style-${flavor}.json`, JSON.stringify(style));
const fonts = new Set();
for (const l of style.layers) for (const f of l.layout?.["text-font"] ?? []) fonts.add(f);
console.log(JSON.stringify({ flavor, layers: style.layers.length, fonts: [...fonts] }));
