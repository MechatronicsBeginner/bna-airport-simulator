"""Ground height around BNA from USGS lidar (1 m) and the USGS 10 m map, in the simulator's flat map.

Run: python build_height.py OUT_FOLDER
Writes raw 16-bit files, rows from north to south, in steps of 0.01 m above -100 m, where 0 is the airport's 599 ft.
"""
import json
import sys

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT

OUT = sys.argv[1]
LOCAL = "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m"
FIELD = 599 * 0.3048
S3 = "/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/"
LIDAR = [S3 + f"1m/Projects/TN_DavidsonCounty_D22/TIFF/USGS_1M_16_x{x}y{y}_TN_DavidsonCounty_D22.tif" for x in (52, 53) for y in (399, 400, 401)]
WIDE = [S3 + "13/TIFF/current/n37w087/USGS_13_n37w087.tif"]
GRIDS = {"near": dict(files=LIDAR, west=-3040.0, south=-3340.0, step=2.0, count=3041), "mid": dict(files=LIDAR + WIDE, west=-6080.0, south=-6380.0, step=4.0, count=3041),
         "far": dict(files=WIDE, west=-11900.0, south=-11900.0, step=20.0, count=1191)}


def fetch(name):
    g = GRIDS[name]
    n, step = g["count"], g["step"]
    # points sit on the grid corners, so the first cell is centred on the west and north edge
    transform = from_origin(g["west"] - step / 2, g["south"] + (n - 1) * step + step / 2, step, step)
    out = np.full((n, n), np.nan, np.float32)
    for path in g["files"]:
        try:
            with rasterio.open(path) as source, WarpedVRT(source, crs=LOCAL, transform=transform, width=n, height=n, resampling=Resampling.bilinear, nodata=-9999) as view:
                part = view.read(1)
        except rasterio.errors.RasterioIOError as error:
            print("skipped", path.rsplit("/", 1)[-1], str(error)[:80])
            continue
        good = part > -500
        out[good & np.isnan(out)] = part[good & np.isnan(out)]
        print(name, path.rsplit("/", 1)[-1], f"{good.mean():.0%} of the grid", flush=True)
    out -= FIELD
    print(name, "empty", int(np.isnan(out).sum()), "lowest", round(float(np.nanmin(out)), 1), "highest", round(float(np.nanmax(out)), 1))
    if np.isnan(out).any():
        out = np.where(np.isnan(out), np.nanmedian(out), out)
    np.clip((out + 100) * 100 + 0.5, 0, 65535).astype("<u2").tofile(f"{OUT}/height_{name}.r16")
    json.dump({"west": g["west"], "north": g["south"] + (n - 1) * step, "step": step, "count": n, "scale": 0.01, "offset": -100.0}, open(f"{OUT}/height_{name}.json", "w"), indent="\t")


if __name__ == "__main__":
    for grid in sys.argv[2:] or GRIDS:
        fetch(grid)
