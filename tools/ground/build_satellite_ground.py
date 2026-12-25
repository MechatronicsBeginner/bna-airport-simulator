"""Fills the ditch beside the satellite concourse, which was a building site when the heights were measured.

Run once after build_tunnel.py, before the mesh of build_surfaces.py: python -I build_satellite_ground.py GROUND_FOLDER REPOSITORY
Writes height_drive.r16 in the ground folder and assets/ground/height_near.r16. Running it twice changes nothing more.

Peter's aerial picture of late 2023 shows a level strip of land with a fence between the raised bus lane and taxiway L. How deep the land lies there
cannot be seen, so it is laid as a shallow swale between the foot of the lane and the edge of the taxiway.
"""
import json
import sys

import numpy as np

GROUND, REPO = sys.argv[1], sys.argv[2]
# axes of the building: its western corner, along its south-west wall, out of that wall
CORNER, ALONG, OUT = np.array([479.60, 267.40]), np.array([0.72765, -0.68595]), np.array([-0.68595, -0.72765])
FROM, TO = -64.0, 92.0  # metres along the wall
NEAR, FAR, SWALE = 17.0, 44.0, 0.7  # metres out of the wall between which the land is filled, and how deep it stays in the middle
FADES = 14.0


def main():
    grid = json.load(open(f"{REPO}/assets/ground/height_near.json"))
    east = grid["west"] + np.arange(grid["count"]) * grid["step"]
    north = grid["north"] - np.arange(grid["count"]) * grid["step"]
    middle = CORNER + ALONG * (FROM + TO) / 2 + OUT * (NEAR + FAR) / 2
    reach = (TO - FROM) / 2 + FADES + 10
    r0, r1 = (int((grid["north"] - middle[1] + s * reach) / grid["step"]) for s in (-1, 1))
    c0, c1 = (int((middle[0] + s * reach - grid["west"]) / grid["step"]) for s in (-1, 1))
    ee, nn = np.meshgrid(east[c0:c1], north[r0:r1])
    s = (ee - CORNER[0]) * ALONG[0] + (nn - CORNER[1]) * ALONG[1]
    y = (ee - CORNER[0]) * OUT[0] + (nn - CORNER[1]) * OUT[1]
    share = np.clip((y - NEAR) / (FAR - NEAR), 0, 1)
    ends = np.clip(np.minimum(s - FROM, TO - s) / FADES + 1, 0, 1)
    for path in (f"{GROUND}/height_drive.r16", f"{REPO}/assets/ground/height_near.r16"):
        stored = np.fromfile(path, "<u2").reshape(grid["count"], -1)
        heights = stored * grid["scale"] + grid["offset"]

        def at(away):
            """The height at the same place along the wall, but `away` metres out of it."""
            place = CORNER + s[..., None] * ALONG + away * OUT
            row, column = (grid["north"] - place[..., 1]) / grid["step"], (place[..., 0] - grid["west"]) / grid["step"]
            r, c = np.floor(row).astype(int), np.floor(column).astype(int)
            v, u = row - r, column - c
            return (heights[r, c] * (1 - v) + heights[r + 1, c] * v) * (1 - u) + (heights[r, c + 1] * (1 - v) + heights[r + 1, c + 1] * v) * u

        land = at(NEAR) * (1 - share) + at(FAR) * share - SWALE * 4 * share * (1 - share)
        now = heights[r0:r1, c0:c1]
        inside = (y > NEAR) & (y < FAR) & (ends > 0)
        filled = np.where(inside, np.maximum(now, now + (land - now) * ends), now)
        print(path.rsplit("/", 1)[1], f"filled {(filled > now + 0.05).sum() * grid['step'] ** 2:.0f} square metres, up to {(filled - now).max():.2f} m")
        stored[r0:r1, c0:c1] = np.round((filled - grid["offset"]) / grid["scale"]).astype(np.uint16)
        stored.astype("<u2").tofile(path)


if __name__ == "__main__":
    main()
