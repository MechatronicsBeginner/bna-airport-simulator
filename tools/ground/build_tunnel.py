"""Builds the tunnel that takes Murfreesboro Pike under runway 2C/20C and taxiway S. tools/terminal/pike_mouth.py builds what frames its mouths.

Measured in the laser scan of 2022: the planes and corners of both head walls, the road, the ground above. Measured in two street pictures
of the eastern mouth (November 2025): the parapet, the clear height and the places of the lamps. The inside is a guess beyond that.

Run after build_bridges.py: python build_tunnel.py GROUND_FOLDER REPOSITORY
Writes assets/ground/tunnel.glb, and assets/ground/mouths.json with the places where the drawn ground must open. Lowers height_drive.r16 in
GROUND_FOLDER and assets/ground/height_near.r16 in front of the rock walls.
"""
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/hangar")
import meshes  # noqa: E402
from masonry import ASPHALT, CONCRETE, LAMP, STEEL, WHITE, YELLOW, Frame, Survey, block, level, sheet, steps  # noqa: E402

POST = 3.0  # metres between fence posts


class Tunnel(Frame):
    """`s` runs east-south-east along the road from near the western mouth, `t` to the right of it."""
    FIRST, LAST = -0.55, 307.6  # the faces of the head walls
    HALF = 17.2  # from the middle to a side wall
    KERB, MEDIAN = 15.2, 0.8
    WALL = 0.43  # half of the wall in the middle
    CLEAR = 4.9  # ceiling above the crown of the road, falling to the sides by
    FALL = 0.30
    CROWN = 2.3  # half of the level strip in the middle of the road
    OUTSIDE, WALK = 3.0, 14.0  # how far the floor and the sidewalks go on in front of the mouths

    def __init__(self, survey):
        super().__init__([-676.4, -1436.2], [0.88735, -0.46110], [-0.46110, -0.88735])
        self.survey = survey

    def road(self, s, t):
        """A crown in the middle, falling 2.6% to both sides, and 0.6% down to the east."""
        return -11.72 - 0.00574 * np.asarray(s, float) - 0.026 * np.maximum(np.abs(t) - self.CROWN, 0)

    def ceiling(self, s, t=0.0):
        return self.road(s, 0.0) + self.CLEAR - self.FALL * np.abs(t) / self.HALF

    def parapet(self, face, t):
        """The upper edge of what stands over a mouth."""
        return -4.30 - 0.60 * np.asarray(t, float) / self.HALF if face == self.LAST else self.top(face, t) + 0.35

    def top(self, s, t):
        """The ground above. The survey blurs the edges over the mouths, so they repeat what lies further in."""
        return self.survey.at(self.place_each(np.clip(s, self.FIRST + 3.5, self.LAST - 3.5), t))

    def before(self, s, t):
        return self.survey.at(self.place_each(s, t))

    def place_each(self, s, t):
        s, t = np.broadcast_arrays(np.asarray(s, float), np.asarray(t, float))
        return self.CORNER + s[..., None] * self.ALONG + t[..., None] * self.ACROSS

    def daylight(self, s):
        """1 outside. Deep inside only the lamps are left, a little brighter under each."""
        inside = np.maximum(np.minimum(s - self.FIRST, self.LAST - s), 0)
        lamps = 0.17 * (1 + 0.3 * np.cos(2 * np.pi * (s - self.FIRST) / LAMPS)) * np.minimum(inside / 6.0, 1)
        return np.exp(-inside / 8.0) * (1 - 0.17) + np.maximum(lamps, 0.17 * np.exp(-inside / 8.0))


LAMPS = 13.5  # metres between the lamps on the side walls


class Cliffs:
    """The rock walls beside the road east of the tunnel, measured in the laser scan every 2 m: where their foot and their edge lie, and the
    ground behind the edge. `side` is -1 for the northern wall and 1 for the southern one; `s` runs along the tunnel's axis."""
    NAMES = {"road": 1, "foot_away": 2, "foot": 3, "edge_away": 4, "edge": 5}

    def __init__(self):
        lines = [line.split("\t") for line in open(__file__.rsplit("/", 1)[0] + "/pike_rocks.tsv").read().splitlines()]
        self.BEHIND = [int(name.split("_")[1].split()[0]) / 10 for name in lines[0][7:]]  # metres from the edge
        self.sides = {sign: np.array([line[1:] for line in lines[1:] if line[0] == name], float) for name, sign in (("north", -1), ("south", 1))}

    def at(self, side, what, s):
        """`what` is one of NAMES, or the number of a step in BEHIND."""
        table = self.sides[side]
        return np.interp(s, table[:, 0], table[:, self.NAMES.get(what, 6) if isinstance(what, str) else 6 + what])

    def last(self, side):
        return self.sides[side][-1, 0]


class Lanes:
    """Murfreesboro Pike's lanes, traced in the photo: how far to the right of the tunnel's axis its lines lie, by the distance along that axis."""
    YELLOW_LEFT, YELLOW_RIGHT, EDGE_LEFT, EDGE_RIGHT = 1, 2, 3, 4
    WIDTH, EACH_WAY = 3.35, 3

    def __init__(self):
        self.table = np.loadtxt(__file__.rsplit("/", 1)[0] + "/pike_lanes.tsv", skiprows=2)
        self.FROM, self.TO = self.table[0, 0], self.table[-1, 0]

    def at(self, column, s):
        return np.interp(s, self.table[:, 0], self.table[:, column])

    def lines(self):
        """Every line along the road: the function that gives its place, its colour and whether it is broken."""
        out = []
        for column, side in ((self.YELLOW_LEFT, -1), (self.YELLOW_RIGHT, 1)):
            for k in range(self.EACH_WAY + 1):
                place = lambda s, column=column, away=side * k * self.WIDTH: self.at(column, s) + away
                out.append((place, "white" if k else "yellow", 0 < k < self.EACH_WAY))
        return out


def wall(part, points, low, high, thick, tint=CONCRETE):
    """Upright walls along a line of places (east, north). `low` and `high` give a height for each place."""
    for (a, la, ha), (b, lb, hb) in zip(zip(points[:-1], low[:-1], high[:-1]), zip(points[1:], low[1:], high[1:])):
        length = np.hypot(*(b - a))
        along = (b - a) / length
        frame = Frame(a, along, [-along[1], along[0]])
        ramp = lambda x, y: (lambda s, t: x + (y - x) * np.asarray(s, float) / length)  # noqa: E731
        block(part, frame, 0.0, length, -thick / 2, thick / 2, ramp(la, lb), ramp(ha, hb), tint)


def fence(part, points, foot, tall):
    """Posts, a top rail and wire mesh along a line of places. The mesh has its own material, with metres along and up."""
    run = 0.0
    for a, b, fa, fb in zip(points[:-1], points[1:], foot[:-1], foot[1:]):
        length = np.hypot(*(b - a))
        along = (b - a) / length
        frame = Frame(a, along, [-along[1], along[0]])
        for s in np.linspace(0, length, max(1, round(length / POST)) + 1)[:-1]:
            z = fa + (fb - fa) * s / length
            block(part, frame, s - 0.03, s + 0.03, -0.03, 0.03, level(z), level(z + tall + 0.35), STEEL)
        rail = lambda up: (lambda s, t: fa + (fb - fa) * np.asarray(s, float) / length + up)  # noqa: E731
        block(part, frame, 0.0, length, -0.02, 0.02, rail(tall - 0.03), rail(tall + 0.02), STEEL)
        ends = np.array([a, b])
        up = np.array([[fa, fb], [fa + tall, fb + tall]])
        grid = np.stack([-np.broadcast_to(ends[:, 1], (2, 2)), up, -np.broadcast_to(ends[:, 0], (2, 2))], -1)
        part.grid("fence", grid, uv=np.stack([np.broadcast_to([run, run + length], (2, 2)), np.array([[0, 0], [tall, tall]])], -1))
        run += length


def inside(part, x, lanes):
    along = np.unique(np.concatenate([steps(x.FIRST, x.FIRST + 30, 1.5), steps(x.FIRST + 30, x.LAST - 30, LAMPS / 4), steps(x.LAST - 30, x.LAST, 1.5)]))
    floor = np.r_[steps(x.FIRST - x.OUTSIDE, x.FIRST, 1.5)[:-1], along, steps(x.LAST, x.LAST + x.OUTSIDE, 1.5)[1:]]
    for side in (-1, 1):
        s = floor[:, None]
        t = side * np.linspace(x.MEDIAN, x.KERB, 4)[None]
        sheet(part, x, s, t, x.road(s, t) - 0.03, (0, 0, 1), ASPHALT)
        walk = np.r_[steps(x.FIRST - x.WALK, floor[0], 2.0)[:-1], floor, steps(floor[-1], x.LAST + x.WALK, 2.0)[1:]]
        kerb = x.road(walk, x.KERB) + 0.13
        sheet(part, x, walk[:, None], side * np.array([[x.KERB - 0.05, x.HALF + 0.3]]), kerb[:, None], (0, 0, 1), CONCRETE)
        sheet(part, x, walk[:, None], side * (x.KERB - 0.05), np.c_[kerb - 0.4, kerb], (0, -side, 0), CONCRETE)
        sheet(part, x, s, side * np.array([[0.0, x.MEDIAN]]), x.road(s, 0.0) + 0.13, (0, 0, 1), CONCRETE)
        sheet(part, x, s, side * x.MEDIAN, x.road(s, 0.0) + np.array([[-0.1, 0.13]]), (0, side, 0), CONCRETE)
        up = np.linspace(0, 1, 5)[None]
        for at, looks in ((side * x.HALF, -side), (side * x.WALL, side)):
            low, high = x.road(along, at) - 0.2, x.ceiling(along, at)
            sheet(part, x, along[:, None], at, low[:, None] * (1 - up) + high[:, None] * up, (0, looks, 0), CONCRETE)
        t = side * np.linspace(0, x.HALF, 5)[None]
        sheet(part, x, along[:, None], t, x.ceiling(along[:, None], t), (0, 0, -1), CONCRETE, 0.8 * x.daylight(along)[:, None])
        # lamps high on the side walls, and fewer on the wall in the middle
        for at, apart in ((side * (x.HALF - 0.16), LAMPS), (side * (x.WALL + 0.16), LAMPS * 1.5)):
            for s0 in np.arange(x.FIRST + 5.0, x.LAST - 2.0, apart):
                high = x.ceiling(s0, at) - 0.45
                block(part, x, s0 - 0.24, s0 + 0.24, at - 0.13, at + 0.13, level(high - 0.16), level(high), LAMP, 1.0)
                block(part, x, s0 - 0.27, s0 + 0.27, at - 0.16, at + 0.16, level(high), level(high + 0.10), STEEL)
    for place, colour, broken in lanes.lines():
        runs = [(a, a + 3.05) for a in np.arange(x.FIRST, x.LAST - 3, 12.19)] if broken else [(floor[0], floor[-1])]
        for a, b in runs:
            line = steps(a, b, 3.0)[:, None]
            sheet(part, x, line, place(line) + np.array([[-0.07, 0.07]]), x.road(line, place(line)) - 0.018, (0, 0, 1), WHITE if colour == "white" else YELLOW)


def heads(part, x):
    """The ground and the fences above both mouths, and the walls beside the western one."""
    for face, out in ((x.FIRST, -1), (x.LAST, 1)):
        t = steps(-x.HALF, x.HALF, 2.0)
        # a strip of ground, because the drawn ground opens there
        behind = face - out * np.array([[0.1], [2.0], [4.2]])
        sheet(part, x, behind, t[None], x.top(behind, t[None]) + 0.05, (0, 0, 1), ASPHALT, 1.6)
        fence(part, x.place_each(face + out * 0.12, t), x.parapet(face, t) + 0.15, 1.45)
    # the coping of the western wall over the slope to the south
    across = steps(x.HALF, 46.2, 3.0)
    for a, b in zip(across[:-1], across[1:]):
        block(part, x, x.FIRST - 0.12, x.FIRST + 2.6, a, b, lambda s, t: x.top(s, t) - 0.4, lambda s, t: x.top(s, t) + 0.22, light=1.0)
    fence(part, x.place_each(x.FIRST + 0.45, across), x.top(x.FIRST, across) + 0.22, 2.3)
    # the western wall goes on over the slope to the south
    t = steps(x.HALF, 46.0, 2.0)
    sheet(part, x, np.full((2, len(t)), x.FIRST), t[None], np.stack([np.minimum(x.before(-4.0, t), x.top(0.0, t)) - 1.2, x.top(0.0, t) + 0.1]), (-1, 0, 0), CONCRETE, 1.0)
    # and turns back beside the road in the north
    corner = np.array([(-0.55, -17.4), (-4.0, -18.4), (-5.4, -20.4), (-7.3, -24.0), (-9.0, -27.0)])
    places = x.place_each(corner[:, 0], corner[:, 1])
    wall(part, places, x.before(corner[:, 0] - 3.0, np.minimum(corner[:, 1] + 2.5, -17.4)) - 1.5, np.full(len(corner), -4.45), 0.45)
    # inner faces of the road's cutting between the wing and the mouth
    sheet(part, x, np.array([[-4.0], [x.FIRST]]), -x.HALF, np.array([[-12.6, -4.5]]), (0, 1, 0), CONCRETE, 1.0)


def open_cut(ground, repository, x, cliffs):
    """The height map has a step every 2 m and turns upright rock into a slope. In front of the walls it goes down to their foot, and behind
    their edge it hides under the benches that tools/terminal/pike_rocks.py builds. A second run changes nothing more."""
    grid = x.survey.grid
    corners = np.array([x.place_each(s, t) for s in (300.0, 560.0) for t in (-48.0, 48.0)])
    c0, c1 = (int((v - grid["west"]) / grid["step"]) for v in (corners[:, 0].min(), corners[:, 0].max()))
    r0, r1 = (int((grid["north"] - v) / grid["step"]) for v in (corners[:, 1].max(), corners[:, 1].min()))
    east = grid["west"] + np.arange(c0, c1) * grid["step"]
    north = grid["north"] - np.arange(r0, r1) * grid["step"]
    s, t = x.find(np.stack(np.meshgrid(east, north), -1))
    for file in (f"{ground}/height_drive.r16", f"{repository}/assets/ground/height_near.r16"):
        cells = np.fromfile(file, "<u2").reshape(grid["count"], -1)
        part = cells[r0:r1, c0:c1] * grid["scale"] + grid["offset"]
        for side in (-1, 1):
            away, edge = t * side, cliffs.at(side, "edge_away", s)
            foot = cliffs.at(side, "foot", s)
            floor = np.where(s < 332, YARD, np.interp(away - ROAD_EDGE, [0, 1], [0, 1]) * (foot - 0.1) + (1 - np.interp(away - ROAD_EDGE, [0, 1], [0, 1])) * cliffs.at(side, "road", s))
            along = (s > 308.5) & (s < cliffs.last(side) - 3)
            front = along & (away > np.where(s < 326, 11.0, ROAD_EDGE)) & (away < edge + 2.2)
            part[front] = floor[front]
            behind = along & (away >= edge + 2.2) & (away < edge + cliffs.BEHIND[-2])
            bench = np.array([cliffs.at(side, k, s) for k in range(len(cliffs.BEHIND))])
            step = np.clip(np.searchsorted(cliffs.BEHIND, away - edge) - 1, 0, len(cliffs.BEHIND) - 2)
            low = np.minimum(np.take_along_axis(bench, step[None], 0)[0], np.take_along_axis(bench, step[None] + 1, 0)[0])
            part[behind] = np.minimum(part, low - 0.7)[behind]
        cells[r0:r1, c0:c1] = np.round((part - grid["offset"]) / grid["scale"]).astype(np.uint16)
        cells.astype("<u2").tofile(file)


ROAD_EDGE, YARD = 15.6, -13.78  # metres from the middle of the road, and the level beside the tall blocks


def main():
    ground, repository = sys.argv[1], sys.argv[2]
    x = Tunnel(Survey(ground))
    middle = x.place(np.array((x.FIRST + x.LAST) / 2), np.array(0.0))
    part = meshes.Part("murfreesboro_pike", (-middle[1], 0, -middle[0]))
    inside(part, x, Lanes())
    heads(part, x)
    # a fence between the northern block and the rock
    gate = x.place_each(np.full(3, 329.4), np.array([-23.4, -27.0, -30.6]))
    fence(part, gate, np.full(3, YARD), 1.9)
    open_cut(ground, repository, x, Cliffs())
    count = meshes.write_glb(f"{repository}/assets/ground/tunnel.glb", [part], {})
    mouths = []
    for face, into in ((x.FIRST, 1), (x.LAST, -1)):
        t = np.array([-15.0, 15.0])
        tilt, top = np.polyfit(t, x.top(face, t), 1)
        place = x.place(np.array(face), np.array(0.0))
        mouths.append({"east": round(float(place[0]), 2), "north": round(float(place[1]), 2), "into_east": into * x.ALONG[0], "into_north": into * x.ALONG[1],
                       "half": x.HALF, "road": round(float(x.road(face, 0.0)), 2), "top": round(float(top), 2), "tilt": round(float(tilt) * into, 4)})
    json.dump({"about": "Tunnel mouths, where the drawn ground opens. `tilt` is the slope of the ground above, to the right of the way in. Made by tools/ground/build_tunnel.py; do not edit.",
               "mouths": mouths}, open(f"{repository}/assets/ground/mouths.json", "w"), indent="\t")
    print(count, "triangles", mouths)


if __name__ == "__main__":
    main()
