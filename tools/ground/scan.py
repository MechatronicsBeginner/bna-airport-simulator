"""The laser scan of Davidson County from 2022 (USGS 3DEP, public domain): fetches it, reads its points and lays them on grids.

Run once: python scan.py SCAN_FOLDER fetch          downloads the part around the airport, about 720 MB
          python scan.py SCAN_FOLDER grids GROUND_FOLDER   writes hag.npy, ground05.npy, light05.npy, b6.npy and veg.npy, half a metre a cell
Other tools: from scan import Scan; Scan(SCAN_FOLDER).points(east from, east to, north from, north to)
"""
import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import laspy
import numpy as np
from pyproj import Transformer

SOURCE = "https://usgs-lidar-public.s3.amazonaws.com/TN_DavidsonCo_1_2022/"
AREA = (-2000.0, 2200.0, -2900.0, 2400.0)  # east from, east to, north from, north to
DEEPEST = 9  # halvings of the whole county; at that depth points lie about 0.3 m apart
CELL = 0.5
ZERO = 182.5752  # metres above sea level of the airport's reference height, 599 ft
LOCAL = "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m"
NOISE, BUILDING, VEGETATION = (7, 18), (6,), (3, 4, 5)  # classes of the scan


def load(path, tries=4):
    for k in range(tries):
        try:
            return urllib.request.urlopen(SOURCE + path, timeout=60).read()
        except OSError:
            if k == tries - 1:
                raise
            time.sleep(1.5 * (k + 1))


class Scan:
    def __init__(self, folder):
        self.folder = Path(folder) / "scan"
        self.folder.mkdir(parents=True, exist_ok=True)
        about = self.folder / "ept.json"
        if not about.exists():
            about.write_bytes(load("ept.json"))
        self.bounds = json.loads(about.read_text())["bounds"]
        self.side = self.bounds[3] - self.bounds[0]
        self.to_local = Transformer.from_crs("EPSG:3857", LOCAL, always_xy=True)
        self.boxes = None

    def box(self, key):
        """Where a block of the scan lies: west, east, south, north."""
        depth, x, y, _ = map(int, key.split("-"))
        size = self.side / 2 ** depth
        west, south = self.bounds[0] + x * size, self.bounds[1] + y * size
        e, n = self.to_local.transform([west, west, west + size, west + size], [south, south + size, south, south + size])
        return min(e), max(e), min(n), max(n)

    def touches(self, key, area):
        west, east, south, north = self.box(key)
        return west < area[1] and east > area[0] and south < area[3] and north > area[2]

    def fetch(self, area=AREA, deepest=DEEPEST):
        """Downloads every block that touches the area."""
        found, pages = [], ["0-0-0-0"]
        with ThreadPoolExecutor(16) as pool:
            while pages:
                texts = list(pool.map(lambda key: load(f"ept-hierarchy/{key}.json"), pages))
                pages = []
                for key, count in (entry for text in texts for entry in json.loads(text).items()):
                    if int(key.split("-")[0]) <= deepest and self.touches(key, area):
                        (pages if count == -1 else found).append(key)

        def one(key):
            path = self.folder / f"{key}.laz"
            if not path.exists():
                part = path.with_suffix(".part")
                part.write_bytes(load(f"ept-data/{key}.laz"))
                part.rename(path)
        with ThreadPoolExecutor(32) as pool:
            list(pool.map(one, found))
        print(len(found), "blocks in", self.folder)

    def read(self, key, area):
        """Points of one block inside the area: east, north, height over the airport, class, brightness."""
        block = laspy.read(self.folder / f"{key}.laz")
        east, north = self.to_local.transform(np.asarray(block.x), np.asarray(block.y))
        inside = (east >= area[0]) & (east < area[1]) & (north >= area[2]) & (north < area[3])
        return [np.asarray(v)[inside] for v in (east, north, np.asarray(block.z) - ZERO, block.classification, block.intensity)]

    def points(self, *area):
        if self.boxes is None:
            keys = [path.stem for path in sorted(self.folder.glob("*.laz"))]
            self.boxes = keys, np.array([self.box(key) for key in keys])
        keys, b = self.boxes
        hit = np.nonzero((b[:, 1] > area[0]) & (b[:, 0] < area[1]) & (b[:, 3] > area[2]) & (b[:, 2] < area[3]))[0]
        with ThreadPoolExecutor(4) as pool:
            parts = list(pool.map(lambda k: self.read(keys[k], area), hit))
        return [np.concatenate(v) for v in zip(*parts)]


def grids(scan, ground_folder, out, area=AREA):
    """Highest point over the ground, the ground itself, mean brightness, and how many points were called building or vegetation."""
    columns, rows = int((area[1] - area[0]) / CELL), int((area[3] - area[2]) / CELL)
    top = np.full(rows * columns, -999, np.float32)
    total, bright = np.zeros(rows * columns, np.uint16), np.zeros(rows * columns, np.float32)
    kinds = {"b6": (BUILDING, np.zeros(rows * columns, np.uint16)), "veg": (VEGETATION, np.zeros(rows * columns, np.uint16))}
    keys = [path.stem for path in sorted(scan.folder.glob("*.laz")) if scan.touches(path.stem, area)]
    with ThreadPoolExecutor(4) as pool:
        for k in range(0, len(keys), 16):
            for east, north, height, kind, light in pool.map(lambda key: scan.read(key, area), keys[k:k + 16]):
                keep = ~np.isin(kind, NOISE)
                cell = ((area[3] - north[keep]) / CELL).astype(int) * columns + ((east[keep] - area[0]) / CELL).astype(int)
                np.maximum.at(top, cell, height[keep].astype(np.float32))
                total += np.bincount(cell, minlength=len(total)).astype(np.uint16)
                bright += np.bincount(cell, light[keep], len(total)).astype(np.float32)
                for classes, count in kinds.values():
                    count += np.bincount(cell[np.isin(kind[keep], classes)], minlength=len(total)).astype(np.uint16)
    about = json.load(open(f"{ground_folder}/height_near.json"))
    survey = np.fromfile(f"{ground_folder}/height_near.r16", "<u2").reshape(about["count"], -1).astype(np.float32) * about["scale"] + about["offset"]
    ground = survey
    for axis, spots in ((0, (about["north"] - area[3] + (np.arange(rows) + 0.5) * CELL) / about["step"]), (1, (area[0] - about["west"] + (np.arange(columns) + 0.5) * CELL) / about["step"])):
        first = np.floor(spots).astype(int)
        share = (spots - first).astype(np.float32).reshape((-1, 1) if axis == 0 else (1, -1))
        ground = np.take(ground, first, axis) * (1 - share) + np.take(ground, first + 1, axis) * share
    shape = (rows, columns)
    np.save(f"{out}/ground05.npy", ground.astype(np.float32))
    np.save(f"{out}/hag.npy", np.where(top.reshape(shape) > -900, top.reshape(shape) - ground, np.nan).astype(np.float32))
    np.save(f"{out}/light05.npy", (bright / np.maximum(total, 1)).reshape(shape))
    for name, (_, count) in kinds.items():
        np.save(f"{out}/{name}.npy", count.reshape(shape))


if __name__ == "__main__":
    if sys.argv[2] == "fetch":
        Scan(sys.argv[1]).fetch()
    else:
        grids(Scan(sys.argv[1]), sys.argv[3], sys.argv[1])
