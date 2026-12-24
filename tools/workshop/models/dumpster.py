"""Front-loading waste container: a steel box with a slanted front, pockets for the truck's forks at both ends and two plastic lids.

2.0 m wide (along y), 1.6 m deep (along x, its front to the right), 1.5 m high at the back. The paint's colour comes from the game.
"""
from fittings import *  # noqa: F403
from bench import Model, sheet

HALF = 1.0
FLOOR = 0.17
BACK, FRONT = -0.80, 0.80
LOW, HIGH = 1.14, 1.47  # the rim at the front and at the back
LID = (0.055, 0.057, 0.062)
WHITE_PAINT = (1, 1, 1)


def build():
    return [dumpster()]


def rim(x):
    return HIGH + (LOW - HIGH) * (x - BACK) / (FRONT - BACK)


def dumpster():
    m = Model("dumpster", 1024)
    shell(m)
    ends(m)
    lids(m)
    feet(m)
    return m


def shell(m):
    outline = polygon((BACK, FLOOR + 0.10), (BACK + 0.10, FLOOR), (FRONT - 0.30, FLOOR), (FRONT, FLOOR + 0.42), (FRONT, LOW), (BACK, HIGH))
    m.add(slab(rounded(outline, 0.02), 2 * HALF, 0.012, 2), "paint", WHITE_PAINT, at(0, HALF, 0, (90, 0, 0)))
    # a folded rim all the way round, and pressed ribs on the front and the back
    for y in (-HALF, HALF):
        m.bar("paint", WHITE_PAINT, (BACK - 0.02, y, HIGH - 0.02), (FRONT + 0.02, y, LOW - 0.02), 0.055, 0.075)
    m.bar("paint", WHITE_PAINT, (FRONT, -HALF - 0.02, LOW - 0.02), (FRONT, HALF + 0.02, LOW - 0.02), 0.055, 0.075)
    m.bar("paint", WHITE_PAINT, (BACK, -HALF - 0.02, HIGH - 0.02), (BACK, HALF + 0.02, HIGH - 0.02), 0.055, 0.075)
    for y in (-0.62, 0.0, 0.62):
        m.box("paint", WHITE_PAINT, FRONT - 0.01, FRONT + 0.035, y - 0.045, y + 0.045, FLOOR + 0.44, LOW - 0.055, 0.012, 2)
        m.box("paint", WHITE_PAINT, BACK - 0.035, BACK + 0.01, y - 0.045, y + 0.045, FLOOR + 0.14, HIGH - 0.055, 0.012, 2)
    m.label("no_riders", (FRONT + 0.0015, -0.31, 0.90), (1, 0, 0), 0.20)
    m.label("tape_red", (FRONT + 0.0015, 0.31, 0.68), (1, 0, 0), 0.50)
    # the plug that lets rain water out
    m.add(turned([(0, 0.03), (0.030, 0.03, 0.004), (0.034, 0)], 8), "steel", STEEL, facing((BACK, 0.80, FLOOR + 0.17), (-1, 0, 0)))


def ends(m):
    for s in (-1, 1):
        # the pocket is a flat tube, open at its front end, on two gussets
        low, high, out = 0.70, 0.92, 0.135
        for z0, z1 in ((low, low + 0.012), (high - 0.012, high)):
            m.box("paint", WHITE_PAINT, BACK + 0.06, FRONT - 0.05, s * (HALF - 0.005), s * (HALF + out), z0, z1, 0.004, 1)
        m.box("paint", WHITE_PAINT, BACK + 0.06, FRONT - 0.05, s * (HALF + out - 0.012), s * (HALF + out), low, high, 0.004, 1)
        m.box("dark", SOOT, BACK + 0.07, BACK + 0.09, s * HALF, s * (HALF + out - 0.012), low + 0.012, high - 0.012, 0.0)
        for x in (-0.50, 0.0, 0.50):
            gusset = polygon((0, 0), (out, 0), (0, -0.20))
            shape = slab(rounded(gusset, 0.004), 0.012, 0.003, 1)
            m.add(shape, "paint", WHITE_PAINT, facing((x + 0.006, s * HALF, low), (1, 0, 0) if s > 0 else (-1, 0, 0), (0, 0, 1)))
            m.box("paint", WHITE_PAINT, x - 0.035, x + 0.035, s * (HALF - 0.005), s * (HALF + 0.03), high, rim(x) - 0.05, 0.010, 2)


def lids(m):
    """Two sheets of black plastic that sag a little between the rims, with ribs, over a rod at the back."""
    slope = math.degrees(math.atan2(HIGH - LOW, FRONT - BACK))
    long = math.hypot(HIGH - LOW, FRONT - BACK) + 0.10
    for s in (-1, 1):
        line, steps = [], 40
        for k in range(steps + 1):
            y = -0.492 + 0.984 * k / steps
            wave = 0.016 * max(0.0, math.cos(math.tau * 4 * (y + 0.492) / 0.984 + math.pi)) ** 0.5 if 0.03 < (y + 0.492) / 0.984 < 0.97 else 0.0
            line.append((y, wave - 0.022 * (1 - (y / 0.492) ** 2)))
        m.add(sheet(line, long, 0.006), "plastic", LID, at((BACK + FRONT) / 2 + 0.03, s * 0.502, (HIGH + LOW) / 2 + 0.034) @ at(turn=(0, slope, 0)))
        front = FRONT + 0.075
        m.box("plastic", LID, front - 0.02, front + 0.006, s * 0.502 - 0.485, s * 0.502 + 0.485, rim(front) - 0.02, rim(front) + 0.034, 0.006, 2)
        m.pipe("plastic", LID, [(front, s * 0.502 - 0.09, rim(front) + 0.01), (front + 0.05, s * 0.502 - 0.08, rim(front) + 0.012, 0.015),
                                (front + 0.05, s * 0.502 + 0.08, rim(front) + 0.012, 0.015), (front, s * 0.502 + 0.09, rim(front) + 0.01)], 0.011, 8)
    m.pipe("steel", STEEL, [(BACK - 0.03, -HALF - 0.03, HIGH + 0.035), (BACK - 0.03, HALF + 0.03, HIGH + 0.035)], 0.011, 8)
    for y in (-0.98, -0.52, 0.0, 0.52, 0.98):
        m.box("paint", WHITE_PAINT, BACK - 0.055, BACK + 0.01, y - 0.02, y + 0.02, HIGH - 0.02, HIGH + 0.055, 0.008, 1)


def feet(m):
    for y in (-0.70, 0.70):
        m.box("paint", WHITE_PAINT, BACK + 0.12, FRONT - 0.34, y - 0.06, y + 0.06, FLOOR - 0.03, FLOOR + 0.005, 0.006, 1)
        for x, turn in ((BACK + 0.24, 1), (FRONT - 0.44, -1)):
            m.add(turned([(0, 0.02), (0.055, 0.02, 0.004), (0.055, 0)], 14), "zinc", ZINC, at(x, y, FLOOR - 0.05), density=0.5)
            for s in (-1, 1):
                m.box("zinc", ZINC, x - 0.022, x + 0.022, y + s * 0.030, y + s * 0.036, 0.055, FLOOR - 0.045, 0.002, 1)
            m.add(turned([(0, 0.022), (0.066, 0.022, 0.006), (0.072, 0.0, 0.010), (0.066, -0.022, 0.006), (0, -0.022)], 20), "rubber", BLACK, at(x, y, 0.072, (90, 0, 0)))
            bolt(m, (x, y + 0.036, 0.072), (0, 1, 0), 0.010)
