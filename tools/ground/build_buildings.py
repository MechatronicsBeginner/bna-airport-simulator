"""Builds BNA's buildings, jet bridges and apron light masts from the map outlines.

Run: python build_buildings.py GROUND_FOLDER REPOSITORY
Reads the aerial photo and the ground heights, writes assets/buildings/buildings.glb.

Vertex data, read by world/buildings/*.gdshader:
  wall   UV = metres along the wall, metres above the floor; UV2 = wall length, building number * 16 + style; COLOR = paint
  roof   UV = east, north; UV2 = share of the aerial photo, building number; COLOR = roof colour
  metal  UV = metres along, metres above; UV2 = rib period (0 is smooth), finish (0 paint, 1 glass, 2 rubber); COLOR = paint
"""
import json
import struct
import sys
import time

import mapbox_earcut
import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO = sys.argv[1], sys.argv[2]
RADIUS = 3000.0
TERMINAL_AREA = (450.0, 150.0, 1150.0, 1300.0)  # east from, north from, east to, north to
# the middle of b3104 is the tall check-in hall, the rest of it are the two-storey concourses
HALL = Polygon([(690, 838), (722, 900), (745, 945), (790, 955), (835, 925), (900, 760), (915, 660), (880, 615),
                (800, 610), (770, 662), (728, 800)])
CONCOURSE_IDS = ("b3104", "b1025")
# new since the photo was taken, so the photo says nothing about their roofs
NEW_SINCE_PHOTO = {"b1025": (0.30, 0.31, 0.32), "hall": (0.72, 0.73, 0.72), "b4637": (0.66, 0.67, 0.68)}
GARAGES = ("b3695", "b5143", "b3124", "b1671")
TOWERS = ("b4391",)
TANKS = ("b0732", "b1393", "b3729", "b4825", "b4881", "b5002")  # the fuel farm beside Donelson Pike
DOMES = ("b2020",)
TUNNEL_BLOCKS = ("b2961", "b6064")  # beside the mouth of Murfreesboro Pike's tunnel, drawn by build_tunnel.py

CONCOURSE, CURTAIN, GARAGE, METAL_WALL, BRICK, HOUSE, PLAIN, OFFICE = range(8)
PAINTED, GLASS, RUBBER = 0.0, 1.0, 2.0

start = time.time()


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


GRID = json.load(open(f"{GROUND}/height_near.json"))
HEIGHTS = np.fromfile(f"{GROUND}/height_near.r16", "<u2").reshape(GRID["count"], -1) * GRID["scale"] + GRID["offset"]


def ground(points):
    points = np.atleast_2d(points)
    return nd.map_coordinates(HEIGHTS, [(GRID["north"] - points[:, 1]) / GRID["step"], (points[:, 0] - GRID["west"]) / GRID["step"]],
                              order=1, mode="nearest")


class Mesh:
    """Triangles of one material in one node."""

    def __init__(self):
        self.pos, self.nor, self.uv, self.uv2, self.col, self.idx = [], [], [], [], [], []

    def face(self, corners, normal, uvs, uv2, color, faces=None, normals=None):
        """A flat convex polygon, or given triangles. Corners are (east, north, height)."""
        base = len(self.pos)
        for k, (e, n, y) in enumerate(corners):
            m = normal if normals is None else normals[k]
            self.pos.append((e, y, -n))
            self.nor.append((m[0], m[2], -m[1]))
            self.uv.append(uvs[k])
            self.uv2.append(uv2)
            self.col.append(color)
        if faces is None:
            faces = [(0, k, k + 1) for k in range(1, len(corners) - 1)]
        p = np.array([(e, y, -n) for e, n, y in corners])
        want = np.array((normal[0], normal[2], -normal[1]))
        for a, b, c in faces:
            turn = np.dot(np.cross(p[b] - p[a], p[c] - p[a]), want)
            if abs(turn) < 1e-9:
                continue
            self.idx += [base + a, base + b, base + c] if turn > 0 else [base + a, base + c, base + b]


class Node:
    def __init__(self, name):
        self.name, self.meshes = name, {}

    def __getitem__(self, material):
        return self.meshes.setdefault(material, Mesh())


NODES = {}


def node(name):
    if name not in NODES:
        NODES[name] = Node(name)
    return NODES[name]


def unit(v):
    return v / max(np.linalg.norm(v), 1e-9)


def polygons(shape):
    return [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "Polygon" and g.area > 1.0]


def rings(shape):
    """Outer ring counterclockwise, holes clockwise, without the repeated last corner."""
    shape = orient(shape, 1.0)
    return [np.array(r.coords[:-1]) for r in [shape.exterior, *shape.interiors]]


def walls_of(ring):
    """Edges with the metres run along their wall and the length of that wall; gently bent edges count as one wall."""
    n = len(ring)
    edges = [(ring[k], ring[(k + 1) % n]) for k in range(n) if np.linalg.norm(ring[(k + 1) % n] - ring[k]) > 0.05]
    if not edges:
        return []
    way = [unit(b - a) for a, b in edges]
    corner = [k for k in range(len(edges)) if np.dot(way[k - 1], way[k]) < np.cos(np.radians(20))]
    first = corner[0] if corner else 0
    order = list(range(first, len(edges))) + list(range(first))
    groups = []
    for k in order:
        if not groups or k in corner:
            groups.append([])
        groups[-1].append(edges[k])
    out = []
    for group in groups:
        length = sum(np.linalg.norm(b - a) for a, b in group)
        run = 0.0
        for a, b in group:
            out.append((a, b, run, length))
            run += np.linalg.norm(b - a)
    return out


def wall(mesh, shape, y0, y1, floor, code, color):
    """Upright faces round a shape, from height y0 to y1; floor is where the shader counts metres from."""
    for ring in rings(shape):
        for a, b, run, length in walls_of(ring):
            d = b - a
            normal = (*unit(np.array([d[1], -d[0]])), 0.0)
            far = run + np.linalg.norm(d)
            mesh.face([(a[0], a[1], y0), (b[0], b[1], y0), (b[0], b[1], y1), (a[0], a[1], y1)], normal,
                      [(run, y0 - floor), (far, y0 - floor), (far, y1 - floor), (run, y1 - floor)], (length, code), color)


def flat(mesh, shape, y, uv2, color, down=False):
    """A level face over a shape with holes."""
    for part in polygons(shape):
        rs = rings(part)
        corners = np.vstack(rs)
        ends = np.cumsum([len(r) for r in rs]).astype(np.uint32)
        faces = mapbox_earcut.triangulate_float64(corners, ends).reshape(-1, 3)
        if len(faces):
            mesh.face([(e, n, y) for e, n in corners], (0, 0, -1.0 if down else 1.0), [(e, n) for e, n in corners], uv2, color,
                      faces=[tuple(f) for f in faces])


def cuboid(mesh, center, way, length, width, y0, y1, color, finish=PAINTED, rib=0.0, lift=0.0, bottom=True):
    """A box lying along `way`; `lift` raises the far end, for sloping tunnels."""
    way = np.asarray(way, float)
    side = np.array([-way[1], way[0]])
    center = np.asarray(center, float)
    a, b = center - way * length / 2, center + way * length / 2
    plan = [a - side * width / 2, b - side * width / 2, b + side * width / 2, a + side * width / 2]
    c = [(*p, level + rise) for level in (y0, y1) for p, rise in zip(plan, (0.0, lift, lift, 0.0))]
    h = y1 - y0
    for quad, normal, long in (((0, 1, 5, 4), (*(-side), 0), length), ((2, 3, 7, 6), (*side, 0), length),
                               ((1, 2, 6, 5), (*way, 0), width), ((3, 0, 4, 7), (*(-way), 0), width)):
        mesh.face([c[k] for k in quad], normal, [(0, 0), (long, 0), (long, h), (0, h)], (rib, finish), color)
    mesh.face([c[k] for k in (4, 5, 6, 7)], (0, 0, 1.0), [(0, 0), (length, 0), (length, width), (0, width)], (0.0, finish), color)
    if bottom:
        mesh.face([c[k] for k in (3, 2, 1, 0)], (0, 0, -1.0), [(0, 0), (length, 0), (length, width), (0, width)], (0.0, finish), color)


def tube(mesh, p0, p1, r0, r1, sides, color, finish=PAINTED, caps=True):
    """A round bar between two points (east, north, height)."""
    p0, p1 = np.array(p0, float), np.array(p1, float)
    axis = unit(p1 - p0)
    other = np.array([0.0, 0.0, 1.0]) if abs(axis[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    u = unit(np.cross(axis, other))
    v = np.cross(axis, u)
    angle = np.linspace(0, 2 * np.pi, sides + 1)
    out = [u * np.cos(t) + v * np.sin(t) for t in angle]
    for k in range(sides):
        corners = [p0 + out[k] * r0, p0 + out[k + 1] * r0, p1 + out[k + 1] * r1, p1 + out[k] * r1]
        s0, s1 = angle[k] * r0, angle[k + 1] * r0
        length = np.linalg.norm(p1 - p0)
        mesh.face(corners, unit(out[k] + out[k + 1]), [(s0, 0), (s1, 0), (s1, length), (s0, length)], (0.0, finish), color,
                  normals=[out[k], out[k + 1], out[k + 1], out[k]])
    if caps:
        for end, r, normal in ((p1, r1, axis), (p0, r0, -axis)):
            corners = [end + out[k] * r for k in range(sides)]
            mesh.face(corners, normal, [(0, 0)] * sides, (0.0, finish), color)


class Photo:
    """Roof colours from the aerial picture."""

    def __init__(self):
        self.image = np.asarray(Image.open(f"{GROUND}/near.jpg").convert("RGB"))
        self.scale = self.image.shape[1] / 6080.0

    def colour(self, shape):
        inner = shape.buffer(-1.0)
        shape = max(polygons(inner), key=lambda p: p.area) if polygons(inner) else shape
        pts = np.array(shape.exterior.coords)
        px = np.c_[(pts[:, 0] + 3040) * self.scale, (2740 - pts[:, 1]) * self.scale]
        x0, y0 = np.floor(px.min(0)).astype(int)
        x1, y1 = np.ceil(px.max(0)).astype(int) + 1
        x0, y0 = max(x0, 0), max(y0, 0)
        crop = self.image[y0:y1, x0:x1]
        mask = Image.new("1", (crop.shape[1], crop.shape[0]))
        ImageDraw.Draw(mask).polygon([(x - x0, y - y0) for x, y in px], fill=1)
        inside = crop[np.asarray(mask)]
        if len(inside) < 4:
            return (0.5, 0.5, 0.5)
        seen = np.median(inside, axis=0) / 255.0
        # the photo gives dark roofs a blue cast from the sky, which the game's own sky would add again
        return tuple(seen * 0.4 + np.dot(seen, (0.3, 0.6, 0.1)) * 0.6)


def rectangle(shape):
    """Middle, long direction, length and width of the smallest box round a shape."""
    corners = np.array(shape.minimum_rotated_rectangle.exterior.coords[:-1])
    a, b = corners[1] - corners[0], corners[2] - corners[1]
    long, short = (a, b) if np.linalg.norm(a) >= np.linalg.norm(b) else (b, a)
    return corners.mean(0), unit(long), np.linalg.norm(long), np.linalg.norm(short)


def parapet(here, shape, roof_y, floor, number, color, height=0.8, coping=(0.78, 0.78, 0.76)):
    inner = shape.buffer(-0.3, join_style="mitre")
    wall(here["wall"], shape, roof_y, roof_y + height, floor, number * 16 + PLAIN, color)
    for part in polygons(inner):
        # the inner face looks into the roof, so the rings run the other way
        for ring in rings(part):
            for a, b, run, length in walls_of(ring[::-1]):
                d = b - a
                normal = (*unit(np.array([d[1], -d[0]])), 0.0)
                here["wall"].face([(*a, roof_y), (*b, roof_y), (*b, roof_y + height), (*a, roof_y + height)], normal,
                                  [(run, 0), (run + 1, 0), (run + 1, height), (run, height)], (length, number * 16 + PLAIN), color)
    flat(here["metal"], shape.difference(inner), roof_y + height, (0.0, PAINTED), coping)


def roof_things(here, shape, y, rng, kind):
    """Air conditioners, ducts and skylights, more on larger roofs."""
    room = shape.buffer(-3.0)
    if room.is_empty:
        return
    area = shape.area
    _, way, _, _ = rectangle(shape)
    side = np.array([-way[1], way[0]])
    e0, n0, e1, n1 = room.bounds
    taken = []

    def spot(size):
        for _ in range(12):
            p = np.array([rng.uniform(e0, e1), rng.uniform(n0, n1)])
            foot = Point(p).buffer(size, quad_segs=2)
            if room.contains(Point(p)) and all(np.linalg.norm(p - q) > size + s for q, s in taken):
                if shape.contains(foot):
                    taken.append((p, size))
                    return p
        return None

    if kind in ("concourse", "hall", "plant") and area > 600:
        for _ in range(int(min(area / 900, 14))):
            p = spot(5.0)
            if p is not None:
                length = rng.uniform(4, 9)
                cuboid(here["metal"], p, way, length, 2.6, y, y + 0.45, (0.55, 0.57, 0.60), bottom=False)
                cuboid(here["metal"], p, way, length - 0.4, 2.2, y + 0.45, y + 0.85, (0.20, 0.30, 0.38), GLASS, bottom=False)
    for _ in range(int(min(area / (260 if kind != "garage" else 1e9), 60)) + (1 if area > 250 and kind != "garage" else 0)):
        p = spot(2.2)
        if p is None:
            continue
        w, d, h = rng.uniform(1.4, 3.6), rng.uniform(1.2, 2.4), rng.uniform(0.7, 1.7)
        grey = rng.uniform(0.55, 0.76)
        cuboid(here["metal"], p, way, w, d, y + 0.15, y + 0.15 + h, (grey, grey, grey * 0.98), rib=0.25, bottom=False)
        tube(here["metal"], (*p, y + 0.15 + h), (*p, y + 0.3 + h), min(w, d) * 0.32, min(w, d) * 0.30, 7, (0.18, 0.19, 0.20), RUBBER)
        if rng.random() < 0.45:
            run = rng.uniform(3, 12)
            turn = way if rng.random() < 0.6 else side
            middle = p + turn * (w / 2 + run / 2)
            if shape.buffer(-1).contains(LineString([p, p + turn * (w / 2 + run)])):
                cuboid(here["metal"], middle, turn, run, 0.7, y + 0.35, y + 0.95, (0.66, 0.68, 0.70), rib=1.2)
    for _ in range(int(min(area / 500, 40))):
        p = spot(1.0)
        if p is not None:
            tube(here["metal"], (*p, y), (*p, y + rng.uniform(0.4, 1.0)), 0.35, 0.35, 6, (0.45, 0.46, 0.47))
    if area > 1500 and kind != "garage":
        for _ in range(int(min(area / 4000, 6)) + 1):
            p = spot(4.0)
            if p is not None:
                penthouse = box(p[0] - 3.5, p[1] - 2.5, p[0] + 3.5, p[1] + 2.5)
                wall(here["wall"], penthouse, y, y + 2.6, y, PLAIN, (0.66, 0.66, 0.64))
                flat(here["roof"], penthouse, y + 2.6, (0.0, 0.0), (0.5, 0.5, 0.5))


def flat_building(here, shape, floor, foot, top, number, style, paint, roof, photo_share, rng, kind):
    """Walls up to a flat roof with parapet and plant."""
    wall(here["wall"], shape, foot, top, floor, number * 16 + style, paint)
    flat(here["roof"], shape.buffer(-0.3, join_style="mitre") if shape.area > 80 else shape, top, (photo_share, number), roof)
    if shape.area > 80:
        parapet(here, shape, top, floor, number, paint, height=float(rng.uniform(0.6, 1.0)))
        roof_things(here, shape, top, rng, kind)


def gabled(here, shape, floor, foot, eave, ridge, number, style, paint, roof, over):
    """A two-sided pitched roof on the smallest box round the outline."""
    middle, way, length, width = rectangle(shape)
    side = np.array([-way[1], way[0]])
    corner = lambda s, t: middle + way * s * length / 2 + side * t * width / 2  # noqa: E731
    footprint = orient(Polygon([corner(-1, -1), corner(1, -1), corner(1, 1), corner(-1, 1)]), 1.0)
    wall(here["wall"], footprint, foot, eave, floor, number * 16 + style, paint)
    for s in (-1, 1):
        here["wall"].face([(*corner(s, -1), eave), (*corner(s, 1), eave), (*corner(s, 0), ridge)], (*(way * s), 0),
                          [(0, eave - floor), (width, eave - floor), (width / 2, ridge - floor)], (width, number * 16 + PLAIN), paint)
    slope = (ridge - eave) / (width / 2)
    for t in (-1, 1):
        low = eave - over * slope + 0.12
        quad = [(*(corner(-1, t) - way * over + side * t * over), low), (*(corner(1, t) + way * over + side * t * over), low),
                (*(corner(1, 0) + way * over), ridge + 0.12), (*(corner(-1, 0) - way * over), ridge + 0.12)]
        normal = unit(np.array([*(side * t * slope), 1.0]))
        here["roof"].face(quad, normal, [(p[0], p[1]) for p in quad], (0.0, number), roof)
    return middle, way, side, length, width


def hangar_doors(here, middle, way, side, length, width, ground_y, eave):
    """Sliding doors on the long side that faces the runways."""
    face = 1.0 if np.dot(side, -middle) > 0 else -1.0
    wide = length * 0.8
    count = max(int(wide / 9), 2)
    leaf = wide / count
    tall = (eave - ground_y) * 0.82
    for k in range(count):
        p = middle + way * (-wide / 2 + leaf * (k + 0.5)) + side * face * (width / 2 + 0.12 + 0.1 * (k % 2))
        shade = 0.42 if k % 2 else 0.47
        cuboid(here["metal"], p, way, leaf - 0.12, 0.16, ground_y, ground_y + tall, (shade, shade + 0.02, shade + 0.05), rib=0.9)
        cuboid(here["metal"], p + side * face * 0.1, way, leaf - 1.5, 0.05, ground_y + tall * 0.62, ground_y + tall * 0.72,
               (0.15, 0.2, 0.26), GLASS)
    head = middle + side * face * (width / 2 + 0.25)
    cuboid(here["metal"], head, way, wide + 1.0, 0.5, ground_y + tall, ground_y + tall + 0.6, (0.3, 0.32, 0.35))


def concourse(here, shape, number, floor, foot, roof, photo_share, rng):
    """Two floors: a set-back dark ground floor with columns, the glazed gate floor and a bright projecting roof edge."""
    paint = (0.80, 0.76, 0.68)
    lower = shape.buffer(-1.3, join_style="mitre")
    for part in polygons(lower):
        wall(here["wall"], part, foot, floor + 4.5, floor, number * 16 + CONCOURSE, paint)
    flat(here["metal"], shape.difference(lower), floor + 4.5, (0.0, PAINTED), (0.38, 0.39, 0.40), down=True)
    wall(here["wall"], shape, floor + 4.5, floor + 10.0, floor, number * 16 + CONCOURSE, paint)
    edge = shape.buffer(0.9, join_style="mitre")
    wall(here["metal"], edge, floor + 9.85, floor + 10.35, floor, 0.0, (0.90, 0.91, 0.91))
    wall(here["metal"], edge.buffer(0.02, join_style="mitre"), floor + 10.35, floor + 10.6, floor, 0.0, (0.62, 0.66, 0.70))
    flat(here["metal"], edge.difference(shape), floor + 9.85, (0.0, PAINTED), (0.45, 0.46, 0.47), down=True)
    flat(here["metal"], edge.difference(shape), floor + 10.6, (0.0, PAINTED), (0.80, 0.81, 0.82))
    # the floor slab edge between the floors
    band = shape.buffer(0.18, join_style="mitre")
    wall(here["metal"], band, floor + 4.35, floor + 4.85, floor, 0.0, (0.80, 0.80, 0.78))
    flat(here["metal"], band.difference(shape), floor + 4.85, (0.0, PAINTED), (0.80, 0.80, 0.78))
    flat(here["roof"], shape.buffer(-0.3, join_style="mitre"), floor + 10.6, (photo_share, number), roof)
    parapet(here, shape, floor + 10.6, floor, number, paint, height=0.6)
    roof_things(here, shape, floor + 10.6, rng, "concourse")
    for part in polygons(shape.buffer(-0.45, join_style="mitre")):
        line = part.exterior
        for d in np.arange(4.5, line.length, 9.0):
            p = np.array(line.interpolate(d).coords[0])
            way = unit(np.array(line.interpolate(d + 0.5).coords[0]) - p)
            cuboid(here["metal"], p, way, 0.55, 0.55, float(ground(p)[0]) - 0.5, floor + 4.5, (0.70, 0.70, 0.68), bottom=False)


def dense(ring, step=3.0):
    """The same ring with corners added, so that a curved roof edge can follow it."""
    out = []
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]
        count = max(int(np.ceil(np.linalg.norm(b - a) / step)), 1)
        out += [a + (b - a) * j / count for j in range(count)]
    return np.array(out)


def wave_sheet(mesh, shape, way, height, uv2, color, down=False):
    """A roof surface whose height changes along `way`, cut into narrow slices so that it bends smoothly."""
    side = np.array([-way[1], way[0]])
    centre = np.array(shape.centroid.coords[0])
    along = (np.array(shape.exterior.coords) - centre) @ way
    for s in np.arange(np.floor(along.min() / 3) * 3, along.max(), 3.0):
        strip = Polygon([centre + way * s - side * 400, centre + way * (s + 3) - side * 400,
                         centre + way * (s + 3) + side * 400, centre + way * s + side * 400])
        for part in polygons(shape.intersection(strip)):
            rs = rings(part)
            corners = np.vstack(rs)
            ends = np.cumsum([len(r) for r in rs]).astype(np.uint32)
            faces = mapbox_earcut.triangulate_float64(corners, ends).reshape(-1, 3)
            normals = []
            for p in corners:
                slope = (height(p + way * 0.5) - height(p - way * 0.5))
                n = unit(np.array([-way[0] * slope, -way[1] * slope, 1.0]))
                normals.append(-n if down else n)
            mesh.face([(*p, height(p)) for p in corners], (0, 0, -1.0 if down else 1.0), [tuple(p) for p in corners], uv2, color,
                      faces=[tuple(f) for f in faces], normals=normals)


def wave_wall(mesh, shape, low, high, floor, code, color):
    """Upright faces whose top (and bottom, if `low` is a function) follow a curved roof."""
    low_at = low if callable(low) else (lambda p: low)
    for ring in rings(shape):
        for a, b, run, length in walls_of(dense(ring)):
            d = b - a
            normal = (*unit(np.array([d[1], -d[0]])), 0.0)
            far = run + np.linalg.norm(d)
            mesh.face([(*a, low_at(a)), (*b, low_at(b)), (*b, high(b)), (*a, high(a))], normal,
                      [(run, low_at(a) - floor), (far, low_at(b) - floor), (far, high(b) - floor), (run, high(a) - floor)],
                      (length, code), color)


def hall(here, shape, number, floor, foot, top, rng):
    """The tall check-in hall: glass curtain walls under the deep white wave roof that the real terminal has."""
    paint = (0.80, 0.81, 0.81)
    _, way, _, _ = rectangle(HALL)
    height = lambda p: top + 0.6 + 1.9 * np.sin(2 * np.pi * np.dot(p, way) / 52.0)  # noqa: E731
    wave_wall(here["wall"], shape, foot, lambda p: height(p) - 1.0, floor, number * 16 + CURTAIN, paint)
    edge = shape.buffer(3.0, join_style="mitre")
    wave_wall(here["metal"], edge, lambda p: height(p) - 1.1, height, floor, 0.0, (0.93, 0.94, 0.94))
    wave_sheet(here["metal"], edge.difference(shape), way, lambda p: height(p) - 1.1, (0.0, PAINTED), (0.60, 0.45, 0.30), down=True)
    wave_sheet(here["roof"], edge, way, height, (0.0, number), NEW_SINCE_PHOTO["hall"])
    side = np.array([-way[1], way[0]])
    middle = np.array(shape.representative_point().coords[0])
    for shift in (-30.0, -10.0, 10.0, 30.0):
        p = middle + side * shift
        strip = LineString([p - way * 200, p + way * 200]).buffer(1.6, cap_style="flat").intersection(shape.buffer(-7))
        for piece in polygons(strip):
            wave_sheet(here["metal"], piece, way, lambda q: height(q) + 0.12, (0.0, GLASS), (0.30, 0.36, 0.42))
    for part in polygons(shape):
        for a, b, run, length in walls_of(rings(part)[0]):
            out = unit(np.array([(b - a)[1], -(b - a)[0]]))
            for d in np.arange(12.0 - run % 12.0, np.linalg.norm(b - a), 12.0):
                p = a + unit(b - a) * d + out * 2.0
                tube(here["metal"], (*p, float(ground(p)[0]) - 0.5), (*p, height(p) - 1.0), 0.3, 0.3, 8, (0.88, 0.89, 0.89), caps=False)


def tower(here, shape, floor, top):
    """Belt courses, a deep crown and a lift house, so the tall block does not read as one slab."""
    for y, deep, out in ((floor + 7.0, 1.2, 0.5), (top - 3.6, 0.5, 0.35), (top, 1.6, 0.7)):
        belt = shape.buffer(out, join_style="mitre")
        wall(here["metal"], belt, y - deep, y, floor, 0.0, (0.86, 0.85, 0.82))
        flat(here["metal"], belt.difference(shape), y, (0.0, PAINTED), (0.80, 0.80, 0.78))
        flat(here["metal"], belt.difference(shape), y - deep, (0.0, PAINTED), (0.45, 0.45, 0.44), down=True)
    core = shape.buffer(-7.0, join_style="mitre")
    for part in polygons(core):
        wall(here["wall"], part, top, top + 4.0, floor, PLAIN, (0.60, 0.62, 0.64))
        flat(here["metal"], part, top + 4.0, (0.0, PAINTED), (0.55, 0.56, 0.57))


def tank(here, shape, floor, top):
    """A fuel tank: a welded shell, a shallow cone, a stiffening ring, a rail and a stair that winds up the side."""
    mesh, (east, north), radius = here["metal"], shape.centroid.coords[0], float(shapely.minimum_bounding_radius(shape))
    white, steel, sides = (0.82, 0.82, 0.79), (0.62, 0.63, 0.62), 72
    around = lambda turn, out, y: (east + np.cos(turn) * out, north + np.sin(turn) * out, y)  # noqa: E731
    tube(mesh, (east, north, floor - 1.0), (east, north, top), radius, radius, sides, white, caps=False)
    peak, turns = top + radius * 0.07, np.linspace(0, 2 * np.pi, sides + 1)
    for a, b in zip(turns, turns[1:]):
        lean = [unit(np.array([np.cos(t) * 0.07, np.sin(t) * 0.07, 1.0])) for t in (a, b, (a + b) / 2)]
        mesh.face([around(a, radius, top), around(b, radius, top), (east, north, peak)], lean[2], [(0, 0), (1, 0), (0, 1)], (0.0, PAINTED), white,
                  normals=[lean[0], lean[1], lean[2]])
    # the plates are welded in courses, which show as faint lines
    for y in np.arange(floor + 2.4, top - 1.5, 2.4):
        tube(mesh, (east, north, y), (east, north, y + 0.04), radius + 0.025, radius + 0.025, sides, steel, caps=False)
    tube(mesh, (east, north, top - 0.9), (east, north, top - 0.65), radius + 0.35, radius + 0.35, sides, white)
    for a, b in zip(turns[::3], turns[3::3]):
        tube(mesh, around(a, radius - 0.1, top), around(a, radius - 0.1, top + 1.1), 0.03, 0.03, 4, steel)
        for rail in (0.6, 1.1):
            tube(mesh, around(a, radius - 0.1, top + rail), around(b, radius - 0.1, top + rail), 0.025, 0.025, 4, steel, caps=False)
    climb = top - floor
    steps = int(climb / 0.2)
    start = np.arctan2(-north, -east)
    turn = [start + 0.27 * k / radius for k in range(steps + 1)]
    for k, t in enumerate(turn):
        out = np.array([np.cos(t), np.sin(t)])
        cuboid(mesh, (east + out[0] * (radius + 0.45), north + out[1] * (radius + 0.45)), out, 0.8, 0.28, floor + 0.2 * k, floor + 0.2 * k + 0.04, steel)
        if k % 5 == 0 and k + 5 <= steps:
            y, ahead = floor + 0.2 * k, turn[k + 5]
            tube(mesh, around(t, radius + 0.85, y), around(t, radius + 0.85, y + 1.1), 0.025, 0.025, 4, steel)
            for rail in (0.0, 1.1):
                tube(mesh, around(t, radius + 0.85, y + rail), around(ahead, radius + 0.85, y + 1.0 + rail), 0.03, 0.03, 4, steel, caps=False)


def dome(here, shape, floor, top):
    """A round house with a half ball on top."""
    mesh, (east, north), radius = here["metal"], shape.centroid.coords[0], float(shapely.minimum_bounding_radius(shape))
    white, sides, bands = (0.84, 0.84, 0.82), 48, 12
    spring = max(top - radius, floor + 1.0)
    tube(mesh, (east, north, floor - 1.0), (east, north, spring), radius, radius, sides, white, caps=False)
    ball = lambda t, up: np.array([np.cos(t) * np.cos(up), np.sin(t) * np.cos(up), np.sin(up)])  # noqa: E731
    turns, ups = np.linspace(0, 2 * np.pi, sides + 1), np.linspace(0, np.pi / 2, bands + 1)
    for a, b in zip(turns, turns[1:]):
        for low, high in zip(ups, ups[1:]):
            out = [ball(a, low), ball(b, low), ball(b, high), ball(a, high)]
            mesh.face([np.array([east, north, spring]) + o * (radius, radius, top - spring) for o in out], unit(sum(out)), [(0, 0)] * 4, (0.0, PAINTED), white, normals=out)


def jet_bridges(concourses, ground_y_of):
    """One bridge at each gate, parked back at an angle so that no two cross."""
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/airport/gates.tsv") if not line.startswith("#")]
    gates = [(r[0], np.array([float(r[2]), float(r[3])])) for r in lines[1:]]
    everything = unary_union([c for c in concourses])
    taken = []
    stands = []
    built = 0
    for name, spot in gates:
        shape = min(concourses, key=lambda c: c.exterior.distance(Point(spot)))
        line = shape.exterior
        d = line.project(Point(spot))
        at = np.array(line.interpolate(d).coords[0])
        a, b = np.array(line.interpolate(d - 1.5).coords[0]), np.array(line.interpolate(d + 1.5).coords[0])
        normal = unit(np.array([(b - a)[1], -(b - a)[0]]))
        if shape.contains(Point(at + normal * 1.0)):
            normal = -normal
        hub = at + normal * 3.8
        stands.append((name, at, normal))
        choice = None
        for length, angle in [(x, y) for x in (23.0, 18.0, 13.0, 8.0) for y in (48, -48, 25, -25, 68, -68, 0, 80, -80)]:
            t = np.radians(angle)
            way = np.array([normal[0] * np.cos(t) - normal[1] * np.sin(t), normal[0] * np.sin(t) + normal[1] * np.cos(t)])
            path = LineString([hub + way * 2.5, hub + way * (length + 2.5)]).buffer(2.3, cap_style="flat")
            if not path.intersects(everything) and all(not path.intersects(other) for other in taken):
                choice = (length, way, path)
                break
        if choice is None:
            say("no room for a bridge at gate", name)
            continue
        length, way, path = choice
        taken += [path, Point(hub).buffer(2.4)]
        bridge(node("gates"), at, hub, normal, way, length, ground_y_of(shape), float(ground(hub + way * length * 0.8)[0]))
        built += 1
    with open(f"{REPO}/assets/buildings/stands.tsv", "w") as file:
        file.write("# Where aircraft park nose-in: a point on the wall and the direction the nose points. Made by build_buildings.py; do not edit.\n")
        file.write("gate\teast [m]\tnorth [m]\theading [deg]\n")
        for name, at, normal in stands:
            file.write(f"{name}\t{at[0]:.2f}\t{at[1]:.2f}\t{np.degrees(np.arctan2(-normal[0], -normal[1])) % 360:.1f}\n")
    return built, len(gates)


def bridge(here, at, hub, normal, way, length, floor, apron):
    metal = here["metal"]
    white, grey, dark = (0.82, 0.83, 0.82), (0.63, 0.65, 0.67), (0.16, 0.17, 0.18)
    # fixed walkway and round rotunda on its column
    cuboid(metal, (at + hub) / 2 - normal * 0.3, normal, np.linalg.norm(hub - at) + 0.6, 2.4, floor + 4.5, floor + 7.3, white, rib=0.7)
    tube(metal, (*hub, floor - 0.6), (*hub, floor + 4.4), 0.55, 0.55, 10, grey)
    tube(metal, (*hub, floor + 4.3), (*hub, floor + 7.5), 2.15, 2.15, 14, white)
    tube(metal, (*hub, floor + 5.6), (*hub, floor + 6.6), 2.18, 2.18, 14, (0.12, 0.17, 0.22), GLASS, caps=False)
    tube(metal, (*hub, floor + 7.5), (*hub, floor + 7.75), 2.3, 2.3, 14, grey)
    # two telescoping tunnels, sloping down to the aircraft door
    first, end = 1.7, length
    split = first + (end - first) * 0.56
    drop = -0.55
    slope = lambda s: floor + 4.45 + drop * (s - first) / (end - first)  # noqa: E731
    for s0, s1, width, height, tone, low in ((first, split, 3.0, 2.95, white, 0.0), (split - 1.2, end, 2.66, 2.65, grey, 0.14)):
        y = slope(s0) + low
        cuboid(metal, hub + way * (s0 + s1) / 2, way, s1 - s0, width, y, y + height, tone, rib=0.55, lift=slope(s1) - slope(s0))
        cuboid(metal, hub + way * (s0 + s1) / 2, way, s1 - s0, width + 0.1, y - 0.12, y + 0.14, dark, lift=slope(s1) - slope(s0))
    cuboid(metal, hub + way * (split - 0.1), way, 0.25, 3.2, slope(split) - 0.15, slope(split) + 3.1, grey)
    # cab with windows and the folding hood that meets the fuselage
    y = slope(end)
    cab = hub + way * (end + 1.6)
    cuboid(metal, cab, way, 3.4, 3.6, y - 0.1, y + 3.0, white)
    cuboid(metal, cab + way * 0.05, way, 3.45, 3.66, y + 1.25, y + 2.25, (0.10, 0.15, 0.20), GLASS, bottom=False)
    cuboid(metal, cab, way, 3.6, 3.8, y + 3.0, y + 3.2, grey)
    cuboid(metal, hub + way * (end + 3.55), way, 0.5, 2.7, y + 0.1, y + 2.7, (0.30, 0.31, 0.33), RUBBER, rib=0.18)
    # the driven leg with its wheels
    s = first + (end - first) * 0.82
    leg = hub + way * s
    side = np.array([-way[1], way[0]])
    for k in (-1, 1):
        p = leg + side * k * 1.55
        cuboid(metal, p, way, 0.32, 0.28, apron + 0.7, slope(s) + 0.9, grey)
        w = leg + side * k * 1.2
        tube(metal, (*(w - side * 0.28), apron + 0.6), (*(w + side * 0.28), apron + 0.6), 0.6, 0.6, 10, dark, RUBBER)
    cuboid(metal, leg, side, 3.4, 0.45, apron + 0.75, apron + 1.15, (0.75, 0.62, 0.12))
    cuboid(metal, leg, side, 3.4, 0.3, slope(s) - 0.35, slope(s) - 0.05, grey)
    # service stairs beside the cab
    base = hub + way * (end - 0.6) + side * 2.4
    cuboid(metal, base, -way, 4.6, 0.9, apron + 0.15, apron + 0.3, grey, lift=y - apron - 0.2)
    cuboid(metal, base, -way, 4.6, 0.08, apron + 1.15, apron + 1.25, (0.75, 0.62, 0.12), lift=y - apron - 0.2)


def light_masts(terminal_shapes):
    """High masts along the edge of the terminal apron, clear of taxiways, runways and buildings."""
    outlines = json.load(open(f"{REPO}/data/airport/aprons.json"))["items"]
    aprons = [Polygon(np.array(i["points"]).reshape(-1, 2)).buffer(0) for i in outlines]
    ways = unary_union([LineString(np.array(i["points"]).reshape(-1, 2))
                        for i in json.load(open(f"{REPO}/data/airport/taxiways.json"))["items"]])
    buildings = unary_union(terminal_shapes)
    area = box(TERMINAL_AREA[0] - 150, TERMINAL_AREA[1] - 150, TERMINAL_AREA[2] + 100, TERMINAL_AREA[3] + 100)
    placed = []
    for apron in aprons:
        if not apron.intersects(area) or apron.area < 50000:
            continue
        line = apron.exterior
        for d in np.arange(0, line.length, 80.0):
            p = np.array(line.interpolate(d).coords[0])
            point = Point(p)
            if not area.contains(point) or ways.distance(point) < 24 or buildings.distance(point) < 8:
                continue
            if any(np.linalg.norm(p - q) < 55 for q in placed):
                continue
            placed.append(p)
            mast(node("masts"), p, unit(np.array(apron.representative_point().coords[0]) - p))
    return len(placed)


def mast(here, p, inward):
    metal = here["metal"]
    y = float(ground(p)[0])
    grey = (0.62, 0.64, 0.66)
    tube(metal, (*p, y - 0.5), (*p, y + 1.0), 0.8, 0.8, 8, (0.6, 0.59, 0.56))
    tube(metal, (*p, y + 1.0), (*p, y + 25.0), 0.36, 0.17, 8, grey)
    side = np.array([-inward[1], inward[0]])
    for height in (24.2, 25.0):
        cuboid(metal, p, side, 3.6, 0.18, y + height, y + height + 0.14, grey)
        for k in (-1.5, -0.5, 0.5, 1.5):
            lamp = p + side * k + inward * 0.3
            cuboid(metal, lamp, inward, 0.45, 0.6, y + height - 0.1, y + height + 0.42, (0.25, 0.26, 0.28))
            cuboid(metal, lamp + inward * 0.25, inward, 0.06, 0.5, y + height, y + height + 0.34, (0.95, 0.95, 0.90), GLASS)


BRICKS = [(0.55, 0.32, 0.25), (0.62, 0.42, 0.32), (0.72, 0.62, 0.50), (0.80, 0.76, 0.68), (0.68, 0.68, 0.66), (0.47, 0.34, 0.30),
          (0.84, 0.83, 0.80), (0.60, 0.55, 0.48)]
SHEETS = [(0.78, 0.79, 0.79), (0.68, 0.71, 0.74), (0.74, 0.69, 0.60), (0.55, 0.61, 0.68), (0.84, 0.82, 0.76), (0.50, 0.52, 0.54)]
HOUSE_WALLS = [(0.82, 0.80, 0.74), (0.62, 0.38, 0.30), (0.66, 0.70, 0.72), (0.76, 0.68, 0.55), (0.90, 0.90, 0.88), (0.55, 0.50, 0.44)]
HOUSE_ROOFS = [(0.24, 0.23, 0.23), (0.33, 0.28, 0.25), (0.42, 0.24, 0.20), (0.36, 0.38, 0.40), (0.20, 0.22, 0.25)]


def building(item, number, shape, photo):
    rng = np.random.default_rng(number + 77)
    bid, kind, height = item["id"], item.get("kind", "building"), float(item["height"])
    centre = np.array(shape.centroid.coords[0])
    terminal = TERMINAL_AREA[0] < centre[0] < TERMINAL_AREA[2] and TERMINAL_AREA[1] < centre[1] < TERMINAL_AREA[3]
    here = node(bid if terminal or bid in CONCOURSE_IDS else "tile_%d_%d" % (np.floor(centre[0] / 500), np.floor(centre[1] / 500)))
    outline = np.array(shape.exterior.coords)
    under = ground(outline)
    floor, foot = float(np.median(under)), float(under.min()) - 1.0
    top = floor + height
    roof = photo.colour(shape)
    share = 0.75
    if bid in NEW_SINCE_PHOTO:
        roof, share = NEW_SINCE_PHOTO[bid], 0.0
    pick = lambda colours: colours[int(rng.integers(len(colours)))]  # noqa: E731
    _, _, long, short = rectangle(shape)
    fill = shape.area / max(long * short, 1.0)
    name = item.get("name", "")
    works = kind in ("hangar", "warehouse", "industrial") or any(w in name for w in ("Cargo", "Embraer", "Skywest", "Hangar", "Amazon"))

    if bid == "b3104":
        floor = float(ground(np.array([[700, 860], [640, 900], [760, 1000], [700, 500], [900, 620]])).mean())
        middle = shape.intersection(HALL)
        for part in polygons(shape.difference(HALL)):
            if part.area > 60:
                concourse(here, part, number, floor, foot, photo.colour(part), share, rng)
        for part in polygons(middle):
            hall(here, part, number, floor, foot, floor + height, rng)
    elif bid == "b1025":
        concourse(here, shape, number, floor, foot, roof, share, rng)
    elif bid in TANKS:
        tank(here, shape, floor, top)
    elif bid in DOMES:
        dome(here, shape, floor, top)
    elif bid in GARAGES or kind == "parking":
        paint = (0.73, 0.70, 0.64) if bid != "b3695" else (0.80, 0.78, 0.73)
        wall(here["wall"], shape, foot, top, floor, number * 16 + GARAGE, paint)
        flat(here["roof"], shape.buffer(-0.3, join_style="mitre"), top, (0.85, number), roof)
        parapet(here, shape, top, floor, number, paint, height=1.0)
        roof_things(here, shape, top, rng, "garage")
        # stair and lift towers stand over the top deck
        for part in polygons(shape):
            line = part.buffer(-6).exterior if polygons(part.buffer(-6)) and part.buffer(-6).geom_type == "Polygon" else part.exterior
            for d in (0.1, 0.45, 0.72):
                p = np.array(line.interpolate(d, normalized=True).coords[0])
                stair = box(p[0] - 3, p[1] - 3, p[0] + 3, p[1] + 3)
                if shape.contains(stair):
                    wall(here["wall"], stair, top, top + 3.5, floor, number * 16 + PLAIN, (0.66, 0.60, 0.52))
                    flat(here["roof"], stair, top + 3.5, (0.0, number), (0.45, 0.45, 0.45))
    elif bid in TOWERS or (kind in ("office", "hotel") or (height > 20 and not works)):
        flat_building(here, shape, floor, foot, top, number, OFFICE, pick([(0.78, 0.74, 0.66), (0.70, 0.72, 0.74), (0.83, 0.82, 0.80)]),
                      roof, share, rng, "office")
        if bid in TOWERS:
            tower(here, shape, floor, top)
    elif works and fill > 0.72 and short > 12:
        paint = pick(SHEETS)
        rise = min(short * 0.07, height * 0.3)
        middle, way, side, length, width = gabled(here, shape, floor, foot, top - rise, top, number, METAL_WALL, paint, roof, 0.5)
        hangar_doors(here, middle, way, side, length, width, float(ground(middle + side * np.sign(np.dot(side, -middle)) * width / 2)[0]),
                     top - rise)
    elif shape.area < 320 and height < 9 and kind in ("building", "house", "residential") and not terminal:
        if shape.area < 25:
            flat_building(here, shape, floor, foot, top, number, PLAIN, pick(SHEETS), roof, share, rng, "shed")
        else:
            rise = min(short * 0.28, height * 0.4)
            gabled(here, shape, floor, foot, top - rise, top, number, HOUSE, pick(HOUSE_WALLS), pick(HOUSE_ROOFS), 0.4)
    elif works or kind == "roof" or (shape.area > 2500 and height < 13 and (shape.area > 4000 or rng.random() < 0.5)):
        flat_building(here, shape, floor, foot, top, number, METAL_WALL, pick(SHEETS), roof, share, rng, "works")
    else:
        flat_building(here, shape, floor, foot, top, number, BRICK, pick(BRICKS), roof, share, rng, "shop")


def write_glb(path):
    blob, views, accessors, meshes, nodes = bytearray(), [], [], [], []
    materials = ["wall", "roof", "metal"]

    def store(array, component, kind, target, extra=None):
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        count = array.size if kind == "SCALAR" else len(array)
        entry = {"bufferView": len(views) - 1, "componentType": component, "count": count, "type": kind}
        if extra:
            entry.update(extra)
        accessors.append(entry)
        return len(accessors) - 1

    for name in sorted(NODES):
        primitives = []
        for material, m in NODES[name].meshes.items():
            if not m.idx:
                continue
            pos = np.array(m.pos, np.float32)
            colour = np.c_[np.clip(np.array(m.col), 0, 1) * 255 + 0.5, np.full(len(pos), 255)].astype(np.uint8)
            primitives.append({"attributes": {
                "POSITION": store(pos, 5126, "VEC3", 34962, {"min": pos.min(0).tolist(), "max": pos.max(0).tolist()}),
                "NORMAL": store(np.array(m.nor, np.float32), 5126, "VEC3", 34962),
                "TEXCOORD_0": store(np.array(m.uv, np.float32), 5126, "VEC2", 34962),
                "TEXCOORD_1": store(np.array(m.uv2, np.float32), 5126, "VEC2", 34962),
                "COLOR_0": store(colour, 5121, "VEC4", 34962, {"normalized": True})},
                "indices": store(np.array(m.idx, np.uint32), 5125, "SCALAR", 34963),
                "material": materials.index(material)})
        if primitives:
            meshes.append({"name": name, "primitives": primitives})
            nodes.append({"name": name, "mesh": len(meshes) - 1})
    doc = {"asset": {"version": "2.0", "generator": "BNA buildings"}, "scene": 0, "scenes": [{"nodes": list(range(len(nodes)))}],
           "nodes": nodes, "meshes": meshes, "materials": [{"name": m} for m in materials], "accessors": accessors,
           "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    text = json.dumps(doc, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    blob.extend(b"\0" * (-len(blob) % 4))
    with open(path, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text)
        out.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
    return sum(len(m.idx) // 3 for n in NODES.values() for m in n.meshes.values())


def main():
    photo = Photo()
    items = json.load(open(f"{REPO}/data/airport/buildings.json"))["items"]
    built, terminal_shapes, concourses, floors = 0, [], [], {}
    for number, item in enumerate(items):
        points = np.array(item["points"]).reshape(-1, 2)
        holes = [np.array(h).reshape(-1, 2) for h in item.get("holes", [])]
        shape = Polygon(points, holes)
        if shape.distance(Point(0, 0)) > RADIUS or item["id"] in TUNNEL_BLOCKS:
            continue
        shape = shape.buffer(0).simplify(0.15)
        for part in polygons(shape):
            if part.area < 6:
                continue
            building(item, number, part, photo)
            built += 1
            if part.intersects(box(*TERMINAL_AREA)):
                terminal_shapes.append(part)
            if item["id"] == "b3104":
                for piece in polygons(part.difference(HALL)):
                    if piece.area > 60:
                        concourses.append(piece)
                        floors[piece.wkb] = float(ground(np.array([[700, 860], [640, 900], [760, 1000], [700, 500], [900, 620]])).mean())
            elif item["id"] == "b1025":
                concourses.append(part)
                floors[part.wkb] = float(np.median(ground(np.array(part.exterior.coords))))
    say("buildings", built)
    say("jet bridges", "%d of %d gates" % jet_bridges(concourses, lambda shape: floors[shape.wkb]))
    say("light masts", light_masts(terminal_shapes))
    triangles = write_glb(f"{REPO}/assets/buildings/buildings.glb")
    say("triangles", triangles, "nodes", len(NODES))


if __name__ == "__main__":
    main()
