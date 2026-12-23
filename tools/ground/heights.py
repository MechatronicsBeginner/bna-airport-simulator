"""The ground around BNA for the build scripts: three height maps, each fading into the next coarser one as in the game."""
import json

import numpy as np
from scipy import ndimage as nd


class Ground:
    """`folder` holds height_near, height_mid and height_far (.json and .r16) from build_height.py."""

    def __init__(self, folder):
        self.maps = []
        for name in ("far", "mid", "near"):
            about = json.load(open(f"{folder}/height_{name}.json"))
            cells = np.fromfile(f"{folder}/height_{name}.r16", "<u2").reshape(about["count"], -1)
            self.maps.append((about, cells.astype(np.float32) * about["scale"] + about["offset"]))

    def at(self, points):
        """Metres above the airport's 599 ft for an array of east, north."""
        points = np.atleast_2d(points)
        level = np.zeros(len(points))
        for index, (about, cells) in enumerate(self.maps):
            size = about["step"] * (about["count"] - 1)
            u, v = (points[:, 0] - about["west"]) / size, (about["north"] - points[:, 1]) / size
            share = np.clip(np.min([u, 1 - u, v, 1 - v], axis=0) / 0.02, 0, 1) if index else np.ones(len(points))
            share = share * share * (3 - 2 * share)
            here = nd.map_coordinates(cells, [v * (about["count"] - 1), u * (about["count"] - 1)], order=1, mode="nearest")
            level += share * (here - level)
        return level
