"""Sheets and blocks of concrete, road and steel, laid out in a frame that runs along a road or a wall.

A frame has CORNER, ALONG and ACROSS (east, north) and daylight(s). The kinds are the ones of world/terrain/concrete.gdshader.
"""
import json

import numpy as np
from scipy import ndimage as nd

CONCRETE, ASPHALT, WHITE, YELLOW, WORN, ROOF, LAMP, RIBBED, STEEL = (float(k) for k in range(9))


class Survey:
    """The fine height map in GROUND_FOLDER."""

    def __init__(self, folder, name="height_near"):
        self.grid = json.load(open(f"{folder}/height_near.json"))
        self.cells = np.fromfile(f"{folder}/{name}.r16", "<u2").reshape(self.grid["count"], -1) * self.grid["scale"] + self.grid["offset"]

    def at(self, points):
        g = self.grid
        return nd.map_coordinates(self.cells, [(g["north"] - points[..., 1]) / g["step"], (points[..., 0] - g["west"]) / g["step"]], order=1)


class Frame:
    """Metres along and across, from a corner. Everything lies in daylight."""

    def __init__(self, corner, along, across):
        self.CORNER, self.ALONG, self.ACROSS = np.array(corner, float), np.array(along, float), np.array(across, float)

    def place(self, s, t):
        return self.CORNER + np.multiply.outer(s, self.ALONG) + np.multiply.outer(t, self.ACROSS)

    def find(self, points):
        away = points - self.CORNER
        return away @ self.ALONG, away @ self.ACROSS

    def daylight(self, s):
        return np.ones_like(np.asarray(s, float))


def sheet(part, frame, s, t, up, looks, tint, light=None):
    """A surface from arrays of the same shape, turned so that it is seen from the side `looks` points to (along, across, up).

    Without a tint it takes the look of the airfield's pavement. RIBBED takes the metres across its ribs in place of the light.
    """
    s, t, up = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float), np.asarray(up, float))
    flat = frame.CORNER + s[..., None] * frame.ALONG + t[..., None] * frame.ACROSS
    points = np.stack([-flat[..., 1], up, -flat[..., 0]], -1)
    side = frame.ALONG * looks[0] + frame.ACROSS * looks[1]
    seen = np.array([-side[1], looks[2], -side[0]])
    turned = np.cross(points[-1, 0] - points[0, 0], points[0, -1] - points[0, 0]) @ seen < 0
    light = frame.daylight(s) if light is None else light
    if tint is None:
        part.grid("deck", points, uv=flat, flip=turned)
    else:
        part.grid("concrete", points, uv=np.stack(np.broadcast_arrays(light, tint + 0 * s), -1), flip=turned)


def level(height):
    """A flat top or bottom for `block`."""
    return lambda s, t: height + 0 * np.asarray(s, float)


def block(part, frame, s0, s1, t0, t1, low, high, tint=CONCRETE, light=None):
    """A box that follows the slope of the ground: `low` and `high` are functions of s and t."""
    s, t = np.meshgrid(np.array([s0, s1]), np.linspace(t0, t1, max(2, int(abs(t1 - t0) / 4) + 1)), indexing="ij")
    sheet(part, frame, s, t, high(s, t), (0, 0, 1), tint, light)
    sheet(part, frame, s, t, low(s, t), (0, 0, -1), tint, light)
    for k, looks in ((0, -1), (1, 1)):
        sheet(part, frame, np.stack([s[k], s[k]]), np.stack([t[k], t[k]]), np.stack([low(s[k], t[k]), high(s[k], t[k])]), (looks, 0, 0), tint, light)
    for k, looks in ((0, -1), (-1, 1)):
        sheet(part, frame, np.stack([s[:, k], s[:, k]]), np.stack([t[:, k], t[:, k]]), np.stack([low(s[:, k], t[:, k]), high(s[:, k], t[:, k])]), (0, looks, 0), tint, light)


def steps(first, last, size):
    return np.linspace(first, last, max(2, int(np.ceil((last - first) / size)) + 1))
