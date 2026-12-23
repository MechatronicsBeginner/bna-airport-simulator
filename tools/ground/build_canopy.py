"""Height of trees around BNA, in the simulator's flat map.

Source: High Resolution Canopy Height Maps, World Resources Institute and Meta, CC BY 4.0, from satellite pictures.
Run: python build_canopy.py OUT_FOLDER
Writes one byte a cell, metres above the ground, rows from north to south.
"""
import json
import sys

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT

OUT = sys.argv[1]
LOCAL = "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m"
TILES = [f"/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/{q}.tif" for q in ("032002100", "032002102")]
GRIDS = {"near": dict(west=-3040.0, south=-3340.0, step=1.0, count=6080), "far": dict(west=-11900.0, south=-11900.0, step=5.0, count=4760)}


def fetch(name):
    g = GRIDS[name]
    n, step = g["count"], g["step"]
    transform = from_origin(g["west"], g["south"] + n * step, step, step)
    out = np.zeros((n, n), np.uint8)
    for path in TILES:
        with rasterio.open(path) as source, WarpedVRT(source, crs=LOCAL, transform=transform, width=n, height=n, resampling=Resampling.max if step > 2 else Resampling.bilinear) as view:
            part = view.read(1)
        part = np.where((part > 60) | (part < 0), 0, part)
        out = np.maximum(out, np.round(part).astype(np.uint8))
        print(name, path[-13:], source.crs, source.res, source.dtypes, f"trees over 3 m on {(part > 3).mean():.1%}", "highest", part.max(), flush=True)
    out.tofile(f"{OUT}/canopy_{name}.r8")
    json.dump({"west": g["west"], "north": g["south"] + n * step, "step": step, "count": n}, open(f"{OUT}/canopy_{name}.json", "w"), indent="\t")


if __name__ == "__main__":
    for grid in sys.argv[2:] or GRIDS:
        fetch(grid)
