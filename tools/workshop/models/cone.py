"""Traffic cone as set around a parked aircraft: 0.71 m, orange with two white reflecting collars on a black rubber foot."""
from fittings import *  # noqa: F403
from bench import Model

ORANGE = (0.98, 0.34, 0.02)
COLLAR = (0.90, 0.91, 0.90)
LOW, HIGH = 0.045, 0.71
WIDE, NARROW = 0.135, 0.030


def build():
    m = Model("cone", 512)
    foot(m)
    body(m)
    return m


def radius(z):
    return WIDE + (NARROW - WIDE) * (z - LOW) / (HIGH - LOW)


def foot(m):
    plate = rounded(polygon((-0.185, -0.12), (-0.12, -0.185), (0.12, -0.185), (0.185, -0.12), (0.185, 0.12), (0.12, 0.185), (-0.12, 0.185), (-0.185, 0.12)), 0.035)
    m.add(slab(plate, 0.034, 0.010, 2), "rubber", BLACK)
    # little pads keep it off the water, and a collar holds the cone
    for x in (-0.11, 0.11):
        for y in (-0.11, 0.11):
            m.add(turned([(0, 0.040), (0.022, 0.040, 0.004), (0.026, 0.032)], 10), "rubber", BLACK, at(x, y, 0), density=0.5)
    m.add(turned([(WIDE + 0.022, 0.030), (WIDE + 0.016, 0.050, 0.006), (WIDE - 0.004, 0.052)], 24), "rubber", BLACK)


def body(m):
    bands = [(LOW, 0.34, ORANGE, 0.0), (0.34, 0.455, COLLAR, 0.0016), (0.455, 0.525, ORANGE, 0.0), (0.525, 0.595, COLLAR, 0.0016), (0.595, HIGH - 0.012, ORANGE, 0.0)]
    for z0, z1, color, proud in bands:
        line = [(radius(z0), z0), (radius(z0) + proud, z0 + 0.001), (radius(z1) + proud, z1 - 0.001), (radius(z1), z1)] if proud else [(radius(z0), z0), (radius(z1), z1)]
        m.add(turned(line, 24), "vinyl", color)
    # the rolled rim around the open top, and the dark inside
    top = HIGH - 0.012
    m.add(turned([(radius(top), top), (NARROW + 0.006, HIGH - 0.006, 0.004), (NARROW + 0.002, HIGH), (NARROW - 0.008, HIGH - 0.002, 0.003), (NARROW - 0.010, HIGH - 0.03)], 24),
          "vinyl", ORANGE)
    m.add(turned([(0, HIGH - 0.03), (NARROW - 0.009, HIGH - 0.03)][::-1], 16), "dark", SOOT)
