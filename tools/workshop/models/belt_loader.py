"""Belt loader of the kind used at every US gate: a low four-wheeled chassis with a long conveyor on hydraulic arms.

8.2 m long, 2.1 m wide. The driver sits low at the front left beside the belt. `belt_loader_low` has the belt lying on the chassis,
the two others reach up to the holds of a standing 737 and carry bags: `belt_loader_front` to 1.40 m, `belt_loader` to 1.77 m.
"""
import random

from fittings import *  # noqa: F403
from bench import Model

import cart

FRAME_DARK = (0.055, 0.056, 0.062)
BELT = (0.028, 0.028, 0.030)
RAIL = (0.90, 0.58, 0.03)

# the belt: 8 m long, its middle right of the chassis' middle so that the driver fits beside it
LONG, BELT_X = 8.0, 0.22
FRONT_AXLE, BACK_AXLE = 1.12, -1.28
NOSE, TAIL = 2.08, -2.22
TYRE = 0.35


def build():
    return [loader("belt_loader", 1.73, 0.80), loader("belt_loader_front", 1.36, 0.68), loader("belt_loader_low", 1.05, 0.60)]


def loader(name, front, back):
    m = Model(name, 2048)
    wheels(m)
    chassis(m)
    left_side(m)
    right_side(m)
    driver(m)
    ends(m, jacks_down=name != "belt_loader_low")
    belt_frame(m, front, back)
    lifting(m, front, back)
    if name != "belt_loader_low":
        bags(m, front, back, random.Random(name))
    return m


def bags(m, front, back, rng):
    """A few bags on their way up or down."""
    lean = math.degrees(math.atan2(front - back, LONG))
    colors = [cart.BLACK_BAG, cart.NAVY, cart.GREY_BAG, cart.WINE, cart.BLACK_BAG, cart.TEAL]
    rng.shuffle(colors)
    with m.frame(at(BELT_X, 0.0, (front + back) / 2, (lean, 0, 0))):
        y = -2.9 + rng.uniform(0, 0.4)
        for color in colors[:4]:
            wide, thick, tall = rng.uniform(0.40, 0.47), rng.uniform(0.22, 0.27), rng.uniform(0.55, 0.68)
            style = rng.choice(("hard", "soft", "smooth", "duffel"))
            with m.frame(at(rng.uniform(-0.04, 0.04), y, thick / 2 + 0.012, (0, 0, rng.uniform(-9, 9)))):
                if style == "duffel":
                    with m.frame(at(turn=(0, 0, 90))):
                        cart.duffel(m, tall, wide - 0.08, thick, color, rng)
                else:
                    with m.frame(at(turn=(90, 0, 0))):
                        cart.suitcase(m, wide, thick, tall, color, style, rng)
            y += rng.uniform(1.25, 2.1)


def height(y, front, back):
    """The belt's upper face above ground at a place along the chassis."""
    return back + (front - back) * (y / LONG + 0.5)


def wheels(m):
    for s in (-1, 1):
        for y in (FRONT_AXLE, BACK_AXLE):
            wheel(m, (s * 0.915, y, TYRE), TYRE, 0.24, 0.54, s, (0.78, 0.79, 0.78), nuts=6, holes=4 if y == BACK_AXLE else 0)
            m.add(turned([(0, 0.05), (0.09, 0.05, 0.015), (0.11, -0.03)], 14), "steel", STEEL, at(s * 0.77, y, TYRE, (0, -90 * s, 0)), density=0.4)
    for y in (FRONT_AXLE, BACK_AXLE):
        m.pipe("steel", STEEL, [(-0.80, y, TYRE), (0.80, y, TYRE)], 0.045, 10)
        # leaf springs hang the axle under the frame rails
        for s in (-1, 1):
            for k in range(3):
                reach = 0.36 - k * 0.07
                m.pipe("coat", BLACK, [(s * 0.56, y - reach, 0.39 - k * 0.016), (s * 0.56, y, 0.335 - k * 0.016, 0.5), (s * 0.56, y + reach, 0.39 - k * 0.016)],
                       0.0, section=flat(0.07, 0.012), density=0.3)
    m.add(turned([(0, 0.13), (0.11, 0.10, 0.04), (0.14, 0, 0.04), (0.11, -0.10, 0.04), (0, -0.13)], 14), "coat", FRAME_DARK,
          at(0.1, BACK_AXLE, TYRE, (0, 90, 0)), density=0.3)
    # steering rod behind the front axle
    m.pipe("steel", STEEL, [(-0.74, FRONT_AXLE - 0.16, 0.31), (0.74, FRONT_AXLE - 0.16, 0.31)], 0.016, 8)


def chassis(m):
    """Two frame rails, the low middle deck under the belt, and what sits in it."""
    for s in (-1, 1):
        m.box("coat", FRAME_DARK, s * 0.46, s * 0.58, TAIL + 0.06, NOSE - 0.06, 0.34, 0.47, 0.012, 2)
    for y in (TAIL + 0.1, -0.7, 0.35, NOSE - 0.1):
        m.box("coat", FRAME_DARK, -0.46, 0.46, y - 0.045, y + 0.045, 0.36, 0.45, 0.008)
    # deck plates of the channel the belt comes down into
    for y0, y1 in ((TAIL + 0.04, -1.03), (-1.022, 0.20), (0.208, 1.28), (1.288, NOSE - 0.04)):
        m.box("tread", (0.42, 0.43, 0.44), -0.33, 0.73, y0, y1, 0.47, 0.482, 0.003)
    for s, x in ((-1, -0.33), (1, 0.73)):
        m.box("coat", FRAME_DARK, x - 0.012, x + 0.012, TAIL + 0.04, NOSE - 0.04, 0.40, 0.50, 0.005)
    # exhaust under the right side, ending in a turned-out pipe
    m.pipe("steel", (0.28, 0.19, 0.13), [(0.66, 0.1, 0.34), (0.66, -0.55, 0.27, 0.1), (0.70, -1.75, 0.27, 0.1), (0.72, -2.02, 0.29, 0.06), (0.90, -2.20, 0.29)],
           0.032, 10)
    m.add(turned([(0, 0.25), (0.075, 0.25, 0.03), (0.075, -0.25, 0.03), (0, -0.25)], 14), "steel", (0.26, 0.21, 0.17), at(0.67, -0.72, 0.28, (90, 0, 0)))
    # hydraulic hoses and cables that sag between the pump and the lifts
    for x, sag in ((-0.20, 0.0), (-0.15, 0.015)):
        m.pipe("rubber", BLACK, [(x, -1.75, 0.50), (x, -1.0, 0.497, 0.2), (x + 0.04, -0.3, 0.50 + sag, 0.2), (x, 0.45, 0.497, 0.2), (x, 1.3, 0.52)],
               0.013, 6)
    m.pipe("rubber", BLACK, [(-0.34, 0.9, 0.42), (0.0, 0.85, 0.27, 0.2), (0.5, 0.75, 0.30, 0.1), (0.72, 0.55, 0.44)], 0.016, 6)


def side_plate(m, s, shape):
    """The outer painted skin of one side with its wheel arches, rolled lips and black wells behind them."""
    for axle in (FRONT_AXLE, BACK_AXLE):
        shape = shape.difference(polygon(*arch(axle, TYRE, 0.405, 195, -15), (axle + 0.39, 0.0), (axle - 0.39, 0.0)))
    shape = rounded(shape, 0.022)
    m.add(slab(shape, 0.016, 0.004, 2), "paint", (1, 1, 1), side(shape, s * 1.022, s * 1.038))
    for axle in (FRONT_AXLE, BACK_AXLE):
        lip = [(s * 1.040, a, b) for a, b in arch(axle, TYRE, 0.405, 193, -13, 9)]
        m.add(pipe(lip, 0.013, 8), "rubber", BLACK, density=0.5)
        ring = polygon(*arch(axle, TYRE, 0.418, 185, -5), *arch(axle, TYRE, 0.398, -5, 185))
        m.add(slab(ring, 0.27, 0.0), "coat", FRAME_DARK, side(ring, s * 0.76, s * 1.03), density=0.3)
        m.box("coat", FRAME_DARK, s * 0.73, s * 0.76, axle - 0.41, axle + 0.41, 0.42, 0.75, 0.004)
        m.box("rubber", BLACK, s * 0.80, s * 1.03, axle - 0.445, axle - 0.433, 0.12, 0.40, 0.003)


def left_side(m):
    s = -1
    plate = polygon((TAIL, 0.27), (TAIL, 0.775), (-0.34, 0.775), (-0.30, 0.74), (-0.30, 0.43), (0.66, 0.43), (0.70, 0.775),
                    (1.92, 0.775), (NOSE, 0.68), (NOSE, 0.27))
    side_plate(m, s, plate)
    # fender tops and the lid of the rear locker
    for y0, y1, kind, color in ((TAIL, -1.73, "paint", (1, 1, 1)), (-1.722, -0.83, "tread", (0.5, 0.5, 0.52)), (-0.822, -0.34, "paint", (1, 1, 1))):
        m.box(kind, color, -1.03, -0.34, y0, y1, 0.755, 0.775, 0.006, 2)
    m.box("tread", (0.5, 0.5, 0.52), -1.03, -0.34, 0.70, 1.92, 0.755, 0.775, 0.006, 2)
    m.box("coat", FRAME_DARK, -0.36, -0.34, TAIL, -0.30, 0.47, 0.755, 0.004)
    m.box("coat", FRAME_DARK, -0.36, -0.34, 0.68, NOSE - 0.06, 0.47, 0.755, 0.004)
    # tank door with its hinges, latch and filler
    door = rounded(rectangle(-0.76, 0.43, -0.37, 0.72), 0.025)
    m.add(slab(door, 0.008, 0.003, 1), "paint", (1, 1, 1), side(door, -1.046, -1.038))
    for y in (-0.70, -0.45):
        hinge(m, (-1.046, y, 0.43), (-1, 0, 0), (0, 1, 0), 0.08)
    latch(m, (-1.047, -0.57, 0.66), (-1, 0, 0))
    m.label("diesel", (-1.047, -0.57, 0.53), (-1, 0, 0), 0.14)
    m.add(turned([(0, 0.035), (0.045, 0.035, 0.008), (0.05, 0.012), (0.06, 0.01), (0.06, 0)], 18), "zinc", ZINC, at(-0.72, -0.58, 0.775))
    # the step below the driver's opening, hung on two straps
    m.box("tread", (0.62, 0.62, 0.64), -1.055, -0.86, -0.24, 0.60, 0.235, 0.255, 0.004)
    for y in (-0.22, 0.58):
        m.box("coat", BLACK, -1.03, -1.01, y - 0.02, y + 0.02, 0.235, 0.44, 0.003)
    m.box("coat", YELLOW, -1.062, -1.052, -0.24, 0.60, 0.232, 0.258, 0.002)
    m.box("tread", (0.55, 0.55, 0.57), -1.03, -0.34, -0.30, 0.68, 0.42, 0.44, 0.003)
    reflector(m, (-1.039, -2.08, 0.62), (-1, 0, 0), 0.09, 0.045)
    reflector(m, (-1.039, 1.94, 0.60), (-1, 0, 0), 0.09, 0.045, (1.0, 0.45, 0.02), "amber")
    m.label("unit_belt", (-1.0385, 1.75, 0.66), (-1, 0, 0), 0.22)
    m.label("tape_red", (-1.0385, -1.28, 0.767), (-1, 0, 0), 0.56)
    m.label("tape_yellow", (-1.0385, 0.18, 0.40), (-1, 0, 0), 0.84)
    for y, z in ((2.02, 0.38), (1.63, 0.34), (-1.80, 0.36), (-2.15, 0.36), (-2.15, 0.70), (-0.35, 0.36), (0.72, 0.36), (2.02, 0.64)):
        bolt(m, (-1.038, y, z), (-1, 0, 0), 0.012, "coat", (0.3, 0.3, 0.31))
    # the lid of the rear locker and the doors' handles
    m.add(slab(rounded(rectangle(-0.96, -0.80, -0.42, -0.37), 0.04), 0.012, 0.006, 2), "paint", (1, 1, 1), at(0, 0, 0.776))
    for x in (-0.82, -0.55):
        hinge(m, (x, -0.80, 0.788), (0, 0, 1), (1, 0, 0), 0.08)
    latch(m, (-0.69, -0.42, 0.789), (0, 0, 1), (0, 1, 0))
    for y in (-1.82, -1.24):
        handle(m, (-1.038, y - 0.11, 0.73), (-1.038, y + 0.11, 0.73), (-1, 0, 0), 0.04, 0.009)
    extinguisher(m, (-0.55, -2.03, 0.777))
    for z in (0.90, 1.08):
        m.box("coat", BLACK, -0.56, -0.54, -1.975, -1.955, 0.775, z, 0.003)
    m.label("fire", (-1.0385, -1.98, 0.58), (-1, 0, 0), 0.13)


def right_side(m):
    s = 1
    plate = polygon((TAIL, 0.27), (TAIL, 0.775), (1.92, 0.775), (NOSE, 0.68), (NOSE, 0.27))
    side_plate(m, s, plate)
    for y0, y1 in ((TAIL, -0.86), (0.70, 1.92)):
        m.box("tread", (0.5, 0.5, 0.52), 0.74, 1.03, y0, y1, 0.755, 0.775, 0.006, 2)
    m.box("coat", FRAME_DARK, 0.74, 0.76, TAIL, NOSE - 0.06, 0.47, 0.755, 0.004)
    # the engine box: a rounded hood with two doors full of slots
    hood = rounded(polygon((-0.86, 0.60), (0.70, 0.60), (0.70, 0.85), (0.60, 0.93), (-0.80, 0.93), (-0.86, 0.88)), 0.035)
    m.add(slab(hood, 0.30, 0.018, 3), "paint", (1, 1, 1), side(hood, 0.745, 1.045))
    for y0, y1 in ((-0.80, -0.11), (-0.095, 0.60)):
        door = rounded(rectangle(y0, 0.37, y1, 0.87), 0.025)
        m.add(slab(door, 0.010, 0.004, 2), "paint", (1, 1, 1), side(door, 1.045, 1.055))
        middle = (y0 + y1) / 2
        louvres(m, (1.056, middle, 0.66), (1, 0, 0), 0.46, 0.22, 7)
        latch(m, (1.056, middle, 0.80), (1, 0, 0))
        for y in (middle - 0.18, middle + 0.18):
            hinge(m, (1.056, y, 0.385), (1, 0, 0), (0, 1, 0), 0.08)
    m.label("hot", (1.0565, 0.28, 0.47), (1, 0, 0), 0.14)
    m.label("hydraulic", (1.0565, -0.45, 0.47), (1, 0, 0), 0.20)
    louvres(m, (0.895, 0.702, 0.78), (0, 1, 0), 0.22, 0.14, 5)
    m.add(turned([(0, 0.03), (0.04, 0.03, 0.006), (0.045, 0.01), (0.055, 0.008), (0.055, 0)], 18), "plastic", BLACK, at(0.90, -0.55, 0.93))
    beacon(m, (0.90, 0.40, 0.93))
    for y in (-2.10, -1.75, -0.95, 0.75, 1.65, 2.02):
        bolt(m, (1.038, y, 0.40 if abs(y - FRONT_AXLE) > 0.5 and abs(y - BACK_AXLE) > 0.5 else 0.73), (1, 0, 0), 0.012, "coat", (0.3, 0.3, 0.31))
    reflector(m, (1.039, -2.08, 0.62), (1, 0, 0), 0.09, 0.045)
    reflector(m, (1.039, 1.94, 0.60), (1, 0, 0), 0.09, 0.045, (1.0, 0.45, 0.02), "amber")
    m.label("unit_belt", (1.0385, -1.95, 0.56), (1, 0, 0), 0.22)
    m.label("tape_red", (1.0385, -1.28, 0.767), (1, 0, 0), 0.56)
    m.label("tape_red", (1.0385, 1.75, 0.45), (1, 0, 0), 0.40)


def driver(m):
    x = -0.68
    m.box("coat", FRAME_DARK, -0.96, -0.40, -0.30, 0.14, 0.44, 0.64, 0.012, 2)
    seat(m, (x, 0.18, 0.66), 0.46, (0.045, 0.045, 0.05), 10, 0.40, 0.42)
    # arm guard between seat and belt
    m.pipe("coat", BLACK, [(-0.385, -0.24, 0.44), (-0.385, -0.24, 0.98, 0.06), (-0.385, 0.16, 0.98, 0.06), (-0.385, 0.20, 0.44)], 0.018, 8)
    dash = polygon((0.60, 0.74), (0.60, 0.99), (0.66, 1.04), (0.76, 1.03), (0.78, 0.74))
    m.add(slab(rounded(dash, 0.014), 0.64, 0.008, 2), "coat", FRAME_DARK, side(dash, -1.02, -0.38))
    m.box("coat", FRAME_DARK, -1.00, -0.40, 0.68, 0.72, 0.43, 0.76, 0.008)
    cowl = rounded(polygon((0.775, 0.45), (0.85, 0.45), (0.85, 0.90), (0.775, 1.015)), 0.014)
    m.add(slab(cowl, 0.66, 0.012, 2), "paint", (1, 1, 1), side(cowl, -1.03, -0.37))
    louvres(m, (-0.70, 0.851, 0.84), (0, 1, 0), 0.30, 0.07, 3)
    for k, gx in enumerate((-0.93, -0.83, -0.53)):
        gauge(m, (gx, 0.598, 0.92), (0, -1, 0), 0.038 if k < 2 else 0.028)
    for gx, color in ((-0.50, RED), (-0.45, BLACK), (-0.44 - 0.11, BLACK)):
        m.add(turned([(0, 0.018), (0.009, 0.018, 0.003), (0.012, 0)], 10), "plastic", color, facing((gx, 0.60, 0.83), (0, -1, 0)), density=0.5)
    m.label("speed", (-0.90, 0.5985, 0.825), (0, -1, 0), 0.085)
    m.label("plate", (-0.76, 0.5985, 0.825), (0, -1, 0), 0.10)
    steering(m, (x, 0.64, 0.84), (x, 0.43, 1.10), 0.18)
    for lx, ly, top in ((-0.46, 0.42, 0.90), (-0.40, 0.48, 0.84)):
        m.pipe("coat", BLACK, [(lx, ly + 0.06, 0.44), (lx, ly + 0.03, 0.66, 0.08), (lx, ly - 0.04, top)], 0.010, 8)
        m.add(turned([(0, 0.05), (0.022, 0.035, 0.015), (0.022, 0.015, 0.012), (0.009, 0), (0, 0)], 12), "plastic", RED if lx < -0.41 else BLACK,
              at(lx, ly - 0.05, top - 0.012))
    for px in (-0.80, -0.62):
        m.add(block(0.08, 0.11, 0.014, 0.004, 1), "rubber", BLACK, at(px, 0.60, 0.52, (50, 0, 0)))
        m.pipe("coat", BLACK, [(px, 0.62, 0.52), (px, 0.69, 0.60)], 0.008, 6)
    # a mirror out on the left and a grab rail at the dash
    mirror(m, (-1.00, 0.84, 1.33), 0.11, 0.18, [(-0.98, 0.74, 0.98), (-1.00, 0.82, 1.20, 0.05)])
    m.pipe("zinc", ZINC, [(-1.01, 0.64, 1.02), (-1.01, 0.62, 1.16, 0.04), (-1.01, 0.76, 1.16, 0.04), (-1.01, 0.77, 1.02)], 0.012, 8)


def ends(m, jacks_down):
    # front and back beams with their bumpers, lamps and hitch
    for y, way in ((NOSE, 1), (TAIL, -1)):
        for s, x0, x1 in ((-1, -1.04, -0.34), (1, 0.74, 1.04)):
            face = rounded(rectangle(x0, 0.27, x1, 0.70 if way > 0 else 0.772), 0.014)
            # seen from in front, the outline's x runs the other way round
            turn = facing((0, y - way * 0.006, 0), (0, way, 0))
            m.add(slab(face, 0.016, 0.004, 2), "paint", (1, 1, 1), turn @ bench.MIRROR if way > 0 else turn)
            m.box("rubber", BLACK, x0 + 0.02, x1 - 0.02, y + way * 0.008, y + way * 0.07, 0.29, 0.40, 0.018, 3)
            for x in (x0 + 0.10, x1 - 0.10):
                bolt(m, (x, y + way * 0.07, 0.345), (0, way, 0), 0.012)
        m.box("coat", BLACK, -0.34, 0.74, y - way * 0.08, y + way * 0.01, 0.30, 0.47, 0.012, 2)
        m.label("tape_red" if way < 0 else "tape_yellow", (0.20, y + way * 0.0115, 0.43), (0, way, 0), 0.90)
    # the fenders' noses slope down to the front face
    cap = polygon((1.915, 0.775), (NOSE - 0.004, 0.70), (NOSE - 0.004, 0.682), (1.915, 0.757))
    for x0, x1 in ((-1.03, -0.34), (0.74, 1.03)):
        m.add(slab(cap, x1 - x0, 0.004, 1), "paint", (1, 1, 1), side(cap, x0, x1))
    # a tube across the open front keeps straps and feet out of the channel
    m.pipe("coat", BLACK, [(-0.34, NOSE - 0.04, 0.62), (0.74, NOSE - 0.04, 0.62)], 0.022, 10)
    for x in (-0.84, 0.90):
        lamp(m, (x, NOSE + 0.008, 0.55), (0, 1, 0), 0.17, 0.12)
        lamp(m, (x * 1.04, TAIL - 0.008, 0.62), (0, -1, 0), 0.10, 0.10, "red", (0.75, 0.02, 0.015), round_=True)
        lamp(m, (x * 0.82, TAIL - 0.008, 0.62), (0, -1, 0), 0.075, 0.075, "amber", (1.0, 0.45, 0.02), round_=True)
    pintle(m, (0.20, TAIL - 0.085, 0.385), size=0.85)
    m.label("unit_belt", (-0.64, TAIL - 0.0085, 0.49), (0, -1, 0), 0.24)
    m.label("keep_clear", (0.89, TAIL - 0.0085, 0.49), (0, -1, 0), 0.24)
    # the two stabiliser jacks at the back
    lift = 0.0 if jacks_down else 0.14
    for x in (-0.42, 0.82):
        y = TAIL - 0.04
        m.box("coat", BLACK, x - 0.055, x + 0.055, y - 0.045, y + 0.045, 0.30, 0.58, 0.012, 2)
        m.pipe("chrome", (0.7, 0.72, 0.74), [(x, y, 0.13 + lift), (x, y, 0.32 + lift)], 0.028, 10)
        m.add(turned([(0, 0.045), (0.05, 0.04, 0.01), (0.10, 0.018, 0.006), (0.10, 0.0)], 18), "steel", STEEL, at(x, y, 0.09 + lift))


def belt_frame(m, front, back):
    """The conveyor, built flat along y with the belt's upper face at z = 0, then tilted to the two heights."""
    lean = math.degrees(math.atan2(front - back, LONG))
    end = LONG / 2
    r = 0.095
    with m.frame(at(BELT_X, 0.0, (front + back) / 2, (lean, 0, 0))):
        # the endless belt around its two rollers, with ribs across it
        band = stadium(-end + 0.12, -r, end - 0.12, -r, r).difference(stadium(-end + 0.12, -r, end - 0.12, -r, r - 0.012))
        m.add(slab(band, 0.61, 0.0), "rubber", BELT, side(band, -0.305, 0.305))
        ribs = int((LONG - 0.3) / 0.3)
        m.add(block(0.585, 0.022, 0.010, 0.004, 1), "rubber", (0.055, 0.055, 0.058),
              copies=[at(0, -end + 0.27 + 0.3 * k, 0.003) for k in range(ribs)], density=0.5)
        for y in (-end + 0.12, end - 0.12):
            m.add(turned([(0, 0.335), (0.03, 0.335), (0.03, 0.318), (0.083, 0.316, 0.006), (0.083, -0.316, 0.006), (0.03, -0.318), (0.03, -0.335), (0, -0.335)], 20),
                  "steel", STEEL, at(0, y, -r, (0, 90, 0)))
        for y in (-2.4, -0.8, 0.8, 2.4):
            m.pipe("zinc", ZINC, [(-0.34, y, -0.215), (0.34, y, -0.215)], 0.035, 10)
        m.box("coat", FRAME_DARK, -0.32, 0.32, -end + 0.30, end - 0.30, -0.075, -0.060, 0.002)
        for k in range(10):
            y = -3.6 + 0.8 * k
            m.box("coat", FRAME_DARK, -0.35, 0.35, y - 0.03, y + 0.03, -0.165, -0.110, 0.006)
        for s in (-1, 1):
            frame_side(m, s, end, r)
        handrail(m)
        front_end(m, end)
        back_end(m, end)


def frame_side(m, s, end, r):
    # the deep side beam in three pressed lengths, the guard above it and the tube that finishes it
    cuts = [-end + 0.02, -1.42, 1.30, end - 0.02]
    for y0, y1 in zip(cuts, cuts[1:]):
        m.box("paint", (1, 1, 1), s * 0.345, s * 0.445, y0 + 0.003, y1 - 0.003, -0.175, 0.005, 0.016, 2)
        m.box("paint", (1, 1, 1), s * 0.425, s * 0.452, y0 + 0.09, y1 - 0.09, -0.135, -0.035, 0.009, 2)
        for y in (y0 + 0.045, y1 - 0.045):
            for z in (-0.135, -0.035):
                bolt(m, (s * 0.445, y, z), (s, 0, 0), 0.011)
    guard = polygon((-end + 0.20, 0.0), (end - 0.20, 0.0), (end - 0.34, 0.135), (-end + 0.34, 0.135))
    m.add(slab(rounded(guard, 0.02), 0.008, 0.002, 1), "paint", (1, 1, 1), side(guard, s * 0.428, s * 0.436))
    m.add(block(0.008, 0.05, 0.13, 0.002, 1), "paint", (1, 1, 1), copies=[at(s * 0.443, -3.3 + 1.1 * k, 0.065) for k in range(7)], density=0.5)
    m.pipe("zinc", ZINC, [(s * 0.445, -end + 0.14, -0.01), (s * 0.448, -end + 0.34, 0.15, 0.06), (s * 0.448, end - 0.34, 0.15, 0.06),
                          (s * 0.445, end - 0.14, -0.01)], 0.019, 10)
    # skirt strip that keeps straps out of the belt's edge
    m.box("rubber", BLACK, s * 0.308, s * 0.345, -end + 0.25, end - 0.25, -0.004, 0.012, 0.003)
    m.box("rubber", BLACK, s * 0.41, s * 0.428, -end + 0.30, end - 0.30, 0.0, 0.035, 0.005)
    for y in (-end + 0.12, end - 0.12):
        m.box("steel", STEEL, s * 0.445, s * 0.462, y - 0.085, y + 0.085, -r - 0.055, -r + 0.055, 0.008, 2)
        m.add(turned([(0, 0.022), (0.022, 0.022, 0.005), (0.034, 0.008), (0.034, 0)], 14), "zinc", ZINC, facing((s * 0.462, y, -r), (s, 0, 0)))
        for dy in (-0.058, 0.058):
            bolt(m, (s * 0.462, y + dy, -r), (s, 0, 0), 0.012)
    way = (s, 0, 0)
    m.label("tape_yellow", (s * 0.4525, -2.75, -0.085), way, 1.40)
    m.label("tape_yellow", (s * 0.4525, 2.55, -0.085), way, 1.40)
    m.label("moving_parts", (s * 0.4525, -1.80, -0.085), way, 0.13)
    m.label("moving_parts", (s * 0.4525, 3.50, -0.085), way, 0.13)
    m.label("unit_belt" if s > 0 else "keep_clear", (s * 0.4525, 0.0, -0.085), way, 0.26)
    for y in (-3.75, -0.60, 0.65, 3.75):
        reflector(m, (s * 0.445, y, -0.085), way, 0.07, 0.04, *((RED, "red") if y < 0 else ((1.0, 0.45, 0.02), "amber")))


def handrail(m):
    """The folding rail on the left side, standing up."""
    x = -0.50
    posts = [-3.0, -1.6, -0.2, 1.2, 2.6]
    for y in posts:
        # the hinge bracket each post folds on, with its locking pin
        m.box("steel", STEEL, x + 0.005, x + 0.06, y - 0.06, y + 0.06, -0.13, -0.01, 0.012, 2)
        bolt(m, (x + 0.005, y, -0.07), (-1, 0, 0), 0.020)
        m.pipe("coat", RAIL, [(x, y, -0.09), (x, y, 0.92)], 0.024, 10, density=0.6)
        m.add(turned([(0, 0.04), (0.031, 0.04, 0.006), (0.031, -0.04, 0.006), (0, -0.04)], 12), "coat", BLACK, at(x, y, 0.06), density=0.5)
        m.pipe("zinc", ZINC, [(x, y, 0.07), (x - 0.045, y, 0.085, 0.01), (x - 0.045, y, 0.045)], 0.006, 6)
    m.pipe("coat", RAIL, [(x, posts[0] - 0.22, 0.56), (x, posts[0] - 0.14, 0.93, 0.12), (x, posts[-1] + 0.18, 0.93, 0.12), (x, posts[-1] + 0.26, 0.56)],
           0.028, 12, density=0.6)
    m.pipe("coat", RAIL, [(x, posts[0] - 0.20, 0.55), (x, posts[-1] + 0.24, 0.55)], 0.019, 10, density=0.6)
    for y, way in ((posts[0], 1), (posts[-1], -1)):
        m.pipe("coat", RAIL, [(x, y, 0.40), (x, y + way * 0.42, -0.02)], 0.016, 8, density=0.6)
        m.box("steel", STEEL, x + 0.005, x + 0.06, y + way * 0.42 - 0.04, y + way * 0.42 + 0.04, -0.07, 0.01, 0.008)


def front_end(m, end):
    # the bumper that touches the aircraft: thick rubber across the end and around its corners
    m.box("coat", BLACK, -0.44, 0.44, end - 0.05, end + 0.012, -0.205, -0.03, 0.012, 2)
    m.pipe("rubber", BLACK, [(-0.47, end - 0.30, -0.10), (-0.47, end + 0.052, -0.10, 0.10), (0.47, end + 0.052, -0.10, 0.10), (0.47, end - 0.30, -0.10)],
           0.048, 12)
    m.box("rubber", BLACK, -0.36, 0.36, end - 0.02, end + 0.055, -0.245, -0.165, 0.028, 3)
    control_box(m, -1, end - 0.55)


def back_end(m, end):
    m.box("coat", BLACK, -0.44, 0.44, -end - 0.012, -end + 0.04, -0.205, -0.06, 0.012, 2)
    for x in (-0.32, 0.32):
        m.box("rubber", BLACK, x - 0.075, x + 0.075, -end - 0.085, -end - 0.01, -0.19, -0.07, 0.022, 3)
    m.label("tape_red", (0, -end - 0.0125, -0.135), (0, -1, 0), 0.46)
    control_box(m, -1, -end + 0.55)
    # the belt's drive: a hydraulic motor on the right of the end roller, with its two hoses
    m.add(turned([(0, 0.11), (0.05, 0.11, 0.012), (0.065, 0.075), (0.065, 0.0), (0.08, 0.0), (0.08, -0.02), (0, -0.02)], 16), "coat", FRAME_DARK,
          at(0.482, -end + 0.12, -0.095, (0, 90, 0)))
    for dy in (-0.03, 0.03):
        m.pipe("rubber", BLACK, [(0.56, -end + 0.12 + dy, -0.09), (0.60, -end + 0.14 + dy, -0.09, 0.04), (0.56, -end + 0.45, -0.22, 0.1),
                                 (0.36, -end + 1.0, -0.20, 0.1), (0.20, -end + 2.3, -0.185)], 0.013, 6)


def control_box(m, s, y):
    """The box with levers and the stop button that a loader works at the end of the belt."""
    x = s * 0.505
    m.box("coat", FRAME_DARK, s * 0.445, s * 0.565, y - 0.14, y + 0.14, -0.155, 0.04, 0.018, 3)
    m.add(turned([(0, 0.03), (0.024, 0.03, 0.01), (0.032, 0.016, 0.004), (0.014, 0.012), (0.014, 0)], 16), "coat", RED, at(x, y - 0.08, 0.04))
    for dy in (0.015, 0.085):
        m.pipe("zinc", ZINC, [(x, y + dy, 0.04), (x - 0.02, y + dy, 0.115)], 0.007, 8)
        m.add(turned([(0, 0.02), (0.016, 0.014, 0.012), (0.014, -0.012, 0.01), (0, -0.018)], 10), "plastic", BLACK, at(x - 0.022, y + dy, 0.125))
    m.pipe("zinc", ZINC, [(x - 0.04, y - 0.155, -0.02), (x - 0.04, y - 0.155, 0.10, 0.04), (x - 0.04, y + 0.155, 0.10, 0.04), (x - 0.04, y + 0.155, -0.02)],
           0.010, 8)
    m.label("arrow", (s * 0.5655, y, -0.06), (s, 0, 0), 0.12)


def lifting(m, front, back):
    """Two pairs of arms hinged on the deck carry the frame, each pair pushed by its cylinder."""
    lean = math.degrees(math.atan2(front - back, LONG))
    for foot_y, top_y in ((0.05, 1.55), (-0.20, -1.70)):
        foot = (foot_y, 0.53)
        top = (top_y, height(top_y, front, back) - 0.215)
        for x in (BELT_X - 0.40, BELT_X + 0.40):
            a, b = (x, *foot), (x, *top)
            m.bar("coat", (0.16, 0.17, 0.19), a, b, 0.075, 0.115, 0.016, 2)
            for p in (a, b):
                m.add(turned([(0, 0.042), (0.052, 0.042, 0.008), (0.052, -0.042, 0.008), (0, -0.042)], 16), "coat", FRAME_DARK, at(*p, (0, 90, 0)))
                for s in (-1, 1):
                    bolt(m, (x + s * 0.042, p[1], p[2]), (s, 0, 0), 0.022)
            m.box("coat", FRAME_DARK, x - 0.05, x + 0.05, foot_y - 0.09, foot_y + 0.09, 0.482, 0.52, 0.006)
            with m.frame(at(x, top_y, top[1] + 0.03, (lean, 0, 0))):
                m.box("coat", FRAME_DARK, -0.038, 0.038, -0.08, 0.08, -0.035, 0.03, 0.006)
        for f in (0.0, 1.0):
            y, z = foot[0] + (top[0] - foot[0]) * f, foot[1] + (top[1] - foot[1]) * f
            m.pipe("steel", STEEL, [(BELT_X - 0.40, y, z), (BELT_X + 0.40, y, z)], 0.024, 10)
        half = (BELT_X - 0.40 + BELT_X + 0.40) / 2
        mid = (half, foot[0] + (top[0] - foot[0]) * 0.62, foot[1] + (top[1] - foot[1]) * 0.62)
        m.pipe("coat", FRAME_DARK, [(BELT_X - 0.40, mid[1], mid[2]), (BELT_X + 0.40, mid[1], mid[2])], 0.033, 10)
        # the cylinder: a painted barrel from the deck and a bright rod up to the cross tube
        base = (half, foot_y - 0.45 if top_y > 0 else foot_y + 0.40, 0.52)
        part = tuple(base[k] + (mid[k] - base[k]) * 0.62 for k in range(3))
        m.pipe("coat", BLACK, [base, part], 0.052, 14)
        m.pipe("chrome", (0.75, 0.77, 0.80), [part, mid], 0.028, 12)
        m.pipe("zinc", ZINC, [tuple(base[k] + (mid[k] - base[k]) * 0.58 for k in range(3)), part], 0.062, 14)
        for p in (base, mid):
            m.add(turned([(0, 0.07), (0.035, 0.07, 0.006), (0.035, -0.07, 0.006), (0, -0.07)], 12), "steel", STEEL, at(*p, (0, 90, 0)), density=0.5)
        m.box("coat", FRAME_DARK, half - 0.085, half + 0.085, base[1] - 0.06, base[1] + 0.06, 0.48, 0.50, 0.004)


def flat(wide, thick):
    """A flat strip's section for `pipe`."""
    return [(-wide / 2, -thick / 2), (wide / 2, -thick / 2), (wide / 2, thick / 2), (-wide / 2, thick / 2)]
