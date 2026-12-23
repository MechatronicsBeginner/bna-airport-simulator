"""Draws the roof heights that the cameras stay out of.

Run: python build_roofs.py REPOSITORY, then let Godot import. Writes assets/buildings/roofs.png:
2 m a pixel over the square from east -3040, north 2740, 6080 m wide; grey is the height above the ground in steps of 0.5 m.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from shapely.geometry import Polygon

WEST, NORTH, PIXEL, COUNT, STEP = -3040.0, 2740.0, 2.0, 3040, 0.5
# the room the cameras keep, and half a pixel's diagonal, so that no spot within that room is missed
GROW = 1.5 + PIXEL * math.sqrt(0.5)
# the model builder adds lift houses, ridges, waves and roof machines above the mapped height, in metres
ABOVE = 2.0
# b4391 is the control tower, whose lift house stands higher
EXTRA = {"b4391": 4.0}

repository = Path(sys.argv[1])
items = json.loads((repository / "data/airport/buildings.json").read_text())["items"]
grid = np.zeros((COUNT, COUNT), np.uint8)
for item in items:
    corners = np.array(item["points"]).reshape(-1, 2)
    shape = shapely.make_valid(Polygon(corners)).buffer(GROW, join_style="mitre", mitre_limit=2.0)
    west, south, east, north = shape.bounds
    first_column, last_column = max(int((west - WEST) / PIXEL), 0), min(int((east - WEST) / PIXEL) + 1, COUNT)
    first_row, last_row = max(int((NORTH - north) / PIXEL), 0), min(int((NORTH - south) / PIXEL) + 1, COUNT)
    if first_column >= last_column or first_row >= last_row:
        continue
    eastings = WEST + (np.arange(first_column, last_column) + 0.5) * PIXEL
    northings = NORTH - (np.arange(first_row, last_row) + 0.5) * PIXEL
    inside = shapely.contains_xy(shape, *np.meshgrid(eastings, northings))
    value = min(math.ceil((float(item["height"]) + EXTRA.get(item["id"], ABOVE)) / STEP), 255)
    part = grid[first_row:last_row, first_column:last_column]
    part[inside] = np.maximum(part[inside], value)
Image.fromarray(grid, "L").save(repository / "assets/buildings/roofs.png", optimize=True)
print(f"{len(items)} buildings, {np.count_nonzero(grid)} pixels under a roof, highest {grid.max() * STEP} m")
