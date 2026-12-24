"""Hi-lift catering truck: a box body on scissor arms over the shared cab, with a platform that reaches the service door.

8.4 m long, 2.45 m wide. `body_height` is the box floor's: 2.75 m working, 1.25 m for driving, when the platform stands
folded against the front door and the stabilisers are drawn up.
"""
import math

import truck_cab
from fittings import *  # noqa: F403
from bench import Model, sheet

FRONT = 3.63                 # the cab's front panel
REAR = -2.25
BACK = -4.05                 # the back face of the frame
BOX_Y0, BOX_Y1 = -4.12, 1.76
HALF, HIGH = 1.225, 2.30
UNDER = 0.20                 # depth of the floor frame below the box
DECK = 0.96                  # the sub-frame on the truck that carries the lift
PIVOT, ARM = 1.30, 3.20      # the fixed pins' y and the scissor arms' length
NEAR = 4.02                  # front edge of the platform's floor; its bumper ends at 4.2
BLUE = (0.09, 0.22, 0.45)
FRAME = truck_cab.CHASSIS
ARMS = (0.16, 0.17, 0.19)
ALU = (0.62, 0.64, 0.66)


def build():
    return [truck("catering_truck", 2.75), truck("catering_truck_low", 1.25)]


def truck(name, body_height):
    working = body_height > 2.0
    m = Model(name, 2048)
    truck_cab.cab(m, FRONT, "unit_catering", BLUE, antenna=False)
    truck_cab.running_gear(m, FRONT, [REAR], BACK + 0.03)
    truck_cab.exhaust(m, FRONT)
    truck_cab.mudguard(m, REAR, REAR)
    truck_cab.tail_lamps(m, BACK)
    truck_cab.fuel_tank(m, -1, -0.10, 0.95)
    truck_cab.battery_box(m, -1, -0.95, 0.55)
    chassis_fit(m)
    lift(m, body_height)
    for y in (1.45, -3.45):
        stabilisers(m, y, working)
    body(m, body_height)
    if working:
        platform(m, body_height)
    else:
        folded_platform(m, body_height)
    return m


def chassis_fit(m):
    """The sub-frame of the lift, the hydraulic pack and the side guards."""
    for s in (-1, 1):
        m.box("coat", ARMS, s * 0.56, s * 0.80, -3.90, 1.55, DECK - 0.12, DECK - 0.055, 0.008, 1)
        for y in (-3.3, -1.0, 1.0):
            m.box("coat", FRAME, s * 0.40, s * 0.62, y - 0.05, y + 0.05, 0.83, DECK - 0.11, 0.008, 1)
        # aluminium side guards between the wheels
        for z in (0.46, 0.66):
            m.box("alloy", ALU, s * 1.15, s * 1.19, -1.62, 1.10, z, z + 0.09, 0.012, 1)
        for y in (-1.45, -0.25, 0.95):
            m.box("coat", FRAME, s * 1.12, s * 1.15, y - 0.03, y + 0.03, 0.46, 0.86, 0.006, 1)
            m.box("coat", FRAME, s * 0.46, s * 1.15, y - 0.025, y + 0.025, 0.80, 0.85, 0.006, 1)
        reflector(m, (s * 1.191, 0.90, 0.71), (s, 0, 0), 0.11, 0.045, (1.0, 0.45, 0.02), "amber")
        reflector(m, (s * 1.191, -1.42, 0.71), (s, 0, 0), 0.11, 0.045, (1.0, 0.45, 0.02), "amber")
    # the pump with its tank and valve block on the right
    m.box("coat", (0.85, 0.62, 0.04), 0.58, 1.05, -0.45, 0.35, 0.42, 0.79, 0.05, 2)
    m.label("hydraulic", (1.051, -0.05, 0.62), (1, 0, 0), 0.34)
    m.add(turned([(0, 0.035), (0.040, 0.035, 0.008), (0.050, 0.0)], 12), "coat", BLACK, at(0.82, 0.18, 0.79))
    m.box("alloy", (0.45, 0.46, 0.48), 0.60, 0.98, 0.45, 0.80, 0.48, 0.70, 0.025, 1)
    for k in range(4):
        m.pipe("chrome", (0.7, 0.7, 0.72), [(0.98, 0.51 + 0.08 * k, 0.60), (1.04, 0.51 + 0.08 * k, 0.60)], 0.012, 6)
        m.add(turned([(0, 0.03), (0.022, 0.025, 0.008), (0.02, 0.0)], 8), "plastic", BLACK, at(1.04, 0.51 + 0.08 * k, 0.60, (0, 90, 0)))
    m.label("stand_clear", (1.1915, 0.30, 0.71), (1, 0, 0), 0.13)
    m.label("stand_clear", (-1.1915, 0.30, 0.71), (-1, 0, 0), 0.13)


def lift(m, h):
    """Two scissors, one at each side, pinned at the front and rolling at the back, and the two rams that raise them."""
    low, high = DECK, h - UNDER - 0.045
    reach = math.sqrt(ARM ** 2 - (high - low) ** 2)
    back = PIVOT - reach
    mid = (PIVOT - reach / 2, (low + high) / 2)
    for s in (-1, 1):
        for x, a, b in ((s * 0.63, (PIVOT, low), (back, high)), (s * 0.73, (PIVOT, high), (back, low))):
            m.bar("coat", ARMS, (x, a[0], a[1]), (x, b[0], b[1]), 0.07, 0.115, 0.012, 1)
            for y, z in (a, b):
                m.add(turned([(0, 0.052), (0.045, 0.052), (0.055, 0.040), (0.055, -0.040), (0, -0.040)], 10), "steel", STEEL, at(x, y, z, (0, 90, 0)), density=0.4)
        # the middle pin, and the rails in which the rollers run
        m.add(turned([(0, 0.13), (0.035, 0.13), (0.06, 0.10), (0.06, -0.10), (0.035, -0.13), (0, -0.13)], 10), "steel", STEEL,
              at(s * 0.68, mid[0], mid[1], (0, 90, 0)), density=0.4)
        for z0 in (low - 0.085, high + 0.012):
            m.box("coat", FRAME, s * 0.585, s * 0.775, -2.15, PIVOT + 0.12, z0, z0 + 0.035, 0.006, 1)
    for t, a, b in ((0.22, (PIVOT, low), (back, high)), (0.80, (PIVOT, high), (back, low))):
        y, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        m.pipe("coat", ARMS, [(-0.70, y, z), (0.70, y, z)], 0.038, 8)
    # rams from the sub-frame to the cross tube of the rising arms
    t = 0.62
    top = (PIVOT - reach * t, low + (high - low) * t)
    base = (PIVOT - 0.05, low - 0.02)
    m.pipe("coat", ARMS, [(-0.70, top[0], top[1]), (0.70, top[0], top[1])], 0.045, 8)
    for x in (-0.30, 0.30):
        a, b = (x, base[0], base[1]), (x, top[0], top[1])
        joint = tuple(a[k] + (b[k] - a[k]) * 0.58 for k in range(3))
        m.pipe("coat", (0.09, 0.09, 0.10), [a, joint], 0.065, 12)
        m.pipe("chrome", (0.8, 0.82, 0.85), [joint, b], 0.038, 12)
        for p in (a, joint, b):
            m.add(turned([(0, 0.06), (0.05, 0.06), (0.072, 0.045), (0.072, -0.045), (0.05, -0.06), (0, -0.06)], 10), "steel", STEEL,
                  between(a, b) @ at(0, math.dist(a, p) - math.dist(a, b) / 2, 0, (0, 90 if p != joint else 0, 0) if p != joint else (-90, 0, 0)), density=0.4)
        m.pipe("rubber", BLACK, [(0.70, 0.40, 0.66), (x + 0.12, 0.55, 0.78, 0.1), (x + 0.09, base[0] - 0.12, base[1] - 0.05, 0.08), (x + 0.075, base[0] - 0.1, base[1] + 0.03)],
               0.016, 6, step=30.0)
        m.box("coat", FRAME, x - 0.09, x + 0.09, base[0] - 0.08, base[0] + 0.08, 0.80, base[1] - 0.04, 0.008, 1)


def stabilisers(m, y, working):
    foot = 0.0 if working else 0.30
    for s in (-1, 1):
        x = s * 1.10
        m.box("coat", ARMS, s * 0.42, s * 1.04, y - 0.065, y + 0.065, 0.70, 0.83, 0.012, 1)
        m.pipe("coat", (0.85, 0.62, 0.04), [(x, y, 0.88), (x, y, 0.45)], 0.068, 12)
        m.add(turned([(0, 0.02), (0.06, 0.02, 0.006), (0.075, 0.0)], 12), "coat", BLACK, at(x, y, 0.88))
        m.pipe("chrome", (0.8, 0.82, 0.85), [(x, y, 0.46), (x, y, foot + 0.07)], 0.042, 10)
        m.add(turned([(0, 0.085), (0.055, 0.075), (0.075, 0.05), (0.17, 0.038), (0.175, 0.0), (0, 0.0)], 14), "steel", STEEL, at(x, y, foot))
        m.pipe("rubber", BLACK, [(x - s * 0.05, y, 0.84), (s * 0.90, y + 0.02, 0.93, 0.06), (s * 0.60, y, 0.80)], 0.012, 6, step=45.0)
        m.label("stand_clear", (x + s * 0.0695, y, 0.66), (s, 0, 0), 0.09)


# ---------------------------------------------------------------- the box

def body(m, h):
    top = h + HIGH
    under_floor(m, h)
    for s in (-1, 1):
        x0, x1 = s * (HALF - 0.045), s * (HALF - 0.010)
        m.box("paint", (1, 1, 1), x0, x1, BOX_Y0 + 0.02, BOX_Y1 - 0.02, h, top, 0.006, 1)
        # rib lines, left out where the name's smooth panel lies
        ribs = [y for y in [BOX_Y0 + 0.42 + 0.42 * k for k in range(13)] if not -2.82 < y < 0.50]
        m.add(block(0.012, 0.055, HIGH - 0.22, 0.005, 1), "paint", (1, 1, 1), copies=[at(s * (HALF - 0.006), y, h + HIGH / 2) for y in ribs], density=0.8)
        m.box("paint", (1, 1, 1), s * (HALF - 0.014), s * (HALF - 0.002), -2.82, 0.50, h + 0.40, top - 0.30, 0.004, 1)
        m.label("catering_name", (s * (HALF - 0.002), -1.16, h + 1.36), (s, 0, 0), 3.05)
        # the frame of bright profiles round each wall, and the fleet's stripe
        for z0, z1 in ((h - 0.02, h + 0.10), (top - 0.09, top + 0.02)):
            m.box("alloy", ALU, s * (HALF - 0.05), s * HALF, BOX_Y0, BOX_Y1, z0, z1, 0.012, 1)
        m.box("coat", BLUE, s * (HALF - 0.012), s * (HALF + 0.001), BOX_Y0 + 0.07, BOX_Y1 - 0.07, h + 0.16, h + 0.30, 0.002, 1, density=0.5)
        for y in (BOX_Y0 + 0.035, BOX_Y1 - 0.035):
            m.box("alloy", ALU, s * (HALF - 0.07), s * HALF, y - 0.035, y + 0.035, h - 0.02, top + 0.02, 0.016, 2)
            truck_cab.marker(m, (s * (HALF + 0.006), y, top - 0.04), (s, 0, 0))
        rows = [(s * HALF, BOX_Y0 + 0.2 + 0.30 * k, h + 0.04) for k in range(19)]
        bolt(m, None, (s, 0, 0), 0.009, copies=rows)
    m.add(slab(rounded(rectangle(-HALF + 0.02, BOX_Y0 + 0.02, HALF - 0.02, BOX_Y1 - 0.02), 0.05), 0.06, 0.02, 2), "paint", place=at(0, 0, top - 0.015))
    for x in (-0.8, -0.4, 0.0, 0.4, 0.8):
        m.box("paint", (1, 1, 1), x - 0.04, x + 0.04, BOX_Y0 + 0.2, BOX_Y1 - 0.2, top + 0.035, top + 0.055, 0.008, 1, density=0.4)
    beacon(m, (-0.7, BOX_Y1 - 0.25, top + 0.045))
    beacon(m, (0.7, BOX_Y0 + 0.25, top + 0.045))
    rear_door(m, h, top)
    front_wall(m, h, top)


def under_floor(m, h):
    for s in (-1, 1):
        m.box("coat", ARMS, s * 0.58, s * 0.79, BOX_Y0 + 0.15, BOX_Y1 - 0.05, h - UNDER, h - 0.03, 0.012, 1)
        m.box("coat", FRAME, s * (HALF - 0.08), s * (HALF - 0.02), BOX_Y0 + 0.02, BOX_Y1 - 0.02, h - 0.09, h - 0.015, 0.008, 1)
    for y in [BOX_Y0 + 0.2 + 0.805 * k for k in range(8)]:
        m.box("coat", FRAME, -HALF + 0.05, HALF - 0.05, y - 0.035, y + 0.035, h - 0.10, h - 0.02, 0.008, 1, density=0.4)
    m.box("tread", (0.5, 0.51, 0.53), -HALF + 0.04, HALF - 0.04, BOX_Y0 + 0.04, BOX_Y1 - 0.04, h - 0.03, h + 0.005, 0.004, 1, density=0.3)


def rear_door(m, h, top):
    """A roll-up door of slats in its frame."""
    face = facing((0, BOX_Y0 + 0.045, 0), (0, -1, 0))
    wall = rectangle(-HALF + 0.05, h, HALF - 0.05, top - 0.05)
    hole = rectangle(-0.98, h + 0.10, 0.98, top - 0.26)
    m.add(slab(wall.difference(hole), 0.04, 0.006, 1), "paint", place=face)
    count = 15
    step = (top - 0.26 - h - 0.10) / count
    # one folded sheet: slats of their own would leave gaps that flicker from far away
    line = [(BOX_Y0 + 0.024, h + 0.10)]
    for k in range(count):
        foot = h + 0.10 + step * k
        line += [(BOX_Y0 + 0.010, foot + step * 0.16), (BOX_Y0 + 0.010, foot + step * 0.84), (BOX_Y0 + 0.024, foot + step)]
    m.add(sheet(line, 1.96, 0.003), "paint", (1, 1, 1), density=0.8)
    m.box("dark", SOOT, -0.98, 0.98, BOX_Y0 + 0.036, BOX_Y0 + 0.04, h + 0.10, top - 0.26, 0.0, density=0.3)
    for s in (-1, 1):
        m.box("alloy", ALU, s * 0.97, s * 1.04, BOX_Y0 - 0.012, BOX_Y0 + 0.02, h + 0.08, top - 0.24, 0.006, 1)
        lamp_at = (s * 1.11, BOX_Y0 + 0.004, h + 0.18)
        truck_cab.round_lens(m, lamp_at, (0, -1, 0), 0.055, "red", (0.75, 0.02, 0.015))
        truck_cab.round_lens(m, (s * 1.11, BOX_Y0 + 0.004, h + 0.34), (0, -1, 0), 0.055, "amber", (1.0, 0.45, 0.02))
        truck_cab.marker(m, (s * 0.85, BOX_Y0 + 0.004, top - 0.14), (0, -1, 0), (0.75, 0.02, 0.015), "red")
    handle(m, (-0.30, BOX_Y0 + 0.008, h + 0.36), (0.30, BOX_Y0 + 0.008, h + 0.36), (0, -1, 0), 0.05, 0.014)
    latch(m, (0.55, BOX_Y0 + 0.006, h + 0.22), (0, -1, 0))
    m.label("unit_catering", (0, BOX_Y0 - 0.001, top - 0.14), (0, -1, 0), 0.42)
    m.label("tape_red", (0, BOX_Y0 - 0.0005, h + 0.045), (0, -1, 0), 1.90)


def front_wall(m, h, top):
    """The wall to the platform with its sliding door, which has a window and a trolley behind it."""
    face = facing((0, BOX_Y1 - 0.045, 0), (0, 1, 0))
    wall = rectangle(-HALF + 0.05, h, HALF - 0.05, top - 0.05)
    hole = rectangle(-0.55, h + 0.02, 0.55, h + 2.00)
    m.add(slab(wall.difference(hole), 0.04, 0.006, 1), "paint", place=face)
    window = rounded(rectangle(-0.22, h + 1.25, 0.22, h + 1.70), 0.08)
    leaf = rectangle(-0.535, h + 0.03, 0.535, h + 1.99).difference(window)
    # a slab facing forward mirrors x, which does not matter for what is symmetric
    ahead = facing((0, BOX_Y1 - 0.030, 0), (0, 1, 0))
    m.add(slab(leaf, 0.028, 0.008, 1), "paint", place=ahead)
    rim = window.buffer(0.025).difference(window.buffer(-0.014))
    m.add(slab(rim, 0.012, 0.0), "rubber", BLACK, facing((0, BOX_Y1 - 0.006, 0), (0, 1, 0)), density=0.6)
    m.add(slab(window.buffer(0.004), 0.004, 0.0), "coat", (0, 0, 0), facing((0, BOX_Y1 - 0.014, 0), (0, 1, 0)), node="glass")
    m.box("zinc", ZINC, -0.20, 0.20, BOX_Y1 - 0.45, BOX_Y1 - 0.15, h, h + 1.45, 0.02, 1)
    m.box("dark", SOOT, -0.54, 0.54, BOX_Y1 - 0.60, BOX_Y1 - 0.56, h, h + 1.99, 0.0, density=0.3)
    handle(m, (0.40, BOX_Y1 - 0.002, h + 0.90), (0.40, BOX_Y1 - 0.002, h + 1.25), (0, 1, 0), 0.05, 0.015)
    m.box("alloy", ALU, -1.12, 0.75, BOX_Y1 - 0.01, BOX_Y1 + 0.035, h + 2.02, h + 2.09, 0.01, 1)


# ---------------------------------------------------------------- the platform

def platform(m, h):
    wide = 1.14
    y0, y1 = BOX_Y1, NEAR
    m.box("tread", (0.55, 0.56, 0.58), -wide + 0.04, wide - 0.04, y0, y1, h - 0.03, h + 0.005, 0.004, 1)
    for s in (-1, 1):
        # beams that carry it from the body's floor frame, deepest at the root
        beam = polygon((y0 - 0.30, h - 0.20), (y0 - 0.30, h - 0.02), (y1, h - 0.02), (y1, h - 0.09), (y0 + 0.40, h - 0.12), (y0, h - 0.20))
        m.add(slab(beam, 0.08, 0.008, 1), "coat", ARMS, side(beam, s * 0.56, s * 0.64))
        m.box("alloy", ALU, s * (wide - 0.05), s * wide, y0, y1, h - 0.10, h + 0.03, 0.012, 1)
        m.box("coat", (0.9, 0.65, 0.03), s * (wide - 0.012), s * (wide + 0.002), y0 + 0.02, y1 - 0.02, h - 0.07, h - 0.015, 0.002, 1)
        rails(m, s * (wide - 0.035), y0, y1, h)
        truck_cab.marker(m, (s * (wide + 0.006), y1 - 0.10, h - 0.045), (s, 0, 0))
        m.label("clearance", (s * (wide + 0.0025), y1 - 0.70, h - 0.043), (s, 0, 0), 0.34)
    for y in (y0 + 0.45, y0 + 1.25, y1 - 0.06):
        m.box("coat", ARMS, -wide + 0.04, wide - 0.04, y - 0.03, y + 0.03, h - 0.085, h - 0.028, 0.008, 1)
    # the rubber bumper that meets the aircraft, on its steel edge
    m.box("coat", ARMS, -wide, wide, y1 - 0.01, y1 + 0.05, h - 0.11, h + 0.01, 0.01, 1)
    m.pipe("rubber", BLACK, [(-wide - 0.01, y1 + 0.11, h - 0.05), (wide + 0.01, y1 + 0.11, h - 0.05)], 0.07, 12)
    for x in (-0.95, -0.32, 0.32, 0.95):
        m.box("rubber", BLACK, x - 0.05, x + 0.05, y1 + 0.03, y1 + 0.09, h - 0.10, h, 0.012, 1)
    # the front's short rails at both corners and the chain between them
    for s in (-1, 1):
        m.pipe("zinc", (0.9, 0.65, 0.03), [(s * 1.105, y1 - 0.05, h + 1.05), (s * 0.70, y1 - 0.05, h + 1.05, 0.06), (s * 0.70, y1 - 0.05, h)], 0.020, 8)
    m.pipe("steel", STEEL, [(-0.70, y1 - 0.05, h + 0.98), (0.0, y1 - 0.05, h + 0.83, 0.5), (0.70, y1 - 0.05, h + 0.98)], 0.008, 5)
    # the control stand
    m.box("coat", ARMS, -1.04, -0.90, y1 - 0.62, y1 - 0.42, h + 0.80, h + 1.05, 0.025, 1)
    m.box("coat", ARMS, -0.99, -0.95, y1 - 0.54, y1 - 0.50, h, h + 0.82, 0.008, 1)
    for k, color in enumerate(((0.75, 0.02, 0.01), (0.05, 0.35, 0.1), BLACK)):
        m.pipe("chrome", (0.7, 0.7, 0.72), [(-0.97, y1 - 0.58 + 0.06 * k, h + 1.05), (-0.97, y1 - 0.58 + 0.06 * k, h + 1.11)], 0.006, 5)
        m.add(turned([(0, 0.03), (0.018, 0.022, 0.008), (0.015, 0.0)], 8), "coat", color, at(-0.97, y1 - 0.58 + 0.06 * k, h + 1.10))


def rails(m, x, y0, y1, h):
    """Folding rails: posts on hinge feet, top and middle bar in safety yellow, and a board at the floor."""
    yellow = (0.95, 0.66, 0.04)
    ys = [y0 + 0.08, y0 + 0.78, y0 + 1.50, y1 - 0.05]
    for y in ys:
        m.box("coat", FRAME, x - 0.04, x + 0.04, y - 0.035, y + 0.035, h, h + 0.05, 0.008, 1)
        m.pipe("coat", yellow, [(x, y, h + 0.04), (x, y, h + 1.05)], 0.019, 8)
    for z in (h + 0.55, h + 1.065):
        m.pipe("coat", yellow, [(x, ys[0] - 0.02, z), (x, ys[-1] + 0.02, z)], 0.021, 8)
    m.box("alloy", ALU, x - 0.008, x + 0.008, y0, y1, h + 0.015, h + 0.13, 0.003, 1)


def folded_platform(m, h):
    """For driving, the platform stands up in front of the door, its bumper on top and its rails laid against it."""
    wide, y = 1.14, BOX_Y1 + 0.045
    m.box("tread", (0.55, 0.56, 0.58), -wide + 0.04, wide - 0.04, y, y + 0.028, h, h + 1.95, 0.004, 1)
    for s in (-1, 1):
        m.box("alloy", ALU, s * (wide - 0.05), s * wide, y - 0.01, y + 0.045, h - 0.03, h + 1.97, 0.012, 1)
        for x in (s * 0.60,):
            m.box("coat", ARMS, x - 0.04, x + 0.04, y + 0.025, y + 0.065, h - 0.10, h + 1.90, 0.01, 1)
        m.pipe("coat", (0.95, 0.66, 0.04), [(s * 1.05, y + 0.052, h + 0.10), (s * 1.05, y + 0.052, h + 1.80, 0.06), (s * 0.72, y + 0.052, h + 1.80, 0.06),
                                           (s * 0.72, y + 0.052, h + 0.10)], 0.018, 8)
    m.pipe("rubber", BLACK, [(-wide - 0.01, y + 0.02, h + 2.02), (wide + 0.01, y + 0.02, h + 2.02)], 0.065, 12)
    m.label("clearance", (0.0, y + 0.029, h + 1.55), (0, 1, 0), 0.60)
