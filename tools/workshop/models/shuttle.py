"""A parking shuttle bus on a truck chassis: 9.2 m long, 2.5 m wide, 3.0 m high, a van's nose in front of a box body full of windows."""
from car_body import *  # noqa: F403
from bench import Model, loft

HALF, BACK, BOX_FRONT, NOSE = 1.25, -4.60, 1.90, 4.60
SKIRT, SILL, HEAD, EAVE, TOP = 0.55, 1.55, 2.45, 2.76, 2.95
FRONT_AXLE, REAR_AXLE, WHEEL = 3.66, -2.20, 0.41
MIDDLE = (BOX_FRONT + NOSE) / 2
DOOR = (0.55, 1.72)
NAVY = (0.025, 0.045, 0.11)
WHITE_COAT = (0.82, 0.83, 0.82)
SKIN = 0.035

CAB = {
    "length": NOSE - BOX_FRONT, "width": 2.20, "wheel": 2 * WHEEL, "arch_gap": 0.07, "wheelbase": 0.0, "front_overhang": NOSE - FRONT_AXLE,
    "top": [(-1.35, 1.52), (0.20, 1.52), (0.55, 1.47), (0.95, 1.32), (1.35, 1.14)],
    "sill": [(-1.35, 0.52), (0.6, 0.50), (1.35, 0.55)],
    "clad": [(-1.35, 0.68), (0.5, 0.66), (1.35, 0.80)],
    "nose_lean": [(0.50, 0.08), (0.65, 0.0), (0.95, 0.02), (1.20, 0.12)],
    "tail_lean": [(0.5, 0.0), (1.5, 0.0)], "tail_curve": 0.0, "tail_in": 0.0, "end_round": 0.14, "nose_in": 0.16,
    "floor": 0.80, "crown": 0.03,
    "cabin": {
        "rail": [(-1.33, 2.36), (-0.6, 2.38), (-0.1, 2.35), (0.20, 2.27)],
        "columns": [(0.80, 0.20, "paint"), (0.68, 0.11, "glass"), (-0.42, -0.48, "black"), (-0.54, -0.58, "paint"), (-1.33, -1.33, "paint")],
        "crown": 0.05, "rear_glass": "", "roof_in": 0.20, "bow": (0.12, 0.07, 0.0, 0.0),
    },
}


def build():
    m = Model("shuttle", 2048)
    with m.frame(at(0, MIDDLE, 0)):
        cab(m)
    body(m)
    roof(m)
    ends(m)
    cabin(m)
    running(m)
    return m


def cab(m):
    car = Car(CAB)
    car.skin(m)
    car.cabin(m)
    car.inside(m, (0.0,))
    car.axles = car.axles[:1]
    car.arch_lips(m, "plastic", CLAD, 0.03)
    for side in (-1, 1):
        car.line(m, side, [(0.62, 1.06), (0.66, 1.46)])
        car.line(m, side, [(-0.62, 0.70), (-0.62, 1.48)])
        car.line(m, side, [(-0.62, 0.70), (0.02, 0.70)])
    car.door_handle(m, -0.40, 1.30)
    car.wipers(m)
    # the face: a wide grille, square lamps and a deep bumper
    low, high = (lambda x: 0.82 + 0.04 * abs(x / 0.55) ** 4), (lambda x: 1.10 - 0.03 * abs(x / 0.55) ** 4)
    car.patch(m, "chrome", CHROME, 1, -0.57, 0.57, lambda x: low(x) - 0.03, lambda x: high(x) + 0.03, 0.010, 14, 4)
    car.patch(m, "dark", SOOT, 1, -0.53, 0.53, low, high, 0.021, 14, 4)
    for z in (0.89, 0.96, 1.03):
        car.patch(m, "chrome", CHROME, 1, -0.52, 0.52, z - 0.012, z + 0.012, 0.031, 14, 1)
    for side in (-1, 1):
        a, b = sorted((side * 0.63, side * 0.92))
        car.patch(m, "plastic", BLACK, 1, a - 0.012, b + 0.012, 0.87, 1.13, 0.010, 8, 3)
        car.patch(m, "lamp", (0.9, 0.92, 0.94), 1, a, b, 0.95, 1.115, 0.022, 8, 3)
        car.patch(m, "amber", (1.0, 0.45, 0.02), 1, a, b, 0.885, 0.935, 0.022, 8, 1)
    car.patch(m, "plastic", CLAD, 1, -0.98, 0.98, 0.58, 0.76, 0.030, 20, 2)
    car.plates(m, 0.66, None)


def side_shape():
    wall = rectangle(BACK + 0.14, SKIRT, BOX_FRONT, EAVE)
    wall = wall.difference(circle(REAR_AXLE, WHEEL, WHEEL + 0.10, 7))
    return wall


def body(m):
    wall = side_shape()
    for s in (-1, 1):
        x = s * HALF - (SKIN if s > 0 else 0)
        gap = rectangle(DOOR[0], 0.0, DOOR[1], HEAD + 0.03) if s > 0 else rectangle(0, 0, 0, 0)
        lower = wall.intersection(rectangle(-9, 0, 9, SILL - 0.002)).difference(gap)
        m.add(slab(lower, SKIN, 0.006, 1), "paint", place=seen(x))
        upper = wall.intersection(rectangle(-9, HEAD + 0.002, 9, 9)).difference(gap)
        m.add(slab(upper, SKIN, 0.006, 1), "coat", NAVY, seen(x))
        panes = [(-4.30, -3.30), (-3.20, -2.20), (-2.10, -1.10), (-1.00, 0.00), (0.10, 0.45)]
        if s < 0:
            panes = panes[:-1] + [(0.10, 0.95), (1.05, 1.75)]
        holes = [rounded(rectangle(a, SILL + 0.07, b, HEAD - 0.07), 0.09) for a, b in panes]
        band = wall.intersection(rectangle(-9, SILL, 9, HEAD)).difference(gap)
        for hole in holes:
            band = band.difference(hole)
        m.add(slab(band, SKIN - 0.006, 0.003, 1), "screen", GLOSS, seen(x + 0.003))
        for hole in holes:
            for depth in (0.006, 0.020):
                m.add(slab(hole.buffer(0.004), 0.004, 0.0), "coat", (0, 0, 0), seen(s * (HALF - depth) - 0.002), node="glass")
        # trim along the windows and low on the body, and the flare over the wheel
        for z, wide in ((SILL, 0.035), (SKIRT + 0.04, 0.09)):
            strip = wall.intersection(rectangle(-9, z - wide / 2, 9, z + wide / 2)).difference(gap)
            m.add(slab(strip, 0.016, 0.004, 1), "plastic", CLAD, seen(s * HALF - 0.006 if s > 0 else -HALF - 0.010))
        lip = [(s * (HALF + 0.008), y, z) for y, z in arch(REAR_AXLE, WHEEL, WHEEL + 0.10, 192, -12, 10)]
        m.add(pipe(lip, 0.035, 8), "plastic", CLAD, density=0.4)
        for y in (-3.3, -0.8):
            m.box("dark", SOOT, s * HALF - 0.002, s * HALF + 0.003, y - 0.004, y + 0.004, SKIRT + 0.09, SILL - 0.03, 0.0)
        m.label("shuttle_name", (s * (HALF + 0.001), -1.7, 2.61), (s, 0, 0), 2.3)
        for y, z in ((-4.3, 2.68), (1.6, 2.68)):
            m.add(block(0.04, 0.10, 0.05, 0.012, 1), "amber", (1.0, 0.45, 0.02), at(s * (HALF + 0.008), y, z))
    door(m)


def door(m):
    y0, y1 = DOOR
    leaf = rectangle(y0, 0.48, y1, HEAD)
    holes = [rounded(rectangle(a, 0.66, b, HEAD - 0.12), 0.07) for a, b in ((y0 + 0.08, (y0 + y1) / 2 - 0.04), ((y0 + y1) / 2 + 0.04, y1 - 0.08))]
    frame = leaf
    for hole in holes:
        frame = frame.difference(hole)
        m.add(slab(hole.buffer(0.004), 0.004, 0.0), "coat", (0, 0, 0), seen(HALF - 0.035), node="glass")
    m.add(slab(frame, 0.03, 0.006, 1), "screen", GLOSS, seen(HALF - 0.045))
    rim = leaf.buffer(0.04, join_style="mitre").difference(leaf.buffer(0.004, join_style="mitre"))
    m.add(slab(rim, 0.03, 0.006, 1), "alloy", (0.6, 0.62, 0.65), seen(HALF - 0.022))
    handle(m, (HALF - 0.012, (y0 + y1) / 2 - 0.09, 1.1), (HALF - 0.012, (y0 + y1) / 2 - 0.09, 1.7), (1, 0, 0), 0.05, 0.014)
    for k, z in enumerate((0.45, 0.70)):
        m.box("tread", (0.25, 0.25, 0.24), HALF - 0.36 - 0.28 * k, HALF - 0.06 - 0.28 * k, y0 + 0.03, y1 - 0.03, z - 0.05, z, 0.008, 1)
        m.box("coat", (0.85, 0.55, 0.02), HALF - 0.09 - 0.28 * k, HALF - 0.058 - 0.28 * k, y0 + 0.03, y1 - 0.03, z - 0.01, z + 0.004, 0.003, 1)


def _plan(z, inset, front, radius=0.20):
    x, out = HALF - inset, []
    r = max(0.04, radius - inset * 0.5)
    for cx, cy, a0 in ((x - r, front - inset - r, 0), (-x + r, front - inset - r, 90), (-x + r, BACK + inset + r, 180), (x - r, BACK + inset + r, 270)):
        out += [(cx + math.cos(math.radians(a0 + k * 15)) * r, cy + math.sin(math.radians(a0 + k * 15)) * r, z) for k in range(7)]
    return out


def roof(m):
    steps = [(EAVE + 0.001, 0.0), (2.84, 0.008), (2.90, 0.035), (2.935, 0.09), (TOP, 0.22)]
    m.add(loft([_plan(z, i, BOX_FRONT + 0.02) for z, i in steps], 0.0), "coat", WHITE_COAT, density=0.6)
    # the fairing over the cab with the lit sign
    pts = [(s * x, y, z) for s in (-1, 1) for x, y, z in ((1.15, 1.9, 2.38), (1.15, 1.9, 2.90), (1.05, 2.9, 2.84), (0.92, 3.46, 2.62),
                                                          (0.92, 3.46, 2.40), (1.05, 2.9, 2.36))]
    m.add(hull(pts, 0.08, 4), "coat", WHITE_COAT)
    m.box("plastic", BLACK, -0.66, 0.66, 3.44, 3.49, 2.40, 2.64, 0.012, 1)
    m.label("shuttle_sign", (0, 3.492, 2.52), (0, 1, 0), 1.15)
    # the air conditioner and a hatch
    m.add(slab(rounded(rectangle(-0.80, -2.7, 0.80, -0.7), 0.18), 0.17, 0.07, 3), "plastic", (0.70, 0.71, 0.72), at(0, 0, TOP - 0.02))
    for x in (-0.38, 0.38):
        m.add(turned([(0.27, 0.012), (0.27, 0.03, 0.006), (0.22, 0.03), (0.22, 0.0)], 24), "plastic", BLACK, at(x, -1.25, TOP + 0.14))
        m.add(slab(circle(0, 0, 0.222, 15), 0.004, 0.0), "dark", SOOT, at(x, -1.25, TOP + 0.152))
    m.add(slab(rounded(rectangle(-0.35, 0.3, 0.35, 1.0), 0.07), 0.06, 0.02, 2), "plastic", (0.75, 0.76, 0.76), at(0, 0, TOP - 0.01))
    for s in (-1, 1):
        for x, y, z in ((s * 1.05, 2.9, 2.85), (s * 1.0, BACK + 0.10, 2.82)):
            m.add(block(0.10, 0.05, 0.05, 0.015, 1), "amber" if y > 0 else "red", (1.0, 0.45, 0.02) if y > 0 else RED, at(x, y, z))


def ends(m):
    # the front wall of the box, open above the engine hump to the driver
    wall = rectangle(-HALF + 0.001, SKIRT + 0.05, HALF - 0.001, EAVE).difference(rounded(rectangle(-0.98, 0.86, 0.98, 2.28), 0.15))
    m.add(slab(wall, SKIN, 0.008, 1), "paint", place=facing((0, BOX_FRONT - SKIN, 0), (0, 1, 0)))
    # corners and the back wall
    for s in (-1, 1):
        for z0, z1, kind, color in ((SKIRT, SILL, "paint", PAINT), (SILL, HEAD, "screen", GLOSS), (HEAD, EAVE, "coat", NAVY)):
            r = 0.14
            ring = [(s * (HALF - r + math.cos(t) * r), BACK + r - math.sin(t) * r) for t in np.linspace(0, math.pi / 2, 7)]
            inner = [(s * (HALF - r + math.cos(t) * (r - SKIN)), BACK + r - math.sin(t) * (r - SKIN)) for t in np.linspace(math.pi / 2, 0, 7)]
            outline = ring + inner
            m.add(loft([[(x, y, z) for x, y in outline] for z in (z0 + 0.001, z1)], 0.004, 1), kind, color)
    back = rectangle(-HALF + 0.139, SKIRT, HALF - 0.139, EAVE)
    window = rounded(rectangle(-0.85, SILL + 0.10, 0.85, HEAD - 0.07), 0.10)
    place = facing((0, BACK + SKIN, 0), (0, -1, 0))
    m.add(slab(back.difference(window).intersection(rectangle(-9, 0, 9, SILL)), SKIN, 0.005, 1), "paint", place=place)
    m.add(slab(back.difference(window).intersection(rectangle(-9, SILL + 0.002, 9, HEAD)), SKIN, 0.005, 1), "screen", GLOSS, place)
    m.add(slab(back.intersection(rectangle(-9, HEAD + 0.002, 9, 9)), SKIN, 0.005, 1), "coat", NAVY, place)
    for depth in (0.008, 0.022):
        m.add(slab(window.buffer(0.004), 0.004, 0.0), "coat", (0, 0, 0), facing((0, BACK + depth, 0), (0, -1, 0)), node="glass")
    for s in (-1, 1):
        for z, kind, color in ((1.32, "red", RED), (1.13, "amber", (1.0, 0.45, 0.02)), (0.94, "lamp", (0.9, 0.9, 0.9))):
            lamp(m, (s * 0.98, BACK, z), (0, -1, 0), 0.20, 0.16, kind, color)
    m.box("plastic", CLAD, -HALF + 0.02, HALF - 0.02, BACK - 0.08, BACK + 0.10, 0.52, 0.74, 0.04, 2)
    m.box("plastic", BLACK, -0.18, 0.18, BACK - 0.012, BACK, 0.98, 1.18, 0.004, 1)
    m.label("number_plate", (0, BACK - 0.014, 1.08), (0, -1, 0), 0.32)


def cabin(m):
    x = HALF - SKIN - 0.01
    m.box("rubber", (0.10, 0.105, 0.11), -x, x, BACK + 0.06, DOOR[0] - 0.02, 0.94, 0.98, 0.0, density=0.3)
    m.box("rubber", (0.10, 0.105, 0.11), -x, 0.55, DOOR[0] - 0.02, BOX_FRONT - SKIN, 0.94, 0.98, 0.0, density=0.3)
    m.box("plastic", (0.55, 0.56, 0.57), -x, x, BACK + 0.08, BOX_FRONT - SKIN, 2.68, 2.70, 0.0, density=0.3)
    for y in (-3.6, -2.75, -1.9, -1.05, -0.2):
        for sx in (-0.95, -0.50, 0.50, 0.95):
            # plain seats: forty of them, seen only through tinted glass
            m.add(block(0.42, 0.42, 0.10, 0.03, 1), "vinyl", (0.05, 0.08, 0.17), at(sx, y - 0.21, 1.36))
            m.add(block(0.42, 0.09, 0.66, 0.035, 1), "vinyl", (0.05, 0.08, 0.17), at(sx, y - 0.45, 1.70, (10, 0, 0)))
            m.box("coat", BLACK, sx - 0.05, sx + 0.05, y - 0.30, y - 0.20, 0.97, 1.33, 0.0, density=0.3)
    for s in (-1, 1):
        m.pipe("coat", (0.85, 0.55, 0.02), [(s * 0.30, -4.1, 2.45), (s * 0.30, 0.4, 2.45)], 0.018, 8)
        for y in (-3.3, -1.5, 0.3):
            m.pipe("coat", (0.85, 0.55, 0.02), [(s * 0.30, y, 0.98), (s * 0.30, y, 2.68)], 0.018, 8)
    # the luggage rack behind the door
    for z in (1.02, 1.50):
        m.box("alloy", (0.6, 0.62, 0.64), 0.45, 1.18, 0.05, 0.50, z - 0.02, z, 0.006, 1)
        for k, color in enumerate(((0.03, 0.03, 0.05), (0.25, 0.03, 0.03))):
            m.box("cloth", color, 0.55 + 0.30 * k, 0.81 + 0.30 * k, 0.07, 0.48, z, z + 0.40 - 0.08 * k, 0.05, 2)
    for y in (0.04, 0.51):
        m.pipe("zinc", ZINC, [(0.46, y, 0.98), (0.46, y, 2.0)], 0.016, 8)


def running(m):
    for s in (-1, 1):
        wheel(m, (s * 0.98, FRONT_AXLE, WHEEL), WHEEL, 0.25, 0.60, s, (0.70, 0.72, 0.74), "alloy", nuts=8, holes=8, sides=28)
        wheel(m, (s * 1.08, REAR_AXLE, WHEEL), WHEEL, 0.27, 0.60, s, (0.70, 0.72, 0.74), "alloy", nuts=8, holes=8, sides=28)
        m.add(turned([(0, 0.13), (WHEEL, 0.12, 0.04), (WHEEL, -0.12, 0.04), (0, -0.13)][::-1], 28), "rubber", BLACK, at(s * 0.79, REAR_AXLE, WHEEL, (0, 90, 0)))
        # the arches' dark linings
        for axle, x0, x1, r in ((REAR_AXLE, 0.62, HALF - 0.05, WHEEL + 0.11), (FRONT_AXLE, 0.62, 1.02, WHEEL + 0.085)):
            ring = polygon(*arch(axle, WHEEL, r + 0.02, 190, -10, 12), *arch(axle, WHEEL, r, -10, 190, 12))
            m.add(slab(ring, x1 - x0, 0.0), "dark", SOOT, side(ring, s * x0, s * x1), density=0.2)
        # mirrors on arms beside the windscreen
        m.pipe("coat", BLACK, [(s * 1.04, 3.55, 1.50), (s * 1.34, 3.82, 1.52, 0.06), (s * 1.34, 3.82, 2.20, 0.06), (s * 1.00, 3.35, 2.24)], 0.018, 8)
        m.add(block(0.20, 0.09, 0.42, 0.04, 3), "plastic", BLACK, at(s * 1.35, 3.80, 1.85))
        m.add(block(0.17, 0.006, 0.37, 0.002, 1), "chrome", CHROME, at(s * 1.35, 3.752, 1.85))
    for y in (FRONT_AXLE, REAR_AXLE):
        m.pipe("steel", (0.10, 0.10, 0.10), [(-0.95, y, WHEEL), (0.95, y, WHEEL)], 0.06, 10)
    m.box("dark", SOOT, -0.55, 0.55, BACK + 0.2, 3.9, 0.36, 0.60, 0.02, 1, density=0.15)
    for y0, y1 in ((BACK + 0.15, REAR_AXLE - 0.55), (REAR_AXLE + 0.55, DOOR[0])):
        m.box("dark", SOOT, -HALF + 0.08, HALF - 0.08, y0, y1, SKIRT + 0.02, 0.93, 0.0, density=0.15)
    m.box("dark", SOOT, -HALF + 0.08, 0.5, DOOR[0], BOX_FRONT - SKIN - 0.01, SKIRT + 0.02, 0.93, 0.0, density=0.15)
    m.pipe("steel", (0.2, 0.2, 0.2), [(-0.8, BACK + 0.5, 0.45), (-0.8, BACK + 0.02, 0.45)], 0.045, 10)
