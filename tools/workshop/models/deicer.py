"""Deicing truck: 9.5 m long, 2.5 m wide, an insulated tank for 1,800 gallons, a heater, and a folded boom with a glazed cabin over the cab."""
import math

import truck_cab
from fittings import *  # noqa: F403
from bench import Model, hull, loft

FRONT = 4.63
REARS = [-2.45, -3.52]
BACK = -4.42
TANK_Y0, TANK_Y1 = -2.95, 1.90
TANK_W, LOW, TOP, TR = 2.44, 1.02, 2.62, 0.38
ORANGE = (0.90, 0.32, 0.02)
ALU = (0.58, 0.60, 0.62)
WHITE_PAINT = (1, 1, 1)


def build():
    m = Model("deicer", 2048)
    truck_cab.cab(m, FRONT, "unit_fuel", ORANGE, antenna=False)
    truck_cab.running_gear(m, FRONT, REARS, BACK + 0.03)
    truck_cab.exhaust(m, FRONT)
    truck_cab.mudguard(m, REARS[1], REARS[0])
    truck_cab.tail_lamps(m, BACK)
    truck_cab.fuel_tank(m, -1, 1.55, 0.95)
    truck_cab.battery_box(m, 1, 1.75, 0.55)
    tank(m)
    heater(m)
    boom(m)
    cabin(m)
    under(m)
    return m


def section(y, grow=0.0, count=5):
    out = []
    r = TR + grow
    hx, hz, mid = TANK_W / 2 - TR, (TOP - LOW) / 2 - TR, (TOP + LOW) / 2
    for k, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(count + 1):
            a = math.pi / 2 * (k + i / count)
            out.append((sx * hx + math.cos(a) * r, y, mid + sz * hz + math.sin(a) * r))
    return out


def tank(m):
    ends = [(0.0, -0.12), (0.03, -0.045), (0.08, -0.008), (0.12, 0.0)]
    rings = [section(TANK_Y0 + d, g) for d, g in ends] + [section(TANK_Y1 - d, g) for d, g in reversed(ends)]
    m.add(loft(rings), "paint")
    for y in (-1.90, 0.95):
        band = [section(y - 0.06, -0.004), section(y - 0.04, 0.024), section(y + 0.04, 0.024), section(y + 0.06, -0.004)]
        m.add(loft(band, caps=False), "alloy", ALU, density=0.6)
    for s in (-1, 1):
        x = s * TANK_W / 2
        m.box("coat", ORANGE, x - s * 0.004, x + s * 0.012, TANK_Y0 + 0.14, TANK_Y1 - 0.14, 1.42, 1.62, 0.0, density=0.5)
        m.label("deice_name", (x + s * 0.016, -0.50, 2.02), (s, 0, 0), 2.10)
        m.label("stand_clear", (x + s * 0.016, -2.43, 1.96), (s, 0, 0), 0.55)
    for y in (-2.3, 1.25):
        m.add(turned([(0, 0.09), (0.17, 0.09), (0.20, 0.05), (0.25, 0.04, 0.01), (0.25, 0)], 14), "alloy", ALU, at(-0.55, y, TOP - 0.01))
    for y in (-2.4, -0.9, 0.6):
        m.box("coat", truck_cab.CHASSIS, -0.9, 0.9, y - 0.08, y + 0.08, 0.83, LOW + 0.14, 0.02, 1)


def heater(m):
    """The burner and pumps in their louvred house behind the tank, with the stack."""
    m.box("paint", WHITE_PAINT, -1.20, 1.20, BACK + 0.04, TANK_Y0 - 0.08, 0.86, 2.15, 0.07, 2)
    for s in (-1, 1):
        louvres(m, (s * 1.201, -3.50, 1.55), (s, 0, 0), 0.75, 0.70, 8, "coat", (0.20, 0.21, 0.22), deep=0.03)
        m.box("coat", truck_cab.CHASSIS, s * 1.20, s * 1.215, -4.32, -3.93, 0.98, 2.02, 0.01, 1)
        latch(m, (s * 1.216, -4.00, 1.50), (s, 0, 0))
    for x in (-0.6, 0.6):
        gauge(m, (x * 0.5, BACK + 0.039, 1.75), (0, -1, 0), 0.09)
        louvres(m, (x, BACK + 0.039, 1.25), (0, -1, 0), 0.60, 0.45, 6, "coat", (0.20, 0.21, 0.22), deep=0.03)
    m.pipe("steel", (0.30, 0.25, 0.20), [(0.85, -3.55, 2.10), (0.85, -3.55, 3.05, 0.1), (0.85, -3.85, 3.18)], 0.13, 14)
    m.add(turned([(0.15, 0.06), (0.17, 0.0), (0.15, -0.06)], 14), "coat", truck_cab.CHASSIS, at(0.85, -3.55, 2.20))


def boom(m):
    """The turntable at the tank's rear and the boom folded forward along its top."""
    m.add(turned([(0, 0.22), (0.48, 0.22, 0.04), (0.55, 0.05), (0.55, 0)], 24), "coat", truck_cab.CHASSIS, at(0, -1.95, TOP - 0.02))
    for s in (-1, 1):
        m.add(hull([(x, y, z) for x in (s * 0.24, s * 0.34) for y, z in ((-2.45, 2.80), (-1.50, 2.80), (-2.30, 3.45), (-1.90, 3.45))], 0.03, 1),
              "coat", ORANGE)
    m.bar("paint", WHITE_PAINT, (0, -2.30, 3.28), (0, 2.45, 3.12), 0.42, 0.40, 0.05, 2)
    m.bar("coat", ALU, (0, 1.6, 3.15), (0, 3.20, 3.09), 0.30, 0.28, 0.035, 2)
    m.bar("coat", ORANGE, (0.215, -1.6, 3.257), (0.215, 1.5, 3.15), 0.014, 0.14, 0.0)
    m.bar("coat", ORANGE, (-0.215, -1.6, 3.257), (-0.215, 1.5, 3.15), 0.014, 0.14, 0.0)
    m.pipe("coat", truck_cab.CHASSIS, [(0, -1.45, 2.66), (0, -0.55, 2.95)], 0.11, 12)
    m.pipe("chrome", (0.7, 0.72, 0.75), [(0, -0.60, 2.93), (0, 0.05, 3.10)], 0.065, 10)
    m.pipe("rubber", BLACK, [(-0.27, -2.3, 3.10), (-0.27, -0.4, 3.00, 0.3), (-0.27, 1.5, 2.93, 0.3), (-0.27, 3.1, 2.95)], 0.045, 8)
    m.box("coat", truck_cab.CHASSIS, -0.34, 0.34, 1.45, 1.70, TOP - 0.01, 2.93, 0.03, 1)


def cabin(m):
    """The operator's cabin: a floor, a low wall, posts, glass all round and a roof."""
    y0, y1, half = 3.05, 4.55, 0.72
    floor, sill, head = 2.66, 3.15, 3.90
    plan = rounded(rectangle(-half, y0, half, y1), 0.20)
    m.add(slab(plan, sill - floor, 0.05, 2), "paint", place=at(0, 0, floor))
    m.add(slab(plan.buffer(0.012), 0.10, 0.03, 1), "coat", ORANGE, at(0, 0, floor + 0.20))
    m.add(slab(plan.buffer(0.03), 0.18, 0.07, 2), "paint", place=at(0, 0, head))
    inner = half - 0.07
    corners = [(-inner, y0 + 0.07), (inner, y0 + 0.07), (inner, y1 - 0.07), (-inner, y1 - 0.07)]
    for k, (x, y) in enumerate(corners):
        m.pipe("coat", (0.08, 0.08, 0.09), [(x, y, sill - 0.02), (x, y, head + 0.02)], 0.045, 10)
        a, b = corners[k], corners[(k + 1) % 4]
        cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        wide, deep = abs(b[0] - a[0]) or 0.008, abs(b[1] - a[1]) or 0.008
        m.box("coat", (0, 0, 0), cx - wide / 2, cx + wide / 2, cy - deep / 2, cy + deep / 2, sill - 0.01, head + 0.01, 0.0, node="glass")
    m.box("vinyl", (0.08, 0.09, 0.11), -0.24, 0.24, 3.35, 3.80, 3.05, 3.30, 0.05, 1)
    m.box("vinyl", (0.08, 0.09, 0.11), -0.23, 0.23, 3.25, 3.37, 3.25, 3.78, 0.05, 1)
    m.box("plastic", (0.06, 0.063, 0.07), -0.45, 0.45, 4.15, 4.42, sill - 0.05, sill + 0.14, 0.04, 1)
    for x in (-0.45, 0.45):
        lamp(m, (x, y1 - 0.05, head + 0.09), (0, 1, 0), 0.22, 0.11)
    beacon(m, (0, 3.75, head + 0.17), 0.07, 0.12)
    # the spray gun below the cabin's front
    m.pipe("coat", truck_cab.CHASSIS, [(0.35, 4.40, 2.78), (0.35, 4.68, 2.76, 0.08), (0.35, 4.72, 2.90)], 0.04, 8)
    m.add(turned([(0, -0.08), (0.075, -0.08, 0.015), (0.075, 0.10), (0.05, 0.14), (0.05, 0.26), (0.07, 0.30), (0, 0.30)], 14), "coat", ORANGE,
          at(0.35, 4.72, 2.92, (-90, 0, 0)))
    m.box("coat", truck_cab.CHASSIS, -0.20, 0.20, 3.05, 3.40, 2.60, floor, 0.02, 1)


def under(m):
    for s, y0, y1 in ((1, -1.55, 0.10), (-1, -1.55, -0.15), (1, 0.30, 1.30), (-1, 0.10, 0.80)):
        m.box("paint", WHITE_PAINT, s * 0.55, s * 1.19, y0, y1, 0.44, 0.96, 0.035, 2)
        m.box("chrome", (0.6, 0.6, 0.6), s * 1.19, s * 1.215, (y0 + y1) / 2 - 0.06, (y0 + y1) / 2 + 0.06, 0.82, 0.85, 0.006, 1)
        reflector(m, (s * 1.195, y0 + 0.12, 0.56), (s, 0, 0), 0.10, 0.045, (1.0, 0.45, 0.02), "amber")
