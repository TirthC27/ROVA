"""Convert a Terrarium DEM tile into a clipped vector hillshade and real elevation contours.

py build_relief.py elevation.png zoom tile_x tile_y relief.geojson
Requires numpy, contourpy and Pillow. Supply required source attribution in the region manifest.
"""
import json
import math
import sys

import contourpy
import numpy as np
from PIL import Image

path, z, x, y, output = sys.argv[1:6]
n = 2 ** int(z)
tile_x, tile_y = int(x), int(y)
# Optional rectangular mosaic. Each sample is a measured elevation, not a display pixel.
columns, rows = (map(int, sys.argv[6:8]) if len(sys.argv) >= 8 else (1, 1))
rgb = np.vstack([np.hstack([
    np.array(Image.open(path.format(x=tile_x+i, y=tile_y+j)), dtype=float)
    for i in range(columns)]) for j in range(rows)])
tile_size = rgb.shape[1] // columns
height = rgb[:, :, 0] * 256 + rgb[:, :, 1] + rgb[:, :, 2] / 256 - 32768
lon = ((tile_x + (np.arange(height.shape[1]) + .5)/tile_size) / n) * 360 - 180
lat = np.degrees(np.arctan(np.sinh(math.pi*(1-2*(tile_y+(np.arange(height.shape[0])+.5)/tile_size)/n))))
if len(sys.argv) == 12:
    west, south, east, north = map(float, sys.argv[8:])
    keep_x = (lon >= west) & (lon <= east)
    keep_y = (lat >= south) & (lat <= north)
    height, lon, lat = height[np.ix_(keep_y, keep_x)], lon[keep_x], lat[keep_y]
dy, dx = np.gradient(height, lat*111320, lon*111320*math.cos(math.radians(lat.mean())))
shade = (1 + dx - dy) / np.sqrt(3 * (1 + dx*dx + dy*dy))
features = []


def feature(geometry, coords, **properties):
    features.append(dict(type="Feature", properties=properties, geometry=dict(type=geometry, coordinates=coords)))


relief = contourpy.contour_generator(lon, lat, shade, fill_type="OuterOffset")
for value, (lo, hi) in enumerate([(-2, .05), (.05, .24), (.24, .4), (.4, .51), (.72, .83), (.83, 2)]):
    polygons, offsets = relief.filled(lo, hi)
    for points, rings in zip(polygons, offsets):
        coords = [points[a:b].round(6).tolist() for a, b in zip(rings, rings[1:])]
        feature("Polygon", coords, shade=[.33, .24, .15, .07, -.14, -.27][value])
lines = contourpy.contour_generator(lon, lat, height)
for elevation in range(math.ceil(height.min()/40)*40, int(height.max()), 40):
    if elevation <= 0:
        continue
    for line in lines.lines(elevation):
        if len(line) > 6:
            feature("LineString", line.round(6).tolist(), elevation=elevation, major=elevation % 200 == 0)
with open(output, "w") as f:
    json.dump(dict(type="FeatureCollection", features=features), f, separators=(",", ":"))
print(len(features), "terrain features")
