"""The satellite concourse with the gates C4 to C11: a long low building on columns, and the raised bus stop behind it.

Everything is measured in Peter's aerial picture of late 2023 and in four pictures from the ground, see docs/bna-measurements.md.
`s` runs along the wall at the bus stop to the south-east, `y` out of that wall to the south-west. So the gates lie at negative y.
"""
import json

import numpy as np
from big import Big, joints, unit
from frame import BLACK, CLEAR_GLASS, CONCRETE, DARK_GREY, LAMP, LIGHT_GREY, STEEL, WHITE, YELLOW, terrain
from halls import HERE
from shapely.geometry import LineString, Point, Polygon

CORNER = np.array([479.60, 267.40])
ALONG, OUT = np.array([0.72765, -0.68595]), np.array([-0.68595, -0.72765])
LONG, DEEP = 248.5, 21.9
FLOOR, ROOF = -7.60, -0.46
MODULE = 3.05
# glass above the floor of the lounge, and the height of its panes; above it five rows of panels end at the roof
SILL, HEAD, PANE = 0.22, 4.04, 1.273
ROWS = 5
# panels between the glass, where the jet bridges meet the wall
SOLID = [(18.6, 24.9), (58.2, 64.5), (91.9, 101.1), (146.9, 156.3), (192.8, 199.0), (232.6, 239.0)]
NUMBERS = {"C5": 21.6, "C6": 61.4, "C7": 96.5, "C8": 151.4, "C9": 196.0, "C10": 235.9}
MASTS = (9.3, 55.2, 101.1, 147.0, 192.9, 238.8)
SLAB = 0.95  # under the floor
BACK = 9.4  # the wall under the building, behind the open part

# the raised lane: level between the crests, then down to the feet. The kerb is a step above it.
LANE, KERB = FLOOR - 0.15, 0.15
CRESTS, FALLS, FEET, EASE = (85.0, 175.0), (0.047, 0.046), (-12.0, 256.0), 9.0
INNER, OUTER, THICK = 9.65, 18.0, 0.40  # faces of the parapets towards the lane
PARAPET = 1.07
YARDS = (66.0, 183.0)  # where the inner parapets end at the platform
CANOPY = (86.5, 160.5, 5.7)
UNDER, OVER = -4.02, -3.56

PANEL = (0.715, 0.690, 0.655)
GREY_PANEL = (0.60, 0.605, 0.61)
MULLION = (0.70, 0.71, 0.71)
ROOFING = (0.80, 0.80, 0.785)
PALE_CONCRETE = (0.72, 0.70, 0.66)
GREEN = (0.23, 0.40, 0.22)


def at(s, y):
    """East and north of a spot in the building's axes."""
    s, y = np.broadcast_arrays(np.asarray(s, float), np.asarray(y, float))
    return CORNER + s[..., None] * ALONG + y[..., None] * OUT


def outline(points):
    return Polygon(at(*np.array(points, float).T))


def patch(s0, y0, s1, y1):
    return outline([(s0, y0), (s1, y0), (s1, y1), (s0, y1)])


def own(east, north):
    """The way back: s and y of a place."""
    d = np.stack([np.asarray(east, float), np.asarray(north, float)], -1) - CORNER
    return d @ ALONG, d @ OUT


def lane(s):
    """Height of the road in front of the bus stop. It is rounded at the crests."""
    s = np.asarray(s, float)
    drop = [np.where(x < -EASE, 0.0, np.where(x > EASE, x, (x + EASE) ** 2 / (4 * EASE))) for x in (CRESTS[0] - s, s - CRESTS[1])]
    return LANE - FALLS[0] * drop[0] - FALLS[1] * drop[1]


def on_lane(east, north, above=0.0):
    """The road's height at places. At its feet it lies on the ground."""
    s, _ = own(east, north)
    return np.maximum(lane(s), terrain(np.stack([east, north], -1)) + 0.03) + above


def foot(points, deep=0.5):
    return float(terrain(points).min()) - deep


def facing(m, a, b, low, high, kind, color, size=0, **more):
    """A wall between two spots (s, y). It looks to the right of the way from the first to the second, seen from above."""
    m.wall([at(*a), at(*b)], low, high, kind, color, size, **more)


def rail(m, spots, floor, posts=1.8):
    """A railing of steel: posts, a hand rail and two thinner bars. `floor` gives the height at places."""
    spots = np.asarray(spots, float)
    for a, b in zip(spots[:-1], spots[1:]):
        count = max(int(np.ceil(np.linalg.norm(b - a) / posts)), 1)
        ring = at(*(a + (b - a) * np.linspace(0, 1, count + 1)[:, None]).T)
        up = floor(ring[:, 0], ring[:, 1])
        for p, z in zip(ring, up):
            m.bar((*p, z - 0.05), (*p, z + 1.07), 0.024, "steel", STEEL, 6, caps=False, fine=9.0)
        for p, q, z, w in zip(ring[:-1], ring[1:], up[:-1], up[1:]):
            for high, thick in ((1.07, 0.024), (0.72, 0.012), (0.38, 0.012)):
                m.bar((*p, z + high), (*q, w + high), thick, "steel", STEEL, 6, caps=False, fine=9.0)


def gate_side(m):
    """Three rows of large panes between panels, five rows of panels above, and the edge of the floor below."""
    # going towards -s the wall looks at the gates
    edges = sorted({0.0, 0.36, LONG - 0.36, LONG, *(x for pair in SOLID for x in pair)})
    for a, b in zip(edges[:-1], edges[1:]):
        middle = (a + b) / 2
        solid = middle < 0.36 or middle > LONG - 0.36 or any(x < middle < y for x, y in SOLID)
        if solid:
            facing(m, (b, -DEEP), (a, -DEEP), FLOOR - 0.1, FLOOR + HEAD, "panel", PANEL, joints(MODULE if b - a > 1.0 else 0.0, 0.0), start=LONG - b)
        else:
            facing(m, (b, -DEEP + 0.10), (a, -DEEP + 0.10), FLOOR + SILL, FLOOR + HEAD, "low", CLEAR_GLASS, joints(MODULE, PANE), start=LONG - b,
                   floor=FLOOR + SILL)
            facing(m, (b, -DEEP), (a, -DEEP), FLOOR - 0.1, FLOOR + SILL, "panel", MULLION, joints(MODULE, 0.0), start=LONG - b)
            for s in (a, b):  # the panels stand a hand in front of the glass
                turn = (1, -1) if s == a else (-1, 1)
                facing(m, (s, -DEEP + 0.05 + turn[0] * 0.05), (s, -DEEP + 0.05 + turn[1] * 0.05), FLOOR + SILL, FLOOR + HEAD, "paint", MULLION)
    # a slender rail between glass and panels
    m.block(at(LONG / 2, -DEEP - 0.03), ALONG, LONG, 0.14, FLOOR + HEAD - 0.05, FLOOR + HEAD + 0.07, "paint", MULLION, fine=6.0)
    facing(m, (LONG, -DEEP), (0.0, -DEEP), FLOOR + HEAD, ROOF, "panel", PANEL, joints(MODULE, (ROOF - FLOOR - HEAD) / ROWS), floor=FLOOR + HEAD)
    facing(m, (LONG, -DEEP - 0.12), (0.0, -DEEP - 0.12), FLOOR - SLAB, FLOOR - 0.06, "panel", LIGHT_GREY, joints(MODULE * 2, 0.0))
    m.flat(patch(0.0, -DEEP - 0.12, LONG, -DEEP), FLOOR - 0.06, "paint", LIGHT_GREY)
    for name, s in NUMBERS.items():
        m.sign("gate_" + name, at(s, -DEEP - 0.09), -ALONG, 1.9, FLOOR + HEAD - 0.62)
    for s in MASTS:
        light_mast(m, s)


def light_mast(m, s):
    """A pole in front of the panels that carries two floodlights above the roof, with a red lamp on top."""
    p, top = at(s, -DEEP - 0.16), ROOF + 6.25
    m.bar((*p, FLOOR + HEAD + 0.1), (*p, top), 0.10, "steel", STEEL, 10, 0.06)
    for z in (FLOOR + HEAD + 0.6, ROOF - 0.4):
        m.block(p + OUT * 0.10, ALONG, 0.34, 0.16, z, z + 0.16, "steel", STEEL)
    arm = at(np.array([s - 0.75, s + 0.75]), -DEEP - 0.16)
    m.bar((*arm[0], top - 0.25), (*arm[1], top - 0.25), 0.04, "steel", STEEL, 6)
    for q in arm:
        m.block(q - OUT * 0.18, ALONG, 0.55, 0.62, top - 0.36, top - 0.22, "paint", DARK_GREY)
        m.flat(Polygon([q - OUT * 0.18 + ALONG * 0.24 * a + OUT * 0.27 * b for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), top - 0.365, "lamp", LAMP, down=True)
    m.turned(p, [(0.07, top), (0.07, top + 0.16), (0.02, top + 0.20)], "lamp", (0.75, 0.06, 0.04), 8)


def ends(m):
    """The walls at both ends. Each has a window, and a door from which a closed walkway leads to the outermost gate."""
    grid = joints(MODULE, (ROOF - FLOOR - HEAD) / ROWS)
    docks = [own(*dock)[1] for dock in walkways()]
    for s, a, b, window, dock in ((0.0, -DEEP, 0.0, (-19.2, -16.1), docks[0]), (LONG, 0.0, -DEEP, (-21.7, -16.3), docks[1])):
        low = foot(at(np.full(9, s), np.linspace(0.0, -DEEP, 9)))
        lower = [(-DEEP + 0.1, -BACK, FLOOR - SLAB), (-BACK, 0.0, low)]
        for y0, y1, z in lower:  # the open part under the building goes on to its ends
            ways = (y0, y1) if s == 0.0 else (y1, y0)
            facing(m, (s, ways[0]), (s, ways[1]), z, FLOOR + SILL, "panel", PANEL if z == low else LIGHT_GREY, grid, floor=FLOOR)
        facing(m, (s, a), (s, b), FLOOR + HEAD, ROOF, "panel", PANEL, grid, floor=FLOOR + HEAD)
        cuts = sorted([-DEEP, 0.0, *window])
        for y0, y1 in zip(cuts[:-1], cuts[1:]):
            ways = (y0, y1) if s == 0.0 else (y1, y0)
            if (y0, y1) == tuple(sorted(window)):
                inside = 0.10 if s == 0.0 else -0.10
                facing(m, (s + inside, ways[0]), (s + inside, ways[1]), FLOOR + SILL, FLOOR + HEAD, "low", CLEAR_GLASS, joints((y1 - y0) / round((y1 - y0) / 1.5), PANE),
                       floor=FLOOR + SILL)
            else:
                facing(m, (s, ways[0]), (s, ways[1]), FLOOR + SILL, FLOOR + HEAD, "panel", PANEL, joints(MODULE, (HEAD - SILL) / 4), floor=FLOOR + SILL)
        # the frame round the door of the walkway
        side = -1.0 if s == 0.0 else 1.0
        m.block(at(s + side * 0.05, dock), OUT, 3.3, 0.12, FLOOR - 0.35, FLOOR + 3.0, "paint", MULLION)
    m.sign("gate_C4", at(-0.09, -20.6), OUT, 1.6, FLOOR + HEAD - 0.62)
    m.sign("gate_C11", at(LONG + 0.09, -14.6), -OUT, 1.9, FLOOR + HEAD + 0.75)


def walkways():
    """Where the closed walkways of C4 and C11 meet the wall."""
    rows = [line.rstrip("\n").split("\t") for line in open(HERE.parents[1] / "assets/buildings/bridges.tsv") if not line.startswith("#")]
    found = {row[0]: (float(row[1]), float(row[2])) for row in rows[1:]}
    return found["C4"], found["C11"]


def below(m):
    """Under the lounge the ramp goes on between two rows of columns, up to a wall."""
    ring = at(np.linspace(0.0, LONG, 60), -BACK)
    low = foot(ring)
    facing(m, (LONG, -BACK), (0.0, -BACK), low, FLOOR - SLAB, "concrete", (0.56, 0.55, 0.53), joints(6.1, 0.0))
    m.flat(patch(0.0, -DEEP - 0.12, LONG, -BACK), FLOOR - SLAB, "concrete", (0.60, 0.59, 0.57), joints(MODULE * 3, 0.0), down=True, turn=np.arctan2(*ALONG[::-1]))
    under = patch(0.2, -DEEP + 0.2, LONG - 0.2, -BACK)
    m.flat(under, lambda e, n: terrain(np.stack([e, n], -1)) + 0.03, "concrete", (0.55, 0.53, 0.50), joints(6.1, 7.6), turn=np.arctan2(*ALONG[::-1]))
    for s in np.arange(0.7, LONG, MODULE * 3):
        for y in (-DEEP + 0.55, -15.2):
            p = at(min(s, LONG - 0.7), y)
            m.turned(p, [(0.33, float(terrain(p)[0]) - 0.3), (0.33, FLOOR - SLAB)], "concrete", (0.70, 0.69, 0.66), 18)
    for s in np.arange(5.3, LONG, MODULE * 6):  # lamps, doors and cabinets
        m.block(at(s, -12.5), ALONG, 1.25, 0.18, FLOOR - SLAB - 0.09, FLOOR - SLAB + 0.02, "lamp", LAMP)
        p = at(s + 4.0, -BACK - 0.04)
        z = float(terrain(p)[0])
        m.block(p, ALONG, 1.9, 0.10, z, z + 2.3, "paint", (0.45, 0.46, 0.47), bottom=False)
        q = at(s + 9.6, -BACK - 0.45)
        z = float(terrain(q)[0])
        m.block(q, ALONG, 1.5, 0.75, z + 0.12, z + 1.85, "panel", LIGHT_GREY, joints(0.75, 0.0))


def roof(m):
    """A flat pale roof with a white edge, a cable tray along it and few machines."""
    rim = patch(-0.30, -DEEP - 0.30, LONG + 0.30, 0.30)
    turn = np.arctan2(ALONG[1], ALONG[0])
    m.round(rim, ROOF - 0.16, ROOF + 0.24, "paint", WHITE, fine=6.0)
    m.flat(rim.difference(patch(0.0, -DEEP, LONG, 0.0)), ROOF - 0.16, "paint", (0.55, 0.55, 0.55), down=True, fine=6.0)
    inner = rim.buffer(-0.42, join_style="mitre")
    m.flat(rim.difference(inner), ROOF + 0.24, "paint", WHITE, fine=6.0)
    m.round(inner, ROOF, ROOF + 0.24, "paint", WHITE, inwards=True, fine=6.0)
    m.flat(inner, ROOF, "membrane", ROOFING, joints(3.0, 24.0), turn=turn, fine=6.0)
    for s in (53.0, 193.0):  # the building is three buildings, with covers over the gaps
        m.block(at(s, -DEEP / 2), OUT, DEEP - 0.3, 0.34, ROOF, ROOF + 0.14, "paint", LIGHT_GREY, bottom=False)
    m.block(at(125.0, -4.5), ALONG, 154.0, 0.8, ROOF + 0.04, ROOF + 0.26, "paint", WHITE)
    for a, b in (((193.0, -9.0), (202.0, -9.0)), ((202.0, -9.0), (202.0, -4.5))):
        m.block(at((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), at(*b) - at(*a), np.hypot(b[0] - a[0], b[1] - a[1]) + 0.3, 0.3, ROOF + 0.04, ROOF + 0.24, "paint", WHITE)
    for s, y, long, wide, high in ((31.0, -6.0, 5.6, 1.9, 1.75), (105.0, -18.0, 5.4, 2.8, 1.75), (48.0, -7.0, 1.4, 1.2, 1.0), (211.0, -13.0, 1.6, 1.3, 1.0), (221.0, -3.6, 1.5, 1.0, 1.0)):
        m.block(at(s, y), ALONG, long, wide, ROOF + 0.35, ROOF + 0.35 + high, "panel", LIGHT_GREY if long < 3 else (0.42, 0.43, 0.44), joints(1.2, 0.0))
        for k in (-0.38, 0.38):
            m.block(at(s + long * k, y), OUT, wide, 0.18, ROOF, ROOF + 0.35, "paint", DARK_GREY, bottom=False)
    for s, y in ((180.0, -8.0), (75.0, -12.5), (131.0, -13.0), (164.0, -17.5), (18.0, -14.0)):
        m.turned(at(s, y), [(0.30, ROOF), (0.30, ROOF + 0.6), (0.46, ROOF + 0.64), (0.46, ROOF + 0.9), (0.02, ROOF + 1.02)], "paint", (0.62, 0.62, 0.60), 12)
    # marker posts along the edge over the gates, seen in all pictures of 2023
    rng = np.random.default_rng(41)
    for s in np.arange(2.0, LONG - 1.0, 3.05):
        p = np.r_[at(s, -DEEP + 0.05), ROOF + 0.24]
        way = np.r_[ALONG * rng.normal(0, 0.10) + OUT * rng.normal(0, 0.05), 1.0] * 0.92
        for k in range(5):
            m.bar(p + way * k / 5, p + way * (k + 1) / 5, 0.045, "paint", (0.86, 0.13, 0.08) if k % 2 == 0 else WHITE, 6, caps=k == 4, fine=9.0)


def bus_side(m):
    """Plain panels from the roof to the ground, white lamps under the roof's edge."""
    grid = joints(MODULE, 1.02)
    for a, b, raised in ((0.0, 72.0, False), (72.0, 160.0, True), (160.0, LONG, False)):
        low = FLOOR - 0.3 if raised else foot(at(np.linspace(a, b, 40), 0.3))
        facing(m, (a, 0.0), (b, 0.0), low, ROOF, "panel", GREY_PANEL if raised else PANEL, grid, start=a, floor=ROOF - 12 * 1.02)
    for s in np.arange(9.15, LONG, 18.3):
        m.block(at(s, 0.14), ALONG, 0.34, 0.26, ROOF - 0.95, ROOF - 0.70, "paint", WHITE)
        m.block(at(s, 0.16), ALONG, 0.26, 0.18, ROOF - 0.965, ROOF - 0.94, "lamp", LAMP)
    for s in (78.0, 154.5):  # fire boxes
        m.block(at(s, 0.12), ALONG, 0.42, 0.24, FLOOR + 1.15, FLOOR + 1.62, "paint", (0.70, 0.05, 0.04))


def shapes():
    """The road on the raised lane, and the paving a step above it between road and building."""
    kerb = [(66.0, INNER), (72.0, 9.9), (87.0, 4.5), (89.0, 4.1), (158.0, 4.1), (160.0, 4.5), (181.0, 10.2), (YARDS[1], INNER)]
    road = [(FEET[0] - 2, INNER), *kerb, (FEET[1] + 2, INNER), (FEET[1] + 2, OUTER), (FEET[0] - 2, OUTER)]
    walk = [(72.0, 0.0), (160.0, 0.0), (160.0, 3.4), (190.0, 3.5), (193.0, 5.0), (193.0, 8.2), (YARDS[1] + 1, INNER - THICK), *kerb[::-1], (66.0, INNER - THICK)]
    return outline(road), outline(walk).buffer(0), kerb


def raised_stop(m):
    """The bus stop: two ramps, the road between them at the height of the lounge, and its walls down to the ground."""
    road, walk, kerb = shapes()
    turn = np.arctan2(ALONG[1], ALONG[0])
    m.flat(road, on_lane, "concrete", PALE_CONCRETE, joints(6.1, 4.15), turn=turn, fine=4.0)
    m.flat(walk, lambda e, n: on_lane(e, n, KERB), "concrete", (0.74, 0.725, 0.69), joints(1.83, 1.83), turn=turn, fine=4.0)
    dense = LineString(kerb).segmentize(2.0)
    line = at(*np.array(dense.coords).T)
    m.wall(line, lambda e, n: on_lane(e, n, -0.05), lambda e, n: on_lane(e, n, KERB), "paint", YELLOW, fine=4.0)
    band = np.concatenate([line, at(*np.array(dense.offset_curve(0.32).coords).T)[::1 if dense.offset_curve(0.32).coords[0][0] > 100 else -1]])
    m.flat(Polygon(band).buffer(0), lambda e, n: on_lane(e, n, KERB + 0.006), "paint", YELLOW, fine=4.0)
    for s in np.arange(FEET[0] + 6.0, FEET[1] - 4.0, 12.0):
        m.flat(patch(s, 13.93, s + 3.05, 14.07), lambda e, n: on_lane(e, n, 0.006), "paint", (0.86, 0.86, 0.84), fine=4.0)
    parapets(m, walk)
    canopy(m)


def parapets(m, walk):
    stone, size = (0.70, 0.685, 0.65), joints(6.1, 0.0)
    top = lambda e, n: lane(own(e, n)[0]) + PARAPET  # noqa: E731
    for a, b, face, side in ((FEET[0], FEET[1], OUTER, 1), (FEET[0], YARDS[0], INNER, -1), (YARDS[1], FEET[1], INNER, -1)):
        far = face + side * THICK
        run = np.arange(a, b + 1.0, 4.0)
        run = np.append(run[run < b - 0.5], b)
        ground = foot(at(run, far + side * 0.5))
        ahead, back = at(run, face), at(run, far)
        # the wall towards the road looks to -y on the outer side and to +y on the inner one
        m.wall(ahead[::-1] if side > 0 else ahead, lambda e, n: on_lane(e, n, -0.1), top, "concrete", stone, size, fine=4.0)
        m.wall(back if side > 0 else back[::-1], ground, top, "concrete", stone, size, fine=4.0)
        m.flat(patch(a, min(face, far), b, max(face, far)), top, "concrete", (0.74, 0.725, 0.69), size, turn=np.arctan2(ALONG[1], ALONG[0]), fine=4.0)
        for s, way in ((a, -1), (b, 1)):
            y0, y1 = sorted((face, far))
            ways = (y0, y1) if way < 0 else (y1, y0)
            facing(m, (s, ways[0]), (s, ways[1]), ground, top, "concrete", stone)
    # the yards between the ramps and the building end at the platform
    for spots in ([(66.0, INNER - THICK), (72.0, 0.0)], [(160.0, 0.0), (160.0, 3.4), (190.0, 3.5), (193.0, 5.0), (193.0, 8.2), (YARDS[1] + 1, INNER - THICK)]):
        line = at(*np.array(spots).T)
        m.wall(line, foot(line), lambda e, n: on_lane(e, n, KERB), "concrete", stone, size, fine=4.0)
        inwards = LineString(spots).offset_curve(0.15)
        rail(m, np.array(inwards.coords), lambda e, n: on_lane(e, n, KERB))


def canopy(m):
    """A flat metal roof over the kerb that hangs on rods from the wall."""
    a, b, wide = CANOPY
    middle, turn = at((a + b) / 2, wide / 2), np.arctan2(ALONG[1], ALONG[0])
    rim = patch(a, 0.02, b, wide)
    m.round(rim, UNDER, OVER - 0.05, "panel", (0.58, 0.585, 0.59), joints(MODULE, 0.0))
    m.block(at((a + b) / 2, wide - 0.10), ALONG, b - a + 0.16, 0.36, OVER - 0.05, OVER + 0.05, "paint", WHITE)
    for s in (a + 0.1, b - 0.1):
        m.block(at(s, wide / 2), OUT, wide, 0.36, OVER - 0.05, OVER + 0.05, "paint", WHITE)
    m.flat(patch(a, 0.02, b, wide), OVER - 0.06, "membrane", (0.76, 0.76, 0.745), joints(MODULE * 2, 0.0), turn=turn)
    m.flat(rim, UNDER, "panel", (0.33, 0.335, 0.34), joints(MODULE, 1.42), down=True, turn=turn)
    for s in np.arange(a + 3.2, b, MODULE * 2):
        for y in (1.6, 4.4):
            m.block(at(s, y), ALONG, 1.5, 0.14, UNDER - 0.012, UNDER + 0.02, "lamp", LAMP)
    for s in np.arange(a + 4.55, b, MODULE * 3):
        for side in (-0.16, 0.16):
            m.bar((*at(s + side, wide - 0.75), OVER + 0.10), (*at(s + side, 0.12), OVER + 1.62), 0.030, "steel", STEEL, 8, caps=False)
        for y, z in ((0.10, OVER + 1.62), (wide - 0.75, OVER + 0.10)):
            p = np.r_[at(s, y), z]
            m.bar(p - np.r_[ALONG, 0.0] * 0.24, p + np.r_[ALONG, 0.0] * 0.24, 0.10, "steel", (0.45, 0.46, 0.47), 12)
    return middle


def yards(m):
    """Machines behind screens at the foot of the wall, and the stairs at the south-eastern end."""
    for s0, s1, y1 in ((195.5, 207.0, 7.0), (39.0, 59.0, 6.4)):
        ground = float(terrain(at((s0 + s1) / 2, 3.0))[0])
        line = [(s0, 0.25), (s0, y1), (s1, y1), (s1, 0.25)]
        for (a, b) in zip(line[:-1], line[1:]):
            for flip in (False, True):
                p, q = (b, a) if flip else (a, b)
                facing(m, p, q, ground - 0.3, ground + 2.6, "panel", LIGHT_GREY, joints(1.2, 0.0))
            for k in np.linspace(0, 1, 5):
                m.block(at(*(np.array(a) + (np.array(b) - a) * k)), ALONG, 0.12, 0.12, ground - 0.3, ground + 2.7, "steel", STEEL)
        for k in range(int((s1 - s0) / 5.6)):
            s = s0 + 3.0 + k * 5.4
            m.block(at(s, 3.3), ALONG, 3.4, 2.1, ground + 0.15, ground + 2.15, "panel", (0.34, 0.42, 0.36) if k % 2 == 0 else LIGHT_GREY, joints(0.85, 0.0))
            m.turned(at(s + 0.8, 3.3), [(0.5, ground + 2.15), (0.5, ground + 2.4), (0.05, ground + 2.4)], "dark", (0.1, 0.1, 0.1), 14)
    stairs(m)


def stairs(m):
    """From a door at the height of the lounge along the end wall down to the ground."""
    ground = float(terrain(at(LONG + 1.0, -2.5))[0])
    high, wide, first, last = FLOOR, 1.5, -9.6, -3.2
    m.block(at(LONG + 0.05, -10.4), OUT, 1.1, 0.12, FLOOR, FLOOR + 2.2, "paint", (0.45, 0.46, 0.47))
    m.block(at(LONG + 0.1 + wide / 2, -10.4), OUT, 1.6, wide, high - 0.12, high, "steel", (0.50, 0.51, 0.52))
    count = 22
    for k in range(count):
        y, z = first + (last - first) * (k + 0.5) / count, high - (high - ground) * (k + 1) / (count + 1)
        m.block(at(LONG + 0.1 + wide / 2, y), OUT, 0.30, wide, z - 0.045, z, "steel", (0.50, 0.51, 0.52))
    for x in (0.12, wide + 0.08):
        p, q = at(LONG + x, first), at(LONG + x, last)
        for dz, r in ((-0.10, 0.07), (0.95, 0.022), (0.50, 0.014)):
            m.bar((*p, high + dz), (*q, ground + 0.15 + dz), r, "steel", STEEL, 8)
        for k in np.linspace(0, 1, 6):
            z = high + (ground + 0.15 - high) * k
            m.bar((*(p + (q - p) * k), z - 0.1), (*(p + (q - p) * k), z + 0.95), 0.022, "steel", STEEL, 6, caps=False)
    for x, y in ((wide + 0.08, -11.2), (wide + 0.08, -9.6), (0.2, -11.2)):
        m.bar((*at(LONG + x, y), ground - 0.2), (*at(LONG + x, y), high + 0.95), 0.045, "steel", STEEL, 8)
    m.bar((*at(LONG + wide + 0.08, -11.2), high + 0.95), (*at(LONG + wide + 0.08, -9.6), high + 0.95), 0.022, "steel", STEEL, 8)


def around(m):
    """What stands beyond the south-eastern end, and the island on the taxiway that is painted green."""
    level = lambda p: float(terrain(p)[0])  # noqa: E731
    # an office on wheels with a container beside it, and a shed
    p = at(320.2, -33.0)
    z = level(p)
    m.prism(patch(318.4, -43.0, 322.0, -23.0), z + 0.55, z + 3.75, "panel", (0.83, 0.82, 0.78), joints(1.22, 0.0), top=("membrane", (0.74, 0.74, 0.72)), bottom=True)
    m.prism(patch(318.6, -42.8, 321.8, -23.2), z - 0.2, z + 0.55, "dark", (0.16, 0.16, 0.16))
    for y in np.arange(-40.5, -24.0, 4.0):
        facing(m, (318.38, y), (318.38, y + 1.3), z + 1.6, z + 2.7, "glazing", (0.35, 0.40, 0.42), joints(0.65, 1.1))
    q = at(320.2, -16.5)
    m.prism(patch(319.0, -20.0, 321.5, -13.9), level(q) - 0.1, level(q) + 2.6, "panel", (0.32, 0.40, 0.50), joints(0.3, 0.0))
    r = at(322.0, 2.0)
    m.prism(patch(318.6, -5.6, 326.4, 9.6), level(r) - 0.4, level(r) + 3.6, "panel", (0.76, 0.75, 0.71), joints(0.9, 0.0), top=("seam", (0.66, 0.67, 0.66), joints(0.6, 0.0)))
    facing(m, (318.57, -1.0), (318.57, 3.6), level(r) - 0.1, level(r) + 3.0, "panel", (0.55, 0.56, 0.57), joints(0.0, 0.5))
    # a closed container by the ramp's end
    c = at(255.0, -3.0)
    m.prism(patch(252.6, -7.6, 255.1, -1.5), level(c) - 0.1, level(c) + 2.6, "panel", (0.84, 0.84, 0.81), joints(0.3, 0.0))


def island():
    """The outline of the painted island on the taxiway, as places."""
    return outline([(74, 26), (72, 32), (67, 38), (58, 47), (49, 54), (40, 59.2), (141, 59.2), (131, 53), (122, 45), (115.5, 36), (112, 30), (110, 26)])


def models():
    m = Big("satellite")
    gate_side(m)
    bus_side(m)
    ends(m)
    below(m)
    roof(m)
    raised_stop(m)
    yards(m)
    around(m)
    return [m]


__all__ = ["BLACK", "CONCRETE", "Point", "at", "island", "json", "lane", "models", "own", "unit"]
