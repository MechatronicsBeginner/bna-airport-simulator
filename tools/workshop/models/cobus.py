"""The bus between Concourse C and the satellite: a COBUS 2700S with batteries, 11.99 m long, 2.69 m wide and 3.10 m high, axles 5.79 m apart.

Length, width, height and axles are the maker's. Everything else is drawn after three pictures of the airport's own buses: white below and
along the edge of the roof, black glass between them, one door behind the front wheels and one behind the rear wheels, which are covered.
The rear and the inside are not in any picture. The door leaves are a model of their own, because they swing into the bus.
"""
import numpy as np
from shapely.geometry import LineString
from shapely.ops import unary_union

from fittings import *  # noqa: F403
from bench import Model, Raw, loft

FRONT, REAR, HALF = 5.995, -5.995, 1.345
BEND = 5.20                    # here the sides begin to curve into the front
FRONT_AXLE, REAR_AXLE = 3.05, -2.74
WHEEL, ARCH = 0.44, 0.545
SKIRT, FLOOR, WAIST, SCREEN, BAND, EAVE, TOP = 0.27, 0.345, 1.04, 2.50, 2.67, 2.80, 2.955
SKIN = 0.035
DOORS = ((-1.02, 0.42), (-5.55, -4.11))
DOOR_LOW, DOOR_HIGH = 0.31, 2.41
DRIVER = 4.51                  # the rear edge of the driver's door
WHITE_PAINT = (1, 1, 1)
GLOSS = (0.012, 0.012, 0.014)
SILVER = (0.70, 0.71, 0.72)
INSIDE = (0.50, 0.51, 0.52)
DASH = (0.05, 0.052, 0.056)
YELLOW_BAR = (0.85, 0.55, 0.02)
UNIT_WHITE = (0.84, 0.85, 0.85)
POWER = 3.3
SEATS = (1.00, 1.50, 2.00)


def rake(z):
    """How far the front leans back at a height."""
    return 0.0 if z <= WAIST else 0.32 * ((z - WAIST) / (EAVE - WAIST)) ** 1.35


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


def plate(corners, out, thick=0.02):
    """A piece that lies on the curve of the front. Its outline is given as seen on the front, x and z, and has no hollows above each other."""
    shape = polygon(*corners)
    x0, _, x1, _ = shape.bounds
    xs = sorted({*np.linspace(x0, x1, max(int((x1 - x0) / 0.05), 2) + 1).round(4), *(round(c[0], 4) for c in corners)})
    points = []
    for x in xs:
        cut = shape.intersection(LineString([(min(max(x, x0 + 1e-4), x1 - 1e-4), 0), (min(max(x, x0 + 1e-4), x1 - 1e-4), 4)]))
        for z in (cut.bounds[1], cut.bounds[3]):
            spot, way = front_at(x, z)
            points += [np.array(spot) + np.array(way) * out, np.array(spot) + np.array(way) * (out - thick)]
    faces = []
    for i in range(len(xs) - 1):
        low, back, high, far = (i * 4 + k for k in range(4))
        faces += [(low, high, high + 4, low + 4), (high, far, far + 4, high + 4), (low, low + 4, back + 4, back)]
    last = (len(xs) - 1) * 4
    faces += [(0, 1, 3, 2), (last, last + 2, last + 3, last + 1)]
    return Raw(points, [list(f) for f in faces])


def both(corners, s):
    """An outline on the right half of the front, or its mirror picture on the left half."""
    return [(s * x, z) for x, z in corners]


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


def _seam(y0, z0, y1, z1):
    return _panel(y0 - 0.003, y1 + 0.003, z0 - 0.003, z1 + 0.003)


def sides(m):
    heights = np.linspace(WAIST, EAVE, 9)
    whole = polygon((REAR + 0.17, SKIRT), (BEND, SKIRT), *[(BEND - rake(z), z) for z in heights], (REAR + 0.17, EAVE))
    for y0, y1 in DOORS:
        whole = whole.difference(_panel(y0, y1, SKIRT - 0.01, DOOR_HIGH))
    whole = whole.difference(circle(FRONT_AXLE, WHEEL, ARCH, 7))
    # the white part rises behind the front wheels, and a white post stands between the driver's window and the windscreen
    rise = rounded(polygon((2.36, 0.40), (2.46, WAIST + 0.20), (4.10, WAIST + 0.13), (BEND + 0.2, WAIST + 0.06), (BEND + 0.2, 0.40)), 0.07)
    zs = np.linspace(1.78, BAND + 0.01, 7)
    post = polygon(*[(BEND - rake(z) - 0.06 - 0.09 * (z - 1.78) / (BAND - 1.78), z) for z in zs], *[(BEND + 0.1, z) for z in reversed(zs)])
    white = whole.intersection(unary_union([_panel(-7, 7, 0, WAIST), rise, _panel(-7, 7, BAND, 4), post]))
    black = whole.difference(white.buffer(0.002))
    seams = [_seam(-1.86, SKIRT, -1.86, BAND), _seam(2.14, SKIRT, 2.14, WAIST), _seam(3.05, WAIST, 3.05, BAND), _seam(DRIVER, SKIRT, DRIVER, BAND),
             _seam(2.50, WAIST, DRIVER, WAIST)]
    for seam in seams:
        white, black = white.difference(seam), black.difference(seam)
    low, high = WAIST + 0.09, BAND - 0.17
    panes = [_panel(-4.02, -1.92, low, high), _panel(-1.80, -1.08, low, high), _panel(0.48, 2.99, low, high).difference(rise.buffer(0.08)),
             _panel(3.11, 4.43, 1.76, 2.26),
             polygon((4.62, WAIST + 0.24), (BEND - 0.13, WAIST + 0.20), *[(BEND - rake(z) - 0.13, z) for z in np.linspace(1.4, 2.20, 5)], (4.62, 2.20))]
    panes = [rounded(pane, 0.05) for pane in panes]
    for pane in panes:
        black = black.difference(pane)
    for s in (-1, 1):
        x0 = min(s * HALF, s * (HALF - SKIN))
        m.add(slab(white, SKIN, 0.004, 2), "paint", WHITE_PAINT, seen(x0))
        m.add(slab(black, SKIN - 0.004, 0.003, 1), "coat", GLOSS, seen(x0 + 0.002))
        for pane in panes:
            m.add(slab(pane.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), seen(s * (HALF - 0.012) - 0.003), node="glass")
        for y in (-3.55, -2.45):  # two small windows that tilt
            ring = rounded(_panel(y - 0.42, y + 0.42, high - 0.36, high - 0.07), 0.03)
            m.add(slab(ring.difference(ring.buffer(-0.016)), 0.014, 0.003, 1), "rubber", BLACK, seen(s * (HALF - 0.010) - 0.007), density=0.4)
        # what lies behind the seams
        for y, z0, z1 in ((-1.86, SKIRT, BAND), (2.14, SKIRT, WAIST), (3.05, WAIST, BAND), (DRIVER, SKIRT, BAND)):
            m.box("dark", SOOT, s * (HALF - SKIN - 0.010), s * (HALF - SKIN - 0.002), y - 0.03, y + 0.03, z0, z1, 0.0, density=0.2)
        m.box("dark", SOOT, s * (HALF - SKIN - 0.010), s * (HALF - SKIN - 0.002), 2.50, DRIVER, WAIST - 0.03, WAIST + 0.03, 0.0, density=0.2)
        arches(m, s)
        # frames of the doors, and the edge that people step over
        for y0, y1 in DOORS:
            frame = _panel(y0, y1, DOOR_LOW, DOOR_HIGH).difference(_panel(y0 + 0.030, y1 - 0.030, DOOR_LOW - 0.1, DOOR_HIGH - 0.035))
            m.add(slab(frame, 0.10, 0.004, 1), "coat", (0.10, 0.10, 0.11), seen(min(s * (HALF + 0.006), s * (HALF - 0.094))))
            m.box("tread", (0.55, 0.55, 0.52), s * (HALF - 0.16), s * (HALF - 0.004), y0, y1, DOOR_LOW - 0.03, DOOR_LOW + 0.012, 0.004)
            m.box("coat", YELLOW_BAR, s * (HALF - 0.20), s * (HALF - 0.162), y0, y1, DOOR_LOW - 0.01, FLOOR + 0.002, 0.003)
        fittings_of(m, s)
        m.label("shuttle_bna", (s * (HALF + 0.0005), -2.565, 0.655), (s, 0, 0), 2.66)
        m.label("shuttle_abm", (s * (HALF + 0.0005), 4.47, 0.70), (s, 0, 0), 1.26)
        m.label("shuttle_maker", (s * (HALF - 0.0015), 3.80, 2.405), (s, 0, 0), 1.06)
        m.label("shuttle_type", (s * (HALF - 0.0015), 3.92, 1.56), (s, 0, 0), 0.86)
        m.label("unit_shuttle", (s * (HALF + 0.0005), 5.12, 1.005), (s, 0, 0), 0.165)


def arches(m, s):
    """The front wheel's arch with its rubber lip and what is dark behind it."""
    y = FRONT_AXLE
    lip = [(s * (HALF + 0.004), a, b) for a, b in arch(y, WHEEL, ARCH - 0.004, 198, -18, 9)]
    m.add(pipe(lip, 0.014, 8), "rubber", BLACK, density=0.5)
    ring = polygon(*arch(y, WHEEL, ARCH + 0.012, 200, -20, 12), *arch(y, WHEEL, ARCH, -20, 200, 12))
    m.add(slab(ring, 0.46, 0.0), "dark", SOOT, side(ring, s * (HALF - 0.50), s * (HALF - 0.04)), density=0.2)
    m.add(slab(circle(y, WHEEL, ARCH + 0.01, 12).intersection(_panel(-7, 7, SKIRT, 2)), 0.01, 0.0), "dark", SOOT, seen(s * (HALF - 0.50) - 0.005), density=0.15)


def fittings_of(m, s):
    """Small things on a side: buttons that open the doors, reflectors, the driver's handle, a lamp over the ground beside the door."""
    for y, z in ((1.28, 0.90), (-3.34, 0.925)):
        m.add(turned([(0, 0.014), (0.032, 0.012, 0.004), (0.036, 0)], 18), "coat", RED, facing((s * HALF, y, z), (s, 0, 0)))
        m.add(turned([(0, 0.018), (0.016, 0.017, 0.003), (0.017, 0.010)], 14), "coat", (0.55, 0.75, 0.55), facing((s * HALF, y, z), (s, 0, 0)), density=0.6)
    for y, z in ((1.28, 0.62), (4.30, 0.60), (-1.30, 0.62), (-3.78, 0.745), (-5.72, 0.62)):
        reflector(m, (s * (HALF + 0.001), y, z), (s, 0, 0), 0.10, 0.035, (1.0, 0.40, 0.02), "amber")
    m.box("plastic", BLACK, s * (HALF - 0.004), s * (HALF + 0.008), DRIVER + 0.05, DRIVER + 0.19, 0.87, 0.995, 0.006)
    m.box("coat", (0.06, 0.06, 0.065), s * (HALF + 0.004), s * (HALF + 0.022), DRIVER + 0.07, DRIVER + 0.17, 0.925, 0.955, 0.005, density=0.6)
    lamp(m, (s * (HALF - 0.002), 4.66, 2.46), (s, 0, 0), 0.19, 0.12, "lamp", (0.95, 0.95, 0.92), "plastic", (0.82, 0.83, 0.83), 0.055)
    m.bar("coat", GLOSS, (s * (HALF + 0.010), 4.16, 2.26), (s * (HALF + 0.010), 4.90, 2.26), 0.028, 0.030, 0.006)
    for y in (0.62, 2.02, 3.86, DRIVER - 0.12):  # bolts of the skirt
        m.add(turned([(0, 0.004), (0.011, 0.003), (0.012, 0)], 10), "plastic", (0.12, 0.12, 0.13), facing((s * HALF, y, 0.335), (s, 0, 0)), density=0.3)


def nose(m):
    line = front_line()
    m.add(curtain(line, [(0.405, 0.0), (0.655, 0.0)], SKIN), "paint", WHITE_PAINT)
    m.add(curtain(line, [(0.657, 0.0), (WAIST, 0.0), (WAIST + 0.058, rake(WAIST + 0.058))], SKIN), "coat", GLOSS)
    # the dark lip below
    m.add(curtain(line, [(0.215, 0.07), (0.255, 0.0), (0.36, 0.0), (0.403, 0.018)], 0.05, 0.020), "plastic", (0.055, 0.057, 0.062))
    # the glass between black corners, black up to the roof
    m.add(curtain(line, levels(SCREEN + 0.002, EAVE, 3), SKIN), "coat", GLOSS)
    m.add(curtain(front_line(0.66, 11), levels(WAIST + 0.10, SCREEN - 0.03, 8), 0.007, -0.006), "coat", (0, 0, 0), node="glass")
    edge = abs(front_line(0.66, 11)[0][0])
    for s in (-1, 1):
        corner = [p for p in front_line(1.0, 26) if p[0] * s >= edge - 0.03]
        m.add(curtain(corner, levels(WAIST + 0.060, SCREEN + 0.001, 8), 0.045), "coat", GLOSS)
        # the white of the driver's door goes on to the lamps
        white = [p for p in front_line(1.0, 60) if p[0] * s >= 1.279]
        m.add(curtain(white, [(0.657, 0.0), (WAIST, 0.0), (WAIST + 0.052, rake(WAIST + 0.052))], SKIN, 0.003), "paint", WHITE_PAINT)
        m.add(plate(both([(1.03, 0.656), (1.281, 0.656), (1.281, 1.06)], s), 0.003, 0.012), "paint", WHITE_PAINT)
        m.add(plate(both([(1.283, 0.27), (1.291, 0.27), (1.291, 1.09), (1.283, 1.09)], s), 0.0045, 0.01), "dark", SOOT, density=0.3)
    m.add(curtain(front_line(0.665, 11), levels(WAIST + 0.059, WAIST + 0.105, 1), 0.03), "rubber", BLACK, density=0.6)
    m.add(curtain(front_line(0.665, 11), levels(SCREEN - 0.035, SCREEN + 0.001, 1), 0.03), "rubber", BLACK, density=0.6)
    grille(m)
    for s in (-1, 1):
        headlamp(m, s)
        spot, look = front_at(s * 1.235, 0.525)
        m.label("shuttle_stripes", tuple(np.array(spot) + np.array(look) * 0.006), look, 0.30)
        spot, look = front_at(s * 0.985, 0.535)
        m.label("unit_shuttle", tuple(np.array(spot) + np.array(look) * 0.004), look, 0.19)
        spot, look = front_at(s * 1.00, 0.315)
        lamp(m, tuple(np.array(spot) + np.array(look) * 0.018), look, 0.10, 0.10, deep=0.018, round_=True)
        mirrors(m, s)
    # the airport's letters over the glass
    where, _ = front_at(0.0, 2.655)
    lean = math.atan2(rake(2.80) - rake(2.51), 0.29)
    m.label("shuttle_front", where, (0, math.cos(lean), math.sin(lean)), 0.56, off=0.003)
    for x in (-1.02, 1.02):
        spot, look = front_at(x, 2.66)
        lamp(m, tuple(np.array(spot) - np.array(look) * 0.006), look, 0.045, 0.045, deep=0.012, round_=True)
    for pivot, tip in ((-0.72, -0.16), (0.08, 0.64)):
        at_pivot, at_tip = front_at(pivot, WAIST + 0.08), front_at(tip, WAIST + 0.40)
        a = np.array(at_pivot[0]) + np.array(at_pivot[1]) * 0.03
        b = np.array(at_tip[0]) + np.array(at_tip[1]) * 0.035
        m.add(turned([(0, 0.035), (0.020, 0.035, 0.004), (0.028, 0)], 12), "coat", BLACK, facing(at_pivot[0], at_pivot[1]))
        m.pipe("coat", BLACK, [tuple(a), tuple(b)], 0.010, 6)
        ends = [front_at(tip + d, WAIST + 0.40 + u) for d, u in ((-0.44, -0.22), (0.40, 0.20))]
        ends = [tuple(np.array(p) + np.array(w) * 0.012) for p, w in ends]
        m.bar("rubber", BLACK, ends[0], ends[1], 0.014, 0.022, 0.0, density=0.4)
    pintle(m, (0, FRONT + 0.03, 0.30), (0, 1, 0), 0.6)


def grille(m):
    """A silver frame round a dark opening, with a tab in the middle that carries the maker's name."""
    m.add(plate([(-0.85, 0.910), (-0.79, 0.715), (0.79, 0.715), (0.85, 0.910)], 0.006, 0.01), "dark", SOOT, density=0.5)
    for z in (0.755, 0.795, 0.835, 0.875):
        m.add(plate([(-0.80, z - 0.006), (0.80, z - 0.006), (0.81, z + 0.006), (-0.81, z + 0.006)], 0.014, 0.012), "plastic", (0.05, 0.05, 0.055), density=0.3)
    m.add(plate([(-0.945, 0.965), (-0.925, 0.905), (0.925, 0.905), (0.945, 0.965)], 0.030, 0.034), "alloy", SILVER)
    m.add(plate([(-0.865, 0.722), (-0.845, 0.662), (0.845, 0.662), (0.865, 0.722)], 0.030, 0.034), "alloy", SILVER)
    for s in (-1, 1):
        m.add(plate(both([(0.785, 0.721), (0.865, 0.721), (0.925, 0.906), (0.845, 0.906)], s), 0.030, 0.034), "alloy", SILVER)
    m.add(plate([(-0.30, 0.907), (-0.20, 0.800), (0.20, 0.800), (0.30, 0.907)], 0.034, 0.03), "alloy", SILVER)
    m.label("bus_type", (0.0, FRONT + 0.0345, 0.852), (0, 1, 0), 0.30)


def headlamp(m, s):
    """A slanting lamp that climbs from the grille to the driver's door: two lenses under a row of indicator lights."""
    m.add(plate(both([(0.875, 0.662), (0.985, 0.955), (1.278, 1.075), (1.045, 0.662)], s), 0.010, 0.016), "plastic", (0.035, 0.037, 0.041))
    m.add(plate(both([(0.915, 0.680), (0.955, 0.795), (1.090, 0.800), (1.030, 0.680)], s), 0.018, 0.010), "lamp", (0.95, 0.96, 0.97))
    m.add(plate(both([(0.970, 0.825), (1.000, 0.905), (1.180, 0.960), (1.105, 0.825)], s), 0.017, 0.010), "chrome", (0.75, 0.76, 0.78))
    m.add(plate(both([(1.005, 0.925), (1.012, 0.946), (1.245, 1.044), (1.215, 1.000)], s), 0.018, 0.010), "amber", (1.0, 0.45, 0.02))


def mirrors(m, s):
    """A thick arm from the side of the roof that reaches ahead of the corner, with the mirror hanging from it."""
    m.pipe("plastic", (0.030, 0.031, 0.034), [(s * 1.30, 4.86, 2.47), (s * 1.43, 5.34, 2.56, 0.25), (s * 1.535, 5.86, 2.53, 0.14), (s * 1.55, 5.99, 2.28)], 0.046, 14)
    m.add(block(0.235, 0.125, 0.52, 0.05, 4), "plastic", (0.030, 0.031, 0.034), at(s * 1.552, 6.01, 2.06, (6, 0, 0)))
    for z, high in ((2.13, 0.27), (1.885, 0.13)):
        m.add(slab(rounded(rectangle(-0.092, -high / 2, 0.092, high / 2), 0.02), 0.004, 0.001, 1), "chrome", (0.80, 0.82, 0.84),
              facing((s * 1.552, 5.9395 + (z - 2.06) * 0.105, z), (0, -1, -0.105)))


def tail(m):
    """Not in any picture, so it goes on with the colours of the sides."""
    line = rear_line()
    m.add(curtain(line, [(0.47, 0.0), (WAIST, 0.0)], SKIN), "paint", WHITE_PAINT)
    m.add(curtain(line, [(BAND, 0.0), (EAVE, 0.0)], SKIN), "paint", WHITE_PAINT)
    for s in (-1, 1):
        corner = [p for p in line if p[0] * s > HALF - 0.36]
        inner = (s * (HALF - 0.36), REAR)
        corner = [*corner, inner] if s > 0 else [inner, *corner]
        m.add(curtain(corner, [(WAIST + 0.002, 0.0), (BAND - 0.002, 0.0)], SKIN - 0.002, -0.002), "coat", GLOSS)
    m.add(curtain(line, [(SKIRT - 0.02, 0.02), (SKIRT, 0.0), (0.43, 0.0), (0.468, 0.02)], 0.05, 0.012), "plastic", (0.055, 0.057, 0.062))
    pane = rectangle(-HALF + 0.36, WAIST + 0.002, HALF - 0.36, BAND - 0.002)
    hole = rounded(rectangle(-HALF + 0.42, 1.52, HALF - 0.42, 2.42), 0.06)
    back = at(0, REAR, 0, (90, 0, 0)) @ at(0, 0, -SKIN)
    m.add(slab(pane.difference(hole), SKIN - 0.003, 0.003, 1), "coat", GLOSS, back)
    m.add(slab(hole.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), at(0, REAR + 0.018, 0, (90, 0, 0)), node="glass")
    # a hatch with its vent, the socket for charging, and the lamps beside each other
    lid = rounded(rectangle(-0.80, 0.54, 0.62, 0.99), 0.04)
    m.add(slab(lid.buffer(0.007).difference(lid.buffer(-0.001)), 0.004, 0.0), "dark", SOOT, at(0, REAR + 0.001, 0, (90, 0, 0)), density=0.3)
    louvres(m, (-0.30, REAR, 0.77), (0, -1, 0), 0.80, 0.28, 7, deep=0.022)
    for x in (-0.70, 0.50):
        latch(m, (x, REAR, 0.60), (0, -1, 0))
    socket = rounded(rectangle(0.68, 0.62, 0.90, 0.90), 0.03)
    m.add(slab(socket.buffer(0.012).difference(socket), 0.006, 0.002, 1), "rubber", BLACK, at(0, REAR + 0.001, 0, (90, 0, 0)))
    for s in (-1, 1):
        for x, kind, color in ((1.12, "red", RED), (0.985, "amber", (1.0, 0.45, 0.02))):
            lamp(m, (s * x, REAR + 0.004, 0.86), (0, -1, 0), 0.115, 0.115, kind, color, round_=True)
        lamp(m, (s * 1.05, REAR + 0.004, 0.70), (0, -1, 0), 0.20, 0.07, "lamp", (0.95, 0.95, 0.92))
        lamp(m, (s * 0.95, REAR + 0.004, 2.735), (0, -1, 0), 0.24, 0.05, "red", RED, deep=0.02)
    m.label("shuttle_maker", (0.0, REAR - 0.0005, 1.36), (0, -1, 0), 0.80)
    m.label("unit_shuttle", (0.0, REAR - 0.0005, 2.735), (0, -1, 0), 0.14)
    pintle(m, (0, REAR - 0.03, 0.34), (0, -1, 0), 0.7)


def fan(m, x, y, z, radius=0.23):
    m.add(turned([(radius + 0.03, 0.0), (radius + 0.03, 0.022, 0.004), (radius, 0.022), (radius, 0.0)], 28), "plastic", BLACK, at(x, y, z))
    m.add(slab(circle(0, 0, radius + 0.002, 14), 0.004, 0.0), "dark", SOOT, at(x, y, z + 0.002), density=0.3)
    for r in (0.3, 0.55, 0.8):
        m.add(turned([(radius * r, 0.008), (radius * r + 0.006, 0.008), (radius * r + 0.006, 0), (radius * r, 0)], 24), "coat", BLACK, at(x, y, z + 0.010), density=0.3)
    for turn in (0, 60, 120):
        m.add(block(radius * 2, 0.008, 0.006, 0.0), "coat", BLACK, at(x, y, z + 0.016, (0, 0, turn)), density=0.3)
    m.add(turned([(0, 0.022), (0.05, 0.018, 0.004), (0.055, 0.004)], 14), "coat", (0.25, 0.25, 0.26), at(x, y, z), density=0.4)


def roof(m):
    outline = np.array(front_line(1.0, 12) + rear_line()[1:-1], float)
    before, after = np.roll(outline, 1, 0), np.roll(outline, -1, 0)
    step = after - before
    way = np.stack([-step[:, 1], step[:, 0]], 1) / np.linalg.norm(step, axis=1)[:, None]
    forward = np.clip((outline[:, 1] - BEND + 0.6) / 0.6, 0, 1)
    rings = []
    for z, inset in ((EAVE + 0.001, 0.0), (EAVE + 0.045, 0.010), (EAVE + 0.085, 0.040), (EAVE + 0.118, 0.095), (EAVE + 0.142, 0.20), (TOP, 0.42)):
        flat = outline - way * inset
        rings.append([(x, y - rake(EAVE) * f, z) for (x, y), f in zip(flat, forward)])
    m.add(loft([list(reversed(r)) for r in rings]), "paint", WHITE_PAINT, density=0.6)
    # dark covers along both edges, which slope down behind the driver
    for s in (-1, 1):
        cover = polygon((-5.84, 2.86), (-5.80, 3.03), (3.02, 3.03), (3.55, 2.985), (4.12, 2.86))
        m.add(slab(cover, 0.235, 0.045, 3), "plastic", (0.075, 0.077, 0.083), side(cover, s * 1.005, s * 1.24))
    # boxes with batteries, and between them the cooling for the passengers
    for y0, y1 in ((0.24, 2.92), (-5.74, -3.22)):
        middle, long = (y0 + y1) / 2, y1 - y0
        m.add(slab(rounded(rectangle(-0.93, -long / 2, 0.93, long / 2), 0.05), 0.160, 0.030, 3), "plastic", UNIT_WHITE, at(0, middle, TOP - 0.012))
        for s in (-1, 1):
            for k in (-0.36, -0.12, 0.12, 0.36):
                m.box("plastic", (0.55, 0.56, 0.56), s * 0.925, s * 0.934, middle + long * k - 0.21, middle + long * k + 0.21, TOP + 0.035, TOP + 0.085, 0.004, 1)
            m.box("plastic", BLACK, s * 0.90, s * 0.97, y0 + 0.05, y0 + 0.17, TOP - 0.02, TOP + 0.03, 0.006, 1)
    m.add(slab(rounded(rectangle(-0.93, -1.05, 0.93, 1.05), 0.10), 0.075, 0.035, 3), "plastic", UNIT_WHITE, at(0, -2.13, TOP - 0.012))
    m.label("unit_shuttle", (0.0, 1.60, TOP + 0.148), (0, 0, 1), 1.02, up=(0, 1, 0))
    for y, long, wide, fans in ((-0.45, 1.05, 1.80, (-0.46, 0.46)), (4.20, 1.60, 1.04, (0.0,))):
        shell = hull([(x * sx, y + d * sy, z) for x, d, z in ((wide / 2, long / 2, TOP - 0.02), (wide / 2 - 0.10, long / 2 - 0.20, TOP + 0.135)) for sx in (-1, 1) for sy in (-1, 1)],
                     0.025, 3)
        m.add(shell, "plastic", UNIT_WHITE)
        lean = math.degrees(math.atan2(0.20, 0.155))
        for sy in (-1, 1):  # dark openings in its sloping ends
            count = 4 if wide > 1.5 else 3
            for k in range(count):
                x = (k - (count - 1) / 2) * (wide - 0.30) / count
                m.add(block((wide - 0.30) / count - 0.05, 0.010, 0.13, 0.003, 1), "dark", SOOT, at(x, y + sy * (long / 2 - 0.108), TOP + 0.058, (sy * lean, 0, 0)), density=0.5)
        for x in fans:
            fan(m, x, y + (0.34 if wide < 1.5 else 0.0), TOP + 0.134)
    for s in (-1, 1):
        beacon(m, (s * 0.36, 5.12, TOP - 0.03), 0.062, 0.085)
    m.pipe("coat", BLACK, [(0.62, 5.02, TOP - 0.02), (0.66, 4.80, TOP + 0.42)], 0.005, 6)


def underneath(m):
    m.box("dark", SOOT, -HALF + 0.53, HALF - 0.53, REAR + 0.15, 5.6, SKIRT, FLOOR - 0.03, 0.0, density=0.15)
    for y0, y1 in ((REAR + 0.15, REAR_AXLE - 0.56), (REAR_AXLE + 0.56, FRONT_AXLE - 0.56), (FRONT_AXLE + 0.56, 5.35)):
        for s in (-1, 1):
            m.box("dark", SOOT, s * (HALF - 0.54), s * (HALF - 0.05), y0, y1, SKIRT + 0.01, FLOOR - 0.03, 0.0, density=0.15)
    for y, out in ((FRONT_AXLE, 1.17), (REAR_AXLE, 1.13)):
        m.pipe("steel", (0.10, 0.10, 0.10), [(-1.0, y, WHEEL), (1.0, y, WHEEL)], 0.05, 10)
        for s in (-1, 1):
            wheel(m, (s * out, y, WHEEL), WHEEL, 0.27, 0.62, s, (0.72, 0.73, 0.74), nuts=10, holes=8, sides=40, grooves=4)


# ---------------------------------------------------------------- the passengers' room

def cabin(m):
    wide = HALF - SKIN - 0.004
    boxes = [rectangle(s * (HALF - 0.503), y - 0.577, s * wide * 1.1, y + 0.577) for y in (FRONT_AXLE, REAR_AXLE) for s in (-1, 1)]
    m.add(slab(rectangle(-wide, -5.78, wide, 3.60).difference(unary_union(boxes)), 0.025, 0.0), "rubber", (0.16, 0.17, 0.18),
          at(0, 0, FLOOR - 0.025), density=0.5)
    m.box("plastic", (0.72, 0.73, 0.73), -wide, wide, REAR + 0.05, 4.9, SCREEN + 0.10, SCREEN + 0.115, 0.0, density=0.5)
    for s in (-1, 1):
        m.box("light", (1.0, 0.98, 0.92), s * 0.52, s * 0.60, -5.5, 3.4, SCREEN + 0.085, SCREEN + 0.099, 0.004)
        for y, long in ((FRONT_AXLE, 1.18), (REAR_AXLE, 1.18)):
            # boxes over the wheels, open to the outside
            m.box("plastic", INSIDE, s * (HALF - 0.52), s * (HALF - 0.503), y - long / 2, y + long / 2, FLOOR - 0.01, 1.03, 0.004)
            m.box("plastic", INSIDE, s * (HALF - 0.503), s * wide, y - long / 2, y + long / 2, 1.012, 1.03, 0.004)
            for end in (-1, 1):
                m.box("plastic", INSIDE, s * (HALF - 0.503), s * wide, y + end * (long / 2 - 0.013), y + end * long / 2, FLOOR - 0.01, 1.011, 0.003)
        # luggage lies on the box over the rear wheels, behind a rail
        rail(m, [(s * 0.86, REAR_AXLE + 0.50, 1.02), (s * 0.86, REAR_AXLE + 0.50, 1.35, 0.05), (s * 0.86, REAR_AXLE - 0.50, 1.35, 0.05),
                 (s * 0.86, REAR_AXLE - 0.50, 1.02)], 0.015, "coat", YELLOW_BAR)
        # rails to hold on to, along the ceiling and beside the doors
        ends = [(s * 0.62, -5.5, 2.45), (s * 0.62, -5.5, 2.06, 0.08), (s * 0.62, 3.2, 2.06, 0.08), (s * 0.62, 3.2, 2.45)]
        rail(m, ends, 0.017, "coat", YELLOW_BAR)
        for y in np.arange(-5.1, 3.0, 0.62):
            m.add(sheet([(0.0, 0.0), (0.0, -0.15)], 0.022, 0.003), "cloth", (0.06, 0.06, 0.065), at(s * 0.62, float(y), 2.045, (0, 0, 90)), density=0.3)
            m.add(turned([(0.055, 0.008), (0.066, 0.008), (0.066, -0.008), (0.055, -0.008)], 16, True), "plastic", (0.80, 0.50, 0.02),
                  at(s * 0.62, float(y), 1.84, (90, 0, 90)), density=0.3)
        for x, y in POLES:
            rail(m, [(s * x, y, FLOOR), (s * x, y, 2.59)], 0.017, "coat", YELLOW_BAR)
        # seats between the front door and the front wheels
        m.box("plastic", INSIDE, s * (HALF - 0.52), s * wide, 0.74, FRONT_AXLE - 0.592, FLOOR - 0.01, 0.78, 0.02)
        for y in SEATS:
            with m.frame(at(s * 0.80, y, 0.74, (0, 0, 90 * s))):
                seat(m, (0, 0, 0), 0.45, (0.05, 0.09, 0.17), 8, 0.46, 0.42)
    m.box("plastic", INSIDE, -wide, wide, -5.84, -5.78, FLOOR - 0.01, 1.46, 0.01)
    m.box("screen", (0.10, 0.16, 0.22), -0.40, 0.40, 3.555, 3.575, 2.20, 2.44, 0.006)


# to hold on to: beside the doors, and along the middle (tools/people/place_riders.py keeps cases away from them)
POLES = ((1.06, 0.56), (1.06, -1.14), (1.06, -3.98), (0.34, 1.55), (0.34, -1.75), (0.34, -3.60))


def driver(m):
    wide = HALF - SKIN - 0.004
    # the wall behind the driver, glass above the waist
    wall = rounded(rectangle(-wide, FLOOR, wide, SCREEN + 0.09), 0.01)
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
    """One leaf, 0.69 m wide, around its middle at the height of the sill. It looks to +x; half of the leaves are turned round."""
    m = Model("cobus_door", 512)
    m.stands = False
    half, high = 0.343, DOOR_HIGH - DOOR_LOW - 0.045
    leaf = rounded(rectangle(-half, 0.0, half, high), 0.015)
    white = rectangle(-half + 0.045, 0.030, half - 0.045, 0.375)
    hole = rounded(rectangle(-half + 0.050, 0.420, half - 0.050, high - 0.070), 0.04)
    m.add(slab(leaf.difference(hole).difference(white.buffer(0.002)), 0.036, 0.006, 2), "coat", (0.016, 0.016, 0.018), seen(-0.018))
    m.add(slab(white, 0.030, 0.004, 1), "paint", WHITE_PAINT, seen(-0.014))
    m.add(slab(hole.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), seen(0.006), node="glass")
    for y in (-half, half):
        m.pipe("rubber", BLACK, [(0, y, 0.02), (0, y, high - 0.02)], 0.012, 8, density=0.3)
    m.box("rubber", BLACK, -0.010, 0.010, -half + 0.02, half - 0.02, -0.018, 0.004, 0.0, density=0.3)
    # a bar across the inside, and the arms that swing the leaf
    rail(m, [(-0.018, -half + 0.05, 0.92), (-0.075, -half + 0.05, 0.92, 0.02), (-0.075, half - 0.05, 0.92, 0.02), (-0.018, half - 0.05, 0.92)], 0.013, "coat", YELLOW_BAR)
    for z in (0.16, high - 0.06):
        m.box("alloy", LIGHT, -0.050, -0.018, -0.07, 0.07, z - 0.03, z + 0.03, 0.005)
    m.label("door_hands", (0.0185, 0.0, 1.32), (1, 0, 0), 0.13)
    return m
