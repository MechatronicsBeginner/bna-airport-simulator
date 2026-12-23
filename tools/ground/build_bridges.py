"""Opens the road tunnels under BNA's taxiway bridges.

The laser survey sees a bridge deck as ground, so the road under it ran into a wall. This step keeps the decks for
the wheels, digs the road through for the picture, and builds the decks, the walls and the road inside.

Run after build_height.py and before build_surfaces.py: python build_bridges.py GROUND_FOLDER REPOSITORY
Writes:
  height_drive.r16 in GROUND_FOLDER and height_near.r16 in assets/ground: the survey with decks level to their edges
  openings.json in GROUND_FOLDER: where the road lies open beside a deck, so no pavement belongs there
  assets/ground/cuttings.json: cells of that map which are drawn lower, because a road passes under a deck
  assets/ground/bridges.glb
"""
import json
import sys

import numpy as np
from scipy import ndimage as nd

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/hangar")
import meshes  # noqa: E402

GROUND, REPO = sys.argv[1], sys.argv[2]
GRID = json.load(open(f"{GROUND}/height_near.json"))
SURVEY = np.fromfile(f"{GROUND}/height_near.r16", "<u2").reshape(GRID["count"], -1) * GRID["scale"] + GRID["offset"]

DECK = 1.1  # metres from the top of a deck to its underside
BEAM = 0.9  # beams hang this far below it
KERB = 0.9
DIG = 2.2  # the digging reaches this far behind the walls, a little more than one cell of the map
EDGE = 4.0  # the survey blurs an edge over this distance
CONCRETE, ASPHALT, WHITE, YELLOW, WORN = 0.0, 1.0, 2.0, 3.0, 4.0


class Crossing:
    """Donelson Pike and the airport's service road beside it, under taxiways J and R.

    Measured on the survey and on the aerial photo. `s` runs south along the road from the northern edge, `t` east across it.
    """
    CORNER = np.array([1107.7, -144.6])  # north-west corner of the northern deck, east and north
    ALONG = np.array([-0.2985, -0.9544])
    ACROSS = np.array([0.9544, -0.2985])
    EDGES = [0.0, 54.0, 76.4, 131.0]
    DECKS = [(0.0, 54.0), (76.4, 131.0)]
    WEST_WALL = [2.0, 4.5, 2.3, 1.4]
    EAST_WALL = [38.4, 37.0, 37.4, 35.8]
    # a wall parts the service road from the four lanes of the pike
    DIVIDER = [17.3, 10.0]
    LANES_END = [37.4, 31.5]

    def place(self, s, t):
        return self.CORNER + np.multiply.outer(s, self.ALONG) + np.multiply.outer(t, self.ACROSS)

    def find(self, points):
        away = points - self.CORNER
        return away @ self.ALONG, away @ self.ACROSS

    def west(self, s):
        return np.interp(s, self.EDGES, self.WEST_WALL)

    def east(self, s):
        return np.interp(s, self.EDGES, self.EAST_WALL)

    def divider(self, s):
        return np.interp(s, [0, self.EDGES[-1]], self.DIVIDER)

    def lanes_end(self, s):
        return np.interp(s, [0, self.EDGES[-1]], self.LANES_END)

    def __init__(self):
        # the road is measured outside both ends and in the light well, and runs straight in between
        self.stations, self.levels = [-8.0, sum(self.EDGES[1:3]) / 2, self.EDGES[-1] + 8.0], []
        for s in self.stations:
            t = np.linspace(8, 32, 13)
            self.levels.append(np.polyfit(t, survey(self.place(np.full(13, s), t)), 1))
        self.levels = np.array(self.levels)

    def road(self, s, t):
        slope, level = (np.interp(s, self.stations, self.levels[:, k]) for k in (0, 1))
        return level + slope * np.asarray(t)

    def top(self, s, t):
        """The deck, or the ground beside it. Edges repeat what lies further in."""
        s = np.asarray(s, float)
        for first, last in self.DECKS:
            s = np.where((s > first - EDGE - 1) & (s < last + EDGE + 1), np.clip(s, first + EDGE, last - EDGE), s)
        return survey(self.place(s, t))

    def daylight(self, s):
        """1 outside, near 0 deep under a deck."""
        inside = np.zeros_like(np.asarray(s, float))
        for first, last in self.DECKS:
            inside = np.maximum(inside, np.minimum(s - first, last - s))
        return 0.05 + 0.95 * np.exp(-np.maximum(inside, 0) / 6.0)


def survey(points):
    return nd.map_coordinates(SURVEY, [(GRID["north"] - points[..., 1]) / GRID["step"], (points[..., 0] - GRID["west"]) / GRID["step"]], order=1)


def sheet(part, crossing, s, t, up, looks, tint, light=None):
    """A surface from arrays of the same shape, turned so that it is seen from the side `looks` points to (along, across, up)."""
    s, t, up = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float), np.asarray(up, float))
    flat = crossing.CORNER + s[..., None] * crossing.ALONG + t[..., None] * crossing.ACROSS
    points = np.stack([-flat[..., 1], up, -flat[..., 0]], -1)
    side = crossing.ALONG * looks[0] + crossing.ACROSS * looks[1]
    seen = np.array([-side[1], looks[2], -side[0]])
    turned = np.cross(points[-1, 0] - points[0, 0], points[0, -1] - points[0, 0]) @ seen < 0
    light = crossing.daylight(s) if light is None else light
    if tint is None:
        part.grid("deck", points, uv=flat, flip=turned)
    else:
        part.grid("concrete", points, uv=np.stack(np.broadcast_arrays(light, tint + 0 * s), -1), flip=turned)


def block(part, crossing, s0, s1, t0, t1, low, high, tint=CONCRETE, light=None):
    """A box that follows the slope of the ground: `low` and `high` are functions of s and t."""
    s, t = np.meshgrid(np.array([s0, s1]), np.linspace(t0, t1, max(2, int(abs(t1 - t0) / 4) + 1)), indexing="ij")
    sheet(part, crossing, s, t, high(s, t), (0, 0, 1), tint, light)
    sheet(part, crossing, s, t, low(s, t), (0, 0, -1), tint, light)
    for k, looks in ((0, -1), (1, 1)):
        sheet(part, crossing, np.stack([s[k], s[k]]), np.stack([t[k], t[k]]), np.stack([low(s[k], t[k]), high(s[k], t[k])]), (looks, 0, 0), tint, light)
    for k, looks in ((0, -1), (-1, 1)):
        sheet(part, crossing, np.stack([s[:, k], s[:, k]]), np.stack([t[:, k], t[:, k]]), np.stack([low(s[:, k], t[:, k]), high(s[:, k], t[:, k])]), (0, looks, 0), tint, light)


def steps(first, last, size):
    return np.linspace(first, last, max(2, int(np.ceil((last - first) / size)) + 1))


def build(crossing):
    c = crossing
    middle = c.place(np.array(65.0), np.array(19.0))
    part = meshes.Part("donelson_pike", (-middle[1], 0, -middle[0]))
    first, last = c.EDGES[0], c.EDGES[-1]
    all_s = np.unique(np.concatenate([steps(a, b, 2.0) for a, b in zip([first - 5] + c.EDGES, c.EDGES + [last + 5])]))
    # the road: service road, then the four lanes
    lanes = steps(first - 1.5, last + 1.5, 2.0)
    for left, right, tint in ((c.west, c.divider, WORN), (c.divider, c.east, ASPHALT)):
        share = np.linspace(0, 1, 5)
        t = left(lanes)[:, None] * (1 - share) + right(lanes)[:, None] * share
        s = np.repeat(lanes[:, None], 5, 1)
        sheet(part, c, s, t, c.road(s, t) + 0.05, (0, 0, 1), tint)
    # painted lines: double yellow in the middle, broken white between lanes, white along the edges
    wide = c.lanes_end(0) - c.divider(0)
    centre = lambda s: (c.divider(s) + c.lanes_end(s)) / 2  # noqa: E731
    for offset, tint, broken in ((-0.18, YELLOW, False), (0.18, YELLOW, False), (-3.8, WHITE, True), (3.8, WHITE, True), (-wide / 2 + 1.6, WHITE, False), (wide / 2 - 1.6, WHITE, False)):
        runs = [(a, a + 3.05) for a in np.arange(first, last - 3, 12.19)] if broken else [(lanes[0], lanes[-1])]
        for a, b in runs:
            s = np.repeat(steps(a, b, 2.0)[:, None], 2, 1)
            t = centre(s) + offset + np.array([-0.06, 0.06])
            sheet(part, c, s, t, c.road(s, t) + 0.062, (0, 0, 1), tint)
    # side walls, up to the deck or, in the light well, to the ground
    under = [any(a <= s <= b for a, b in c.DECKS) for s in all_s]
    for wall, looks, out in ((c.west, 1, -1), (c.east, -1, 1)):
        t = wall(all_s)
        high = np.where(under, c.top(all_s, t) - 0.05, c.top(np.clip(all_s, first, last), t + out * 6.0))
        up = np.linspace(0, 1, 4)[None] * (high - c.road(all_s, t) + 0.4)[:, None] + (c.road(all_s, t) - 0.4)[:, None]
        sheet(part, c, np.repeat(all_s[:, None], 4, 1), np.repeat(t[:, None], 4, 1), up, (0, looks, 0), CONCRETE)
        # a strip along the top hides the digging behind the wall
        for a, b in ((first - 5, first), (c.EDGES[1], c.EDGES[2]), (last, last + 5)):
            s = np.repeat(steps(a, b, 2.0)[:, None], 2, 1)
            across = wall(s) + out * np.array([0.0, 5.0])
            level = c.top(np.clip(s, first, last), wall(s) + out * 6.0)
            sheet(part, c, s, across, level + 0.04, (0, 0, 1), CONCRETE, 1.0)
        block(part, c, c.EDGES[1], c.EDGES[2], wall(65.0) - 0.15, wall(65.0) + 0.15, lambda s, t: c.top(s, t + out * 6.0), lambda s, t: c.top(s, t + out * 6.0) + KERB, light=1.0)
    # the dividing wall: full height under the decks, a barrier in the open
    for a, b in zip(c.EDGES[:-1], c.EDGES[1:]):
        for s0, s1 in zip(steps(a, b, 6.0)[:-1], steps(a, b, 6.0)[1:]):
            closed = (a, b) in c.DECKS
            t0 = float(c.divider((s0 + s1) / 2))
            light = float(c.daylight(np.array([(s0 + s1) / 2]))[0])
            block(part, c, s0, s1, t0 - 0.3, t0 + 0.3, lambda s, t: c.road(s, t) - 0.2, (lambda s, t: c.top(s, t) - DECK) if closed else (lambda s, t: c.road(s, t) + KERB), light=light)
    for a, b in c.DECKS:
        reach = (float(min(c.west(np.array([a, b])))) - 5.0, float(max(c.east(np.array([a, b])))) + 5.0)
        s, t = np.meshgrid(steps(a, b, 4.0), steps(*reach, 4.0), indexing="ij")
        sheet(part, c, s, t, c.top(s, t) + 0.015, (0, 0, 1), None)
        sheet(part, c, s, t, c.top(s, t) - DECK, (0, 0, -1), CONCRETE, 0.6 * c.daylight(s))
        for edge, looks in ((a, -1), (b, 1)):
            t = steps(*reach, 4.0)
            sheet(part, c, np.full((2, len(t)), edge), np.stack([t, t]), np.stack([c.top(np.full(len(t), edge), t) - DECK - 0.25, c.top(np.full(len(t), edge), t) + 0.02]), (looks, 0, 0), CONCRETE, 1.0)
            # parapets stand along both edges and beside the taxiway's shoulder
            for back, tall in ((0.0, KERB), (10.2, 0.45)):
                at = edge - looks * (back + 0.2)
                block(part, c, at - 0.17, at + 0.17, reach[0], reach[1], lambda s, t: c.top(s, t) - 0.05, lambda s, t, tall=tall: c.top(s, t) + tall, light=1.0)
        for at in np.arange(a + 0.6, b, 2.4):
            light = float(0.7 * c.daylight(np.array([at]))[0])
            block(part, c, at - 0.28, at + 0.28, float(c.west(at)) - 0.5, float(c.east(at)) + 0.5, lambda s, t: c.top(s, t) - DECK - BEAM, lambda s, t: c.top(s, t) - DECK + 0.02, light=light)
    return part


def main():
    crossing = Crossing()
    rows, columns = np.meshgrid(np.arange(GRID["count"]), np.arange(GRID["count"]), indexing="ij")
    near = (np.abs(GRID["west"] + columns * GRID["step"] - crossing.CORNER[0]) < 200) & (np.abs(GRID["north"] - rows * GRID["step"] - crossing.CORNER[1]) < 220)
    rows, columns = rows[near], columns[near]
    s, t = crossing.find(np.c_[GRID["west"] + columns * GRID["step"], GRID["north"] - rows * GRID["step"]])
    drive = SURVEY.copy()
    first, last = crossing.EDGES[0], crossing.EDGES[-1]
    for a, b in crossing.DECKS:
        on = (s > a - EDGE) & (s < b + EDGE) & (t > -6) & (t < 46)
        drive[rows[on], columns[on]] = crossing.top(s[on], t[on])
    dug = (s > first - EDGE - 1) & (s < last + EDGE + 1) & (t > crossing.west(s) - DIG) & (t < crossing.east(s) + DIG)
    codes = np.round((crossing.road(s[dug], t[dug]) - GRID["offset"]) / GRID["scale"]).astype(int)
    whole = np.round((drive - GRID["offset"]) / GRID["scale"]).astype("<u2")
    whole.tofile(f"{GROUND}/height_drive.r16")
    whole.tofile(f"{REPO}/assets/ground/height_near.r16")
    json.dump({"about": "Cells of height_near.r16 that are drawn lower, because a road passes under a bridge: row, column, value. Made by tools/ground/build_bridges.py; do not edit.",
               "cells": np.c_[rows[dug], columns[dug], codes].ravel().tolist()}, open(f"{REPO}/assets/ground/cuttings.json", "w"), separators=(",", ":"))
    wells = [(first - 60, first), tuple(crossing.EDGES[1:3]), (last, last + 60)]
    json.dump([np.vstack([crossing.place(np.array([a, b]), np.array([-3.0, -3.0])), crossing.place(np.array([b, a]), np.array([43.0, 43.0]))]).tolist() if a < first or b > last
               else np.vstack([crossing.place(np.array([a, b]), crossing.west(np.array([a, b]))), crossing.place(np.array([b, a]), crossing.east(np.array([b, a])))]).tolist() for a, b in wells], open(f"{GROUND}/openings.json", "w"))
    count = meshes.write_glb(f"{REPO}/assets/ground/bridges.glb", [build(crossing)], {})
    print("road levels (slope across, level):", crossing.levels.round(3).tolist())
    at = np.array([5.0, 49.0, 81.0, 126.0])
    print("cells dug", int(dug.sum()), "triangles", count, "room for trucks", (crossing.top(at, 0 * at + 24) - DECK - BEAM - crossing.road(at, 24.0)).round(1))


main()
