"""The building site of the new concourse A: bare soil behind a fence, foundations, the first steel, cranes and machines.

The outline is the new concourse as the airport's map announces it for July 2028. What stands inside is a guess at a site one year after the
old concourse came down; nothing here is measured. tools/vehicles/place_vehicles.py keeps the ramp's own vehicles out of `AREA`.
"""
import numpy as np
from big import Big, joints, unit
from frame import BLACK, DARK_GREY, GREY, LIGHT_GREY, PALE, WHITE, YELLOW, terrain
from shapely.geometry import LineString, Point, Polygon

# from the terminal's north end along the neck to the long wing, which lies across it
NEW = Polygon([(604.2, 1197.9), (857.2, 1123.5), (809.0, 969.7), (830.2, 962.9), (818.9, 926.4), (749.4, 902.5), (772.9, 970.1), (766.1, 972.4),
               (793.6, 1061.2), (771.1, 1106.8), (592.9, 1163.2)])
AREA = NEW.buffer(9.0, join_style="mitre").intersection(Polygon([(560, 1240), (900, 1240), (900, 975), (822, 951), (766, 936), (700, 1060), (560, 1100)]))
SOIL, GRAVEL, CLAY = (0.52, 0.42, 0.32), (0.60, 0.57, 0.52), (0.47, 0.31, 0.21)
PRIMER = (0.44, 0.22, 0.17)
SCREEN = (0.12, 0.27, 0.21)
CAT, KOBE, ORANGE = (0.92, 0.66, 0.09), (0.16, 0.42, 0.62), (0.88, 0.36, 0.10)
RAW = (0.72, 0.70, 0.66)


def z(p):
    return float(terrain(p)[0])


class Way:
    """Axes of a wing: along it, across it, from a corner."""

    def __init__(self, corner, along):
        self.corner, self.along = np.asarray(corner, float), unit(np.asarray(along, float))
        self.across = np.array([-self.along[1], self.along[0]])

    def at(self, a, b):
        return self.corner + self.along * a + self.across * b


WING = Way((592.9, 1163.2), (178.2, -56.4))
NECK = Way((766.1, 972.4), (27.5, 88.8))


def fence(m):
    ring = np.array(AREA.exterior.coords)
    ring = ring if AREA.exterior.is_ccw else ring[::-1]
    line = LineString(ring)
    spots = np.array([line.interpolate(d).coords[0] for d in np.arange(0, line.length, 3.05)])
    foot = terrain(spots)
    for k in range(len(spots)):
        a, b, za, zb = spots[k - 1], spots[k], foot[k - 1], foot[k]
        way = unit(b - a)
        if np.linalg.norm(b - a) > 4.5:
            continue
        for p, q in ((a, b), (b, a)):  # both sides of the cloth
            m.wall([p, q], lambda e, n, h=min(za, zb): h + 0.1, max(za, zb) + 2.45, "panel", SCREEN, joints(3.05, 0.0), fine=9.0)
        m.bar((*a, za), (*a, za + 2.6), 0.04, "steel", GREY, 6, fine=9.0)
        m.block((a + b) / 2 + np.array([way[1], -way[0]]) * 0.75, way, 2.95, 0.56, (za + zb) / 2 - 0.05, (za + zb) / 2 + 0.22, "concrete", RAW, fine=9.0)
        m.block((a + b) / 2 + np.array([way[1], -way[0]]) * 0.75, way, 2.95, 0.22, (za + zb) / 2 + 0.22, (za + zb) / 2 + 0.81,
                "concrete", RAW if k % 6 else ORANGE, fine=9.0)


def foundations(m, rng):
    """Pads of concrete in the column grid, with starter bars; the slab of the ramp level is poured in the eastern half of the wing."""
    for i, a in enumerate(np.arange(6.0, 178.0, 9.1)):
        for b in (4.0, 14.0, 23.0, 32.5):
            p = WING.at(a, b)
            if not NEW.buffer(-2).contains(Point(p)):
                continue
            h = z(p) + 0.12
            if i < 12:
                m.block(p, WING.along, 2.4, 2.4, h - 0.3, h + 0.35, "concrete", RAW, fine=9.0)
                if rng.random() < 0.75:
                    for s in ((-0.4, -0.4), (0.4, -0.4), (0.4, 0.4), (-0.4, 0.4)):
                        q = p + WING.along * s[0] + WING.across * s[1]
                        m.bar((*q, h + 0.3), (*q, h + 1.5), 0.03, "paint", (0.35, 0.22, 0.16), 5, caps=False, fine=9.0)
            else:
                m.block(p, WING.along, 0.75, 0.75, h, h + 4.2, "concrete", RAW, joints(0.0, 1.4), fine=9.0)
    corners = [WING.at(a, b) for a, b in ((112.0, 1.0), (178.0, 1.0), (178.0, 35.5), (112.0, 35.5))]
    slab = Polygon(corners).intersection(NEW)
    top = max(z(p) for p in corners) + 0.25
    m.prism(slab, top - 0.9, top, "concrete", RAW, joints(9.1, 9.5), turn=np.arctan2(WING.along[1], WING.along[0]), fine=6.0)


def steel(m, rng):
    """The frame of the neck next to the terminal: three floors of columns and beams, with metal decking on the first bays."""
    base = z(NECK.at(20.0, -12.0)) + 0.15
    floors = (base + 4.6, base + 10.6, base + 15.0)
    rows, lines = np.arange(2.0, 78.0, 9.1), (-3.0, -13.0, -24.0, -35.0)
    done = lambda a, floor: a < (78, 60, 32)[floor]  # noqa: E731
    for i, a in enumerate(rows):
        for b in lines:
            top = max([floors[k] for k in range(3) if done(a, k)] + [base + 1.0])
            m.block(NECK.at(a, b), NECK.along, 0.36, 0.36, base - 0.3, top + 0.3, "paint", PRIMER, bottom=False, fine=9.0)
            m.block(NECK.at(a, b), NECK.along, 1.5, 1.5, base - 0.3, base + 0.25, "concrete", RAW, fine=9.0)
        for k, h in enumerate(floors):
            if done(a, k):
                m.block(NECK.at(a, (lines[0] + lines[-1]) / 2), NECK.across, lines[0] - lines[-1], 0.24, h - 0.55, h, "paint", PRIMER, fine=9.0)
                if i and done(a, k):
                    for b in np.linspace(lines[0], lines[-1], 10):
                        m.block(NECK.at(a - 4.55, b), NECK.along, 9.0, 0.18, h - 0.42, h, "paint", PRIMER, fine=9.0)
        if i and i % 3 == 0:  # braces
            for k in range(2):
                if done(a, k):
                    low = base if k == 0 else floors[0]
                    m.bar((*NECK.at(a, lines[0]), low), (*NECK.at(a, lines[1]), floors[k] - 0.3), 0.09, "paint", PRIMER, 8, fine=9.0)
    for k, reach in ((0, 47.5), (1, 20.2)):
        shape = Polygon([NECK.at(a, b) for a, b in ((2.0, -2.6), (reach, -2.6), (reach, -35.4), (2.0, -35.4))])
        m.flat(shape, floors[k] + 0.02, "seam", (0.62, 0.64, 0.66), joints(0.3), fine=6.0, turn=np.arctan2(NECK.along[1], NECK.along[0]))
        m.flat(shape, floors[k] - 0.01, "seam", (0.55, 0.57, 0.59), joints(0.3), down=True, fine=6.0)
        for s, line in enumerate(((2.0, -2.8), (reach, -2.8), (reach, -35.2), (2.0, -35.2))):
            after = ((reach, -2.8), (reach, -35.2), (2.0, -35.2), (2.0, -2.8))[s]
            p, q = NECK.at(*line), NECK.at(*after)
            for h in (0.55, 1.05):  # a cable for safety, with yellow posts
                m.bar((*p, floors[k] + h), (*q, floors[k] + h), 0.02, "paint", YELLOW, 5, caps=False, fine=20.0)
            for d in np.arange(0, np.linalg.norm(q - p), 3.0):
                m.bar((*(p + unit(q - p) * d), floors[k]), (*(p + unit(q - p) * d), floors[k] + 1.1), 0.025, "paint", YELLOW, 5, fine=9.0)


def tracks(m, p, way, long, wide, high, gauge):
    side = np.array([-way[1], way[0]])
    for s in (-1, 1):
        q = p + side * gauge / 2 * s
        h = z(p) + 0.1
        m.block(q, way, long, wide, h, h + high, "dark", (0.15, 0.14, 0.13), fine=9.0)
        m.block(q, way, long * 0.8, wide + 0.06, h + high * 0.25, h + high * 0.75, "paint", DARK_GREY, fine=9.0)


def crane(m, p, heading, boom, lean, color):
    """A crawler crane with a lattice boom, its hook over the place where it works."""
    way = np.array([np.sin(np.radians(heading)), np.cos(np.radians(heading))])
    side = np.array([way[1], -way[0]])
    p = np.asarray(p, float)
    tracks(m, p, way, 8.6, 1.2, 1.35, 6.2)
    h = z(p) + 1.5
    m.block(p, way, 9.0, 3.3, h, h + 0.6, "paint", DARK_GREY, fine=9.0)
    m.block(p - way * 2.4, way, 6.4, 3.4, h + 0.6, h + 3.0, "panel", color, joints(1.6, 0.0), fine=9.0)
    m.block(p - way * 6.0, way, 1.6, 5.4, h + 0.5, h + 3.4, "paint", BLACK, fine=9.0)
    m.block(p + way * 2.2 - side * 1.9, way, 1.8, 1.2, h + 0.9, h + 3.0, "glazing", (0.7, 0.8, 0.8), joints(0.9, 2.1), fine=9.0)
    foot, tip = np.r_[p + way * 2.6, h + 1.0], np.r_[p + way * (2.6 + boom * np.sin(np.radians(lean))), h + 1.0 + boom * np.cos(np.radians(lean))]
    axis, across = unit(tip - foot), np.r_[side, 0.0]
    up = np.cross(across, axis)
    count = int(boom / 3.0)
    wide = lambda t: 1.0 * min(1.0, t * 9.0 + 0.25, (1 - t) * 9.0 + 0.25)  # noqa: E731
    ring = lambda t: [foot + axis * boom * t + (across * a + up * b) * wide(t) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]  # noqa: E731
    before = ring(0.0)
    for k in range(1, count + 1):
        now = ring(k / count)
        for c in range(4):
            m.bar(before[c], now[c], 0.075, "paint", color, 5, caps=False, fine=20.0)
            m.bar(before[c], now[(c + 1) % 4], 0.04, "paint", color, 4, caps=False, fine=20.0)
        before = now
    mast = np.r_[p - way * 3.0, h + 9.0]
    for s in (-1.2, 1.2):
        m.bar(np.r_[p - way * 0.5 + side * s, h + 2.8], mast, 0.10, "paint", color, 6, fine=20.0)
        m.bar(mast, tip, 0.03, "dark", BLACK, 4, caps=False, fine=40.0)
        m.bar(mast, np.r_[p - way * 6.0 + side * s, h + 3.2], 0.05, "dark", BLACK, 4, caps=False, fine=20.0)
    hook = np.r_[tip[:2], z(tip[:2]) + 9.0]
    m.bar(tip, hook, 0.03, "dark", BLACK, 4, caps=False, fine=40.0)
    m.block(tip[:2], way, 0.7, 0.35, hook[2] - 1.4, hook[2], "paint", YELLOW, fine=9.0)
    m.block(tip[:2], way, 0.5, 0.5, tip[2] + 0.2, tip[2] + 1.0, "paint", ORANGE, fine=9.0)


def digger(m, p, heading, swing):
    """An excavator with its bucket on the ground."""
    p = np.asarray(p, float)
    way = np.array([np.sin(np.radians(heading)), np.cos(np.radians(heading))])
    tracks(m, p, way, 4.6, 0.65, 0.95, 2.6)
    turn = np.radians(heading + swing)
    ahead, side = np.array([np.sin(turn), np.cos(turn)]), np.array([np.cos(turn), -np.sin(turn)])
    h = z(p) + 1.15
    m.block(p - ahead * 0.7, ahead, 4.4, 2.8, h, h + 1.25, "paint", CAT, fine=9.0)
    m.block(p - ahead * 2.6, ahead, 0.9, 2.8, h + 0.05, h + 1.5, "paint", DARK_GREY, fine=9.0)
    m.block(p + ahead * 0.55 - side * 0.85, ahead, 1.7, 1.05, h + 0.6, h + 2.1, "glazing", (0.6, 0.7, 0.7), joints(0.8, 1.5), fine=9.0)
    m.block(p + ahead * 0.55 - side * 0.85, ahead, 1.8, 1.15, h + 2.1, h + 2.2, "paint", CAT, fine=9.0)
    points = [np.r_[p + ahead * 1.3 + side * 0.2, h + 0.9], np.r_[p + ahead * 4.2 + side * 0.2, h + 4.1], np.r_[p + ahead * 6.6 + side * 0.2, h + 3.3],
              np.r_[p + ahead * 7.4 + side * 0.2, h + 0.3]]
    for a, b, r in zip(points[:-1], points[1:], (0.28, 0.24, 0.18)):
        m.bar(a, b, r, "paint", CAT, 6, fine=9.0)
    m.bar(np.r_[p + ahead * 1.9 + side * 0.2, h + 0.4], np.r_[p + ahead * 3.6 + side * 0.2, h + 3.1], 0.09, "steel", LIGHT_GREY, 8, fine=9.0)
    m.block(p + ahead * 7.3 + side * 0.2, ahead, 1.0, 1.2, h - 0.9, h + 0.35, "paint", DARK_GREY, fine=9.0)


def truck(m, p, heading, color, mixer=False):
    """A tipper with three axles, or a concrete mixer."""
    p = np.asarray(p, float)
    way = np.array([np.sin(np.radians(heading)), np.cos(np.radians(heading))])
    side = np.array([way[1], -way[0]])
    h = z(p) + 0.1
    m.block(p, way, 8.4, 1.0, h + 0.75, h + 1.05, "paint", BLACK, fine=9.0)
    m.block(p + way * 3.2, way, 1.9, 2.35, h + 0.7, h + 2.75, "paint", color, fine=9.0)
    m.block(p + way * 3.35, way, 1.66, 2.38, h + 1.75, h + 2.5, "dark", (0.05, 0.06, 0.07), fine=9.0)
    m.block(p + way * 4.7, way, 1.3, 2.0, h + 0.65, h + 1.75, "paint", color, fine=9.0)
    for d in (4.4, -1.6, -3.0):
        for s in (-1.0, 1.0):
            q = p + way * d + side * s
            m.bar(np.r_[q - side * 0.17, h + 0.52], np.r_[q + side * 0.17, h + 0.52], 0.52, "dark", (0.08, 0.08, 0.08), 16, fine=9.0)
    if mixer:
        a, b = np.r_[p + way * 1.7, h + 1.9], np.r_[p - way * 3.4, h + 2.9]
        middle = (a * 0.6 + b * 0.4)
        m.bar(a, middle, 0.7, "paint", WHITE, 18, other=1.2, fine=9.0)
        m.bar(middle, b, 1.2, "paint", color, 18, other=0.5, fine=9.0)
        m.block(p - way * 3.9, way, 0.9, 1.2, h + 2.6, h + 3.6, "paint", GREY, fine=9.0)
    else:
        m.block(p - way * 1.3, way, 5.4, 2.4, h + 1.05, h + 2.55, "panel", color, joints(0.9, 0.0), fine=9.0)
        m.turned(p - way * 1.3, [(1.15, h + 2.5), (0.5, h + 2.85), (0.05, h + 2.95)], "soil", SOIL, 10, fine=9.0)


def yard(m, rng):
    """Offices, containers, stacks and heaps of gravel."""
    office = Way(NECK.at(52.0, 10.0), NECK.along)
    for k in range(4):
        p = WING.at(20.0 + 14.5 * k, 41.0)
        if AREA.contains(Point(p)):
            h = z(p) + 0.15
            m.block(p, WING.along, 12.6, 3.0, h + 0.5, h + 3.2, "fins", PALE if k % 2 else WHITE, joints(0.3), fine=9.0)
            m.block(p, WING.along, 12.8, 3.2, h + 3.2, h + 3.32, "paint", GREY, fine=9.0)
            for d in (-4.0, 0.0, 4.0):
                m.block(p + WING.along * d - WING.across * 1.52, WING.along, 1.3, 0.06, h + 1.5, h + 2.5, "dark", (0.05, 0.06, 0.07), fine=9.0)
    colours = ((0.14, 0.27, 0.46), ORANGE, (0.38, 0.13, 0.11), (0.62, 0.64, 0.63), (0.16, 0.32, 0.24))
    for k in range(9):
        p = office.at(3.4 * (k % 5) + 4.0, -0.5) if k < 5 else office.at(3.4 * (k - 5) + 4.0, -0.5)
        if AREA.buffer(-1.0).contains(Point(p)):
            h = z(p) + 0.12 + (2.62 if k >= 5 else 0.0)
            m.block(p, office.across, 6.06, 2.44, h, h + 2.59, "fins", colours[k % 5], joints(0.27), fine=9.0)
    for a, b, r in ((60.0, 18.0, 7.0), (72.0, 26.0, 5.0), (30.0, 9.0, 4.4), (101.0, 28.0, 5.6)):
        p = WING.at(a, b)
        h = z(p)
        outline = [(r, h), (r * 0.86, h + r * 0.12), (r * 0.45, h + r * 0.40), (r * 0.14, h + r * 0.56), (0.05, h + r * 0.58)]
        m.turned(p, outline, "soil", GRAVEL if r != 7.0 else CLAY, 26, fine=2.0)
    for k in range(14):  # bundles of bars, beams and boards
        p = WING.at(rng.uniform(8, 105), rng.uniform(6, 34)) if k < 8 else NECK.at(rng.uniform(62, 84), rng.uniform(-34, -4))
        if not NEW.buffer(-4).contains(Point(p)):
            continue
        way, h = unit(rng.normal(size=2) * 0.2 + WING.along), z(p) + 0.12
        color = (PRIMER, (0.36, 0.24, 0.18), (0.70, 0.56, 0.36))[k % 3]
        for s in range(3):
            m.block(p + np.array([-way[1], way[0]]) * s * 0.75, way, rng.uniform(6, 11), 0.6, h + 0.12, h + rng.uniform(0.35, 0.8), "paint", color, fine=9.0)


def models():
    rng = np.random.default_rng(41)
    m = Big("site")
    raised = lambda e, n: terrain(np.stack([np.atleast_1d(e), np.atleast_1d(n)], -1)) + 0.10  # noqa: E731
    m.flat(AREA, raised, "soil", SOIL, fine=4.0)
    fence(m)
    foundations(m, rng)
    steel(m, rng)
    crane(m, NECK.at(40.0, 11.0) + NECK.across * -1.0, 212.0, 52.0, 34.0, (0.80, 0.16, 0.12))
    crane(m, WING.at(95.0, 18.0), 330.0, 46.0, 40.0, KOBE)
    digger(m, WING.at(52.0, 25.0), 200.0, 60.0)
    digger(m, WING.at(22.0, 19.0), 20.0, -40.0)
    digger(m, WING.at(80.0, 12.0), 100.0, 25.0)
    truck(m, WING.at(47.0, 16.5), 120.0, WHITE)
    truck(m, WING.at(33.0, 27.0), 290.0, (0.60, 0.14, 0.10))
    truck(m, WING.at(107.0, 7.0), 110.0, (0.85, 0.84, 0.80), mixer=True)
    truck(m, WING.at(108.5, 24.0), 100.0, (0.13, 0.30, 0.52), mixer=True)
    yard(m, rng)
    return [m]


__all__ = ["AREA", "NEW", "models"]
