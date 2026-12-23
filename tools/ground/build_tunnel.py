"""Builds the tunnel that takes Murfreesboro Pike under runway 2C/20C and taxiway S.

Measured in the laser scan of 2022: the planes and corners of both head walls, the road, the ground above, the blocks beside
the eastern mouth. Not measured, because no scan sees inside: the ceiling, the wall between the two halves, the lamps.

Run after build_height.py: python build_tunnel.py GROUND_FOLDER REPOSITORY
Writes assets/ground/tunnel.glb, and assets/ground/mouths.json with the places where the drawn ground must open.
"""
import json
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/hangar")
import meshes  # noqa: E402
from masonry import ASPHALT, CONCRETE, LAMP, RIBBED, ROOF, STEEL, WHITE, YELLOW, Frame, Survey, block, level, sheet, steps  # noqa: E402

POST = 3.0  # metres between fence posts


class Tunnel(Frame):
    """`s` runs east-south-east along the road from near the western mouth, `t` to the right of it."""
    FIRST, LAST = -0.55, 307.6  # the faces of the head walls
    HALF = 17.2  # from the middle to a side wall
    KERB, MEDIAN = 15.2, 0.8
    WALL = 0.45  # half of the wall in the middle
    CLEAR = 5.6  # ceiling above the crown of the road
    CROWN = 2.3  # half of the level strip in the middle of the road
    OUTSIDE, WALK = 3.0, 14.0  # how far the floor and the sidewalks go on in front of the mouths

    def __init__(self, survey):
        super().__init__([-676.4, -1436.2], [0.88735, -0.46110], [-0.46110, -0.88735])
        self.survey = survey

    def road(self, s, t):
        """A crown in the middle, falling 2.6% to both sides, and 0.6% down to the east."""
        return -11.72 - 0.00574 * np.asarray(s, float) - 0.026 * np.maximum(np.abs(t) - self.CROWN, 0)

    def ceiling(self, s):
        return self.road(s, 0.0) + self.CLEAR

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


LAMPS = 9.0  # metres between lamps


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
            low, high = x.road(along, at) - 0.2, x.ceiling(along)
            sheet(part, x, along[:, None], at, low[:, None] * (1 - up) + high[:, None] * up, (0, looks, 0), CONCRETE)
        sheet(part, x, along[:, None], side * np.linspace(0, x.HALF, 5)[None], x.ceiling(along)[:, None], (0, 0, -1), CONCRETE, 0.8 * x.daylight(along)[:, None])
        for across in (6.0, 12.0):
            for s0 in np.arange(x.FIRST + LAMPS / 2, x.LAST, LAMPS):
                block(part, x, s0 - 0.6, s0 + 0.6, side * across - 0.14, side * across + 0.14, lambda s, t: x.ceiling(s) - 0.14, lambda s, t: x.ceiling(s), LAMP, 1.0)
    for place, colour, broken in lanes.lines():
        runs = [(a, a + 3.05) for a in np.arange(x.FIRST, x.LAST - 3, 12.19)] if broken else [(floor[0], floor[-1])]
        for a, b in runs:
            line = steps(a, b, 3.0)[:, None]
            sheet(part, x, line, place(line) + np.array([[-0.07, 0.07]]), x.road(line, place(line)) - 0.018, (0, 0, 1), WHITE if colour == "white" else YELLOW)


def heads(part, x):
    """Both head walls with their openings, copings and fences."""
    for face, out, reach in ((x.FIRST, -1, (-17.6, 46.2)), (x.LAST, 1, (-17.6, 17.6))):
        t = steps(-x.HALF, x.HALF, 2.0)
        high = x.top(face, t) + 0.1
        sheet(part, x, np.full((2, len(t)), face), t[None], np.stack([np.full(len(t), x.ceiling(face)), high]), (out, 0, 0), CONCRETE, 1.0)
        block(part, x, face - out * 2.0, face + out * 0.01, -x.WALL, x.WALL, lambda s, t: x.road(s, t) - 0.2, lambda s, t: x.ceiling(s), light=1.0)
        # the coping
        across = steps(*reach, 3.0)
        for a, b in zip(across[:-1], across[1:]):
            block(part, x, face + out * 0.12, face - out * 2.6, a, b, lambda s, t: x.top(s, t) - 0.4, lambda s, t: x.top(s, t) + 0.22, light=1.0)
        # behind it a strip of ground, because the drawn ground opens there
        sheet(part, x, face - out * np.array([[2.6], [4.2]]), t[None], x.top(face - out * np.array([[2.6], [4.2]]), t[None]) + 0.05, (0, 0, 1), ASPHALT, 1.6)
        places = x.place_each(face - out * 0.45, across)
        fence(part, places, x.top(face, across) + 0.22, 2.3)
    # the western wall goes on over the slope to the south
    t = steps(x.HALF, 46.0, 2.0)
    sheet(part, x, np.full((2, len(t)), x.FIRST), t[None], np.stack([np.minimum(x.before(-4.0, t), x.top(0.0, t)) - 1.2, x.top(0.0, t) + 0.1]), (-1, 0, 0), CONCRETE, 1.0)
    # and turns back beside the road in the north
    corner = np.array([(-0.55, -17.4), (-4.0, -18.4), (-5.4, -20.4), (-7.3, -24.0), (-9.0, -27.0)])
    places = x.place_each(corner[:, 0], corner[:, 1])
    wall(part, places, x.before(corner[:, 0] - 3.0, np.minimum(corner[:, 1] + 2.5, -17.4)) - 1.5, np.full(len(corner), -4.45), 0.45)
    # inner faces of the road's cutting between the wing and the mouth
    sheet(part, x, np.array([[-4.0], [x.FIRST]]), -x.HALF, np.array([[-12.6, -4.5]]), (0, 1, 0), CONCRETE, 1.0)


def corner_blocks(part, x):
    """Flat-roofed blocks on both sides of the eastern mouth, 9 m tall."""
    for s1, t0, t1, door in ((322.7, -26.8, -17.2, -17.2), (321.8, 17.2, 25.8, 17.2)):
        block(part, x, x.LAST - 0.3, s1, t0, t1, level(-14.4), level(-4.67), CONCRETE, 1.0)
        block(part, x, x.LAST - 0.1, s1 - 0.25, t0 + 0.25, t1 - 0.25, level(-5.0), level(-4.62), ROOF, 1.0)
        looks = -np.sign(door)
        s = np.array([[312.0], [314.4]])
        sheet(part, x, s, door + looks * 0.03, np.array([[-13.45, -10.9]]), (0, looks, 0), RIBBED, s)


def main():
    ground, repository = sys.argv[1], sys.argv[2]
    x = Tunnel(Survey(ground))
    middle = x.place(np.array((x.FIRST + x.LAST) / 2), np.array(0.0))
    part = meshes.Part("murfreesboro_pike", (-middle[1], 0, -middle[0]))
    inside(part, x, Lanes())
    heads(part, x)
    corner_blocks(part, x)
    # a low wall holds the slope over the cutting's north side
    s = steps(352.0, 436.0, 6.0)
    wall(part, x.place_each(s, np.full(len(s), -25.3)), x.before(s, -23.0) - 0.6, x.before(s, -27.5) + 0.15, 0.35)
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
