"""Grows the kinds of trees around BNA and draws them into two atlas pictures.

Run: /tmp/bl/bin/python grow.py REPOSITORY [kind ...]      (naming kinds redraws only those, for trying out)
Writes assets/trees/trees_color.png (colour without light, alpha), trees_relief.png (surface direction as
the camera sees it: x right, y up, z towards the camera; shade inside the crown in alpha) and atlas.json.

A tree is grown with its height as 1 and drawn once, from the front. Every branch and twig is a flat strip
that faces the camera, so the picture is exact for that view. The card in the game has the width of the tree
times its height, so every kind fills its cell and no pixel is wasted.
"""
import json
import math
import os
import random
import sys
import tempfile

import bpy
import numpy as np

CELL = 512
COLUMNS, ROWS = 4, 3
SAMPLES = 24
# margin of a cell, so that no neighbour bleeds in at small mip levels
MARGIN = 6


def add(a, b, f=1.0):
    return (a[0] + b[0] * f, a[1] + b[1] * f, a[2] + b[2] * f)


def unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def tilted(direction, angle, around):
    """A direction `angle` away from `direction`, turned `around` it."""
    side = unit(cross(direction, (0.0, 0.0, 1.0) if abs(direction[2]) < 0.95 else (1.0, 0.0, 0.0)))
    other = cross(direction, side)
    s = math.sin(angle)
    return unit(add(add((direction[0] * math.cos(angle), direction[1] * math.cos(angle), direction[2] * math.cos(angle)),
                        side, s * math.cos(around)), other, s * math.sin(around)))


class Drawing:
    """Strips and leaves of one or several trees, with the colour, normal and shade of every corner."""

    def __init__(self, seed):
        self.random = random.Random(seed)
        self.strips = []  # (points, radii, colours, crown, round_share)
        self.leaves = []  # (corners, colour, crown)
        self.crown = ((0.0, 0.0, 0.65), (0.4, 0.4, 0.35))

    def strip(self, points, radii, colour, round_share):
        self.strips.append((points, radii, colour, self.crown, round_share))

    def leaf(self, middle, along, across, colour):
        corners = [add(middle, along, -1.0), add(middle, across, 1.0), add(middle, along, 1.0), add(middle, across, -1.0)]
        self.leaves.append((corners, colour, self.crown))


class Habit:
    """What makes one kind of broadleaf tree. Lengths are in tree heights, angles in degrees."""

    def __init__(self, **values):
        self.fork = 0.3  # height where the trunk splits or the first limb leaves it
        self.leader = 0.8  # height where the trunk itself ends
        self.trunk = 0.022  # trunk radius at the foot
        self.limbs = 7
        self.angle = (35, 65)  # between a limb and the trunk
        self.rise = 0.35  # how strongly branches turn upwards
        self.wide = 0.42  # half width of the crown
        self.bottom = 0.25  # lowest point of the crown
        self.spread = (7, 6, 6)  # children on limbs, branches and branchlets
        self.twigs = 7
        self.twig_length = 0.042
        self.crooked = 0.22
        self.bark = (108, 97, 87)
        self.twig = (116, 98, 86)
        self.pale = None  # colour of the upper limbs, for sycamores
        self.__dict__.update(values)


def jitter(random_, colour, amount=0.12):
    f = 1.0 + random_.uniform(-amount, amount)
    return (min(colour[0] * f, 255), min(colour[1] * f, 255), min(colour[2] * f, 255))


def inside(crown, p):
    middle, half = crown
    far = math.sqrt(sum(((p[i] - middle[i]) / half[i]) ** 2 for i in range(3)))
    # lumps and bays, so that no crown ends in a smooth dome
    x, y, z = ((p[i] - middle[i]) / half[i] for i in range(3))
    return far * (1.0 + 0.13 * math.sin(7.0 * x + 2.0 * z) * math.sin(5.0 * z + 3.0 * y) + 0.08 * math.sin(11.0 * x - 9.0 * z))


def branch(drawing, habit, start, direction, length, radius, level, leaves):
    """One branch as a crooked line, with its children along it."""
    r = drawing.random
    pieces = [5, 5, 4, 3, 2][level]
    points, radii = [start], [radius]
    d = direction
    p = start
    for i in range(1, pieces + 1):
        wobble = habit.crooked * (1.0 + 0.25 * level)
        d = unit((d[0] + r.uniform(-wobble, wobble), d[1] + r.uniform(-wobble, wobble),
                  d[2] + r.uniform(-wobble, wobble) + habit.rise / pieces * (1.6 if level < 3 else 0.6)))
        p = add(p, d, length / pieces)
        # nothing grows out of the outline of the kind
        if level > 0 and inside(drawing.crown, p) > (1.0 if level == 1 else 1.12) + 0.09 * r.random():
            break
        points.append(p)
        radii.append(radius * (1.0 - 0.72 * i / pieces))
    if len(points) < 2:
        return
    if len(points) <= pieces:
        # cut short by the outline: it still ends thin, not as a stick
        radii = [radius * (1.0 - 0.8 * i / (len(points) - 1)) for i in range(len(points))]
    colour = jitter(r, habit.twig if level >= 3 else habit.bark, 0.14)
    if habit.pale is not None and level in (1, 2) and start[2] > habit.fork:
        colour = jitter(r, habit.pale, 0.08)
    drawing.strip(points, radii, colour, [0.9, 0.7, 0.4, 0.15, 0.05][level])
    if level >= 4:
        if leaves is not None:
            leaves(drawing, points)
        return
    count = habit.spread[level - 1] if level < 4 else habit.twigs
    turn = r.uniform(0, 6.3)
    for i in range(count):
        t = 0.18 + 0.82 * (i + r.random()) / count
        k = min(int(t * (len(points) - 1)), len(points) - 2)
        f = t * (len(points) - 1) - k
        base = add(points[k], (points[k + 1][0] - points[k][0], points[k + 1][1] - points[k][1], points[k + 1][2] - points[k][2]), f)
        along = unit(add(points[k + 1], points[k], -1.0))
        turn += 2.4
        out = tilted(along, math.radians(r.uniform(32, 68)), turn)
        if level == 3:
            child = habit.twig_length * r.uniform(0.55, 1.25)
        else:
            child = length * r.uniform(0.38, 0.6) * (1.0 - 0.45 * t)
        thick = min(radii[k], radii[k + 1]) * r.uniform(0.45, 0.65)
        branch(drawing, habit, base, out, child, thick, level + 1, leaves)
    # the branch goes on as its own last child, so no branch ends in a bare stick
    branch(drawing, habit, points[-1], d, habit.twig_length * 1.3 if level == 3 else length * 0.3, radii[-1], level + 1, leaves)


def broadleaf(drawing, habit, foot=(0.0, 0.0, 0.0), height=1.0, leaves=None):
    r = drawing.random
    start = len(drawing.strips), len(drawing.leaves)
    top = 1.0
    drawing.crown = ((0.0, 0.0, (habit.bottom + top) / 2), (habit.wide, habit.wide, (top - habit.bottom) / 2))
    # the trunk
    points, radii = [(0.0, 0.0, -0.01)], [habit.trunk * 1.35]
    lean = (r.uniform(-0.04, 0.04), r.uniform(-0.04, 0.04))
    steps = 10
    for i in range(1, steps + 1):
        z = habit.leader * i / steps
        points.append((lean[0] * z + r.uniform(-0.003, 0.003), lean[1] * z + r.uniform(-0.003, 0.003), z))
        radii.append(habit.trunk * (1.0 - 0.7 * z / habit.leader) if i > 0 else habit.trunk)
    drawing.strip(points, radii, habit.bark, 1.0)
    turn = r.uniform(0, 6.3)
    for i in range(habit.limbs):
        t = (i + 0.7 * r.random()) / habit.limbs
        z = habit.fork + (habit.leader - habit.fork) * t
        k = min(int(z / habit.leader * steps), steps - 1)
        f = z / habit.leader * steps - k
        base = add(points[k], (points[k + 1][0] - points[k][0], points[k + 1][1] - points[k][1], points[k + 1][2] - points[k][2]), f)
        turn += 2.4
        angle = math.radians(r.uniform(*habit.angle) * (1.0 - 0.4 * t))
        direction = (math.sin(angle) * math.cos(turn), math.sin(angle) * math.sin(turn), math.cos(angle))
        length = r.uniform(0.6, 1.15) * (habit.wide * 0.95 + (top - z) * 0.35)
        branch(drawing, habit, base, direction, length, radii[k] * r.uniform(0.55, 0.75), 1, leaves)
    branch(drawing, habit, points[-1], (0.0, 0.0, 1.0), (top - habit.leader) * 1.1, radii[-1], 1, leaves)
    move(drawing, start, foot, height)


def move(drawing, start, foot, height):
    """Scales what was drawn since `start` and stands it on `foot`."""
    def there(p):
        return (foot[0] + p[0] * height, foot[1] + p[1] * height, foot[2] + p[2] * height)

    def crown_there(crown):
        return (there(crown[0]), tuple(h * height for h in crown[1]))

    for i in range(start[0], len(drawing.strips)):
        points, radii, colour, crown, share = drawing.strips[i]
        drawing.strips[i] = ([there(p) for p in points], [v * height for v in radii], colour, crown_there(crown), share)
    for i in range(start[1], len(drawing.leaves)):
        corners, colour, crown = drawing.leaves[i]
        drawing.leaves[i] = ([there(p) for p in corners], colour, crown_there(crown))


def brown_leaves(drawing, points):
    r = drawing.random
    # leaves hang in bunches: whole boughs have them, others have dropped all
    p = points[-1]
    bunch = math.sin(p[0] * 17.0) + math.sin(p[2] * 23.0 + 1.0) + math.sin(p[1] * 19.0 + 2.0)
    if bunch < -0.7:
        return
    for _ in range(4 if bunch > 0.3 else 1):
        middle = add(points[r.randrange(len(points))], (r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1.3, 0.6)), 0.011)
        a = unit((r.uniform(-0.6, 0.6), r.uniform(-0.6, 0.6), -1.0))
        b = unit(cross(a, (r.uniform(-1, 1), r.uniform(-1, 1), 0.2)))
        colour = r.choice([(134, 103, 72), (116, 88, 64), (148, 118, 84), (101, 78, 58), (138, 98, 66)])
        size = r.uniform(0.0065, 0.0105)
        drawing.leaf(middle, (a[0] * size, a[1] * size, a[2] * size), (b[0] * size * 0.55, b[1] * size * 0.55, b[2] * size * 0.55),
                     jitter(r, colour))


def sprays(drawing, middle, out, size, colour, count, needle=False):
    """A tuft of foliage: many small slivers that point outwards from a middle."""
    r = drawing.random
    for _ in range(count):
        offset = (r.gauss(0, 0.45), r.gauss(0, 0.45), r.gauss(0, 0.3))
        at = add(middle, offset, size)
        if needle:
            a = unit((out[0] * 0.3 + r.uniform(-1, 1), out[1] * 0.3 + r.uniform(-1, 1), r.uniform(-0.4, 1.0)))
            long, thin = size * r.uniform(0.55, 0.95), 0.0013
        else:
            a = unit((out[0] + r.uniform(-0.7, 0.7), out[1] + r.uniform(-0.7, 0.7), r.uniform(0.2, 1.6)))
            long, thin = size * r.uniform(0.3, 0.6), size * 0.11
        b = unit(cross(a, (r.uniform(-1, 1), -1.0, r.uniform(-1, 1))))
        # the upper side of a tuft is lighter than what hangs below
        f = 1.0 + 0.3 * max(-1.0, min(1.0, offset[2] * 2.0))
        drawing.leaf(at, (a[0] * long, a[1] * long, a[2] * long), (b[0] * thin, b[1] * thin, b[2] * thin),
                     jitter(r, (colour[0] * f, colour[1] * f, colour[2] * f), 0.1))


def cedar(drawing, wide, ragged, colour, belly=0.22):
    """Eastern red cedar: a dense cone of upright sprays with a torn outline."""
    r = drawing.random
    bottom = 0.05
    drawing.crown = ((0.0, 0.0, 0.45), (wide, wide, 0.55))
    drawing.strip([(0, 0, -0.01), (0.005, 0, 0.45), (0.0, 0, 0.93)], [0.026, 0.014, 0.003], (92, 68, 52), 1.0)
    for i in range(430):
        t = r.random()
        z = bottom + (0.97 - bottom) * t
        # widest at the belly, then narrowing to a point
        reach = wide * (min(t / 0.22, 1.0) * 0.35 + 0.65) * (1.0 - max(t - belly, 0.0) / (1.02 - belly)) ** 0.7
        turn = r.uniform(0, 6.283)
        lobe = 1.0 + ragged * 2.2 * (math.sin(turn * 3 + z * 23) * 0.6 + math.sin(turn * 2 - z * 41) * 0.5)
        far = reach * lobe * math.sqrt(r.uniform(0.15, 1.0))
        out = (math.cos(turn), math.sin(turn), 0.0)
        at = (out[0] * far, out[1] * far, z + far * 0.15)
        drawing.strip([(0, 0, z - far * 0.4), at], [0.004, 0.001], (88, 70, 54), 0.2)
        sprays(drawing, at, out, 0.035 + 0.02 * (1.0 - t), colour, 26)
    for i in range(14):
        sprays(drawing, (r.uniform(-0.008, 0.008), r.uniform(-0.008, 0.008), 0.88 + 0.009 * i), (0, 0, 1), 0.02 - 0.001 * i, colour, 18)
    # old cedars split into several upright shoots, which tears the outline
    for k in range(7):
        x = r.uniform(-1.0, 1.0) * wide
        low = 0.3 + 0.55 * r.random() * (1.0 - 0.6 * abs(x) / wide)
        high = min(low + r.uniform(0.16, 0.32), 0.99)
        for i in range(12):
            z = low + (high - low) * i / 12.0
            sprays(drawing, (x * (1.0 + 0.1 * i / 12.0), r.uniform(-0.05, 0.02), z), (0, 0, 1), 0.028 * (1.0 - i / 15.0), colour, 14)


def pine(drawing):
    """Loblolly pine: a long clean trunk and an open crown of needle tufts at the top."""
    r = drawing.random
    drawing.crown = ((0.0, 0.0, 0.72), (0.24, 0.24, 0.3))
    drawing.strip([(0, 0, -0.01), (0.008, 0, 0.35), (-0.004, 0, 0.7), (0.0, 0, 0.97)], [0.023, 0.017, 0.01, 0.003], (112, 82, 62), 1.0)
    turn = 0.0
    for i in range(44):
        t = i / 43.0
        z = 0.42 + 0.53 * t + r.uniform(-0.02, 0.02)
        turn += 2.4 + r.uniform(-0.3, 0.3)
        reach = (0.24 * (1.0 - t * t * 0.85)) * r.uniform(0.65, 1.1) * (0.75 if t < 0.15 else 1.0)
        out = (math.cos(turn), math.sin(turn), 0.0)
        middle = (out[0] * reach * 0.6, out[1] * reach * 0.6, z + reach * 0.03)
        end = (out[0] * reach, out[1] * reach, z + reach * 0.28)
        drawing.strip([(0, 0, z - 0.02), middle, end], [0.006, 0.0038, 0.0015], (100, 78, 62), 0.4)
        for f in (0.45, 0.7, 0.85, 1.0):
            at = add((0, 0, z), (end[0], end[1], end[2] - z), f)
            at = add(at, (r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0, 1)), 0.022)
            sprays(drawing, at, out, 0.033, (50, 62, 42), 85, needle=True)
    sprays(drawing, (0, 0, 0.965), (0, 0, 1), 0.035, (50, 62, 42), 150, needle=True)
    # a few dead stubs below the crown
    for _ in range(7):
        z = r.uniform(0.2, 0.45)
        turn = r.uniform(0, 6.3)
        drawing.strip([(0, 0, z), (math.cos(turn) * 0.07, math.sin(turn) * 0.07, z + 0.01)], [0.004, 0.001], (112, 96, 82), 0.4)


def thicket(drawing):
    """Bush honeysuckle, saplings and brambles: many thin stems, with some leaves still on."""
    r = drawing.random
    habit = Habit(rise=0.22, crooked=0.3, spread=(5, 5, 4), twigs=4, twig_length=0.09, bark=(98, 88, 78), twig=(108, 94, 82))
    drawing.crown = ((0.0, 0.0, 0.42), (1.05, 0.7, 0.58))

    def late_leaves(d, points):
        if r.random() < 0.06:
            for _ in range(3):
                middle = add(points[-1], (r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)), 0.025)
                colour = r.choice([(108, 104, 64), (124, 108, 70), (88, 90, 56), (122, 96, 68)])
                d.leaf(middle, (0.014, 0, r.uniform(-0.01, 0.01)), (0, 0, 0.008), jitter(r, colour))

    # a few young trees stand well above the bushes, so that the outline is never a smooth mound
    for i in range(34):
        x = r.uniform(-0.62, 0.62)
        foot = (x, r.uniform(-0.45, 0.45), -0.02)
        direction = unit((r.uniform(-0.45, 0.45) + x * 0.35, r.uniform(-0.4, 0.4), 1.0))
        sapling = i % 7 == 0
        tall = r.uniform(0.85, 1.0) if sapling else r.uniform(0.25, 0.68)
        drawing.crown = ((x, 0.0, tall * 0.55), (0.24, 0.5, tall * 0.55))
        branch(drawing, habit, foot, direction, tall, 0.012, 1, late_leaves)
    # dead grass and weeds at the foot
    for i in range(650):
        x = r.uniform(-0.8, 0.8)
        foot = (x, r.uniform(-0.5, 0.5), -0.01)
        tip = add(foot, (r.uniform(-0.07, 0.07), r.uniform(-0.07, 0.07), r.uniform(0.04, 0.17) * (1.0 - 0.6 * abs(x))))
        drawing.strip([foot, tip], [0.0025, 0.001], jitter(r, (126, 110, 84), 0.2), 0.0)


HABITS = {
    # open-grown oak or hackberry: short trunk, heavy level limbs, very wide
    "spreading": Habit(fork=0.2, leader=0.62, trunk=0.03, limbs=8, angle=(45, 80), rise=0.3, wide=0.52, bottom=0.18,
                       crooked=0.26, bark=(108, 100, 92), twig=(102, 91, 83)),
    # tulip poplar from a forest: straight tall trunk, crown high and narrow
    "tall": Habit(fork=0.42, leader=0.88, trunk=0.019, limbs=12, angle=(30, 62), rise=0.3, wide=0.27, bottom=0.28,
                  crooked=0.22, spread=(6, 5, 5), twigs=6, bark=(122, 114, 105), twig=(104, 93, 85)),
    # elm: the trunk splits into steep limbs that fan out
    "vase": Habit(fork=0.24, leader=0.5, trunk=0.026, limbs=8, angle=(20, 42), rise=0.3, wide=0.4, bottom=0.28,
                  crooked=0.2, bark=(96, 89, 82), twig=(96, 85, 77)),
    # maple: an even round head with dense, reddish twigs
    "round": Habit(fork=0.25, leader=0.75, trunk=0.022, limbs=11, angle=(35, 68), rise=0.4, wide=0.37, bottom=0.24,
                   twigs=8, crooked=0.18, bark=(122, 112, 104), twig=(114, 91, 83)),
    # sycamore: crooked and open, with white upper limbs
    "sycamore": Habit(fork=0.3, leader=0.82, trunk=0.028, limbs=7, angle=(30, 70), rise=0.28, wide=0.36, bottom=0.27,
                      spread=(6, 5, 5), twigs=6, crooked=0.3, bark=(138, 126, 108), twig=(124, 106, 88), pale=(184, 176, 160)),
    "oak": Habit(fork=0.2, leader=0.68, trunk=0.028, limbs=9, angle=(40, 75), rise=0.3, wide=0.4, bottom=0.2,
                 crooked=0.28, bark=(94, 84, 75), twig=(104, 86, 72)),
}


def group(drawing, members):
    """Several bare forest trees shoulder to shoulder: (habit, x, depth, height)."""
    r = drawing.random
    for name, x, y, height in members:
        habit = Habit(**HABITS[name].__dict__)
        habit.bottom *= 0.7
        habit.fork *= 0.8
        habit.spread = (6, 5, 5)
        habit.twigs = 5
        broadleaf(drawing, habit, foot=(x, y, 0.0), height=height)
    # undergrowth closes the gap between the trunks
    under = Habit(rise=0.25, crooked=0.3, spread=(4, 4, 4), twigs=3, twig_length=0.05, bark=(108, 96, 84), twig=(122, 102, 86))
    xs = [m[1] for m in members]
    for i in range(16):
        x = r.uniform(min(xs) - 0.1, max(xs) + 0.1)
        drawing.crown = ((x, 0.0, 0.1), (0.2, 0.2, 0.18))
        branch(drawing, under, (x, r.uniform(-0.1, 0.1), 0.0), unit((r.uniform(-0.3, 0.3), 0, 1)), r.uniform(0.1, 0.24), 0.006, 1, None)


def one(name):
    def make(drawing):
        broadleaf(drawing, HABITS[name], leaves=brown_leaves if name == "oak" else None)
    return make


KINDS = [
    ("spreading", one("spreading")), ("tall", one("tall")), ("vase", one("vase")), ("round", one("round")),
    ("sycamore", one("sycamore")), ("oak_brown", one("oak")),
    ("cedar", lambda d: cedar(d, 0.14, 0.2, (46, 52, 36), belly=0.55)),
    ("cedar_broad", lambda d: cedar(d, 0.25, 0.3, (66, 60, 40))),
    ("pine", pine), ("thicket", thicket),
    ("group_a", lambda d: group(d, [("tall", -0.42, 0.05, 0.86), ("round", -0.08, -0.05, 1.0), ("vase", 0.3, 0.08, 0.84),
                                     ("tall", 0.55, -0.03, 0.72)])),
    ("group_b", lambda d: group(d, [("round", -0.45, 0.0, 0.68), ("spreading", -0.14, 0.1, 0.84), ("tall", 0.14, -0.08, 1.0),
                                     ("sycamore", 0.34, 0.05, 0.8), ("vase", 0.56, -0.05, 0.62)])),
]


def geometry(drawing):
    """Turns the strips and leaves into triangles that fill a square from -0.5 to 0.5 wide and 0 to 1 high.

    Returns corners, colours, normals, shades, triangles and the width of the tree for a height of 1.
    """
    top = max(max(p[2] for p in s[0]) for s in drawing.strips)
    side = max(max(abs(p[0]) for p in s[0]) for s in drawing.strips)
    if drawing.leaves:
        top = max(top, max(p[2] for leaf in drawing.leaves for p in leaf[0]))
        side = max(side, max(abs(p[0]) for leaf in drawing.leaves for p in leaf[0]))
    inner = 1.0 - 2.0 * MARGIN / CELL
    across, up = inner / (2.0 * side), inner / top
    aspect = 2.0 * side / top
    # the thinnest twig still covers this share of a pixel, else it breaks into dots
    thinnest = 0.36 / CELL / min(across, up)
    corners, colours, normals, shades, triangles = [], [], [], [], []

    def corner(p, colour, crown, own, share):
        middle, half = crown
        from_middle = unit(tuple((p[i] - middle[i]) / half[i] for i in range(3)))
        n = unit(add((from_middle[0] * (1 - share), from_middle[1] * (1 - share), from_middle[2] * (1 - share)), own, share))
        far = min(inside(crown, p), 1.0)
        # dark deep inside, behind and underneath
        shade = 0.45 + 0.55 * far ** 1.5
        shade *= 1.0 - 0.3 * max(0.0, min(1.0, (p[1] - middle[1]) / half[1] * 0.7 + 0.3))
        shade *= 0.82 + 0.18 * max(0.0, min(1.0, (p[2] - middle[2]) / half[2] + 0.7))
        shade = shade * (1 - share * 0.6) + share * 0.6 * 0.85
        corners.append((p[0] * across, p[1] * across, p[2] * up + MARGIN * 0.5 / CELL))
        colours.append(tuple((c / 255.0) for c in colour))
        # card axes: x right, y up, z towards the camera
        normals.append((n[0], n[2], -n[1]))
        shades.append(shade)

    for points, radii, colour, crown, share in drawing.strips:
        first = len(corners)
        for i, p in enumerate(points):
            along = add(points[min(i + 1, len(points) - 1)], points[max(i - 1, 0)], -1.0)
            sideways = unit((along[2], 0.0, -along[0])) if abs(along[0]) + abs(along[2]) > 1e-9 else (1.0, 0.0, 0.0)
            wide = max(radii[i], thinnest)
            for s in (-1.0, 1.0):
                own = unit((sideways[0] * s * 0.9, -0.45, sideways[2] * s * 0.9))
                corner(add(p, sideways, s * wide), colour, crown, own, share)
        for i in range(len(points) - 1):
            a = first + i * 2
            triangles += [(a, a + 1, a + 3), (a, a + 3, a + 2)]
    for leaf, colour, crown in drawing.leaves:
        first = len(corners)
        flat = unit(cross(add(leaf[2], leaf[0], -1.0), add(leaf[1], leaf[3], -1.0)))
        if flat[1] > 0:
            flat = (-flat[0], -flat[1], -flat[2])
        for p in leaf:
            corner(p, colour, crown, flat, 0.3)
        triangles += [(first, first + 1, first + 2), (first, first + 2, first + 3)]
    return (np.array(corners, np.float32), np.array(colours, np.float32), np.array(normals, np.float32),
            np.array(shades, np.float32), np.array(triangles, np.int32), aspect)


def studio():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.filter_width = 1.2
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = CELL
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.dither_intensity = 0.0
    camera = bpy.data.cameras.new("front")
    camera.type = "ORTHO"
    camera.ortho_scale = 1.0
    eye = bpy.data.objects.new("front", camera)
    eye.location = (0.0, -20.0, 0.5)
    eye.rotation_euler = (math.pi / 2, 0.0, 0.0)
    scene.collection.objects.link(eye)
    scene.camera = eye
    material = bpy.data.materials.new("flat")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    nodes.clear()
    attribute = nodes.new("ShaderNodeAttribute")
    emission = nodes.new("ShaderNodeEmission")
    output = nodes.new("ShaderNodeOutputMaterial")
    material.node_tree.links.new(attribute.outputs["Color"], emission.inputs["Color"])
    material.node_tree.links.new(emission.outputs["Emission"], output.inputs["Surface"])
    return scene, material, attribute


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def render(scene, material, attribute, corners, triangles, passes, folder):
    """Draws each pass of (name, values) and returns them as arrays of rows from the top, 0 to 1."""
    mesh = bpy.data.meshes.new("tree")
    mesh.vertices.add(len(corners))
    mesh.vertices.foreach_set("co", corners.ravel())
    mesh.loops.add(triangles.size)
    mesh.loops.foreach_set("vertex_index", triangles.ravel())
    mesh.polygons.add(len(triangles))
    mesh.polygons.foreach_set("loop_start", np.arange(0, triangles.size, 3, dtype=np.int32))
    mesh.update(calc_edges=True)
    mesh.materials.append(material)
    for name, values in passes:
        layer = mesh.attributes.new(name, "FLOAT_COLOR", "POINT")
        layer.data.foreach_set("color", np.c_[values, np.ones(len(values))].astype(np.float32).ravel())
    tree = bpy.data.objects.new("tree", mesh)
    scene.collection.objects.link(tree)
    drawn = []
    for name, _ in passes:
        attribute.attribute_name = name
        scene.view_settings.view_transform = "Standard" if name == "colour" else "Raw"
        scene.render.filepath = os.path.join(folder, name + ".png")
        bpy.ops.render.render(write_still=True)
        picture = bpy.data.images.load(scene.render.filepath, check_existing=False)
        picture.colorspace_settings.name = "Non-Color"
        pixels = np.empty(CELL * CELL * 4, np.float32)
        picture.pixels.foreach_get(pixels)
        bpy.data.images.remove(picture)
        drawn.append(pixels.reshape(CELL, CELL, 4)[::-1].copy())
    bpy.data.objects.remove(tree)
    bpy.data.meshes.remove(mesh)
    return drawn


def bleed(rgb, alpha):
    """Carries colour into the empty pixels, so that small mip levels do not fade to black or grey."""
    colour = rgb * alpha[..., None]
    weight = alpha.copy()
    filled = rgb.copy()
    have = alpha > 0.02
    size = 2
    while size <= CELL:
        blocks = CELL // size
        c = colour.reshape(blocks, size, blocks, size, 3).sum((1, 3))
        w = weight.reshape(blocks, size, blocks, size).sum((1, 3))
        mean = np.repeat(np.repeat(c / np.maximum(w, 1e-6)[..., None], size, 0), size, 1)
        here = np.repeat(np.repeat(w > 0.02, size, 0), size, 1) & ~have
        filled[here] = mean[here]
        have |= here
        size *= 2
    filled[~have] = colour.sum((0, 1)) / max(weight.sum(), 1e-6)
    return filled


def save(pixels, path):
    height, width = pixels.shape[:2]
    picture = bpy.data.images.new("atlas", width, height, alpha=True)
    picture.alpha_mode = "STRAIGHT"
    picture.colorspace_settings.name = "Non-Color"
    picture.pixels.foreach_set(pixels[::-1].astype(np.float32).ravel())
    picture.filepath_raw = path
    picture.file_format = "PNG"
    picture.save()
    bpy.data.images.remove(picture)


def load(path):
    picture = bpy.data.images.load(path, check_existing=False)
    picture.colorspace_settings.name = "Non-Color"
    width, height = picture.size
    pixels = np.empty(width * height * 4, np.float32)
    picture.pixels.foreach_get(pixels)
    bpy.data.images.remove(picture)
    return pixels.reshape(height, width, 4)[::-1].copy()


def main():
    repository = sys.argv[1]
    wanted = sys.argv[2:] or [name for name, _ in KINDS]
    out = os.path.join(repository, "assets", "trees")
    os.makedirs(out, exist_ok=True)
    scene, material, attribute = studio()
    shape = (ROWS * CELL, COLUMNS * CELL, 4)
    color, relief = np.zeros(shape, np.float32), np.zeros(shape, np.float32)
    about = {"columns": COLUMNS, "rows": ROWS, "kinds": [{"name": name, "width": 1.0} for name, _ in KINDS]}
    if sys.argv[2:] and os.path.exists(f"{out}/atlas.json"):
        color, relief = load(f"{out}/trees_color.png"), load(f"{out}/trees_relief.png")
        about = json.load(open(f"{out}/atlas.json"))
    with tempfile.TemporaryDirectory() as folder:
        for index, (name, make) in enumerate(KINDS):
            if name not in wanted:
                continue
            drawing = Drawing(1000 + index)
            make(drawing)
            corners, colours, normals, shades, triangles, aspect = geometry(drawing)
            passes = [("colour", linear(colours)), ("normal", normals * 0.5 + 0.5), ("shade", np.repeat(shades[:, None], 3, 1))]
            drawn = render(scene, material, attribute, corners, triangles, passes, folder)
            alpha = drawn[0][..., 3]
            row, column = divmod(index, COLUMNS)
            box = (slice(row * CELL, (row + 1) * CELL), slice(column * CELL, (column + 1) * CELL))
            color[box] = np.dstack([bleed(drawn[0][..., :3], alpha), alpha])
            relief[box] = np.dstack([bleed(drawn[1][..., :3], alpha), bleed(drawn[2][..., :3], alpha)[..., 0]])
            # the game pulls each card towards the ground photo relative to this, the kind's own mean colour (linear)
            mean = (linear(drawn[0][..., :3]) * alpha[..., None]).sum((0, 1)) / alpha.sum()
            about["kinds"][index] = {"name": name, "width": round(float(aspect), 3), "mean": [round(float(v), 4) for v in mean]}
            print(f"{name}: {len(triangles)} triangles, width {aspect:.2f}, covers {alpha.mean():.0%}", flush=True)
    save(color, f"{out}/trees_color.png")
    save(relief, f"{out}/trees_relief.png")
    json.dump(about, open(f"{out}/atlas.json", "w"), indent="\t")


if __name__ == "__main__":
    main()
