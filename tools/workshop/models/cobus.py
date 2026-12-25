"""The bus between Concourse C and the satellite: a COBUS 2700S with batteries, 11.99 m long, 2.69 m wide and 3.10 m high, axles 5.79 m apart.

Length, width, height and axles are the maker's. Everything that shows outside is measured in two pictures of the airport's own buses, number 03
from the left and number 09 from the right, whose cameras were worked out together. They agree within 3 cm. The tail, the underside and most of
the inside are not in any picture. The door leaves are a model of their own, because they swing into the bus.
"""
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString
from shapely.ops import linemerge, unary_union

import labels
from fittings import *  # noqa: F403
from bench import Model, Raw, hull, loft

FRONT, REAR, HALF = 5.995, -5.995, 1.345
FRONT_AXLE, REAR_AXLE = 3.38, -2.41
WHEEL = 0.47
ARCH = rounded(rectangle(2.880, -0.6, 3.925, 1.022), 0.27)  # upright beside the wheel, flat above it
SKIRT, FLOOR, WAIST, BAND, EAVE, TOP = 0.27, 0.345, 1.05, 2.455, 2.57, 2.685
CEILING = 2.40
SKIN = 0.035
DOORS = ((-0.20, 1.20), (-5.22, -3.82))
DOOR_LOW, DOOR_HIGH = 0.30, 2.25
DRIVER = 4.60                  # the rear edge of the driver's door, where the roof's black begins; its front edge is where the sides end
WALL = 4.05                    # the wall behind the driver
WHITE_PAINT = (1, 1, 1)
GLOSS = (0.012, 0.012, 0.014)
SILVER = (0.70, 0.71, 0.72)
INSIDE = (0.50, 0.51, 0.52)
DASH = (0.05, 0.052, 0.056)
YELLOW_BAR = (0.85, 0.55, 0.02)
UNIT_WHITE = (0.84, 0.85, 0.85)
COVER = (0.040, 0.042, 0.050)
AMBER = (1.0, 0.45, 0.02)
SEATS = (1.50, 2.00, 2.50)

# The front: how far it reaches in the middle, and where the sides end, at every height. Below the glass it is upright and round at the
# corners, further up it leans back and grows flat, and over the letters it bends into the roof.
MIDDLE = PchipInterpolator([0, 0.98, 1.06, 1.24, 1.50, 1.75, 2.0, 2.15, 2.27, 2.405, 2.50, EAVE],
                           [FRONT, FRONT, 5.955, 5.865, 5.745, 5.62, 5.485, 5.40, 5.33, 5.25, 5.17, 5.08])
SIDES_END = PchipInterpolator([0, 1.06, 1.25, 1.50, 1.81, 2.0, 2.2, 2.35, 2.45, 2.52, EAVE],
                              [5.525, 5.525, 5.515, 5.495, 5.45, 5.395, 5.32, 5.262, 5.185, 5.085, 4.955])
POWER = 3.3
# From the eaves to the flat roof: height, how far the edge has come in, where the sides end, how far the middle reaches. The first ring
# lies hidden behind the skin below it, so that no gap can show.
ROOF = ((EAVE - 0.010, 0.006, 4.965, 5.085), (EAVE + 0.012, 0.010, 4.93, 5.06), (2.610, 0.028, 4.87, 5.00), (2.640, 0.065, 4.80, 4.93),
        (2.662, 0.125, 4.74, 4.86), (2.677, 0.22, 4.69, 4.78), (TOP, 0.42, 4.64, 4.68))


def turn_of(x):
    """The place along the front, -90 to 90 degrees, of a distance from the middle. Equal steps of it are short at the corners."""
    return math.copysign(math.asin(min(abs(x) / HALF, 1.0) ** (POWER / 2)), x)


def curve(t, middle, end, half=HALF):
    """The front seen from above at one height."""
    return math.copysign(half * abs(math.sin(t)) ** (2 / POWER), t), end + (middle - end) * max(math.cos(t), 0.0) ** (2 / POWER)


def front_at(t, z):
    """A point of the front and the way it looks."""
    def point(u, h):
        h = min(h, EAVE)
        x, y = curve(max(-math.pi / 2, min(math.pi / 2, u)), float(MIDDLE(h)), float(SIDES_END(h)))
        return np.array([x, y, h])
    if abs(t) > math.pi / 2 - 1e-6:
        way = np.array([math.copysign(1.0, t), 0.0, 0.0])
    else:
        step = min(0.01, (math.pi / 2 - abs(t)) / 2)
        way = np.cross(point(t, z + 0.01) - point(t, z - 0.01), point(t + step, z) - point(t - step, z))
        way = -way / np.linalg.norm(way)
        way = way if way[1] > 0 else -way
    spot = point(t, z)
    spot[2] = z
    return spot, way


def spot(x, z, out=0.0):
    """A place on the front by its distance from the middle and its height, and the way the front looks there."""
    at_, way = front_at(turn_of(x), z)
    return tuple(at_ + way * out), tuple(way)


def skin(corners, out=0.0, thick=SKIN, rows=None):
    """A piece that lies on the front. Its outline is given as seen from ahead, x and z; no line straight up may cross it twice."""
    shape = corners if hasattr(corners, "bounds") else polygon(*corners)
    x0, z0, x1, z1 = shape.bounds
    ends = {round(turn_of(c[0]), 5) for c in shape.exterior.coords}
    a, b = turn_of(x0), turn_of(x1)
    ends |= {round(a + (b - a) * k / n, 5) for n in [max(2, math.ceil((b - a) / 0.105))] for k in range(n + 1)}
    turns = []
    for t in sorted(ends):
        if not turns or t - turns[-1] > 0.004:
            turns.append(t)
    rows = rows or max(1, math.ceil((z1 - z0) / 0.11) if z1 > 1.0 else 1)
    points = []
    for t in turns:
        x = min(max(curve(t, 1.0, 0.0)[0], x0 + 1e-4), x1 - 1e-4)
        cut = shape.intersection(LineString([(x, z0 - 1), (x, z1 + 1)])).bounds
        low, high = (cut[1], max(cut[3], cut[1] + 0.001)) if cut else (z0, z0 + 0.001)
        for k in range(rows + 1):
            here, way = front_at(t, low + (high - low) * k / rows)
            points += [here + way * out, here + way * (out - thick)]
    n, k = len(turns), rows + 1
    front = lambda i, j: (i * k + j) * 2  # noqa: E731
    back = lambda i, j: (i * k + j) * 2 + 1  # noqa: E731
    faces = []
    for i in range(n - 1):
        for j in range(rows):
            faces.append([front(i, j), front(i, j + 1), front(i + 1, j + 1), front(i + 1, j)])
            faces.append([back(i, j), back(i + 1, j), back(i + 1, j + 1), back(i, j + 1)])
        faces.append([front(i, 0), front(i + 1, 0), back(i + 1, 0), back(i, 0)])
        faces.append([front(i, rows), back(i, rows), back(i + 1, rows), front(i + 1, rows)])
    for j in range(rows):
        faces.append([front(0, j), back(0, j), back(0, j + 1), front(0, j + 1)])
        faces.append([front(n - 1, j), front(n - 1, j + 1), back(n - 1, j + 1), back(n - 1, j)])
    return Raw(points, faces)


def both(corners, s):
    """An outline on the right half of the front, or its mirror picture on the left half."""
    return [(s * x, z) for x, z in corners]


def whole(corners):
    """An outline that is the same on both halves: given from the middle's top round the right side to the middle's foot."""
    return [*corners, *[(-x, z) for x, z in reversed(corners) if x > 0]]


def print_on(m, name, x_left, x_right, z0, z1, mirrored=False, out=0.0025):
    """A label that follows the curve of the front, from its left to its right end as somebody ahead of the bus sees it."""
    u0, v0, u1, v1, _shape, count = labels.place(name)
    if mirrored:
        u0, u1 = u1, u0
    a, b = turn_of(x_left), turn_of(x_right)
    steps, rows = max(2, math.ceil(abs(b - a) / 0.09)), math.ceil((z1 - z0) / 0.045) if z0 > 1.3 else 1
    points, faces, pattern = [], [], []
    for k in range(steps + 1):
        for j in range(rows + 1):
            here, way = front_at(a + (b - a) * k / steps, z0 + (z1 - z0) * j / rows)
            points.append(here + way * out)
    for k in range(steps):
        left, right = (u0 + (u1 - u0) * (k + d) / steps for d in (0, 1))
        for j in range(rows):
            corner = k * (rows + 1) + j
            low, high = (v1 + (v0 - v1) * (j + d) / rows for d in (0, 1))
            faces.append([corner, corner + rows + 1, corner + rows + 2, corner + 1])
            pattern.append([(left, low), (right, low), (right, high), (left, high)])
    versions = ((count + 0.5) / 255.0, (round((v1 - v0) * labels.SIZE) + 0.5) / 255.0 if count > 1 else 0.0, 0.0)
    m.add(Raw(points, faces, pattern), "coat", versions, node="label")


def rear_line(count=5, radius=0.17, half=HALF, inset=0.0):
    """The rear seen from above, from right to left."""
    turn = [math.pi / 2 * k / count for k in range(count + 1)]
    radius = max(radius - inset, 0.02)
    right = [(half - radius + math.cos(t) * radius, REAR + inset + radius - math.sin(t) * radius) for t in turn]
    return right + [(-x, y) for x, y in reversed(right)]


def curtain(line, levels, thick, out=0.0):
    """An upright wall along a line seen from above. A level is a height and how far the wall stands back there."""
    line = np.array(line, float)
    step = np.gradient(line, axis=0)
    way = np.stack([-step[:, 1], step[:, 0]], 1) / np.linalg.norm(step, axis=1)[:, None]
    n, k = len(line), len(levels)
    points = []
    for inward in (-out, thick):
        for z, back in levels:
            points += [(x, y, z) for x, y in line - way * (inward + back)]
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


def _seam(y0, z0, y1, z1, half=0.003):
    return _panel(y0 - half, y1 + half, z0 - half, z1 + half)


def _end(z0, z1, back=0.0, count=12):
    """The front edge of the sides between two heights."""
    return [(float(SIDES_END(z)) - back, z) for z in np.linspace(z0, z1, count)]


def sides(m):
    full = polygon((REAR + 0.17, SKIRT), (5.515, SKIRT), (5.515, 1.0), *_end(1.045, EAVE, 0.004, 22), (REAR + 0.17, EAVE))
    for y0, y1 in DOORS:
        full = full.difference(_panel(y0, y1, SKIRT - 0.01, DOOR_HIGH))
    full = full.difference(ARCH)
    # the white part rises over the front wheels; along the roof it runs forward and comes down in front of the driver's window
    rise = rounded(polygon((2.45, 0.40), (2.53, WAIST + 0.18), (4.60, 1.140), (5.60, 1.056), (5.60, 0.40)), 0.07)
    band = polygon((-7, BAND), (4.70, BAND), (4.94, 2.440), (5.04, 2.405), (5.11, 2.360), (5.165, 2.295), (5.20, 2.225), (5.365, 1.825),
                   *_end(1.810, EAVE, -0.1), (-7, 4))
    white = full.intersection(unary_union([_panel(-7, 7, 0, WAIST), rise, band]))
    black = full.difference(white.buffer(0.002))
    upright = [(-1.17, SKIRT, BAND), (3.46, WAIST, BAND), (DRIVER, SKIRT, EAVE), (1.84, SKIRT, WAIST)]
    upright += [(y, DOOR_HIGH, BAND) for pair in DOORS for y in pair]
    seams = [_seam(y, z0, y, z1, 0.006 if y == DRIVER else 0.003) for y, z0, z1 in upright] + [_seam(2.50, 1.035, DRIVER, 1.035)]
    for seam in seams:
        white, black = white.difference(seam), black.difference(seam)
    low, high = WAIST + 0.09, BAND - 0.14
    panes = [_panel(-3.68, -1.24, low, high), _panel(-1.10, -0.29, low, high), _panel(1.29, 3.40, low, high).difference(rise.buffer(0.08)),
             _panel(3.53, 4.50, 1.62, 2.13), polygon((4.71, 1.26), (5.405, 1.26), (5.375, 1.60), (5.285, 1.89), (4.71, 1.89))]
    panes = [rounded(pane, 0.05) for pane in panes]
    # without the splinters that cutting leaves
    black = black.difference(unary_union(panes)).buffer(-0.0015, join_style="mitre").buffer(0.0015, join_style="mitre")
    for s in (-1, 1):
        x0 = min(s * HALF, s * (HALF - SKIN))
        m.add(slab(white, SKIN, 0.004, 2), "paint", WHITE_PAINT, seen(x0))
        m.add(slab(black, SKIN - 0.004, 0.003, 1), "coat", GLOSS, seen(x0 + 0.002))
        for pane in panes:
            m.add(slab(pane.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), seen(s * (HALF - 0.012) - 0.003), node="glass")
        for y in (-1.745, -2.87):  # two small windows that tilt
            ring = rounded(_panel(y - 0.455, y + 0.455, 1.975, 2.20), 0.03)
            m.add(slab(ring.difference(ring.buffer(-0.016)), 0.014, 0.003, 1), "rubber", BLACK, seen(s * (HALF - 0.010) - 0.007), density=0.4)
        for y, z0, z1 in upright:  # what lies behind the seams
            m.box("dark", SOOT, s * (HALF - SKIN - 0.010), s * (HALF - SKIN - 0.002), y - 0.03, y + 0.03, z0, z1, 0.0, density=0.2)
        m.box("dark", SOOT, s * (HALF - SKIN - 0.010), s * (HALF - SKIN - 0.002), 2.50, DRIVER, 1.005, 1.065, 0.0, density=0.2)
        m.box("dark", SOOT, s * (HALF - SKIN - 0.010), s * (HALF - SKIN - 0.002), 5.47, 5.55, SKIRT, 1.08, 0.0, density=0.2)
        arches(m, s)
        # frames of the doors, and the edge that people step over
        for y0, y1 in DOORS:
            frame = _panel(y0, y1, DOOR_LOW, DOOR_HIGH).difference(_panel(y0 + 0.030, y1 - 0.030, DOOR_LOW - 0.1, DOOR_HIGH - 0.035))
            m.add(slab(frame, 0.10, 0.004, 1), "coat", (0.10, 0.10, 0.11), seen(min(s * (HALF + 0.006), s * (HALF - 0.094))))
            m.box("tread", (0.55, 0.55, 0.52), s * (HALF - 0.16), s * (HALF - 0.004), y0, y1, DOOR_LOW - 0.03, DOOR_LOW + 0.012, 0.004)
            m.box("coat", YELLOW_BAR, s * (HALF - 0.20), s * (HALF - 0.162), y0, y1, DOOR_LOW - 0.01, FLOOR + 0.002, 0.003)
        fittings_of(m, s)
        # the lettering reads forward on the right side and backward on the left, so its middle is not the same
        m.label("shuttle_bna", (s * (HALF + 0.0005), -2.01 - s * 0.035, 0.677), (s, 0, 0), 3.30)
        m.label("shuttle_abm", (s * (HALF + 0.0005), 4.68, 0.744), (s, 0, 0), 1.16)
        m.label("shuttle_maker", (s * (HALF - 0.0015), 4.025, 2.325), (s, 0, 0), 0.86)
        m.label("shuttle_type", (s * (HALF - 0.0015), 4.165, 1.520), (s, 0, 0), 0.64)
        m.label("unit_shuttle", (s * (HALF + 0.0005), 5.36, 0.970), (s, 0, 0), 0.32)


def arches(m, s):
    """The front wheel's arch with a thin lip, and what is dark behind it."""
    above = rectangle(-7, SKIRT, 7, 2)
    edge = ARCH.exterior.intersection(above)
    line = list((edge if edge.geom_type == "LineString" else linemerge(edge)).coords)
    m.add(pipe([(s * (HALF + 0.001), y, z) for y, z in line], 0.010, 6), "rubber", BLACK, density=0.5)
    ring = ARCH.buffer(0.012).difference(ARCH.buffer(-0.002)).intersection(above)
    m.add(slab(ring, 0.46, 0.0), "dark", SOOT, side(ring, s * (HALF - 0.50), s * (HALF - 0.04)), density=0.2)
    m.add(slab(ARCH.buffer(0.01).intersection(above), 0.01, 0.0), "dark", SOOT, seen(s * (HALF - 0.50) - 0.005), density=0.15)


def fittings_of(m, s):
    """Small things on a side: buttons that open the doors, reflectors, the driver's handle, a lamp, the gutter over the driver's window."""
    for y, z in ((1.93, 0.89), (-2.90, 0.925)):
        m.add(turned([(0, 0.014), (0.032, 0.012, 0.004), (0.036, 0)], 18), "coat", RED, facing((s * HALF, y, z), (s, 0, 0)))
        m.add(turned([(0, 0.018), (0.016, 0.017, 0.003), (0.017, 0.010)], 14), "coat", (0.55, 0.75, 0.55), facing((s * HALF, y, z), (s, 0, 0)), density=0.6)
    for y, z in ((1.93, 0.61), (-0.57, 0.64), (-3.38, 0.66), (-5.72, 0.62), (4.33, 0.62)):
        reflector(m, (s * (HALF + 0.001), y, z), (s, 0, 0), 0.10, 0.035, (1.0, 0.40, 0.02), "amber")
    m.box("plastic", BLACK, s * (HALF - 0.004), s * (HALF + 0.008), 4.655, 4.785, 0.895, 1.020, 0.012)
    m.box("coat", (0.06, 0.06, 0.065), s * (HALF + 0.004), s * (HALF + 0.022), 4.675, 4.765, 0.945, 0.975, 0.005, density=0.6)
    # the white lamp on the driver's door is round ahead and straight behind
    shape = rounded(polygon((4.715, 2.280), (4.715, 2.378), (4.845, 2.385), (4.892, 2.350), (4.895, 2.305), (4.855, 2.262)), 0.018)
    m.add(slab(shape, 0.050, 0.014, 3), "plastic", (0.80, 0.81, 0.81), seen(s * (HALF + 0.021) - 0.025), density=0.8)
    m.add(slab(polygon((4.735, 2.283), (4.735, 2.298), (4.850, 2.283), (4.850, 2.270)), 0.052, 0.0), "lamp", (0.95, 0.95, 0.92), seen(s * (HALF + 0.022) - 0.026), density=0.5)
    m.bar("coat", GLOSS, (s * (HALF + 0.010), 4.38, 1.955), (s * (HALF + 0.010), 5.31, 1.955), 0.028, 0.030, 0.006)
    for y in (0.62 + 1.30, 2.70, 4.15, 4.52):  # bolts of the skirt
        m.add(turned([(0, 0.004), (0.011, 0.003), (0.012, 0)], 10), "plastic", (0.12, 0.12, 0.13), facing((s * HALF, y, 0.335), (s, 0, 0)), density=0.3)
    if s < 0:  # the sign for emergencies, and on the other side the warning of high voltage
        m.box("coat", (0.75, 0.05, 0.07), s * (HALF - 0.004), s * (HALF + 0.001), 4.32, 4.48, 1.60, 1.76, 0.002, 1, density=0.6)
        m.box("coat", (0.9, 0.9, 0.9), s * (HALF - 0.004), s * (HALF + 0.0025), 4.375, 4.425, 1.63, 1.73, 0.002, 1, density=0.6)
    else:
        m.add(slab(polygon((3.695, 1.340), (3.765, 1.340), (3.730, 1.400)), 0.005, 0.0), "coat", YELLOW, seen(HALF - 0.003), density=0.6)


# ---------------------------------------------------------------- the front

# as seen from ahead, right half: the lamp, the bumper's middle and corner, the dark lip under it, the silver frame
LAMP = ((1.345, 1.140), (1.170, 1.066), (0.985, 0.679), (1.220, 0.719), (1.333, 0.950), (1.345, 1.058))
GLASS_FOOT, GLASS_HEAD = 1.200, 2.275


def nose(m):
    middle = whole([(0, 0.585), (0.981, 0.674), (0.872, 0.481), (0, 0.420)])
    m.add(skin(middle), "paint", WHITE_PAINT)
    m.add(skin(whole([(0, 0.417), (0.872, 0.477), (1.098, 0.470), (1.243, 0.268), (1.262, 0.232), (0, 0.225)]), 0.004, 0.05), "plastic", (0.050, 0.052, 0.058))
    m.add(skin(whole([(0, 0.300), (0.86, 0.330), (0.86, 0.318), (0, 0.288)]), 0.016, 0.014), "coat", (0.16, 0.165, 0.17), density=0.4)
    # the black mask: below the glass, beside it and over it as far as the eaves
    edge = 1.255
    foot, head = GLASS_FOOT, GLASS_HEAD
    glass = rounded(rectangle(-edge, foot, edge, head), 0.13)
    rim = list(glass.exterior.coords)
    lower = sorted({(round(x, 4), round(z, 4)) for x, z in rim if z < 1.7})
    upper = sorted({(round(x, 4), round(z, 4)) for x, z in rim if z > 1.7})
    below = [(-HALF, 1.142), (-1.170, 1.068), (-1.118, 0.960), (1.118, 0.960), (1.170, 1.068), (HALF, 1.142), (HALF, lower[-1][1]), *reversed(lower), (-HALF, lower[0][1])]
    m.add(skin(below), "coat", GLOSS)
    m.add(skin(whole([(0, 0.958), (1.116, 0.958), (0.985, 0.681), (0, 0.588)]), -0.012, 0.02), "coat", GLOSS)
    m.add(skin([(-HALF, upper[0][1]), *upper, (HALF, upper[-1][1]), (HALF, EAVE), (-HALF, EAVE)]), "coat", GLOSS)
    for s in (-1, 1):
        m.add(skin(both([(edge, lower[-1][1]), (HALF, lower[-1][1]), (HALF, upper[-1][1]), (edge, upper[-1][1])], s)), "coat", GLOSS)
    m.add(skin(glass.buffer(0.004), -0.008, 0.007), "coat", (0, 0, 0), node="glass")
    grille(m)
    for s in (-1, 1):
        m.add(skin(both([(0.987, 0.675), (1.221, 0.716), (1.335, 0.950), (HALF, 1.055), (HALF, SKIRT), (1.246, SKIRT), (1.101, 0.473), (0.879, 0.480)], s)), "paint", WHITE_PAINT)
        headlamp(m, s)
        where, look = spot(s * 1.10, 0.385)
        lamp(m, where, look, 0.10, 0.10, deep=0.018, round_=True)
        mirrors(m, s)
        where, look = spot(s * 1.155, 2.51, -0.006)
        lamp(m, where, look, 0.045, 0.045, deep=0.012, round_=True)
    # the warning stripes lean outward on both corners; the number stands beside them
    print_on(m, "shuttle_stripes", HALF - 0.0001, 1.215, 0.488, 0.603, mirrored=True)
    print_on(m, "shuttle_stripes", -1.215, -HALF + 0.0001, 0.488, 0.603)
    print_on(m, "unit_shuttle", 1.222, 0.928, 0.485, 0.660)
    print_on(m, "unit_shuttle", -0.928, -1.222, 0.485, 0.660)
    print_on(m, "shuttle_front", 0.31, -0.31, 2.316, 2.494)
    for s in (-1, 1):  # both wipers lie along the foot of the glass and cross in the middle
        (a, look), (b, _) = spot(s * 1.0, 1.145, 0.030), spot(-s * 0.02, 1.275 + 0.03 * s, 0.035)
        m.add(turned([(0, 0.035), (0.020, 0.035, 0.004), (0.028, 0)], 12), "coat", BLACK, facing(spot(s * 1.0, 1.145)[0], look))
        bend, _ = spot(s * 0.62, 1.215, 0.045)
        m.pipe("coat", BLACK, [a, (*bend, 0.4), b], 0.010, 6)
        ends = [spot(-s * (0.02 + d), 1.275 + 0.03 * s + u, 0.012)[0] for d, u in ((-0.50, -0.055), (0.42, 0.095))]
        middle_, _ = spot(-s * 0.02, 1.290 + 0.03 * s, 0.014)
        m.pipe("rubber", BLACK, [ends[0], (*middle_, 2.0), ends[1]], 0.009, 6, density=0.4)


def grille(m):
    """A silver frame round a dark opening, with a tab in the middle that carries the maker's name."""
    m.add(skin(whole([(0, 0.93), (1.050, 0.965), (0.976, 0.810), (0, 0.725)]), -0.004, 0.01), "dark", SOOT, density=0.5)
    for k in range(3):
        z = 0.775 + 0.045 * k
        m.add(skin(whole([(0, z + 0.006), (0.99, z + 0.066), (0.985, z + 0.054), (0, z - 0.006)]), 0.004, 0.010), "plastic", (0.045, 0.046, 0.05), density=0.3)
    m.add(skin(whole([(0, 0.987), (1.117, 1.012), (1.043, 0.963), (0.47, 0.932), (0.42, 0.915), (0.33, 0.857), (0.27, 0.840), (0, 0.803)]), 0.030, 0.034), "alloy", SILVER)
    m.add(skin(whole([(0, 0.728), (0.972, 0.813), (0.966, 0.728), (0, 0.625)]), 0.030, 0.034), "alloy", SILVER)
    for s in (-1, 1):
        m.add(skin(both([(1.0428, 0.9625), (1.117, 1.0115), (0.9662, 0.7285), (0.9722, 0.8135)], s), 0.030, 0.034), "alloy", SILVER)
    print_on(m, "shuttle_badge", 0.155, -0.155, 0.852, 0.920, out=0.0325)


def headlamp(m, s):
    """A slanting lamp that climbs from the grille to the driver's door: lenses under a row of indicator lights."""
    m.add(skin(both(LAMP, s), 0.004, 0.030), "plastic", (0.060, 0.066, 0.076))
    m.add(skin(both([(1.030, 0.700), (1.095, 0.815), (1.262, 0.838), (1.205, 0.728)], s), 0.011, 0.010), "lamp", (0.95, 0.96, 0.97))
    m.add(skin(both([(1.120, 0.850), (1.150, 0.905), (1.312, 0.985), (1.285, 0.880)], s), 0.010, 0.010), "chrome", (0.55, 0.57, 0.60))
    for k in range(6):
        t = k / 5
        x, z = 1.166 + 0.112 * t ** 1.2, 0.905 + 0.150 * t ** 0.62
        where, look = spot(s * x, z, 0.004)
        lamp(m, where, look, 0.052, 0.024, "amber", AMBER, "plastic", (0.05, 0.05, 0.06), 0.010)
    m.add(skin(both([(1.180, 1.052), (1.300, 1.105), (1.342, 1.125), (1.342, 1.110), (1.300, 1.088), (1.183, 1.040)], s), 0.009, 0.008), "lamp", (0.80, 0.84, 0.90))


def oval(across, along, count=16, power=2.6):
    """A round-cornered outline of two half widths."""
    turns = [math.tau * k / count for k in range(count)]
    return [(math.copysign(abs(math.cos(t)) ** (2 / power), math.cos(t)) * across, math.copysign(abs(math.sin(t)) ** (2 / power), math.sin(t)) * along)
            for t in turns]


# the middle line of a mirror's arm on the right side, with half its height and half its thickness
MIRROR_ARM = ((1.385, 4.958, 2.300, 0.030, 0.018), (1.388, 4.975, 2.303, 0.052, 0.032), (1.395, 5.030, 2.308, 0.063, 0.040),
              (1.410, 5.150, 2.313, 0.066, 0.042), (1.432, 5.350, 2.302, 0.067, 0.041), (1.450, 5.550, 2.287, 0.061, 0.038),
              (1.463, 5.710, 2.270, 0.053, 0.035), (1.472, 5.820, 2.242, 0.048, 0.034), (1.478, 5.895, 2.190, 0.045, 0.033),
              (1.479, 5.935, 2.115, 0.043, 0.032), (1.474, 5.948, 2.030, 0.036, 0.029), (1.464, 5.952, 1.950, 0.018, 0.018))
# the mirror's housing from top to bottom: its middle, half its width and half its depth
MIRROR_HEAD = ((1.360, 5.840, 2.222, 0.050, 0.022), (1.362, 5.845, 2.205, 0.082, 0.045), (1.366, 5.853, 2.160, 0.097, 0.055),
               (1.372, 5.868, 2.080, 0.101, 0.058), (1.380, 5.890, 1.960, 0.095, 0.054), (1.388, 5.913, 1.850, 0.083, 0.047),
               (1.392, 5.925, 1.790, 0.066, 0.036), (1.394, 5.930, 1.765, 0.036, 0.018))


def mirrors(m, s):
    """A curved arm from the side of the roof that reaches ahead of the corner. The mirror hangs behind its end, turned to the driver."""
    dark = (0.026, 0.027, 0.031)
    line = np.array([p[:3] for p in MIRROR_ARM]) * (s, 1, 1)
    along = np.gradient(line, axis=0)
    rings = []
    for here, way, (*_, high, thick) in zip(line, along, MIRROR_ARM):
        out = np.cross(way, (1.0, 0.0, 0.0))
        out /= np.linalg.norm(out)
        rings.append([tuple(here + np.array([1.0, 0.0, 0.0]) * x + out * z) for x, z in oval(thick, high, 14)])
    m.add(loft(rings, 0.0), "plastic", dark)
    m.box("plastic", dark, s * (HALF - 0.004), s * 1.375, 4.99, 5.13, 2.265, 2.350, 0.012)
    turn = math.radians(-12.0 * s)
    c, d = math.cos(turn), math.sin(turn)
    rings = [[(s * x + u * c - v * d, y + u * d + v * c, z) for u, v in oval(wide, deep, 16, 3.0)] for x, y, z, wide, deep in MIRROR_HEAD]
    m.add(loft(rings[::-1], 0.0), "plastic", dark)
    # the glass: a large one, and under it a small one that shows the kerb
    for low, high in ((1.945, 2.165), (1.815, 1.925)):
        z = (low + high) / 2
        x, y, wide, deep, above, below = (float(np.interp(z + h, [p[2] for p in MIRROR_HEAD[::-1]], [p[k] for p in MIRROR_HEAD[::-1]]))
                                          for k, h in ((0, 0), (1, 0), (3, 0), (4, 0), (1, 0.05), (1, -0.05)))
        lean = (below - above) / 0.1
        look = np.array([d, -c, -lean])
        look /= np.linalg.norm(look)
        w, h = wide * 0.86, (high - low) / 2
        m.add(slab(rounded(rectangle(-w, -h, w, h), 0.025), 0.012, 0.002, 1), "chrome", (0.80, 0.82, 0.84),
              facing((s * x + d * (deep - 0.006), y - c * (deep - 0.006), z), look))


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
    hole = rounded(rectangle(-HALF + 0.42, 1.50, HALF - 0.42, 2.25), 0.06)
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
        for x, kind, color in ((1.12, "red", RED), (0.985, "amber", AMBER)):
            lamp(m, (s * x, REAR + 0.004, 0.86), (0, -1, 0), 0.115, 0.115, kind, color, round_=True)
        lamp(m, (s * 1.05, REAR + 0.004, 0.70), (0, -1, 0), 0.20, 0.07, "lamp", (0.95, 0.95, 0.92))
        lamp(m, (s * 0.95, REAR + 0.004, 2.53), (0, -1, 0), 0.24, 0.045, "red", RED, deep=0.02)
    m.label("shuttle_maker", (0.0, REAR - 0.0005, 1.30), (0, -1, 0), 0.72)
    m.label("unit_shuttle", (0.0, REAR - 0.0005, 2.53), (0, -1, 0), 0.17)
    pintle(m, (0, REAR - 0.03, 0.34), (0, -1, 0), 0.7)


# ---------------------------------------------------------------- the roof

def fan(m, x, y, z, radius=0.23):
    m.add(turned([(radius + 0.026, 0.0), (radius + 0.026, 0.016, 0.004), (radius, 0.016), (radius, 0.0)], 28, True), "plastic", BLACK, at(x, y, z))
    m.add(slab(circle(0, 0, radius + 0.002, 14), 0.004, 0.0), "dark", SOOT, at(x, y, z + 0.002), density=0.3)
    for r in (0.3, 0.55, 0.8):
        r *= radius
        m.add(turned([(r + 0.006, 0.0), (r + 0.006, 0.006), (r, 0.006), (r, 0.0)], 24, True), "coat", BLACK, at(x, y, z + 0.010), density=0.3)
    for turn in (0, 60, 120):
        m.add(block(radius * 2, 0.008, 0.006, 0.0), "coat", BLACK, at(x, y, z + 0.012, (0, 0, turn)), density=0.3)
    m.add(turned([(0, 0.020), (0.05, 0.017, 0.004), (0.055, 0.004)], 14), "coat", (0.25, 0.25, 0.26), at(x, y, z), density=0.4)


def shell(m):
    """The roof with its rounded edge. Ahead of the driver's door it is black, so there are two pieces with a common line."""
    ahead, behind = [], []
    turns = [math.pi * (k / 28 - 0.5) for k in range(29)]
    for z, inset, end, reach in ROOF:
        half = HALF - inset
        ahead.append([(-half, DRIVER, z), *[(*curve(t, reach, end, half), z) for t in turns], (half, DRIVER, z)])
        rear = rear_line(half=half, inset=inset)
        right = [(half, DRIVER + (rear[0][1] - DRIVER) * k / 6) for k in range(6)]
        behind.append([(x, y, z) for x, y in [*right, *rear, *[(-x, y) for x, y in reversed(right)]]])
    for rings, kind, color in ((ahead, "coat", GLOSS), (behind, "paint", WHITE_PAINT)):
        n = len(rings[0])
        around = Raw([p for r in rings for p in r], [[k * n + i, (k + 1) * n + i, (k + 1) * n + i + 1, k * n + i + 1] for k in range(len(rings) - 1) for i in range(n - 1)])
        m.add(Raw(around.points, [f[::-1] if _looks_in(around, f) else f for f in around.faces]), kind, color, density=0.6)
        flat = rings[-1]
        if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(flat, flat[1:] + flat[:1])) < 0:
            flat = flat[::-1]
        m.add(Raw(flat, [list(range(len(flat)))]), kind, color, density=0.6)
    m.bar("dark", SOOT, (-0.93, DRIVER, TOP + 0.0005), (0.93, DRIVER, TOP + 0.0005), 0.012, 0.003, 0.0, density=0.2)


def _looks_in(raw, face):
    a, b, c = (np.array(raw.points[i], float) for i in face[:3])
    way = np.cross(b - a, c - a)
    return way @ np.array([a[0], a[1], 0.6]) < 0


# The driver's cooling unit: height, half its width, its rear and its front end. It has a round nose with openings all round it.
COOLER = ((TOP - 0.045, 0.500, 3.42, 4.805), (TOP + 0.022, 0.497, 3.425, 4.800), (TOP + 0.080, 0.478, 3.445, 4.770), (TOP + 0.135, 0.447, 3.475, 4.715),
          (TOP + 0.158, 0.412, 3.510, 4.665), (TOP + 0.166, 0.370, 3.550, 4.615))


def cooler(m):
    """One sheet of faces in rows and columns; the openings are some of the faces in another material."""
    edges = [-90, *[t for k in range(4) for t in (-62 + 32 * k, -47.5 + 32 * k, -33 + 32 * k)], 90]
    ahead = [math.radians(t) for t in edges]
    rows = []
    for z, half, rear, front in COOLER:
        nose_ = [(math.copysign(half * abs(math.sin(t)) ** (2 / 2.7), t), front - 0.26 + 0.26 * max(math.cos(t), 0.0) ** (2 / 2.7)) for t in ahead]
        corner = [(half - 0.10 + 0.10 * math.cos(t), rear + 0.10 - 0.10 * math.sin(t)) for t in np.linspace(0, math.pi / 2, 5)]
        rows.append([(x, y, z) for x, y in [*nose_, *corner, *[(-x, y) for x, y in reversed(corner)]]])
    n = len(rows[0])
    white, dark = [], []
    for k in range(len(rows) - 1):
        for i in range(n):
            j = (i + 1) % n
            face = [k * n + j, k * n + i, (k + 1) * n + i, (k + 1) * n + j]
            opening = k in (1, 2) and i < len(ahead) - 1 and i % 3 in (1, 2)
            (dark if opening else white).append(face)
    white.append([(len(rows) - 1) * n + i for i in reversed(range(n))])
    points = [p for row in rows for p in row]
    m.add(Raw(points, white), "plastic", UNIT_WHITE)
    m.add(Raw(points, dark), "dark", SOOT, density=0.6)
    fan(m, 0.0, 4.43, COOLER[-1][0], 0.160)


def roof(m):
    shell(m)
    # dark covers along both edges, which slope down behind the driver
    foot = TOP - 0.070
    outline = [(1.306, foot), (1.301, foot + 0.050), (1.285, foot + 0.090), (1.256, foot + 0.125), (1.215, foot + 0.149), (1.165, foot + 0.163),
               (1.100, foot + 0.170), (1.000, foot + 0.170), (1.000, foot + 0.040)]
    stations = [(4.50, 0.05), (4.44, 0.34), (4.30, 0.64), (4.08, 0.88), (3.80, 1.0), (1.0, 1.0), (-2.2, 1.0), (-5.52, 1.0), (-5.62, 0.80), (-5.68, 0.40)]
    for s in (-1, 1):
        # toward its ends a cover sinks into the roof
        rings = [[(s * x, y, foot + (z - foot) * k + (0.012 if (x, z) == outline[-1] else -0.035) * (1 - k)) for x, z in outline] for y, k in stations]
        m.add(loft([list(reversed(r)) for r in rings] if s > 0 else rings), "plastic", COVER)
    # boxes with batteries, and between them the cooling for the passengers
    for y0, y1 in ((0.66, 3.32), (-5.66, -3.24)):
        low, high = [(0.975, 0.0, TOP - 0.02), (0.975, 0.0, TOP + 0.115)], [(0.860, 0.10, TOP + 0.265)]
        m.add(hull([(x * sx, (y0 + d) if sy < 0 else (y1 - d), z) for x, d, z in (*low, *high) for sx in (-1, 1) for sy in (-1, 1)], 0.030, 3), "plastic", UNIT_WHITE)
        middle, long = (y0 + y1) / 2, y1 - y0
        for s in (-1, 1):
            for k in (-0.36, -0.12, 0.12, 0.36):
                m.add(slab(rounded(rectangle(-0.21, -0.028, 0.21, 0.028), 0.012), 0.006, 0.002, 1), "plastic", (0.50, 0.51, 0.51),
                      facing((s * 0.920, middle + long * k, TOP + 0.186), (s * 0.79, 0, 0.61)), density=0.6)
            m.box("plastic", BLACK, s * 0.94, s * 1.01, y0 + 0.05, y0 + 0.17, TOP - 0.02, TOP + 0.05, 0.006, 1)
    m.add(slab(rounded(rectangle(-0.95, -1.30, 0.95, 1.30), 0.10), 0.115, 0.045, 3), "plastic", UNIT_WHITE, at(0, -1.90, TOP - 0.012))
    for x in (-0.62, 0.62):
        for y in (-3.0, -2.45, -1.90, -1.35, -0.80):
            m.add(turned([(0, 0.004), (0.012, 0.003), (0.013, 0)], 8), "plastic", (0.45, 0.46, 0.46), at(x, y, TOP + 0.103), density=0.3)
    m.label("unit_shuttle", (0.0, 2.00, TOP + 0.265), (0, 0, 1), 1.02, up=(0, 1, 0))
    y, long, wide, tall = -0.08, 0.98, 1.84, 0.26
    m.add(hull([(x * sx, y + d * sy, z) for x, d, z in ((wide / 2, long / 2, TOP - 0.02), (wide / 2 - 0.02, long / 2 - 0.04, TOP + 0.06),
                                                       (wide / 2 - 0.12, long / 2 - 0.24, TOP + tall)) for sx in (-1, 1) for sy in (-1, 1)], 0.030, 3), "plastic", UNIT_WHITE)
    lean = math.degrees(math.atan2(0.20, tall - 0.06))
    for sy in (-1, 1):  # dark openings in its sloping ends
        for k in range(4):
            m.add(block((wide - 0.30) / 4 - 0.035, 0.010, tall - 0.11, 0.003, 1), "dark", SOOT,
                  at((k - 1.5) * (wide - 0.30) / 4, y + sy * (long / 2 - 0.138), TOP + 0.030 + tall / 2, (sy * lean, 0, 0)), density=0.5)
    for x in (-0.36, 0.36):
        fan(m, x, y, TOP + tall - 0.001, 0.20)
    cooler(m)
    beacon(m, (0.0, 4.845, TOP - 0.032), 0.064, 0.058)
    m.pipe("coat", BLACK, [(-1.12, 4.55, TOP - 0.03), (-1.14, 4.72, TOP + 0.46)], 0.005, 6)


def underneath(m):
    m.box("dark", SOOT, -HALF + 0.53, HALF - 0.53, REAR + 0.15, 5.6, SKIRT, FLOOR - 0.03, 0.0, density=0.15)
    room = (ARCH.bounds[2] - ARCH.bounds[0]) / 2 + 0.03
    for y0, y1 in ((REAR + 0.15, REAR_AXLE - room), (REAR_AXLE + room, FRONT_AXLE - room), (FRONT_AXLE + room, 5.35)):
        for s in (-1, 1):
            m.box("dark", SOOT, s * (HALF - 0.54), s * (HALF - 0.05), y0, y1, SKIRT + 0.01, FLOOR - 0.03, 0.0, density=0.15)
    for y, out in ((FRONT_AXLE, 1.17), (REAR_AXLE, 1.13)):
        m.pipe("steel", (0.10, 0.10, 0.10), [(-1.0, y, WHEEL), (1.0, y, WHEEL)], 0.05, 10)
        for s in (-1, 1):
            wheel(m, (s * out, y, WHEEL), WHEEL, 0.27, 0.62, s, (0.46, 0.47, 0.49), "alloy", nuts=0, holes=10, sides=40, grooves=4)
            # black caps on the hub and on the nuts, with two red marks
            place = at(s * out, y, WHEEL) @ at(turn=(0, 90 * s, 0))
            m.add(turned([(0, 0.129), (0.106, 0.127, 0.008), (0.121, 0.102, 0.006), (0.124, 0.060)], 28), "plastic", BLACK, place)
            cap = turned([(0, 0.096), (0.010, 0.095, 0.003), (0.016, 0.060)], 8)
            m.add(merged(*[moved(cap, at(math.cos(t) * 0.150, math.sin(t) * 0.150)) for t in np.arange(10) * math.tau / 10]), "plastic", BLACK, place, density=0.4)
            for x, z in ((0.075, 0.02), (-0.03, 0.07)):
                m.add(turned([(0, 0.1305), (0.009, 0.130, 0.001), (0.010, 0.126)], 8), "coat", RED, place @ at(x, z, 0), density=0.3)


# ---------------------------------------------------------------- the passengers' room

# to hold on to: beside the doors, and along the middle (tools/people/place_riders.py keeps cases away from them)
POLES = ((1.06, 1.34), (1.06, -0.34), (1.06, -3.68), (0.34, 2.98), (0.34, -1.00), (0.34, -2.90))
# boxes along the sides, over the wheels: the rear ones are long and carry luggage
BOXES = ((FRONT_AXLE - 0.605, FRONT_AXLE + 0.605), (-3.50, -0.52))
BOX_DEEP, BOX_HIGH = 0.503, 1.085


def cabin(m):
    wide = HALF - SKIN - 0.004
    inner = HALF - BOX_DEEP
    holes = [rectangle(min(s * inner, s * wide * 1.1), y - 0.605, max(s * inner, s * wide * 1.1), y + 0.605) for y in (FRONT_AXLE, REAR_AXLE) for s in (-1, 1)]
    m.add(slab(rectangle(-wide, -5.78, wide, WALL).difference(unary_union(holes)), 0.025, 0.0), "rubber", (0.16, 0.17, 0.18),
          at(0, 0, FLOOR - 0.025), density=0.5)
    m.box("plastic", (0.72, 0.73, 0.73), -wide, wide, REAR + 0.05, 4.80, CEILING, CEILING + 0.015, 0.0, density=0.5)
    for s in (-1, 1):
        m.box("light", (1.0, 0.98, 0.92), s * 0.52, s * 0.60, -5.5, 3.9, CEILING - 0.015, CEILING - 0.001, 0.004)
        for y0, y1 in BOXES:
            m.box("plastic", INSIDE, s * (inner - 0.017), s * inner, y0, y1, FLOOR - 0.01, BOX_HIGH, 0.004)
            m.box("plastic", (0.60, 0.61, 0.62), s * inner, s * wide, y0, y1, BOX_HIGH - 0.018, BOX_HIGH, 0.004)
            for y in (y0 + 0.007, y1 - 0.007):
                m.box("plastic", INSIDE, s * inner, s * wide, y - 0.007, y + 0.007, FLOOR - 0.01, BOX_HIGH - 0.019, 0.003)
        y0, y1 = BOXES[1]
        rail(m, [(s * 0.86, y1 - 0.12, BOX_HIGH), (s * 0.86, y1 - 0.12, BOX_HIGH + 0.24, 0.06), (s * 0.86, y0 + 0.12, BOX_HIGH + 0.24, 0.06),
                 (s * 0.86, y0 + 0.12, BOX_HIGH)], 0.015, "coat", YELLOW_BAR)
        # rails to hold on to, along the ceiling and beside the doors
        high = 1.97
        rail(m, [(s * 0.62, -5.5, CEILING), (s * 0.62, -5.5, high, 0.08), (s * 0.62, 3.7, high, 0.08), (s * 0.62, 3.7, CEILING)], 0.017, "coat", YELLOW_BAR)
        for y in np.arange(-5.1, 3.6, 0.62):
            m.add(sheet([(0.0, 0.0), (0.0, -0.13)], 0.022, 0.003), "cloth", (0.06, 0.06, 0.065), at(s * 0.62, float(y), high - 0.015, (0, 0, 90)), density=0.3)
            m.add(turned([(0.055, 0.008), (0.066, 0.008), (0.066, -0.008), (0.055, -0.008)], 16, True), "plastic", (0.80, 0.50, 0.02),
                  at(s * 0.62, float(y), high - 0.20, (90, 0, 90)), density=0.3)
        for x, y in POLES:
            rail(m, [(s * x, y, FLOOR), (s * x, y, CEILING)], 0.017, "coat", YELLOW_BAR)
        # seats between the front door and the front wheels
        m.box("plastic", INSIDE, s * (HALF - 0.52), s * wide, 1.27, FRONT_AXLE - 0.610, FLOOR - 0.01, 0.78, 0.02)
        for y in SEATS:
            with m.frame(at(s * 0.80, y, 0.74, (0, 0, 90 * s))):
                seat(m, (0, 0, 0), 0.45, (0.05, 0.09, 0.17), 8, 0.46, 0.42)
    m.box("plastic", INSIDE, -wide, wide, -5.84, -5.78, FLOOR - 0.01, 1.44, 0.01)
    m.box("screen", (0.10, 0.16, 0.22), -0.40, 0.40, WALL - 0.045, WALL - 0.025, 2.06, 2.30, 0.006)


def driver(m):
    wide = HALF - SKIN - 0.004
    ahead = [curve(math.pi * (k / 24 - 0.5) * 0.94, float(MIDDLE(CEILING)) - 0.05, float(SIDES_END(CEILING)) - 0.05, HALF - 0.05) for k in range(25)]
    m.add(slab(polygon((-wide, 4.80), *ahead, (wide, 4.80)), 0.015, 0.0), "plastic", (0.20, 0.20, 0.21), at(0, 0, CEILING), density=0.4)
    # the wall behind the driver, glass above the waist
    wall = rounded(rectangle(-wide, FLOOR, wide, CEILING - 0.005), 0.01)
    pane = rounded(rectangle(-wide + 0.10, 1.22, wide - 0.10, 2.00), 0.06)
    m.add(slab(wall.difference(pane), 0.04, 0.005, 1), "plastic", INSIDE, at(0, WALL + 0.02, 0, (90, 0, 0)))
    m.add(slab(pane.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), at(0, WALL + 0.005, 0, (90, 0, 0)), node="glass")
    m.box("rubber", (0.12, 0.12, 0.13), -wide, wide, WALL + 0.02, 5.48, 0.58, 0.62, 0.0, density=0.4)
    m.box("dark", SOOT, -wide + 0.02, wide - 0.02, 5.44, 5.50, 0.40, 1.02, 0.0, density=0.2)
    # the dash follows the windscreen
    ahead = [curve(math.pi * (k / 24 - 0.5) * 0.80, 5.905, 5.45, 1.27) for k in range(25)]
    shape = polygon(*ahead, (ahead[-1][0], 5.33), (ahead[0][0], 5.33))
    m.add(slab(rounded(shape, 0.03), 0.055, 0.02, 3), "plastic", DASH, at(0, 0, 1.015))
    m.box("plastic", DASH, -1.10, 1.10, 5.34, 5.52, 0.62, 1.03, 0.02)
    m.add(sheet([(5.40, 1.06), (5.32, 1.14, 0.03), (5.21, 1.12)], 0.62, 0.02, 0.006, 2), "plastic", DASH, at(-0.62, 0, 0))
    m.box("screen", (0.10, 0.16, 0.22), -0.80, -0.44, 5.315, 5.325, 1.055, 1.12, 0.0)
    m.box("plastic", BLACK, -0.12, 0.14, 5.36, 5.39, 1.07, 1.26, 0.01)
    m.box("screen", (0.10, 0.16, 0.22), -0.10, 0.12, 5.354, 5.359, 1.09, 1.24, 0.0)
    steering(m, (-0.62, 5.30, 1.00), (-0.62, 5.05, 1.24), 0.22)
    m.box("coat", DASH, -0.80, -0.44, 4.42, 4.82, 0.62, 0.92, 0.02)
    seat(m, (-0.62, 4.86, 0.93), 0.50, (0.06, 0.06, 0.07), 14, 0.74, 0.48)
    extinguisher(m, (0.95, WALL + 0.13, 0.66), 0.44, 0.07)
    m.box("plastic", INSIDE, 0.40, 1.10, WALL + 0.05, 4.75, 0.62, 1.10, 0.03)


# ---------------------------------------------------------------- what moves

def door():
    """One leaf, 0.67 m wide, around its middle at the height of the sill. It looks to +x; half of the leaves are turned round."""
    m = Model("cobus_door", 512)
    m.stands = False
    half, high = 0.333, DOOR_HIGH - DOOR_LOW - 0.045
    leaf = rounded(rectangle(-half, 0.0, half, high), 0.015)
    white = rectangle(-half + 0.045, 0.012, half - 0.045, 0.325)
    hole = rounded(rectangle(-half + 0.050, 0.375, half - 0.050, high - 0.070), 0.04)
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
    m.label("door_hands", (0.0185, 0.0, 1.22), (1, 0, 0), 0.13)
    return m
