"""Finds which ground lies in shadow in the aerial photo, from the heights of the laser scan and the sun of the day.

Run: python build_shade.py GROUND_FOLDER SCAN_FOLDER
Reads hag.npy and ground05.npy (heights of the scan over the ground and of the ground, half a metre a cell, made by scan_grids.py).
Writes GROUND_FOLDER/shade.npz: for every metre of the near photo `shade` (1 in shadow) and `tall` (height over the ground, 0.25 m a step).
"""
import sys

import numpy as np

GROUND, SCAN = sys.argv[1], sys.argv[2]
WEST, NORTH, SIZE = -3040, 2740, 6080
SCAN_WEST, SCAN_NORTH = -2000, 2400
# where the sun stood, found by laying computed shadows over the photo: azimuth and elevation in degrees. The eastern strip was flown earlier
SUNS = ((176.0, 29.0, -9999.0, 1500.0), (166.0, 29.0, 1100.0, 9999.0))  # and from which east to which east it counts
REACH = 120  # metres that shadows are followed


def pooled(name, how):
    grid = np.load(f"{SCAN}/{name}.npy", mmap_mode="r")
    rows, columns = (n // 2 * 2 for n in grid.shape)
    return how(np.nan_to_num(np.asarray(grid[:rows, :columns])).reshape(rows // 2, 2, columns // 2, 2), axis=(1, 3))


height = np.maximum(pooled("hag", np.max), 0).astype(np.float32)
level = pooled("ground05", np.mean).astype(np.float32)
top = height + level
shaded = np.zeros(top.shape, bool)
east = SCAN_WEST + np.arange(top.shape[1]) + 0.5
for azimuth, elevation, first, last in SUNS:
    towards = np.sin(np.radians(azimuth)), np.cos(np.radians(azimuth))
    dark = np.zeros(top.shape, bool)
    for away in range(1, REACH):
        right, down = int(round(towards[0] * away)), int(round(-towards[1] * away))
        drop = away * np.tan(np.radians(elevation))
        # what stands `away` metres towards the sun
        here = slice(0, top.shape[0] - down), slice(max(0, -right), top.shape[1] - max(0, right))
        there = slice(down, None), slice(max(0, right), top.shape[1] + min(0, right))
        dark[here] |= top[there] - drop > level[here] + 0.5
    shaded |= dark & ((east > first) & (east < last))
shade, tall = np.zeros((SIZE, SIZE), np.uint8), np.zeros((SIZE, SIZE), np.uint8)
place = slice(NORTH - SCAN_NORTH, NORTH - SCAN_NORTH + top.shape[0]), slice(SCAN_WEST - WEST, SCAN_WEST - WEST + top.shape[1])
shade[place], tall[place] = shaded, np.clip(height * 4, 0, 255)
np.savez_compressed(f"{GROUND}/shade.npz", shade=shade, tall=tall)
print(f"{shaded.mean():.1%} of the scanned ground lies in shadow")
