"""Downloads aerial photo tiles (USGS/USDA NAIP, public domain) for one of the sheets of build_photo.py.

Run: python fetch_photo.py TILE_FOLDER SHEET
"""
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import requests

from build_photo import SHEETS

SERVER = "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer/exportImage"
FOLDER, SHEET = sys.argv[1], SHEETS[sys.argv[2]]


def fetch(tile):
    column, row = tile
    path = f"{FOLDER}/{SHEET['folder']}/{column:02d}_{row:02d}.jpg"
    if os.path.exists(path):
        return 0
    west, south = SHEET["origin"][0] + column * SHEET["step"], SHEET["origin"][1] + row * SHEET["step"]
    ask = {
        "bbox": f"{west},{south},{west + SHEET['step']},{south + SHEET['step']}", "bboxSR": 26916, "imageSR": 26916,
        "size": f"{SHEET['pixels']},{SHEET['pixels']}", "format": "jpg", "compressionQuality": 92, "bandIds": "0,1,2", "f": "image",
    }
    for attempt in range(4):
        answer = requests.get(SERVER, params=ask, timeout=90)
        if answer.ok and answer.content[:2] == b"\xff\xd8":
            with open(path, "wb") as file:
                file.write(answer.content)
            return len(answer.content)
    print("missing", tile, answer.status_code, answer.content[:80])
    return 0


if __name__ == "__main__":
    os.makedirs(f"{FOLDER}/{SHEET['folder']}", exist_ok=True)
    tiles = [(i, j) for i in range(SHEET["count"]) for j in range(*SHEET.get("rows", (0, SHEET["count"])))]
    with ThreadPoolExecutor(8) as pool:
        print(len(tiles), "tiles", sum(pool.map(fetch, tiles)) // 2**20, "MB")
