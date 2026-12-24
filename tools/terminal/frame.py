"""The terminal's own axes and the heights of its levels. Everything here is measured, see docs/bna-measurements.md.

`u` runs 17 degrees north of east along the wave roof, `v` runs across it to the north.
"""
import functools
import json
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon

ORIGIN = np.array([768.0, 727.0])
TURN = np.radians(17.0)
ALONG = np.array([np.cos(TURN), np.sin(TURN)])
ACROSS = np.array([-np.sin(TURN), np.cos(TURN)])

GROUND, ARRIVALS, DEPARTURES = -16.4, -12.5, -7.8
PLAZA = 1.2
RAMP = -12.7

WHITE, PALE, LIGHT_GREY = (0.90, 0.90, 0.89), (0.80, 0.80, 0.79), (0.72, 0.73, 0.73)
GREY, DARK_GREY, BLACK = (0.52, 0.53, 0.54), (0.27, 0.28, 0.29), (0.07, 0.07, 0.075)
ROOF_METAL = (0.78, 0.79, 0.81)
ROOF_WHITE, ROOF_BLACK = (0.83, 0.82, 0.79), (0.21, 0.22, 0.22)
WOOD = (0.66, 0.55, 0.44)
STEEL = (0.62, 0.61, 0.60)
STRUT = (0.70, 0.69, 0.67)
CONCRETE = (0.66, 0.64, 0.60)
ASPHALT = (0.33, 0.33, 0.33)
TERRACOTTA = (0.62, 0.43, 0.32)
TEAL = (0.10, 0.29, 0.33)
GREEN_GLASS = (0.62, 0.86, 0.78)
CLEAR_GLASS = (0.85, 0.92, 0.95)
YELLOW = (0.90, 0.68, 0.10)
LAMP = (1.0, 0.94, 0.82)
LEAVES, LAWN = (0.33, 0.38, 0.20), (0.46, 0.52, 0.26)


def place(u, v):
    """East and north of a spot in the terminal's axes."""
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    return ORIGIN + u[..., None] * ALONG + v[..., None] * ACROSS


def spot(u, v, height):
    return np.concatenate([place(u, v), np.broadcast_to(np.asarray(height, float), np.shape(u) or ())[..., None]], -1)


def own(east, north):
    """The way back: u and v of a place."""
    d = np.stack([np.asarray(east, float), np.asarray(north, float)], -1) - ORIGIN
    return d @ ALONG, d @ ACROSS


def patch(u0, v0, u1, v1):
    """A rectangle along the terminal's axes."""
    return Polygon(place(np.array([u0, u1, u1, u0]), np.array([v0, v0, v1, v1])))


def outline(points):
    """An outline given as text: east,north east,north ..."""
    return Polygon([tuple(map(float, p.split(","))) for p in points.split()])


@functools.cache
def _heights():
    folder = Path(__file__).resolve().parents[2] / "assets/ground"
    near = json.load(open(folder / "height_near.json"))
    return near, np.fromfile(folder / "height_near.r16", "<u2").reshape(near["count"], -1) * near["scale"] + near["offset"]


def terrain(points):
    """Height of the bare ground at places given as east and north."""
    near, heights = _heights()
    points = np.atleast_2d(np.asarray(points, float))[:, :2]
    rows, columns = (near["north"] - points[:, 1]) / near["step"], (points[:, 0] - near["west"]) / near["step"]
    r, c = np.floor(rows).astype(int), np.floor(columns).astype(int)
    a, b = rows - r, columns - c
    return ((1 - a) * ((1 - b) * heights[r, c] + b * heights[r, c + 1]) + a * ((1 - b) * heights[r + 1, c] + b * heights[r + 1, c + 1]))
