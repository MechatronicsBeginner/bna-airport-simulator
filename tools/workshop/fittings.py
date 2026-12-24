"""Hardware that many models share: wheels, lamps, seats, bolts, handles, hinges, vents, mirrors, rails."""
import math

import bench
from bench import at, between, block, circle, facing, moved, merged, pipe, polygon, rectangle, rounded, sheet, slab, stadium, turned

BLACK = (0.035, 0.035, 0.038)
SOOT = (0.02, 0.02, 0.022)
GREY = (0.30, 0.31, 0.32)
LIGHT = (0.72, 0.73, 0.74)
WHITE = (0.88, 0.88, 0.86)
RED = (0.62, 0.03, 0.025)
YELLOW = (0.95, 0.62, 0.04)
STEEL = (0.45, 0.44, 0.43)
ZINC = (0.62, 0.64, 0.66)


def bolt(m, where, way, size=0.012, kind="zinc", color=ZINC, copies=None):
    """A hexagon head, `size` from the middle to a corner, with its washer."""
    head = turned([(0, size * 0.75), (size * 0.82, size * 0.75), (size, size * 0.6), (size, size * 0.2), (size * 1.35, size * 0.2), (size * 1.35, 0)], 6)
    places = [facing(w, way) for w in copies] if copies else [facing(where, way)]
    m.add(head, kind, color, copies=places, density=0.4)


def wheel(m, where, radius, width, rim=0.56, side=1, paint=WHITE, kind="coat", nuts=6, holes=0, dish=0.12, sides=28, grooves=3, copies=None):
    """A wheel whose axle runs along x and whose outer face looks to `side`. `where` is the middle of the tyre."""
    r, w, h = radius, width / 2, radius * rim
    line = [(h, -w * 0.72), (h + 0.01, -w * 0.86, 0.006), (r * 0.80, -w, 0.05), (r * 0.955, -w * 0.90, 0.02), (r, -w * 0.72, 0.012)]
    for g in range(grooves):
        middle = -w * 0.72 + 1.44 * w * (g + 1) / (grooves + 1)
        cut = max(0.004, width * 0.022)
        line += [(r, middle - cut), (r - cut * 1.8, middle - cut * 0.7), (r - cut * 1.8, middle + cut * 0.7), (r, middle + cut)]
    line += [(r, w * 0.72, 0.012), (r * 0.955, w * 0.90, 0.02), (r * 0.80, w, 0.05), (h + 0.01, w * 0.86, 0.006), (h, w * 0.72)]
    tyre = turned(line, sides)
    deep = w * (0.80 - dish / 0.12 * 0.45)
    face = [(h, w * 0.70), (h + 0.008, w * 0.80, 0.003), (h - 0.006, w * 0.84, 0.003), (h * 0.93, w * 0.62, 0.012), (h * 0.86, deep, 0.02),
            (h * 0.62, deep + 0.012, 0.03), (h * 0.40, deep + 0.012, 0.01), (h * 0.36, deep + 0.05, 0.006), (h * 0.30, deep + 0.062, 0.006),
            (0.0, deep + 0.064)]
    back = [(0.0, -w * 0.5), (h * 0.8, -w * 0.5), (h * 0.95, -w * 0.72), (h, -w * 0.72)]
    turn = at(turn=(0, 90 * side, 0))
    places = [at(*p) @ turn for p in copies] if copies else [at(*where) @ turn]
    m.add(tyre, "rubber", BLACK, copies=places)
    m.add(turned(face, sides), kind, paint, copies=places)
    m.add(turned(back[::-1], 16), "dark", SOOT, copies=places, density=0.3)
    if nuts:
        nut = turned([(0, 0.016), (0.009, 0.016), (0.0115, 0.012), (0.0115, 0)], 6)
        ring = [moved(nut, at(math.cos(t) * h * 0.50, math.sin(t) * h * 0.50, deep + 0.012)) for t in [k * math.tau / nuts for k in range(nuts)]]
        m.add(merged(*ring), "steel", STEEL, copies=places, density=0.4)
    if holes:
        hole = turned([(h * 0.10, 0.002), (h * 0.085, -0.004), (0, -0.004)][::-1], 10)
        ring = [moved(hole, at(math.cos(t) * h * 0.74, math.sin(t) * h * 0.74, deep + 0.0095)) for t in [k * math.tau / holes for k in range(holes)]]
        m.add(merged(*ring), "dark", SOOT, copies=places, density=0.4)


def lamp(m, where, way, wide, high, kind="lamp", color=(0.95, 0.95, 0.92), frame="plastic", frame_color=BLACK, deep=0.03, round_=False, up=(0, 0, 1)):
    """A lamp set in a frame. `where` is the middle of its back."""
    place = facing(where, way, up)
    shape = circle(0, 0, wide / 2) if round_ else rounded(rectangle(-wide / 2, -high / 2, wide / 2, high / 2), min(wide, high) * 0.18)
    inner = shape.buffer(-0.010)
    m.add(slab(shape.difference(inner), deep, 0.002, 1), frame, frame_color, place)
    m.add(slab(inner.buffer(0.001), deep * 0.72, 0.004, 2), kind, color, place)


def beacon(m, where, radius=0.06, high=0.11):
    """A flashing amber light on a black foot."""
    m.add(turned([(0, 0.028), (radius * 1.12, 0.028, 0.004), (radius * 1.12, 0)], 20), "plastic", BLACK, at(*where))
    ribs = [(radius, 0.028)]
    m.add(turned([(0, high + 0.028), (radius * 0.72, high + 0.028, 0.02), (radius, high * 0.72 + 0.028, 0.03)] + ribs, 20), "amber", (1.0, 0.42, 0.02), at(*where))


def seat(m, where, wide=0.46, color=BLACK, lean=12.0, high=0.42, deep=0.44):
    """A seat that looks forward. `where` is the middle of the front edge of its underside."""
    x, y, z = where
    with m.frame(at(x, y, z)):
        m.add(block(wide, deep, 0.10, 0.032, 3), "vinyl", color, at(0, -deep / 2, 0.055, (3, 0, 0)))
        m.add(block(wide * 0.62, deep * 0.72, 0.03, 0.012, 2), "vinyl", color, at(0, -deep / 2, 0.104, (3, 0, 0)))
        with m.frame(at(0, -deep + 0.02, 0.08, (lean, 0, 0))):
            m.add(block(wide * 0.96, 0.09, high, 0.034, 3), "vinyl", color, at(0, 0, high / 2))
            m.add(block(wide * 0.60, 0.03, high * 0.72, 0.012, 2), "vinyl", color, at(0, 0.043, high / 2))
            m.add(block(wide * 0.7, 0.012, high * 0.8, 0.004, 1), "coat", BLACK, at(0, -0.05, high / 2), density=0.4)
        m.add(block(wide * 0.8, deep * 0.8, 0.02, 0.004, 1), "coat", BLACK, at(0, -deep / 2, -0.005), density=0.4)


def steering(m, foot, hub, radius=0.19, color=BLACK):
    """A steering wheel on its column, from the foot to the hub."""
    m.pipe("coat", BLACK, [foot, hub], 0.022, 10)
    place = between(foot, hub) @ at(0, math.dist(foot, hub) / 2, 0, (-90, 0, 0))
    rim = [(math.cos(t) * radius, math.sin(t) * radius, 0.02) for t in [k * math.tau / 28 for k in range(28)]]
    m.add(pipe(rim, 0.0135, 8, closed=True), "plastic", color, place, density=0.6)
    for t in (90, 210, 330):
        a = math.radians(t)
        m.add(pipe([(0, 0, 0.0), (math.cos(a) * radius * 0.98, math.sin(a) * radius * 0.98, 0.018)], 0.008, 6), "coat", BLACK, place, density=0.4)
    m.add(turned([(0, 0.025), (0.035, 0.022, 0.008), (0.042, 0)], 16), "plastic", color, place)


def mirror(m, where, wide=0.16, high=0.26, stalk=None, way=(0, -1, 0)):
    """A mirror whose glass looks back along `way`."""
    if stalk:
        m.pipe("coat", BLACK, list(stalk) + [where], 0.010, 8)
    place = facing(where, way)
    shell = rounded(rectangle(-wide / 2, -high / 2, wide / 2, high / 2), 0.03)
    m.add(slab(shell, 0.045, 0.012, 2), "plastic", BLACK, place @ at(0, 0, -0.04))
    m.add(slab(shell.buffer(-0.010), 0.002, 0.0), "chrome", (0.8, 0.82, 0.85), place @ at(0, 0, 0.0045))


def louvres(m, where, way, wide, high, count, kind="paint", color=(1, 1, 1), up=(0, 0, 1), deep=0.022, dark=True):
    """A vent: slanted blades in front of a dark hole, lying on a surface that looks along `way`."""
    place = facing(where, way, up)
    frame = rounded(rectangle(-wide / 2, -high / 2, wide / 2, high / 2), 0.008)
    m.add(slab(frame.buffer(0.012, join_style="mitre").difference(frame), 0.008, 0.002, 1), kind, color, place)
    if dark:
        m.add(slab(frame, 0.001, 0.0), "dark", SOOT, place)
    step = high / count
    blade = block(wide, 0.0025, step * 1.05, 0.0)
    m.add(blade, kind, color, copies=[place @ at(0, -high / 2 + step * (k + 0.5), deep * 0.35, (62, 0, 0)) for k in range(count)], density=0.7)


def mesh_grille(m, where, way, wide, high, pitch=0.035, bar=0.004, kind="coat", color=BLACK, up=(0, 0, 1)):
    """Crossed bars in front of a dark hole."""
    place = facing(where, way, up)
    m.add(slab(rectangle(-wide / 2, -high / 2, wide / 2, high / 2), 0.001, 0.0), "dark", SOOT, place)
    count = max(2, round(wide / pitch))
    m.add(block(bar, high, bar, 0.0), kind, color, copies=[place @ at(-wide / 2 + wide * (k + 0.5) / count, 0, 0.012) for k in range(count)], density=0.3)
    count = max(2, round(high / pitch))
    m.add(block(wide, bar, bar, 0.0), kind, color, copies=[place @ at(0, -high / 2 + high * (k + 0.5) / count, 0.016) for k in range(count)], density=0.3)


def handle(m, a, b, way, stand=0.045, radius=0.008, kind="zinc", color=ZINC):
    """A bent grab handle between two points of a surface that looks along `way`."""
    out = [a[k] + way[k] * stand for k in range(3)], [b[k] + way[k] * stand for k in range(3)]
    m.pipe(kind, color, [a, tuple(out[0]) + (stand * 0.5,), tuple(out[1]) + (stand * 0.5,), b], radius, 8)


def hinge(m, where, way, along, length=0.07, kind="coat", color=GREY):
    """A pin hinge lying on a surface."""
    place = facing(where, way, along)
    m.add(turned([(0, length / 2), (0.007, length / 2), (0.007, -length / 2), (0, -length / 2)][::-1], 8), kind, color, place @ at(0, 0, 0.006, (-90, 0, 0)), density=0.4)
    m.add(block(0.045, length * 0.92, 0.003, 0.001, 1), kind, color, place @ at(0, 0, 0.0015), density=0.5)


def latch(m, where, way, up=(0, 0, 1)):
    """A T-handle latch in its round plate."""
    place = facing(where, way, up)
    m.add(turned([(0, 0.004), (0.03, 0.004, 0.002), (0.032, 0)], 18), "chrome", (0.6, 0.6, 0.6), place)
    m.add(block(0.065, 0.013, 0.012, 0.004, 2), "chrome", (0.6, 0.6, 0.6), place @ at(0, 0, 0.018))


def extinguisher(m, where, high=0.36, radius=0.055, way=(1, 0, 0)):
    x, y, z = where
    m.add(turned([(0, high), (radius * 0.35, high, 0.006), (radius * 0.35, high * 0.93), (radius, high * 0.84, 0.04), (radius, 0.01, 0.008), (radius * 0.9, 0), (0, 0)], 18),
          "coat", RED, at(x, y, z))
    m.add(block(0.03, 0.10, 0.018, 0.005, 1), "coat", BLACK, at(x, y + 0.02, z + high + 0.02, (12, 0, 0)))
    m.add(block(0.026, 0.09, 0.012, 0.004, 1), "coat", BLACK, at(x, y + 0.02, z + high + 0.05, (24, 0, 0)))
    m.pipe("rubber", BLACK, [(x, y - 0.02, z + high), (x, y - radius - 0.03, z + high - 0.02, 0.03), (x, y - radius - 0.012, z + high * 0.35)], 0.009, 8)
    m.add(turned([(radius + 0.003, 0.012), (radius + 0.005, 0.0), (radius + 0.003, -0.012)], 18), "zinc", ZINC, at(x, y, z + high * 0.5))


def pintle(m, where, back=(0, -1, 0), size=1.0):
    """A tow hitch: a plate with two jaws and a drop pin."""
    place = facing(where, back)
    m.add(slab(rounded(rectangle(-0.10 * size, -0.085 * size, 0.10 * size, 0.085 * size), 0.012), 0.016, 0.003, 1), "steel", STEEL, place)
    jaw = rounded(polygon((-0.055, 0), (0.055, 0), (0.05, 0.12), (0.022, 0.15), (-0.022, 0.15), (-0.05, 0.12)), 0.012)
    for z in (-0.045, 0.030):
        m.add(slab(jaw, 0.015, 0.003, 1), "steel", STEEL, place @ at(0, (z + 0.0075) * size, 0.012, (90, 0, 0)) @ at(0, 0, 0))
    m.add(turned([(0, 0.13), (0.017, 0.13, 0.004), (0.017, 0.115), (0.0125, 0.115), (0.0125, 0), (0, 0)], 12), "zinc", ZINC, place @ at(0, -0.055 * size, 0.115 * size, (-90, 0, 0)))
    m.pipe("steel", STEEL, [place @ v for v in _vectors([(-0.02, 0.085, 0.115), (0.05, 0.085, 0.115), (0.07, 0.06, 0.115)])], 0.006, 6)


def _vectors(points):
    from mathutils import Vector
    return [Vector(p) for p in points]


def rail(m, points, radius=0.017, kind="zinc", color=ZINC, sides=10, **more):
    m.pipe(kind, color, points, radius, sides, **more)


def reflector(m, where, way, wide=0.10, high=0.035, color=RED, kind="red"):
    m.add(slab(rounded(rectangle(-wide / 2, -high / 2, wide / 2, high / 2), 0.006), 0.006, 0.002, 1), kind, color, facing(where, way), density=0.6)


def gauge(m, where, way, radius=0.03):
    place = facing(where, way)
    m.add(turned([(0, 0.004), (radius * 0.88, 0.004), (radius * 0.92, 0.009), (radius, 0.008), (radius, 0)], 16), "plastic", BLACK, place, density=0.7)
    m.add(turned([(0, 0.0048), (radius * 0.86, 0.0048)][::-1], 16), "screen", (0.75, 0.75, 0.70), place, density=0.5)


def arch(y, z, radius, start, stop, step=10.0):
    """Points on a circle in the side view (y, z), from one angle to another, in degrees. 0 looks forward, 90 up."""
    count = max(2, round(abs(stop - start) / step))
    return [(y + math.cos(math.radians(start + (stop - start) * k / count)) * radius, z + math.sin(math.radians(start + (stop - start) * k / count)) * radius)
            for k in range(count + 1)]


def side(shape, x0, x1):
    """A side view (y, z) made solid between two x."""
    # the outline's x and y become the model's y and z
    turn = bench.Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    return at(min(x0, x1), 0, 0) @ turn


def wheel_back(m, where, radius, width, rim=0.56, side=1, color=(0.09, 0.09, 0.10)):
    """The inner face of a `wheel` with the same numbers, for wheels that can be seen from behind: without it one looks through the rim."""
    h, w = radius * rim, width / 2
    dish = turned([(0, -w * 0.30), (h * 0.55, -w * 0.38), (h * 0.9, -w * 0.62), (h + 0.008, -w * 0.72)], 20)
    m.add(dish, "coat", color, at(*where) @ at(turn=(0, 90 * side, 0)), density=0.3)


__all__ = [n for n in dir() if not n.startswith("_")]
