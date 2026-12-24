"""Refueller for narrow-body aircraft: 5,000 US gallons on the shared cab and frame. 9.6 m long, 2.5 m wide, 3.2 m high.

Behind the cab stands the pump module, open to both sides, with a hose reel, meters and valves on each; the tank follows.
"""
import math

import truck_cab
from fittings import *  # noqa: F403
from bench import Model, loft

FRONT = 4.68                  # the cab's front panel
REARS = [-2.55, -3.62]
BACK = -4.64                  # the back face of the frame
TANK_Y0, TANK_Y1 = -4.42, 1.58
TANK_W, TANK_LOW, TANK_TOP, TANK_R = 2.38, 1.07, 2.72, 0.50
MID = (TANK_LOW + TANK_TOP) / 2
PUMP_Y0, PUMP_Y1 = 1.66, 2.86
BAND = (0.55, 0.05, 0.035)
FRAME = truck_cab.CHASSIS
CABINET = (0.62, 0.64, 0.66)


def build():
    m = Model("fuel_truck", 2048)
    truck_cab.cab(m, FRONT, "unit_fuel", BAND)
    truck_cab.running_gear(m, FRONT, REARS, BACK + 0.03)
    truck_cab.exhaust(m, FRONT)
    truck_cab.mudguard(m, REARS[1], REARS[0])
    truck_cab.tail_lamps(m, BACK)
    tank(m)
    markings(m)
    top(m)
    ladder(m)
    pump_module(m)
    under_tank(m)
    return m


def section(y, grow=0.0, count=6):
    """The tank's cross-section at one y: a rectangle with round corners, grown or shrunk all round."""
    out = []
    r = max(0.05, TANK_R + grow)
    hx, hz = TANK_W / 2 + grow - r, (TANK_TOP - TANK_LOW) / 2 + grow - r
    for k, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        for i in range(count + 1):
            a = math.pi / 2 * (k + i / count)
            out.append((sx * hx + math.cos(a) * r, y, MID + sz * hz + math.sin(a) * r))
    return out


def tank(m):
    # dished ends
    ends = [(0.0, -0.20), (0.035, -0.075), (0.085, -0.022), (0.14, 0.0)]
    rings = [section(TANK_Y0 + d, g) for d, g in ends] + [section(TANK_Y1 - d, g) for d, g in reversed(ends)]
    m.add(loft(rings), "paint")
    # stiffening rings, and the seams of the end caps
    for y in (-3.86, -2.56, -1.27, 0.03, 1.18):
        band = [section(y - 0.055, -0.004), section(y - 0.035, 0.022), section(y + 0.035, 0.022), section(y + 0.055, -0.004)]
        m.add(loft(band, caps=False), "paint", density=0.7)
    for y in (TANK_Y0 + 0.17, TANK_Y1 - 0.17):
        m.add(pipe(section(y, 0.001), 0.009, 6, closed=True), "paint", density=0.3)
    # saddles that carry it on the frame
    for y in (-3.55, -2.0, -0.55, 0.95):
        saddle = polygon((-0.62, 0.84), (0.62, 0.84), (0.95, TANK_LOW + 0.14), (0.80, TANK_LOW + 0.14), (0.55, TANK_LOW - 0.01),
                         (-0.55, TANK_LOW - 0.01), (-0.80, TANK_LOW + 0.14), (-0.95, TANK_LOW + 0.14))
        m.add(slab(saddle, 0.09, 0.006, 1), "coat", FRAME, facing((0, y + 0.045, 0), (0, -1, 0)), density=0.5)
    # the outlet pipe below, from the sump to the pump
    m.pipe("alloy", (0.45, 0.46, 0.48), [(0.18, -2.9, TANK_LOW), (0.18, -2.9, 0.92, 0.08), (0.18, 1.6, 0.92, 0.1), (0.18, 2.0, 1.06)], 0.065, 12)


def markings(m):
    half = TANK_W / 2
    for s in (-1, 1):
        m.box("coat", BAND, s * (half - 0.004), s * (half + 0.003), TANK_Y0 + 0.20, TANK_Y1 - 0.20, 1.595, 1.665, 0.002, 1, density=0.4)
        # words stay clear of the rings
        m.label("jet_a", (s * (half + 0.004), 0.61, 1.95), (s, 0, 0), 0.90)
        m.label("fuel_name", (s * (half + 0.004), -0.62, 2.00), (s, 0, 0), 1.10)
        m.label("flammable", (s * (half + 0.004), -0.62, 1.76), (s, 0, 0), 1.00)
        m.label("placard_1863", (s * (half + 0.004), -3.20, 1.94), (s, 0, 0), 0.40)
        m.label("no_smoking", (s * (half + 0.004), -1.69, 2.00), (s, 0, 0), 0.30)
        m.label("no_smoking_text", (s * (half + 0.004), -1.91, 1.76), (s, 0, 0), 0.80)
        m.label("unit_fuel", (s * (half + 0.004), -4.08, 1.95), (s, 0, 0), 0.34)
    y = TANK_Y0 - 0.002
    m.label("jet_a", (0.30, y, 2.16), (0, -1, 0), 0.80)
    m.label("placard_1863", (0.30, y, 1.69), (0, -1, 0), 0.40)
    m.label("no_smoking", (-0.25, y, 1.69), (0, -1, 0), 0.28)
    m.label("unit_fuel", (0.82, y, 1.69), (0, -1, 0), 0.30)
    m.label("placard_1863", (0.0, TANK_Y1 + 0.002, 2.46), (0, 1, 0), 0.36)


def top(m):
    z = TANK_TOP
    m.box("tread", (0.55, 0.56, 0.58), -0.34, 0.34, -4.10, 1.30, z - 0.004, z + 0.022, 0.004, 1)
    for s in (-1, 1):
        m.box("alloy", (0.55, 0.56, 0.58), s * 0.34, s * 0.37, -4.10, 1.30, z - 0.004, z + 0.052, 0.006, 1)
    # three manholes: a collar, the hinged lid and its bolts
    for y in (-3.20, -1.92, -0.62):
        m.add(turned([(0, 0.085), (0.19, 0.085), (0.215, 0.06), (0.215, 0.045), (0.27, 0.045, 0.006), (0.27, 0.0)], 16), "alloy", (0.50, 0.51, 0.53),
              at(0, y, z + 0.012), density=0.6)
        nuts = [(math.cos(t) * 0.245, y + math.sin(t) * 0.245, z + 0.057) for t in [k * math.tau / 10 for k in range(6)]]
        bolt(m, None, (0, 0, 1), 0.012, copies=nuts)
        m.box("coat", FRAME, -0.06, 0.06, y - 0.215, y - 0.185, z + 0.09, z + 0.115, 0.006, 1)
        m.box("chrome", (0.6, 0.6, 0.6), -0.04, 0.04, y + 0.09, y + 0.11, z + 0.096, z + 0.115, 0.004, 1)
    # vents between them
    for y in (-2.55, 0.05):
        m.add(turned([(0, 0.10), (0.05, 0.10, 0.02), (0.07, 0.06), (0.035, 0.055), (0.035, 0.0)], 8), "alloy", (0.5, 0.5, 0.52), at(0.10, y, z + 0.02))
    # the folding rails, raised: posts on hinges, a top and a middle bar
    for s in (-1, 1):
        x = s * 0.62
        ys = [-4.00, -2.90, -1.80, -0.70, 0.40, 1.22]
        for y in ys:
            m.add(block(0.09, 0.07, 0.035, 0.008, 1), "coat", FRAME, at(x, y, z - 0.005))
            m.add(turned([(0, 0.045), (0.016, 0.045), (0.016, -0.045), (0, -0.045)][::-1], 8), "zinc", ZINC, at(x, y, z + 0.025, (90, 0, 0)), density=0.4)
            m.pipe("zinc", ZINC, [(x, y, z + 0.02), (x, y, 3.175)], 0.017, 6)
        m.pipe("zinc", ZINC, [(x, ys[0], 3.00), (x, ys[0], 3.178, 0.09), (x, ys[-1], 3.178, 0.09), (x, ys[-1], 3.00)], 0.020, 6, step=30.0)
        m.pipe("zinc", ZINC, [(x, ys[0], 2.95), (x, ys[-1], 2.95)], 0.013, 6)


def ladder(m):
    y = TANK_Y0 - 0.10
    x0, x1 = -0.93, -0.51
    for x in (x0, x1):
        m.pipe("zinc", ZINC, [(x, y, 0.62), (x, y, 2.78), (x, y + 0.16, 3.08, 0.12), (x, y + 0.42, 3.02, 0.1), (x, y + 0.42, TANK_TOP - 0.03)], 0.021, 8)
        for z in (1.25, 2.30):
            m.pipe("zinc", ZINC, [(x, y, z), (x, TANK_Y0 + 0.06, z)], 0.015, 6)
    for k in range(8):
        m.box("tread", (0.6, 0.6, 0.62), x0, x1, y - 0.028, y + 0.028, 0.70 + 0.28 * k, 0.724 + 0.28 * k, 0.006, 1)


def pump_module(m):
    low, high = 0.90, 2.26
    y0, y1 = PUMP_Y0, PUMP_Y1
    m.box("tread", (0.5, 0.51, 0.53), -1.23, 1.23, y0, y1, low - 0.02, low + 0.025, 0.006, 1)
    for y in (y0 + 0.15, y1 - 0.15):
        m.box("coat", FRAME, -1.15, 1.15, y - 0.05, y + 0.05, 0.84, low - 0.02, 0.008, 1)
    # roof, the two end walls and four posts
    roof = rounded(rectangle(-1.24, y0 - 0.02, 1.24, y1 + 0.02), 0.07)
    m.add(slab(roof, 0.07, 0.022, 3), "paint", place=at(0, 0, high))
    for y in (y0, y1 - 0.035):
        m.box("paint", (1, 1, 1), -1.21, 1.21, y, y + 0.035, low, high, 0.012, 1)
    for s in (-1, 1):
        for y in (y0 + 0.05, y1 - 0.05):
            m.box("paint", (1, 1, 1), s * 1.17, s * 1.23, y - 0.05, y + 0.05, low, high, 0.016, 2)
        m.box("paint", (1, 1, 1), s * 1.17, s * 1.23, y0, y1, high - 0.10, high + 0.005, 0.014, 1)
        m.box("coat", BAND, s * 1.231, s * 1.234, y0 + 0.03, y1 - 0.03, high - 0.075, high - 0.025, 0.001, 1, density=0.4)
        # the rolled-up shutter under the roof
        m.pipe("alloy", (0.55, 0.56, 0.58), [(s * 1.11, y0 + 0.09, high - 0.16), (s * 1.11, y1 - 0.09, high - 0.16)], 0.065, 14)
        reel(m, s)
        panel(m, s)
        nozzle(m, s)
        truck_cab.lens(m, (s * 1.232, y1 - 0.05, 2.12), (s, 0, 0), 0.06, 0.10, "amber", (1.0, 0.45, 0.02), 0.022)
    # the dark core between the two sides, with the pump and its pipes
    m.box("alloy", (0.72, 0.73, 0.75), -0.34, 0.34, y0 + 0.035, y1 - 0.035, low + 0.025, high - 0.02, 0.01, 1)


def reel(m, s):
    """A drum with its axle along the truck, wound full of black hose."""
    x, y, z = s * 0.82, (PUMP_Y0 + PUMP_Y1) / 2, 1.33
    turn = at(x, y, z, (-90, 0, 0))
    flange = turned([(0, 0.012), (0.33, 0.012), (0.355, 0.022, 0.008), (0.37, 0.0, 0.008), (0.355, -0.022, 0.008), (0.33, -0.012), (0, -0.012)], 20)
    for d in (-0.44, 0.44):
        m.add(flange, "coat", (0.82, 0.08, 0.05), turn @ at(0, 0, d), density=0.6)
        m.add(turned([(0, 0.035), (0.06, 0.035, 0.01), (0.075, 0.0)], 14), "zinc", ZINC, at(x, y + d, z, (-90 if d > 0 else 90, 0, 0)) @ at(0, 0, 0.012))
        for a in range(6):
            t = a * math.tau / 6
            bolt(m, (x + math.cos(t) * 0.22, y + d + math.copysign(0.013, d), z + math.sin(t) * 0.22), (0, math.copysign(1, d), 0), 0.014)
    # two layers of hose: the ridges of the windings catch the light
    profile = [(0.20, -0.425)]
    for k in range(9):
        c = -0.378 + 0.0945 * k
        profile += [(0.262, c - 0.046), (0.300, c - 0.024), (0.300, c + 0.024), (0.262, c + 0.046)]
    profile.append((0.20, 0.425))
    m.add(turned(profile, 16), "rubber", (0.075, 0.075, 0.08), turn, density=0.6)
    for d in (-0.48, 0.48):
        m.box("coat", FRAME, x - 0.05, x + 0.05, y + d - 0.02, y + d + 0.02, 0.92, z + 0.02, 0.008, 1)
    # the rewind motor on the front bearing
    m.add(turned([(0, 0.07), (0.055, 0.07, 0.015), (0.07, 0.04), (0.07, -0.04), (0, -0.04)], 14), "coat", FRAME, at(x, y + 0.52, z, (-90, 0, 0)))


def nozzle(m, s):
    """The pressure nozzle hung in its cradle at the module's rear post, and the hose that runs to it from the reel."""
    x, y, z = s * 1.245, PUMP_Y0 + 0.22, 1.74
    with m.frame(at(x, y, z)):
        m.add(turned([(0, 0.11), (0.045, 0.11, 0.01), (0.055, 0.075), (0.085, 0.06), (0.085, -0.035), (0.06, -0.06), (0.052, -0.13, 0.008), (0, -0.13)], 14),
              "alloy", (0.75, 0.76, 0.78), at(0, 0, 0))
        m.add(turned([(0.089, 0.018), (0.096, 0.006, 0.006), (0.096, -0.022), (0.089, -0.030)], 14), "coat", BAND, at(0, 0, 0))
        for d in (-1, 1):
            m.pipe("coat", BLACK, [(0, d * 0.07, 0.03), (0, d * 0.16, 0.03, 0.04), (0, d * 0.16, -0.08, 0.04), (0, d * 0.06, -0.08)], 0.013, 6, step=45.0)
        m.box("coat", FRAME, -s * 0.05, s * 0.03, -0.085, 0.085, -0.17, -0.135, 0.008, 1)
    mid = (PUMP_Y0 + PUMP_Y1) / 2
    m.pipe("rubber", BLACK, [(s * 1.12, mid + 0.20, 1.34), (s * 1.19, mid + 0.14, 1.02, 0.14), (s * 1.19, y + 0.20, 0.98, 0.16),
                             (x, y, 1.30, 0.2), (x, y, z - 0.12)], 0.033, 8, density=0.7, step=22.5)
    m.pipe("zinc", ZINC, [(x, y, z - 0.19), (x, y, z - 0.12)], 0.041, 10)


def panel(m, s):
    """Meter, gauges, valve wheels and the red shutoff above the reel."""
    x = s * 1.04
    m.box("coat", CABINET, s * 0.34, x, PUMP_Y0 + 0.40, PUMP_Y1 - 0.06, 1.72, 2.07, 0.012, 1)
    face = x + s * 0.001
    way = (s, 0, 0)
    # meter register in its box with a window
    m.box("plastic", BLACK, x, x + s * 0.075, 2.45, 2.76, 1.82, 2.04, 0.022, 2)
    m.box("screen", (0.62, 0.66, 0.55), x + s * 0.074, x + s * 0.078, 2.49, 2.72, 1.92, 2.00, 0.002, 1)
    for y in (2.36, 2.24):
        gauge(m, (face, y, 1.945), way, 0.055)
    for y, color in ((2.36, (0.85, 0.6, 0.03)), (2.24, BAND)):
        handwheel(m, (face, y, 1.805), s, color)
    # emergency stop: a yellow plate and the red button
    m.box("coat", (0.9, 0.65, 0.03), x, x + s * 0.02, 2.06, 2.18, 1.87, 2.03, 0.006, 1)
    m.add(turned([(0, 0.075), (0.030, 0.072, 0.012), (0.046, 0.052, 0.012), (0.042, 0.040), (0.018, 0.036), (0.018, 0.0)], 18), "coat", (0.75, 0.02, 0.01),
          facing((x + s * 0.02, 2.12, 1.95), way))
    m.label("stop_fuel", (x + s * 0.0015, 2.54, 1.768), way, 0.19)
    # piping below the panel down to the core
    m.pipe("alloy", (0.5, 0.51, 0.53), [(s * 0.95, PUMP_Y1 - 0.12, 1.72), (s * 0.95, PUMP_Y1 - 0.12, 1.02, 0.08), (s * 0.34, PUMP_Y1 - 0.12, 1.02)], 0.035, 10)


def handwheel(m, where, s, color):
    x, y, z = where
    ring = [(x + s * 0.06, y + math.cos(t) * 0.05, z + math.sin(t) * 0.05) for t in [k * math.tau / 10 for k in range(10)]]
    m.add(pipe(ring, 0.009, 5, closed=True), "coat", color, density=0.5)
    for t in (90, 210, 330):
        a = math.radians(t)
        m.pipe("coat", color, [(x + s * 0.06, y, z), (x + s * 0.06, y + math.cos(a) * 0.05, z + math.sin(a) * 0.05)], 0.006, 6)
    m.pipe("zinc", ZINC, [(x, y, z), (x + s * 0.07, y, z)], 0.012, 8)


def locker(m, s, y0, y1, doors):
    """A stowage box slung beside the frame, with its doors and latches."""
    m.box("paint", (1, 1, 1), s * 0.55, s * 1.19, y0, y1, 0.46, 0.99, 0.03, 2)
    wide = (y1 - y0 - 0.04) / doors
    for k in range(doors):
        a, b = y0 + 0.025 + wide * k, y0 + 0.015 + wide * (k + 1)
        m.box("paint", (1, 1, 1), s * 1.185, s * 1.203, a, b, 0.49, 0.96, 0.008, 1)
        m.box("chrome", (0.6, 0.6, 0.6), s * 1.203, s * 1.222, (a + b) / 2 - 0.035, (a + b) / 2 + 0.035, 0.873, 0.887, 0.004, 1)
        for yy in (a + 0.09, b - 0.09):
            hinge(m, (s * 1.204, yy, 0.505), (s, 0, 0), (0, 1, 0), 0.07)
    reflector(m, (s * 1.205, y0 + 0.12, 0.60), (s, 0, 0), 0.10, 0.045, (1.0, 0.45, 0.02), "amber")


def under_tank(m):
    truck_cab.fuel_tank(m, -1, 1.05, 0.95)
    truck_cab.battery_box(m, -1, 0.15, 0.55)
    locker(m, -1, -1.80, -0.30, 2)
    locker(m, 1, 0.20, 1.55, 2)
    locker(m, 1, -1.80, -0.95, 1)
    # the deck hose in its trough, and the bonding reel with its yellow cable and clamp
    m.box("alloy", (0.5, 0.51, 0.53), 0.60, 1.16, -0.88, 0.12, 0.50, 0.535, 0.006, 1)
    for k, (rx, z) in enumerate(((0.26, 0.565), (0.20, 0.62), (0.14, 0.565))):
        loop = [(0.88 + math.cos(t) * rx, -0.38 + math.sin(t) * (rx + 0.20), z + 0.004 * k) for t in [i * math.tau / 24 for i in range(16)]]
        m.add(pipe(loop, 0.031, 6, closed=True), "rubber", BLACK, density=0.4)
    for s in (-1, 1):
        x, y, z = s * 0.92, -2.02, 0.90
        m.add(turned([(0, 0.075), (0.13, 0.075), (0.13, 0.055), (0.055, 0.05), (0.055, -0.05), (0.13, -0.055), (0.13, -0.075), (0, -0.075)], 14),
              "coat", (0.9, 0.62, 0.03), at(x, y, z, (0, 90, 0)))
        m.box("coat", FRAME, s * 0.45, s * 0.84, y - 0.04, y + 0.04, z - 0.03, z + 0.03, 0.006, 1)
        m.pipe("plastic", (0.75, 0.55, 0.03), [(s * 0.96, y, z - 0.09), (s * 1.03, y - 0.02, 0.62, 0.06), (s * 1.10, y + 0.03, 0.78)], 0.007, 6)
        m.box("zinc", ZINC, s * 1.085, s * 1.115, y - 0.01, y + 0.07, 0.76, 0.80, 0.006, 1)
        truck_cab.small_extinguisher(m, (s * 1.02, -4.22, 0.68), 0.55, 0.085)
        m.box("coat", FRAME, s * 0.44, s * 1.11, -4.34, -4.10, 0.655, 0.68, 0.006, 1)
        m.label("fire", (s * 1.108, -4.22, 0.98), (s, 0, 0), 0.14)
