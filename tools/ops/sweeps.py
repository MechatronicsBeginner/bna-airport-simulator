"""The ground that aircraft pass over near the gates with flights, for the tools that place things there.

tools/ops/save_sweeps.gd writes down every place where the nose wheel of an aircraft can be. Nothing may stand under its wings there.
"""
import json
import math

import numpy as np
import shapely
from PIL import Image, ImageDraw
from shapely.geometry import Polygon

# a 737-800 from above, as points behind its nose and to its right, and the height that is free under each part
OUTLINE = [([(0, -1.9), (0, 1.9), (39.5, 1.9), (39.5, -1.9)], 1.3)]
for side_ in (-1, 1):
    OUTLINE.append(([(15.0, side_ * 1.9), (23.6, side_ * 17.9), (25.4, side_ * 17.9), (22.2, side_ * 6), (22.0, side_ * 1.9)], 2.3))
    OUTLINE.append(([(14.4, side_ * 4.0), (14.4, side_ * 6.3), (21.6, side_ * 6.3), (21.6, side_ * 4.0)], 0.4))
    OUTLINE.append(([(33, side_ * 1.0), (37.5, side_ * 7.2), (39.5, side_ * 7.2), (38, side_ * 1.0)], 3.8))
# the nose wheel lies so far behind the nose; so much room around an aircraft on its way
NOSE_WHEEL, ROOM = 4.2, 0.5


class Sweeps:
    """The ground under the wings and tails of moving aircraft. Every gate has a bit of its own, and the lanes that all use have one."""
    CELL = 0.25

    def __init__(self, repository, area=(350.0, 0.0, 1250.0, 1350.0)):
        """`area`: from west and south to east and north."""
        self.west, south, east, self.north = area
        size = int((east - self.west) / self.CELL), int((self.north - south) / self.CELL)
        self.seen, self.bits = np.zeros(size[::-1], np.uint32), {}
        parts = [np.array(Polygon(points).buffer(ROOM, join_style="mitre").exterior.coords) for points, _ in OUTLINE]
        for number, (gate, flat) in enumerate(json.load(open(f"{repository}/data/airport/taxi_sweeps.json"))["gates"].items()):
            self.bits[gate] = np.uint32(1 << number)
            canvas = Image.new("1", size)
            pen = ImageDraw.Draw(canvas)
            for east, north, heading in np.reshape(flat, (-1, 3)):
                turn = math.radians(heading)
                ahead = np.array([math.sin(turn), math.cos(turn)])
                right = np.array([ahead[1], -ahead[0]])
                for part in parts:
                    spots = np.array([east, north]) + ahead * (NOSE_WHEEL - part[:, :1]) + right * part[:, 1:]
                    pen.polygon(list(zip((spots[:, 0] - self.west) / self.CELL, (self.north - spots[:, 1]) / self.CELL)), fill=1)
            self.seen[np.asarray(canvas)] |= self.bits[gate]

    def hits(self, shape, but=None):
        """Whether an aircraft passes over a shape; `but` is a gate whose own aircraft does not count."""
        e0, n0, e1, n1 = shape.bounds
        c0, c1 = (max(int(math.floor((e - self.west) / self.CELL)), 0) for e in (e0, e1))
        r0, r1 = (max(int(math.floor((self.north - n) / self.CELL)), 0) for n in (n1, n0))
        part = self.seen[r0:r1 + 1, c0:c1 + 1]
        if part.size == 0 or not part.any():
            return False
        rows, columns = np.nonzero(part & ~self.bits.get(but, np.uint32(0)))
        return bool(shapely.contains_xy(shape, self.west + (columns + c0 + 0.5) * self.CELL, self.north - (rows + r0 + 0.5) * self.CELL).any())
