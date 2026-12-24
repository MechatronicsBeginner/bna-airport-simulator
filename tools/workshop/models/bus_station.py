"""The two stops of the bus to the satellite: a glass hall between two curbs beside Concourse C with a bridge up to the concourse, and a raised
platform with canopies in front of the satellite.

Outlines are measured on the airport's own map; how the buses use them comes from an article in Airport Improvement (May 2024). The look is
drawn after its description: large panes, light walls, long canopies, curbs without a step up. x runs along a wall, y looks out, z is up.

stop_glass, stop_door  half a bay of the hall, from its middle line to the curb. Zero is the ramp under the middle line
stop_end    the glass front of the hall at the end of the bays
stop_leaf   one leaf of a sliding door, stop_bench five seats, stop_stairs two escalators and a stair
stop_low    the closed wall under the upper floor, stop_low_door the same with a door
stop_upper  a bay of the upper floor. Like those of the concourse it counts its heights so that its floor lies at 4.10 m
stop_tower, stop_lobby  roofs and undersides of the two upper rooms, stop_bridge  the walkway between them, stop_cap  the end of a canopy
dock_deck, dock_ramp    7.75 m of the platform with both lanes, and of the ramps that lead up to it. Zero is the satellite's wall at road height
dock_canopy, dock_front, dock_door, dock_end, dock_queue, dock_charger  what stands on the platform
stop_sign_on, stop_sign_off  signs over the doors: to the satellite's gates, and to the concourse
"""
import math

from bench import Model, Raw, hull, sheet
from concourse import door
from fittings import *  # noqa: F403

BAY = 4.60
HALF = BAY / 2
FLOOR = 0.18   # curb and hall floor above the road
WALL = 7.00    # from the middle line to the glass
EDGE = 10.67   # to the curb
OVER = 11.15   # to the edge of the canopy
CEIL, ROOF = 3.72, 4.28
HEAD = 2.50    # of the doors
DEEP = -0.80
LEVEL = 4.10   # the floor in the pieces of the upper floor
UNDER, SILL, TOPGLASS, TOP = 3.02, 4.36, 6.95, 8.05
SECTION = 7.75
DOORS = ((-2.19, -0.49), (0.49, 2.19))

FRAME = (0.115, 0.120, 0.125)
CLAD = (0.80, 0.81, 0.81)
DARK_CLAD = (0.235, 0.250, 0.265)
CEILING = (0.86, 0.86, 0.845)
MEMBRANE = (0.80, 0.81, 0.80)
STONE = (0.95, 0.94, 0.91)
PAVING = (0.69, 0.685, 0.66)
PLAIN = (1.0, 1.0, 1.0)
CURB = (0.94, 0.72, 0.09)
LIT = (0.96, 0.98, 1.0)
SEAL = (0.22, 0.22, 0.215)
HAND = (0.02, 0.02, 0.022)


def build():
    return [half_bay("stop_glass"), half_bay("stop_door", True), end(), leaf(), bench(), stairs(), low("stop_low"), low("stop_low_door", True), upper(),
            tower(), lobby(), bridge(), deck(), ramp(), canopy(), front("dock_front"), front("dock_door", True), dock_end(), queue(), charger(), cap(),
            sign("stop_sign_on", "gates_satellite"), sign("stop_sign_off", "gates_main")]


def glass(m, x0, x1, y, z0, z1):
    m.add(slab(rectangle(x0, z0, x1, z1), 0.010, 0.0), "coat", (0, 0, 0), at(0, y + 0.005, 0, (90, 0, 0)), node="glass")


def upright(m, xs, y, z0, z1, wide=0.06, deep=0.13):
    m.add(block(wide, deep, z1 - z0, 0.004, 1), "coat", FRAME, copies=[at(x, y, (z0 + z1) / 2) for x in xs], density=0.7)


def flat_bar(m, x0, x1, y, z, high=0.06, deep=0.13):
    m.box("coat", FRAME, x0, x1, y - deep / 2, y + deep / 2, z, z + high, 0.004, 1, density=0.7)


def paving(m, x0, x1, inner, outer, z=0.0):
    """Paving from the wall to the curb: slabs with joints, a yellow strip that feet and canes feel, and the yellow curb."""
    m.box("concrete", PAVING, x0, x1, inner, outer - 0.80, z + DEEP, z + FLOOR, 0.0, 1)
    count = max(1, round((x1 - x0) / 1.55))
    for k in range(count):
        x = x0 + (x1 - x0) * (k + 0.5) / count
        m.box("rubber", SEAL, x - 0.006, x + 0.006, inner + 0.02, outer - 0.80, z + FLOOR - 0.01, z + FLOOR + 0.0025, 0.0, 1, density=0.2)
    m.box("rubber", SEAL, x0, x1, (inner + outer - 0.80) / 2 - 0.006, (inner + outer - 0.80) / 2 + 0.006, z + FLOOR - 0.01, z + FLOOR + 0.0025, 0.0, 1, density=0.2)
    m.box("tread", CURB, x0, x1, outer - 0.80, outer - 0.20, z + DEEP, z + FLOOR + 0.005, 0.0, 1)
    m.box("coat", CURB, x0, x1, outer - 0.20, outer, z + DEEP, z + FLOOR, 0.025, 2)


def column(m, x, y, z0, z1, radius=0.115, color=(0.86, 0.87, 0.87)):
    """A round steel column on its bolted foot."""
    m.add(turned([(0, z1), (radius, z1), (radius, z0 + 0.03), (radius + 0.012, z0 + 0.022), (radius + 0.012, z0)], 20), "coat", color, at(x, y, 0))
    m.add(slab(rounded(rectangle(-0.20, -0.20, 0.20, 0.20), 0.02), 0.022, 0.004, 1), "coat", color, at(x, y, z0), density=0.6)
    for a in (45, 135, 225, 315):
        bolt(m, (x + 0.215 * math.cos(math.radians(a)), y + 0.215 * math.sin(math.radians(a)), z0 + 0.022), (0, 0, 1), 0.017)


def soffit(m, x0, x1, y0, y1, z, along=1.15, across=1.86):
    """A ceiling of metal panels with dark joints."""
    m.box("dark", SOOT, x0, x1, y0, y1, z + 0.012, z + 0.04, 0.0, 1, density=0.2)
    rows_, columns = max(1, round((y1 - y0) / across)), max(1, round((x1 - x0) / along))
    dx, dy = (x1 - x0) / columns, (y1 - y0) / rows_
    m.add(block(dx - 0.022, dy - 0.022, 0.02, 0.004, 1), "coat", CEILING,
          copies=[at(x0 + dx * (i + 0.5), y0 + dy * (j + 0.5), z + 0.010) for i in range(columns) for j in range(rows_)], density=0.5)


def strip_light(m, x, y, z, long, turn=0.0):
    m.add(block(long, 0.11, 0.014, 0.004, 1), "light", LIT, at(x, y, z - 0.004, (0, 0, turn)), density=0.4)


def roofing(m, x0, x1, y0, y1, z0, z1, pitch=0.46):
    """The top of a metal roof with standing seams that run outwards."""
    m.box("coat", MEMBRANE, x0, x1, y0, y1, z0, z1, 0.0, 1)
    count = round((x1 - x0) / pitch)
    m.add(block(0.026, y1 - y0 - 0.02, 0.045, 0.006, 1), "coat", MEMBRANE,
          copies=[at(x0 + (x1 - x0) * (k + 0.5) / count, (y0 + y1) / 2, z1 + 0.02) for k in range(count)], density=0.4)


# ---- the hall beside the concourse ----

def half_bay(name, doors=False):
    m = Model(name, 1024)
    m.box("precast", STONE, -HALF, HALF, 0.0, WALL, DEEP, FLOOR, 0.0, 1)
    for k in range(3):
        x = -HALF + BAY * (k + 0.5) / 3
        m.box("rubber", SEAL, x - 0.003, x + 0.003, 0.0, WALL - 0.08, FLOOR - 0.01, FLOOR + 0.0015, 0.0, 1, density=0.2)
    for y in (1.75, 3.5, 5.25):
        m.box("rubber", SEAL, -HALF, HALF, y - 0.003, y + 0.003, FLOOR - 0.01, FLOOR + 0.0015, 0.0, 1, density=0.2)
    paving(m, -HALF, HALF, WALL, EDGE)
    column(m, -HALF, 9.30, FLOOR, CEIL + 0.02)
    # the roof reaches over both, and a little over the bus
    soffit(m, -HALF, HALF, 0.0, OVER - 0.10, CEIL)
    roofing(m, -HALF, HALF, 0.0, OVER - 0.10, CEIL + 0.04, ROOF)
    m.box("coat", CLAD, -HALF + 0.004, HALF - 0.004, OVER - 0.10, OVER, CEIL - 0.05, ROOF + 0.12, 0.012, 2)
    m.box("coat", DARK_CLAD, -HALF, HALF, OVER - 0.085, OVER - 0.03, CEIL - 0.11, CEIL - 0.045, 0.004, 1, density=0.5)
    for y, long in ((2.35, 3.6), (5.10, 3.6), (8.35, 2.6)):
        strip_light(m, 0.0, y, CEIL, long)
    # the wall of glass
    flat_bar(m, -HALF, HALF, WALL, CEIL - 0.07, 0.09)
    if doors:
        posts = [-HALF + 0.055, -0.46, 0.46, HALF - 0.055]
        upright(m, posts[1:3], WALL, FLOOR, CEIL - 0.05)
        upright(m, (posts[0], posts[3]), WALL, FLOOR, CEIL - 0.05, 0.11)
        flat_bar(m, -0.46, 0.46, WALL, FLOOR, 0.10)
        glass(m, -0.44, 0.44, WALL, FLOOR + 0.08, HEAD)
        # the box with the drive, and the rail that the leaves hang from
        m.box("alloy", (0.70, 0.71, 0.72), -3.06, 3.06, WALL + 0.045, WALL + 0.17, HEAD - 0.01, HEAD + 0.17, 0.008, 2)
        flat_bar(m, -HALF, HALF, WALL, HEAD, 0.14)
        for x0, x1 in DOORS:
            m.box("alloy", (0.55, 0.56, 0.56), x0, x1, WALL - 0.06, WALL + 0.16, FLOOR - 0.005, FLOOR + 0.006, 0.002, 1, density=0.5)
            m.box("plastic", BLACK, (x0 + x1) / 2 - 0.10, (x0 + x1) / 2 + 0.10, WALL + 0.165, WALL + 0.20, HEAD + 0.05, HEAD + 0.10, 0.008)
        for x0, x1 in ((-HALF + 0.10, -0.47), (-0.45, 0.45), (0.47, HALF - 0.10)):
            glass(m, x0, x1, WALL, HEAD + 0.13, CEIL - 0.05)
        m.label("door_hands", (0.0, WALL + 0.012, 1.52), (0, 1, 0), 0.20)
    else:
        panes = 3
        posts = [-HALF + BAY * k / panes for k in range(panes)]
        upright(m, [posts[0] + 0.03, *posts[1:]], WALL, FLOOR, CEIL - 0.05)
        upright(m, [HALF - 0.03], WALL, FLOOR, CEIL - 0.05)
        flat_bar(m, -HALF, HALF, WALL, FLOOR, 0.12)
        flat_bar(m, -HALF, HALF, WALL, HEAD + 0.06, 0.07)
        for k in range(panes):
            x0, x1 = posts[k] + 0.025, posts[k] + BAY / panes - 0.025
            glass(m, x0, x1, WALL, FLOOR + 0.10, HEAD + 0.08)
            glass(m, x0, x1, WALL, HEAD + 0.11, CEIL - 0.05)
        # a rail in front of the curb where no bus opens its doors
        for x in (-1.75, 1.75):
            m.pipe("steel", STEEL, [(x, EDGE - 0.95, FLOOR), (x, EDGE - 0.95, FLOOR + 1.02)], 0.024, 12)
        for z in (0.32, 0.67, 1.02):
            m.pipe("steel", STEEL, [(-1.75, EDGE - 0.95, FLOOR + z), (1.75, EDGE - 0.95, FLOOR + z)], 0.021 if z > 1 else 0.012, 10)
    return m


def end():
    """x runs along the front from curb to curb; the bays end at y = 0."""
    m = Model("stop_end", 1024)
    m.box("concrete", PAVING, -EDGE + 0.20, EDGE - 0.20, 0.0, 0.78, DEEP, FLOOR, 0.0, 1)
    curb = rounded(rectangle(-EDGE, -0.6, EDGE, 0.98), 0.30).difference(rectangle(-EDGE + 0.20, -1.0, EDGE - 0.20, 0.78)).intersection(rectangle(-20, 0, 20, 2))
    m.add(slab(curb, FLOOR - DEEP, 0.02, 2), "coat", CURB, at(0, 0, DEEP))
    count = 9
    xs = [-WALL + 2 * WALL * k / count for k in range(count + 1)]
    upright(m, xs, -0.02, FLOOR, CEIL - 0.05, 0.07)
    for z, high in ((FLOOR, 0.12), (HEAD + 0.06, 0.07), (CEIL - 0.07, 0.09)):
        flat_bar(m, -WALL, WALL, -0.02, z, high)
    for x0, x1 in zip(xs, xs[1:]):
        glass(m, x0 + 0.03, x1 - 0.03, -0.02, FLOOR + 0.10, HEAD + 0.08)
        glass(m, x0 + 0.03, x1 - 0.03, -0.02, HEAD + 0.11, CEIL - 0.05)
    soffit(m, -OVER + 0.10, OVER - 0.10, 0.0, 1.20, CEIL)
    m.box("coat", MEMBRANE, -OVER + 0.10, OVER - 0.10, 0.0, 1.20, CEIL + 0.04, ROOF, 0.0, 1)
    m.box("coat", CLAD, -OVER, OVER, 1.20, 1.30, CEIL - 0.05, ROOF + 0.12, 0.012, 2)
    m.box("coat", DARK_CLAD, -OVER + 0.05, OVER - 0.05, 1.215, 1.27, CEIL - 0.11, CEIL - 0.045, 0.004, 1, density=0.5)
    for s in (-1, 1):
        m.box("coat", CLAD, s * (OVER - 0.10), s * OVER, 0.004, 1.196, CEIL - 0.05, ROOF + 0.12, 0.012, 2)
    m.label("bus_station", (0.0, 1.302, (CEIL + ROOF) / 2 + 0.03), (0, 1, 0), 6.2)
    for x in (-6.0, 0.0, 6.0):
        strip_light(m, x, 0.62, CEIL, 2.2)
    return m


def leaf():
    """Closed, its middle stands over zero; it hangs 5 mm over the floor of the hall, which is this model's zero height."""
    m = Model("stop_leaf", 256)
    m.stands = False
    wide, high = 0.87, HEAD - FLOOR + 0.03
    outline = rectangle(-wide / 2, 0.006, wide / 2, high)
    hole = rectangle(-wide / 2 + 0.055, 0.135, wide / 2 - 0.055, high - 0.07)
    m.add(slab(outline.difference(hole), 0.040, 0.004, 1), "coat", FRAME, at(0, 0.020, 0, (90, 0, 0)))
    glass(m, -wide / 2 + 0.05, wide / 2 - 0.05, 0.0, 0.13, high - 0.065)
    m.box("vinyl", (0.75, 0.77, 0.78), -wide / 2 + 0.06, wide / 2 - 0.06, 0.006, 0.008, 1.18, 1.23, 0.0, 1, density=0.4)
    return m


def bench():
    m = Model("stop_bench", 512)
    for k in range(5):
        seat(m, ((k - 2) * 0.60, 0.24, 0.36), 0.53, (0.035, 0.037, 0.042), 14.0, 0.44, 0.47)
    m.box("steel", STEEL, -1.48, 1.48, -0.04, 0.04, 0.27, 0.33, 0.006)
    for x in (-1.20, 1.20):
        m.box("steel", STEEL, x - 0.03, x + 0.03, -0.03, 0.03, 0.02, 0.28, 0.004)
        m.box("steel", STEEL, x - 0.035, x + 0.035, -0.30, 0.30, 0.0, 0.025, 0.006)
    for k in range(6):
        x = (k - 2.5) * 0.60
        m.pipe("steel", STEEL, [(x, -0.16, 0.36), (x, -0.16, 0.61, 0.03), (x, 0.17, 0.61, 0.03), (x, 0.17, 0.36)], 0.013, 8)
    return m


def stairs():
    """x runs up the escalators, whose foot is at zero; they climb from the hall's floor to the upper floor 5.255 m above it."""
    m = Model("stop_stairs", 1024)
    m.stands = False
    rise, run = 5.255, 5.255 / math.tan(math.radians(30))
    top = 1.25 + run
    for y in (-0.95, 0.95):
        with m.frame(at(0, y, 0)):
            # the truss with its cladding
            body = polygon((0.0, -0.05), (0.0, 0.02), (1.25, 0.02), (top, rise + 0.02), (top + 1.6, rise + 0.02), (top + 1.6, rise - 0.85), (top + 0.35, rise - 0.95),
                           (1.9, -0.05))
            for s in (-1, 1):
                m.add(slab(body, 0.12, 0.004, 1), "alloy", (0.66, 0.67, 0.68), at(0, s * 0.64 + 0.06, 0, (90, 0, 0)))
                m.add(slab(polygon((0.35, 0.02), (1.25, 0.02), (top, rise + 0.02), (top + 1.2, rise + 0.02), (top + 1.2, rise + 0.90), (top, rise + 0.90),
                                   (1.25, 0.90), (0.35, 0.90)), 0.010, 0.0), "coat", (0, 0, 0), at(0, s * 0.64 + 0.005, 0, (90, 0, 0)), node="glass")
                m.pipe("rubber", HAND, [(0.40, s * 0.64, 0.10), (0.05, s * 0.64, 0.14, 0.2), (0.05, s * 0.64, 0.93, 0.2), (1.25, s * 0.64, 0.93, 0.5),
                                        (top, s * 0.64, rise + 0.93, 0.5), (top + 1.45, s * 0.64, rise + 0.93, 0.2), (top + 1.45, s * 0.64, rise + 0.12, 0.2),
                                        (top + 1.0, s * 0.64, rise + 0.10)], 0.036, 10)
            under = polygon((1.9, -0.05), (top + 0.35, rise - 0.95), (top + 1.6, rise - 0.85), (top + 1.6, rise - 0.80), (top + 0.36, rise - 0.90), (1.85, -0.05))
            m.add(slab(under, 1.16, 0.0), "alloy", (0.66, 0.67, 0.68), at(0, 0.58, 0, (90, 0, 0)))
            count = 25
            tread_, high = run / count, rise / count
            m.add(block(tread_ + 0.004, 1.00, high + 0.004, 0.003, 1), "alloy", (0.30, 0.31, 0.32),
                  copies=[at(1.25 + tread_ * (k + 0.5), 0, high * (k + 0.5)) for k in range(count)], density=0.7)
            m.box("tread", (0.42, 0.43, 0.44), 0.02, 1.25, -0.50, 0.50, -0.02, 0.012, 0.002, 1)
            m.box("tread", (0.42, 0.43, 0.44), top, top + 1.6, -0.50, 0.50, rise - 0.05, rise + 0.012, 0.002, 1)
    with m.frame(at(0, 2.95, 0)):
        count = 30
        tread_, high = run / count, rise / count
        m.add(block(tread_ + 0.03, 1.90, 0.05, 0.004, 1), "concrete", (0.70, 0.69, 0.67), copies=[at(1.25 + tread_ * (k + 0.5), 0, high * (k + 1) - 0.025) for k in range(count)])
        m.add(block(0.012, 1.90, high, 0.0), "coat", DARK_CLAD, copies=[at(1.25 + tread_ * k + 0.02, 0, high * (k + 0.5)) for k in range(count)], density=0.4)
        for s in (-1, 1):
            m.add(slab(polygon((1.05, -0.02), (1.25, 0.20), (top, rise + 0.12), (top, rise - 0.25), (1.55, -0.02)), 0.05, 0.004, 1), "coat", DARK_CLAD, at(0, s * 0.98 + 0.025, 0, (90, 0, 0)))
            m.pipe("steel", STEEL, [(1.05, s * 0.98, 0.98), (1.25, s * 0.98, 0.98, 0.2), (top, s * 0.98, rise + 0.98)], 0.021, 10)
            for k in range(8):
                x = 1.25 + run * (k + 0.5) / 8
                z = (x - 1.25) * math.tan(math.radians(30))
                m.pipe("steel", STEEL, [(x, s * 0.98, z + 0.05), (x, s * 0.98, z + 0.98)], 0.014, 8)
    return m


def low(name, with_door=False):
    """The closed ground floor under the upper room, up to 4.385 m."""
    m = Model(name, 512)
    high = UNDER + 1.335 + 0.03
    outline = rectangle(-HALF + 0.008, DEEP, HALF - 0.008, high)
    if with_door:
        outline = outline.difference(rectangle(-0.56, DEEP - 1, 0.56, 2.24 + 0.05))
        m.box("concrete", PAVING, -0.75, 0.75, -0.30, 0.55, DEEP, 0.05, 0.012)
        door(m, 0.0, -0.05, 0.05, wide=0.98, high=2.13)
        m.label("staff_only", (0.0, -0.092, 1.62), (0, 1, 0), 0.28)
    m.add(slab(outline, 0.25, 0.010, 1), "precast", STONE, at(0, 0, 0, (90, 0, 0)))
    for z in (1.45, 2.92):
        for x0, x1 in ((-HALF + 0.01, -0.58), (0.58, HALF - 0.01)) if with_door and z < 2.3 else ((-HALF + 0.01, HALF - 0.01),):
            m.box("rubber", SEAL, x0, x1, -0.02, 0.003, z - 0.008, z + 0.008, 0.0, 1, density=0.2)
    louvres(m, (1.35 if with_door else 0.0, 0.004, 3.60), (0, 1, 0), 1.2 if with_door else 2.4, 0.62, 9, "coat", CLAD)
    if not with_door:
        for x in (-1.2, 1.2):
            m.add(turned([(0, 1.03), (0.055, 1.012, 0.02), (0.084, 0.98, 0.02), (0.084, DEEP)], 18), "coat", CURB, at(x, 0.55, 0))
    m.box("coat", DARK_CLAD, -HALF, HALF, -0.01, 0.018, DEEP, 0.16, 0.003, 1, density=0.5)
    return m


def upper():
    m = Model("stop_upper", 1024)
    m.stands = False
    for z0, z1 in ((UNDER, SILL - 0.05), (TOPGLASS + 0.05, TOP - 0.02)):
        for k in range(3):
            x = -HALF + BAY * k / 3
            m.box("coat", CLAD, x + 0.006, x + BAY / 3 - 0.006, -0.10, 0.0, z0 + 0.006, z1 - 0.006, 0.006, 1)
        m.box("dark", SOOT, -HALF, HALF, -0.09, -0.03, z0, z1, 0.0, 1, density=0.2)
    flat_bar(m, -HALF, HALF, -0.10, SILL - 0.045, 0.075, 0.16)
    flat_bar(m, -HALF, HALF, -0.10, TOPGLASS - 0.03, 0.075, 0.16)
    xs = [-HALF + BAY * k / 3 for k in range(3)]
    upright(m, [xs[0] + 0.03, *xs[1:], HALF - 0.03], -0.11, SILL, TOPGLASS, 0.055, 0.12)
    for k, x in enumerate(xs):
        x0, x1 = x + 0.025, x + BAY / 3 - 0.025
        m.add(Raw([(x1, -0.12, SILL), (x0, -0.12, SILL), (x0, -0.12, TOPGLASS), (x1, -0.12, TOPGLASS)], [[0, 1, 2, 3]], [[(1, 0), (0, 0), (0, 1), (1, 1)]]),
              "paint", (0.30 + 0.2 * k, 0.4, 0.2 + 0.25 * k), node="window")
    # a blade over the glass keeps the high sun out
    m.add(hull([(x, y, z) for x in (-HALF, HALF) for y, z in ((-0.02, TOPGLASS + 0.11), (-0.02, TOPGLASS + 0.05), (0.62, TOPGLASS + 0.10), (0.62, TOPGLASS + 0.115))], 0.003, 1), "coat", CLAD)
    cap = [(-0.42, TOP - 0.10), (-0.42, TOP + 0.01, 0.01), (0.03, TOP + 0.03, 0.01), (0.03, TOP - 0.07)]
    m.add(sheet(cap, BAY, 0.004), "coat", CLAD, density=0.6)
    m.add(block(0.05, 0.12, TOP - UNDER - 0.03, 0.004, 1), "coat", CLAD, at(-HALF, -0.07, (TOP + UNDER) / 2), density=0.5)
    return m


def unit(m, x, y, z, turn=0.0):
    """An air conditioner on a roof."""
    with m.frame(at(x, y, z, (0, 0, turn))):
        m.box("coat", (0.62, 0.64, 0.63), -1.35, 1.35, -0.85, 0.85, 0.16, 1.30, 0.02)
        m.box("coat", (0.40, 0.41, 0.42), -1.42, 1.42, -0.92, 0.92, 0.0, 0.18, 0.01)
        for s in (-1, 1):
            louvres(m, (-0.62, s * 0.852, 0.74), (0, s, 0), 1.1, 0.8, 10, "coat", (0.58, 0.60, 0.59))
            m.box("coat", (0.55, 0.57, 0.56), 0.15, 1.25, s * 0.845, s * 0.862, 0.30, 1.18, 0.004, 1)
        for cx in (-0.65, 0.65):
            m.add(turned([(0.50, 0.0), (0.50, 0.14, 0.02), (0.44, 0.14, 0.02), (0.44, 0.0)], 24), "coat", (0.50, 0.52, 0.51), at(cx, 0, 1.30))
            m.add(slab(circle(0, 0, 0.44), 0.01, 0.0), "dark", SOOT, at(cx, 0, 1.31), density=0.3)
            for k in range(6):
                m.bar("zinc", ZINC, (cx - 0.44 * math.cos(k * math.pi / 6), -0.44 * math.sin(k * math.pi / 6), 1.44), (cx + 0.44 * math.cos(k * math.pi / 6), 0.44 * math.sin(k * math.pi / 6), 1.44), 0.012, 0.012, 0.0)


def flat_roof(m, x0, x1, y0, y1):
    """A pale membrane between the parapets, with a row of drains."""
    z = TOP - 0.42
    m.box("concrete", (0.80, 0.80, 0.78), x0, x1, y0, y1, z - 0.12, z, 0.0, 1)
    count = round((x1 - x0) / 2.0)
    for k in range(1, count):
        x = x0 + (x1 - x0) * k / count
        m.box("vinyl", (0.72, 0.72, 0.70), x - 0.05, x + 0.05, y0, y1, z - 0.002, z + 0.004, 0.0, 1, density=0.2)
    for s in (0.25, 0.75):
        m.add(turned([(0, 0.09), (0.07, 0.085, 0.02), (0.13, 0.0)], 14), "zinc", ZINC, at(x0 + (x1 - x0) * s, (y0 + y1) / 2, z), density=0.6)


def tower():
    """The roof over the head of the escalators, 16.9 by 14 m, and four corners."""
    m = Model("stop_tower", 1024)
    m.stands = False
    flat_roof(m, -8.35, 8.35, -6.9, 6.9)
    unit(m, -3.2, 2.2, TOP - 0.42)
    unit(m, 3.6, -1.6, TOP - 0.42, 90)
    m.box("coat", CLAD, 5.6, 7.0, 3.6, 5.0, TOP - 0.42, TOP + 0.18, 0.02)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.box("coat", CLAD, sx * 8.35, sx * 8.46, sy * 6.9, sy * 7.01, UNDER, TOP + 0.035, 0.006, 1)
    m.box("coat", CLAD, -8.4, 8.4, -6.9, 6.9, UNDER - 0.02, UNDER + 0.05, 0.0, 1)
    return m


def lobby():
    """The room where the walkway bends and enters the concourse, 8.4 by 5.4 m, on two columns. Zero is the concourse's wall."""
    m = Model("stop_lobby", 1024)
    m.stands = False
    flat_roof(m, -4.1, 4.1, 0.0, 5.3)
    unit(m, 1.6, 2.6, TOP - 0.42)
    m.box("coat", CEILING, -4.15, 4.15, 0.0, 5.35, UNDER - 0.02, UNDER + 0.05, 0.0, 1)
    for x in (-3.1, 3.1):
        m.box("coat", DARK_CLAD, x - 0.15, x + 0.15, 0.0, 5.2, UNDER - 0.42, UNDER - 0.01, 0.008, 1)
        m.add(turned([(0, UNDER - 0.40), (0.24, UNDER - 0.40), (0.24, -1.335 + DEEP)], 24), "precast", STONE, at(x, 4.6, 0))
        m.add(turned([(0.252, 0.10), (0.252, -1.335 + DEEP)], 24), "hazard", (1, 1, 1), at(x, 4.6, 0), density=0.6)
        m.box("coat", CLAD, x + math.copysign(1.0, x), x + math.copysign(1.11, x), 5.3, 5.41, UNDER, TOP + 0.035, 0.006, 1)
    strip_light(m, 0.0, 2.6, UNDER - 0.02, 2.4)
    return m


def bridge():
    """x runs along the walkway, which is 19 m long and 5.3 m wide and hangs free between its ends."""
    m = Model("stop_bridge", 1024)
    m.stands = False
    long, half, top = 9.5, 2.62, 7.30
    m.box("precast", STONE, -long, long, -half + 0.12, half - 0.12, LEVEL - 0.16, LEVEL, 0.0, 1)
    soffit(m, -long, long, -half + 0.10, half - 0.10, 7.00, 1.58, 1.30)
    m.box("coat", MEMBRANE, -long, long, -half, half, 7.04, top, 0.012, 2)
    m.box("coat", CLAD, -long, long, -half + 0.05, half - 0.05, LEVEL - 0.62, LEVEL - 0.54, 0.006, 1)
    count = 12
    xs = [-long + 2 * long * k / count for k in range(count + 1)]
    for s in (-1, 1):
        m.box("coat", CLAD, -long, long, s * (half - 0.12), s * (half + 0.02), LEVEL - 0.66, LEVEL + 0.14, 0.010, 2)
        m.box("coat", CLAD, -long, long, s * (half - 0.10), s * (half + 0.05), 6.94, 7.34, 0.010, 2)
        for x in xs:
            m.box("coat", FRAME, x - 0.035, x + 0.035, s * (half - 0.13), s * (half - 0.01), LEVEL + 0.13, 6.95, 0.004, 1, density=0.6)
        m.box("coat", FRAME, -long, long, s * (half - 0.11), s * (half - 0.03), LEVEL + 1.02, LEVEL + 1.07, 0.003, 1, density=0.5)
        for x0, x1 in zip(xs, xs[1:]):
            m.add(slab(rectangle(x0 + 0.03, LEVEL + 0.13, x1 - 0.03, 6.95), 0.010, 0.0), "coat", (0, 0, 0), at(0, s * (half - 0.07) + 0.005, 0, (90, 0, 0)), node="glass")
        m.pipe("steel", STEEL, [(-long, s * (half - 0.22), LEVEL + 0.92), (long, s * (half - 0.22), LEVEL + 0.92)], 0.020, 10)
        for x in xs[1:-1:2]:
            m.pipe("steel", STEEL, [(x, s * (half - 0.22), LEVEL + 0.92), (x, s * (half - 0.12), LEVEL + 0.86)], 0.010, 6)
    for k in range(6):
        strip_light(m, -long + 2 * long * (k + 0.5) / 6, 0.0, 7.00, 2.4)
    return m


# ---- the platform at the satellite ----

LANES = (6.50, 13.35)
PARAPET = (13.35, 13.62)
FOOT = -5.6


def outer_wall(m, y, z0, wide=SECTION, inner=False):
    """Precast panels down into the ground under the edge of the road, with the parapet and its railing on top."""
    half, sign_ = wide / 2, -1 if inner else 1
    lo, hi = sorted((y - sign_ * 0.27, y))
    for z, z1 in ((FOOT, -2.42), (-2.42, -0.62)):
        for k in range(2):
            x = -half + half * k
            # wide bevels, so that the joints still read as lines from the ramp
            m.box("precast", STONE, x + 0.006, x + half - 0.006, lo, hi, z + 0.006, z1 - 0.006, 0.018, 1)
            if inner:
                continue
            # broad and deep, because fine ribs break up in the simpler versions for the distance
            ribs = [x + 0.24 + (half - 0.48) * (i + 0.5) / 5 for i in range(5)]
            m.add(block((half - 0.48) / 10, 0.12, z1 - z - 0.44, 0.014, 1), "precast", STONE, copies=[at(r, hi, (z + z1) / 2) for r in ribs], density=0.5)
    m.box("rubber", SEAL, -half, half, lo + 0.04, hi - 0.03, FOOT, -0.6, 0.0, 1, density=0.2)
    out = hi if sign_ > 0 else lo
    m.box("precast", STONE, -half + 0.004, half - 0.004, lo - (0 if sign_ > 0 else 0.07), hi + (0.07 if sign_ > 0 else 0), -0.61, 0.62, 0.018, 2)
    middle = (lo + hi) / 2 + sign_ * 0.03
    posts = [-half + wide * (k + 0.5) / 4 for k in range(4)]
    for x in posts:
        m.pipe("zinc", ZINC, [(x, middle, 0.60), (x, middle, 1.10)], 0.021, 10)
        m.box("zinc", ZINC, x - 0.06, x + 0.06, middle - 0.06, middle + 0.06, 0.612, 0.628, 0.002, 1, density=0.5)
    for z in (0.86, 1.10):
        m.pipe("zinc", ZINC, [(-half, middle, z), (half, middle, z)], 0.021, 10)
    # water runs out through the parapet
    m.box("dark", SOOT, -0.16, 0.16, out + sign_ * 0.066, out + sign_ * 0.072, -0.06, 0.03, 0.0, 1, density=0.3)


def roadway(m, y0, y1, wide=SECTION):
    """Two lanes of concrete with joints and a broken white line between them."""
    half = wide / 2
    m.box("concrete", (0.64, 0.635, 0.61), -half, half, y0, y1, -0.60, 0.0, 0.0, 1)
    for x in (-half + 0.004, 0.0):
        m.box("rubber", SEAL, x - 0.006, x + 0.006, y0, y1, -0.01, 0.0015, 0.0, 1, density=0.2)
    m.box("vinyl", (0.86, 0.86, 0.84), -2.28, 2.28, 9.95, 10.10, -0.01, 0.003, 0.0, 1, density=0.4)
    m.box("vinyl", (0.86, 0.86, 0.84), -half, half, y1 - 0.50, y1 - 0.35, -0.01, 0.003, 0.0, 1, density=0.4)


def deck():
    m = Model("dock_deck", 1024)
    m.stands = False
    half = SECTION / 2
    roadway(m, *LANES)
    m.box("concrete", (0.60, 0.595, 0.575), -half, half, 0.0, LANES[0] - 0.10, -0.60, -0.02, 0.0, 1)
    with m.frame(at(0, 0, 0)):
        m.box("concrete", PAVING, -half, half, 0.0, LANES[0] - 0.80, -0.02, FLOOR, 0.0, 1)
        for k in range(5):
            x = -half + SECTION * (k + 0.5) / 5
            m.box("rubber", SEAL, x - 0.006, x + 0.006, 0.0, LANES[0] - 0.80, FLOOR - 0.01, FLOOR + 0.0025, 0.0, 1, density=0.2)
        for y in (1.9, 3.8):
            m.box("rubber", SEAL, -half, half, y - 0.006, y + 0.006, FLOOR - 0.01, FLOOR + 0.0025, 0.0, 1, density=0.2)
        m.box("tread", CURB, -half, half, LANES[0] - 0.80, LANES[0] - 0.20, -0.02, FLOOR + 0.005, 0.0, 1)
        m.box("coat", CURB, -half, half, LANES[0] - 0.20, LANES[0], -0.10, FLOOR, 0.025, 2)
    outer_wall(m, PARAPET[1], 0.0)
    # the beams under the deck and the columns that carry them
    m.box("concrete", (0.60, 0.595, 0.575), -0.25, 0.25, 0.0, LANES[1], -1.15, -0.58, 0.01, 1)
    return m


def ramp():
    m = Model("dock_ramp", 1024)
    m.stands = False
    roadway(m, 6.10, LANES[1])
    m.box("vinyl", (0.86, 0.86, 0.84), -SECTION / 2, SECTION / 2, 6.45, 6.60, -0.01, 0.003, 0.0, 1, density=0.4)
    outer_wall(m, PARAPET[1], 0.0)
    outer_wall(m, 5.84, 0.0, inner=True)
    return m


def canopy():
    """A metal roof on tapered beams that starts at the wall and reaches 1.9 m over the bus lane, rising a little on its way out."""
    m = Model("dock_canopy", 1024)
    m.stands = False
    half, z0, z1, out = SECTION / 2, 3.95, 4.45, 8.40
    slope = (z1 - z0) / out
    tilt = math.degrees(math.atan(slope))
    with m.frame(at(0, 0, z0, (tilt, 0, 0))):
        long = out / math.cos(math.radians(tilt))
        soffit(m, -half, half, 0.05, long - 0.12, 0.10, 1.29, 1.65)
        roofing(m, -half, half, 0.05, long - 0.12, 0.14, 0.30, 0.455)
        m.box("coat", CLAD, -half + 0.004, half - 0.004, long - 0.12, long, 0.02, 0.42, 0.012, 2)
        for x in (-2.4, 0.4, 3.0):
            strip_light(m, x, 5.55, 0.10, 1.5)
        strip_light(m, 0.0, 2.2, 0.10, 3.4)
    # the beam is deep over the column and thin at its ends
    beam = polygon((0.05, z0 + 0.10), (0.05, z0 - 0.12), (4.35, z0 + 4.35 * slope - 0.42), (4.85, z0 + 4.85 * slope - 0.42), (8.15, z0 + 8.15 * slope - 0.04), (8.15, z0 + 8.15 * slope + 0.10))
    m.add(slab(beam, 0.16, 0.008, 1), "coat", (0.86, 0.87, 0.87), seen(-half - 0.08))
    column(m, -half, 4.60, FLOOR, z0 + 4.6 * slope - 0.38, 0.13)
    # rain runs down inside the column
    m.box("zinc", ZINC, -half - 0.13, -half + 0.13, 4.70, 4.78, FLOOR + 0.02, FLOOR + 0.30, 0.004, 1, density=0.5)
    return m


def front(name, doors=False):
    """Glass doors and panes set before the satellite's wall. Its floor lies at 4.10 m, which the pictures of the room behind the glass count on."""
    m = Model(name, 1024)
    m.stands = False
    half, z0, high, y = SECTION / 2, LEVEL, LEVEL + 3.72, 0.20
    def pane(x0, x1, low, up, seed, deep=y):
        m.add(Raw([(x1, deep, low), (x0, deep, low), (x0, deep, up), (x1, deep, up)], [[0, 1, 2, 3]], [[(1, 0), (0, 0), (0, 1), (1, 1)]]),
              "paint", ((seed * 0.37) % 0.8, (seed * 0.61) % 1.0, (seed * 0.83) % 1.0), node="window")
    m.box("coat", CLAD, -half + 0.004, half - 0.004, 0.0, 0.34, high, high + 0.36, 0.010, 2)
    flat_bar(m, -half, half, y, high - 0.07, 0.09, 0.14)
    head = z0 + HEAD - FLOOR
    if doors:
        edges = [-half, -HALF - 0.005, HALF + 0.005, half]
        xs = [-half + 0.03, -HALF + 0.055, -0.46, 0.46, HALF - 0.055, half - 0.03]
        upright(m, xs, y, z0, high - 0.05, 0.07)
        m.box("alloy", (0.70, 0.71, 0.72), -3.06, 3.06, y + 0.045, y + 0.17, head - 0.01, head + 0.17, 0.008, 2)
        flat_bar(m, -half, half, y, head, 0.14)
        for x0, x1 in DOORS:
            m.box("alloy", (0.55, 0.56, 0.56), x0, x1, 0.05, y + 0.16, z0 - 0.005, z0 + 0.006, 0.002, 1, density=0.5)
            m.box("plastic", BLACK, (x0 + x1) / 2 - 0.10, (x0 + x1) / 2 + 0.10, y + 0.165, y + 0.20, head + 0.05, head + 0.10, 0.008)
            pane(x0, x1, z0, head, 3 + x0, 0.03)
        for k, (x0, x1) in enumerate(((edges[0] + 0.06, edges[1] + 0.02), (-0.43, 0.43), (edges[2] - 0.02, edges[3] - 0.06))):
            pane(x0, x1, z0 + 0.10, head, k + 1)
            flat_bar(m, x0, x1, y, z0, 0.12)
        for k in range(5):
            x0, x1 = xs[k] + 0.03, xs[k + 1] - 0.03
            pane(x0, x1, head + 0.13, high - 0.05, k + 6)
        m.label("door_hands", (0.0, y + 0.004, z0 + 1.35), (0, 1, 0), 0.20)
    else:
        count = 5
        xs = [-half + SECTION * k / count for k in range(count + 1)]
        upright(m, [xs[0] + 0.03, *xs[1:-1], xs[-1] - 0.03], y, z0, high - 0.05)
        flat_bar(m, -half, half, y, z0, 0.12)
        flat_bar(m, -half, half, y, head + 0.06, 0.07)
        for k, (x0, x1) in enumerate(zip(xs, xs[1:])):
            pane(x0 + 0.02, x1 - 0.02, z0 + 0.10, head + 0.08, k + 1)
            pane(x0 + 0.02, x1 - 0.02, head + 0.11, high - 0.05, k + 11)
    return m


def dock_end():
    """The end of the raised platform, 5.84 m wide: a wall down to the ground and a railing. y looks away from the platform."""
    m = Model("dock_end", 512)
    m.stands = False
    half = 2.92
    for k in range(2):
        x = -half + half * k
        m.box("precast", STONE, x + 0.008, x + half - 0.008, -0.20, 0.0, FOOT, -0.62, 0.010, 1)
    m.box("precast", STONE, -half + 0.004, half - 0.004, -0.22, 0.05, -0.61, FLOOR + 0.12, 0.012, 2)
    posts = [-half + 0.12 + (2 * half - 0.24) * k / 4 for k in range(5)]
    for x in posts:
        m.pipe("steel", STEEL, [(x, -0.085, FLOOR + 0.11), (x, -0.085, FLOOR + 1.10)], 0.024, 12)
    m.pipe("steel", STEEL, [(posts[0], -0.085, FLOOR + 1.10), (posts[-1], -0.085, FLOOR + 1.10)], 0.026, 12)
    for x0, x1 in zip(posts, posts[1:]):
        m.add(slab(rectangle(x0 + 0.05, FLOOR + 0.20, x1 - 0.05, FLOOR + 1.02), 0.010, 0.0), "coat", (0, 0, 0), at(0, -0.080, 0, (90, 0, 0)), node="glass")
    return m


def queue():
    """A partition that parts those who come from those who go: 3 m of glass between steel posts."""
    m = Model("dock_queue", 512)
    for x in (-1.5, 0.0, 1.5):
        m.box("steel", STEEL, x - 0.03, x + 0.03, -0.03, 0.03, 0.0, 1.22, 0.004)
        m.add(turned([(0, 0.014), (0.09, 0.012, 0.004), (0.095, 0)], 18), "steel", STEEL, at(x, 0, 0), density=0.6)
    for s in (-0.75, 0.75):
        glass(m, s - 0.71, s + 0.71, 0.0, 0.16, 1.14)
    m.box("steel", STEEL, -1.53, 1.53, -0.025, 0.025, 1.20, 1.24, 0.006)
    return m


def charger():
    """A cabinet that charges a bus, with its cable hung over a hook. y looks at the lane."""
    m = Model("dock_charger", 512)
    m.box("coat", (0.86, 0.87, 0.87), -0.42, 0.42, -0.14, 0.36, 0.08, 2.05, 0.03, 3)
    m.box("coat", DARK_CLAD, -0.40, 0.40, -0.12, 0.34, 0.0, 0.09, 0.006)
    m.box("coat", DARK_CLAD, -0.421, 0.421, 0.352, 0.366, 1.02, 1.82, 0.004, 1)
    m.box("screen", (0.25, 0.75, 0.95), -0.17, 0.17, 0.360, 0.371, 1.42, 1.66, 0.002, 1)
    lamp(m, (0.0, 0.36, 1.93), (0, 1, 0), 0.60, 0.035, "light", (0.25, 0.95, 0.45))
    m.label("electric", (0.0, 0.3675, 1.18), (0, 1, 0), 0.50)
    louvres(m, (0.0, 0.362, 0.42), (0, 1, 0), 0.60, 0.40, 8, "coat", (0.80, 0.81, 0.81))
    m.add(turned([(0, 0.10), (0.05, 0.09, 0.01), (0.06, 0)], 14), "plastic", BLACK, facing((0.30, 0.36, 0.90), (0, 1, 0)))
    m.pipe("rubber", HAND, [(0.30, 0.45, 0.90), (0.32, 0.54, 0.80, 0.08), (0.36, 0.52, 0.25, 0.12), (0.47, 0.30, 0.22, 0.12), (0.49, 0.10, 0.80, 0.10), (0.46, 0.05, 1.45)], 0.021, 10)
    for x in (-0.62, 0.62):
        m.add(turned([(0, 0.98), (0.05, 0.965, 0.02), (0.07, 0.94, 0.02), (0.07, 0)], 16), "coat", CURB, at(x, 0.25, 0))
    return m


def cap():
    """Closes the canopy and the paving where the bays of the hall end. It looks the same from both sides."""
    m = Model("stop_cap", 256)
    m.stands = False
    m.box("coat", CLAD, -0.05, 0.05, WALL, OVER, CEIL - 0.05, ROOF + 0.12, 0.012, 2)
    m.box("concrete", PAVING, -0.04, 0.04, WALL, EDGE - 0.02, DEEP, FLOOR + 0.004, 0.012, 2)
    column(m, 0.0, 9.30, FLOOR, CEIL + 0.02)
    return m


def sign(name, text):
    """A dark board on the edge of a canopy."""
    m = Model(name, 256)
    m.stands = False
    m.box("coat", (0.030, 0.033, 0.036), -2.1, 2.1, 0.0, 0.05, -0.20, 0.20, 0.010, 2)
    m.label(text, (0.0, 0.0515, 0.0), (0, 1, 0), 3.9)
    return m
