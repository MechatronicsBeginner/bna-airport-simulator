"""A pair of wheel chocks: two ribbed yellow rubber wedges, 0.40 m long, joined by a rope."""
from fittings import *  # noqa: F403
from bench import Model

YELLOW_RUBBER = (0.96, 0.66, 0.03)
ROPE = (0.85, 0.60, 0.08)
# the blocks stand this far either side of the middle, with the tyre's place between them
APART = 0.33


def build():
    m = Model("chocks", 512)
    for way, turn in ((1, 0.0), (-1, 180.0)):
        with m.frame(at(0, -way * APART, 0, (0, 0, turn))):
            block_(m)
    rope(m)
    return m


def block_(m):
    """The face towards the tyre looks along +y and is hollow; the block's foot rests on z = 0."""
    profile = polygon((-0.11, 0.012), (0.11, 0.012), (0.105, 0.03), (0.070, 0.042), (0.040, 0.066), (0.012, 0.100), (-0.008, 0.138), (-0.022, 0.152),
                      (-0.052, 0.152), (-0.072, 0.135), (-0.11, 0.035))
    shape = rounded(profile, 0.008, 0.004)
    m.add(slab(shape, 0.36, 0.006, 1), "rubber", YELLOW_RUBBER, side(shape, -0.18, 0.18))
    cheek = rounded(profile.buffer(0.006, join_style="mitre", mitre_limit=2), 0.010)
    for s in (-1, 1):
        m.add(slab(cheek, 0.022, 0.006, 1), "rubber", BLACK, side(cheek, s * 0.178, s * 0.200))
        bolt(m, (s * 0.200, -0.038, 0.085), (s, 0, 0), 0.012, "zinc", ZINC)
    # grip bars up the hollow face and cleats underneath
    for y, z, lean in ((0.088, 0.037, 22), (0.056, 0.055, 37), (0.027, 0.083, 49), (0.003, 0.120, 62)):
        m.add(block(0.345, 0.016, 0.013, 0.004, 1), "rubber", BLACK, at(0, y, z, (-lean, 0, 0)))
    for y in (-0.08, 0.0, 0.08):
        m.box("rubber", BLACK, -0.17, 0.17, y - 0.016, y + 0.016, 0.0, 0.015, 0.003, 1)
    # reflecting strip along the back
    m.add(block(0.30, 0.003, 0.028, 0.001, 1), "red", RED, at(0, -0.0925, 0.085, (-20, 0, 0)))


def rope(m):
    ends = []
    for way in (1, -1):
        y = -way * (APART + 0.038)
        eye = [(0.214 + math.cos(t) * 0.022, y + math.sin(t) * 0.022, 0.085) for t in [k * math.tau / 12 for k in range(12)]]
        m.pipe("zinc", ZINC, eye, 0.005, 6, closed=True, density=0.4)
        ends.append((0.234, y, 0.085))
    (ax, ay, az), (bx, by, bz) = ends
    line = [(ax, ay, az), (ax + 0.04, ay + 0.03, 0.014, 0.04), (0.33, -0.17, 0.011, 0.09), (0.21, -0.02, 0.011, 0.09), (0.34, 0.14, 0.011, 0.09),
            (bx + 0.04, by - 0.03, 0.014, 0.04), (bx, by, bz)]
    m.pipe("cloth", ROPE, line, 0.010, 6, density=0.8)
    for x, y, z in ((ax, ay, az), (bx, by, bz)):
        m.add(turned([(0, 0.018), (0.012, 0.016, 0.008), (0.017, 0.0, 0.008), (0.012, -0.016, 0.008), (0, -0.018)], 8), "cloth", ROPE, at(x + 0.004, y, z), density=0.5)
