"""The outside wall of concourses A, B and C in bays of 30 feet: closed concrete panels, dark windows in groups, and an open ramp level below.

Heights, bays and windows are measured in the laser scan and in an aerial photo; doors and what stands under the upper floor are generic.
x runs along the wall, y looks out of it and z is up. Zero is the middle of a piece on the line of the wall, at ramp height.

wall_window  the upper floor with a window between two pillars
wall_panel   the upper floor without a window, with a rain pipe
wall_end     ten feet of the upper floor, for what is left over at the ends
wall_full    ten feet of closed wall from the ground up, for the blocks where the jet bridges dock
wall_door    the same with a door
bay_doors, bay_hall, bay_plant, bay_store  the ramp level under one bay of the upper floor, each with the column at its left end
bay_first, bay_last  ten feet of the ramp level at both ends of a wall, closed towards the side
"""
import random

from bench import AROUND, Matrix, Model, Raw, hull, loft
from cart import duffel, suitcase
from fittings import *  # noqa: F403

BAY = 9.144
HALF = BAY / 2
SHORT = 3.048
UNDER, SILL, HEAD, TOP = 3.05, 4.25, 7.10, 9.30
GAP = 0.010
THICK = 0.30
PILLAR = 0.40
# the ramp level goes this far back, and its ceiling lies this high between the ribs
ROOM = 4.60
CEILING = UNDER + 0.55
INSIDE = 6.0  # halls on both sides of a concourse must fit back to back
DEEP = -0.80  # the ramp is not quite level, so everything that stands on it goes on below it

CONCRETE = (0.84, 0.83, 0.80)
WHITE_WALL = (1.0, 1.0, 1.0)  # the game gives every copy of a wall piece its own colour
BRONZE = (0.105, 0.098, 0.090)
SEAL = (0.22, 0.22, 0.215)
CAP = (0.74, 0.75, 0.76)
BLOCKS = (0.70, 0.69, 0.665)
CEILING_GREY = (0.60, 0.595, 0.58)
FRAME = (0.36, 0.38, 0.40)
DOOR = (0.47, 0.50, 0.53)
SAFETY = (0.95, 0.60, 0.03)
CABINET = (0.62, 0.64, 0.63)
LIT = (0.96, 0.98, 1.0)


def build():
    return [window(), panel(), end(), full(), door_wall(), doors(), hall(), plant(), store(), first(), last()]


def upright(y):
    """The place of a slab whose outline is seen from the front (x, z). Its face lies at y, its body behind it."""
    return Matrix(((1, 0, 0, 0), (0, 0, -1, y), (0, 1, 0, 0), (0, 0, 0, 1)))


def rows(m, wide, marks, columns=1):
    """Concrete panels one above the other between these heights, with sealed joints."""
    step = wide / columns
    rng = random.Random(round(wide * 100) + len(marks) * 7 + columns + round(marks[0] * 10))
    for low, high in zip(marks, marks[1:]):
        for c in range(columns):
            x = -wide / 2 + step * c
            m.box("precast", tone(rng), x + GAP, x + step - GAP, -THICK, 0, low + GAP, high - GAP, 0.014)
    for z in marks[1:-1]:
        joint(m, -wide / 2, wide / 2, z - 0.03, z + 0.03)
    for c in range(1, columns):
        x = -wide / 2 + step * c
        joint(m, x - 0.03, x + 0.03, marks[0], marks[-1])


def tone(rng):
    """No two panels came out of the mould in quite the same grey."""
    grey = 1 - 0.06 * rng.random()
    return tuple(c * grey for c in WHITE_WALL)


def joint(m, x0, x1, z0, z1):
    m.box("rubber", SEAL, x0, x1, -0.05, -0.022, z0, z1, 0.0, 1, density=0.25)


def sides(m, wide, low, high):
    """Half of the joints to the pieces on both sides."""
    for s in (-1, 1):
        joint(m, s * wide / 2, s * (wide / 2 - 0.03), low, high)


def coping(m, wide):
    """The metal cap of the parapet, folded over it, with a cover on every joint."""
    cap = [(-0.40, TOP - 0.12), (-0.40, TOP + 0.012, 0.01), (0.045, TOP + 0.040, 0.01), (0.045, TOP - 0.075, 0.004), (0.028, TOP - 0.092)]
    m.add(sheet(cap, wide, 0.004), "coat", CAP, density=0.6)
    over = [(y + (0.005 if y > 0 else -0.005 if k < 2 else 0), z + (0.005 if 0 < k < 3 else 0), *r) for k, (y, z, *r) in enumerate(cap)]
    count = round(wide / SHORT)
    m.add(sheet(over, 0.12, 0.004), "coat", CAP, copies=[at(-wide / 2 + wide * (k + 0.5) / count) for k in range(count)], density=0.6)


def upper(m, wide):
    """What every piece of the upper floor has: the conduit along its foot and the cap on top."""
    coping(m, wide)
    m.pipe("zinc", ZINC, [(-wide / 2, 0.028, UNDER + 0.20), (wide / 2, 0.028, UNDER + 0.20)], 0.014, 6)
    clamps = max(1, round(wide / 1.5))
    m.add(block(0.022, 0.05, 0.07, 0.003, 1), "zinc", ZINC, copies=[at(-wide / 2 + wide * (k + 0.5) / clamps, 0.026, UNDER + 0.20) for k in range(clamps)],
          density=0.4)


def flood(m, x, z):
    """A lamp on the wall that lights the ramp."""
    m.add(block(0.16, 0.05, 0.16, 0.006, 1), "coat", BRONZE, at(x, 0.025, z), density=0.5)
    m.add(hull([(a, b, c) for a in (-0.19, 0.19) for b, c in ((0.05, 0.12), (0.05, -0.10), (0.22, 0.10), (0.27, 0.04), (0.20, -0.06))], 0.012),
          "coat", BRONZE, at(x, 0, z))
    m.add(slab(rounded(rectangle(-0.155, -0.075, 0.155, 0.075), 0.012), 0.006, 0.002, 1), "lamp", (0.95, 0.95, 0.90),
          facing((x, 0.125, z - 0.085), (0, 0.26, -1), (0, 1, 0)), density=0.6)
    m.pipe("zinc", ZINC, [(x, 0.028, z - 0.08), (x, 0.028, UNDER + 0.20)], 0.012, 6)


# ---- the upper floor ----

def window():
    m = Model("wall_window", 1024)
    m.stands = False
    rows(m, BAY, (UNDER, SILL))
    rows(m, BAY, (HEAD, TOP))
    joint(m, -HALF, HALF, SILL - 0.02, SILL + 0.02)
    joint(m, -HALF, HALF, HEAD - 0.02, HEAD + 0.02)
    for s in (-1, 1):
        m.box("precast", tone(random.Random(3 + s)), s * (HALF - GAP), s * (HALF - PILLAR), -THICK, 0, SILL + GAP, HEAD - GAP, 0.014)
    sides(m, BAY, UNDER, TOP)
    upper(m, BAY)
    flood(m, 0.0, UNDER + 0.72)
    left, right, count = -HALF + PILLAR, HALF - PILLAR, 6
    step = (right - left) / count
    front, back = -0.115, -0.245
    for z0, z1 in ((SILL, SILL + 0.075), (HEAD - 0.070, HEAD)):
        m.box("coat", BRONZE, left, right, back, front, z0, z1, 0.004, 1, density=0.6)
    posts = [left + 0.032] + [left + step * k for k in range(1, count)] + [right - 0.032]
    m.add(block(0.064, front - back, HEAD - SILL - 0.145, 0.004, 1), "coat", BRONZE,
          copies=[at(x, (front + back) / 2, (SILL + HEAD) / 2 + 0.0025) for x in posts], density=0.7)
    # the pressure plates that hold the panes stand out a little
    m.add(block(0.050, 0.018, HEAD - SILL - 0.15, 0.003, 1), "coat", BRONZE, copies=[at(x, front + 0.008, (SILL + HEAD) / 2) for x in posts], density=0.5)
    m.add(sheet([(back, SILL + 0.060), (front - 0.02, SILL + 0.060), (0.034, SILL + 0.030, 0.004), (0.034, SILL - 0.030)], right - left, 0.003),
          "coat", BRONZE, density=0.6)
    # each pane hangs a little differently, which its colour tells the shader
    rng = random.Random(5)
    for k in range(count):
        x0, x1, y = left + step * k + 0.030, left + step * (k + 1) - 0.030, -0.170
        z0, z1 = SILL + 0.070, HEAD - 0.068
        pane = Raw([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], [[0, 1, 2, 3]], [[(1, 0), (0, 0), (0, 1), (1, 1)]])
        m.add(pane, "paint", (rng.random(), rng.random(), rng.random()), node="window")
    return m


def panel():
    m = Model("wall_panel", 1024)
    m.stands = False
    rows(m, BAY, (UNDER, SILL))
    rows(m, BAY, (SILL, HEAD), 2)
    rows(m, BAY, (HEAD, TOP))
    for z in (SILL, HEAD):
        joint(m, -HALF, HALF, z - 0.03, z + 0.03)
    sides(m, BAY, UNDER, TOP)
    upper(m, BAY)
    rain_pipe(m, 3.62)
    return m


def rain_pipe(m, x):
    """An outlet in the parapet, the box that catches its water, and the pipe down under the floor."""
    z = TOP - 0.72
    m.box("dark", SOOT, x - 0.15, x + 0.15, -0.01, 0.002, z + 0.16, z + 0.27, 0.0, 1, density=0.3)
    m.add(hull([(x + a, b, c) for a, b, c in ((-0.19, 0, z + 0.14), (0.19, 0, z + 0.14), (-0.19, 0.20, z + 0.14), (0.19, 0.20, z + 0.14), (-0.19, 0, z - 0.04),
                                              (0.19, 0, z - 0.04), (-0.19, 0.20, z - 0.04), (0.19, 0.20, z - 0.04), (-0.07, 0.01, z - 0.22),
                                              (0.07, 0.01, z - 0.22), (-0.07, 0.15, z - 0.22), (0.07, 0.15, z - 0.22))], 0.008), "coat", CAP)
    m.add(slab(rectangle(x - 0.205, -0.004, x + 0.205, 0.215), 0.03, 0.006, 1), "coat", CAP, at(0, 0, z + 0.125))
    m.pipe("coat", CAP, [(x, 0.085, z - 0.20), (x, 0.085, UNDER - 0.10, 0.12), (x, -0.55, UNDER - 0.16)], 0.056, 12)
    for h in (z - 0.9, z - 2.6, z - 4.3):
        m.add(turned([(0.058, 0.02), (0.063, 0.02), (0.063, -0.02), (0.058, -0.02)], 12), "zinc", ZINC, at(x, 0.085, h), density=0.4)
        m.box("zinc", ZINC, x - 0.085, x + 0.085, 0.0, 0.028, h - 0.02, h + 0.02, 0.003, 1, density=0.4)


def end():
    m = Model("wall_end", 512)
    m.stands = False
    rows(m, SHORT, (UNDER, SILL, HEAD, TOP))
    sides(m, SHORT, UNDER, TOP)
    upper(m, SHORT)
    return m


# ---- closed wall from the ground up ----

def full():
    m = Model("wall_full", 512)
    rows(m, SHORT, (DEEP, UNDER, SILL, HEAD, TOP))
    sides(m, SHORT, DEEP, TOP)
    coping(m, SHORT)
    return m


def door_wall():
    m = Model("wall_door", 1024)
    hole = rectangle(-0.60, DEEP - 1, 0.60, 2.24)
    low = rectangle(-SHORT / 2 + GAP, DEEP, SHORT / 2 - GAP, UNDER - GAP).difference(hole)
    m.add(slab(low, THICK, 0.014), "precast", tone(random.Random(9)), upright(0.0))
    rows(m, SHORT, (UNDER, SILL, HEAD, TOP))
    joint(m, -SHORT / 2, SHORT / 2, UNDER - 0.03, UNDER + 0.03)
    sides(m, SHORT, DEEP, TOP)
    coping(m, SHORT)
    m.box("concrete", BLOCKS, -0.75, 0.75, -0.30, 0.55, DEEP, 0.045, 0.012)
    door(m, 0.0, -0.05, 0.05, wide=1.02, high=2.13)
    flood(m, 0.0, 2.62)
    m.label("staff_only", (0.0, -0.092, 1.62), (0, 1, 0), 0.30)
    # a card reader with its small light
    m.box("plastic", BLACK, -0.86, -0.77, 0.0, 0.03, 1.10, 1.26, 0.006)
    m.box("red", (0.9, 0.05, 0.03), -0.822, -0.808, 0.028, 0.032, 1.225, 1.24, 0.001, 1, density=0.3)
    for s in (-1, 1):
        bollard(m, s * 1.02, 0.42)
    return m


def bollard(m, x, y, high=1.05, z=0.0):
    """A steel post filled with concrete."""
    m.add(turned([(0, high + 0.03), (0.055, high + 0.012, 0.02), (0.084, high - 0.02, 0.02), (0.084, high * 0.80)], 18), "coat", SAFETY, at(x, y, z))
    m.add(turned([(0.084, high * 0.80), (0.084, high * 0.68)], 18), "coat", BLACK, at(x, y, z), density=0.4)
    m.add(turned([(0.084, high * 0.68), (0.084, DEEP)], 18), "coat", SAFETY, at(x, y, z))


def door(m, x, y, z, wide=0.96, high=2.10, color=DOOR):
    """A steel door in its frame. The wall's face is at y; the door stands on z."""
    left, right = x - wide / 2, x + wide / 2
    frame = rectangle(left - 0.055, z, right + 0.055, z + high + 0.055).difference(rectangle(left, z - 1, right, z + high))
    m.add(slab(frame, 0.13, 0.004, 1), "coat", FRAME, upright(y + 0.014))
    m.box("coat", color, left + 0.003, right - 0.003, y - 0.095, y - 0.048, z + 0.012, z + high - 0.004, 0.004, 1)
    m.box("steel", STEEL, left + 0.04, right - 0.04, y - 0.049, y - 0.046, z + 0.03, z + 0.30, 0.001, 1, density=0.6)
    # a narrow pane with wire in it, and the lever
    m.add(slab(rounded(rectangle(right - 0.27, z + 1.25, right - 0.13, z + 1.85), 0.01), 0.004, 0.001, 1), "coat", FRAME, upright(y - 0.044), density=0.5)
    m.add(slab(rectangle(right - 0.25, z + 1.27, right - 0.15, z + 1.83), 0.002, 0.0), "chrome", (0.10, 0.12, 0.13), upright(y - 0.0425), density=0.5)
    m.box("zinc", ZINC, left + 0.05, left + 0.11, y - 0.05, y - 0.040, z + 0.95, z + 1.17, 0.004, 1, density=0.6)
    m.pipe("zinc", ZINC, [(left + 0.08, y - 0.045, z + 1.05), (left + 0.08, y + 0.012, z + 1.05, 0.012), (left + 0.20, y + 0.012, z + 1.05)], 0.010, 8)
    for h in (0.22, 1.05, 1.88):
        m.pipe("zinc", ZINC, [(right + 0.004, y - 0.040, z + h - 0.055), (right + 0.004, y - 0.040, z + h + 0.055)], 0.008, 6)
    m.box("coat", GREY, left + 0.12, left + 0.40, y - 0.050, y + 0.005, z + high - 0.10, z + high - 0.035, 0.006)
    m.box("alloy", STEEL, left, right, y - 0.13, y + 0.02, z - 0.01, z + 0.012, 0.003, 1, density=0.5)


# ---- the ramp level ----

def recess(m, wide=BAY, column=True, closed=0):
    """What every bay has: the ceiling with its ribs, the slab, the column, lamps and pipes. `closed` is the side with a wall across."""
    half = wide / 2
    m.box("concrete", CEILING_GREY, -half, half, -ROOM, -THICK, CEILING, CEILING + 0.10, 0.0, 1)
    ribs = round(wide / 1.524)
    rib = loft([[(-0.10, y, CEILING + 0.01), (-0.075, y, CEILING - 0.42), (0.075, y, CEILING - 0.42), (0.10, y, CEILING + 0.01)] for y in (-ROOM, -0.62)], 0.012, 1)
    m.add(rib, "concrete", CEILING_GREY, copies=[at(-half + wide * (k + 0.5) / ribs) for k in range(ribs)])
    # the beam behind the upper wall's foot
    m.box("concrete", CEILING_GREY, -half, half, -0.66, -THICK + 0.02, UNDER + 0.04, CEILING, 0.0, 1)
    m.box("concrete", BLOCKS, -half, half, -ROOM - 0.02, -0.70, DEEP, 0.045, 0.0 if wide == BAY else 0.0, 1)
    if column:
        x = -half
        m.add(slab(rounded(rectangle(x - 0.305, -0.64, x + 0.305, -0.03), 0.03, 0.0), UNDER + 0.09 - DEEP, 0.0), "precast", WHITE_WALL, at(0, 0, DEEP))
        guard = rounded(rectangle(x - 0.318, -0.653, x + 0.318, -0.017), 0.04, 0.0)
        m.add(slab(guard, 1.15 - DEEP, 0.004, 1), "hazard", (1, 1, 1), at(0, 0, DEEP))
    if closed:
        m.box("concrete", BLOCKS, closed * half, closed * (half - 0.20), -ROOM, -0.02, DEEP, CEILING + 0.05, 0.012)
    pipes(m, half)
    lamps = [(-wide / 4, -1.75), (wide / 4, -1.75), (-wide / 4, -3.55), (wide / 4, -3.55)] if wide == BAY else [(0.0, -1.75), (0.0, -3.55)]
    for x, y in lamps:
        tube_light(m, x, y, CEILING - 0.46)
    neighbours(m, half, closed)


def tube_light(m, x, y, z):
    """A closed lamp with two tubes, hung from the ribs."""
    m.add(block(1.26, 0.17, 0.05, 0.014, 2), "plastic", (0.72, 0.73, 0.73), at(x, y, z), density=0.6)
    m.add(block(1.20, 0.14, 0.05, 0.020, 2), "light", LIT, at(x, y, z - 0.035), density=0.4)
    for s in (-1, 1):
        m.pipe("zinc", ZINC, [(x + s * 0.45, y, z), (x + s * 0.45, y, CEILING)], 0.005, 5)


def pipes(m, half):
    """Water for the sprinklers, and conduits on a rack, running on from bay to bay."""
    z = CEILING - 0.56
    m.pipe("coat", (0.60, 0.05, 0.035), [(-half, -2.65, z), (half, -2.65, z)], 0.057, 12)
    count = max(1, round(half * 2 / 3.0))
    spots = [-half + 2 * half * (k + 0.5) / count for k in range(count)]
    m.add(turned([(0.058, 0.05), (0.072, 0.05, 0.005), (0.072, -0.05, 0.005), (0.058, -0.05)], 12), "coat", (0.52, 0.05, 0.035),
          copies=[at(x, -2.65, z, (0, 90, 0)) for x in spots], density=0.4)
    for x in spots:
        m.pipe("coat", (0.60, 0.05, 0.035), [(x + 0.4, -2.65, z), (x + 0.4, -2.65, z - 0.13)], 0.014, 6)
        m.add(turned([(0, 0.0), (0.022, 0.0), (0.030, 0.012), (0.0, 0.02)], 8), "zinc", ZINC, at(x + 0.4, -2.65, z - 0.16), density=0.4)
        m.pipe("zinc", ZINC, [(x, -2.65, z + 0.05), (x, -2.65, CEILING)], 0.006, 5)
    for k, (y, radius) in enumerate(((-4.12, 0.024), (-4.04, 0.017), (-3.98, 0.017), (-3.91, 0.024))):
        m.pipe("zinc", ZINC, [(-half, y, z + 0.09 + radius), (half, y, z + 0.09 + radius)], radius, 8)
    m.add(block(0.04, 0.36, 0.04, 0.004, 1), "zinc", ZINC, copies=[at(x, -4.01, z + 0.07) for x in spots], density=0.4)
    for x in spots:
        for y in (-4.16, -3.86):
            m.pipe("zinc", ZINC, [(x, y, z + 0.07), (x, y, CEILING)], 0.005, 5)


def neighbours(m, half, closed):
    """The upper floor and the bays on both sides, which keep the daylight out."""
    def hide(x0, x1, y0, y1, z0, z1):
        m.box("dark", SOOT, x0, x1, y0, y1, z0, z1, 0.0, 1, node=AROUND)
    hide(-16, 16, -THICK, 0, UNDER, TOP)
    hide(-16, 16, -14, -THICK, CEILING + 0.11, TOP)
    for s in (-1, 1):
        if s != closed:
            hide(s * (half + 0.01), s * 16, -ROOM - 0.3, -ROOM, 0, CEILING + 0.1)
            hide(s * (half + 0.01), s * 16, -0.66, -THICK, UNDER + 0.04, CEILING)
    if half == HALF:
        hide(HALF - 0.30, HALF + 0.30, -0.64, -0.03, 0, UNDER)
        hide(-HALF - BAY - 0.3, -HALF - BAY + 0.3, -0.64, -0.03, 0, UNDER)


def back_wall(m, wide=BAY, holes=()):
    """The painted wall at the back, with a dark base and openings (x from, x to, height)."""
    shape = rectangle(-wide / 2, 0.92, wide / 2, CEILING + 0.05)
    base = rectangle(-wide / 2, DEEP, wide / 2, 0.92)
    for x0, x1, high in holes:
        shape = shape.difference(rectangle(x0, DEEP - 1, x1, high))
        base = base.difference(rectangle(x0, DEEP - 1, x1, high))
    m.add(slab(shape, 0.20, 0.0), "concrete", BLOCKS, upright(-ROOM))
    m.add(slab(base, 0.20, 0.0), "coat", (0.47, 0.49, 0.51), upright(-ROOM))


def roller(m, x, y, wide, high, z=0.05, lowered=1.0):
    """A roll-up door of steel slats between its rails, with the drum's hood above it."""
    count = round(high * lowered / 0.095)
    if count > 1:
        step = high * lowered / count
        line = []
        for k in range(count):
            top = z + high - step * k
            line += [(-0.010, top), (0.004, top - step * 0.22), (0.004, top - step * 0.78)]
        line.append((-0.010, z + high - step * count))
        m.add(moved(sheet([(a, b) for a, b in reversed(line)], wide, 0.003), at(x, y - 0.07)), "paint", (1, 1, 1))
        foot = z + high * (1 - lowered)
        m.box("alloy", STEEL, x - wide / 2, x + wide / 2, y - 0.095, y - 0.045, foot + 0.02, foot + 0.09, 0.006, 1, density=0.6)
        m.box("rubber", BLACK, x - wide / 2, x + wide / 2, y - 0.085, y - 0.055, foot - 0.01, foot + 0.022, 0.006, 1, density=0.4)
    for s in (-1, 1):
        m.box("coat", FRAME, x + s * (wide / 2 - 0.03), x + s * (wide / 2 + 0.085), y - 0.12, y + 0.03, z, z + high, 0.006, 1, density=0.7)
        m.box("hazard", (1, 1, 1), x + s * (wide / 2 + 0.0), x + s * (wide / 2 + 0.10), y - 0.02, y + 0.042, z, z + 1.10, 0.005, 1, density=0.6)
    m.add(hull([(a, b, c) for a in (x - wide / 2 - 0.12, x + wide / 2 + 0.12)
                for b, c in ((y, z + high + 0.02), (y, z + high + 0.44), (y + 0.24, z + high + 0.44), (y + 0.36, z + high + 0.32), (y + 0.36, z + high + 0.12), (y + 0.26, z + high + 0.02))],
               0.012), "coat", FRAME)
    # the motor beside the hood, and the box with its three buttons
    side = x - wide / 2 - 0.28
    m.box("coat", GREY, side - 0.12, side + 0.12, y, y + 0.26, z + high + 0.04, z + high + 0.36, 0.02)
    m.pipe("zinc", ZINC, [(side, y + 0.03, z + high + 0.04), (side, y + 0.03, z + 1.35)], 0.012, 6)
    m.box("plastic", SAFETY, side - 0.05, side + 0.05, y, y + 0.07, z + 1.13, z + 1.36, 0.008)
    for k, color in enumerate(((0.05, 0.30, 0.08), (0.03, 0.03, 0.03), (0.60, 0.03, 0.02))):
        m.add(turned([(0, 0.012), (0.013, 0.010, 0.003), (0.015, 0)], 10), "plastic", color, facing((side, y + 0.07, z + 1.31 - k * 0.065), (0, 1, 0)), density=0.4)


def cabinet(m, x0, x1, deep, high, doors=1, label=None):
    """A grey switch cabinet on its plinth against the back wall."""
    y0, y1 = -ROOM, -ROOM + deep
    m.box("concrete", BLOCKS, x0 - 0.05, x1 + 0.05, y0, y1 + 0.06, DEEP, 0.14, 0.012)
    m.box("coat", CABINET, x0, x1, y0, y1, 0.14, high, 0.008)
    wide = (x1 - x0) / doors
    for k in range(doors):
        a, b = x0 + wide * k + 0.02, x0 + wide * (k + 1) - 0.02
        m.box("coat", CABINET, a, b, y1, y1 + 0.022, 0.20, high - 0.06, 0.005)
        louvres(m, ((a + b) / 2, y1 + 0.022, 0.42), (0, 1, 0), (b - a) * 0.6, 0.22, 6, "coat", CABINET)
        m.box("zinc", ZINC, a + 0.05, a + 0.08, y1 + 0.022, y1 + 0.05, high * 0.48, high * 0.48 + 0.16, 0.005, 1, density=0.5)
        if label:
            m.label(label, ((a + b) / 2, y1 + 0.0225, high * 0.72), (0, 1, 0), 0.20)


def doors():
    """A roll-up door, a door for people and what hangs between them."""
    m = Model("bay_doors", 1024)
    recess(m)
    back_wall(m, BAY, ((-3.75, -0.55, 2.80), (1.02, 2.10, 2.22)))
    roller(m, -2.15, -ROOM, 3.20, 2.75)
    door(m, 1.56, -ROOM - 0.004, 0.05, high=2.13)
    m.label("no_smoking_text", (0.35, -ROOM + 0.001, 1.75), (0, 1, 0), 0.42)
    # a lamp over the door, and the cupboard with the fire extinguisher
    m.add(hull([(a, b, c) for a in (1.40, 1.72) for b, c in ((-ROOM, 2.56), (-ROOM, 2.40), (-ROOM + 0.13, 2.52), (-ROOM + 0.16, 2.44), (-ROOM + 0.10, 2.40))], 0.01),
          "coat", BRONZE)
    m.box("light", LIT, 1.43, 1.69, -ROOM + 0.02, -ROOM + 0.10, 2.388, 2.402, 0.003, 1, density=0.4)
    m.box("coat", RED, 2.52, 2.86, -ROOM, -ROOM + 0.16, 0.95, 1.62, 0.010)
    m.add(slab(rounded(rectangle(2.56, 1.00, 2.82, 1.57), 0.015), 0.004, 0.001, 1), "chrome", (0.16, 0.18, 0.19), upright(-ROOM + 0.1645), density=0.6)
    m.label("fire", (2.69, -ROOM + 0.001, 1.82), (0, 1, 0), 0.24)
    # a breaker box with its conduits
    m.box("coat", CABINET, 3.35, 3.85, -ROOM, -ROOM + 0.17, 1.02, 1.82, 0.006)
    m.box("coat", CABINET, 3.38, 3.82, -ROOM + 0.17, -ROOM + 0.18, 1.05, 1.79, 0.003, 1)
    m.label("voltage", (3.60, -ROOM + 0.181, 1.55), (0, 1, 0), 0.16)
    for x in (3.45, 3.56, 3.74):
        m.pipe("zinc", ZINC, [(x, -ROOM + 0.06, 1.82), (x, -ROOM + 0.06, CEILING - 0.50)], 0.017, 6)
    for x in (-4.02, -0.28):
        bollard(m, x, -ROOM + 0.52)
    return m


def hall():
    """The wide opening into the hall where bags are sorted, with a belt and lamps inside."""
    m = Model("bay_hall", 1024)
    recess(m)
    wide, high, far = 3.55, 2.72, -ROOM - INSIDE
    back_wall(m, BAY, ((-wide, wide, high),))
    inside = (0.66, 0.655, 0.63)
    for s in (-1, 1):
        m.box("concrete", inside, s * wide, s * (wide + 0.15), far, -ROOM - 0.19, DEEP, 3.32, 0.0, 1, density=0.6)
        m.box("hazard", (1, 1, 1), s * (wide - 0.05), s * (wide + 0.06), -ROOM - 0.21, -ROOM + 0.03, 0.0, 1.25, 0.006, 1)
        bollard(m, s * (wide + 0.24), -ROOM + 0.40)
    m.box("concrete", inside, -wide, wide, far - 0.1, far, DEEP, 3.32, 0.0, 1, density=0.6)
    m.box("concrete", (0.40, 0.40, 0.39), -wide, wide, far, -ROOM - 0.19, 3.20, 3.30, 0.0, 1, density=0.5)
    m.box("concrete", (0.44, 0.435, 0.42), -wide, wide, far, -ROOM - 0.02, DEEP, 0.045, 0.0, 1, density=0.6)
    for y in (-6.2, -8.2, -10.0):
        for x in (-1.9, 1.9):
            m.add(block(1.26, 0.17, 0.05, 0.014, 1), "plastic", (0.72, 0.73, 0.73), at(x, y, 3.08), density=0.3)
            m.add(block(1.20, 0.14, 0.05, 0.020, 1), "light", LIT, at(x, y, 3.045), density=0.3)
    # the drum of the open door hangs above the opening
    m.add(hull([(a, b, c) for a in (-wide - 0.1, wide + 0.1)
                for b, c in ((-ROOM, high), (-ROOM, high + 0.42), (-ROOM + 0.24, high + 0.42), (-ROOM + 0.36, high + 0.30), (-ROOM + 0.36, high + 0.10), (-ROOM + 0.26, high))],
               0.012), "coat", FRAME)
    m.box("rubber", BLACK, -wide, wide, -ROOM - 0.09, -ROOM - 0.05, high - 0.10, high + 0.01, 0.006, 1, density=0.4)
    # the belt runs along the opening, with a rail for the bags to lean on
    y0, y1, top = -8.35, -7.35, 0.62
    m.box("rubber", BLACK, -wide, wide, y0, y1, top - 0.05, top, 0.02, 2)
    for y in (y0 - 0.02, y1 + 0.02):
        m.box("alloy", (0.55, 0.56, 0.57), -wide, wide, y - 0.035, y + 0.035, top - 0.22, top + 0.02, 0.006, 1, density=0.6)
    m.box("coat", (0.10, 0.24, 0.42), -wide, wide, y0 + 0.05, y1 - 0.05, top - 0.42, top - 0.22, 0.01, 1, density=0.5)
    m.add(block(0.07, 0.9, 0.42, 0.006, 1), "coat", (0.10, 0.24, 0.42), copies=[at(x, (y0 + y1) / 2, 0.22) for x in (-3.1, -1.6, 0.0, 1.6, 3.1)], density=0.4)
    m.box("alloy", (0.55, 0.56, 0.57), -wide, wide, y0 - 0.10, y0 - 0.06, top + 0.02, top + 0.42, 0.004, 1, density=0.5)
    rng = random.Random(77)
    colours = [(0.05, 0.06, 0.09), (0.07, 0.07, 0.075), (0.10, 0.13, 0.24), (0.30, 0.05, 0.06), (0.16, 0.17, 0.18), (0.04, 0.22, 0.26), (0.33, 0.24, 0.15)]
    x = -3.2
    while x < 3.0:
        color = colours[rng.randrange(len(colours))]
        if rng.random() < 0.3:
            with m.frame(at(x + 0.3, -7.85, top + 0.15, (0, 0, rng.uniform(-25, 25)))):
                duffel(m, 0.62, 0.32, 0.28, color, rng)
        else:
            with m.frame(at(x + 0.3, -7.85, top + 0.13, (90, 0, 90 + rng.uniform(-20, 20)))):
                suitcase(m, 0.44, 0.25, 0.64, color, rng.choice(("hard", "soft", "smooth")), rng)
        x += rng.uniform(0.75, 1.6)
    m.label("keep_clear", (0.0, -ROOM + 0.362, high + 0.21), (0, 1, 0), 0.90)
    return m


def plant():
    """Cold air and power: a wide vent, switch cabinets and a transformer behind posts."""
    m = Model("bay_plant", 1024)
    recess(m)
    back_wall(m, BAY)
    louvres(m, (-2.60, -ROOM + 0.004, 1.62), (0, 1, 0), 2.70, 1.90, 19, "coat", CABINET, deep=0.05)
    m.add(slab(rectangle(-4.02, 0.60, -1.18, 2.64).difference(rectangle(-3.95, 0.67, -1.25, 2.57)), 0.05, 0.006, 1), "coat", CABINET, upright(-ROOM + 0.05))
    cabinet(m, -0.55, 1.45, 0.62, 2.10, 2, "voltage")
    # the transformer with its cooling fins
    m.box("concrete", BLOCKS, 2.00, 3.75, -ROOM + 0.20, -ROOM + 1.45, DEEP, 0.16, 0.014)
    m.box("coat", (0.24, 0.34, 0.29), 2.15, 3.60, -ROOM + 0.42, -ROOM + 1.25, 0.16, 1.42, 0.012)
    m.add(block(0.010, 0.14, 0.92, 0.002, 1), "coat", (0.24, 0.34, 0.29), copies=[at(2.24 + 0.08 * k, -ROOM + 1.32, 0.78) for k in range(17)], density=0.4)
    m.box("coat", (0.24, 0.34, 0.29), 2.10, 3.65, -ROOM + 0.38, -ROOM + 1.29, 1.42, 1.50, 0.012)
    m.label("voltage", (2.60, -ROOM + 1.402, 1.20), (0, 1, 0), 0.26)
    for x in (2.45, 2.85, 3.25):
        m.pipe("zinc", ZINC, [(x, -ROOM + 0.80, 1.50), (x, -ROOM + 0.80, 2.10, 0.12), (x, -ROOM + 0.10, 2.25, 0.10), (x, -ROOM + 0.06, CEILING - 0.50)], 0.026, 8)
    for x in (-0.25, 0.10, 1.05):
        m.pipe("zinc", ZINC, [(x, -ROOM + 0.20, 2.10), (x, -ROOM + 0.20, CEILING - 0.50)], 0.026, 8)
    for x in (1.72, 2.88, 4.02):
        bollard(m, x, -ROOM + 1.78)
    m.label("no_smoking_text", (-0.88, -ROOM + 0.001, 1.75), (0, 1, 0), 0.42)
    return m


def pallet(m, places):
    """A wooden pallet, 1.2 by 1.0 metres."""
    wood = (0.50, 0.38, 0.25)
    boards = [moved(block(1.2, 0.10, 0.020, 0.003, 1), at(0, -0.45 + 0.90 * k / 6, 0.130)) for k in range(7)]
    boards += [moved(block(1.2, 0.10, 0.018, 0.003, 1), at(0, y, 0.009)) for y in (-0.45, 0, 0.45)]
    boards += [moved(block(0.10, 1.0, 0.095, 0.003, 1), at(x, 0, 0.068)) for x in (-0.55, 0, 0.55)]
    m.add(merged(*boards), "cloth", wood, copies=places)


def drum(m, x, y, color):
    line = [(0, 0.86), (0.26, 0.86), (0.27, 0.885), (0.292, 0.885, 0.004), (0.292, 0.855, 0.004), (0.286, 0.84), (0.286, 0.60), (0.298, 0.585, 0.01), (0.286, 0.57),
            (0.286, 0.31), (0.298, 0.295, 0.01), (0.286, 0.28), (0.286, 0.03), (0.292, 0.0, 0.004), (0.0, 0.0)]
    m.add(turned(line, 24), "coat", color, at(x, y, 0.05))
    m.add(turned([(0, 0.018), (0.028, 0.018, 0.004), (0.032, 0)], 10), "plastic", BLACK, at(x + 0.17, y, 0.91), density=0.4)


def store():
    """Where ground crews keep their things: pallets, drums, bins, a ladder and a hose on its reel."""
    m = Model("bay_store", 1024)
    recess(m)
    back_wall(m, BAY, ((2.52, 3.60, 2.22),))
    door(m, 3.06, -ROOM - 0.004, 0.05, high=2.13)
    m.label("staff_only", (3.06, -ROOM - 0.05, 1.60), (0, 1, 0), 0.28)
    rng = random.Random(11)
    pallet(m, [at(-3.25 + rng.uniform(-0.03, 0.03), -ROOM + 0.72 + rng.uniform(-0.03, 0.03), 0.045 + 0.144 * k, (0, 0, rng.uniform(-2, 2))) for k in range(8)])
    pallet(m, [at(-1.82, -ROOM + 0.70, 0.045, (0, 0, 1.5))])
    for x, y, color in ((-2.13, -ROOM + 0.42, (0.05, 0.16, 0.36)), (-1.50, -ROOM + 0.44, (0.05, 0.16, 0.36)), (-1.80, -ROOM + 0.98, (0.42, 0.05, 0.04))):
        with m.frame(at(0, 0, 0.144)):
            drum(m, x, y, color)
    for x, color in ((-0.72, (0.07, 0.17, 0.09)), (-0.02, (0.06, 0.06, 0.065))):
        bin_on_wheels(m, x, -ROOM + 0.46, color)
    # the ladder hangs lengthways on the wall
    for z in (1.95, 2.33):
        m.add(block(2.9, 0.03, 0.075, 0.006, 1), "alloy", (0.62, 0.63, 0.64), at(0.35, -ROOM + 0.10, z))
    m.add(block(0.030, 0.026, 0.36, 0.006, 1), "alloy", (0.62, 0.63, 0.64), copies=[at(-0.95 + 0.29 * k, -ROOM + 0.10, 2.14) for k in range(10)], density=0.4)
    for x in (-0.6, 1.3):
        m.pipe("coat", BLACK, [(x, -ROOM, 1.90), (x, -ROOM + 0.17, 1.88, 0.03), (x, -ROOM + 0.17, 1.99)], 0.010, 6)
    hose_reel(m, 1.42, -ROOM, 1.05)
    m.label("no_smoking_text", (2.05, -ROOM + 0.001, 1.75), (0, 1, 0), 0.42)
    return m


def bin_on_wheels(m, x, y, color):
    """A 95 gallon rubbish bin, its lid closed."""
    ring = lambda w, d, z, back: [(x + a * w, y + b * d + back, z) for a, b in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))]  # noqa: E731
    m.add(loft([ring(0.50, 0.52, 0.10, -0.04), ring(0.60, 0.66, 0.95, 0.0)], 0.035, 3), "plastic", color)
    m.add(loft([ring(0.64, 0.72, 0.945, 0.0), ring(0.62, 0.70, 0.985, 0.0), ring(0.52, 0.56, 1.03, 0.0)], 0.014, 2), "plastic", color)
    m.pipe("plastic", color, [(x - 0.24, y - 0.36, 0.90), (x - 0.24, y - 0.42, 0.93, 0.03), (x + 0.24, y - 0.42, 0.93, 0.03), (x + 0.24, y - 0.36, 0.90)], 0.015, 8)
    wheel(m, (0, 0, 0), 0.13, 0.06, nuts=0, grooves=0, sides=18, paint=GREY, copies=[(x + 0.27, y - 0.26, 0.175), (x - 0.27, y - 0.26, 0.175)])


def hose_reel(m, x, y, z):
    """A red reel on the wall with a black hose."""
    m.box("coat", RED, x - 0.05, x + 0.05, y, y + 0.24, z - 0.05, z + 0.05, 0.008)
    disc = turned([(0.0, 0.012), (0.27, 0.012), (0.285, 0.022, 0.006), (0.30, 0.012, 0.004), (0.30, 0.0), (0, 0.0)], 28)
    m.add(disc, "coat", RED, copies=[facing((x, y + 0.08, z), (0, 1, 0)), facing((x, y + 0.23, z), (0, 1, 0))])
    for k, radius in enumerate((0.13, 0.165, 0.20, 0.235)):
        for d in (0.115, 0.150, 0.185, 0.215):
            m.add(turned([(radius - 0.016, 0), (radius, 0.016, 0.01), (radius + 0.016, 0), (radius, -0.016, 0.01)], 28, closed=True), "rubber", BLACK,
                  facing((x, y + d, z), (0, 1, 0)), density=0.3)
    m.pipe("rubber", BLACK, [(x + 0.235, y + 0.15, z), (x + 0.245, y + 0.16, z - 0.55, 0.10), (x + 0.12, y + 0.17, z - 0.80, 0.10), (x - 0.02, y + 0.17, z - 0.50)], 0.016, 8)
    m.add(turned([(0, 0.10), (0.012, 0.10), (0.018, 0.0), (0, 0)], 8), "zinc", ZINC, at(x - 0.02, y + 0.17, z - 0.50), density=0.4)


def first():
    m = Model("bay_first", 512)
    recess(m, SHORT, column=False, closed=-1)
    back_wall(m, SHORT)
    return m


def last():
    m = Model("bay_last", 512)
    recess(m, SHORT, column=True, closed=1)
    back_wall(m, SHORT)
    return m
