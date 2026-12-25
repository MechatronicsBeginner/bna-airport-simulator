"""What shows behind the 737's open doors: on its right side both cargo holds with bags in them and the galleys behind the service doors, on
the left the entrance for passengers with the inside of its door.

Built in the aircraft's own axes, so that every piece stands where it belongs when it is hung on the aircraft at its zero point:
x right, y towards the nose, z up. The places of the doors come from tools/hangar/doors.py, the shape of the skin from the finished aircraft.
"""
import json
import math
import random
import struct
import sys
from pathlib import Path

import numpy as np
from embreex.mesh_construction import TriangleMesh
from embreex.rtcore_scene import EmbreeScene
from fittings import *  # noqa: F403
from bench import MIRROR, Model, Raw, _pieces, hull, rectangle, rounded, sheet

import cart

REPOSITORY = Path(__file__).resolve().parents[3]
sys.path.append(str(REPOSITORY / "tools/hangar"))
from doors import OPENINGS  # noqa: E402

LINING = (0.70, 0.70, 0.66)
BATTEN = (0.56, 0.57, 0.57)
FLOOR = (0.50, 0.51, 0.52)
NAVY = (0.012, 0.022, 0.075)
SKIN_WHITE = (0.80, 0.81, 0.82)
SHELL = (0.66, 0.66, 0.63)
TROLLEY = (0.60, 0.61, 0.62)
STRAP = (0.50, 0.30, 0.03)

WALL = 0.16  # from the skin in to the lining, measured level
FRAMES = 0.508  # the body's frames stand 20 inches apart
HOLD_HIGH = 1.10
CABIN_HIGH = 2.10


def build():
    skin = Skin()
    return [hold("hold_front", skin, 1.95, 1.95), hold("hold_rear", skin, 1.95, 1.20), galley("galley_front", skin), galley("galley_rear", skin),
            entrance(skin), entry_lining(skin)]


class Skin:
    """How far the aircraft's skin is from its middle, from rays against the finished model."""

    def __init__(self, aircraft="b738"):
        raw = (REPOSITORY / f"assets/aircraft/{aircraft}/{aircraft}.glb").read_bytes()
        size = struct.unpack("<I", raw[12:16])[0]
        doc, data = json.loads(raw[20:20 + size]), raw[28 + size:]
        kinds, widths = {5126: "<f4", 5125: "<u4", 5123: "<u2"}, {"SCALAR": 1, "VEC3": 3}

        def read(index):
            a = doc["accessors"][index]
            view = doc["bufferViews"][a["bufferView"]]
            start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
            return np.frombuffer(data, kinds[a["componentType"]], a["count"] * widths[a["type"]], start).reshape(-1, widths[a["type"]])

        body = next(doc["meshes"][n["mesh"]] for n in doc["nodes"] if n.get("name") == "body")
        piece = next(p for p in body["primitives"] if doc["materials"][p["material"]]["name"] == "body")
        points, triangles = read(piece["attributes"]["POSITION"]), read(piece["indices"]).reshape(-1, 3)
        self.scene = EmbreeScene()
        self.mesh = TriangleMesh(self.scene, points[triangles].astype(np.float32))
        self.known = {}

    def out(self, y, z):
        """0 where the body is higher or lower than this place."""
        key = (round(y, 4), round(z, 4))
        if key not in self.known:
            far = self.scene.run(np.array([[5.0, z, -y]], np.float32), np.array([[-1.0, 0.0, 0.0]], np.float32), query="DISTANCE")[0]
            self.known[key] = 5.0 - float(far) if far < 5.0 else 0.0
        return self.known[key]


def opening(name):
    """The door's outline seen from the side, as (y, z)."""
    front, low, rear, high, corner, _side = OPENINGS[name]
    return rounded(rectangle(-rear, low, -front, high), corner), -(front + rear) / 2, low, high


def curved(shape, place, step=0.12, inward=True):
    """A flat outline (y, z) laid on a curved wall: `place` gives x. Cut into level strips, so that it bends."""
    _, z0, _, z1 = shape.bounds
    count = max(1, math.ceil((z1 - z0) / step))
    points, faces, pattern = [], [], []
    for k in range(count):
        strip = shape.intersection(rectangle(-99, z0 + (z1 - z0) * k / count, 99, z0 + (z1 - z0) * (k + 1) / count))
        for piece in _pieces(strip):
            if piece.area < 1e-7:
                continue
            ring = list(piece.exterior.coords)[:-1]
            # seen from outside, along -x, y runs to the left
            if piece.exterior.is_ccw == inward:
                ring.reverse()
            faces.append(list(range(len(points), len(points) + len(ring))))
            points += [(place(y, z), y, z) for y, z in ring]
            pattern.append([(y, z) for y, z in ring])
    return welded(Raw(points, faces, pattern))


def welded(raw):
    """Corners at the same place become one, so that light runs smoothly over them."""
    keys, order = {}, []
    for p in raw.points:
        order.append(keys.setdefault(tuple(np.round(p, 5)), len(keys)))
    points = np.array(list(keys))
    return Raw(points, [[order[i] for i in f] for f in raw.faces], raw.pattern)


def ring(shape):
    line = list(shape.exterior.coords)[:-1]
    return line if shape.exterior.is_ccw else line[::-1]


def band(first, second):
    """Quads between two closed lines with the same number of points. They face the middle of a line that runs round it to the left, seen from +x."""
    n = len(first)
    return Raw(list(first) + list(second), [[k, (k + 1) % n, n + (k + 1) % n, n + k] for k in range(n)])


def surround(m, shape, skin, deep, kind="coat", color=BATTEN):
    """The thickness of the body around an opening, its rubber seal and the metal lip outside."""
    line = ring(shape)
    outer = [(skin.out(y, z) - 0.004, y, z) for y, z in line]
    inner = [(skin.out(y, z) - deep, y, z) for y, z in line]
    m.add(band(outer, inner), kind, color, density=0.8)
    wide = ring(shape.buffer(0.028, quad_segs=6))
    m.add(strip_around(line, wide, skin, 0.0035), "alloy", (0.62, 0.63, 0.64), density=0.7)
    seal = [(skin.out(y, z) - deep * 0.55, y, z) for y, z in ring(shape.buffer(-0.010))]
    m.pipe("rubber", BLACK, seal, 0.016, 6, closed=True, caps=False, density=0.4)


def strip_around(line, wide, skin, proud):
    """A flat strip on the skin between an outline and a wider one."""
    from shapely.geometry import Polygon  # noqa: PLC0415
    frame = Polygon(wide).difference(Polygon(line))
    return curved(frame, lambda y, z: skin.out(y, z) + proud, 0.10, inward=False)


# ---------------------------------------------------------------- cargo holds

def hold(name, skin, ahead, behind):
    m = Model(name, 1024)
    m.stands = False
    shape, middle, low, _high = opening(name)
    floor, top = low - 0.012, low + HOLD_HIGH
    y0, y1 = middle - behind, middle + ahead

    def lining(y, z):
        return max(skin.out(y, z) - WALL, 0.12)

    room(m, shape, lining, y0, y1, floor, top)
    surround(m, shape, skin, WALL)
    sill(m, name, skin, middle, low)
    leaf_above(m, middle, lining, top)
    lamps(m, middle, top)
    door_net(m, middle, lining, floor, top)
    rng = random.Random(name)
    pile(m, rng, lining, middle + 0.74, y1, 1, floor, top)
    pile(m, rng, lining, middle - 0.74, y0, -1, floor, top)
    return m


def room(m, door, lining, y0, y1, floor, top):
    """Lined walls with a batten at every frame, floor panels and a ceiling."""
    marks = [y0] + [y0 + FRAMES * k for k in range(1, int((y1 - y0 - 0.1) / FRAMES) + 1)] + [y1]
    for a, b in zip(marks, marks[1:]):
        # the batten is a strip of the wall itself, because a thin one on top of it would flicker from far away
        for from_, to, kind, color in ((a, b - 0.045, "plastic", LINING), (b - 0.045, b, "alloy", BATTEN)):
            field = rectangle(from_, floor, to, top)
            m.add(curved(field.difference(door), lining, 0.14), kind, color, density=0.6)
            left = curved(field, lambda y, z: lining(y, z), 0.14)
            m.add(left, kind, color, place=MIRROR, density=0.4)
        m.add(level(a + 0.004, b - 0.004, lining, floor, True), "alloy", FLOOR, density=0.7)
        m.add(level(b - 0.004, b + 0.004, lining, floor, True), "dark", SOOT, density=0.2)
        m.add(level(a, b, lining, top, False), "plastic", LINING, density=0.4)
    for y, way in ((y0, 1), (y1, -1)):
        steps = [floor + (top - floor) * k / 6 for k in range(7)]
        line = [(lining(y, z), y, z) for z in steps] + [(-lining(y, z), y, z) for z in reversed(steps)]
        m.add(Raw(line, [list(range(len(line)))[::-way]]), "plastic", LINING, density=0.4)


def level(y0, y1, lining, z, up):
    a, b = lining(y0, z), lining(y1, z)
    ring_ = [(-a, y0, z), (a, y0, z), (b, y1, z), (-b, y1, z)]
    return Raw(ring_, [[0, 1, 2, 3] if up else [3, 2, 1, 0]])


def sill(m, name, skin, middle, low):
    """The steel plate that takes the knocks of the bags, over the lower edge and a little down the skin."""
    half = 0.50
    line = []
    for depth, z in ((0.17, low + 0.006), (-0.006, low + 0.006), (-0.012, low - 0.010), (-0.010, low - 0.085)):
        line.append((depth, z))
    raw = []
    for y in (middle - half, middle, middle + half):
        raw.append([(skin.out(y, min(z, low)) - d, y, z) for d, z in line])
    points = [p for row in raw for p in row]
    n = len(line)
    faces = [[r * n + k, r * n + k + 1, (r + 1) * n + k + 1, (r + 1) * n + k] for r in range(2) for k in range(n - 1)]
    m.add(Raw(points, [f[::-1] for f in faces]), "steel", STEEL, density=0.9)
    for y in (middle - 0.35, middle + 0.35):
        z = low - 0.055
        m.add(turned([(0, 0.004), (0.010, 0.003), (0.012, 0)], 8), "zinc", ZINC, facing((skin.out(y, z) + 0.010, y, z), (1, 0, -0.6)), density=0.3)


def leaf_above(m, middle, lining, top):
    """The door swings in and up. Its painted outside looks down from the ceiling, its frame hides above it."""
    x1 = lining(middle, top - 0.10) - 0.16
    bow = [(x1, top - 0.055), (x1 - 0.30, top - 0.115, 0.5), (x1 - 0.62, top - 0.135, 0.5), (x1 - 0.96, top - 0.085)]
    for part, color, a, b in (("paint", SKIN_WHITE, 0, 2), ("paint", NAVY, 1, 4)):
        piece = [p[:2] for p in bow[a:b]]
        # sheet() runs along x, the door along y
        with m.frame(at(0, middle, 0, (0, 0, 90))):
            m.add(sheet([(-x, z) for x, z in piece], 1.18, 0.012), part, color, density=0.7)
    for y in (middle - 0.52, middle, middle + 0.52):
        m.bar("plastic", (0.40, 0.44, 0.33), (x1 - 0.06, y, top - 0.045), (x1 - 0.90, y, top - 0.070), 0.035, 0.05, density=0.4)
    m.box("coat", BLACK, x1 - 0.86, x1 - 0.76, middle - 0.09, middle + 0.09, top - 0.128, top - 0.108, 0.006, 1, density=0.4)


def lamps(m, middle, top):
    for y in (middle - 1.05, middle + 0.0, middle + 1.05):
        for x in (-0.55,) if y == middle else (0.25,):
            m.box("coat", (0.75, 0.75, 0.73), x - 0.13, x + 0.13, y - 0.075, y + 0.075, top - 0.030, top + 0.002, 0.008, 1, density=0.4)
            m.box("light", (1.0, 0.97, 0.88), x - 0.105, x + 0.105, y - 0.052, y + 0.052, top - 0.036, top - 0.029, 0.003, 1, density=0.4)


def door_net(m, middle, lining, floor, top):
    """Straps on both sides of the doorway that keep the bags out of it, pulled back while the hold is being loaded."""
    flat = [(-0.022, -0.002), (0.022, -0.002), (0.022, 0.002), (-0.022, 0.002)]
    for s in (-1, 1):
        for k in range(3):
            y = middle + s * (0.655 + 0.012 * k)
            line = []
            for step in range(7):
                z = floor + 0.01 + (top - floor - 0.02) * step / 6
                line.append((lining(y, z) - 0.05 - 0.05 * math.sin(math.pi * step / 6) - 0.32 * k * (1 - 0.35 * step / 6), y, z))
            m.pipe("cloth", STRAP, line, 0.0, section=flat, density=0.4)
        for z in (floor + 0.30, floor + 0.62, floor + 0.92):
            y = middle + s * 0.667
            x = lining(y, z)
            m.pipe("cloth", STRAP, [(x - 0.06, y, z), (x - 0.42, y + s * 0.02, z - 0.05), (x - 0.86, y, z + 0.01)], 0.0,
                   section=[(b, a) for a, b in flat], density=0.4)


COLOURS = [(0.075, 0.075, 0.085), (0.075, 0.075, 0.085), (0.10, 0.10, 0.11), (0.07, 0.10, 0.22), (0.09, 0.13, 0.30), (0.33, 0.34, 0.36), (0.42, 0.43, 0.45),
           (0.30, 0.05, 0.07), (0.45, 0.06, 0.06), (0.20, 0.23, 0.12), (0.05, 0.42, 0.50), (0.38, 0.16, 0.34)]


def pile(m, rng, lining, start, end, way, floor, top):
    """Bags lying in layers from one side of the hold to the other, from `start` beside the doorway towards the hold's end."""
    z = floor
    while True:
        high = rng.uniform(0.23, 0.29)
        if z + high > top - 0.06:
            break
        half = min(lining(start, z + 0.03), lining(start + way * 0.55, z + 0.03)) - 0.05
        x = half
        while x > -half + 0.30:
            style = rng.choice(("hard", "soft", "smooth", "hard", "soft", "duffel", "carton"))
            wide, long_ = rng.uniform(0.40, 0.48), rng.uniform(0.56, 0.72)
            along = rng.random() < 0.55
            across = long_ if along else wide
            if x - across < -half - 0.10:
                along, across = False, wide
            deep = wide if along else long_
            y = start + way * (deep / 2 + rng.uniform(0.0, 0.07))
            place = at(x - across / 2, y, z + high / 2, (0, 0, rng.uniform(-3, 3)))
            color = rng.choice(COLOURS)
            with m.frame(place):
                if style == "duffel":
                    with m.frame(at(turn=(0, 0, 0 if along else 90))):
                        cart.duffel(m, long_ - 0.02, wide - 0.06, high - 0.02, color, rng)
                elif style == "carton":
                    with m.frame(at(turn=(0, 0, 0 if along else 90))):
                        cart.carton(m, long_ - 0.12, wide, high, cart.TAN, rng)
                else:
                    # lying on its back, handle or wheels towards the doorway
                    turn = (90 if rng.random() < 0.5 else -90, 0, 90 if along else 0)
                    with m.frame(at(turn=(0, 0, turn[2])) @ at(turn=(turn[0], 0, 0))):
                        cart.suitcase(m, wide - 0.02, high - 0.015, long_ - 0.05, color, style, rng)
            x -= across + rng.uniform(0.01, 0.05)
        z += high
    # behind the first row the pile goes on in the dark
    back = start + way * 0.66
    if (end - back) * way > 0.12:
        steps = [floor + (z - floor) * k / 5 for k in range(6)]
        line = [(lining(back, h) - 0.06, back, h) for h in steps] + [(-lining(back, h) + 0.06, back, h) for h in reversed(steps)]
        m.add(Raw(line, [list(range(len(line)))[::way]]), "cloth", (0.05, 0.05, 0.055), density=0.3)


# ---------------------------------------------------------------- galleys

def galley(name, skin):
    m = Model(name, 1024)
    m.stands = False
    shape, middle, low, high = opening(name)
    floor, top = low - 0.012, low + CABIN_HIGH
    ahead, behind = 0.95, 0.80

    def lining(y, z):
        return max(skin.out(y, z) - WALL, 0.25)

    room_ = rectangle(middle - behind, floor, middle + ahead, top)
    m.add(curved(room_.difference(shape), lining, 0.20), "plastic", SHELL, density=0.5)
    far = rectangle(middle - 0.43, floor, middle + 0.43, high)
    m.add(curved(room_.difference(far), lining, 0.30), "plastic", SHELL, place=MIRROR, density=0.4)
    # the passengers' door on the other side stands open too while food is loaded: the bridge behind it is lit
    m.add(curved(far, lambda y, z: lining(y, z) + 0.10, 0.4), "light", (0.42, 0.41, 0.37), place=MIRROR, density=0.3)
    m.add(level(middle - behind, middle + ahead, lining, floor, True), "rubber", (0.12, 0.13, 0.16), density=0.7)
    m.add(level(middle - behind, middle + ahead, lining, top, False), "plastic", LINING, density=0.4)
    m.box("light", (1.0, 0.97, 0.90), -0.75, 0.75, middle - 0.06, middle + 0.06, top - 0.03, top - 0.01, 0.005, 1, density=0.4)
    for y, way in ((middle - behind, 1), (middle + ahead, -1)):
        steps = [floor + (top - floor) * k / 8 for k in range(9)]
        line = [(lining(y, z), y, z) for z in steps] + [(-lining(y, z), y, z) for z in reversed(steps)]
        m.add(Raw(line, [list(range(len(line)))[::-way]]), "plastic", SHELL, density=0.4)
    surround(m, shape, skin, WALL, "plastic", SHELL)
    kitchen(m, middle + 0.53, middle + ahead, floor, lining)
    closet(m, middle - 0.50, middle - behind, floor, top, lining)
    service_leaf(m, skin, shape, middle, low, high)
    return m


def entrance(skin):
    """What the driver of a jet bridge sees through the open front door: the closed service door across, the cockpit's door and the aisle."""
    m = Model("entry_front", 1024)
    m.stands = False
    shape, middle, low, high = opening("entry_front")
    floor, top = low - 0.012, low + CABIN_HIGH
    y0, y1 = middle - 0.80, middle + 0.74

    def lining(y, z):
        return max(skin.out(y, z) - WALL, 0.25)

    walls = rectangle(y0, floor, y1, top)
    with m.frame(MIRROR):
        m.add(curved(walls.difference(shape), lining, 0.20), "plastic", SHELL, density=0.5)
        surround(m, shape, skin, WALL, "plastic", SHELL)
    # the service door across is closed: a seam around its lining, the slide's pack, the window and the handle
    leaf = shape.buffer(-0.012)
    m.add(curved(walls.difference(shape), lining, 0.20), "plastic", SHELL, density=0.4)
    m.add(curved(shape.buffer(0.05).difference(shape.buffer(-0.06)), lambda y, z: lining(y, z) + 0.02, 0.2), "dark", SOOT, density=0.3)
    m.add(curved(leaf, lining, 0.2), "plastic", (0.60, 0.60, 0.58), density=0.5)
    inside_of_door(m, lambda along, z, deep: (lining(shape.bounds[2] - along, z) - deep, shape.bounds[2] - along, z), shape)
    # floor, ceiling and both ends reach into the walls, so that no daylight shines through the corners
    def behind(y, z):
        return lining(y, z) + 0.05

    m.add(level(y0 - 0.03, y1 + 0.03, behind, floor, True), "rubber", (0.12, 0.13, 0.16), density=0.7)
    m.add(level(y0 - 0.03, y1 + 0.03, behind, top, False), "plastic", LINING, density=0.4)
    m.box("light", (1.0, 0.97, 0.90), -0.75, 0.75, middle - 0.06, middle + 0.06, top - 0.03, top - 0.01, 0.005, 1, density=0.4)
    for y, way in ((y0, 1), (y1, -1)):
        steps = [floor - 0.03 + (top - floor + 0.06) * k / 8 for k in range(9)]
        line = [(behind(y, z), y, z) for z in steps] + [(-behind(y, z), y, z) for z in reversed(steps)]
        m.add(Raw(line, [list(range(len(line)))[::-way]]), "plastic", SHELL, density=0.4)
    # to the cockpit a grey door, to the cabin an aisle in which it is darker than here
    m.box("coat", (0.40, 0.41, 0.43), -0.30, 0.30, y1 - 0.03, y1 + 0.01, floor + 0.01, floor + 1.86, 0.012, 1, density=0.4)
    handle(m, (0.22, y1 - 0.032, floor + 0.92), (0.22, y1 - 0.032, floor + 1.08), (0, -1, 0), 0.03, 0.007)
    m.box("dark", (0.05, 0.05, 0.055), -0.28, 0.28, y0 - 0.01, y0 + 0.012, floor + 0.002, floor + 1.98, 0.0, 1, density=0.3)
    for s in (-1, 1):
        m.box("plastic", (0.62, 0.62, 0.60), s * 0.28, s * 0.32, y0, y0 + 0.05, floor, floor + 2.02, 0.008, 1, density=0.4)
    return m


def inside_of_door(m, spot, shape):
    """The slide's pack, the window and the handle on the inside of a cabin door. `spot` tells where a place on it is: metres from its front edge,
    its height, and how far it stands out from the lining into the cabin."""
    wide, z0 = shape.bounds[2] - shape.bounds[0], shape.bounds[1]

    def on(a0, a1, h0, h1, out, kind, color, bevel):
        m.add(hull([spot(a, z, o) for a in (a0, a1) for z in (h0, h1) for o in (-0.03, out)], bevel, 2), kind, color, density=0.7)

    on(0.09, wide - 0.09, z0 + 0.06, z0 + 0.50, 0.15, "plastic", (0.58, 0.58, 0.56), 0.035)
    on(0.05, wide - 0.05, z0 + 0.015, z0 + 0.045, 0.03, "steel", STEEL, 0.008)
    on(wide / 2 - 0.13, wide / 2 + 0.13, z0 + 0.99, z0 + 1.33, 0.010, "plastic", (0.70, 0.70, 0.68), 0.02)
    on(wide / 2 - 0.10, wide / 2 + 0.10, z0 + 1.02, z0 + 1.30, 0.026, "dark", (0.03, 0.035, 0.04), 0.03)
    # the handle that turns over most of the door, and the red strap of the slide across the window
    hub, tip = spot(wide * 0.60, z0 + 0.84, 0.045), spot(wide * 0.22, z0 + 0.80, 0.060)
    m.pipe("alloy", (0.62, 0.63, 0.64), [spot(wide * 0.60, z0 + 0.84, 0.0), hub], 0.045, 14)
    m.pipe("alloy", (0.62, 0.63, 0.64), [hub, tip], 0.016, 8)
    m.pipe("cloth", (0.70, 0.05, 0.03), [spot(wide * 0.24, z0 + 1.25, 0.040), spot(wide * 0.50, z0 + 1.17, 0.042), spot(wide * 0.76, z0 + 1.25, 0.040)], 0.014, 6, density=0.4)


def entry_lining(skin):
    """The front left door without its painted outside, where it is when the door is closed. The view swings both about the door's front edge."""
    m = Model("entry_lining", 512)
    m.stands = False
    shape, _middle, _low, _high = opening("entry_front")
    outline, thick = shape.buffer(-0.010), 0.10
    front = shape.bounds[2]
    with m.frame(MIRROR):
        # the back of the painted sheet, the green frame around the edge and the lining
        edge = ring(outline)
        rim = band([(skin.out(y, z) - 0.006, y, z) for y, z in edge], [(skin.out(y, z) - thick, y, z) for y, z in edge])
        rim.faces = [f[::-1] for f in rim.faces]
        m.add(rim, "coat", (0.45, 0.49, 0.38), density=0.6)
        m.add(curved(outline, lambda y, z: skin.out(y, z) - thick, 0.2, inward=True), "plastic", SHELL, density=0.9)
        inside_of_door(m, lambda along, z, deep: (skin.out(front - along, z) - thick - deep, front - along, z), shape)
    for z in (shape.bounds[1] + 0.55, shape.bounds[1] + 1.15):
        # the arms that carry the door turn with it, close to the edge
        x = -skin.out(front, z)
        m.pipe("alloy", (0.50, 0.51, 0.52), [(x + 0.03, front + 0.02, z), (x + 0.10, front - 0.06, z, 0.03), (x + 0.12, front - 0.30, z)], 0.022, 8, density=0.4)
    return m


def kitchen(m, y0, y1, floor, lining):
    """Trolleys in their bays under a worktop, ovens and boxes above it, seen from the doorway."""
    x0 = -0.35

    def reach(low, high):
        """How far out a box may stand between two heights."""
        return min(lining(y, floor + z) for y in (y0, y1) for z in (low, (low + high) / 2, high)) - 0.02

    x1 = reach(0.05, 1.09)
    m.box("alloy", TROLLEY, x0, x1, y0 + 0.04, y1, floor, floor + 0.06, 0.004, 1, density=0.4)
    count = int((x1 - x0) / 0.32)
    wide = (x1 - x0) / count
    for k in range(count):
        a, b = x0 + wide * k, x0 + wide * (k + 1)
        m.box("alloy", TROLLEY, a + 0.012, b - 0.012, y0 + 0.03, y1, floor + 0.07, floor + 1.03, 0.010, 1, density=0.6)
        m.box("coat", (0.35, 0.04, 0.05), a + 0.05, b - 0.05, y0 + 0.018, y0 + 0.032, floor + 0.96, floor + 1.00, 0.005, 1, density=0.4)
        handle(m, (a + 0.07, y0 + 0.032, floor + 0.90), (b - 0.07, y0 + 0.032, floor + 0.90), (0, -1, 0), 0.03, 0.008)
        m.box("dark", SOOT, a + 0.06, b - 0.06, y0 + 0.024, y0 + 0.034, floor + 0.10, floor + 0.20, 0.003, 1, density=0.3)
    m.box("steel", STEEL, x0 - 0.02, x1, y0, y1, floor + 1.05, floor + 1.09, 0.006, 1, density=0.6)
    x1 = reach(1.30, 2.06)
    for k, (kind, color) in enumerate((("alloy", TROLLEY), ("steel", STEEL), ("alloy", TROLLEY))):
        a, b = x0 + (x1 - x0) * k / 3, x0 + (x1 - x0) * (k + 1) / 3
        m.box(kind, color, a + 0.01, b - 0.01, y0 + 0.05, y1, floor + 1.30, floor + 1.68, 0.008, 1, density=0.5)
        m.box("dark", SOOT, a + 0.06, b - 0.10, y0 + 0.042, y0 + 0.052, floor + 1.40, floor + 1.60, 0.004, 1, density=0.3)
        m.box("alloy", TROLLEY, a + 0.01, b - 0.01, y0 + 0.05, y1, floor + 1.70, floor + 2.06, 0.008, 1, density=0.5)
        latch(m, ((a + b) / 2, y0 + 0.049, floor + 1.78), (0, -1, 0))


def closet(m, y1, y0, floor, top, lining):
    x1 = min(lining(y, floor + (top - floor) * k / 8) for y in (y0, y1) for k in range(9)) - 0.03
    m.box("plastic", (0.62, 0.62, 0.60), 0.30, x1, y0, y1, floor, top, 0.02, 2, density=0.4)
    handle(m, (0.42, y1 + 0.002, floor + 1.02), (0.42, y1 + 0.002, floor + 1.20), (0, 1, 0), 0.03, 0.007)


def service_leaf(m, skin, shape, middle, low, high):
    """The door stands open in front of its opening, turned over: its lined inside with the slide's pack looks outward."""
    half = (shape.bounds[2] - shape.bounds[0]) / 2
    base = middle + half + 0.12
    gap, thick = 0.10, 0.10

    def spot(along, z, out):
        """`along` from the hinge towards the nose, `out` from the skin."""
        y = base + along
        return (skin.out(y, z) + gap + out, y, z)

    wide = 2 * half - 0.02
    z0, z1 = low + 0.015, high - 0.015
    # the outside, which now faces the body, then the lined inside
    outline = rounded(rectangle(base, z0, base + wide, z1), 0.12)
    m.add(curved(outline, lambda y, z: skin.out(y, z) + gap, 0.2, inward=True), "paint", SKIN_WHITE, density=0.4)
    m.add(curved(outline.buffer(-0.02), lambda y, z: skin.out(y, z) + gap + thick, 0.2, inward=False), "plastic", SHELL, density=0.9)
    edge = ring(outline)
    inner = ring(outline.buffer(-0.02))
    if len(edge) != len(inner):
        inner = [(base + wide / 2 + (y - base - wide / 2) * (1 - 0.04 / wide), (z0 + z1) / 2 + (z - (z0 + z1) / 2) * (1 - 0.04 / (z1 - z0))) for y, z in edge]
    rim = band([(skin.out(y, z) + gap + thick, y, z) for y, z in inner], [(skin.out(y, z) + gap, y, z) for y, z in edge])
    rim.faces = [f[::-1] for f in rim.faces]
    m.add(rim, "coat", (0.45, 0.49, 0.38), density=0.6)

    def on(a0, a1, h0, h1, out, kind, color, bevel):
        """A box on the lined side."""
        corners = [spot(a, z, thick - 0.03 + o) for a in (a0, a1) for z in (h0, h1) for o in (0.0, 0.03 + out)]
        m.add(hull(corners, bevel, 2), kind, color, density=0.7)

    on(0.10, wide - 0.10, z0 + 0.05, z0 + 0.50, 0.15, "plastic", (0.58, 0.58, 0.56), 0.035)
    on(0.05, wide - 0.05, z0 + 0.012, z0 + 0.045, 0.03, "steel", STEEL, 0.008)
    m_y = base + wide / 2
    window = z0 + 1.15
    m.add(curved(rounded(rectangle(m_y - 0.11, window - 0.16, m_y + 0.11, window + 0.16), 0.07), lambda y, z: skin.out(y, z) + gap + thick + 0.006, 0.4,
                 inward=False), "dark", (0.03, 0.035, 0.04), density=0.4)
    # the handle that turns over most of the door, and the red strap of an armed slide hanging loose
    hub = spot(wide * 0.62, z0 + 0.86, thick)
    m.add(turned([(0, 0.035), (0.055, 0.035, 0.008), (0.065, 0)], 16), "alloy", (0.62, 0.63, 0.64), facing(hub, (1, 0, 0)), density=0.4)
    m.pipe("alloy", (0.62, 0.63, 0.64), [(hub[0] + 0.03, hub[1], hub[2]), (hub[0] + 0.045, hub[1] - 0.16, hub[2] - 0.03), (hub[0] + 0.045, hub[1] - 0.30, hub[2] - 0.03)],
           0.014, 8)
    m.pipe("cloth", (0.70, 0.05, 0.03), [spot(wide * 0.30, window + 0.20, thick + 0.012), spot(wide * 0.34, window - 0.05, thick + 0.022), spot(wide * 0.36, window - 0.30, thick + 0.014)],
           0.0, section=[(-0.002, -0.025), (0.002, -0.025), (0.002, 0.025), (-0.002, 0.025)], density=0.4)
    handle(m, spot(0.09, z0 + 0.66, thick), spot(0.09, z0 + 0.96, thick), (1, 0, 0), 0.05, 0.012, "alloy", (0.62, 0.63, 0.64))
    # two arms carry it
    for z in (z0 + 0.55, z0 + 1.15):
        a = (skin.out(middle + half - 0.05, z) - 0.09, middle + half - 0.05, z)
        b = spot(0.02, z, 0.03)
        c = spot(0.30, z, 0.03)
        m.pipe("alloy", (0.50, 0.51, 0.52), [a, (a[0] + 0.16, a[1] + 0.02, z, 0.05), b, c], 0.022, 8, density=0.4)
