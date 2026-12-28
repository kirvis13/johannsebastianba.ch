"""One-off: renders public/images/map/terrain.webp, the relief under the /map page.

Source: Copernicus DEM GLO-30 (30 m, present-day surface). Smoothed to suppress modern buildings.
The extent must match TERRAIN in src/data/passionMap.js.
Usage: pip install rasterio scipy pillow && python3 scripts/render-map-terrain.py
"""
import math
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.windows import from_bounds
from scipy.ndimage import gaussian_filter, map_coordinates

WEST, EAST, SOUTH, NORTH = 35.195, 35.290, 31.745, 31.808
METRES_PER_PIXEL = 3
URL = ("/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/"
       "Copernicus_DSM_COG_10_N31_00_E035_00_DEM/Copernicus_DSM_COG_10_N31_00_E035_00_DEM.tif")
OUT = Path(__file__).resolve().parent.parent / "public/images/map/terrain.webp"

width = round((EAST - WEST) * 111320 * math.cos(math.radians(31.775)) / METRES_PER_PIXEL)
height = round((NORTH - SOUTH) * 110900 / METRES_PER_PIXEL)

with rasterio.open(URL) as src:
    window = from_bounds(WEST - .005, SOUTH - .005, EAST + .005, NORTH + .005, src.transform)
    window = window.round_offsets().round_lengths()
    dem = src.read(1, window=window).astype(float)
    inverse = ~src.window_transform(window)

lon, lat = np.meshgrid(np.linspace(WEST, EAST, width), np.linspace(NORTH, SOUTH, height))
col, row = inverse * (lon, lat)
z = map_coordinates(gaussian_filter(dem, 0.9), [row - .5, col - .5], order=3, mode="nearest")
z = gaussian_filter(z, 25 / METRES_PER_PIXEL)

dy, dx = np.gradient(z * 1.7, METRES_PER_PIXEL)
slope, aspect = np.arctan(np.hypot(dx, dy)), np.arctan2(-dx, dy)
azimuth, altitude = math.radians(315), math.radians(42)
shade = np.sin(altitude) * np.cos(slope) + np.cos(altitude) * np.sin(slope) * np.cos(azimuth - aspect)
shade = np.clip((shade - .25) / .75, 0, 1)

t = np.clip((z - 560) / 270, 0, 1)[..., None]
colour = np.array([104, 100, 66]) * (1 - t) + np.array([206, 178, 132]) * t
rgb = colour * (.30 + .80 * shade[..., None])

# Contour lines every 10 m, constant width regardless of slope
gradient = np.hypot(*np.gradient(z)) + 1e-6
distance = np.abs((z / 10 + .5) % 1 - .5) * 10 / gradient
line = np.clip(1.1 - distance, 0, 1)[..., None] * np.clip(gradient * 25, 0, 1)[..., None]
rgb = rgb * (1 - .22 * line)

rng = np.random.default_rng(244)
rgb += rng.normal(0, 2.2, z.shape)[..., None]
OUT.parent.mkdir(parents=True, exist_ok=True)
Image.fromarray(np.clip(rgb, 0, 255).astype("uint8")).save(OUT, quality=78, method=6)
print(OUT, width, height, OUT.stat().st_size)
