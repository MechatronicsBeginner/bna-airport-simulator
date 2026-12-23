"""The 737-800's landing gear: main and nose legs, wheels, doors, and the wells they fold into.

Body axes as in b738.py: x towards the tail, y up, z towards the left wing, metres. The legs hang free.
"""
import numpy as np
import shapely
from scipy.interpolate import CubicSpline

from b738_wing import lead_x, trail_x, wing_point
from meshes import Part, ears, outward

AXLE = np.array([0.29, -2.50, 2.86])
MAIN_RADIUS, MAIN_HALF, MAIN_RIM = 0.565, 0.21, 0.275
NOSE_AXLE = np.array([-15.50, -2.48, 0.0])
NOSE_RADIUS, NOSE_HALF, NOSE_RIM = 0.343, 0.098, 0.19
# the leg turns about this point until the outer wheel closes the hole in the belly
HINGE_MAIN = np.array([0.28, -0.62, 2.88])
FOLD_MAIN, FOLD_NOSE = 83.0, -95.0
# the holes in the lower skin for the stowed main gear, which the paint shader cuts out: the round pit (x, z, radius), the slot of the
# leg (front, rear, outer end) with a wide part at its hinge (front, inner end), and the height above which the skin stays whole
WELL = {"pit": (0.29, 1.07, 0.605), "slot": (0.09, 0.485, 3.06), "slot_wide": (-0.42, 2.66), "whole_above": (-0.9925, 0.15), "body_whole_above": (-0.62, 0.0)}
# how the torque links fold: the gap between their two hinges with the leg hanging free, and the length of one link
LINKS = {}


# ---------------------------------------------------------------- simple solids
def frame(d):
    """Two directions square to d."""
    side = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0])
    side /= np.linalg.norm(side)
    return side, np.cross(d, side)


def turned(part, material, a, b, profile, n=24, caps=True):
    """A turned piece on the line from a to b. The profile lists (share of the way, radius); a repeated share makes a step."""
    a, b = np.array(a, float), np.array(b, float)
    side, other = frame((b - a) / np.linalg.norm(b - a))
    t = np.linspace(0, 2 * np.pi, n + 1)
    circle = np.cos(t)[:, None] * side + np.sin(t)[:, None] * other
    rings = np.array([a + (b - a) * q + circle * r for q, r in profile])
    for k in range(len(rings) - 1):  # each cone by itself, so that steps stay sharp
        part.grid(material, rings[k:k + 2], flip=True)
    if caps:
        part.fan(material, rings[0][:-1], flip=True)
        part.fan(material, rings[-1][:-1])


def tube(part, material, a, b, r0, r1=None, n=20, caps=True):
    turned(part, material, a, b, [(0, r0), (1, r0 if r1 is None else r1)], n, caps)


def bar(part, material, a, b, wide, thick, flat, middle=1.0, bosses=0.0, web=0.0):
    """A forged link: a flat bar with rounded edges between two eyes. `flat` is the direction its eyes turn about."""
    a, b, flat = np.array(a, float), np.array(b, float), np.array(flat, float)
    d = (b - a) / np.linalg.norm(b - a)
    flat = flat - d * (flat @ d)
    flat /= np.linalg.norm(flat)
    across = np.cross(flat, d)
    q = np.linspace(0, 1, 9)
    size = wide * (1 + (middle - 1) * np.sin(np.pi * q) ** 0.8)
    t = np.linspace(0, 2 * np.pi, 17)
    ring = np.stack([np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.45, np.sign(np.sin(t)) * np.abs(np.sin(t)) ** 0.45], 1) / 2
    points = a + (b - a) * q[:, None, None] + across * (ring[None, :, :1] * size[:, None, None]) + flat * ring[None, :, 1:] * thick
    line = a + (b - a) * q[:, None]
    part.facing(material, points, line)
    if web:  # the hollow between the two rims of a forging, drawn as a darker recess
        for side in (-1, 1):
            strip = np.stack([line[1:-1] + across * (size[1:-1, None] * k) + flat * side * (thick / 2 + 0.0015) for k in (-web / 2, web / 2)], 1)
            part.facing("recess", strip, line[1:-1])
    for end in (a, b) if bosses else ():
        tube(part, material, end - flat * thick * 0.72, end + flat * thick * 0.72, bosses, n=18)
        tube(part, "steel", end - flat * thick * 0.86, end + flat * thick * 0.86, bosses * 0.45, n=12)


def hose(part, points, radius=0.009, material="soot"):
    """A bent pipe through some points."""
    p = np.array(points, float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    line = CubicSpline(s, p)(np.linspace(0, s[-1], 4 * len(p)))
    along = np.gradient(line, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along, [0.31, 0.12, 0.94])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(along, side)
    t = np.linspace(0, 2 * np.pi, 7)
    part.facing(material, line[:, None] + radius * (np.cos(t)[None, :, None] * side[:, None] + np.sin(t)[None, :, None] * other[:, None]), line)


def plate(part, material, corners, thick, back=None):
    """A flat plate from its outline, with a thickness along its own normal."""
    p = np.array(corners, float)
    n = np.cross(p[1] - p[0], p[-1] - p[0])
    n = n / np.linalg.norm(n) * thick
    loop = np.vstack([p, p[:1]])
    part.fan(material, p, flip=False)
    part.fan(back or material, p - n, flip=True)
    part.grid(back or material, np.stack([loop - n, loop]), flip=True)


# ---------------------------------------------------------------- wheels
def wheel(part, z, radius, half, rim, outward, main=True):
    """One tyre on its rim, turned about the axle."""
    cx, cy = part.pivot[0], part.pivot[1]

    def turn(material, profile, flip=False, n=48):
        q = np.array(profile, float)
        t = np.linspace(-np.pi, np.pi, n + 1)
        points = np.stack(np.broadcast_arrays(cx + q[:, :1] * np.sin(t), cy + q[:, :1] * np.cos(t), z + q[:, 1:] * outward), -1)
        part.grid(material, points, flip=flip == (outward < 0))
    groove, lanes = (0.011, 5) if main else (0.007, 4)
    tread = []
    for k in range(lanes):
        a, b = (-0.72 + 1.44 * (k + 0.06) / lanes) * half, (-0.72 + 1.44 * (k + 0.94) / lanes) * half
        crown = [radius - 0.10 * half * (abs(q) / half) ** 2.6 for q in (a, (a + b) / 2, b)]
        tread += [(crown[0] - groove, a - 0.0035), (crown[0], a), (crown[1], (a + b) / 2), (crown[2], b), (crown[2] - groove, b + 0.0035)]
    wall = [(0.972, 0.80), (0.950, 0.885), (0.915, 0.948), (0.87, 0.985), (0.80, 1.0), (0.73, 0.988), (0.66, 0.945), (0.60, 0.880), (0.555, 0.830), (rim / radius + 0.018, 0.80), (rim / radius + 0.004, 0.77)]
    profile = [(r * radius, -w * half) for r, w in reversed(wall)] + tread[1:-1] + [(r * radius, w * half) for r, w in wall]
    turn("tyre", profile, flip=True, n=96 if main else 72)
    if main:
        # the outer wheel half: flange, deep dish, a ring of vents, the hub and its cap
        face = [(rim + 0.010, 0.76), (rim + 0.016, 0.80), (rim + 0.012, 0.845), (rim - 0.004, 0.845), (rim - 0.014, 0.80), (rim - 0.020, 0.66), (rim * 0.885, 0.54), (rim * 0.84, 0.46),
                (rim * 0.60, 0.40), (rim * 0.555, 0.43), (rim * 0.50, 0.60), (rim * 0.46, 0.70), (rim * 0.40, 0.74)]
        turn("hub", [(r, w * half) for r, w in face], flip=True)
        turn("steel", [(rim * 0.405, 0.735 * half), (rim * 0.375, 0.80 * half), (rim * 0.30, 0.845 * half), (0.0, 0.86 * half)], flip=True, n=32)
        ring, holes, size, deep = 0.715 * rim, 9, 0.105 * rim, 0.435 * half
        bolts, bolt_ring = 18, 0.865 * rim
    else:
        face = [(rim + 0.006, 0.76), (rim + 0.010, 0.82), (rim + 0.004, 0.87), (rim - 0.006, 0.84), (rim - 0.014, 0.66), (rim * 0.80, 0.52), (rim * 0.58, 0.46), (rim * 0.50, 0.62), (rim * 0.36, 0.74), (0.0, 0.78)]
        turn("hub", [(r, w * half) for r, w in face], flip=True)
        ring, holes, size, deep = 0.69 * rim, 8, 0.10 * rim, 0.49 * half
        bolts, bolt_ring = 8, 0.83 * rim
    turn("soot", [(rim + 0.004, -0.78 * half), (rim * 0.95, -0.74 * half), (rim * 0.92, -0.2 * half), (rim * 0.3, -0.15 * half), (0.0, -0.15 * half)])
    for q in np.linspace(0, 2 * np.pi, holes, endpoint=False):
        middle = np.array([cx + ring * np.sin(q), cy + ring * np.cos(q), z + outward * deep])
        s = np.linspace(0, 2 * np.pi, 13)
        way = np.stack([np.cos(s) * size, np.sin(s) * size, 0 * s], 1)
        # a short raised collar with a dark bottom reads as a hole
        lift = np.array([0, 0, outward])
        part.facing("hub", np.stack([middle + way * 1.22 - lift * 0.004, middle + way * 1.12 + lift * 0.007]), np.stack([middle - lift * 0.05] * 2))
        part.facing("soot", np.stack([middle + way * 1.12 + lift * 0.007, middle + way * 1.0 + lift * 0.004]), np.stack([middle - lift * 0.5] * 2))
        part.fan("soot", (middle + way + lift * 0.0035)[:-1], flip=outward < 0)
    for q in np.linspace(0, 2 * np.pi, bolts, endpoint=False) + np.pi / bolts:
        spot = np.array([cx + bolt_ring * np.sin(q), cy + bolt_ring * np.cos(q), z + outward * (0.50 if main else 0.50) * half])
        tube(part, "steel", spot, spot + [0, 0, outward * (0.020 if main else 0.010)], 0.0105 if main else 0.006, n=6)


# ---------------------------------------------------------------- main leg
def build_main_gear():
    ax, ay, az = AXLE
    gear = Part("gear_main_l", tuple(HINGE_MAIN))
    slide = Part("slide_main_l", (0.285, -1.90, az), "gear_main_l")
    top, low = -0.46, -1.93
    way = lambda y: (y - top) / (low - top)
    turned(gear, "strut", (0.285, top, az), (0.285, low, az), [
        (0, 0.150), (way(-0.86), 0.146), (way(-0.90), 0.128), (way(-1.46), 0.126), (way(-1.50), 0.143), (way(-1.66), 0.143), (way(-1.70), 0.126), (way(-1.84), 0.126),
        (way(-1.845), 0.140), (1, 0.140)], 32)
    turned(gear, "steel", (0.285, -1.925, az), (0.285, -1.945, az), [(0, 0.118), (1, 0.112)], 28)
    tube(gear, "strut", (-0.42, -0.62, az), (0.74, -0.62, az), 0.085, n=24)  # the shaft the leg turns about
    # sliding half: polished cylinder, axle beam, axles
    tube(slide, "chrome", (0.285, -1.45, az), (0.287, -2.36, az), 0.098, n=32)
    turned(slide, "strut", (0.287, -2.30, az), (0.29, -2.62, az), [(0, 0.112), (0.12, 0.124), (0.55, 0.128), (0.85, 0.112), (1, 0.070)], 28)
    turned(slide, "strut", (ax, ay, az - 0.63), (ax, ay, az + 0.63), [(0, 0.052), (0.18, 0.060), (0.36, 0.084), (0.44, 0.112), (0.56, 0.112), (0.64, 0.084), (0.82, 0.060), (1, 0.052)], 24)
    links = torque_links("main_l", (0.455, -1.60, az), (0.455, -2.44, az), 0.215, 0.105, 0.040, 0.050, "gear_main_l", "slide_main_l")
    for y, part in ((-1.60, gear), (-2.44, slide)):  # the lugs that carry them
        for side in (-1, 1):
            bar(part, "strut", (0.36, y, az + 0.058 * side), (0.458, y, az + 0.058 * side), 0.095, 0.030, (0, 0, 1))
    # the folding brace towards the body, with the short link that locks it
    knee = np.array([0.30, -1.13, 2.17])
    bar(gear, "strut", (0.29, -1.58, az - 0.15), knee, 0.115, 0.075, (1, 0, 0), 1.12, 0.062, 0.45)
    bar(gear, "strut", knee, (0.31, -0.70, 1.50), 0.120, 0.080, (1, 0, 0), 1.15, 0.066, 0.45)
    bar(gear, "strut", knee + [0.0, 0.02, 0.05], (0.30, -0.86, 2.50), 0.060, 0.036, (1, 0, 0), 1.0, 0.034)
    bar(gear, "strut", (0.30, -0.86, 2.50), (0.30, -0.78, az - 0.12), 0.060, 0.036, (1, 0, 0), 1.0, 0.034)
    tube(gear, "steel", knee + [-0.075, 0.03, 0.02], (0.225, -0.80, 2.56), 0.022, n=12)
    # the brace towards the front
    turned(gear, "strut", (0.165, -1.60, az), (-0.36, -0.68, az), [(0, 0.045), (0.06, 0.062), (0.5, 0.066), (0.94, 0.062), (1, 0.045)], 20)
    for side in (-1, 1):
        bar(gear, "strut", (0.20, -1.575, az + 0.055 * side), (0.145, -1.625, az + 0.055 * side), 0.10, 0.026, (0, 0, 1))
    tube(gear, "steel", (0.165, -1.60, az - 0.085), (0.165, -1.60, az + 0.085), 0.026, n=12)
    # brake lines: down the leg in clips, then a loop that follows the sliding half
    for k, (dx, dz) in enumerate(((0.070, -0.118), (0.045, -0.130), (0.018, -0.136), (-0.010, -0.137))):
        hose(gear, [(0.285 + dx, -0.70, az + dz * 1.12), (0.285 + dx, -1.10, az + dz * 1.04), (0.285 + dx, -1.44, az + dz * 1.05), (0.285 + dx, -1.60, az + dz * 1.17), (0.285 + dx, -1.80, az + dz * 1.10)], 0.0085, "steel" if k % 2 else "soot")
    for y in (-1.00, -1.28):
        bar(gear, "steel", (0.265, y, az - 0.128), (0.375, y, az - 0.118), 0.020, 0.030, (0, 0, 1))
    for side in (-1, 1):
        hose(slide, [(0.31, -1.78, az - 0.145), (0.26, -1.98, az - 0.185 * 0.9), (0.20, -2.18, az + side * 0.10 - 0.05), (0.205, -2.36, az + side * 0.150), (0.23, -2.44, az + side * 0.205)], 0.0105)
        hose(slide, [(0.29, -1.78, az - 0.150), (0.235, -2.00, az - 0.165), (0.17, -2.22, az + side * 0.09 - 0.03), (0.165, -2.40, az + side * 0.14), (0.185, -2.50, az + side * 0.205)], 0.0085)
    # brakes: a stack of discs in its housing, which stays still while the wheels turn
    for side in (-1, 1):
        turned(slide, "steel", (ax, ay, az + side * 0.150), (ax, ay, az + side * 0.36), [
            (0, 0.120), (0.10, 0.165), (0.30, 0.178), (0.30, 0.205), (0.36, 0.205), (0.36, 0.190), (0.44, 0.190), (0.44, 0.205), (0.50, 0.205), (0.50, 0.190), (0.58, 0.190),
            (0.58, 0.205), (0.64, 0.205), (0.64, 0.190), (1, 0.190)], 32)
        for q in np.linspace(0, 2 * np.pi, 7, endpoint=False):  # the pistons that press them together
            spot = np.array([ax + 0.135 * np.sin(q), ay + 0.135 * np.cos(q), az + side * 0.168])
            turned(slide, "strut", spot + [0, 0, side * 0.03], spot - [0, 0, side * 0.045], [(0, 0.034), (0.75, 0.034), (1, 0.024)], 14)
    build_leg_door(gear, az)
    axle = Part("wheel_main_l", tuple(AXLE), "slide_main_l")
    wheel(axle, az + 0.43, MAIN_RADIUS, MAIN_HALF, MAIN_RIM, 1)
    wheel(axle, az - 0.43, MAIN_RADIUS, MAIN_HALF, MAIN_RIM, -1)
    return [gear, slide, axle] + links


def build_leg_door(gear, az):
    """The bowed panel that closes the slot in the wing. It rides on the outer side of the leg, on two short arms."""
    y = np.linspace(-0.74, -1.86, 12)
    half = np.interp(y, [-1.86, -1.74, -1.50, -0.74], [0.12, 0.185, 0.225, 0.235])
    q = np.linspace(-1, 1, 11)
    x = 0.29 + half[:, None] * q[None]
    z = az + 0.262 + 0.030 * (1 - q[None] ** 2) - 0.05 * np.clip((-1.55 - y[:, None]) / 0.31, 0, 1) ** 2
    outer = np.stack(np.broadcast_arrays(x, y[:, None], z), -1)
    inner = outer * [1, 1, 1] - [0, 0, 0.026]
    middle = (outer.mean(1) + inner.mean(1)) / 2
    gear.facing("white", outer, middle - [0, 0, 1])  # far points, because the bow of the panel is deeper than the panel is thick
    gear.facing("panel", inner, middle + [0, 0, 1])
    for a, b in ((outer[:, :1], inner[:, :1]), (outer[:, -1:], inner[:, -1:])):
        gear.facing("panel", np.concatenate([a, b], 1), middle)
    for a, b in ((outer[0], inner[0]), (outer[-1], inner[-1])):
        gear.facing("panel", np.stack([a, b]), np.stack([middle[len(middle) // 2]] * 2))
    for y0 in (-0.98, -1.30, -1.60):  # stiffeners across its inner side
        bar(gear, "panel", (0.11, y0, az + 0.240), (0.47, y0, az + 0.240), 0.030, 0.030, (0, 0, 1))
    for y0 in (-1.02, -1.56):
        for dx in (-0.075, 0.075):
            tube(gear, "strut", (0.285 + dx * 0.9, y0, az + 0.10), (0.29 + dx, y0 + 0.02, az + 0.245), 0.018, n=10)


def torque_links(name, top, bottom, reach, wide, narrow, thick, above, below):
    """Two hinged links that keep the wheels straight while the leg slides. They fold as the leg is pressed in."""
    knee = ((top[0] + reach), (top[1] + bottom[1]) / 2)
    upper, lower = Part(f"link_{name}_up".replace("_l_up", "_up_l"), top, above), Part(f"link_{name}_low".replace("_l_low", "_low_l"), bottom, below)
    for part, end in ((upper, top), (lower, bottom)):
        d = np.array([knee[0] - end[0], knee[1] - end[1], 0.0])
        size = np.linalg.norm(d)
        d /= size
        up = np.array([-d[1], d[0], 0.0])
        # a flat triangular forging: two rims that run together at the knee, a thinner web with two holes between them
        for side in (-1, 1):
            a = np.array([end[0], end[1], end[2] + wide * side])
            b = np.array([knee[0], knee[1], end[2] + narrow * side]) - d * 0.012
            bar(part, "strut", a, b, 0.042 * thick / 0.05, thick, up, 1.0)
        q = np.array([0.10, 0.92])
        rim = np.stack([[np.array([end[0], end[1], end[2]]) + d * size * s + np.array([0, 0, side * (wide + (narrow - wide) * s)]) for side in (-1, 1)] for s in q])
        for sign in (-1, 1):
            part.facing("strut", rim + up * sign * thick * 0.18, rim.mean(1))
            for s, r in ((0.30, 0.040), (0.55, 0.028)):
                hole = np.array([end[0], end[1], end[2]]) + d * size * s + up * sign * (thick * 0.18 + 0.002)
                t = np.linspace(0, 2 * np.pi, 15)[:-1]
                disc = hole + (np.cos(t)[:, None] * d + np.sin(t)[:, None] * np.array([0, 0, 1.0])) * r * thick / 0.05
                part.fan("recess", disc, flip=np.dot(np.cross(d, [0, 0, 1.0]), up * sign) < 0)
        tube(part, "steel", (end[0], end[1], end[2] - wide * 1.18), (end[0], end[1], end[2] + wide * 1.18), thick * 0.42, n=14)
        tube(part, "strut", (end[0], end[1], end[2] - wide * 1.02), (end[0], end[1], end[2] + wide * 1.02), thick * 0.62, n=16)
    turned(lower, "steel", (knee[0], knee[1], top[2] - narrow * 2.6), (knee[0], knee[1], top[2] + narrow * 2.6), [(0, thick * 0.4), (0.12, thick * 0.4), (0.12, thick * 0.68), (0.88, thick * 0.68), (0.88, thick * 0.4), (1, thick * 0.4)], 16)
    LINKS[name.split("_")[0]] = {"gap": top[1] - bottom[1], "arm": float(np.hypot(reach, (top[1] - bottom[1]) / 2)), "ahead": reach < 0}
    return [upper, lower]


# ---------------------------------------------------------------- nose leg
def build_nose_gear():
    ax, ay, _ = NOSE_AXLE
    gear = Part("gear_nose", (-15.50, -1.20, 0))
    turn = Part("gear_nose_turn", (-15.50, -1.95, 0), "gear_nose")
    slide = Part("slide_nose", (-15.50, -1.95, 0), "gear_nose_turn")
    top, low = -0.96, -1.90
    way = lambda y: (y - top) / (low - top)
    turned(gear, "strut", (-15.50, top, 0), (-15.50, low, 0), [(0, 0.105), (way(-1.28), 0.105), (way(-1.31), 0.090), (way(-1.66), 0.090), (way(-1.68), 0.118), (way(-1.86), 0.118), (1, 0.105)], 28)
    turned(gear, "strut", (-15.50, -1.20, -0.36), (-15.50, -1.20, 0.36), [(0, 0.045), (0.2, 0.055), (0.38, 0.085), (0.62, 0.085), (0.8, 0.055), (1, 0.045)], 18)
    # the folding brace ahead of the leg
    for side in (-1, 1):
        bar(gear, "strut", (-15.57, -1.62, 0.075 * side), (-16.05, -1.32, 0.115 * side), 0.060, 0.034, (0, 0, 1), 1.0, 0.030)
        bar(gear, "strut", (-16.05, -1.32, 0.115 * side), (-16.52, -1.04, 0.17 * side), 0.060, 0.034, (0, 0, 1), 1.0, 0.030)
    tube(gear, "strut", (-16.05, -1.32, -0.14), (-16.05, -1.32, 0.14), 0.026, n=12)
    tube(gear, "steel", (-16.05, -1.30, 0), (-15.60, -1.22, 0), 0.020, n=10)
    for side in (-1, 1):  # steering cylinders, close to the leg, with their rods on the turning collar
        turned(gear, "steel", (-15.80, -1.79, 0.150 * side), (-15.52, -1.79, 0.172 * side), [(0, 0.020), (0.04, 0.034), (0.90, 0.034), (0.92, 0.039), (1, 0.030)], 16)
        tube(gear, "chrome", (-15.53, -1.79, 0.171 * side), (-15.43, -1.79, 0.178 * side), 0.015, n=12)
        bar(gear, "strut", (-15.72, -1.79, 0.150 * side), (-15.56, -1.78, 0.06 * side), 0.060, 0.045, (0, 1, 0))
        hose(gear, [(-15.77, -1.76, 0.150 * side), (-15.70, -1.66, 0.135 * side), (-15.62, -1.50, 0.105 * side), (-15.60, -1.30, 0.09 * side), (-15.60, -1.05, 0.08 * side)], 0.006)
    turned(turn, "strut", (-15.50, -1.87, 0), (-15.50, -1.985, 0), [(0, 0.120), (0.6, 0.120), (1, 0.100)], 28)
    tube(slide, "chrome", (-15.50, -1.50, 0), (-15.50, -2.36, 0), 0.066, n=28)
    turned(slide, "strut", (-15.50, -2.30, 0), (-15.50, -2.57, 0), [(0, 0.076), (0.15, 0.088), (0.7, 0.088), (1, 0.050)], 24)
    turned(slide, "strut", (ax, ay, -0.285), (ax, ay, 0.285), [(0, 0.030), (0.2, 0.034), (0.36, 0.052), (0.44, 0.072), (0.56, 0.072), (0.64, 0.052), (0.8, 0.034), (1, 0.030)], 18)
    links = torque_links("nose", (-15.385, -1.92, 0), (-15.385, -2.42, 0), 0.20, 0.062, 0.026, 0.034, "gear_nose_turn", "slide_nose")
    for y, part in ((-1.92, turn), (-2.42, slide)):
        for side in (-1, 1):
            bar(part, "strut", (-15.45, y, 0.034 * side), (-15.383, y, 0.034 * side), 0.055, 0.018, (0, 0, 1))
    # the taxi light on a bracket ahead of the leg
    turned(gear, "strut", (-15.58, -1.52, 0), (-15.70, -1.52, 0), [(0, 0.050), (0.55, 0.098), (1, 0.104)], 24)
    turned(gear, "lamp", (-15.695, -1.52, 0), (-15.712, -1.52, 0), [(0, 0.094), (1, 0.080)], 24)
    axle = Part("wheel_nose", tuple(NOSE_AXLE), "slide_nose")
    wheel(axle, 0.205, NOSE_RADIUS, NOSE_HALF, NOSE_RIM, 1, False)
    wheel(axle, -0.205, NOSE_RADIUS, NOSE_HALF, NOSE_RIM, -1, False)
    doors = []
    for name, side in (("l", 1), ("r", -1)):
        door = Part(f"gear_nose_door_{name}", (-16.2, -1.09, 0.34 * side))
        x = np.linspace(-17.10, -15.34, 14)
        h = np.linspace(0, 1, 8)
        front = np.interp(x, [-17.10, -16.95, -15.45, -15.34], [0.72, 1, 1, 0.80])
        way_out = lambda sheet: np.stack([np.repeat(x[:, None], 8, 1), -1.09 - 0.40 * h[None] * front[:, None], side * (0.345 - sheet + 0.045 * np.sin(h * np.pi / 1.6))[None] + 0 * x[:, None]], -1)
        outer, inner = way_out(0.0), way_out(0.020)
        middle = (outer.mean(1) + inner.mean(1)) / 2
        door.facing("belly", outer, middle - [0, 0, side])
        door.facing("panel", inner, middle + [0, 0, side])
        door.facing("panel", np.stack([outer[:, -1], inner[:, -1]], 1), middle)
        for a, b in ((outer[0], inner[0]), (outer[-1], inner[-1])):
            door.facing("panel", np.stack([a, b]), np.stack([middle[7]] * 2))
        for x0 in (-16.80, -16.35, -15.85):
            bar(door, "panel", (x0, -1.12, side * 0.322), (x0, -1.44, side * 0.352), 0.030, 0.022, (0, 0, 1))
        for x0 in (-16.55, -15.72):
            tube(door, "strut", (x0, -1.22, side * 0.33), (x0, -1.02, side * 0.12), 0.013, n=8)
        doors.append(door)
    return [gear, turn, slide, axle] + links + doors


# ---------------------------------------------------------------- wells
def belly_skin(body_height):
    """The lower skin over x and z near the main wheels: the deeper one of body and wing."""
    def height(x, z):
        x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
        out = np.maximum(z, 1.45)
        c = np.clip((x - lead_x(out)) / (trail_x(out) - lead_x(out)), 0.01, 0.99)
        return np.minimum(body_height(x, z), np.where(z > 1.45, wing_point(out, c, -1)[..., 1], 9.0))
    return height


def build_wells(body, height):
    """What shows through the holes in the belly: a round pit for each main wheel with its rubber rim, ribs and pipes, and the slot of the leg."""
    x0, z0, radius = WELL["pit"]
    front, rear, end = WELL["slot"]
    wide, inner = WELL["slot_wide"]
    roof = -0.30
    room = shapely.box(front, z0, rear, end).union(shapely.box(wide, inner, rear, end)).difference(shapely.Point(x0, z0).buffer(radius + 0.02, 48))
    outline = np.array(shapely.segmentize(room, 0.12).exterior.coords)
    for side in (1, -1):
        t = np.linspace(0, 2 * np.pi, 73)
        x, z = x0 + (radius + 0.02) * np.cos(t), z0 + (radius + 0.02) * np.sin(t)
        low = height(x, z) + 0.004
        depth = np.linspace(0, 1, 5)[:, None]
        wall = np.stack([np.repeat(x[None], 5, 0), low + (roof - low) * depth, side * np.repeat(z[None], 5, 0)], -1)
        inward(body, "well", wall, np.stack([np.full(5, x0), wall[:, 0, 1], np.full(5, side * z0)], 1))
        body.facing("well", np.stack([np.stack([x, np.full(73, roof), side * z], 1), np.stack([np.full(73, x0), np.full(73, roof), np.full(73, side * z0)], 1)]), np.array([[x0, 5.0, 0]] * 2))
        # rubber rim against which the outer tyre seals
        rim = []
        for r, up in ((radius + 0.030, 0.012), (radius + 0.010, -0.010), (radius - 0.020, -0.006), (radius - 0.026, 0.030)):
            u, w = x0 + r * np.cos(t), z0 + r * np.sin(t)
            rim.append(np.stack([u, height(u, w) + up, side * w], 1))
        body.facing("rubber", np.array(rim), np.array([[x0, 6.0, side * z0]] * 4))
        # the leg's slot: walls round its outline, and a roof just under the upper skin of the wing
        top = lambda q: -0.665 + 0.14 * (q - 1.45)
        skin = height(outline[:, 0], outline[:, 1]) + 0.004
        wall = np.stack([np.stack([outline[:, 0], skin, side * outline[:, 1]], 1), np.stack([outline[:, 0], np.maximum(top(outline[:, 1]), skin + 0.02), side * outline[:, 1]], 1)])
        inward(body, "well", wall, np.array([[0.29, -0.8, side * 2.5]] * 2))
        ring = outline[:-1]
        body.add("well", np.stack([ring[:, 0], top(ring[:, 1]), side * ring[:, 1]], 1), ears(ring, up=side > 0))
        # ribs, beams and pipes on the roof
        for dx in (-0.38, -0.13, 0.13, 0.38):
            span = 0.94 * np.sqrt(radius ** 2 - dx ** 2)
            bar(body, "well", (x0 + dx, roof - 0.045, side * (z0 - span)), (x0 + dx, roof - 0.045, side * (z0 + span)), 0.09, 0.045, (1, 0, 0))
        for dz, r, material in ((-0.30, 0.020, "steel"), (-0.22, 0.012, "strut"), (-0.17, 0.012, "steel"), (0.10, 0.026, "strut"), (0.21, 0.012, "steel"), (0.30, 0.010, "strut")):
            span = 0.93 * np.sqrt(radius ** 2 - dz ** 2)
            tube(body, material, (x0 - span, roof - 0.115, side * (z0 + dz)), (x0 + span, roof - 0.115, side * (z0 + dz)), r, n=10)
        turned(body, "strut", (x0 + 0.20, roof - 0.17, side * (z0 - 0.02)), (x0 + 0.46, roof - 0.17, side * (z0 - 0.02)), [(0, 0.03), (0.08, 0.075), (0.9, 0.075), (1, 0.04)], 18)
        turned(body, "steel", (x0 - 0.42, roof - 0.16, side * (z0 + 0.16)), (x0 - 0.18, roof - 0.16, side * (z0 + 0.16)), [(0, 0.03), (0.1, 0.055), (0.9, 0.055), (1, 0.03)], 16)


def inward(part, material, points, middle):
    """A sheet that looks towards the points `middle`, one for each row."""
    part.grid(material, points, flip=np.sum(outward(points) * (np.asarray(middle, float)[:-1, None] - points[:-1, :-1])) < 0)


def gear_joints():
    """Axis, turn in degrees and slide in metres to fully folded, in body axes. Legs slide in metres and links fold in degrees."""
    still = (0, 0, 0)
    across = np.array([0, 0, 1.0])
    left = {
        "gear_main_l": (np.array([1.0, 0, 0]), FOLD_MAIN, still), "wheel_main_l": (across, 360, still), "slide_main_l": (across, 0, (0, 1.0, 0)),
        "link_main_up_l": (across, 1, still), "link_main_low_l": (across, 1, still)}
    middle = {
        "gear_nose": (across, FOLD_NOSE, still), "gear_nose_turn": (np.array([0, 1.0, 0]), 78, still), "wheel_nose": (across, 360, still), "slide_nose": (across, 0, (0, 1.0, 0)),
        "link_nose_up": (across, 1, still), "link_nose_low": (across, 1, still),
        "gear_nose_door_l": (np.array([1.0, 0, 0]), 90, still), "gear_nose_door_r": (np.array([-1.0, 0, 0]), 90, still)}
    return left, middle
