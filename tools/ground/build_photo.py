"""Joins the aerial photo tiles (USGS/USDA NAIP, public domain) into two pictures in the simulator's own flat map.

Run: python build_photo.py TILE_FOLDER OUT_FOLDER
near.jpg covers the airfield at 0.6 m a pixel, mid.jpg 12 km at 1.2 m, far.jpg 24 km at 2.9 m. North is up.
north.jpg and south.jpg show the ground under the last two miles before the runways' ends at 0.6 m. They serve to find the parked cars.
"""
import sys

import numpy as np
from PIL import Image
from pyproj import Transformer
from scipy.ndimage import map_coordinates

Image.MAX_IMAGE_PIXELS = None
LOCAL = "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m"
TO_UTM = Transformer.from_crs(LOCAL, "EPSG:26916", always_xy=True)
SHEETS = {
    "near": dict(folder="l0", origin=(525900, 3994440), step=612, pixels=1020, count=10, west=-3040.0, south=-3340.0, size=6080.0, out=10240),
    "mid": dict(folder="l2", origin=(522840, 3991400), step=2448, pixels=2040, count=6, west=-6080.0, south=-6380.0, size=12160.0, out=10240),
    "north": dict(folder="north", origin=(527140, 4000380), step=1224, pixels=2040, count=5, rows=(0, 3), west=-1800.0, south=2600.0, size=6080.0, out=10240),
    "south": dict(folder="south", origin=(525340, 3988500), step=1224, pixels=2040, count=5, rows=(2, 5), west=-3600.0, south=-9280.0, size=6080.0, out=10240),
    "far": dict(folder="l1", origin=(516959, 3985802), step=3000, pixels=1250, count=8, west=-11900.0, south=-11900.0, size=23800.0, out=8192),
}


def join(name, tiles, folder):
    s = SHEETS[name]
    n, px = s["count"], s["pixels"]
    big = np.zeros((n * px, n * px, 3), np.uint8)
    missing = 0
    for i in range(n):
        for j in range(*s.get("rows", (0, n))):
            try:
                tile = np.asarray(Image.open(f"{tiles}/{s['folder']}/{i:02d}_{j:02d}.jpg").convert("RGB"))
                big[(n - 1 - j) * px:(n - j) * px, i * px:(i + 1) * px] = tile
            except FileNotFoundError:
                missing += 1
    size, step = s["out"], s["size"] / s["out"]
    out = np.zeros((size, size, 3), np.uint8)
    for top in range(0, size, 1024):
        rows = np.arange(top, min(top + 1024, size))
        # the two maps differ by a smooth turn and stretch, so an exact answer every 64 pixels is enough
        cols = np.arange(0, size + 64, 64)
        rr = np.r_[rows[::64], rows[-1] + 1]
        east, north = np.meshgrid(s["west"] + (cols + 0.5) * step, s["south"] + s["size"] - (rr + 0.5) * step)
        ue, un = TO_UTM.transform(east, north)
        gx, gy = (ue - s["origin"][0]) / s["step"] * px - 0.5, n * px - (un - s["origin"][1]) / s["step"] * px - 0.5
        fine_r = np.interp(rows, rr, np.arange(len(rr)))
        r, c = np.meshgrid(fine_r, np.arange(size) / 64.0, indexing="ij")
        x, y = map_coordinates(gx, [r, c], order=1), map_coordinates(gy, [r, c], order=1)
        y0, y1 = max(int(y.min()) - 2, 0), min(int(y.max()) + 3, n * px)
        for k in range(3):
            out[rows[0]:rows[-1] + 1, :, k] = map_coordinates(big[y0:y1, :, k], [y - y0, x], order=1, mode="nearest")
    Image.fromarray(out).save(f"{folder}/{name}.jpg", quality=90)
    print(name, out.shape, "missing tiles", missing)


if __name__ == "__main__":
    for sheet in sys.argv[3:] or SHEETS:
        join(sheet, sys.argv[1], sys.argv[2])
