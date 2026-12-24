"""The bus between Concourse C and the satellite: a COBUS 2700S, 11.99 m long, 2.69 m wide and 3.10 m high, axles 5.79 m apart.

Length, width, height and axles are the maker's. Everything else is drawn after the general look of these apron buses: two double doors
on each side between the axles, a level floor just above the ground, the driver alone behind a wide windscreen.
The door leaves are a model of their own, because they move.
"""
import numpy as np
from shapely.ops import unary_union

from fittings import *  # noqa: F403
from bench import Model, Raw, loft

FRONT, REAR, HALF = 5.995, -5.995, 1.345
BEND = 5.20                    # here the sides begin to curve into the front
FRONT_AXLE, REAR_AXLE = 3.05, -2.74
WHEEL, ARCH = 0.44, 0.545
SKIRT, FLOOR, WAIST, BROW, EAVE, TOP = 0.27, 0.345, 0.99, 2.50, 2.80, 2.955
SKIN = 0.035
DOORS = ((0.67, 2.31), (-2.01, -0.37))
DOOR_LOW, DOOR_HIGH = 0.31, 2.47
WHITE_PAINT = (1, 1, 1)
INSIDE = (0.50, 0.51, 0.52)
DASH = (0.05, 0.052, 0.056)
YELLOW_BAR = (0.85, 0.55, 0.02)
POWER = 3.3


def rake(z):
    """How far the front leans back at a height."""
    return 0.0 if z <= WAIST else 0.21 * ((z - WAIST) / (EAVE - WAIST)) ** 1.25


def front_at(x, z=0.0):
    """A point of the front and the way it looks."""
    a, b = HALF, FRONT - BEND
    y = b * (1 - (abs(x) / a) ** POWER) ** (1 / POWER)
    way = np.array([math.copysign(abs(x) ** (POWER - 1) / a ** POWER, x), y ** (POWER - 1) / b ** POWER, 0.0])
    return (x, BEND + y - rake(z), z), tuple(way / np.linalg.norm(way))


def front_line(reach=1.0, count=13):
    """The front seen from above, from left to right. `reach` below 1 leaves the corners out."""
    a, b = HALF, FRONT - BEND
    out = []
    for k in range(-count, count + 1):
        t = k / count * math.pi / 2 * reach
        out.append((math.copysign(a * abs(math.sin(t)) ** (2 / POWER), t), BEND + b * abs(math.cos(t)) ** (2 / POWER)))
    return out


def rear_line(count=5, radius=0.17):
    """The rear seen from above, from right to left."""
    turn = [math.pi / 2 * k / count for k in range(count + 1)]
    right = [(HALF - radius + math.cos(t) * radius, REAR + radius - math.sin(t) * radius) for t in turn]
    return right + [(-x, y) for x, y in reversed(right)]


def curtain(line, levels, thick, out=0.0):
    """A wall along a line seen from above. A level is a height and how far the wall stands back there."""
    line = np.array(line, float)
    step = np.gradient(line, axis=0)
    way = np.stack([-step[:, 1], step[:, 0]], 1) / np.linalg.norm(step, axis=1)[:, None]
    n, k = len(line), len(levels)
    points = []
    for inward in (-out, thick):
        flat = line - way * inward
        for z, back in levels:
            points += [(x, y - back, z) for x, y in flat]
    outer = lambda i, j: j * n + i  # noqa: E731
    inner = lambda i, j: (k + j) * n + i  # noqa: E731
    faces = []
    for j in range(k - 1):
        for i in range(n - 1):
            faces.append((outer(i, j), outer(i, j + 1), outer(i + 1, j + 1), outer(i + 1, j)))
            faces.append((inner(i, j), inner(i + 1, j), inner(i + 1, j + 1), inner(i, j + 1)))
        faces.append((outer(0, j), inner(0, j), inner(0, j + 1), outer(0, j + 1)))
        faces.append((outer(n - 1, j), outer(n - 1, j + 1), inner(n - 1, j + 1), inner(n - 1, j)))
    for i in range(n - 1):
        faces.append((outer(i, 0), outer(i + 1, 0), inner(i + 1, 0), inner(i, 0)))
        faces.append((outer(i, k - 1), inner(i, k - 1), inner(i + 1, k - 1), outer(i + 1, k - 1)))
    return Raw(points, [list(f) for f in faces])


def levels(z0, z1, count=1, base=None):
    """Heights for `curtain`, leaning back with the front."""
    return [(z0 + (z1 - z0) * k / count, rake(z0 + (z1 - z0) * k / count) if base is None else base) for k in range(count + 1)]


def build():
    return [bus(), door()]


def bus():
    m = Model("cobus", 2048)
    sides(m)
    nose(m)
    tail(m)
    roof(m)
    underneath(m)
    cabin(m)
    driver(m)
    return m


# ---------------------------------------------------------------- the skin

def _panel(y0, y1, z0, z1):
    return rectangle(y0, z0, y1, z1)


def sides(m):
    slope = [(BEND - rake(z), z) for z in np.linspace(WAIST, EAVE, 7)]
    whole = polygon((REAR + 0.17, SKIRT), (BEND, SKIRT), *slope, (REAR + 0.17, EAVE))
    openings = [_panel(y0, y1, SKIRT - 0.01, DOOR_HIGH) for y0, y1 in DOORS]
    arches = [circle(y, WHEEL, ARCH, 7) for y in (FRONT_AXLE, REAR_AXLE)]
    for hole in openings + arches:
        whole = whole.difference(hole)
    band = _panel(-5.02, 5.4, WAIST, BROW)
    # thin gaps between the panels of the skirt
    gaps = [_panel(y - 0.003, y + 0.003, 0.0, WAIST + 0.01) for y in (-5.02, -3.72, 0.15, 3.80, 4.62)]
    lower = whole.intersection(_panel(-7, 7, 0, WAIST - 0.002)).difference(gaps[0])
    for gap in gaps[1:]:
        lower = lower.difference(gap)
    closed = whole.intersection(_panel(-7, -5.023, WAIST + 0.001, BROW))
    upper = whole.intersection(_panel(-7, 7, BROW + 0.002, 4))
    black = whole.intersection(band)
    panes = [(-4.92, -3.62), (-3.52, -2.11), (-0.27, 0.57), (2.41, 3.50), (3.70, None)]
    holes = []
    for y0, y1 in panes:
        if y1 is None:
            shape = polygon((y0, WAIST + 0.06), (BEND - 0.10, WAIST + 0.06), *[(y - 0.10, z) for y, z in slope if WAIST + 0.1 < z < BROW - 0.1],
                            (BEND - rake(BROW - 0.06) - 0.10, BROW - 0.06), (y0, BROW - 0.06))
        else:
            shape = _panel(y0, y1, WAIST + 0.06, BROW - 0.06)
        holes.append(rounded(shape, 0.07))
    for hole in holes:
        black = black.difference(hole)
    for s in (-1, 1):
        x0, x1 = min(s * HALF, s * (HALF - SKIN)), max(s * HALF, s * (HALF - SKIN))
        place = seen(x0)
        for part in (lower, closed, upper):
            m.add(slab(part, SKIN, 0.005, 2), "paint", WHITE_PAINT, place)
        m.add(slab(black, SKIN - 0.004, 0.003, 1), "coat", (0.012, 0.012, 0.014), seen(x0 + (0.002)))
        for hole in holes:
            m.add(slab(hole.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), seen(s * (HALF - 0.012) - 0.003), node="glass")
            m.add(slab(hole.buffer(0.010).difference(hole.buffer(-0.012)), 0.012, 0.004, 1), "rubber", BLACK,
                  seen(s * (HALF - SKIN - 0.004) - 0.006), density=0.4)
        # the upper third of two windows tilts
        for y0, y1 in (panes[0], panes[3]):
            m.bar("coat", BLACK, (s * (HALF - 0.022), y0 + 0.01, 2.02), (s * (HALF - 0.022), y1 - 0.01, 2.02), 0.030, 0.030, 0.004)
            handle(m, (s * (HALF - 0.04), (y0 + y1) / 2 - 0.06, 2.07), (s * (HALF - 0.04), (y0 + y1) / 2 + 0.06, 2.07), (-s, 0, 0), 0.03, 0.006)
        # what lies behind the gaps
        for y in (-5.02, -3.72, 0.15, 3.80, 4.62):
            m.box("dark", SOOT, s * (HALF - SKIN - 0.012), s * (HALF - SKIN - 0.002), y - 0.03, y + 0.03, SKIRT, WAIST, 0.0, density=0.2)
        flaps(m, s)
        for y in (FRONT_AXLE, REAR_AXLE):
            lip = [(s * (HALF + 0.004), a, b) for a, b in arch(y, WHEEL, ARCH - 0.004, 198, -18, 9)]
            m.add(pipe(lip, 0.014, 8), "rubber", BLACK, density=0.5)
            ring = polygon(*arch(y, WHEEL, ARCH + 0.012, 200, -20, 12), *arch(y, WHEEL, ARCH, -20, 200, 12))
            m.add(slab(ring, 0.46, 0.0), "dark", SOOT, side(ring, s * (HALF - 0.50), s * (HALF - 0.04)), density=0.2)
            m.add(slab(circle(y, WHEEL, ARCH + 0.01, 12).intersection(_panel(-7, 7, SKIRT, 2)), 0.01, 0.0), "dark", SOOT, seen(s * (HALF - 0.50) - 0.005), density=0.15)
        # frames of the doors, with the rubber the leaves close on
        for y0, y1 in DOORS:
            frame = _panel(y0, y1, DOOR_LOW, DOOR_HIGH).difference(_panel(y0 + 0.022, y1 - 0.022, DOOR_LOW - 0.1, DOOR_HIGH - 0.022))
            m.add(slab(frame, 0.10, 0.004, 1), "coat", (0.10, 0.10, 0.11), seen(min(s * (HALF - 0.05), s * (HALF - 0.15))))
            m.box("tread", (0.55, 0.55, 0.52), s * (HALF - 0.16), s * (HALF - 0.004), y0, y1, DOOR_LOW - 0.03, DOOR_LOW + 0.012, 0.004)
            m.box("coat", YELLOW_BAR, s * (HALF - 0.20), s * (HALF - 0.162), y0, y1, DOOR_LOW - 0.01, FLOOR + 0.002, 0.003)
            # rail above the doors on which they slide
            m.bar("alloy", LIGHT, (s * (HALF + 0.012), y0 - 0.70, DOOR_HIGH + 0.075), (s * (HALF + 0.012), y1 + 0.70, DOOR_HIGH + 0.075), 0.026, 0.045, 0.006)
        reflector(m, (s * (HALF + 0.001), 0.40, 0.52), (s, 0, 0), 0.10, 0.035, (1.0, 0.45, 0.02), "amber")
        reflector(m, (s * (HALF + 0.001), 4.95, 0.52), (s, 0, 0), 0.10, 0.035, (1.0, 0.45, 0.02), "amber")
        reflector(m, (s * (HALF + 0.001), -5.55, 0.52), (s, 0, 0), 0.10, 0.035)
        m.label("bus_name", (s * (HALF + 0.0005), -3.45, 2.655), (s, 0, 0), 2.10)
        m.label("bus_line", (s * (HALF + 0.0005), 1.62, 2.655), (s, 0, 0), 3.30)
        m.label("unit_bus", (s * (HALF + 0.0005), 4.20, 0.80), (s, 0, 0), 0.42)
        m.label("electric", (s * (HALF + 0.0005), -4.38, 0.80), (s, 0, 0), 0.62)


def flaps(m, s):
    """Service flaps: latches, hinges and vents in the skirt."""
    for y in (-4.85, -3.90, 0.32, 0.0, 4.45, 4.80):
        latch(m, (s * HALF, y, 0.88 if y > -1 else 0.90), (s, 0, 0))
    louvres(m, (s * HALF, -4.37, 0.56), (s, 0, 0), 1.0, 0.36, 9, deep=0.024)
    louvres(m, (s * HALF, -5.40, 1.50), (s, 0, 0), 0.52, 0.80, 18, deep=0.024)
    louvres(m, (s * HALF, -5.40, 0.66), (s, 0, 0), 0.52, 0.34, 8, deep=0.024)
    if s > 0:
        # the socket for charging
        lid = rounded(rectangle(-0.17, -0.20, 0.17, 0.20), 0.03)
        m.add(slab(lid.buffer(0.012).difference(lid), 0.006, 0.002, 1), "rubber", BLACK, facing((HALF - 0.001, 4.20, 0.52), (1, 0, 0)))
        hinge(m, (HALF, 4.375, 0.52), (1, 0, 0), (0, 0, 1), 0.10)


def nose(m):
    line = front_line()
    m.add(curtain(line, levels(0.52, WAIST - 0.002, 1, 0.0), SKIN), "paint", WHITE_PAINT)
    # bumper, a hand's width proud of the mask
    low = [(SKIRT - 0.03, 0.05), (SKIRT, 0.0), (0.47, 0.0), (0.512, 0.035)]
    m.add(curtain(line, low, 0.05, 0.035), "plastic", (0.075, 0.078, 0.085))
    m.add(curtain(line, levels(BROW + 0.002, EAVE, 2), SKIN), "coat", (0.012, 0.012, 0.014))
    # the windscreen between black corners
    m.add(curtain(front_line(0.66, 11), levels(WAIST + 0.05, BROW - 0.03, 6), 0.007, -0.006), "coat", (0, 0, 0), node="glass")
    for s in (-1, 1):
        corner = [p for p in front_line(1.0, 26) if p[0] * s >= abs(front_line(0.66, 11)[0][0]) - 0.03]
        m.add(curtain(corner, levels(WAIST + 0.001, BROW + 0.001, 6), 0.045), "coat", (0.012, 0.012, 0.014))
    m.add(curtain(front_line(0.665, 11), levels(WAIST + 0.001, WAIST + 0.055, 1), 0.03), "rubber", BLACK, density=0.6)
    m.add(curtain(front_line(0.665, 11), levels(BROW - 0.035, BROW + 0.001, 1), 0.03), "rubber", BLACK, density=0.6)
    # the sign above it
    where, way = front_at(0.0, 2.655)
    lean = math.atan2(rake(2.80) - rake(2.51), 0.29)
    m.label("bus_sign", where, (0, math.cos(lean), math.sin(lean)), 1.70, off=0.003)
    for pivot, tip in ((-0.72, -0.16), (0.08, 0.64)):
        at_pivot, at_tip = front_at(pivot, WAIST + 0.03), front_at(tip, WAIST + 0.33)
        a = np.array(at_pivot[0]) + np.array(at_pivot[1]) * 0.03
        b = np.array(at_tip[0]) + np.array(at_tip[1]) * 0.035
        m.add(turned([(0, 0.035), (0.020, 0.035, 0.004), (0.028, 0)], 12), "coat", BLACK, facing(at_pivot[0], at_pivot[1]))
        m.pipe("coat", BLACK, [tuple(a), tuple(b)], 0.010, 6)
        ends = [front_at(tip + d, WAIST + 0.33 + u) for d, u in ((-0.44, -0.22), (0.40, 0.20))]
        ends = [tuple(np.array(p) + np.array(w) * 0.012) for p, w in ends]
        m.bar("rubber", BLACK, ends[0], ends[1], 0.014, 0.022, 0.0, density=0.4)
    for s in (-1, 1):
        # two round lamps and the indicator in a dark hollow
        where, way = front_at(s * 0.99, 0.735)
        with m.frame(facing(where, way)):
            shell = rounded(rectangle(-0.235, -0.105, 0.235, 0.105), 0.08)
            m.add(slab(shell, 0.016, 0.006, 2), "plastic", (0.03, 0.03, 0.034), at(0, 0, -0.004))
        for d, r in ((-0.125, 0.076), (0.035, 0.076)):
            spot, look = front_at(s * (0.99 + d), 0.735)
            lamp(m, tuple(np.array(spot) + np.array(look) * 0.010), look, 2 * r, 2 * r, frame="chrome", frame_color=(0.72, 0.72, 0.73), deep=0.026, round_=True)
        spot, look = front_at(s * 1.165, 0.735)
        lamp(m, tuple(np.array(spot) + np.array(look) * 0.008), look, 0.075, 0.13, "amber", (1.0, 0.45, 0.02), deep=0.022)
        spot, look = front_at(s * 0.88, 0.385)
        lamp(m, tuple(np.array(spot) + np.array(look) * 0.036), look, 0.13, 0.08, deep=0.016)
        # mirrors on arms in front of the corners
        top = (s * 1.27, 5.33, 2.60)
        m.pipe("coat", BLACK, [top, (s * 1.50, 5.66, 2.62, 0.08), (s * 1.565, 5.76, 2.50, 0.06), (s * 1.565, 5.76, 2.36)], 0.020, 10)
        mirror(m, (s * 1.565, 5.76, 2.13), 0.21, 0.40, None, (0, -1, 0))
        mirror(m, (s * 1.565, 5.76, 1.84), 0.21, 0.15, None, (0, -1, 0))
    m.label("bus_type", front_at(0.0, 0.76)[0], (0, 1, 0), 0.60)
    pintle(m, (0, FRONT + 0.03, 0.40), (0, 1, 0), 0.6)


def tail(m):
    line = rear_line()
    m.add(curtain(line, [(0.52, 0.0), (1.43, 0.0)], SKIN), "paint", WHITE_PAINT)
    m.add(curtain(line, [(2.40, 0.0), (EAVE, 0.0)], SKIN), "paint", WHITE_PAINT)
    for s in (-1, 1):
        corner = [p for p in line if p[0] * s > HALF - 0.36]
        inner = (s * (HALF - 0.36), REAR)
        corner = [*corner, inner] if s > 0 else [inner, *corner]
        m.add(curtain(corner, [(1.432, 0.0), (2.398, 0.0)], SKIN), "paint", WHITE_PAINT)
    low = [(SKIRT - 0.02, -0.03), (SKIRT, 0.0), (0.47, 0.0), (0.512, -0.03)]
    m.add(curtain(line, low, 0.05, 0.035), "plastic", (0.075, 0.078, 0.085))
    pane = rounded(rectangle(-HALF + 0.36, 1.43, HALF - 0.36, 2.40), 0.0)
    hole = rounded(rectangle(-HALF + 0.42, 1.49, HALF - 0.42, 2.34), 0.08)
    back = at(0, REAR, 0, (90, 0, 0)) @ at(0, 0, -SKIN)
    m.add(slab(pane.difference(hole), SKIN - 0.003, 0.003, 1), "coat", (0.012, 0.012, 0.014), back)
    m.add(slab(hole.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), at(0, REAR + 0.018, 0, (90, 0, 0)), node="glass")
    # hatch with its vent, and the lamps one above the other
    lid = rounded(rectangle(-0.86, 0.58, 0.86, 1.36), 0.05)
    m.add(slab(lid.buffer(0.007).difference(lid.buffer(-0.001)), 0.004, 0.0), "dark", SOOT, at(0, REAR + 0.001, 0, (90, 0, 0)), density=0.3)
    louvres(m, (0.0, REAR, 0.98), (0, -1, 0), 1.30, 0.50, 12, deep=0.026)
    for x in (-0.60, 0.60):
        hinge(m, (x, REAR, 1.37), (0, -1, 0), (1, 0, 0), 0.12)
        latch(m, (x, REAR, 0.645), (0, -1, 0))
    for s in (-1, 1):
        for z, kind, color in ((1.30, "red", RED), (1.12, "amber", (1.0, 0.45, 0.02)), (0.94, "lamp", (0.95, 0.95, 0.92)), (0.76, "red", RED)):
            lamp(m, (s * 1.04, REAR + 0.002, z), (0, -1, 0), 0.15, 0.15, kind, color, round_=True)
        lamp(m, (s * 0.95, REAR + 0.005, 2.62), (0, -1, 0), 0.24, 0.05, "red", RED, deep=0.02)
    m.label("bus_type", (0, REAR - 0.0005, 2.62), (0, -1, 0), 0.75)
    m.label("unit_bus", (-0.55, REAR - 0.0005, 1.405), (0, -1, 0), 0.30)
    pintle(m, (0, REAR - 0.03, 0.40), (0, -1, 0), 0.7)


def roof(m):
    outline = np.array(front_line(1.0, 12) + rear_line()[1:-1], float)
    middle = np.array([[0.0, 0.0]])
    before, after = np.roll(outline, 1, 0), np.roll(outline, -1, 0)
    step = after - before
    way = np.stack([-step[:, 1], step[:, 0]], 1) / np.linalg.norm(step, axis=1)[:, None]
    forward = np.clip((outline[:, 1] - BEND + 0.6) / 0.6, 0, 1)
    rings = []
    for z, inset in ((EAVE + 0.001, 0.0), (EAVE + 0.045, 0.010), (EAVE + 0.085, 0.040), (EAVE + 0.118, 0.095), (EAVE + 0.142, 0.20), (TOP, 0.42)):
        flat = outline - way * inset
        rings.append([(x, y - rake(EAVE) * f, z) for (x, y), f in zip(flat, forward)])
    del middle
    m.add(loft([list(reversed(r)) for r in rings]), "paint", WHITE_PAINT, density=0.6)
    # cooling for the passengers, the batteries, two hatches
    for y, long, wide, high in ((1.55, 2.30, 1.80, 0.145), (-3.70, 2.60, 1.90, 0.12)):
        m.add(slab(rounded(rectangle(-wide / 2, -long / 2, wide / 2, long / 2), 0.14), high, 0.05, 3), "plastic", (0.70, 0.71, 0.71), at(0, y, TOP - 0.002))
    for y in (1.05, 2.05):
        for x in (-0.42, 0.42):
            m.add(turned([(0.25, 0.012), (0.25, 0.022, 0.004), (0.22, 0.022), (0.22, 0.0)], 28), "plastic", BLACK, at(x, y, TOP + 0.140))
            m.add(slab(circle(0, 0, 0.222, 14), 0.004, 0.0), "dark", SOOT, at(x, y, TOP + 0.142), density=0.3)
            for r in (0.06, 0.12, 0.18):
                m.add(turned([(r, 0.008), (r + 0.006, 0.008), (r + 0.006, 0), (r, 0)], 24), "coat", BLACK, at(x, y, TOP + 0.150), density=0.3)
            for turn in (0, 60, 120):
                m.add(block(0.44, 0.008, 0.006, 0.0), "coat", BLACK, at(x, y, TOP + 0.156, (0, 0, turn)), density=0.3)
    louvres(m, (0, -2.398, TOP + 0.06), (0, 1, 0), 1.40, 0.07, 3, "plastic", (0.6, 0.61, 0.61))
    for y in (-0.55, 3.55):
        m.add(slab(rounded(rectangle(-0.38, -0.38, 0.38, 0.38), 0.06), 0.045, 0.016, 3), "plastic", (0.80, 0.81, 0.80), at(0, y, TOP - 0.002))
        handle(m, (-0.10, y - 0.33, TOP + 0.043), (0.10, y - 0.33, TOP + 0.043), (0, 0, 1), 0.03, 0.007)
    beacon(m, (0.0, 4.75, TOP - 0.002), 0.075, 0.13)
    beacon(m, (0.0, -5.35, TOP - 0.002), 0.075, 0.13)


def underneath(m):
    m.box("dark", SOOT, -HALF + 0.53, HALF - 0.53, REAR + 0.15, 5.6, SKIRT, FLOOR - 0.03, 0.0, density=0.15)
    for y0, y1 in ((REAR + 0.15, REAR_AXLE - 0.56), (REAR_AXLE + 0.56, FRONT_AXLE - 0.56), (FRONT_AXLE + 0.56, 5.35)):
        for s in (-1, 1):
            m.box("dark", SOOT, s * (HALF - 0.54), s * (HALF - 0.05), y0, y1, SKIRT + 0.01, FLOOR - 0.03, 0.0, density=0.15)
    for y in (FRONT_AXLE, REAR_AXLE):
        m.pipe("steel", (0.10, 0.10, 0.10), [(-1.0, y, WHEEL), (1.0, y, WHEEL)], 0.05, 10)
        for s in (-1, 1):
            wheel(m, (s * 1.17, y, WHEEL), WHEEL, 0.27, 0.62, s, (0.72, 0.73, 0.74), nuts=10, holes=8, sides=40, grooves=4)


# ---------------------------------------------------------------- the passengers' room

def cabin(m):
    wide = HALF - SKIN - 0.004
    boxes = [rectangle(s * (HALF - 0.503), y - 0.577, s * wide * 1.1, y + 0.577) for y in (FRONT_AXLE, REAR_AXLE) for s in (-1, 1)]
    m.add(slab(rectangle(-wide, -5.10, wide, 3.60).difference(unary_union(boxes)), 0.025, 0.0), "rubber", (0.16, 0.17, 0.18),
          at(0, 0, FLOOR - 0.025), density=0.5)
    m.box("plastic", (0.72, 0.73, 0.73), -wide, wide, REAR + 0.05, 4.9, BROW + 0.10, BROW + 0.115, 0.0, density=0.5)
    for s in (-1, 1):
        m.box("light", (1.0, 0.98, 0.92), s * 0.52, s * 0.60, -4.9, 3.4, BROW + 0.085, BROW + 0.099, 0.004)
        for y, long in ((FRONT_AXLE, 1.18), (REAR_AXLE, 1.18)):
            # boxes over the wheels, open to the outside
            m.box("plastic", INSIDE, s * (HALF - 0.52), s * (HALF - 0.503), y - long / 2, y + long / 2, FLOOR - 0.01, 1.03, 0.004)
            m.box("plastic", INSIDE, s * (HALF - 0.503), s * wide, y - long / 2, y + long / 2, 1.012, 1.03, 0.004)
            for end in (-1, 1):
                m.box("plastic", INSIDE, s * (HALF - 0.503), s * wide, y + end * (long / 2 - 0.013), y + end * long / 2, FLOOR - 0.01, 1.011, 0.003)
        m.box("plastic", INSIDE, s * (HALF - 0.52), s * wide, -5.10, REAR_AXLE - 0.592, FLOOR - 0.01, 0.78, 0.02)
        # rails to hold on to, along the ceiling and beside the doors
        ends = [(s * 0.62, -4.6, 2.45), (s * 0.62, -4.6, 2.06, 0.08), (s * 0.62, 3.2, 2.06, 0.08), (s * 0.62, 3.2, 2.45)]
        rail(m, ends, 0.017, "coat", YELLOW_BAR)
        for y in np.arange(-4.2, 3.0, 0.62):
            m.add(sheet([(0.0, 0.0), (0.0, -0.15)], 0.022, 0.003), "cloth", (0.06, 0.06, 0.065), at(s * 0.62, float(y), 2.045, (0, 0, 90)), density=0.3)
            m.add(turned([(0.055, 0.008), (0.066, 0.008), (0.066, -0.008), (0.055, -0.008)], 16, True), "plastic", (0.80, 0.50, 0.02),
                  at(s * 0.62, float(y), 1.84, (90, 0, 90)), density=0.3)
        for y in (2.38, 0.55, -0.25, -2.10):
            rail(m, [(s * 1.06, y, FLOOR), (s * 1.06, y, 2.59)], 0.017, "coat", YELLOW_BAR)
        for y in (-0.55, 1.55, -3.2):
            rail(m, [(s * 0.34, y, FLOOR), (s * 0.34, y, 2.59)], 0.017, "coat", YELLOW_BAR)
        # seats over the rear wheels and along the back
        for y in (-3.52, -4.02, -4.52):
            with m.frame(at(s * 0.80, y, 0.74, (0, 0, 90 * s))):
                seat(m, (0, 0, 0), 0.45, (0.05, 0.09, 0.17), 8, 0.46, 0.42)
        rail(m, [(s * 0.86, REAR_AXLE + 0.50, 1.02), (s * 0.86, REAR_AXLE + 0.50, 1.35, 0.05), (s * 0.86, REAR_AXLE - 0.50, 1.35, 0.05),
                 (s * 0.86, REAR_AXLE - 0.50, 1.02)], 0.015, "coat", YELLOW_BAR)
        for y in np.arange(0.44, 0.0, -0.44):
            m.box("vinyl", (0.05, 0.09, 0.17), s * (HALF - 0.12), s * (HALF - 0.05), float(y) - 0.60, float(y) + 0.05, 0.86, 0.96, 0.03, 3)
    m.box("plastic", INSIDE, -wide, wide, -5.16, -5.10, FLOOR - 0.01, 1.46, 0.01)
    m.box("screen", (0.10, 0.16, 0.22), -0.40, 0.40, 3.555, 3.575, 2.20, 2.44, 0.006)


def driver(m):
    wide = HALF - SKIN - 0.004
    # the wall behind the driver, glass above the waist
    wall = rounded(rectangle(-wide, FLOOR, wide, BROW + 0.09), 0.01)
    pane = rounded(rectangle(-wide + 0.10, 1.22, wide - 0.10, 2.14), 0.06)
    place = at(0, 3.64, 0, (90, 0, 0))
    m.add(slab(wall.difference(pane), 0.04, 0.005, 1), "plastic", INSIDE, place)
    m.add(slab(pane.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), at(0, 3.625, 0, (90, 0, 0)), node="glass")
    m.box("rubber", (0.12, 0.12, 0.13), -wide, wide, 3.64, 5.25, 0.58, 0.62, 0.0, density=0.4)
    m.box("dark", SOOT, -wide + 0.02, wide - 0.02, 5.18, 5.24, 0.40, 1.02, 0.0, density=0.2)
    # the dash follows the windscreen
    line = [(x * 0.955, y - 0.045) for x, y in front_line(0.78, 11)]
    back = [(x, 5.12) for x, _ in reversed(line)]
    shape = polygon(*line, *back)
    m.add(slab(rounded(shape, 0.03), 0.06, 0.02, 3), "plastic", DASH, at(0, 0, WAIST - 0.02))
    m.box("plastic", DASH, -1.10, 1.10, 5.13, 5.40, 0.62, WAIST - 0.02, 0.02)
    hood = sheet([(5.18, 1.04), (5.10, 1.12, 0.03), (4.99, 1.10)], 0.62, 0.02, 0.006, 2)
    m.add(hood, "plastic", DASH, at(-0.62, 0, 0))
    m.box("screen", (0.10, 0.16, 0.22), -0.80, -0.44, 5.095, 5.105, 1.035, 1.10, 0.0)
    m.box("plastic", BLACK, -0.12, 0.14, 5.14, 5.17, 1.05, 1.24, 0.01)
    m.box("screen", (0.10, 0.16, 0.22), -0.10, 0.12, 5.134, 5.139, 1.07, 1.22, 0.0)
    steering(m, (-0.62, 5.16, 0.98), (-0.62, 4.93, 1.24), 0.22)
    m.box("coat", DASH, -0.80, -0.44, 4.28, 4.68, 0.62, 0.92, 0.02)
    seat(m, (-0.62, 4.74, 0.93), 0.50, (0.06, 0.06, 0.07), 14, 0.74, 0.48)
    extinguisher(m, (0.95, 3.75, 0.66), 0.44, 0.07)
    m.box("plastic", INSIDE, 0.40, 1.10, 3.75, 4.45, 0.62, 1.10, 0.03)


# ---------------------------------------------------------------- what moves

def door():
    """One leaf, 0.80 m wide, around its middle at the height of the sill. It looks to +x; half of the leaves are turned round."""
    m = Model("cobus_door", 512)
    m.stands = False
    half, high = 0.402, DOOR_HIGH - DOOR_LOW - 0.03
    leaf = rounded(rectangle(-half, 0.0, half, high), 0.02)
    hole = rounded(rectangle(-half + 0.062, 0.12, half - 0.062, high - 0.085), 0.06)
    m.add(slab(leaf.difference(hole), 0.036, 0.006, 2), "coat", (0.016, 0.016, 0.018), seen(-0.018))
    m.add(slab(hole.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), seen(0.006), node="glass")
    for y in (-half, half):
        m.pipe("rubber", BLACK, [(0, y, 0.02), (0, y, high - 0.02)], 0.012, 8, density=0.3)
    m.box("rubber", BLACK, -0.010, 0.010, -half + 0.02, half - 0.02, -0.018, 0.004, 0.0, density=0.3)
    # bars across the inside, and the arms that push the leaf out
    for z in (0.78, 1.10):
        rail(m, [(-0.018, -half + 0.05, z), (-0.075, -half + 0.05, z, 0.02), (-0.075, half - 0.05, z, 0.02), (-0.018, half - 0.05, z)], 0.013, "coat", YELLOW_BAR)
    for z in (0.16, high - 0.10):
        m.box("alloy", LIGHT, -0.050, -0.018, -0.07, 0.07, z - 0.03, z + 0.03, 0.005)
    m.label("door_hands", (0.0185, 0.0, 1.32), (1, 0, 0), 0.16)
    return m
