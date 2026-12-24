"""High-roof crew van: 5.6 m long, 2.05 m wide, 2.5 m high, wheels 0.70 m. Sliding door on the right.

The lower body is one lofted skin with the arches cut out of it, the roof a second one; between them stand pillars and tinted glass.
"""
import math

import bench
import numpy as np
from fittings import *  # noqa: F403
from bench import Model, hull, loft

HALF = 1.015
WAIST, HEAD = 1.40, 2.10
FRONT_AXLE, REAR_AXLE = 1.85, -1.70
R = 0.35
ARCH_R = 0.43
BLUE_DARK = (0.06, 0.065, 0.075)
YELLOW_TAPE = (0.92, 0.72, 0.02)
# along the length: y, half width, underside, top
SECTIONS = [(-2.78, 0.93, 0.50, 1.38), (-2.73, 0.99, 0.42, 1.40), (-2.60, HALF, 0.38, 1.40), (-1.0, HALF, 0.36, 1.40), (1.25, HALF, 0.36, 1.40),
            (1.60, HALF, 0.36, 1.39), (1.95, 1.008, 0.36, 1.29), (2.30, 0.995, 0.36, 1.21), (2.58, 0.955, 0.38, 1.12), (2.70, 0.90, 0.42, 1.04),
            (2.76, 0.82, 0.50, 0.96)]


def build():
    m = Model("crewvan", 1024)
    lower(m)
    greenhouse(m)
    roof(m)
    inside(m)
    nose(m)
    rear(m)
    sides(m)
    running(m)
    return m


def cross(y, half, low, top):
    """The cross-section: round below, a soft shoulder above."""
    out = []
    for cx, cz, r, start in ((half - 0.13, top - 0.13, 0.13, 0), (-half + 0.13, top - 0.13, 0.13, 90), (-half + 0.09, low + 0.09, 0.09, 180),
                             (half - 0.09, low + 0.09, 0.09, 270)):
        for k in range(5):
            a = math.radians(start + 90 * k / 4)
            out.append((cx + math.cos(a) * r, y, cz + math.sin(a) * r))
    return out


def lower(m):
    skin = loft([cross(*s) for s in SECTIONS], 0.02, 1)
    cutters = []
    for y in (FRONT_AXLE, REAR_AXLE):
        shape = polygon(*arch(y, R, ARCH_R, 0, 180, 10), (y - ARCH_R, 0.0), (y + ARCH_R, 0.0))
        for s in (-1, 1):
            cutters.append(bench.moved(slab(shape, 0.60, 0.0), side(None, s * 0.66, s * 1.26)))
    m.add(bench.soften(bench.cut(skin, *cutters), 0.008, 1, 55.0), "paint")


def side_x(z):
    """How far out the glass stands: the sides lean in above the waist."""
    return 0.995 - 0.055 * (z - WAIST) / (HEAD - WAIST)


def plate(m, s, corners, kind, color, out=0.0, thick=0.02, node="body"):
    """A flat piece of the leaning side, from corners (y, z)."""
    pts = [(s * (side_x(z) + out - d), y, z) for d in (0.0, thick) for y, z in corners]
    m.add(hull(pts, 0.0), kind, color, node=node)


def screen_y(z):
    return 1.66 + (1.02 - 1.66) * (z - WAIST) / (HEAD - WAIST)


def greenhouse(m):
    z0, z1 = WAIST - 0.02, HEAD + 0.02
    for s in (-1, 1):
        plate(m, s, [(-2.55, z0), (screen_y(z0) - 0.03, z0), (screen_y(z1) - 0.03, z1), (-2.55, z1)], "coat", (0, 0, 0), -0.012, 0.004, "glass")
        # the privacy tint behind the front doors: panes one behind the other, because one alone is nearly clear
        for k in (1, 2, 3):
            plate(m, s, [(-2.50, z0), (0.40, z0), (0.40, z1), (-2.50, z1)], "coat", (0, 0, 0), -0.012 - 0.012 * k, 0.004, "glass")
        # pillars: the two ends in body colour, those between black
        plate(m, s, [(screen_y(z0) - 0.09, z0), (screen_y(z0) + 0.03, z0), (screen_y(z1) + 0.03, z1), (screen_y(z1) - 0.09, z1)], "paint", (1, 1, 1))
        plate(m, s, [(-2.76, z0), (-2.42, z0), (-2.42, z1), (-2.74, z1)], "paint", (1, 1, 1), 0.0, 0.05)
        for y, wide in ((0.42, 0.11), (-0.88, 0.09)):
            plate(m, s, [(y - wide / 2, z0), (y + wide / 2, z0), (y + wide / 2, z1), (y - wide / 2, z1)], "plastic", BLACK, 0.004)
        for z, high in ((WAIST + 0.015, 0.05), (HEAD - 0.015, 0.05)):
            plate(m, s, [(-2.45, z - high / 2), (screen_y(z) - 0.04, z - high / 2), (screen_y(z) - 0.05, z + high / 2), (-2.45, z + high / 2)],
                  "rubber", BLACK, 0.008)
    w0, w1 = side_x(z0) - 0.02, side_x(z1) - 0.02
    y0, y1 = screen_y(z0), screen_y(z1)
    m.add(hull([(x, y - d, z) for d in (0.0, 0.006) for x, y, z in ((-w0, y0, z0), (w0, y0, z0), (w1, y1, z1), (-w1, y1, z1))], 0.0),
          "coat", (0, 0, 0), node="glass")
    for x0, x1 in ((-0.50, 0.05), (0.28, 0.80)):
        m.pipe("coat", BLACK, [(x0, screen_y(1.44) + 0.03, 1.44), (x1, screen_y(1.62) + 0.025, 1.62)], 0.011, 6)
    for s in (-1, 1):
        m.pipe("paint", (1, 1, 1), [(s * (w0 - 0.01), y0 - 0.035, z0 - 0.01), (s * (w1 - 0.015), y1 - 0.035, z1 - 0.02)], 0.044, 10)
    # the rear doors: painted below, a window in each
    for s in (-1, 1):
        for k in range(4):
            m.box("coat", (0, 0, 0), s * 0.06, s * 0.82, -2.735 + 0.012 * k, -2.729 + 0.012 * k, 1.50, 2.02, 0.0, node="glass")
        m.box("paint", (1, 1, 1), s * 0.82, s * 0.96, -2.755, -2.69, z0, z1, 0.015, 1)
    m.box("paint", (1, 1, 1), -0.07, 0.07, -2.755, -2.71, z0, z1, 0.01, 1)
    m.box("paint", (1, 1, 1), -0.96, 0.96, -2.755, -2.69, z0, 1.50, 0.015, 1)
    m.box("paint", (1, 1, 1), -0.96, 0.96, -2.755, -2.69, 2.01, z1, 0.015, 1)


def plan(z, half, front, back, rf=0.22, rb=0.10):
    out = []
    for cx, cy, r, start in ((half - rf, front - rf, rf, 0), (-half + rf, front - rf, rf, 90), (-half + rb, back + rb, rb, 180),
                             (half - rb, back + rb, rb, 270)):
        for k in range(6):
            a = math.radians(start + 90 * k / 5)
            out.append((cx + math.cos(a) * r, cy + math.sin(a) * r, z))
    return out


def roof(m):
    w = side_x(HEAD)
    rings = [plan(HEAD, w, 1.05, -2.76), plan(2.20, w - 0.008, 0.98, -2.755), plan(2.34, w - 0.04, 0.82, -2.74), plan(2.43, w - 0.11, 0.60, -2.70),
             plan(2.475, w - 0.22, 0.38, -2.62), plan(2.49, w - 0.42, 0.15, -2.50)]
    m.add(loft(rings, 0.012, 1), "paint")
    for x in (-0.45, 0.0, 0.45):
        m.box("paint", (1, 1, 1), x - 0.05, x + 0.05, -2.1, -0.35, 2.47, 2.51, 0.015, 1)
    m.box("coat", BLUE_DARK, -0.45, 0.45, -0.10, 0.12, 2.47, 2.52, 0.012, 1)
    m.box("amber", (1.0, 0.45, 0.02), -0.40, 0.40, -0.07, 0.09, 2.52, 2.61, 0.04, 2)


def inside(m):
    m.box("coat", (0.05, 0.052, 0.056), -0.93, 0.93, -2.68, 1.55, 1.39, 1.408, 0.0)
    m.box("plastic", (0.07, 0.072, 0.08), -0.90, 0.90, 1.25, 1.52, 1.40, 1.53, 0.05, 1)
    steering(m, (-0.48, 1.34, 1.42), (-0.48, 1.14, 1.60), 0.18)
    for y, xs in ((0.75, (-0.48, 0.48)), (-0.35, (-0.60, -0.12, 0.55)), (-1.35, (-0.60, -0.12, 0.55))):
        for x in xs:
            m.box("vinyl", (0.13, 0.15, 0.20), x - 0.22, x + 0.22, y - 0.14, y - 0.03, 1.40, 1.82, 0.045, 1)
            m.box("vinyl", (0.13, 0.15, 0.20), x - 0.11, x + 0.11, y - 0.12, y - 0.04, 1.84, 2.00, 0.035, 1)


def nose(m):
    m.box("plastic", BLACK, -0.47, 0.47, 2.70, 2.762, 0.68, 0.95, 0.02, 1)
    mesh_grille(m, (0, 2.764, 0.80), (0, 1, 0), 0.80, 0.22, 0.08, 0.012, "coat", (0.10, 0.10, 0.11))
    m.box("chrome", (0.75, 0.77, 0.8), -0.42, 0.42, 2.77, 2.79, 0.915, 0.945, 0.008, 1)
    for s in (-1, 1):
        m.box("plastic", BLACK, s * 0.46, s * 0.82, 2.70, 2.775, 0.70, 0.94, 0.03, 1)
        m.box("lamp", (0.95, 0.95, 0.92), s * 0.49, s * 0.79, 2.765, 2.79, 0.77, 0.91, 0.02, 1)
        m.box("amber", (1.0, 0.45, 0.02), s * 0.49, s * 0.79, 2.765, 2.788, 0.72, 0.755, 0.006, 1)
    m.add(slab(polygon((-1.0, 2.38), (-1.0, 2.64), (-0.72, 2.82), (0.72, 2.82), (1.0, 2.64), (1.0, 2.38), (0.62, 2.38), (0.62, 2.55), (-0.62, 2.55),
                        (-0.62, 2.38)), 0.26, 0.05, 1), "plastic", BLACK, at(0, 0, 0.40))
    m.label("number_plate", (0, 2.822, 0.54), (0, 1, 0), 0.32)


def rear(m):
    m.box("plastic", BLACK, -1.0, 1.0, -2.82, -2.62, 0.40, 0.66, 0.06, 1)
    m.box("tread", (0.45, 0.46, 0.47), -0.6, 0.6, -2.825, -2.66, 0.655, 0.675, 0.004, 1)
    m.box("rubber", BLACK, -0.004, 0.004, -2.786, -2.776, 0.68, 1.38, 0.0)
    m.box("chrome", (0.6, 0.6, 0.62), 0.04, 0.17, -2.81, -2.778, 1.14, 1.19, 0.008, 1)
    for s in (-1, 1):
        m.box("red", (0.75, 0.02, 0.015), s * 0.83, s * 0.95, -2.80, -2.73, 0.98, 1.36, 0.025, 1)
        m.box("lamp", (0.9, 0.9, 0.9), s * 0.83, s * 0.95, -2.803, -2.73, 0.88, 0.97, 0.015, 1)
    m.box("coat", YELLOW_TAPE, -0.78, 0.78, -2.792, -2.778, 0.98, 1.08, 0.0)
    m.label("number_plate", (-0.45, -2.793, 0.83), (0, -1, 0), 0.32)


def sides(m):
    for s in (-1, 1):
        x = s * HALF
        for y0, y1 in ((-2.58, REAR_AXLE - 0.48), (REAR_AXLE + 0.48, FRONT_AXLE - 0.48)):
            m.box("plastic", BLACK, x - s * 0.03, x + s * 0.014, y0, y1, 0.37, 0.58, 0.012, 1)
        for y in (FRONT_AXLE, REAR_AXLE):
            ring = polygon(*arch(y, R, ARCH_R + 0.065, 0, 180, 10), *arch(y, R, ARCH_R - 0.01, 180, 0, 10))
            m.add(slab(ring, 0.05, 0.012, 1), "plastic", BLACK, side(None, s * (HALF - 0.025), s * (HALF + 0.022)))
            liner = polygon(*arch(y, R, ARCH_R + 0.03, 0, 180, 10), *arch(y, R, ARCH_R - 0.005, 180, 0, 10))
            m.add(slab(liner, 0.34, 0.0), "coat", SOOT, side(None, s * 0.66, s * 1.0), density=0.3)
        m.box("coat", SOOT, s * 0.64, s * 0.67, -2.2, 2.3, 0.36, 0.78, 0.0, density=0.3)
        m.box("coat", YELLOW_TAPE, x, x + s * 0.009, -2.60, 1.60, 1.04, 1.16, 0.0, density=0.5)
        m.label("crew_name", (x + s * 0.004, -0.25, 0.83), (s, 0, 0), 1.35)
        # the front door's gap and handle, the mirror
        for y in (1.55, 0.44):
            m.box("rubber", BLACK, x - s * 0.004, x + s * 0.008, y - 0.007, y + 0.007, 0.56, 1.33, 0.0)
        m.box("plastic", BLACK, x, x + s * 0.028, 0.55, 0.70, 1.23, 1.27, 0.01, 1)
        m.pipe("coat", BLACK, [(s * 0.99, 1.50, 1.42), (s * 1.14, 1.56, 1.48)], 0.028, 8)
        m.add(block(0.14, 0.11, 0.30, 0.04, 2), "plastic", BLACK, at(s * 1.17, 1.56, 1.56))
        m.box("chrome", (0.8, 0.82, 0.85), s * 1.115, s * 1.225, 1.498, 1.505, 1.45, 1.68, 0.0)
        marker = (x + s * 0.004, 2.0, 0.92)
        lamp(m, marker, (s, 0, 0), 0.12, 0.05, "amber", (1.0, 0.45, 0.02))
    # the sliding door on the right: its gaps, handle and the rail behind it
    for y in (0.34, -0.88):
        m.box("rubber", BLACK, HALF - 0.004, HALF + 0.008, y - 0.007, y + 0.007, 0.50, 1.36, 0.0)
    m.box("plastic", BLACK, HALF, HALF + 0.03, 0.14, 0.29, 1.23, 1.28, 0.01, 1)
    m.box("plastic", BLACK, HALF - 0.01, HALF + 0.016, -2.30, -0.90, 1.26, 1.31, 0.008, 1)
    m.box("tread", (0.45, 0.46, 0.47), HALF - 0.06, HALF + 0.04, -0.80, 0.34, 0.35, 0.39, 0.008, 1)


def running(m):
    for y in (FRONT_AXLE, REAR_AXLE):
        for s in (-1, 1):
            wheel(m, (s * 0.88, y, R), R, 0.25, rim=0.64, side=s, paint=(0.66, 0.68, 0.70), nuts=5, holes=7, sides=24, grooves=2)
        m.pipe("coat", BLACK, [(-0.85, y, R), (0.85, y, R)], 0.05, 8)
    m.box("coat", (0.05, 0.052, 0.056), -0.64, 0.64, -2.6, 2.5, 0.33, 0.50, 0.03, 1, density=0.3)
    m.pipe("steel", STEEL, [(-0.55, -2.0, 0.36), (-0.55, -2.80, 0.34)], 0.04, 8)
