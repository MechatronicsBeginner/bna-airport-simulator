"""What the ramp trucks share: a tilt cab of the size of an Isuzu NPR, the ladder frame and what hangs on it.

The cab is built from panels around a real interior: rounded corner posts and roof are lofted, doors stand in their openings with a
seal behind the gap. `cab` takes the y of the front panel; `running_gear` draws the frame, axles and wheels.
"""
import math

from fittings import *  # noqa: F403
from bench import between, loft

HW = 1.025          # half the width of the cab
RF, RB = 0.17, 0.09  # corner radii in plan, front and back
LONG = 1.75
SILL, EAVE, TOP = 0.70, 2.28, 2.45
WAIST, HEAD = 1.52, 2.28
SKIN = 0.035
FRONT_AXLE = 1.15   # behind the front panel
ARCH_R = 0.49
WHEEL_R, TYRE = 0.40, 0.23

DARK = (0.055, 0.058, 0.065)
TRIM = (0.27, 0.28, 0.29)
CHASSIS = (0.045, 0.047, 0.052)
SEAT = (0.17, 0.19, 0.24)
BUMPER = (0.11, 0.115, 0.125)


def front_y(z):
    """The front of the cab's skin at a height: upright up to the waist, then raked back."""
    if z <= 1.46:
        return 0.0
    if z <= 1.54:
        return -0.025 * (z - 1.46) / 0.08
    return -0.025 - 0.185 * (z - 1.54) / (HEAD - 1.54)


# ---------------------------------------------------------------- the cab

def cab(m, front, unit, stripe, antenna=True):
    """The whole cab. A truck whose body reaches over the roof goes without the antenna."""
    with m.frame(at(0, front, 0)):
        posts(m)
        roof(m)
        sides(m, unit)
        stripes(m, stripe)
        nose(m, unit)
        windscreen(m)
        back(m)
        floor(m)
        interior(m)
        mirrors(m)
        bumper(m)
        roof_gear(m, antenna)
        aprons(m)


def _arc(cx, cy, r, a0, a1, z, count=8):
    return [(cx + math.cos(a0 + (a1 - a0) * k / count) * r, cy + math.sin(a0 + (a1 - a0) * k / count) * r, z) for k in range(count + 1)]


def posts(m):
    """The four rounded corners of the cab."""
    q = math.pi / 2
    levels = [SILL, 0.73, 1.0, 1.46, 1.50, 1.54, 1.90, EAVE]
    for s in (-1, 1):
        rings, rear = [], []
        for z in levels:
            cx, cy = s * (HW - RF), front_y(z) - RF
            a0, a1 = (0.0, q) if s > 0 else (math.pi, q)
            rings.append(_arc(cx, cy, RF, a0, a1, z) + _arc(cx, cy, RF - SKIN, a1, a0, z))
        for z in (SILL, EAVE):
            cx, cy = s * (HW - RB), -LONG + RB
            a0, a1 = (0.0, -q) if s > 0 else (math.pi, 3 * q)
            rear.append(_arc(cx, cy, RB, a0, a1, z, 6) + _arc(cx, cy, RB - SKIN, a1, a0, z, 6))
        m.add(loft(rings, 0.004, 1), "paint", density=0.9)
        m.add(loft(rear, 0.004, 1), "paint", density=0.7)


def _plan(z, inset, front=None):
    """The roof's outline seen from above, at one height, the same number of points each time."""
    q = math.pi / 2
    fy = (front_y(min(z, EAVE)) if front is None else front) - inset
    by = -LONG + inset
    x = HW - inset
    rf, rb = max(0.03, RF - inset * 0.3), max(0.03, RB)
    return (_arc(x - rf, fy - rf, rf, 0, q, z) + _arc(-x + rf, fy - rf, rf, q, 2 * q, z)
            + _arc(-x + rb, by + rb, rb, 2 * q, 3 * q, z) + _arc(x - rb, by + rb, rb, 3 * q, 4 * q, z))


def roof(m):
    steps = [(EAVE, 0.0), (2.33, 0.003), (2.368, 0.014), (2.40, 0.036), (2.424, 0.068), (2.440, 0.115), (2.449, 0.19), (2.45, 0.30)]
    m.add(loft([_plan(z, inset, -0.215) for z, inset in steps], 0.0), "paint")
    # the rain gutter and the pressed ribs on top
    ring = [(x, y, z) for x, y, z in _plan(2.318, -0.004, -0.213)]
    m.add(pipe(ring, 0.006, 6, closed=True), "paint", density=0.4)
    for x in (-0.45, 0.0, 0.45):
        m.add(slab(stadium(x, -1.42, x, -0.62, 0.042), 0.012, 0.006, 1), "paint", place=at(0, 0, 2.442))


def lens(m, where, way, wide, high, kind="lamp", color=(0.9, 0.9, 0.88), deep=0.028):
    """A lamp in a black frame, as `lamp` of the fittings but with far fewer triangles, for a truck carries dozens."""
    place = facing(where, way)
    m.add(block(wide, high, deep, min(wide, high) * 0.16, 1), "plastic", BLACK, place @ at(0, 0, deep / 2))
    m.add(block(wide - 0.022, high - 0.022, 0.010, 0.004, 1), kind, color, place @ at(0, 0, deep))


def round_lens(m, where, way, radius, kind, color):
    place = facing(where, way)
    m.add(turned([(0, 0.022), (radius * 0.78, 0.022), (radius * 0.86, 0.030), (radius, 0.028), (radius, 0)], 12), "plastic", BLACK, place, density=0.5)
    m.add(turned([(0, 0.038), (radius * 0.5, 0.034), (radius * 0.78, 0.022)], 12), kind, color, place)


def marker(m, where, way, color=(1.0, 0.45, 0.02), kind="amber"):
    """A small clearance lamp."""
    m.add(block(0.085, 0.040, 0.030, 0.012, 1), kind, color, facing(where, way))


def _side_outline():
    r = RF - 0.001
    wall = polygon((front_y(SILL) - r, SILL), (-r, 1.46), (front_y(1.54) - r, 1.54), (front_y(EAVE) - r, EAVE),
                   (-LONG + RB - 0.001, EAVE), (-LONG + RB - 0.001, SILL))
    return wall.difference(circle(-FRONT_AXLE, WHEEL_R, ARCH_R, 9.0))


def _door_outline():
    door = polygon((-0.175, 0.755), (-0.175, 1.46), (front_y(1.54) - 0.175, 1.54), (front_y(2.215) - 0.175, 2.215),
                   (-1.255, 2.215), (-1.255, 0.755))
    return rounded(door.difference(circle(-FRONT_AXLE, WHEEL_R, ARCH_R + 0.055, 9.0)), 0.045, 0.02).simplify(0.004)


def sides(m, unit):
    wall, door = _side_outline(), _door_outline()
    window = rounded(polygon((-0.255, 1.56), (front_y(2.135) - 0.26, 2.135), (-1.175, 2.135), (-1.175, 1.56)), 0.075).simplify(0.004)
    frame = wall.difference(door.buffer(0.011))
    leaf = door.difference(window)
    for s in (-1, 1):
        skin = (s * (HW - SKIN), s * HW)
        m.add(slab(frame, SKIN, 0.006, 1), "paint", place=side(frame, *skin))
        m.add(slab(leaf, 0.030, 0.008, 1), "paint", place=side(leaf, s * (HW - 0.027), s * (HW + 0.003)))
        # the seal behind the gap round the door and round its window
        seal = door.buffer(0.03).difference(door.buffer(-0.02)).intersection(wall).simplify(0.006)
        m.add(slab(seal, 0.008, 0.0), "rubber", BLACK, side(seal, s * (HW - 0.040), s * (HW - 0.032)), density=0.3)
        rim = window.buffer(0.022).difference(window.buffer(-0.016)).simplify(0.004)
        m.add(slab(rim, 0.012, 0.0), "rubber", BLACK, side(rim, s * (HW - 0.004), s * (HW + 0.008)), density=0.6)
        pane = window.buffer(0.006)
        m.add(slab(pane, 0.004, 0.0), "coat", (0, 0, 0), side(pane, s * (HW - 0.014), s * (HW - 0.010)), node="glass")
        # the divider of the little front vent window
        m.box("rubber", BLACK, s * (HW - 0.012), s * (HW + 0.004), -0.56, -0.535, 1.55, 2.14, 0.004, 1)
        # inside of the door: a trim panel, an arm rest and the pull
        card = door.buffer(-0.035).difference(window.buffer(0.03)).simplify(0.004)
        m.add(slab(card, 0.016, 0.0), "plastic", TRIM, side(card, s * (HW - 0.045), s * (HW - 0.029)), density=0.4)
        m.box("vinyl", DARK, s * (HW - 0.11), s * (HW - 0.045), -1.05, -0.55, 1.24, 1.30, 0.02, 2)
        # handle in its dish, lock, hinges
        m.add(slab(rounded(rectangle(-1.19, 1.355, -1.00, 1.455), 0.03), 0.004, 0.0015, 1), "plastic", BLACK, side(None, s * (HW + 0.002), s * (HW + 0.006)))
        m.box("plastic", DARK, s * (HW + 0.008), s * (HW + 0.034), -1.18, -1.035, 1.39, 1.425, 0.012, 2)
        m.add(turned([(0, 0.008), (0.014, 0.008, 0.003), (0.017, 0)], 12), "chrome", (0.7, 0.7, 0.72), facing((s * (HW + 0.003), -1.205, 1.33), (s, 0, 0)))
        for z in (0.93, 1.38):
            hinge(m, (s * (HW + 0.003), -0.171, z), (s, 0, 0), (0, 0, 1), 0.10, "coat", (0.55, 0.56, 0.58))
        # a black rubbing strip and a pressed crease above it
        strip = stadium(-0.20, 1.02, -0.64, 1.02, 0.028).union(rectangle(-0.66, 0.992, -0.20, 1.048)).intersection(door.buffer(-0.01))
        m.add(slab(strip, 0.016, 0.006, 2), "plastic", BLACK, side(strip, s * (HW + 0.001), s * (HW + 0.017)))
        m.label(unit, (s * (HW + 0.0035), -0.66, 1.335), (s, 0, 0), 0.34)
        # the post behind the door: a long grab handle, a vent and a marker
        handle(m, (s * HW, -1.335, 1.02), (s * HW, -1.335, 1.98), (s, 0, 0), 0.062, 0.016, "coat", DARK)
        for z in (1.02, 1.98):
            m.add(turned([(0, 0.012), (0.028, 0.012, 0.005), (0.032, 0)], 12), "coat", DARK, facing((s * HW, -1.335, z), (s, 0, 0)))
        louvres(m, (s * (HW + 0.001), -1.51, 1.33), (s, 0, 0), 0.17, 0.22, 7, deep=0.012)
        marker(m, (s * HW, -1.54, 2.19), (s, 0, 0))
        # the flare over the wheel, the well behind it and the step in front of it
        ring = polygon(*arch(-FRONT_AXLE, WHEEL_R, ARCH_R + 0.050, 143, 37, 11), *arch(-FRONT_AXLE, WHEEL_R, ARCH_R - 0.004, 37, 143, 11))
        m.add(slab(ring, 0.055, 0.016, 1), "plastic", BLACK, side(ring, s * (HW - 0.020), s * (HW + 0.035)))
        well = polygon(*arch(-FRONT_AXLE, WHEEL_R, ARCH_R + 0.022, 146, 34, 14), *arch(-FRONT_AXLE, WHEEL_R, ARCH_R + 0.002, 34, 146, 14))
        m.add(slab(well, 0.34, 0.0), "coat", CHASSIS, side(well, s * (HW - 0.36), s * (HW - 0.022)), density=0.3)


def aprons(m):
    """Splash panels behind the front wheels, which close the view under the cab."""
    for s in (-1, 1):
        m.box("plastic", BLACK, s * 0.60, s * (HW - 0.02), -LONG + 0.03, -LONG + 0.05, 0.52, SILL, 0.004, 1)
        m.box("coat", CHASSIS, s * 0.50, s * 0.62, -LONG + 0.02, -LONG + 0.06, 0.66, 0.76, 0.01, 1)


def stripes(m, color):
    """The fleet's colour along the doors, which tells the trucks apart from far away."""
    line = rectangle(-1.73, 1.165, -0.19, 1.235).difference(rectangle(-1.262, 1.0, -1.248, 1.4))
    for s in (-1, 1):
        m.add(slab(line, 0.002, 0.0), "coat", color, side(line, s * (HW + 0.0025), s * (HW + 0.0045)), density=0.5)


def nose(m, unit):
    half = HW - RF + 0.001
    face = rectangle(-half, SILL, half, 1.50)
    grille = rounded(rectangle(-0.50, 0.835, 0.50, 1.085), 0.045)
    lamps = [rounded(rectangle(x - 0.125, 0.845, x + 0.125, 1.035), 0.03) for x in (-0.69, 0.69)]
    plate = face.difference(grille)
    for hole in lamps:
        plate = plate.difference(hole)
    # a slab facing forward mirrors x, which does not matter for a symmetric front
    ahead = facing((0, -SKIN, 0), (0, 1, 0))
    m.add(slab(plate, SKIN, 0.006, 1), "paint", place=ahead)
    # the grille: black surround, dark depth and three bright bars with a badge
    rim = grille.difference(grille.buffer(-0.022))
    m.add(slab(rim, 0.024, 0.007, 1), "plastic", BLACK, facing((0, -0.012, 0), (0, 1, 0)))
    m.add(slab(grille.buffer(0.02), 0.004, 0.0), "dark", SOOT, facing((0, -0.075, 0), (0, 1, 0)), density=0.3)
    for z in (0.885, 0.935, 0.985, 1.035):
        m.box("plastic", DARK, -0.485, 0.485, -0.045, -0.012, z - 0.011, z + 0.011, 0.005, 1)
    for z in (0.91, 1.01):
        m.box("zinc", ZINC, -0.485, 0.485, -0.022, -0.004, z - 0.008, z + 0.008, 0.005, 1)
    for x in (-0.25, 0.25):
        m.box("plastic", BLACK, x - 0.008, x + 0.008, -0.04, -0.008, 0.85, 1.07, 0.003, 1)
    m.add(slab(stadium(-0.055, 0.96, 0.055, 0.96, 0.036), 0.012, 0.005, 1), "chrome", (0.75, 0.76, 0.8), facing((0, -0.008, 0), (0, 1, 0)))
    for s in (-1, 1):
        lens(m, (s * 0.69, -0.022, 0.94), (0, 1, 0), 0.246, 0.186, deep=0.034)
        m.box("plastic", BLACK, s * 0.690 - 0.004, s * 0.690 + 0.004, 0.0, 0.014, 0.855, 1.025, 0.002, 1)
        lens(m, (s * 0.69, -0.008, 1.115), (0, 1, 0), 0.22, 0.06, "amber", (1.0, 0.45, 0.02), 0.022)
    # the lid above the grille, to reach the wipers and fluids
    lid = rounded(rectangle(-0.80, 1.165, 0.80, 1.425), 0.05)
    m.add(slab(lid, 0.012, 0.006, 1), "paint", place=facing((0, -0.005, 0), (0, 1, 0)))
    for x in (-0.55, 0.55):
        hinge(m, (x, 0.0075, 1.415), (0, 1, 0), (1, 0, 0), 0.11, "coat", (0.6, 0.6, 0.62))
        bolt(m, (x * 1.3, 0.007, 1.20), (0, 1, 0), 0.010)
    m.label(unit, (0, 0.0075, 1.27), (0, 1, 0), 0.34)
    # the black cowl below the windscreen with its air slots
    cowl = polygon((-0.075, 1.470), (0.010, 1.470), (0.012, 1.495), (-0.035, 1.545), (-0.075, 1.545))
    m.add(slab(cowl, 2 * half, 0.006, 2), "plastic", BLACK, side(cowl, -half, half))
    for x in range(-6, 7):
        if abs(x) > 1:
            m.box("dark", SOOT, x * 0.11 - 0.035, x * 0.11 + 0.035, -0.022, -0.010, 1.514, 1.526, 0.0, density=0.3)


def windscreen(m):
    a, b = (front_y(1.545), 1.545), (front_y(EAVE), EAVE + 0.005)
    lean = math.degrees(math.atan2(a[0] - b[0], b[1] - a[1]))
    high = math.dist(a, b)
    half = HW - RF + 0.004
    with m.frame(at(0, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (lean, 0, 0))):
        hole = rounded(rectangle(-half + 0.022, -high / 2 + 0.035, half - 0.022, high / 2 - 0.045), 0.09)
        band = rectangle(-half, -high / 2 - 0.004, half, high / 2).difference(hole)
        m.add(slab(band, 0.022, 0.006, 1), "plastic", BLACK, facing((0, -0.026, 0), (0, 1, 0)))
        rubber = hole.buffer(0.012).difference(hole.buffer(-0.016))
        m.add(slab(rubber, 0.012, 0.004, 1), "rubber", BLACK, facing((0, -0.010, 0), (0, 1, 0)), density=0.6)
        m.add(slab(hole.buffer(0.004), 0.004, 0.0), "coat", (0, 0, 0), facing((0, -0.012, 0), (0, 1, 0)), node="glass")
        low = -high / 2
        for pivot, tip in ((-0.56, -0.08), (0.14, 0.62)):
            m.add(turned([(0, 0.03), (0.016, 0.03, 0.004), (0.022, 0)], 12), "coat", BLACK, facing((pivot, -0.004, low + 0.005), (0, 1, 0)))
            m.pipe("coat", BLACK, [(pivot, 0.022, low + 0.008), (pivot + 0.03, 0.03, low + 0.04), (tip, 0.024, low + 0.14)], 0.007, 6)
            m.bar("rubber", BLACK, (tip - 0.30, 0.010, low + 0.085), (tip + 0.20, 0.010, low + 0.185), 0.014, 0.016, 0.0, density=0.4)


def back(m):
    half = HW - RB + 0.001
    wall = rectangle(-half, SILL, half, EAVE)
    window = rounded(rectangle(-0.55, 1.70, 0.55, 2.08), 0.07)
    place = facing((0, -LONG + SKIN, 0), (0, -1, 0))
    m.add(slab(wall.difference(window), SKIN, 0.006, 1), "paint", place=place)
    rim = window.buffer(0.022).difference(window.buffer(-0.016))
    m.add(slab(rim, 0.012, 0.004, 1), "rubber", BLACK, facing((0, -LONG + 0.006, 0), (0, -1, 0)), density=0.6)
    m.add(slab(window.buffer(0.006), 0.004, 0.0), "coat", (0, 0, 0), facing((0, -LONG + 0.012, 0), (0, -1, 0)), node="glass")
    # pressed ribs and the two rubber buffers of the tilt
    for z in (1.10, 1.42):
        m.add(slab(stadium(-0.74, z, 0.74, z, 0.035), 0.010, 0.005, 1), "paint", place=facing((0, -LONG + 0.001, 0), (0, -1, 0)))
    for x in (-0.62, 0.62):
        m.box("rubber", BLACK, x - 0.05, x + 0.05, -LONG - 0.035, -LONG, 0.75, 0.83, 0.012, 2)


def floor(m):
    m.box("coat", CHASSIS, -0.66, 0.66, -LONG + 0.03, -0.035, SILL, 0.76, 0.008, 1)
    for s in (-1, 1):
        m.box("coat", CHASSIS, s * 0.64, s * (HW - 0.03), -0.62, -0.035, SILL, 0.76, 0.008, 1)
        m.box("coat", CHASSIS, s * 0.64, s * (HW - 0.03), -LONG + 0.03, -1.66, SILL, 0.76, 0.008, 1)


def interior(m):
    half = HW - 0.05
    dash = polygon((-0.075, 1.10), (-0.075, 1.53), (-0.30, 1.56), (-0.45, 1.51), (-0.48, 1.33), (-0.34, 1.24), (-0.28, 1.10))
    m.add(slab(rounded(dash, 0.035), 2 * half, 0.012, 1), "plastic", TRIM, side(dash, -half, half), density=0.5)
    # the hood over the instruments, the radio stack and the switches
    m.add(block(0.52, 0.16, 0.10, 0.04, 3), "plastic", DARK, at(-0.52, -0.40, 1.555, (-10, 0, 0)))
    for x, r in ((-0.64, 0.045), (-0.52, 0.055), (-0.40, 0.045)):
        gauge(m, (x, -0.487, 1.535), (0, -1, 0.15), r)
    m.box("plastic", DARK, -0.14, 0.20, -0.52, -0.42, 1.16, 1.46, 0.015, 2)
    m.box("screen", (0.10, 0.16, 0.2), -0.09, 0.15, -0.524, -0.515, 1.33, 1.43, 0.003, 1)
    for x in (-0.08, -0.01, 0.06, 0.13):
        m.add(turned([(0, 0.022), (0.016, 0.022, 0.004), (0.019, 0)], 10), "plastic", BLACK, facing((x, -0.52, 1.24), (0, -1, 0)))
    steering(m, (-0.52, -0.36, 1.28), (-0.52, -0.62, 1.56), 0.22)
    # engine hump between the seats, gear lever and hand brake
    m.box("vinyl", DARK, -0.17, 0.17, -1.55, -0.35, 0.76, 1.04, 0.07, 2)
    m.pipe("coat", BLACK, [(-0.08, -0.62, 1.04), (-0.12, -0.60, 1.24, 0.05), (-0.16, -0.66, 1.36)], 0.012, 8)
    m.add(turned([(0, 0.05), (0.028, 0.038, 0.016), (0.022, 0.0), (0, 0)], 12), "plastic", BLACK, at(-0.16, -0.66, 1.35))
    m.pipe("coat", BLACK, [(0.10, -0.95, 1.04), (0.10, -0.80, 1.20)], 0.015, 8)
    for x, wide in ((-0.55, 0.52), (0.52, 0.66)):
        m.box("plastic", TRIM, x - wide / 2 + 0.03, x + wide / 2 - 0.03, -1.55, -1.05, 0.76, 1.12, 0.02, 2)
        seat(m, (x, -0.98, 1.17), wide, SEAT, 10, 0.60, 0.50)
        for side_ in ((0,) if wide < 0.6 else (-0.16, 0.16)):
            m.pipe("zinc", ZINC, [(x + side_ - 0.05, -1.56, 1.79), (x + side_ - 0.05, -1.575, 1.92)], 0.008, 6)
            m.pipe("zinc", ZINC, [(x + side_ + 0.05, -1.56, 1.79), (x + side_ + 0.05, -1.575, 1.92)], 0.008, 6)
            m.add(block(0.22, 0.09, 0.14, 0.04, 1), "vinyl", SEAT, at(x + side_, -1.575, 1.95))
        # the belt
        m.bar("cloth", (0.02, 0.02, 0.022), (x + wide * 0.45, -1.52, 1.86), (x - wide * 0.35, -1.33, 1.28), 0.045, 0.006, 0.0, up=(0, 1, 0))
    for x in (-0.50, 0.50):
        m.add(block(0.55, 0.20, 0.022, 0.009, 1), "vinyl", TRIM, at(x, -0.40, 2.225, (12, 0, 0)))
    # lining under the roof and on the back wall
    m.box("plastic", (0.42, 0.42, 0.40), -0.93, 0.93, -1.66, -0.34, 2.255, 2.272, 0.004, 1, density=0.3)
    for z0, z1 in ((0.76, 1.66), (2.12, 2.255)):
        m.box("plastic", TRIM, -0.93, 0.93, -LONG + 0.036, -LONG + 0.046, z0, z1, 0.003, 1, density=0.3)


def mirrors(m):
    for s in (-1, 1):
        x = s * 1.235
        arm = [(s * HW, -0.20, 1.45), (x, -0.02, 1.49, 0.06), (x, -0.02, 2.14, 0.06), (s * (HW - 0.04), -0.30, 2.20)]
        m.pipe("coat", DARK, arm, 0.014, 8)
        for y, z in ((-0.20, 1.45), (-0.295, 2.195)):
            m.add(block(0.016, 0.09, 0.07, 0.006, 1), "coat", DARK, at(s * (HW + 0.006), y, z))
            for d in (-0.028, 0.028):
                bolt(m, (s * (HW + 0.014), y + d, z), (s, 0, 0), 0.007)
        glass_mirror(m, (x + s * 0.015, -0.05, 1.89), 0.19, 0.36)
        glass_mirror(m, (x + s * 0.015, -0.05, 1.59), 0.19, 0.16)


def glass_mirror(m, where, wide, high):
    """A mirror head whose glass looks back."""
    place = facing(where, (0, -1, 0))
    m.add(block(wide, high, 0.065, 0.028, 2), "plastic", BLACK, place @ at(0, 0, -0.03))
    m.add(block(wide - 0.03, high - 0.03, 0.006, 0.002, 1), "chrome", (0.8, 0.82, 0.85), place @ at(0, 0, 0.004))


def bumper(m):
    outer = polygon((-HW - 0.012, -0.60), (HW + 0.012, -0.60), (HW + 0.012, -0.04), (HW - 0.04, 0.07), (HW - 0.16, 0.12),
                    (-HW + 0.16, 0.12), (-HW + 0.04, 0.07), (-HW - 0.012, -0.04))
    shape = outer.difference(rectangle(-0.90, -0.80, 0.90, -0.02))
    m.add(slab(shape, 0.25, 0.035, 2), "coat", BUMPER, at(0, 0, 0.47))
    # the slot that lets air in, fog lamps, plate, tow eyes and the step plates at the doors
    m.add(slab(rounded(rectangle(-0.42, 0.525, 0.42, 0.625), 0.04), 0.006, 0.002, 1), "dark", SOOT, facing((0, 0.1175, 0), (0, 1, 0)))
    for z in (0.55, 0.575, 0.60):
        m.box("plastic", BLACK, -0.41, 0.41, 0.118, 0.128, z - 0.005, z + 0.005, 0.002, 1)
    for s in (-1, 1):
        lens(m, (s * 0.66, 0.108, 0.585), (0, 1, 0), 0.19, 0.095)
        m.pipe("steel", STEEL, [(s * 0.50, 0.11, 0.53), (s * 0.50, 0.17, 0.53, 0.02), (s * 0.55, 0.17, 0.53, 0.02), (s * 0.55, 0.11, 0.53)], 0.011, 8)
        # the step tread on the bumper's end and the lower step in its box, which hangs from the cab's sill
        m.box("tread", (0.45, 0.46, 0.47), s * 0.86, s * (HW + 0.004), -0.57, -0.17, 0.718, 0.730, 0.003, 1)
        box_ = polygon((-0.60, 0.36), (-0.12, 0.36), (-0.12, 0.48), (-0.60, 0.48))
        m.add(slab(rounded(box_, 0.03), 0.014, 0.004, 1), "coat", BUMPER, side(box_, s * (HW - 0.008), s * (HW + 0.006)))
        for y in (-0.60, -0.134):
            m.box("coat", BUMPER, s * 0.84, s * HW, y, y + 0.014, 0.36, 0.48, 0.004, 1)
        m.box("tread", (0.45, 0.46, 0.47), s * 0.84, s * (HW + 0.02), -0.58, -0.13, 0.352, 0.372, 0.004, 1)
        reflector(m, (s * (HW + 0.013), -0.10, 0.60), (s, 0, 0), 0.09, 0.045, (1.0, 0.45, 0.02), "amber")
    m.label("plate", (0, 0.1215, 0.685), (0, 1, 0), 0.20)


def roof_gear(m, antenna):
    m.box("coat", DARK, -0.45, 0.45, -0.55, -0.43, 2.445, 2.475, 0.008, 1)
    for x in (-0.33, 0.33):
        beacon(m, (x, -0.49, 2.473), 0.055, 0.085)
    for x in (-0.82, -0.12, 0.0, 0.12, 0.82):
        z = 2.395 if abs(x) > 0.5 else 2.405
        marker(m, (x, -0.252, z), (0, 1, 0.5))
    if antenna:
        m.pipe("coat", BLACK, [(0.72, -1.55, 2.44), (0.72, -1.56, 2.50), (0.72, -1.70, 2.98)], 0.005, 6)


# ---------------------------------------------------------------- frame, axles, wheels

def truck_wheel(m, where, s, paint=(0.62, 0.64, 0.66), dish=0.07, inner=False):
    """A truck wheel: ten of them stand under one truck, so it spends fewer triangles than the fittings' wheel."""
    r, w, h = WHEEL_R, TYRE / 2, WHEEL_R * 0.57
    m.turns(at(*where), r, TYRE + (0.0 if inner else 0.20))
    line = [(h, -w * 0.74), (r * 0.80, -w), (r * 0.95, -w * 0.90), (r, -w * 0.70)]
    for c in () if inner else (-0.30, 0.30):
        line += [(r, w * (c - 0.09)), (r - 0.014, w * (c - 0.05)), (r - 0.014, w * (c + 0.05)), (r, w * (c + 0.09))]
    line += [(r, w * 0.70), (r * 0.95, w * 0.90), (r * 0.80, w), (h, w * 0.74)]
    sides = 12 if inner else 22
    deep = w * (0.80 - dish / 0.12 * 0.45)
    face = [(h, w * 0.70), (h + 0.008, w * 0.84), (h * 0.90, w * 0.66), (h * 0.84, deep), (h * 0.40, deep + 0.012), (h * 0.30, deep + 0.06), (0.0, deep + 0.064)]
    turn = at(*where) @ at(turn=(0, 90 * s, 0))
    m.add(turned(line, sides), "rubber", BLACK, turn)
    m.add(turned(face, sides, looks=1), "coat", paint, turn)
    m.add(turned([(h, -w * 0.72), (0.0, -w * 0.5)], 12, looks=-1), "coat", (0.09, 0.09, 0.10), turn, density=0.3)
    if not inner:
        for k in range(6):
            t = k * math.tau / 6
            m.add(turned([(0, 0.018), (0.012, 0.018), (0.012, 0)], 6), "steel", STEEL, turn @ at(math.cos(t) * h * 0.50, math.sin(t) * h * 0.50, deep + 0.012), density=0.4)
            a = t + math.pi / 6
            m.add(turned([(0, 0.002), (0.030, 0.002)][::-1], 8), "dark", SOOT, turn @ at(math.cos(a) * h * 0.66, math.sin(a) * h * 0.66, deep + 0.010), density=0.4)


def small_extinguisher(m, where, high, radius):
    """A red bottle with its head, valve lever and hose."""
    x, y, z = where
    m.add(turned([(0, high), (radius * 0.35, high), (radius * 0.35, high * 0.93), (radius, high * 0.82), (radius, 0.012), (radius * 0.9, 0), (0, 0)], 12),
          "coat", RED, at(x, y, z))
    m.box("coat", BLACK, x - 0.015, x + 0.015, y - 0.02, y + 0.08, z + high + 0.01, z + high + 0.03, 0.005, 1)
    m.pipe("rubber", BLACK, [(x, y, z + high - 0.01), (x, y - radius - 0.03, z + high - 0.03), (x, y - radius - 0.015, z + high * 0.35)], 0.009, 5)
    m.add(turned([(radius + 0.004, 0.012), (radius + 0.004, -0.012)], 12), "zinc", ZINC, at(x, y, z + high * 0.5))


def running_gear(m, front, rears, end):
    """The ladder frame from under the cab to `end`, one steered axle below the cab and the driven axles at the y in `rears`."""
    axle = front - FRONT_AXLE
    for s in (-1, 1):
        x = s * 0.43
        m.box("coat", CHASSIS, x - 0.006, x + 0.006, end, front - 0.20, 0.60, 0.84, 0.003, 1, density=0.6)
        for z in (0.60, 0.828):
            m.box("coat", CHASSIS, x - s * 0.07, x + s * 0.006, end, front - 0.20, z, z + 0.012, 0.003, 1, density=0.6)
        count = int((front - end - 0.6) / 0.62)
        heads = [(x + s * 0.007, end + 0.2 + 0.62 * k, 0.66 + 0.12 * (k % 2)) for k in range(count)]
        bolt(m, None, (s, 0, 0), 0.012, "coat", CHASSIS, copies=heads)
    y = front - 0.5
    while y > end + 0.2:
        m.box("coat", CHASSIS, -0.43, 0.43, y - 0.04, y + 0.04, 0.64, 0.74, 0.012, 1, density=0.4)
        y -= 1.15
    for s in (-1, 1):
        truck_wheel(m, (s * 0.875, axle, WHEEL_R), s)
        hub(m, (s * 0.955, axle, WHEEL_R), s)
        spring(m, s * 0.50, axle)
    m.pipe("coat", CHASSIS, [(-0.80, axle, 0.38), (-0.55, axle, 0.33, 0.1), (0.55, axle, 0.33, 0.1), (0.80, axle, 0.38)], 0.045, 10)
    m.pipe("steel", STEEL, [(-0.72, axle - 0.20, 0.36), (0.72, axle - 0.20, 0.36)], 0.018, 8)
    for y in rears:
        for s in (-1, 1):
            truck_wheel(m, (s * 1.015, y, WHEEL_R), s, dish=0.16)
            truck_wheel(m, (s * 0.755, y, WHEEL_R), s, (0.45, 0.46, 0.48), inner=True)
            hub(m, (s * 0.99, y, WHEEL_R), s, 0.085, 0.14)
            spring(m, s * 0.54, y)
        m.pipe("coat", CHASSIS, [(-0.95, y, WHEEL_R), (0.95, y, WHEEL_R)], 0.065, 12)
        m.add(turned([(0, 0.20), (0.11, 0.17, 0.06), (0.19, 0.04, 0.05), (0.19, -0.04, 0.05), (0.11, -0.17, 0.06), (0, -0.20)], 18),
              "coat", CHASSIS, at(0, y, WHEEL_R, (-90, 0, 0)), density=0.5)
    # engine sump, gearbox and the shaft to the driven axles
    m.box("coat", (0.09, 0.09, 0.095), -0.28, 0.28, front - 1.05, front - 0.45, 0.42, 0.70, 0.07, 2)
    m.box("alloy", (0.25, 0.25, 0.26), -0.18, 0.18, front - 1.75, front - 1.05, 0.48, 0.70, 0.08, 2)
    last = front - 1.75
    for y in rears:
        m.pipe("steel", STEEL, [(0, last, 0.54 if last == front - 1.75 else WHEEL_R), (0, y + 0.17, WHEEL_R)], 0.042, 12)
        for yy in (last - 0.04, y + 0.22):
            m.add(turned([(0, 0.03), (0.075, 0.03, 0.008), (0.075, -0.03, 0.008), (0, -0.03)], 12), "steel", STEEL,
                  at(0, yy, 0.54 if yy > front - 1.9 else WHEEL_R, (-90, 0, 0)))
        last = y - 0.17


def hub(m, where, s, radius=0.07, long=0.07):
    m.add(turned([(0, long), (radius * 0.6, long, 0.012), (radius * 0.72, long * 0.6), (radius, long * 0.45, 0.008), (radius, 0)], 8),
          "steel", STEEL, facing(where, (s, 0, 0)), density=0.5)


def spring(m, x, y):
    """A pack of leaf springs over an axle, with its eyes and the two U-bolts."""
    for k, long in enumerate((0.56, 0.44, 0.30)):
        z = 0.535 - 0.022 * k
        m.pipe("coat", CHASSIS, [(x, y - long, z + 0.075 * long / 0.56), (x, y - long * 0.45, z), (x, y + long * 0.45, z), (x, y + long, z + 0.075 * long / 0.56)],
               0.0, step=45.0, section=[(-0.04, -0.009), (0.04, -0.009), (0.04, 0.009), (-0.04, 0.009)])
    for s in (-0.56, 0.56):
        m.box("coat", CHASSIS, x - 0.05, x + 0.05, y + s - 0.035, y + s + 0.035, 0.575, 0.66, 0.012, 1)
    for dy in (-0.07, 0.07):
        for dx in (-0.048, 0.048):
            m.pipe("steel", STEEL, [(x + dx, y + dy, 0.36), (x + dx, y + dy, 0.56)], 0.008, 5)


def fuel_tank(m, s, y, long=0.90):
    """The truck's own diesel tank on one side of the frame."""
    shape = rounded(rectangle(0.49, 0.40, 0.99, 0.80), 0.13)
    flip = shape if s > 0 else polygon(*[(-a, b) for a, b in shape.exterior.coords])
    flip = flip.simplify(0.006)
    m.add(slab(flip, long, 0.025, 1), "alloy", (0.62, 0.64, 0.66), at(0, y + long / 2, 0, (90, 0, 0)))
    band = flip.buffer(0.008).difference(flip.buffer(-0.001)).simplify(0.004)
    for dy in (-long * 0.3, long * 0.3):
        m.add(slab(band, 0.05, 0.0), "coat", CHASSIS, at(0, y + dy + 0.025, 0, (90, 0, 0)))
    m.add(turned([(0, 0.035), (0.045, 0.035, 0.008), (0.05, 0.012), (0.06, 0.008), (0.06, 0)], 16), "chrome", (0.55, 0.55, 0.55), at(s * 0.86, y + long * 0.05, 0.797))
    m.label("diesel", (s * 0.991, y, 0.62), (s, 0, 0), 0.20)


def battery_box(m, s, y, long=0.55):
    m.box("coat", CHASSIS, s * 0.49, s * 0.95, y - long / 2, y + long / 2, 0.40, 0.76, 0.035, 2)
    m.box("plastic", BLACK, s * 0.95, s * 0.965, y - long / 2 + 0.03, y + long / 2 - 0.03, 0.44, 0.73, 0.01, 1)
    for dy in (-long * 0.27, long * 0.27):
        latch(m, (s * 0.966, y + dy, 0.68), (s, 0, 0))
    m.label("voltage", (s * 0.966, y, 0.55), (s, 0, 0), 0.17)


def exhaust(m, front):
    """A muffler under the frame and a pipe that blows out to the left behind the cab."""
    y = front - 2.25
    m.pipe("steel", (0.30, 0.22, 0.17), [(0.20, front - 0.9, 0.52), (0.20, front - 1.6, 0.47, 0.1), (-0.20, y + 0.45, 0.47, 0.1), (-0.20, y + 0.30, 0.47)], 0.038, 10)
    m.add(turned([(0, 0.34), (0.11, 0.33, 0.03), (0.125, 0.28, 0.02), (0.125, -0.28, 0.02), (0.11, -0.33, 0.03), (0, -0.34)], 18),
          "steel", (0.35, 0.33, 0.31), at(-0.22, y, 0.47, (-90, 0, 0)))
    m.pipe("steel", (0.30, 0.22, 0.17), [(-0.22, y - 0.33, 0.47), (-0.22, y - 0.48, 0.45, 0.1), (-0.74, y - 0.48, 0.45)], 0.040, 12)


def mudguard(m, y0, y1, flap=True, top=0.90):
    """Wings over the driven wheels from y0 (back) to y1 (front), and flaps behind them."""
    low = 0.66
    line = [(y0 - 0.50, low), (y0 - 0.33, top), (y1 + 0.33, top), (y1 + 0.50, low)]
    outer = polygon(*line, *[(y1 + 0.475, low), (y1 + 0.316, top - 0.022), (y0 - 0.316, top - 0.022), (y0 - 0.475, low)])
    for s in (-1, 1):
        m.add(slab(outer, 0.56, 0.007, 2), "plastic", BLACK, side(outer, s * 0.62, s * 1.18))
        for y in (y0 - 0.30, y1 + 0.30):
            m.bar("coat", CHASSIS, (s * 0.44, y, top - 0.04), (s * 0.90, y, top - 0.03), 0.035, 0.022, 0.003)
        if flap:
            m.box("rubber", BLACK, s * 0.64, s * 1.16, y0 - 0.512, y0 - 0.498, 0.20, 0.68, 0.003, 1)
            m.box("zinc", ZINC, s * 0.66, s * 1.14, y0 - 0.522, y0 - 0.512, 0.63, 0.66, 0.002, 1)


def tail_lamps(m, y):
    """The bar at the very back with its lamps, plate and under-run tube. `y` is the back face of the truck."""
    m.box("coat", CHASSIS, -1.14, 1.14, y + 0.02, y + 0.09, 0.62, 0.80, 0.012, 2)
    for s in (-1, 1):
        for x, kind, color in ((1.02, "red", (0.75, 0.02, 0.015)), (0.87, "amber", (1.0, 0.45, 0.02)), (0.72, "lamp", (0.9, 0.9, 0.9))):
            round_lens(m, (s * x, y + 0.024, 0.71), (0, -1, 0), 0.06, kind, color)
        m.box("coat", CHASSIS, s * 0.70 - 0.03, s * 0.70 + 0.03, y + 0.03, y + 0.09, 0.44, 0.63, 0.008, 1)
    m.box("coat", CHASSIS, -0.95, 0.95, y + 0.01, y + 0.10, 0.44, 0.53, 0.02, 2)
    m.label("tape_red", (0, y + 0.0085, 0.485), (0, -1, 0), 1.80)
    m.label("plate", (-0.30, y + 0.018, 0.70), (0, -1, 0), 0.26)
    pintle(m, (0, y + 0.015, 0.66), size=0.9)
