"""Passenger stairs on a light truck: 8.0 m long, 2.16 m wide, the upper landing at 2.75 m over the cab."""
import math

import truck_cab
from fittings import *  # noqa: F403
from bench import Model

FRONT = 3.88
REARS = [-2.35]
BACK = -3.80
FOOT_Y, FOOT_Z = -3.85, 0.72
TOP_Y, TOP_Z = 0.85, 2.75
END_Y = 3.98
HALF = 1.04
STEPS = 14
BLUE = (0.04, 0.16, 0.48)
ALU = (0.58, 0.60, 0.62)
WHITE_PAINT = (1, 1, 1)


def build():
    m = Model("airstairs", 2048)
    truck_cab.cab(m, FRONT, "unit_fuel", BLUE, antenna=False)
    truck_cab.running_gear(m, FRONT, REARS, BACK)
    truck_cab.exhaust(m, FRONT)
    truck_cab.mudguard(m, REARS[0], REARS[0])
    truck_cab.tail_lamps(m, BACK)
    truck_cab.fuel_tank(m, -1, 0.9, 0.8)
    truck_cab.battery_box(m, 1, 0.9, 0.6)
    flight(m)
    landing(m)
    support(m)
    stabilisers(m)
    return m


def height(y):
    """The line through the noses of the steps."""
    return min(TOP_Z, FOOT_Z + (TOP_Z - FOOT_Z) * (y - FOOT_Y) / (TOP_Y - FOOT_Y))


def flight(m):
    run, rise = (TOP_Y - FOOT_Y) / STEPS, (TOP_Z - FOOT_Z) / STEPS
    for k in range(STEPS):
        y, z = FOOT_Y + run * k, FOOT_Z + rise * (k + 1)
        m.box("tread", ALU, -HALF + 0.06, HALF - 0.06, y, y + run + 0.01, z - 0.045, z, 0.008, 1)
        m.box("coat", (0.85, 0.6, 0.03), -HALF + 0.07, HALF - 0.07, y - 0.012, y + 0.05, z - 0.03, z + 0.010, 0.004, 1)
        m.box("alloy", ALU, -HALF + 0.07, HALF - 0.07, y + 0.015, y + 0.035, z - rise, z - 0.04, 0.003, 1, density=0.4)
    for s in (-1, 1):
        panel = polygon((FOOT_Y, FOOT_Z - 0.20), (TOP_Y, TOP_Z - 0.38), (TOP_Y, TOP_Z + 0.52), (FOOT_Y, FOOT_Z + 0.62))
        x0, x1 = s * (HALF - 0.05), s * HALF
        m.add(slab(panel, 0.05, 0.015, 1), "paint", place=side(None, x0, x1))
        stripe = polygon((FOOT_Y + 0.05, FOOT_Z + 0.14), (TOP_Y, TOP_Z - 0.02), (TOP_Y, TOP_Z + 0.20), (FOOT_Y + 0.05, FOOT_Z + 0.36))
        m.add(slab(stripe, 0.012, 0.0), "coat", BLUE, side(None, s * HALF, s * (HALF + 0.012)), density=0.5)
        x = s * (HALF - 0.025)
        m.pipe("chrome", (0.75, 0.77, 0.8), [(x, FOOT_Y - 0.02, FOOT_Z + 0.55), (x, FOOT_Y - 0.02, FOOT_Z + 1.12, 0.12),
                                              (x, TOP_Y, TOP_Z + 1.10, 0.15), (x, END_Y - 0.55, TOP_Z + 1.10, 0.1), (x, END_Y - 0.55, TOP_Z)], 0.032, 8)
        for k in range(1, 6):
            y = FOOT_Y + (TOP_Y - FOOT_Y) * k / 5
            m.pipe("zinc", ZINC, [(x, y, height(y) + 0.45), (x, y, height(y) + 1.11)], 0.022, 6)
        for k in range(1, 5):
            y = FOOT_Y + (TOP_Y - FOOT_Y) * (k - 0.5) / 4
            truck_cab.marker(m, (s * (HALF + 0.006), y, height(y) + 0.43), (s, 0, 0), (0.95, 0.95, 0.85), "lamp")
    m.box("rubber", BLACK, -HALF, HALF, FOOT_Y - 0.09, FOOT_Y + 0.02, FOOT_Z - 0.16, FOOT_Z - 0.04, 0.03, 1)


def landing(m):
    m.box("tread", ALU, -HALF + 0.05, HALF - 0.05, TOP_Y - 0.01, END_Y, TOP_Z - 0.05, TOP_Z, 0.008, 1)
    for s in (-1, 1):
        m.box("paint", WHITE_PAINT, s * (HALF - 0.05), s * HALF, TOP_Y, END_Y, TOP_Z - 0.20, TOP_Z + 0.16, 0.02, 1)
        m.box("coat", BLUE, s * HALF, s * (HALF + 0.012), TOP_Y, END_Y, TOP_Z - 0.04, TOP_Z + 0.08, 0.0, density=0.5)
        x = s * (HALF - 0.025)
        for y in (TOP_Y, 1.90, 2.75):
            m.pipe("zinc", ZINC, [(x, y, TOP_Z + 0.1), (x, y, TOP_Z + 1.10)], 0.024, 6)
        m.pipe("zinc", ZINC, [(x, TOP_Y, TOP_Z + 0.62), (x, END_Y - 0.55, TOP_Z + 0.62)], 0.020, 6)
        # the folding rail that reaches to the aircraft's door
        m.pipe("chrome", (0.75, 0.77, 0.8), [(x, END_Y - 0.55, TOP_Z + 0.95), (x, END_Y - 0.10, TOP_Z + 0.95, 0.08), (x, END_Y - 0.10, TOP_Z)],
               0.028, 8)
        lamp(m, (s * 0.80, END_Y - 0.02, TOP_Z - 0.13), (0, 1, 0), 0.16, 0.09)
    for y in (TOP_Y + 0.2, 1.9, 3.0, END_Y - 0.15):
        m.box("coat", truck_cab.CHASSIS, -HALF + 0.05, HALF - 0.05, y - 0.04, y + 0.04, TOP_Z - 0.13, TOP_Z - 0.05, 0.008, 1)
    m.box("rubber", BLACK, -HALF, HALF, END_Y - 0.02, END_Y + 0.11, TOP_Z - 0.10, TOP_Z + 0.04, 0.05, 2)


def support(m):
    """Posts behind the cab, braces and the two rams that lift the flight."""
    for s in (-1, 1):
        x = s * 0.68
        m.bar("paint", WHITE_PAINT, (x, 0.95, 0.85), (x, 0.95, TOP_Z - 0.14), 0.12, 0.16, 0.02, up=(0, 1, 0))
        m.bar("paint", WHITE_PAINT, (x, 0.95, 0.95), (x, -1.55, height(-1.55) - 0.30), 0.09, 0.11, 0.015)
        m.pipe("coat", truck_cab.CHASSIS, [(x * 0.7, -0.55, 0.90), (x * 0.7, 0.12, 1.55)], 0.085, 12)
        m.pipe("chrome", (0.75, 0.77, 0.8), [(x * 0.7, 0.10, 1.53), (x * 0.7, 0.58, 2.22)], 0.05, 10)
        m.pipe("rubber", BLACK, [(x * 0.7, -0.6, 0.95), (x * 0.5, -0.9, 0.75, 0.15), (x * 0.4, -0.2, 0.80)], 0.018, 6)
    m.box("coat", truck_cab.CHASSIS, -0.75, 0.75, -3.0, 1.05, 0.84, 0.92, 0.02, 1)


def stabilisers(m):
    for y in (1.45, -3.20):
        for s in (-1, 1):
            m.box("coat", truck_cab.CHASSIS, s * 0.45, s * 1.05, y - 0.07, y + 0.07, 0.56, 0.72, 0.015, 1)
            m.pipe("coat", (0.9, 0.62, 0.03), [(s * 1.0, y, 0.80), (s * 1.0, y, 0.34)], 0.06, 10)
            m.pipe("chrome", (0.7, 0.72, 0.75), [(s * 1.0, y, 0.36), (s * 1.0, y, 0.12)], 0.035, 8)
            m.add(turned([(0, 0.05), (0.09, 0.05, 0.015), (0.14, 0.015), (0.14, 0)], 14), "steel", STEEL, at(s * 1.0, y, 0.07))
