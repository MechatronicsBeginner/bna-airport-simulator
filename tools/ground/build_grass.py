"""Notes where any grass grows at all, so that the game does not plant blades on concrete, roads and yards.

usage: python -I build_grass.py REPOSITORY

Reads ground.png and road_map.png and writes assets/ground/grass.png: one pixel for 8 m by 8 m, white where a blade may stand. Run it after
build_surfaces.py, build_roads.py and clean_land.py. The limits are those of world/grass/grass.gdshader.
"""
import sys

import numpy as np
from PIL import Image

REPO = sys.argv[1]
WEST, NORTH, SIDE = -3040, 2740, 6080  # metres: the square that both maps cover, one pixel a metre
CELL = 8
# west and north edge of the first cell, so that squares of up to 64 m line up with whole cells, and cells along a side
FIRST_WEST, FIRST_NORTH, CELLS = -3072, 2752, 768


def reaches(grows):
    """The maps are read between pixels, so grass begins up to one pixel earlier."""
    wide = np.pad(grows, 1, mode="edge")
    return np.logical_or.reduce([wide[1 + row:wide.shape[0] - 1 + row, 1 + column:wide.shape[1] - 1 + column] for row in (-1, 0, 1) for column in (-1, 0, 1)])


ground = np.asarray(Image.open(f"{REPO}/assets/ground/ground.png"))
road = np.asarray(Image.open(f"{REPO}/assets/roads/road_map.png"))
assert ground.shape[:2] == road.shape == (SIDE, SIDE)
grows = reaches((ground[..., 0] < 129) & (road < 126) & (ground[..., 3] > 88) & (ground[..., 3] < 167))
before = (FIRST_NORTH - NORTH, WEST - FIRST_WEST)
after = (CELLS * CELL - SIDE - before[0], CELLS * CELL - SIDE - before[1])
whole = np.pad(grows, ((before[0], after[0]), (before[1], after[1])), mode="edge")
cells = whole.reshape(CELLS, CELL, CELLS, CELL).any(axis=(1, 3))
Image.fromarray((cells * 255).astype(np.uint8)).save(f"{REPO}/assets/ground/grass.png")
print(f"grass in {cells.mean():.0%} of all squares")
