"""Ground power unit: a diesel generator under a hood on a four-wheel trailer, about 3.9 m long with its drawbar, and the cable to the aircraft."""
from fittings import *  # noqa: F403
from bench import Model

DARK = (0.05, 0.05, 0.055)
PALE = (0.80, 0.80, 0.78)
HALF, FRONT, BACK = 0.78, 1.42, -1.48
FLOOR, TOP = 0.52, 1.72


def build():
    m = Model("power_unit", 2048)
    trailer(m)
    hood(m)
    panel(m)
    top(m)
    return [m, cable()]


def square(size, tall=None):
    w, h = size / 2, (tall or size) / 2
    c = min(size, tall or size) * 0.12
    return [(w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c), (-w + c, -h)]


def trailer(m):
    for y in (-0.98, 0.98):
        for s in (-1, 1):
            wheel(m, (s * 0.66, y, 0.28), 0.28, 0.17, 0.54, s, PALE, nuts=5, holes=0, sides=30, grooves=3)
            # leaf spring between axle and frame
            for k in range(3):
                m.pipe("steel", STEEL, [(s * 0.46, y - 0.30 + 0.05 * k, 0.40), (s * 0.46, y, 0.335 - 0.012 * k), (s * 0.46, y + 0.30 - 0.05 * k, 0.40)], 0, section=square(0.05, 0.010), density=0.4)
        m.pipe("steel", STEEL, [(-0.58, y, 0.28), (0.58, y, 0.28)], 0, section=square(0.05), density=0.5)
        for s in (-1, 1):
            guard = arch(y, 0.28, 0.335, 168, 12, 12)
            m.add(pipe([(s * 0.66, a, b) for a, b in guard], 0, section=square(0.20, 0.006)), "coat", BLACK, density=0.6)
    for s in (-1, 1):
        m.pipe("coat", DARK, [(s * 0.46, BACK, 0.455), (s * 0.46, FRONT, 0.455)], 0, section=square(0.07, 0.11), density=0.7)
    for y in (BACK + 0.05, -0.3, 0.5, FRONT - 0.05):
        m.box("coat", DARK, -0.46, 0.46, y - 0.03, y + 0.03, 0.42, 0.50, 0.004)
    # turntable and drawbar with its ring, held up by a spring
    m.add(turned([(0.30, 0.0), (0.33, 0.0, 0.004), (0.33, 0.05, 0.004), (0.30, 0.05)], 28), "steel", STEEL, at(0, 0.98, 0.375))
    for s in (-1, 1):
        m.pipe("coat", DARK, [(s * 0.34, 1.12, 0.33), (s * 0.06, 2.10, 0.36)], 0, section=square(0.05), density=0.7)
    m.pipe("coat", DARK, [(0, 2.04, 0.36), (0, 2.30, 0.37)], 0, section=square(0.07), density=0.7)
    ring = [(math.cos(t) * 0.055, 2.37 + math.sin(t) * 0.055, 0.37) for t in [k * math.tau / 18 for k in range(18)]]
    m.add(pipe(ring, 0.017, 10, closed=True), "steel", STEEL)
    m.label("tape_red", (0.0, FRONT + 0.0315, FLOOR + 0.06), (0, 1, 0), 0.60)


def hood(m):
    # floor pan with a rubbing strip, then the hood with rounded edges
    m.box("coat", DARK, -HALF - 0.03, HALF + 0.03, BACK - 0.03, FRONT + 0.03, FLOOR - 0.03, FLOOR + 0.10, 0.012, 2)
    shell = rounded(rectangle(-HALF, FLOOR, HALF, TOP), 0.09)
    m.add(slab(shell, FRONT - BACK, 0.02, 3), "paint", (1, 1, 1), at(0, FRONT, 0, (90, 0, 0)))
    for s in (-1, 1):
        # two doors a side with louvres, hinges, latches
        for y, wide in ((-0.78, 1.16), (0.52, 1.24)):
            door = rounded(rectangle(-wide / 2, -0.42, wide / 2, 0.42), 0.05)
            m.add(slab(door, 0.016, 0.007, 3), "paint", (1, 1, 1), facing((s * HALF, y, 1.13), (s, 0, 0)))
            for d in (-wide / 2 + 0.10, wide / 2 - 0.10):
                latch(m, (s * (HALF + 0.017), y + d, 0.80), (s, 0, 0))
                hinge(m, (s * (HALF + 0.004), y + d, 1.565), (s, 0, 0), (0, 1, 0), 0.10)
            if (s, y) != (1, 0.52):
                louvres(m, (s * (HALF + 0.017), y, 1.20), (s, 0, 0), wide - 0.36, 0.46, 10, deep=0.024)
        m.label("unit_power", (s * (HALF + 0.0175), -0.78, 0.885), (s, 0, 0), 0.36)
        m.label("voltage", (s * (HALF + 0.0175), -0.42 * s - 0.70, 1.49), (s, 0, 0), 0.15)
        m.label("tape_red", (s * (HALF + 0.0310), 0.0, FLOOR + 0.035), (s, 0, 0), 0.9)
        for y in (BACK + 0.10, FRONT - 0.10):
            reflector(m, (s * (HALF + 0.031), y, FLOOR + 0.035), (s, 0, 0), 0.08, 0.035, RED if y < 0 else (1.0, 0.45, 0.02), "red" if y < 0 else "amber")
    # radiator behind a grille at the back, air inlet at the front
    for y, way in ((BACK, -1), (FRONT, 1)):
        frame = rounded(rectangle(-0.58, 0.72, 0.58, 1.52), 0.04)
        m.add(slab(frame.difference(frame.buffer(-0.045)), 0.022, 0.006, 2), "paint", (1, 1, 1), facing((0, y, 0), (0, way, 0)))
        m.add(slab(frame.buffer(-0.04), 0.002, 0.0), "dark", SOOT, facing((0, y, 0), (0, way, 0)))
        mesh_grille(m, (0, y + way * 0.012, 1.12), (0, way, 0), 1.08, 0.72, 0.03, 0.004)
    m.label("unit_power", (0.0, FRONT + 0.001, 1.60), (0, 1, 0), 0.28)
    m.label("unit_power", (0.0, BACK - 0.001, 1.60), (0, -1, 0), 0.28)
    for x in (-0.66, 0.66):
        lamp(m, (x, BACK - 0.032, FLOOR + 0.035), (0, -1, 0), 0.09, 0.055, "red", (0.75, 0.02, 0.015))


def panel(m):
    """The operator's side: gauges behind a small window, switches, and the trays with the cable."""
    x = HALF + 0.017
    with m.frame(facing((x, 0.52, 1.24), (1, 0, 0))):
        plate = rounded(rectangle(-0.44, -0.20, 0.44, 0.24), 0.02)
        m.add(slab(plate.difference(plate.buffer(-0.022)), 0.02, 0.005, 2), "rubber", BLACK)
        m.add(slab(plate.buffer(-0.02), 0.003, 0.0), "coat", (0.10, 0.11, 0.12))
        m.add(slab(rounded(rectangle(-0.40, -0.02, -0.14, 0.19), 0.01), 0.008, 0.002, 1), "screen", (0.08, 0.16, 0.15))
        for k in range(4):
            place = at(-0.05 + 0.13 * k, 0.115, 0.003)
            m.add(turned([(0.050, 0.0), (0.050, 0.012, 0.004), (0.043, 0.012), (0.043, 0.004), (0, 0.004)], 22), "coat", BLACK, place)
            m.add(slab(circle(0, 0, 0.042, 20), 0.001, 0.0), "plastic", (0.85, 0.85, 0.82), place @ at(0, 0, 0.004), density=0.6)
            m.add(block(0.004, 0.032, 0.002, 0.0), "plastic", RED, place @ at(0, 0.006, 0.006, (0, 0, 30 - 25 * k)) , density=0.4)
        for k in range(7):
            m.add(turned([(0, 0.018), (0.012, 0.016, 0.004), (0.014, 0)], 12), "plastic", (RED, (0.05, 0.40, 0.10), YELLOW, BLACK)[k % 4], at(-0.36 + 0.11 * k, -0.10, 0.003), density=0.5)
        m.add(turned([(0, 0.045), (0.034, 0.040, 0.01), (0.034, 0.022, 0.01), (0.014, 0.018), (0.014, 0)], 16), "plastic", RED, at(0.36, -0.02, 0.003))
        m.label("hz400", (-0.27, -0.165, 0.004), (0, 0, 1), 0.20, up=(0, 1, 0))
        m.label("volts28", (0.10, -0.165, 0.004), (0, 0, 1), 0.16, up=(0, 1, 0))
    m.label("plate", (x + 0.0005, 0.90, 0.88), (1, 0, 0), 0.14)
    # cable coiled in the open tray along the side
    for z, y in ((0.60, 0.52), (0.645, 0.54), (0.69, 0.50)):
        loop = [(HALF + 0.02 + 0.055, y + a, z + b) for a, b in ((-0.42, 0.0), (0.42, 0.012))]
        m.pipe("rubber", BLACK, [loop[0], loop[1]], 0.026, 10)
    m.box("coat", DARK, HALF + 0.02, HALF + 0.14, 0.0, 1.06, FLOOR + 0.02, FLOOR + 0.04, 0.003)
    m.box("coat", DARK, HALF + 0.13, HALF + 0.14, 0.0, 1.06, FLOOR + 0.02, FLOOR + 0.14, 0.003)
    m.add(turned([(0, 0.06), (0.05, 0.055, 0.01), (0.055, 0.0)], 18), "plastic", BLACK, facing((HALF + 0.02, -0.10, 0.70), (1, 0, 0)))


def top(m):
    # exhaust with a rain flap, lifting eyes, a beacon, the filler and a lid
    m.add(slab(rounded(rectangle(-0.40, -0.50, 0.40, 0.42), 0.05), 0.022, 0.010, 3), "paint", (1, 1, 1), at(0, 0.60, TOP - 0.006))
    m.pipe("steel", (0.26, 0.17, 0.11), [(0.34, -1.02, TOP - 0.05), (0.34, -1.02, TOP + 0.22, 0.05), (0.34, -1.20, TOP + 0.27)], 0.045, 14, density=0.7)
    m.add(turned([(0.10, 0.0), (0.10, 0.012, 0.004), (0.05, 0.016), (0.046, 0.0)], 18), "coat", BLACK, at(0.34, -1.02, TOP - 0.002))
    m.label("hot", (0.05, -1.02, TOP + 0.0005), (0, 0, 1), 0.18, up=(0, 1, 0))
    louvres(m, (-0.32, -1.0, TOP + 0.001), (0, 0, 1), 0.40, 0.60, 10, up=(0, 1, 0), deep=0.02)
    for x in (-0.55, 0.55):
        for y in (-1.32, 1.26):
            loop = [(x, y - 0.05, TOP - 0.02), (x, y - 0.05, TOP + 0.06, 0.045), (x, y + 0.05, TOP + 0.06, 0.045), (x, y + 0.05, TOP - 0.02)]
            m.pipe("steel", STEEL, loop, 0.011, 8)
    beacon(m, (-0.55, 0.90, TOP - 0.004), 0.055, 0.11)
    m.add(turned([(0, 0.05), (0.05, 0.045, 0.012), (0.055, 0.015), (0.065, 0.012), (0.065, 0)], 20), "coat", (0.12, 0.35, 0.16), at(0.56, -0.40, TOP - 0.02))
    m.label("diesel", (0.56, -0.24, TOP + 0.0005), (0, 0, 1), 0.12, up=(0, 1, 0))


def cable():
    """From the power unit to the plug under the right side of a 737's nose. Zero is the point on the ground under the aircraft's nose tip,
    y points the way the aircraft looks; the unit stands where data/airport/turnaround.tsv puts it."""
    m = Model("power_cable", 512)
    line = [(4.02, 1.55, 0.60), (3.86, 1.55, 0.30, 0.18), (3.55, 1.45, 0.028, 0.20), (2.95, 1.05, 0.028, 0.5), (2.60, -0.10, 0.028, 0.6), (3.05, -1.15, 0.028, 0.5),
            (2.35, -2.10, 0.028, 0.6), (1.35, -2.55, 0.028, 0.35), (1.02, -2.72, 0.60, 0.5), (0.98, -2.74, 1.60)]
    m.pipe("rubber", (0.035, 0.035, 0.038), line, 0.028, 10, step=20, density=0.7)
    # the plug with its yellow grip and the strap that takes the weight
    m.add(turned([(0, 0.30), (0.055, 0.30, 0.01), (0.060, 0.10, 0.02), (0.040, 0.0, 0.01), (0, 0.0)], 18), "rubber", (0.85, 0.55, 0.02), at(0.98, -2.74, 1.55, (4, 0, 0)))
    for k, y in enumerate((-0.05, -0.62, -1.75)):
        x = (2.62, 2.86, 2.62)[k]
        m.box("vinyl", (0.85, 0.55, 0.02), x - 0.05, x + 0.05, y - 0.05, y + 0.05, 0.004, 0.064, 0.015, density=0.4)
    return m
