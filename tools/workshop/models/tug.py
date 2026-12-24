"""Baggage tractor: a welded steel body, two seats, a roof on four posts. About 3.0 m long, 1.5 m wide."""
from fittings import *  # noqa: F403
from bench import Model

FRONT, BACK = 0.92, -0.88
BLUE_BLACK = (0.05, 0.05, 0.055)


def build():
    m = Model("tug", 1024)
    wheels(m)
    body(m)
    nose(m)
    seats(m)
    roof(m)
    tail(m)
    return m


def wheels(m):
    for side in (-1, 1):
        wheel(m, (side * 0.60, FRONT, 0.305), 0.305, 0.17, 0.52, side, (0.80, 0.80, 0.78), nuts=5, holes=0)
        wheel(m, (side * 0.585, BACK, 0.345), 0.345, 0.20, 0.52, side, (0.80, 0.80, 0.78), nuts=6, holes=6)
    for y, z in ((FRONT, 0.305), (BACK, 0.345)):
        m.pipe("steel", STEEL, [(-0.52, y, z), (0.52, y, z)], 0.04, 10)
    m.add(turned([(0, 0.12), (0.11, 0.09, 0.03), (0.13, 0, 0.03), (0.11, -0.09, 0.03), (0, -0.12)], 14), "steel", STEEL, at(0.0, BACK, 0.345, (0, 90, 0)), density=0.4)


def body(m):
    # one steel plate on each side, cut out for the wheels and for stepping in
    plate = polygon((1.44, 0.26), (1.44, 0.86), (1.37, 0.985), (0.36, 1.075), (0.30, 1.05), (0.27, 0.52), (0.20, 0.44), (-0.18, 0.44),
                    (-0.28, 0.54), (-0.32, 0.80), (-0.40, 0.86), (-1.42, 0.86), (-1.46, 0.80), (-1.46, 0.36), (-1.36, 0.27))
    holes = [polygon(*arch(FRONT, 0.33, 0.385, 200, -20), (FRONT + 0.36, 0.1), (FRONT - 0.36, 0.1)),
             polygon(*arch(BACK, 0.37, 0.425, 197, -17), (BACK + 0.41, 0.1), (BACK - 0.41, 0.1))]
    for hole in holes:
        plate = plate.difference(hole)
    plate = rounded(plate, 0.018)
    for s in (-1, 1):
        m.add(slab(plate, 0.014, 0.0035, 2), "paint", (1, 1, 1), side(plate, s * 0.72, s * 0.734))
        # a rolled lip around each arch
        for y, z, r, turn in ((FRONT, 0.33, 0.385, 20), (BACK, 0.37, 0.425, 17)):
            lip = [(s * 0.739, a, b) for a, b in arch(y, z, r, 180 + turn, -turn, 9)]
            m.add(pipe(lip, 0.011, 8), "paint", (1, 1, 1), density=0.6)
        # inner wells keep the light out
        for y, z, r in ((FRONT, 0.33, 0.39), (BACK, 0.37, 0.43)):
            ring = polygon(*arch(y, z, r + 0.012, 190, -10), *arch(y, z, r, -10, 190))
            m.add(slab(ring, 0.30, 0.0), "coat", BLUE_BLACK, side(ring, s * 0.42, s * 0.72), density=0.4)
        m.add(slab(rounded(rectangle(-0.17, 0.40, 0.19, 0.425), 0.0), 0.16, 0.003, 1), "tread", (0.55, 0.55, 0.55), side(None, s * 0.60, s * 0.76))
        m.box("coat", BLACK, s * 0.745, s * 0.755, -0.17, 0.19, 0.30, 0.425, 0.003)
        reflector(m, (s * 0.735, -1.38, 0.62), (s, 0, 0), 0.05, 0.08)
        reflector(m, (s * 0.735, 1.30, 0.62), (s, 0, 0), 0.05, 0.08, (1.0, 0.45, 0.02), "amber")
        m.label("unit_tug", (s * 0.735, 0.60, 0.88), (s, 0, 0), 0.30)
        m.label("no_riders", (s * 0.735, -0.44, 0.74), (s, 0, 0), 0.12)
        m.label("tape_red", (s * 0.735, -0.85, 0.828), (s, 0, 0), 0.80)
        for y in (1.38, 0.40, -1.40):
            bolt(m, (s * 0.734, y, 0.40), (s, 0, 0), 0.010, "coat", (0.25, 0.25, 0.26))
    # what lies between the plates
    m.box("coat", BLUE_BLACK, -0.42, 0.42, -1.40, 1.40, 0.24, 0.46, 0.01)
    m.box("tread", (0.50, 0.50, 0.50), -0.72, 0.72, -0.33, 0.30, 0.425, 0.44, 0.002)
    m.box("coat", BLUE_BLACK, -0.72, 0.72, 0.27, 0.30, 0.44, 0.92, 0.004)
    m.box("paint", (1, 1, 1), -0.72, 0.72, -0.40, -0.34, 0.44, 0.80, 0.012)
    m.pipe("rubber", BLACK, [(-0.3, 0.6, 0.3), (-0.3, 0.2, 0.26, 0.05), (0.2, -0.3, 0.26, 0.05), (0.2, -0.7, 0.32)], 0.014, 6)
    m.pipe("steel", (0.30, 0.20, 0.13), [(0.34, 0.7, 0.30), (0.34, -0.3, 0.25, 0.08), (0.44, -0.6, 0.25, 0.08), (0.44, -1.42, 0.25)], 0.028, 10)


def nose(m):
    # the hood slopes down to the front and its lid stands a little proud of the frame around it
    frame = polygon((1.40, 0.93), (1.365, 0.978), (0.36, 1.068), (0.31, 1.045), (0.31, 0.90), (1.40, 0.90))
    m.add(slab(rounded(frame, 0.006), 1.44, 0.004, 2), "paint", (1, 1, 1), side(frame, -0.72, 0.72))
    slope = (1.365 - 0.36, 0.978 - 1.068)
    lean = math.degrees(math.atan2(slope[1], slope[0]))
    middle = at(0, (1.365 + 0.36) / 2, (0.978 + 1.068) / 2, (lean, 0, 0))
    with m.frame(middle):
        m.add(slab(rounded(rectangle(-0.52, -0.46, 0.52, 0.46), 0.035), 0.022, 0.009, 3), "paint", (1, 1, 1), at(0, 0, 0.002))
        m.add(slab(rounded(rectangle(-0.40, -0.36, 0.40, 0.34), 0.05), 0.010, 0.008, 3), "paint", (1, 1, 1), at(0, 0, 0.022))
        for x in (-0.36, 0.36):
            hinge(m, (x, -0.462, 0.012), (0, -1, 0.3), (1, 0, 0), 0.09)
        for x in (-0.42, 0.42):
            latch(m, (x, 0.40, 0.024), (0, 0, 1), (0, 1, 0))
        louvres(m, (0, -0.22, 0.032), (0, 0, 1), 0.46, 0.12, 6, up=(0, 1, 0), deep=0.02)
        m.label("tape_yellow", (0, 0.425, 0.022), (0, 0, 1), 0.60, up=(0, 1, 0))
    # the front: a plate with the grille and two lamps, and a thick bumper with rubber on it
    face = rounded(rectangle(-0.72, 0.40, 0.72, 0.93), 0.012)
    hole = rounded(rectangle(-0.34, 0.50, 0.34, 0.84), 0.03)
    lamps = [rounded(rectangle(x - 0.105, 0.68, x + 0.105, 0.83), 0.02) for x in (-0.54, 0.54)]
    plate = face.difference(hole).difference(lamps[0]).difference(lamps[1])
    m.add(slab(plate, 0.016, 0.004, 2), "paint", (1, 1, 1), facing((0, 1.424, 0), (0, 1, 0)))
    m.box("dark", SOOT, -0.70, 0.70, 1.22, 1.24, 0.42, 0.90, 0.0)
    m.add(block(0.68, 0.012, 0.045, 0.003, 1), "coat", BLACK, copies=[at(0, 1.42, 0.53 + 0.045 * k, (35, 0, 0)) for k in range(7)], density=0.6)
    for x in (-0.17, 0.17):
        m.box("coat", BLACK, x - 0.006, x + 0.006, 1.40, 1.436, 0.50, 0.84, 0.002, density=0.4)
    for x in (-0.54, 0.54):
        lamp(m, (x, 1.395, 0.755), (0, 1, 0), 0.20, 0.14)
        m.add(slab(rounded(rectangle(-0.055, -0.04, 0.055, 0.04), 0.01), 0.010, 0.002, 1), "amber", (1.0, 0.45, 0.02), facing((x, 1.44, 0.60), (0, 1, 0)), density=0.6)
    m.box("coat", BLACK, -0.745, 0.745, 1.438, 1.478, 0.25, 0.47, 0.008, 2)
    m.box("rubber", BLACK, -0.70, 0.70, 1.476, 1.512, 0.31, 0.41, 0.014, 3)
    for x in (-0.60, -0.2, 0.2, 0.60):
        bolt(m, (x, 1.512, 0.36), (0, 1, 0), 0.010)
    m.box("steel", STEEL, -0.06, 0.06, 1.47, 1.56, 0.27, 0.285, 0.003)
    m.pipe("zinc", ZINC, [(0, 1.53, 0.23), (0, 1.53, 0.45)], 0.012, 8)
    m.label("unit_tug", (0, 1.4405, 0.885), (0, 1, 0), 0.20)


def seats(m):
    # the dash with its gauges, the wheel, levers and pedals
    dash = polygon((0.27, 0.78), (0.27, 1.05), (0.33, 1.105), (0.44, 1.10), (0.44, 0.78))
    m.add(slab(rounded(dash, 0.012), 1.30, 0.008, 2), "coat", BLUE_BLACK, side(dash, -0.65, 0.65))
    for k, x in enumerate((-0.52, -0.42, -0.14)):
        gauge(m, (x, 0.268, 0.98), (0, -1, 0), 0.036 if k < 2 else 0.028)
    for x in (-0.05, 0.0, 0.05):
        m.add(turned([(0, 0.016), (0.008, 0.016, 0.003), (0.010, 0)], 10), "plastic", RED if x == 0 else BLACK, facing((x, 0.27, 0.97), (0, -1, 0)), density=0.5)
    m.label("speed", (0.20, 0.2695, 0.95), (0, -1, 0), 0.08)
    m.label("plate", (0.36, 0.2695, 0.95), (0, -1, 0), 0.10)
    steering(m, (-0.34, 0.32, 0.86), (-0.34, 0.08, 1.10), 0.185)
    m.pipe("coat", BLACK, [(-0.02, 0.10, 0.44), (-0.02, 0.06, 0.72, 0.1), (-0.05, -0.02, 0.86)], 0.009, 8)
    m.add(turned([(0, 0.05), (0.021, 0.035, 0.015), (0.021, 0.015, 0.012), (0.009, 0), (0, 0)], 12), "plastic", BLACK, at(-0.05, -0.03, 0.84))
    for x in (-0.44, -0.26):
        m.add(block(0.07, 0.10, 0.012, 0.004, 1), "rubber", BLACK, at(x, 0.20, 0.52, (50, 0, 0)))
        m.pipe("coat", BLACK, [(x, 0.22, 0.52), (x, 0.28, 0.62)], 0.007, 6)
    # seats on a box, with a guard behind them
    m.box("coat", BLUE_BLACK, -0.70, 0.70, -0.82, -0.40, 0.60, 0.76, 0.01)
    for x in (-0.34, 0.34):
        seat(m, (x, -0.37, 0.765), 0.50, (0.045, 0.045, 0.05), 14, 0.40, 0.42)
    m.box("plastic", BLACK, -0.08, 0.08, -0.72, -0.42, 0.76, 0.86, 0.012)
    extinguisher(m, (0.62, -0.92, 0.88))
    m.label("fire", (0.0, -0.339, 0.70), (0, 1, 0), 0.12)


def roof(m):
    # four posts of square tube carry a pressed roof; the windscreen stands between the front ones
    for s in (-1, 1):
        m.pipe("coat", BLACK, [(s * 0.67, 0.36, 1.06), (s * 0.66, 0.20, 1.60), (s * 0.65, 0.12, 1.98)], 0.0, section=square(0.045), density=0.7)
        m.pipe("coat", BLACK, [(s * 0.67, -0.90, 0.86), (s * 0.66, -0.88, 1.60), (s * 0.65, -0.86, 1.98)], 0.0, section=square(0.045), density=0.7)
        m.pipe("coat", BLACK, [(s * 0.65, 0.12, 1.975), (s * 0.65, -0.86, 1.975)], 0.0, section=square(0.04), density=0.7)
        for y, z, t in ((0.36, 1.065, -3), (-0.90, 0.862, 0)):
            m.add(block(0.11, 0.11, 0.010, 0.003, 1), "coat", BLACK, at(s * 0.665, y, z, (t, 0, 0)))
            for a in (-0.038, 0.038):
                bolt(m, (s * 0.665 + a, y - 0.04, z + 0.004), (0, 0, 1), 0.008)
        handle(m, (s * 0.69, 0.30, 1.20), (s * 0.68, 0.205, 1.50), (s, 0, 0), 0.05)
        mirror(m, (s * 0.86, 0.18, 1.62), 0.14, 0.22, [(s * 0.66, 0.17, 1.74), (s * 0.80, 0.18, 1.74, 0.03)])
    for y in (0.12, -0.86):
        m.pipe("coat", BLACK, [(-0.65, y, 1.975), (0.65, y, 1.975)], 0.0, section=square(0.04), density=0.7)
    shape = rounded(rectangle(-0.74, -1.00, 0.74, 0.30), 0.09)
    m.add(slab(shape, 0.045, 0.018, 3), "paint", (1, 1, 1), at(0, 0, 1.995))
    m.add(slab(shape.buffer(-0.09), 0.012, 0.010, 3), "paint", (1, 1, 1), at(0, 0, 2.040))
    for x in (-0.35, 0.0, 0.35):
        m.box("paint", (1, 1, 1), x - 0.03, x + 0.03, -0.82, 0.12, 2.05, 2.062, 0.005, 2)
    beacon(m, (0.0, -0.72, 2.060))
    lamp(m, (-0.45, 0.30, 1.965), (0, 1, -0.15), 0.16, 0.09)
    lamp(m, (0.45, 0.30, 1.965), (0, 1, -0.15), 0.16, 0.09)
    lamp(m, (0.0, -1.00, 1.965), (0, -1, -0.25), 0.16, 0.09)
    # windscreen: glass in a rubber frame, one wiper
    a, b = (0.335, 1.105), (0.165, 1.93)
    lean = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))
    high = math.dist(a, b)
    with m.frame(at(0, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (-lean, 0, 0))):
        pane = rounded(rectangle(-0.625, -high / 2, 0.625, high / 2), 0.05)
        m.add(slab(pane.difference(pane.buffer(-0.022)), 0.018, 0.005, 2), "rubber", BLACK, facing((0, -0.009, 0), (0, 1, 0)))
        m.add(slab(pane.buffer(-0.018), 0.006, 0.0), "coat", (0, 0, 0), facing((0, -0.003, 0), (0, 1, 0)), node="glass")
        m.pipe("coat", BLACK, [(0.10, 0.03, -high / 2 + 0.03), (-0.22, 0.026, 0.10)], 0.005, 6)
        m.bar("rubber", BLACK, (-0.06, 0.02, -0.12), (-0.36, 0.02, 0.28), 0.012, 0.012, 0.0, density=0.4)


def tail(m):
    m.box("tread", (0.50, 0.50, 0.50), -0.72, 0.72, -1.44, -0.82, 0.846, 0.862, 0.003)
    face = rounded(rectangle(-0.72, 0.30, 0.72, 0.85), 0.012)
    m.add(slab(face, 0.014, 0.004, 2), "paint", (1, 1, 1), facing((0, -1.446, 0), (0, -1, 0)))
    m.box("coat", BLACK, -0.74, 0.74, -1.50, -1.46, 0.27, 0.43, 0.008, 2)
    m.label("tape_red", (0, -1.501, 0.40), (0, -1, 0), 0.90)
    pintle(m, (0, -1.498, 0.36))
    for x in (-0.58, 0.58):
        lamp(m, (x, -1.458, 0.72), (0, -1, 0), 0.11, 0.11, "red", (0.75, 0.02, 0.015), round_=True)
        lamp(m, (x * 0.76, -1.458, 0.72), (0, -1, 0), 0.075, 0.075, "lamp", round_=True)
        m.box("rubber", BLACK, x - 0.11, x + 0.11, -1.36, -1.35, 0.10, 0.40, 0.003)
    m.label("unit_tug", (0, -1.4605, 0.74), (0, -1, 0), 0.32)
    m.label("diesel", (-0.40, -1.4605, 0.54), (0, -1, 0), 0.12)
    m.add(turned([(0, 0.03), (0.034, 0.03, 0.006), (0.038, 0.012), (0.045, 0.010), (0.045, 0)], 18), "coat", (0.12, 0.35, 0.16), facing((-0.40, -1.46, 0.63), (0, -1, 0)))


def square(size):
    h, c = size / 2, size * 0.12
    return [(h - c, -h), (h, -h + c), (h, h - c), (h - c, h), (-h + c, h), (-h, h - c), (-h, -h + c), (-h + c, -h)]
