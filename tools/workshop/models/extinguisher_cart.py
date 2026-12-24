"""Wheeled fire extinguisher as it stands at US gates: a red cylinder on two wheels, 1.4 m high, with its hose on a hook."""
from fittings import *  # noqa: F403
from bench import Model

BRASS = (0.62, 0.47, 0.18)
FRAME = (0.60, 0.03, 0.025)
AXLE_Y, AXLE_Z = -0.17, 0.20
TANK_Y, TANK_R = 0.03, 0.17


def build():
    m = Model("extinguisher_cart", 1024)
    tank(m)
    frame(m)
    wheels(m)
    valve(m)
    hose(m)
    labels_(m)
    return m


def tank(m):
    outline = [(0, 0.105), (0.07, 0.108, 0.02), (TANK_R, 0.16, 0.05), (TANK_R, 0.98, 0.09), (0.11, 1.10, 0.07), (0.05, 1.125, 0.02), (0.042, 1.16), (0, 1.16)]
    m.add(turned(outline, 36), "coat", RED, at(0, TANK_Y, 0))
    # weld seams and the two straps that hold it to the frame
    for z in (0.20, 0.93):
        m.add(turned([(TANK_R - 0.001, z - 0.006), (TANK_R + 0.003, z, 0.002), (TANK_R - 0.001, z + 0.006)], 36), "coat", RED, at(0, TANK_Y, 0), density=0.4)
    for z in (0.34, 0.80):
        m.add(turned([(TANK_R, z - 0.022), (TANK_R + 0.008, z - 0.018, 0.003), (TANK_R + 0.008, z + 0.018, 0.003), (TANK_R, z + 0.022)], 36), "coat", BLACK,
              at(0, TANK_Y, 0))
        for x in (-0.125, 0.125):
            m.box("coat", BLACK, x - 0.022, x + 0.022, -0.185, -0.085, z - 0.022, z + 0.022, 0.005, 1)
            bolt(m, (x, -0.187, z), (0, -1, 0), 0.012)


def frame(m):
    for s in (-1, 1):
        m.pipe("coat", FRAME, [(s * 0.125, AXLE_Y, AXLE_Z - 0.04), (s * 0.125, -0.19, 1.18, 0.05), (s * 0.125, -0.33, 1.375, 0.08), (0.0, -0.33, 1.385)],
               0.018, 10, density=0.6)
        # the front legs it rests on
        m.pipe("coat", FRAME, [(s * 0.125, AXLE_Y, AXLE_Z), (s * 0.12, -0.02, 0.075, 0.05), (s * 0.12, 0.17, 0.055, 0.05), (s * 0.12, 0.19, 0.022)], 0.016, 8,
               density=0.6)
        m.add(turned([(0, 0.026), (0.028, 0.026, 0.008), (0.032, 0.0)], 12), "rubber", BLACK, at(s * 0.12, 0.19, 0.0))
    m.pipe("rubber", BLACK, [(-0.085, -0.33, 1.385), (0.085, -0.33, 1.385)], 0.025, 12)
    for y, z in ((-0.19, 1.10), (-0.175, 0.56), (0.17, 0.055)):
        m.pipe("coat", FRAME, [(-0.125 if y < 0 else -0.12, y, z), (0.125 if y < 0 else 0.12, y, z)], 0.012, 8, density=0.6)


def wheels(m):
    for s in (-1, 1):
        wheel(m, (s * 0.255, AXLE_Y, AXLE_Z), AXLE_Z, 0.07, 0.62, s, FRAME, nuts=0, holes=5, grooves=2, sides=28)
        wheel_back(m, (s * 0.255, AXLE_Y, AXLE_Z), AXLE_Z, 0.07, 0.62, s)
        m.add(turned([(0, 0.02), (0.018, 0.02, 0.006), (0.026, 0.0)], 12), "zinc", ZINC, at(s * 0.291, AXLE_Y, AXLE_Z, (0, 90 * s, 0)), density=0.5)
    m.pipe("steel", STEEL, [(-0.27, AXLE_Y, AXLE_Z), (0.27, AXLE_Y, AXLE_Z)], 0.014, 8)


def valve(m):
    x, y = 0.0, TANK_Y
    m.add(turned([(0, 1.19), (0.05, 1.19, 0.005), (0.05, 1.155), (0.045, 1.155)], 6), "alloy", BRASS, at(x, y, 0))
    m.add(block(0.065, 0.075, 0.07, 0.012, 2), "alloy", BRASS, at(x, y, 1.22))
    # squeeze lever, carrying grip and the safety pin with its ring
    for z, lean in ((1.265, 3), (1.305, 14)):
        m.add(block(0.032, 0.17, 0.010, 0.004, 1), "coat", BLACK, at(x, y + 0.055, z, (lean, 0, 0)))
    m.pipe("zinc", ZINC, [(-0.05, y, 1.268), (0.05, y, 1.268)], 0.004, 6)
    ring_ = [(0.066 + math.cos(t) * 0.017, y, 1.268 + math.sin(t) * 0.017) for t in [k * math.tau / 12 for k in range(12)]]
    m.pipe("coat", YELLOW, ring_, 0.0035, 5, closed=True)
    m.add(turned([(0, 0.035), (0.016, 0.035), (0.016, 0.0)], 10), "alloy", BRASS, facing((0.02, y + 0.03, 1.215), (0.45, 1, 0.15)))
    gauge(m, (0.038, y + 0.065, 1.222), (0.45, 1, 0.15), 0.030)
    m.add(turned([(0, 0.05), (0.014, 0.05), (0.014, 0.0)], 8), "alloy", BRASS, facing((-0.03, y, 1.21), (-1, 0, 0)))


def hose(m):
    """A coil on a hook at the right side; one end goes to the valve, the other to the horn in its clip."""
    cx, cy, top = 0.215, -0.075, 0.955
    m.pipe("coat", BLACK, [(0.125, -0.185, 0.955), (0.16, -0.16, 0.955), (cx - 0.02, cy - 0.02, top), (cx + 0.035, cy, top), (cx + 0.04, cy, top + 0.035)],
           0.010, 8)
    loops = []
    for k in range(3 * 20 + 1):
        t = k / 20 * math.tau
        turn = k // 20
        r = 0.160 - 0.006 * turn
        loops.append((cx + 0.022 * (k / 60) - 0.006, cy + math.sin(t) * r * 0.72, top - r + 0.012 + math.cos(t) * r))
    m.pipe("rubber", BLACK, loops, 0.015, 8, density=0.6)
    m.pipe("rubber", BLACK, [(-0.078, TANK_Y, 1.21), (-0.14, TANK_Y - 0.02, 1.20, 0.05), (-0.05, -0.17, 1.14, 0.08), (0.12, -0.21, 1.02, 0.08),
                             loops[0]], 0.015, 8, density=0.6)
    m.pipe("rubber", BLACK, [loops[-1], (cx + 0.03, cy + 0.06, 1.00, 0.04), (0.17, -0.19, 1.02, 0.05), (0.17, -0.215, 0.93)], 0.015, 8, density=0.6)
    # the horn, point up in its clip
    m.add(turned([(0, 0.155), (0.020, 0.155, 0.004), (0.024, 0.09), (0.020, 0.07), (0.028, 0.0), (0.050, -0.13), (0.056, -0.135), (0.050, -0.14), (0.0, -0.10)], 16),
          "plastic", BLACK, at(0.17, -0.225, 0.78))
    m.box("zinc", ZINC, 0.125, 0.18, -0.215, -0.195, 0.81, 0.835, 0.003)


def labels_(m):
    face = TANK_Y + TANK_R + 0.002
    # the labels are flat, so they stand on a plate that touches the round tank in its middle
    m.box("coat", (0.86, 0.86, 0.83), -0.085, 0.085, face - 0.022, face, 0.52, 0.74, 0.008, 2)
    m.label("fire", (0.0, face + 0.0005, 0.675), (0, 1, 0), 0.14)
    m.label("plate", (0.0, face + 0.0005, 0.565), (0, 1, 0), 0.13)
    m.box("coat", (0.86, 0.86, 0.83), -0.05, 0.05, face - 0.008, face, 0.86, 0.90, 0.003, 1)
    m.label("unit_white", (0.0, face + 0.0005, 0.88), (0, 1, 0), 0.085)
