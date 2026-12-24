"""Lavatory service truck: 6.0 m long, 2.16 m wide, a steel tank in two chambers and a work platform at the rear."""
import math

import truck_cab
from fittings import *  # noqa: F403
from bench import Model, loft

FRONT = 2.88
REARS = [-1.55]
BACK = -2.66
TANK_Y0, TANK_Y1 = -1.95, 0.92
TANK_W, LOW, TOP, TR = 2.04, 1.02, 2.20, 0.46
BLUE = (0.03, 0.22, 0.62)
STAINLESS = (0.66, 0.68, 0.70)
ALU = (0.58, 0.60, 0.62)
DECK = 1.20


def build():
    m = Model("lavatory", 2048)
    truck_cab.cab(m, FRONT, "unit_fuel", BLUE)
    truck_cab.running_gear(m, FRONT, REARS, BACK + 0.03)
    truck_cab.exhaust(m, FRONT)
    truck_cab.mudguard(m, REARS[0], REARS[0])
    truck_cab.tail_lamps(m, BACK)
    truck_cab.fuel_tank(m, -1, 0.40, 0.70)
    tank(m)
    platform(m)
    hose(m)
    lockers(m)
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
    ends = [(0.0, -0.16), (0.035, -0.06), (0.09, -0.012), (0.14, 0.0)]
    rings = [section(TANK_Y0 + d, g) for d, g in ends] + [section(TANK_Y1 - d, g) for d, g in reversed(ends)]
    m.add(loft(rings), "paint")
    # the wall between the fresh and the waste chamber, and the rings at the ends
    for y, wide in ((-0.95, 0.10), (TANK_Y0 + 0.28, 0.05), (TANK_Y1 - 0.28, 0.05)):
        band = [section(y - wide, -0.004), section(y - wide * 0.6, 0.028), section(y + wide * 0.6, 0.028), section(y + wide, -0.004)]
        m.add(loft(band, caps=False), "alloy", STAINLESS, density=0.6)
    for y in (-1.55, -0.55, 0.55):
        m.box("coat", truck_cab.CHASSIS, -0.82, 0.82, y - 0.07, y + 0.07, 0.83, LOW + 0.16, 0.02, 1)
    for y in (-1.12, 0.30):
        m.add(turned([(0, 0.09), (0.18, 0.09), (0.21, 0.05), (0.26, 0.04, 0.01), (0.26, 0)], 16), "alloy", STAINLESS, at(0, y, TOP - 0.01))
    for s in (-1, 1):
        x = s * TANK_W / 2
        m.box("coat", BLUE, x - s * 0.004, x + s * 0.010, TANK_Y0 + 0.36, TANK_Y1 - 0.36, 1.40, 1.50, 0.0, density=0.5)
        m.label("lavatory_name", (x + s * 0.014, -0.16, 1.68), (s, 0, 0), 1.35)
        # the gauge: a glass tube with blue fluid in a steel frame
        m.box("zinc", ZINC, x, x + s * 0.035, -1.50, -1.36, 1.34, 2.00, 0.012, 1)
        m.box("coat", (0.02, 0.35, 0.95), x + s * 0.034, x + s * 0.046, -1.46, -1.40, 1.39, 1.78, 0.004, 1)
        m.box("screen", (0.75, 0.78, 0.80), x + s * 0.034, x + s * 0.044, -1.46, -1.40, 1.78, 1.95, 0.004, 1)


def platform(m):
    y0, y1 = -2.72, -2.02
    m.box("tread", ALU, -1.06, 1.06, y0, y1, DECK - 0.05, DECK, 0.01, 1)
    m.box("coat", (0.85, 0.6, 0.03), -1.06, 1.06, y0 - 0.014, y0 + 0.04, DECK - 0.07, DECK + 0.008, 0.005, 1)
    for s in (-1, 1):
        m.box("coat", truck_cab.CHASSIS, s * 0.55, s * 0.65, y0 + 0.05, y1, 0.80, DECK - 0.05, 0.012, 1)
        x = s * 1.03
        for y in (y0 + 0.04, y1):
            m.pipe("zinc", ZINC, [(x, y, DECK), (x, y, DECK + 1.08)], 0.024, 6)
        m.pipe("zinc", ZINC, [(x, y0 + 0.04, DECK + 1.08), (x, y1, DECK + 1.08)], 0.028, 8)
        m.pipe("zinc", ZINC, [(x, y0 + 0.04, DECK + 0.55), (x, y1, DECK + 0.55)], 0.020, 6)
        m.pipe("chrome", (0.75, 0.77, 0.8), [(s * 0.50, y0 - 0.20, 0.42), (s * 0.50, y0 - 0.02, DECK + 0.95, 0.15), (s * 0.50, y0 + 0.25, DECK + 0.95)],
               0.024, 8)
        lamp(m, (s * 0.90, y1 - 0.02, 2.02), (0, -1, 0), 0.14, 0.09)
    for z, y in ((0.40, y0 - 0.19), (0.66, y0 - 0.13), (0.92, y0 - 0.07)):
        m.box("tread", ALU, -0.50, 0.50, y - 0.09, y + 0.07, z - 0.035, z, 0.008, 1)


def hose(m):
    """The big waste hose coiled in its basket on the right, with the coupling at its end."""
    x = 1.14
    for k, r in enumerate((0.34, 0.27)):
        ring = [(x + 0.035 * k, -0.45 + math.cos(t) * r, 0.70 + math.sin(t) * r * 0.55) for t in [i * math.tau / 20 for i in range(20)]]
        m.add(pipe(ring, 0.062, 8, closed=True), "rubber", (0.07, 0.07, 0.08), density=0.5)
    m.box("coat", truck_cab.CHASSIS, 0.55, 1.17, -0.55, -0.35, 0.88, 0.94, 0.012, 1)
    m.pipe("rubber", (0.07, 0.07, 0.08), [(1.12, -0.75, 0.80), (1.10, -1.95, 1.05, 0.3), (0.85, -2.10, 1.75, 0.2), (0.55, -2.10, 1.80)], 0.062, 10)
    m.add(turned([(0, 0.20), (0.075, 0.20), (0.075, 0.12, 0.01), (0.12, 0.10), (0.12, 0.02, 0.015), (0.08, 0.0), (0, 0)], 16), "alloy", (0.72, 0.73, 0.75),
          facing((0.55, -2.10, 1.80), (-1, 0, -0.3)))
    m.add(turned([(0.123, 0.06), (0.13, 0.045), (0.123, 0.03)], 16), "coat", BLUE, facing((0.55, -2.10, 1.80), (-1, 0, -0.3)))
    # the blue fill hose on its small reel
    for d in (-0.14, 0.14):
        m.add(turned([(0, 0.012), (0.26, 0.012), (0.26, -0.012), (0, -0.012)], 18), "alloy", STAINLESS, at(-0.55, -2.04 - 0.0, 1.66 + d * 0, (90, 0, 0)) @ at(0, 0, d * 0.6))
    m.add(turned([(0.10, 0.085), (0.20, 0.075, 0.03), (0.20, -0.075, 0.03), (0.10, -0.085)], 18), "rubber", BLUE, at(-0.55, -2.04, 1.66, (90, 0, 0)))


def lockers(m):
    for s, y0, y1 in ((1, 0.05, 0.95), (-1, -1.05, -0.10)):
        m.box("paint", (1, 1, 1), s * 0.55, s * 1.06, y0, y1, 0.45, 0.93, 0.035, 2)
        m.box("chrome", (0.6, 0.6, 0.6), s * 1.06, s * 1.085, (y0 + y1) / 2 - 0.05, (y0 + y1) / 2 + 0.05, 0.80, 0.83, 0.006, 1)
