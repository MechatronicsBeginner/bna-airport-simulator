"""Four-wheeled baggage cart: a steel floor, a frame of square tube under a corrugated roof, blue vinyl curtains and a drawbar.

Body 3.2 m long, 1.5 m wide, 1.95 m high. `cart` is loaded with bags, `cart_empty` travels with its curtains closed.
"""
import random

from shapely.geometry import LineString

from fittings import *  # noqa: F403
from bench import Model, loft, sheet

HALF_LONG, HALF_WIDE = 1.60, 0.75
FLOOR, EAVE = 0.50, 1.88
AXLE, WHEEL = 1.18, 0.20
SHELF = 1.17
DARK = (0.07, 0.072, 0.078)
CURTAIN = (0.055, 0.17, 0.43)

BLACK_BAG, NAVY, GREY_BAG = (0.11, 0.11, 0.12), (0.11, 0.16, 0.32), (0.40, 0.41, 0.43)
WINE, OLIVE, TEAL, TAN = (0.36, 0.06, 0.08), (0.27, 0.29, 0.14), (0.05, 0.55, 0.62), (0.60, 0.45, 0.26)
COLOURS = [BLACK_BAG, BLACK_BAG, BLACK_BAG, NAVY, NAVY, GREY_BAG, GREY_BAG, WINE, WINE, OLIVE]


def build():
    return [cart("cart", True), cart("cart_empty", False)]


def cart(name, loaded):
    m = Model(name, 1024)
    running_gear(m)
    floor(m)
    frame(m)
    end_walls(m)
    roof(m)
    shelf(m)
    drawbar(m)
    if loaded:
        open_curtains(m)
        bags(m)
    else:
        for s in (-1, 1):
            closed_curtain(m, s)
    return m


def square(size):
    h, c = size / 2, size * 0.12
    return [(h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h)]


def tube(m, a, b, size=0.045, kind="paint", color=(1, 1, 1)):
    m.pipe(kind, color, [a, b], 0.0, section=square(size), density=0.7)


def running_gear(m):
    for y in (AXLE, -AXLE):
        for s in (-1, 1):
            wheel(m, (s * 0.655, y, WHEEL), WHEEL, 0.11, 0.55, s, (0.62, 0.63, 0.63), nuts=4, grooves=0, sides=24)
            wheel_back(m, (s * 0.655, y, WHEEL), WHEEL, 0.11, 0.55, s)
            m.add(turned([(0, 0.03), (0.034, 0.03, 0.008), (0.04, 0)], 12), "zinc", ZINC, at(s * 0.70, y, WHEEL, (0, 90 * s, 0)), density=0.4)
            m.box("coat", DARK, s * 0.55, s * 0.595, y - 0.06, y + 0.06, WHEEL - 0.035, WHEEL + 0.07, 0.008)
        m.box("coat", DARK, -0.59, 0.59, y - 0.035, y + 0.035, WHEEL + 0.015, WHEEL + 0.075, 0.008, 2)
    # the back axle hangs on two brackets, the front one turns under a ball race
    for x in (-0.42, 0.42):
        m.box("coat", DARK, x - 0.03, x + 0.03, -AXLE - 0.07, -AXLE + 0.07, 0.27, 0.41, 0.008)
    m.add(turned([(0, 0.018), (0.30, 0.018, 0.004), (0.30, 0)], 32), "steel", STEEL, at(0, AXLE, 0.362))
    m.add(turned([(0, 0.02), (0.33, 0.02, 0.004), (0.33, 0)], 32), "coat", DARK, at(0, AXLE, 0.385))
    m.add(turned([(0, 0.09), (0.10, 0.09, 0.008), (0.10, 0)], 16), "coat", DARK, at(0, AXLE, 0.27))
    for k in range(8):
        t = math.tau * (k + 0.5) / 8
        bolt(m, (math.cos(t) * 0.30, AXLE + math.sin(t) * 0.30, 0.405), (0, 0, 1), 0.012)
    for x in (-0.45, 0.45):
        m.box("coat", DARK, x - 0.03, x + 0.03, -HALF_LONG + 0.03, HALF_LONG - 0.03, 0.405, 0.462, 0.008, 2)


def floor(m):
    # deck plates with seams, a channel around them and a rubber rubbing strip
    for y0, y1 in ((-1.55, -0.535), (-0.529, 0.487), (0.493, 1.55)):
        m.box("steel", (0.36, 0.36, 0.37), -0.70, 0.70, y0, y1, 0.474, FLOOR, 0.003, 1)
    for x in (-0.45, -0.15, 0.15, 0.45):
        m.box("steel", (0.40, 0.40, 0.41), x - 0.02, x + 0.02, -1.52, 1.52, FLOOR - 0.001, FLOOR + 0.004, 0.0018, 1)
    for s in (-1, 1):
        m.box("paint", (1, 1, 1), s * 0.695, s * HALF_WIDE, -HALF_LONG, HALF_LONG, 0.425, FLOOR + 0.012, 0.010, 2)
        m.box("rubber", BLACK, s * 0.748, s * 0.772, -HALF_LONG + 0.08, HALF_LONG - 0.08, 0.448, 0.488, 0.010, 2)
        for k in range(9):
            bolt(m, (s * 0.75, -1.44 + 0.36 * k, 0.437), (s, 0, 0), 0.009)
        m.box("paint", (1, 1, 1), -0.70, 0.70, s * 1.545, s * HALF_LONG, 0.425, FLOOR + 0.012, 0.010, 2)
        for x in (-0.73, 0.73):
            m.add(turned([(0, 0.075), (0.045, 0.075, 0.015), (0.055, 0.0, 0.02), (0.045, -0.075, 0.015), (0, -0.075)], 14), "rubber", BLACK,
                  at(x, s * 1.575, 0.462), density=0.5)
        for y in (-1.25, 0.0, 1.25):
            reflector(m, (s * 0.751, y + 0.12, 0.465), (s, 0, 0), 0.08, 0.03)


def frame(m):
    for s in (-1, 1):
        for y in (-1.55, 1.55):
            tube(m, (s * 0.72, y, FLOOR), (s * 0.72, y, EAVE), 0.055)
            m.box("paint", (1, 1, 1), s * 0.66, s * 0.748, y - 0.045, y + 0.045, FLOOR, FLOOR + 0.022, 0.004)
            m.bar("paint", (1, 1, 1), (s * 0.72, y, EAVE - 0.22), (s * 0.72, y - math.copysign(0.20, y), EAVE - 0.02), 0.03, 0.03)
        tube(m, (s * 0.72, -1.575, EAVE), (s * 0.72, 1.575, EAVE), 0.055)
        # the rail the curtain's rings run on
        m.pipe("zinc", ZINC, [(s * 0.752, -1.53, EAVE - 0.055), (s * 0.752, 1.53, EAVE - 0.055)], 0.008, 8)
        for y in (-1.53, -0.51, 0.51, 1.53):
            m.box("zinc", ZINC, s * 0.735, s * 0.755, y - 0.012, y + 0.012, EAVE - 0.062, EAVE - 0.025, 0.002)
    for y in (-1.55, 0.0, 1.55):
        tube(m, (-0.72, y, EAVE), (0.72, y, EAVE), 0.045)


def end_walls(m):
    for y, way in ((1.555, 1), (-1.555, -1)):
        # a sheet with pressed ribs below, an opening with bars above
        m.box("paint", (1, 1, 1), -0.695, 0.695, y - 0.004, y + 0.004, FLOOR, 1.46, 0.002, 1)
        for x in (-0.46, -0.23, 0.0, 0.23, 0.46):
            m.box("paint", (1, 1, 1), x - 0.035, x + 0.035, y - 0.012, y + 0.012, FLOOR + 0.07, 1.08, 0.010, 2)
        tube(m, (-0.72, y, 1.47), (0.72, y, 1.47), 0.04)
        for x in (-0.36, 0.0, 0.36):
            tube(m, (x, y, 1.47), (x, y, EAVE), 0.025)
        for x in (-0.64, 0.64):
            for z in (0.57, 0.92, 1.40):
                bolt(m, (x, y + way * 0.004, z), (0, way, 0), 0.009)
        face = y + way * 0.0045
        m.label("unit_cart", (0.0, face, 1.30), (0, way, 0), 0.46)
        m.label("no_riders", (-0.47, face, 1.29), (0, way, 0), 0.17)
        m.label("tape_red", (0.0, way * 1.601, 0.462), (0, way, 0), 1.20)
    for x in (-0.55, 0.55):
        lamp(m, (x, -1.60, 0.47), (0, -1, 0), 0.09, 0.05, "red", (0.75, 0.02, 0.015), deep=0.018)
    # a card holder for the flight's tag
    m.box("plastic", BLACK, 0.36, 0.62, 1.558, 1.572, 1.20, 1.40, 0.004)
    m.box("coat", (0.86, 0.80, 0.25), 0.38, 0.60, 1.570, 1.574, 1.22, 1.36, 0.001)


def roof(m):
    wave = []
    steps = 64
    for k in range(steps + 1):
        x = -0.765 + 1.53 * k / steps
        ripple = 0.009 * math.cos(math.tau * k / 4)
        wave.append((x, 1.928 + 0.012 * (1 - (x / 0.765) ** 2) + ripple))
    m.add(sheet(wave, 3.22, 0.004), "paint", (1, 1, 1), at(0, 0, 0, (0, 0, 90)))
    for s in (-1, 1):
        m.box("paint", (1, 1, 1), s * 0.735, s * 0.772, -1.615, 1.615, 1.90, 1.945, 0.008, 2)
        # end boards close the waves
        board = polygon((-0.765, 1.90), (0.765, 1.90), (0.765, 1.935), (0.40, 1.950), (-0.40, 1.950), (-0.765, 1.935))
        m.add(slab(rounded(board, 0.006), 0.022, 0.004, 1), "paint", (1, 1, 1), facing((0, s * 1.613 + 0.011, 0), (0, -1, 0)))
        for x in (-0.62, 0.62):
            reflector(m, (x, s * 1.625, 1.917), (0, s, 0), 0.09, 0.022)


def shelf(m):
    """A half shelf in the front of the cart."""
    for x in (-0.68, -0.34, 0.0, 0.34, 0.68):
        tube(m, (x, 0.08, SHELF - 0.012), (x, 1.55, SHELF - 0.012), 0.022, "steel", STEEL)
    for y in (0.08, 0.80, 1.52):
        tube(m, (-0.72, y, SHELF - 0.038), (0.72, y, SHELF - 0.038), 0.03)
    for s in (-1, 1):
        tube(m, (s * 0.72, 0.08, FLOOR), (s * 0.72, 0.08, EAVE), 0.035)


def drawbar(m):
    nose, high = 2.50, 0.36
    for s in (-1, 1):
        m.pipe("coat", DARK, [(s * 0.34, AXLE + 0.06, 0.24), (s * 0.04, nose - 0.20, high)], 0.0, section=square(0.04), density=0.7)
        m.add(turned([(0, 0.035), (0.025, 0.035, 0.005), (0.025, -0.035, 0.005), (0, -0.035)], 12), "steel", STEEL, at(s * 0.34, AXLE + 0.06, 0.24, (0, 90, 0)))
    m.pipe("coat", DARK, [(-0.20, AXLE + 0.64, 0.29), (0.20, AXLE + 0.64, 0.29)], 0.0, section=square(0.03))
    m.pipe("coat", DARK, [(0, nose - 0.22, high), (0, nose - 0.055, high)], 0.0, section=square(0.055))
    eye = [(math.cos(t) * 0.048, nose + math.sin(t) * 0.048, high) for t in [k * math.tau / 20 for k in range(20)]]
    m.pipe("steel", STEEL, eye, 0.016, 8, closed=True)
    m.pipe("coat", YELLOW, [(-0.07, nose - 0.28, 0.375), (-0.07, nose - 0.17, 0.43, 0.03), (0.07, nose - 0.17, 0.43, 0.03), (0.07, nose - 0.28, 0.375)],
           0.008, 8)
    pintle(m, (0, -HALF_LONG - 0.008, 0.37), size=0.7)


def folds(x, y0, y1, z0, z1, s, waves, deep, thick=0.004):
    """A hanging curtain seen from above is a wavy line from y0 to y1, made solid from z0 to z1."""
    count = waves * 8
    line = [(x + s * deep * math.sin(math.tau * k / 8), y0 + (y1 - y0) * k / count) for k in range(count + 1)]
    band = LineString(line).buffer(thick / 2, cap_style="flat", join_style="mitre", mitre_limit=2)
    return at(0, 0, z0), slab(band, z1 - z0, 0.0)


def open_curtains(m):
    # left side: pushed back to the rear post and strapped there
    place, cloth = folds(-0.742, -1.52, -1.16, 0.53, EAVE - 0.07, -1, 5, 0.030)
    m.add(cloth, "vinyl", CURTAIN, place)
    for z in (0.98, 1.45):
        m.box("cloth", BLACK, -0.785, -0.70, -1.40, -1.355, z - 0.02, z + 0.02, 0.006)
        m.box("zinc", ZINC, -0.79, -0.778, -1.395, -1.36, z - 0.016, z + 0.016, 0.002)
    for k in range(6):
        ring(m, -0.752, -1.50 + 0.064 * k)
    # right side: rolled up under the roof
    z = EAVE - 0.14
    m.add(turned([(0, 1.49), (0.035, 1.49, 0.01), (0.056, 1.46), (0.062, 0.75), (0.052, 0.2), (0.064, -0.5), (0.055, -1.46), (0.035, -1.49, 0.01), (0, -1.49)], 14),
          "vinyl", CURTAIN, at(0.775, 0, z, (90, 0, 0)))
    for y in (-1.25, -0.42, 0.42, 1.25):
        band = [(0.775 + math.cos(t) * 0.067, y, z + math.sin(t) * 0.067) for t in [k * math.tau / 16 for k in range(16)]]
        m.pipe("cloth", BLACK, band, 0.0, closed=True, section=[(-0.003, -0.02), (0.003, -0.02), (0.003, 0.02), (-0.003, 0.02)])
        m.bar("cloth", BLACK, (0.765, y, z + 0.06), (0.752, y, EAVE - 0.055), 0.035, 0.005, 0.001, up=(1, 0, 0))
        m.bar("cloth", BLACK, (0.80, y, z - 0.05), (0.805, y + 0.02, z - 0.22), 0.028, 0.004, 0.001, up=(1, 0, 0))


def ring(m, x, y):
    loop = [(x, y + math.cos(t) * 0.014, EAVE - 0.06 + math.sin(t) * 0.014) for t in [k * math.tau / 10 for k in range(10)]]
    m.pipe("zinc", ZINC, loop, 0.003, 5, closed=True)


def closed_curtain(m, s):
    """Two halves that meet in the middle, strapped down to the floor's edge."""
    for y0, y1, x in ((-1.52, 0.04, 0.752), (-0.02, 1.52, 0.760)):
        place, cloth = folds(s * x, y0, y1, 0.53, EAVE + 0.02, s, 7, 0.013)
        m.add(cloth, "vinyl", CURTAIN, place, density=1.4)
        m.box("vinyl", (0.045, 0.13, 0.34), s * (x - 0.008), s * (x + 0.018), y0 + 0.005, y1 - 0.005, 0.53, 0.575, 0.008, 2)
        m.box("vinyl", (0.045, 0.13, 0.34), s * (x - 0.008), s * (x + 0.018), y0 + 0.005, y1 - 0.005, EAVE - 0.04, EAVE + 0.025, 0.008, 2)
        for y in (y0 + 0.18, (y0 + y1) / 2, y1 - 0.18):
            m.box("cloth", BLACK, s * (x + 0.012), s * (x + 0.024), y - 0.022, y + 0.022, 0.47, 0.72, 0.003)
            m.box("zinc", ZINC, s * (x + 0.020), s * (x + 0.032), y - 0.028, y + 0.028, 0.60, 0.645, 0.003)
    m.box("cloth", BLACK, s * 0.766, s * 0.778, -0.02, 0.03, 0.56, EAVE - 0.04, 0.003)


# ---- bags ----

def suitcase(m, w, d, h, color, style, rng):
    """Standing upright around the origin: w wide, d thick, h tall. Wheels below and a handle on top stay within 3.5 cm."""
    soft = style == "soft"
    kind = "cloth" if soft else "plastic"
    m.add(block(w, d, h, min(d * 0.32, 0.065 if soft else 0.055), 3), kind, color)
    trim = tuple(c * 0.55 for c in color)
    # the zip runs all the way round
    m.add(block(w + 0.008, 0.022, h + 0.008, 0.007, 1), "plastic", trim, density=0.5)
    if soft:
        m.add(block(w * 0.78, 0.028, h * 0.52, 0.014, 2), kind, color, at(0, d / 2 + 0.006, -h * 0.14))
        m.box("plastic", trim, -w * 0.34, w * 0.34, d / 2 + 0.017, d / 2 + 0.024, h * 0.09, h * 0.105, 0.002)
    elif style == "hard":
        for k in (-2, -1, 0, 1, 2):
            m.add(block(0.028, 0.016, h * 0.80, 0.007, 1), kind, color, at(k * w * 0.17, d / 2 - 0.001, 0), density=0.5)
    else:
        # a smooth shell with a moulded field and two buckled straps
        m.add(block(w * 0.72, 0.014, h * 0.72, 0.006, 2), kind, color, at(0, d / 2 - 0.001, 0))
        for z in (-h * 0.22, h * 0.22):
            m.add(block(w + 0.012, d + 0.022, 0.035, 0.008, 1), "cloth", BLACK, at(0, 0, z), density=0.5)
            m.box("plastic", trim, -0.03, 0.03, d / 2 + 0.008, d / 2 + 0.018, z - 0.022, z + 0.022, 0.004)
    # carrying handle, the stump of the pull handle, wheels
    m.pipe("rubber", BLACK, [(-0.07, 0, h / 2 - 0.005), (-0.06, 0, h / 2 + 0.028, 0.02), (0.06, 0, h / 2 + 0.028, 0.02), (0.07, 0, h / 2 - 0.005)],
           0.010, 6, density=0.4)
    for x in (-w * 0.27, w * 0.27):
        m.add(block(0.035, 0.028, 0.022, 0.006, 1), "plastic", BLACK, at(x, -d * 0.22, h / 2 + 0.008), density=0.4)
    for x in (-w / 2 + 0.05, w / 2 - 0.05):
        for y in (-d / 2 + 0.035, d / 2 - 0.035):
            m.add(turned([(0, 0.012), (0.022, 0.012, 0.005), (0.022, -0.012, 0.005), (0, -0.012)], 10), "rubber", BLACK, at(x, y, -h / 2 - 0.014, (0, 90, 0)),
                  density=0.4)
    # a paper tag on its string
    if rng.random() < 0.6:
        m.pipe("zinc", ZINC, [(0.05, 0.0, h / 2 + 0.028), (w * 0.22, d * 0.2, h / 2 + 0.006)], 0.002, 4)
        m.add(block(0.10, 0.052, 0.003, 0.001, 1), "coat", (0.9, 0.9, 0.86), at(w * 0.25, d * 0.22, h / 2 + 0.004, (0, 0, rng.uniform(-30, 30))))


def duffel(m, w, d, h, color, rng):
    """A soft bag lying along x, w long, d deep, h high, around the origin."""
    rings = []
    for f, grow in ((-0.5, 0.55), (-0.46, 0.82), (-0.33, 0.97), (-0.1, 0.90), (0.12, 1.0), (0.34, 0.94), (0.46, 0.80), (0.5, 0.52)):
        points = []
        for k in range(16):
            t = math.tau * k / 16
            c, s = math.cos(t), math.sin(t)
            y = math.copysign(abs(c) ** 0.65, c) * d / 2 * grow
            # flat where it lies, sagging on top
            z = -h / 2 + (math.copysign(abs(s) ** 0.65, s) + 1) * h / 2 * (grow if s > 0 else 1.0)
            if s < 0:
                z = max(z, -h / 2 + (1 - grow) * h * 0.18)
            points.append((f * w, y, z))
        rings.append(points)
    m.add(loft(rings, 0.012, 2), "cloth", color)
    for x in (-w * 0.16, w * 0.16):
        m.pipe("cloth", BLACK, [(x, -d / 2 * 0.96, -h * 0.1), (x, -d * 0.36, h * 0.36, 0.08), (x, -d * 0.05, h / 2 + 0.02, 0.07), (x, d * 0.10, h / 2 - 0.02)],
               0.0, section=[(-0.018, -0.003), (0.018, -0.003), (0.018, 0.003), (-0.018, 0.003)], density=0.4)
    m.pipe("plastic", BLACK, [(-w * 0.36, 0, h * 0.43), (-w * 0.1, 0, h * 0.425), (w * 0.12, 0, h * 0.475), (w * 0.36, 0, h * 0.43)], 0.006, 5)


def backpack(m, w, d, h, color):
    m.add(block(w, d, h, 0.09, 4), "cloth", color)
    m.add(block(w * 0.80, 0.07, h * 0.52, 0.03, 3), "cloth", color, at(0, d / 2 + 0.005, -h * 0.17))
    m.box("plastic", BLACK, -w * 0.32, w * 0.32, d / 2 + 0.033, d / 2 + 0.043, -h * 0.005, h * 0.012, 0.002)
    strap = [(-0.022, -0.005), (0.022, -0.005), (0.022, 0.005), (-0.022, 0.005)]
    for x in (-w * 0.22, w * 0.22):
        m.pipe("cloth", BLACK, [(x, -d / 2 + 0.01, h * 0.34), (x * 1.1, -d / 2 - 0.022, h * 0.12, 0.08), (x * 1.3, -d / 2 - 0.018, -h * 0.28, 0.08),
                                (x * 1.4, -d / 2 + 0.02, -h * 0.42)], 0.0, section=strap, density=0.4)
    m.pipe("cloth", BLACK, [(-0.05, -0.02, h / 2 - 0.012), (-0.03, -0.02, h / 2 + 0.022, 0.02), (0.03, -0.02, h / 2 + 0.022, 0.02), (0.05, -0.02, h / 2 - 0.012)],
           0.008, 6, density=0.4)


def carton(m, w, d, h, color, rng):
    m.add(block(w, d, h, 0.008, 1), "cloth", color)
    m.add(block(0.07, d + 0.003, h + 0.003, 0.001, 1), "plastic", (0.45, 0.31, 0.15), density=0.5)
    m.add(block(0.13, 0.09, 0.002, 0.0006, 1), "coat", (0.9, 0.9, 0.86), at(w * 0.24, d * 0.1, h / 2 + 0.001, (0, 0, 4)))
    m.add(block(0.09, 0.002, 0.09, 0.0006, 1), "coat", (0.62, 0.05, 0.03), at(-w * 0.22, d / 2 + 0.001, 0, (0, 45, 0)))


class Space:
    """A floor to pile bags on: how high each 2 cm square is already filled."""

    CELL = 0.02

    def __init__(self, y0, y1, floor_z, ceiling):
        self.x0, self.y0, self.floor, self.ceiling = -0.685, y0, floor_z, ceiling
        self.nx, self.ny = int(1.37 / self.CELL), int((y1 - y0) / self.CELL)
        self.high = [[floor_z] * self.ny for _ in range(self.nx)]

    def find(self, sx, sy, sz, rng):
        """The lowest well-supported place for a bag of this size, ties broken by chance."""
        nx, ny = math.ceil(sx / self.CELL), math.ceil(sy / self.CELL)
        best = None
        for i in range(0, self.nx - nx + 1, 2):
            for j in range(0, self.ny - ny + 1, 2):
                cells = [h for column in self.high[i:i + nx] for h in column[j:j + ny]]
                z = max(cells)
                if z + sz > self.ceiling:
                    continue
                if sum(h > z - 0.04 for h in cells) < 0.7 * len(cells):
                    continue
                score = z * 4 + abs((j + ny / 2) * self.CELL + self.y0) * 0.03 - abs((i + nx / 2) * self.CELL + self.x0) * 0.2 + rng.random() * 0.25
                if best is None or score < best[0]:
                    best = (score, i, j, nx, ny, z)
        return best

    def take(self, found, top):
        _, i, j, nx, ny, z = found
        for a in range(i, i + nx):
            for b in range(j, j + ny):
                self.high[a][b] = top
        return (self.x0 + (i + nx / 2) * self.CELL, self.y0 + (j + ny / 2) * self.CELL, z)


def bags(m):
    rng = random.Random(1138)
    under = Space(0.10, 1.535, FLOOR + 0.004, SHELF - 0.06)
    over = Space(0.10, 1.535, SHELF, EAVE - 0.09)
    back = Space(-1.535, 0.06, FLOOR + 0.004, EAVE - 0.20)
    # place in the pile, kind of bag, colour
    plan = []
    colours = COLOURS * 4
    rng.shuffle(colours)
    for k in range(34):
        kind = ("hard", "duffel", "soft", "smooth", "hard", "carton", "duffel", "soft", "pack")[k % 9]
        color = colours[k]
        if k in (3, 17):
            color = TEAL
        plan.append((kind, color))
    spaces = [back, under, over, back, back, under, over, back]
    placed = 0
    for k, (kind, color) in enumerate(plan):
        if placed >= 27:
            break
        if kind == "duffel":
            w, d, h = rng.uniform(0.55, 0.70), rng.uniform(0.30, 0.36), rng.uniform(0.25, 0.32)
            ways = [(w, d, h + 0.025, (0, 0, 0)), (d, w, h + 0.025, (0, 0, 90))]
        elif kind == "pack":
            w, d, h = rng.uniform(0.30, 0.36), rng.uniform(0.20, 0.25), rng.uniform(0.42, 0.50)
            ways = [(w, d + 0.05, h + 0.03, (0, 0, 0)), (d + 0.05, w, h + 0.03, (0, 0, 90))]
        elif kind == "carton":
            color = TAN
            w, d, h = rng.uniform(0.38, 0.52), rng.uniform(0.30, 0.40), rng.uniform(0.24, 0.34)
            ways = [(w, d, h, (0, 0, 0)), (d, w, h, (0, 0, 90))]
        else:
            w, d, h = rng.uniform(0.38, 0.48), rng.uniform(0.22, 0.28), rng.uniform(0.54, 0.72)
            tall = h + 0.07
            # standing on its wheels, lying flat or resting on its long edge
            ways = [(w, d, tall, (0, 0, 0)), (d, w, tall, (0, 0, 90)), (w, tall, d + 0.02, (90, 0, 0)), (tall, w, d + 0.02, (90, 0, 90)),
                    (tall, d, w, (0, 90, 0)), (d, tall, w, (0, 90, 90))]
        yaw = rng.uniform(-6.0, 6.0)
        rng.shuffle(ways)
        choices = []
        for turn_index, space in enumerate((spaces[k % len(spaces)], back, under, over)):
            for sx, sy, sz, turn in ways[:3]:
                c, s = math.cos(math.radians(abs(yaw))), math.sin(math.radians(abs(yaw)))
                found = space.find(sx * c + sy * s + 0.008, sx * s + sy * c + 0.008, sz, rng)
                if found:
                    choices.append((found, space, sz, turn))
                    break
            if choices:
                break
        if not choices:
            continue
        found, space, sz, turn = choices[0]
        # nothing rests on a soft bag's round top
        x, y, z = space.take(found, space.ceiling if kind in ("duffel", "pack") else found[5] + sz)
        placed += 1
        with m.frame(at(x, y, z + sz / 2, (0, 0, turn[2] + yaw)) @ at(turn=(turn[0], turn[1], 0))):
            if kind == "duffel":
                with m.frame(at(0, 0, -0.012)):
                    duffel(m, w, d, h, color, rng)
            elif kind == "carton":
                carton(m, w, d, h, color, rng)
            elif kind == "pack":
                backpack(m, w, d, h, color)
            else:
                suitcase(m, w, d, h, color, kind, rng)
    print("bags placed:", placed)
