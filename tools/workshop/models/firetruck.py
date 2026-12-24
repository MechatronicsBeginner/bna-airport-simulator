"""Airport crash truck with three axles: 11.6 m long, 3.0 m wide, 3.7 m high, wheels 1.35 m.

The cab's nose, glasshouse and roof are lofts over one outline seen from above, so the front is curved and raked in one piece.
"""
import math

import bench
import numpy as np
import truck_cab
from fittings import *  # noqa: F403
from bench import Model, Raw, hull, loft

HALF = 1.48
CAB_BACK = 2.80
SILL, WAIST, HEAD, ROOF = 0.95, 1.90, 3.08, 3.34
AXLES = (3.75, -2.15, -3.80)
R, TYRE = 0.675, 0.52
STRIPE = (1.62, 1.84)
WHITE_TAPE = (0.86, 0.87, 0.86)
DARK = (0.06, 0.063, 0.07)
FRAME = (0.05, 0.052, 0.056)
ALU = (0.60, 0.62, 0.64)
BLUE = (0.03, 0.12, 0.85)


def front_y(z):
    """Where the middle of the cab's front stands at a height."""
    for (z0, y0), (z1, y1) in zip(PROFILE, PROFILE[1:]):
        if z <= z1:
            return y0 + (y1 - y0) * max(0.0, z - z0) / (z1 - z0)
    return PROFILE[-1][1]


PROFILE = [(SILL, 5.52), (1.15, 5.68), (1.62, 5.68), (WAIST, 5.50), (HEAD, 4.72)]


def nose_points(z, out=0.0):
    """The front half of the outline seen from above, from the left side to the right side."""
    y = front_y(z) + out
    w = HALF + out
    return [(-w, y - 0.62), (-w + 0.07, y - 0.32), (-w + 0.30, y - 0.12), (-0.80, y), (0.80, y),
            (w - 0.30, y - 0.12), (w - 0.07, y - 0.32), (w, y - 0.62)]


def ring(z, inset=0.0, y=None):
    pts = nose_points(z, -inset)
    if y is not None:
        move = y - front_y(z)
        pts = [(x, v + move) for x, v in pts]
    return [(x, v, z) for x, v in pts] + [(HALF - inset, CAB_BACK + inset, z), (-HALF + inset, CAB_BACK + inset, z)]


def build():
    m = Model("firetruck", 2048)
    lower_cab(m)
    glasshouse(m)
    inside(m)
    body(m)
    doors(m)
    stripes(m)
    roof(m)
    boom(m)
    bumper(m)
    rear(m)
    chassis(m)
    return m


def lower_cab(m):
    shell = loft([ring(z) for z, _ in PROFILE[:4]], 0.035, 2)
    arches = []
    y = AXLES[0]
    profile = polygon(*arch(y, R, R + 0.13, 0, 180, 12), (y - R - 0.13, 0.0), (y + R + 0.13, 0.0))
    for s in (-1, 1):
        arches.append(bench.moved(slab(profile, 0.75, 0.0), side(None, s * 0.85, s * 1.6)))
    m.add(bench.soften(bench.cut(shell, *arches), 0.012, 1, 50.0), "paint")


def quad(a, b, c, d, thick=0.012):
    """A thin plate with these four corners, anticlockwise seen from outside."""
    pts = [np.array(p, float) for p in (a, b, c, d)]
    n = np.cross(pts[1] - pts[0], pts[3] - pts[0])
    n /= np.linalg.norm(n)
    return hull([tuple(p) for p in pts] + [tuple(p - n * thick) for p in pts], 0.0)


def glasshouse(m):
    low, high = ring(WAIST), ring(HEAD)
    # windscreen: the five faces of the curved front, one black rim and two posts
    for k in range(1, 6):
        a, b = low[k], low[k + 1]
        c, d = high[k + 1], high[k]
        m.add(quad(a, b, c, d), "coat", (0, 0, 0), node="glass")
    for z, pts in ((WAIST + 0.03, low), (HEAD - 0.04, high)):
        line = [(x, y + 0.006, z) for x, y, _ in ring(z)[1:7]]
        m.pipe("rubber", BLACK, line, 0.045, 8)
    for k in (3, 4):
        m.pipe("rubber", BLACK, [low[k], high[k]], 0.022, 6)
    for k in (1, 6):
        m.pipe("paint", (1, 1, 1), [low[k], high[k]], 0.075, 10)
    # wipers lying on the screen
    for x0, x1 in ((-0.55, 0.05), (0.45, 1.05)):
        z0, z1 = WAIST + 0.06, WAIST + 0.55
        m.pipe("coat", BLACK, [(x0, front_y(z0) + 0.06, z0), (x1, front_y(z1) + 0.04, z1)], 0.014, 6)
        m.bar("rubber", BLACK, (x1 - 0.28, front_y(z1 - 0.12) + 0.035, z1 - 0.12), (x1 + 0.18, front_y(z1 + 0.12) + 0.035, z1 + 0.12), 0.03, 0.025)
    # the sides: a wall with one tall door window and a smaller one behind
    front_low, front_high = front_y(WAIST) - 0.62, front_y(HEAD) - 0.62
    wall = polygon((CAB_BACK, WAIST - 0.02), (front_low, WAIST - 0.02), (front_high, HEAD), (CAB_BACK, HEAD))
    big = rounded(polygon((3.36, 2.16), (front_low - 0.03, 2.16), (front_high - 0.05, 2.96), (3.36, 2.96)), 0.11)
    small = rounded(rectangle(2.92, 2.35, 3.22, 2.96), 0.08)
    for s in (-1, 1):
        m.add(slab(wall.difference(big).difference(small), 0.06, 0.008, 1), "paint", place=side(None, s * (HALF - 0.06), s * HALF))
        for hole in (big, small):
            m.add(slab(hole.buffer(0.004), 0.006, 0.0), "coat", (0, 0, 0), side(None, s * (HALF - 0.03), s * (HALF - 0.024)), node="glass")
            rim = hole.buffer(0.03).difference(hole.buffer(-0.02))
            m.add(slab(rim, 0.016, 0.004, 1), "rubber", BLACK, side(None, s * (HALF - 0.004), s * (HALF + 0.012)))
    # rear wall of the cab
    m.box("paint", (1, 1, 1), -HALF + 0.02, HALF - 0.02, CAB_BACK, CAB_BACK + 0.08, WAIST - 0.05, HEAD + 0.02, 0.02, 1)
    # the roof with its crown, and a black sun visor over the screen
    m.add(loft([ring(HEAD, 0.0), ring(3.19, -0.015, 4.76), ring(3.28, 0.05, 4.72), ring(ROOF, 0.20, 4.66)], 0.02, 1), "paint")
    visor = [(x, y + 0.02, 3.09) for x, y, _ in ring(HEAD)[1:7]]
    m.pipe("coat", DARK, visor, 0.05, 8)


def inside(m):
    m.box("coat", DARK, -1.40, 1.40, CAB_BACK + 0.1, 4.95, 1.80, 1.90, 0.02, 1)
    m.box("plastic", DARK, -1.40, 1.40, CAB_BACK + 0.08, CAB_BACK + 0.10, 1.90, HEAD - 0.02, 0.004, 1)
    dash = [(x, y - 0.10, 1.90) for x, y, _ in ring(WAIST)[1:7]] + [(x, y - 0.55, 1.90) for x, y, _ in ring(WAIST)[1:7]]
    m.add(hull(dash + [(x, y, 2.09) for x, y, _ in dash], 0.04, 1), "plastic", DARK)
    for x in (-0.85, 0.0, 0.85):
        y = 3.88 if x == 0 else 3.70
        m.box("vinyl", (0.07, 0.075, 0.09), x - 0.26, x + 0.26, y - 0.45, y, 1.98, 2.12, 0.05, 1)
        m.box("vinyl", (0.07, 0.075, 0.09), x - 0.24, x + 0.24, y - 0.56, y - 0.42, 2.05, 2.78, 0.06, 1)
    steering(m, (0.0, 4.72, 1.95), (0.0, 4.48, 2.22), 0.22)
    for x in (-0.55, 0.55):
        m.box("screen", (0.1, 0.25, 0.35), x - 0.16, x + 0.16, 4.62, 4.66, 2.10, 2.30, 0.01, 1)


def body(m):
    outline = polygon((-5.66, SILL + 0.05), (CAB_BACK - 0.03, SILL + 0.05), (CAB_BACK - 0.03, 3.02), (-5.66, 3.02))
    for y in AXLES[1:]:
        outline = outline.difference(polygon(*arch(y, R, R + 0.12, 0, 180, 12), (y - R - 0.12, 0.0), (y + R + 0.12, 0.0)))
    m.add(slab(outline, 2 * HALF, 0.05, 2), "paint", place=seen(-HALF))
    for y in AXLES:
        flare = polygon(*arch(y, R, R + 0.27, 8, 172, 12), *arch(y, R, R + 0.11, 172, 8, 12))
        if y != AXLES[0]:
            flare = flare.intersection(rectangle(-5.6, 0.4, 2.7, 3.0))
        for s in (-1, 1):
            m.add(slab(flare, 0.13, 0.025, 1), "plastic", BLACK, side(None, s * (HALF - 0.06), s * (HALF + 0.07)))
            liner = polygon(*arch(y, R, R + 0.14, 0, 180, 12), *arch(y, R, R + 0.09, 180, 0, 12))
            m.add(slab(liner, 0.55, 0.0), "coat", FRAME, side(None, s * 0.90, s * 1.45), density=0.3)


def roller(m, s, y0, y1, z0, z1):
    """A roller shutter in its frame: flat slats, a bar to pull it by."""
    x = s * HALF
    m.box("coat", DARK, x - s * 0.02, x + s * 0.012, y0 - 0.045, y1 + 0.045, z0 - 0.045, z1 + 0.045, 0.006, 1)
    count = max(3, round((z1 - z0) / 0.115))
    step = (z1 - z0) / count
    for k in range(count):
        m.box("alloy", ALU, x, x + s * 0.028, y0, y1, z0 + step * k + 0.007, z0 + step * (k + 1) - 0.007, 0.0, 1, density=0.5)
    m.pipe("chrome", (0.75, 0.76, 0.78), [(x + s * 0.065, y0 + 0.08, z0 + 0.13), (x + s * 0.065, y1 - 0.08, z0 + 0.13)], 0.022, 8)
    for y in (y0 + 0.1, y1 - 0.1):
        m.pipe("chrome", (0.75, 0.76, 0.78), [(x, y, z0 + 0.13), (x + s * 0.065, y, z0 + 0.13)], 0.015, 6)


def doors(m):
    for s in (-1, 1):
        roller(m, s, 1.30, 2.55, 1.22, 2.66)
        roller(m, s, -0.05, 1.15, 1.22, 2.66)
        roller(m, s, -1.18, -0.20, 1.22, 2.66)
        roller(m, s, -2.90, -1.35, 2.05, 2.66)
        roller(m, s, -4.45, -3.05, 2.05, 2.66)
        roller(m, s, -5.52, -4.75, 1.22, 2.66)
        m.label("fire_name", (s * (HALF + 0.004), -0.9, 2.86), (s, 0, 0), 3.3)
        # the cab door: its gap, handle, steps and grab rails
        gap = rounded(polygon((3.28, 1.05), (4.55, 1.05), (4.75, 1.80), (front_y(WAIST) - 0.64, 2.0), (front_y(3.0) - 0.64, 3.0), (3.28, 3.0)), 0.10)
        gap = gap.difference(circle(AXLES[0], R, R + 0.29))
        line = gap.difference(gap.buffer(-0.022))
        m.add(slab(line, 0.008, 0.0), "rubber", BLACK, side(None, s * (HALF - 0.002), s * (HALF + 0.006)))
        m.box("coat", DARK, s * HALF, s * (HALF + 0.04), 3.34, 3.52, 1.99, 2.05, 0.012, 1)
        handle(m, (s * HALF, 3.16, 1.25), (s * HALF, 3.16, 2.75), (s, 0, 0), 0.09, 0.025, "chrome", (0.75, 0.76, 0.78))
        m.label("unit_fire", (s * (HALF + 0.004), 3.95, 2.00), (s, 0, 0), 0.80)
        for y0, y1 in ((2.82, 3.02),):
            for z in (0.62, 0.95):
                m.box("tread", (0.45, 0.46, 0.47), s * 1.10, s * (HALF + 0.02), y0 - 0.2, y1, z - 0.04, z, 0.01, 1)
            for y in (y0 - 0.2, y1 - 0.03):
                m.box("coat", FRAME, s * 1.15, s * 1.45, y, y + 0.03, 0.62, 1.05, 0.006, 1)
        # mirrors on their arms ahead of the screen's posts
        x = s * (HALF + 0.22)
        m.pipe("coat", BLACK, [(s * HALF, 4.35, 3.02), (x, 4.78, 3.05, 0.08), (x, 4.80, 2.62)], 0.022, 8)
        m.add(block(0.20, 0.09, 0.46, 0.04, 2), "plastic", BLACK, at(x, 4.80, 2.38))
        m.box("chrome", (0.8, 0.82, 0.85), x - 0.08, x + 0.08, 4.75, 4.757, 2.18, 2.58, 0.002, 1)
        # amber side markers and white work lamps high on the body
        for y in (2.60, -5.45):
            lamp(m, (s * HALF, y, 2.90), (s, 0, 0), 0.20, 0.10, "amber", (1.0, 0.45, 0.02))


def stripes(m):
    z0, z1 = STRIPE
    for s in (-1, 1):
        # on the body it runs over the shutters, so it stands off them
        for y0, y1 in ((1.30, 2.55), (-0.05, 1.15), (-1.18, -0.20), (-5.52, -4.75)):
            m.box("coat", WHITE_TAPE, s * (HALF + 0.028), s * (HALF + 0.040), y0, y1, z0, z1, 0.002, 1, density=0.4)
        for y0, y1 in ((2.55, 2.77), (1.15, 1.30), (-0.20, -0.05), (-1.30, -1.18), (-4.75, -4.62), (-5.62, -5.52), (2.80, 4.72)):
            m.box("coat", WHITE_TAPE, s * HALF, s * (HALF + 0.014), y0, y1, z0, z1, 0.002, 1, density=0.4)
    m.pipe("coat", WHITE_TAPE, [(x, y, 1.73) for x, y, _ in ring(1.62)], 0.0, section=[(-0.012, -0.08), (0.012, -0.08), (0.012, 0.08), (-0.012, 0.08)])


def roof(m):
    z = 3.02
    m.box("tread", (0.50, 0.51, 0.53), -1.20, 1.20, -5.45, 2.60, z, z + 0.03, 0.006, 1)
    for s in (-1, 1):
        m.box("paint", (1, 1, 1), s * 1.20, s * 1.46, -5.60, 2.70, z - 0.02, z + 0.10, 0.04, 2)
        ys = [-5.45, -4.1, -2.75, -1.4, -0.05, 1.3, 2.55]
        for y in ys:
            m.pipe("zinc", ZINC, [(s * 1.38, y, z + 0.08), (s * 1.38, y, 3.42)], 0.022, 6)
        m.pipe("zinc", ZINC, [(s * 1.38, ys[0], 3.42), (s * 1.38, ys[-1], 3.42)], 0.028, 8)
    # light bars on the cab roof: red and blue in turn on black feet
    for y, wide in ((4.38, 1.15), ):
        m.box("coat", DARK, -wide, wide, y - 0.14, y + 0.14, ROOF - 0.03, ROOF + 0.04, 0.02, 1)
        for k in range(8):
            x = -wide + 0.04 + k * (2 * wide - 0.08) / 8
            kind, color = ("red", (0.8, 0.02, 0.01)) if k % 2 == 0 else ("lamp", BLUE)
            m.box(kind, color, x + 0.01, x + (2 * wide - 0.08) / 8 - 0.01, y - 0.12, y + 0.12, ROOF + 0.04, ROOF + 0.15, 0.03, 1)
    for s in (-1, 1):
        m.box("coat", DARK, s * 1.05, s * 1.40, -5.45, -5.20, 3.10, 3.18, 0.02, 1)
        m.box("red", (0.8, 0.02, 0.01), s * 1.09, s * 1.36, -5.43, -5.22, 3.18, 3.30, 0.04, 1)
        lamp(m, (s * 0.95, front_y(HEAD) - 0.02, 3.20), (0, 1, 0.15), 0.26, 0.11)
        lamp(m, (s * 0.60, front_y(HEAD) - 0.01, 3.20), (0, 1, 0.15), 0.26, 0.11)
    m.pipe("coat", BLACK, [(-0.9, 3.0, ROOF), (-0.9, 2.9, 3.70)], 0.008, 6)


def boom(m):
    """The second water cannon on its boom, folded along the roof."""
    m.add(turned([(0, 0.20), (0.36, 0.20, 0.04), (0.42, 0.04), (0.42, 0)], 24), "coat", DARK, at(0, -4.55, 3.05))
    for s in (-1, 1):
        m.add(hull([(s * 0.18, -4.85, 3.20), (s * 0.30, -4.85, 3.20), (s * 0.18, -4.25, 3.20), (s * 0.30, -4.25, 3.20),
                    (s * 0.18, -4.68, 3.62), (s * 0.30, -4.68, 3.62), (s * 0.18, -4.45, 3.62), (s * 0.30, -4.45, 3.62)], 0.03, 1), "coat", DARK)
    m.bar("paint", (1, 1, 1), (0, -4.70, 3.48), (0, 1.60, 3.50), 0.30, 0.24, 0.035, 2)
    m.bar("coat", WHITE_TAPE, (0, 1.20, 3.50), (0, 2.45, 3.51), 0.20, 0.16, 0.025, 2)
    m.pipe("steel", STEEL, [(0, -2.6, 3.10), (0, -1.6, 3.40)], 0.07, 12)
    m.pipe("chrome", (0.7, 0.72, 0.74), [(0.22, -4.5, 3.45), (0.22, 2.2, 3.47, 0.1), (0.05, 2.5, 3.50)], 0.05, 10)
    m.box("coat", DARK, -0.25, 0.25, 0.35, 0.65, 3.05, 3.38, 0.03, 1)
    cannon(m, (0, 2.55, 3.50), 0.11)


def cannon(m, where, radius):
    x, y, z = where
    m.add(turned([(0, -0.12), (radius * 1.3, -0.12, 0.02), (radius * 1.3, 0.08, 0.02), (radius, 0.12), (radius * 0.75, 0.38), (radius * 1.15, 0.42),
                  (radius * 1.15, 0.55, 0.01), (radius * 0.7, 0.55), (radius * 0.7, 0.45), (0, 0.45)], 20), "coat", (0.70, 0.04, 0.02), at(x, y, z, (-90, 0, 0)))


def bumper(m):
    plan = [(-1.50, 5.00), (1.50, 5.00), (1.50, 5.36), (1.05, 5.80), (-1.05, 5.80), (-1.50, 5.36)]
    m.add(slab(polygon(*plan), 0.40, 0.07, 2), "coat", DARK, at(0, 0, 0.66))
    for s in (-1, 1):
        x = s * 0.98
        y = front_y(1.38)
        m.box("plastic", BLACK, x - 0.30, x + 0.30, y - 0.16, y + 0.015, 1.22, 1.54, 0.05, 2)
        for dx in (-0.13, 0.13):
            truck_cab.round_lens(m, (x + dx, y + 0.015, 1.38), (0, 1, 0), 0.105, "lamp", (0.95, 0.95, 0.92))
        lamp(m, (s * 0.72, 5.80, 0.87), (0, 1, 0), 0.30, 0.13, "amber", (1.0, 0.45, 0.02))
        m.pipe("steel", STEEL, [(s * 0.42, 5.72, 0.70), (s * 0.42, 5.86, 0.70, 0.04), (s * 0.55, 5.86, 0.70, 0.04), (s * 0.55, 5.72, 0.70)], 0.03, 8)
    # grille between the lamps
    y = front_y(1.38)
    mesh_grille(m, (0, y + 0.004, 1.34), (0, 1, 0), 1.20, 0.34, 0.09, 0.016, "coat", (0.12, 0.12, 0.13))
    m.label("fire_name", (0, y + 0.02, 1.76), (0, 1, 0), 1.6)
    # the bumper's water cannon
    m.add(turned([(0, 0.16), (0.17, 0.16, 0.03), (0.20, 0)], 20), "coat", DARK, at(0, 5.62, 1.02))
    m.add(turned([(0, 0.14), (0.09, 0.14, 0.04), (0.10, 0)], 16), "coat", (0.70, 0.04, 0.02), at(0, 5.62, 1.12))
    cannon(m, (0, 5.52, 1.18), 0.09)


def rear(m):
    y = -5.66
    m.box("coat", DARK, -1.20, 1.20, y - 0.02, y + 0.01, 1.20, 2.80, 0.008, 1)
    for k in range(6):
        m.box("alloy", ALU, -1.12, 0.52, y - 0.045, y - 0.02, 1.28 + 0.25 * k, 1.50 + 0.25 * k, 0.008, 1, density=0.5)
    for x in (0.68, 1.06):
        m.pipe("zinc", ZINC, [(x, y - 0.11, 0.80), (x, y - 0.11, 3.20, 0.15), (x, y + 0.25, 3.40, 0.1), (x, y + 0.35, 3.10)], 0.028, 8)
        m.pipe("zinc", ZINC, [(x, y, 1.6), (x, y - 0.11, 1.6)], 0.018, 6)
    for k in range(9):
        m.box("tread", ALU, 0.68, 1.06, y - 0.15, y - 0.07, 0.85 + 0.27 * k, 0.885 + 0.27 * k, 0.008, 1)
    m.box("hazard", (0.95, 0.62, 0.04), -1.45, 1.45, -5.80, -5.62, 0.72, 1.14, 0.03, 1)
    for s in (-1, 1):
        for x, kind, color in ((1.25, "red", (0.75, 0.02, 0.015)), (0.98, "amber", (1.0, 0.45, 0.02)), (0.71, "lamp", (0.9, 0.9, 0.9))):
            truck_cab.round_lens(m, (s * x, -5.80, 0.93), (0, -1, 0), 0.085, kind, color)
    m.label("number_plate", (-0.30, -5.803, 0.93), (0, -1, 0), 0.34)


def coarse_wheel(m, x, y, s):
    """A tyre with two staggered rows of big lugs. Drawn here, because six of the fittings' wheels cost too many triangles."""
    r, w, h = R - 0.035, TYRE / 2, R * 0.50
    m.turns(at(x, y, R), R, TYRE)
    turn = at(x, y, R, (0, 90 * s, 0))
    m.add(turned([(h, -w * 0.75), (r * 0.82, -w), (r * 0.97, -w * 0.88), (r, -w * 0.7), (r, w * 0.7), (r * 0.97, w * 0.88), (r * 0.82, w),
                  (h, w * 0.75)], 24), "rubber", BLACK, turn)
    face = [(h, w * 0.70), (h + 0.012, w * 0.86), (h * 0.90, w * 0.66), (h * 0.80, w * 0.35), (h * 0.45, w * 0.38), (h * 0.34, w * 0.72), (0.0, w * 0.76)]
    m.add(turned(face, 24, looks=1), "coat", (0.55, 0.56, 0.58), turn)
    m.add(turned([(h, -w * 0.72), (0.0, -w * 0.5)], 12, looks=-1), "coat", FRAME, turn, density=0.3)
    for k in range(10):
        a = math.tau * k / 10
        m.add(turned([(0, 0.035), (0.024, 0.035), (0.028, 0.0)], 6), "steel", STEEL, turn @ at(math.cos(a) * h * 0.58, math.sin(a) * h * 0.58, w * 0.37),
              density=0.3)
    lug = block(TYRE * 0.46, 0.11, 0.05, 0.012, 1)
    for row, shift in ((-1, 0.0), (1, 0.5)):
        places = []
        for k in range(18):
            a = math.tau * (k + shift) / 18 - math.pi / 2
            places.append(at(x + row * TYRE * 0.22, y + math.cos(a) * (R - 0.025), R + math.sin(a) * (R - 0.025), (math.degrees(a) - 90, 0, 0)))
        m.add(lug, "rubber", BLACK, copies=places, density=0.4)


def chassis(m):
    for y in AXLES:
        for s in (-1, 1):
            coarse_wheel(m, s * 1.22, y, s)
        m.pipe("coat", FRAME, [(-1.0, y, R), (1.0, y, R)], 0.11, 12)
        m.add(turned([(0, 0.26), (0.20, 0.20, 0.08), (0.30, 0.04), (0.30, -0.04), (0.20, -0.20, 0.08), (0, -0.26)], 16), "coat", FRAME,
              at(0, y, R, (-90, 0, 0)))
    for s in (-1, 1):
        m.box("coat", FRAME, s * 0.45, s * 0.62, -5.55, 5.1, 0.72, 0.98, 0.01, 1, density=0.4)
        # tanks and lockers between the axles
        m.box("alloy", ALU, s * 0.75, s * 1.40, -0.55, 1.20, 0.52, 0.98, 0.09, 2)
        m.box("coat", DARK, s * 0.75, s * 1.42, 1.35, 2.55, 0.55, 0.98, 0.05, 1)
        m.box("coat", DARK, s * 0.75, s * 1.42, -1.25, -0.70, 0.55, 0.98, 0.05, 1)
    m.box("coat", FRAME, -0.45, 0.45, -5.5, 5.0, 0.62, 0.95, 0.04, 1, density=0.3)


