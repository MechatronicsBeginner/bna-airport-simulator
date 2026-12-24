"""Pushback tractor: a low block of steel and ballast on four big wheels with a small cab, about 5.3 m long, and the towbar that belongs to it."""
from fittings import *  # noqa: F403
from bench import Model, hull

AXLE, RADIUS = 1.42, 0.55
HALF = 1.12  # half its width over the side plates
FRONT, BACK = 2.42, -2.42
DARK = (0.05, 0.05, 0.055)
PALE = (0.80, 0.80, 0.78)


def build():
    m = Model("pushback", 2048)
    running(m)
    body(m)
    engine(m)
    cab(m)
    for way in (1, -1):
        end(m, way)
    return [m, towbar()]


def square(size, tall=None):
    w, h = size / 2, (tall or size) / 2
    c = min(size, tall or size) * 0.12
    return [(w - c, -h), (w, -h + c), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c), (-w, -h + c), (-w + c, -h)]


def running(m):
    for y in (-AXLE, AXLE):
        for s in (-1, 1):
            wheel(m, (s * 0.90, y, RADIUS), RADIUS, 0.36, 0.56, s, PALE, nuts=10, holes=8, dish=0.10, sides=40, grooves=4)
        m.pipe("steel", STEEL, [(-0.75, y, RADIUS), (0.75, y, RADIUS)], 0.07, 12)
        m.add(turned([(0, 0.24), (0.17, 0.18, 0.05), (0.20, 0, 0.05), (0.17, -0.18, 0.05), (0, -0.24)], 18), "steel", STEEL, at(0.05, y, RADIUS, (0, 90, 0)), density=0.5)
        for s in (-1, 1):
            for d in (-0.13, 0.13):
                m.pipe("steel", STEEL, [(s * 0.55, y + d, RADIUS + 0.10), (s * 0.55, y + d, 1.0)], 0.028, 8)
    m.pipe("steel", STEEL, [(0.05, -AXLE + 0.2, RADIUS), (0.0, 0.0, 0.66), (0.05, AXLE - 0.2, RADIUS)], 0.045, 10)


def body(m):
    plate = polygon((FRONT, 0.34), (FRONT, 0.97), (FRONT - 0.10, 1.05), (0.10, 1.05), (0.05, 1.14), (BACK + 0.10, 1.14), (BACK, 1.05), (BACK, 0.34))
    for y in (-AXLE, AXLE):
        plate = plate.difference(polygon(*arch(y, RADIUS + 0.03, 0.665, 200, -20), (y + 0.70, 0.0), (y - 0.70, 0.0)))
    plate = rounded(plate, 0.02)
    for s in (-1, 1):
        m.add(slab(plate, 0.020, 0.005, 2), "paint", (1, 1, 1), seen(min(s * HALF, s * (HALF - 0.020))))
        for y in (-AXLE, AXLE):
            lip = [(s * (HALF + 0.004), a, b) for a, b in arch(y, RADIUS + 0.03, 0.665, 200, -20, 7)]
            m.add(pipe(lip, 0.016, 8), "paint", (1, 1, 1), density=0.6)
            well = polygon(*arch(y, RADIUS + 0.03, 0.695, 192, -12), *arch(y, RADIUS + 0.03, 0.680, -12, 192))
            m.add(slab(well, 0.46, 0.0), "paint", (1, 1, 1), seen(min(s * 0.64, s * 1.10)), density=0.4)
        # the step between the wheels, with an anti-slip plate and a grab handle
        m.box("coat", BLACK, s * 0.86, s * (HALF - 0.03), -0.56, 0.56, 0.36, 0.40, 0.005)
        m.box("tread", (0.55, 0.55, 0.55), s * 0.86, s * (HALF - 0.03), -0.55, 0.55, 0.40, 0.408, 0.002)
        m.box("dark", SOOT, s * 0.84, s * 0.85, -0.60, 0.60, 0.36, 1.02, 0.0)
        for y in (-0.55, 0.55):
            m.pipe("coat", BLACK, [(s * 1.02, y, 0.38), (s * 1.02, y, 1.0)], 0.018, 8)
        m.label("tape_yellow", (s * (HALF + 0.0005), 0.0, 0.93), (s, 0, 0), 0.95)
        m.label("unit_pushback", (s * (HALF + 0.0005), -0.36 * s, 0.76), (s, 0, 0), 0.52)
        m.label("tow_limit", (s * (HALF + 0.0005), 0.40 * s, 0.74), (s, 0, 0), 0.26)
        m.label("no_riders", (s * (HALF + 0.0005), 2.24, 0.74), (s, 0, 0), 0.13)
        for y in (-2.30, 2.30):
            reflector(m, (s * (HALF + 0.001), y, 0.50), (s, 0, 0), 0.10, 0.04, RED if y < 0 else (1.0, 0.45, 0.02), "red" if y < 0 else "amber")
        for y in (-2.32, -0.62, 0.62, 2.32):
            for z in (0.44, 0.90):
                bolt(m, (s * HALF, y, z), (s, 0, 0), 0.016, "coat", (0.6, 0.6, 0.6))
    m.box("coat", DARK, -0.60, 0.60, -2.36, 2.36, 0.40, 0.98, 0.02)
    # the front deck with its lid over the ballast
    m.box("tread", (0.55, 0.55, 0.55), -HALF + 0.02, HALF - 0.02, 1.62, FRONT - 0.02, 1.02, 1.045, 0.004)
    for x in (-0.45, 0.45):
        m.add(slab(rounded(rectangle(-0.36, -0.28, 0.36, 0.28), 0.03), 0.010, 0.004, 1), "tread", (0.50, 0.50, 0.50), at(x, 2.0, 1.044))
        handle(m, (x - 0.06, 1.80, 1.054), (x + 0.06, 1.80, 1.054), (0, 0, 1), 0.02, 0.006)
    # rolled hose and a pair of chocks in a rack
    m.box("coat", BLACK, 0.62, 0.98, 1.66, 1.70, 1.05, 1.19, 0.004)
    m.add(hull([(-0.12, -0.07, 0), (0.12, -0.07, 0), (0.12, 0.07, 0), (-0.12, 0.07, 0), (-0.12, 0.0, 0.12), (0.12, 0.0, 0.12)], 0.01, 2), "rubber", BLACK, at(0.80, 1.80, 1.05))


def engine(m):
    # a wide hood in two halves with louvres, its hinges along the middle
    lid = rounded(rectangle(-1.05, -2.30, 1.05, -0.02), 0.04)
    m.add(slab(lid, 0.10, 0.028, 4), "paint", (1, 1, 1), at(0, 0, 1.10))
    m.box("coat", BLACK, -0.006, 0.006, -2.28, -0.04, 1.198, 1.202, 0.0)
    for y in (-2.0, -1.16, -0.32):
        for s in (-1, 1):
            hinge(m, (s * 0.02, y, 1.20), (0, 0, 1), (0, 1, 0), 0.12)
    for s in (-1, 1):
        louvres(m, (s * 0.55, -1.72, 1.201), (0, 0, 1), 0.62, 0.72, 12, up=(0, 1, 0), deep=0.025)
        louvres(m, (s * 0.55, -0.62, 1.201), (0, 0, 1), 0.62, 0.46, 8, up=(0, 1, 0), deep=0.025)
        for y in (-1.9, -0.45):
            latch(m, (s * 0.98, y, 1.201), (0, 0, 1), (0, 1, 0))
        rail(m, [(s * 0.95, -2.22, 1.19), (s * 0.95, -2.22, 1.36, 0.05), (s * 0.40, -2.22, 1.36, 0.05), (s * 0.40, -2.22, 1.19)], 0.016, "coat", (0.85, 0.60, 0.03))
    m.label("hot", (-0.55, -1.16, 1.2015), (0, 0, 1), 0.20, up=(0, 1, 0))
    # exhaust stack in a perforated guard, with a rain flap
    m.pipe("steel", (0.26, 0.17, 0.11), [(-0.92, 0.055, 0.95), (-0.92, 0.055, 2.10)], 0.042, 14)
    m.add(turned([(0.058, 0.0), (0.066, 0.0), (0.066, 0.62), (0.058, 0.62)], 18), "zinc", ZINC, at(-0.92, 0.055, 1.26))
    for k in range(6):
        for t in range(0, 360, 45):
            a = math.radians(t + (k % 2) * 22)
            m.add(block(0.018, 0.003, 0.045, 0.0), "dark", SOOT, at(-0.92 + math.cos(a) * 0.0665, 0.055 + math.sin(a) * 0.0665, 1.33 + 0.09 * k, (0, 0, math.degrees(a) + 90)), density=0.3)
    m.add(slab(circle(0, 0, 0.05, 20), 0.004, 0.001, 1), "steel", STEEL, at(-0.92, 0.035, 2.115, (-24, 0, 0)))
    m.add(turned([(0, 0.05), (0.05, 0.045, 0.012), (0.055, 0.015), (0.065, 0.012), (0.065, 0)], 20), "coat", (0.12, 0.35, 0.16), at(0.88, -0.14, 1.20))
    m.label("diesel", (0.88, -0.27, 1.2015), (0, 0, 1), 0.13, up=(0, 1, 0))


def cab(m):
    # the cab's side: a door with a big window; the front leans back
    wide = 0.96
    y0, y1, y2, z0, z1, z2 = 0.14, 1.60, 1.40, 0.98, 1.34, 2.20
    outline = polygon((y0, z0), (y1, z0), (y1, z1), (y2, z2), (y0, z2))
    window = rounded(polygon((y0 + 0.12, z1 - 0.02), (y1 - 0.12, z1 - 0.02), (y2 - 0.09, z2 - 0.12), (y0 + 0.12, z2 - 0.12)), 0.04)
    for s in (-1, 1):
        inner = min(s * wide, s * (wide - 0.035))
        m.add(slab(rounded(outline, 0.02).difference(window), 0.035, 0.006, 2), "paint", (1, 1, 1), seen(inner))
        m.add(slab(window.buffer(0.012).difference(window.buffer(-0.018)), 0.044, 0.006, 2), "rubber", BLACK, seen(min(s * (wide - 0.040), s * (wide + 0.004))))
        m.add(slab(window.buffer(-0.012), 0.006, 0.0), "coat", (0, 0, 0), seen(min(s * (wide - 0.016), s * (wide - 0.022))), node="glass")
        m.pipe("chrome", (0.7, 0.7, 0.7), [(s * wide, 0.24, 1.20), (s * (wide + 0.035), 0.24, 1.20, 0.01), (s * (wide + 0.035), 0.40, 1.20, 0.01), (s * wide, 0.40, 1.20)], 0.010, 8)
        for z in (1.08, 1.78):
            hinge(m, (s * (wide + 0.001), 1.50 if z < 1.3 else 1.40, z), (s, 0, 0), (0, 0, 1), 0.09)
        handle(m, (s * wide, 0.17, 1.30), (s * wide, 0.17, 1.85), (s, 0, 0), 0.05, 0.012, "coat", BLACK)
        mirror(m, (s * (wide + 0.24), 1.56, 1.72), 0.16, 0.30, [(s * wide, 1.44, 1.90), (s * (wide + 0.18), 1.55, 1.90, 0.03)], (0, -1, 0))
    # front and back panes with their walls
    lean = math.degrees(math.atan2(y1 - y2, z2 - z1))
    high = math.hypot(y1 - y2, z2 - z1)
    m.add(slab(rounded(rectangle(-wide + 0.03, z0, wide - 0.03, z1), 0.01), 0.03, 0.005, 2), "paint", (1, 1, 1), at(0, y1, 0, (90, 0, 0)))
    for y, z, turn, tall, flip in ((y1, z1, lean, high, 1), (y0, 1.26, 0.0, z2 - 1.26, -1)):
        with m.frame(at(0, y, z, (turn, 0, 0))):
            wall = rounded(rectangle(-wide + 0.03, 0.0, wide - 0.03, tall), 0.01)
            pane = rounded(rectangle(-wide + 0.12, 0.05, wide - 0.12, tall - 0.12), 0.05)
            m.add(slab(wall.difference(pane), 0.03, 0.005, 2), "paint", (1, 1, 1), at(0, 0.0 if flip > 0 else 0.03, 0, (90, 0, 0)))
            m.add(slab(pane.buffer(0.012).difference(pane.buffer(-0.018)), 0.04, 0.006, 2), "rubber", BLACK, at(0, 0.005 if flip > 0 else 0.035, 0, (90, 0, 0)))
            m.add(slab(pane.buffer(-0.012), 0.006, 0.0), "coat", (0, 0, 0), at(0, -0.012 if flip > 0 else 0.018, 0, (90, 0, 0)), node="glass")
            if flip > 0:
                for x in (-0.35, 0.25):
                    m.pipe("coat", BLACK, [(x, 0.02, 0.02), (x + 0.30, 0.018, 0.36)], 0.006, 6)
                    m.bar("rubber", BLACK, (x + 0.10, 0.014, 0.16), (x + 0.44, 0.014, 0.50), 0.014, 0.014, 0.0, density=0.4)
    m.box("paint", (1, 1, 1), -wide + 0.03, wide - 0.03, y0, y0 + 0.03, 1.14, 1.27, 0.004)
    # roof with lamps, a beacon and an air conditioner
    top = rounded(rectangle(-wide - 0.05, y0 - 0.07, wide + 0.05, y2 + 0.13), 0.08)
    m.add(slab(top, 0.055, 0.022, 3), "paint", (1, 1, 1), at(0, 0, z2 - 0.005))
    m.add(slab(top.buffer(-0.14), 0.02, 0.014, 3), "paint", (1, 1, 1), at(0, 0, z2 + 0.048))
    m.box("plastic", (0.62, 0.63, 0.64), -0.36, 0.36, 0.42, 1.0, z2 + 0.06, z2 + 0.19, 0.03, 3)
    louvres(m, (0.0, 0.418, z2 + 0.125), (0, -1, 0), 0.56, 0.08, 4, "plastic", (0.5, 0.51, 0.52))
    beacon(m, (0.72, 0.36, z2 + 0.05), 0.06, 0.12)
    for s in (-1, 1):
        lamp(m, (s * 0.70, y2 + 0.14, z2 + 0.02), (0, 1, -0.2), 0.20, 0.10)
        lamp(m, (s * 0.70, y0 - 0.08, z2 + 0.02), (0, -1, -0.35), 0.18, 0.09)
    # inside: floor, dash, wheel and two seats
    m.box("rubber", BLACK, -wide + 0.04, wide - 0.04, y0 + 0.04, y1 - 0.04, 1.00, 1.02, 0.0)
    dash = polygon((1.30, 1.02), (1.56, 1.02), (1.56, 1.33), (1.44, 1.38), (1.30, 1.30))
    m.add(slab(rounded(dash, 0.02), 1.80, 0.01, 2), "plastic", DARK, seen(-0.90))
    for x in (-0.62, -0.50, -0.38):
        gauge(m, (x, 1.355, 1.345), (0, -0.6, 0.8), 0.035)
    steering(m, (-0.45, 1.36, 1.24), (-0.45, 1.14, 1.42), 0.19)
    for x in (-0.45, 0.45):
        seat(m, (x, 0.80, 1.17), 0.48, (0.05, 0.05, 0.06), 12, 0.44, 0.44)
        m.box("coat", DARK, x - 0.20, x + 0.20, 0.42, 0.78, 1.02, 1.16, 0.01)
    extinguisher(m, (0.0, 0.26, 1.10))


def end(m, way):
    """Bumper, lamps and coupling; the same at both ends, but red lamps look back."""
    y = FRONT if way > 0 else BACK
    out = lambda d: y + way * d  # noqa: E731
    face = facing((0, out(0.0), 0), (0, way, 0))
    wall = rounded(rectangle(-HALF + 0.01, 0.80, HALF - 0.01, 1.03 if way > 0 else 1.12), 0.012)
    m.add(slab(wall, 0.02, 0.005, 2), "paint", (1, 1, 1), face @ at(0, 0, -0.02))
    # a slab of steel as ballast, striped, with rubber pads
    m.box("coat", (0.09, 0.09, 0.10), -HALF, HALF, min(out(-0.02), out(0.13)), max(out(-0.02), out(0.13)), 0.30, 0.84, 0.02, 3)
    m.add(slab(rounded(rectangle(-HALF + 0.03, 0.56, HALF - 0.03, 0.80), 0.01), 0.004, 0.0), "hazard", (1, 1, 1), face @ at(0, 0, 0.130))
    for x in (-0.80, 0.80):
        m.box("rubber", BLACK, x - 0.20, x + 0.20, min(out(0.13), out(0.20)), max(out(0.13), out(0.20)), 0.36, 0.52, 0.02, 3)
        for d in (-0.14, 0.14):
            bolt(m, (x + d, out(0.20), 0.44), (0, way, 0), 0.016)
    pintle(m, (0, out(0.13), 0.50), (0, way, 0), 1.7)
    for x in (-0.86, 0.86):
        if way > 0:
            lamp(m, (x, out(0.001), 0.925), (0, way, 0), 0.24, 0.13)
            lamp(m, (x * 0.74, out(0.001), 0.925), (0, way, 0), 0.10, 0.10, "amber", (1.0, 0.45, 0.02), round_=True)
        else:
            lamp(m, (x, out(0.001), 0.96), (0, way, 0), 0.12, 0.12, "red", (0.75, 0.02, 0.015), round_=True)
            lamp(m, (x * 0.84, out(0.001), 0.96), (0, way, 0), 0.10, 0.10, round_=True)
    m.label("unit_pushback", (0.0, out(0.001), 0.92 if way > 0 else 0.97), (0, way, 0), 0.40)
    if way > 0:
        m.label("bypass", (-0.42, out(0.001), 0.915), (0, way, 0), 0.15)
    # the lever and rod that lift the coupling's pin
    m.pipe("zinc", ZINC, [(0.0, out(0.24), 0.62), (0.0, out(0.24), 0.80, 0.03), (0.46, out(0.16), 0.80, 0.03), (0.46, out(0.05), 0.90)], 0.010, 8)


def towbar():
    m = Model("towbar", 1024)
    head, eye = 2.46, -2.30
    line = lambda y: 0.50 - 0.06 * (y - eye) / (head - eye)  # noqa: E731
    m.pipe("paint", (1, 1, 1), [(0, eye + 0.12, line(eye)), (0, head - 0.42, line(head - 0.42))], 0.062, 18)
    for y in (-1.75, -0.6, 0.55, 1.45):
        m.pipe("hazard", (1, 1, 1), [(0, y, line(y)), (0, y + 0.36, line(y + 0.36))], 0.0632, 18, density=0.6)
    # the ring for the tractor's hook
    ring = [(math.cos(t) * 0.085, eye + math.sin(t) * 0.085, line(eye)) for t in [k * math.tau / 20 for k in range(20)]]
    m.add(pipe(ring, 0.026, 10, closed=True), "steel", STEEL)
    m.add(turned([(0.0, 0.16), (0.05, 0.16, 0.01), (0.075, 0.0)], 16), "steel", STEEL, facing((0, eye + 0.09, line(eye)), (0, 1, 0)))
    # the head: a box with two shear pins and the claws that grip the nose gear's axle
    m.box("coat", RED, -0.10, 0.10, head - 0.50, head - 0.16, line(head) - 0.09, line(head) + 0.09, 0.012, 2)
    for y in (head - 0.42, head - 0.25):
        m.add(turned([(0, 0.03), (0.022, 0.03, 0.005), (0.022, 0.0)], 12), "zinc", ZINC, at(0, y, line(head) + 0.09))
    m.box("steel", STEEL, -0.22, 0.22, head - 0.18, head - 0.10, line(head) - 0.05, line(head) + 0.05, 0.010, 2)
    for s in (-1, 1):
        claw = polygon((head - 0.18, line(head) - 0.05), (head + 0.02, line(head) - 0.05), (head + 0.06, line(head)), (head + 0.01, line(head) + 0.02), (head - 0.02, line(head)),
                       (head - 0.05, line(head) + 0.05), (head - 0.18, line(head) + 0.05))
        m.add(slab(rounded(claw, 0.006), 0.035, 0.006, 2), "steel", STEEL, seen(min(s * 0.20, s * 0.165)))
        m.pipe("chrome", (0.7, 0.7, 0.7), [(s * 0.16, head - 0.02, line(head)), (s * 0.27, head - 0.02, line(head))], 0.016, 10)
    # wheels on a frame that a hand pump lowers
    y = 0.95
    for s in (-1, 1):
        wheel(m, (s * 0.26, y, 0.155), 0.155, 0.09, 0.56, s, PALE, nuts=4, sides=22, grooves=2)
        m.bar("coat", BLACK, (s * 0.09, y - 0.42, line(y) - 0.02), (s * 0.17, y, 0.17), 0.045, 0.02)
        m.bar("coat", BLACK, (s * 0.10, y - 0.42, line(y) - 0.02), (s * 0.10, y - 0.42, line(y) + 0.09), 0.05, 0.02)
    m.pipe("steel", STEEL, [(-0.24, y, 0.155), (0.24, y, 0.155)], 0.018, 8)
    m.pipe("coat", BLACK, [(0, y - 0.10, line(y) + 0.09), (0, y - 0.05, 0.22)], 0.028, 10)
    m.pipe("chrome", (0.7, 0.7, 0.7), [(0, y - 0.05, 0.24), (0, y - 0.02, 0.16)], 0.016, 8)
    m.box("coat", RED, -0.05, 0.05, y - 0.34, y - 0.14, line(y) + 0.05, line(y) + 0.16, 0.008)
    m.pipe("zinc", ZINC, [(0.0, y - 0.18, line(y) + 0.15), (0.0, y - 0.62, line(y) + 0.30)], 0.011, 8)
    m.pipe("rubber", BLACK, [(0.03, y - 0.3, line(y) + 0.12), (0.10, y - 0.1, line(y) + 0.14, 0.05), (0.03, y - 0.06, 0.36)], 0.008, 6)
    # handles for two people
    for y in (-1.95, 1.90):
        for s in (-1, 1):
            m.pipe("coat", BLACK, [(s * 0.06, y - 0.10, line(y)), (s * 0.20, y - 0.10, line(y) + 0.02, 0.03), (s * 0.20, y + 0.10, line(y) + 0.02, 0.03), (s * 0.06, y + 0.10, line(y))], 0.011, 8)
    return m
