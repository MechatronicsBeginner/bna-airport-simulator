"""Builds BNA's buildings, jet bridges and apron light masts from the map outlines.

Run: python build_buildings.py GROUND_FOLDER REPOSITORY
Reads the aerial photo and the ground heights, writes assets/buildings/buildings.glb.

Vertex data, read by world/buildings/*.gdshader:
  wall   UV = metres along the wall, metres above the floor; UV2 = wall length, building number * 16 + style; COLOR = paint
  roof   UV = east, north; UV2 = share of the aerial photo, building number; COLOR = roof colour
  metal  UV = metres along, metres above; UV2 = rib period (0 is smooth), finish (0 paint, 1 glass, 2 rubber); COLOR = paint
"""
import json
import pickle
import struct
import sys
import time

import mapbox_earcut
import numpy as np
import shapely
from PIL import Image, ImageDraw
from rasterio import features
from rasterio.transform import Affine
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

# the laser scan and the FAA's airport diagram of October 2026, read from the cloud workspace
SCAN_TOOLS, CHART = "/tmp/work/v2", "/tmp/work/faa/ground.pkl"
sys.path.append(SCAN_TOOLS)
from points import points as scan_points  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO = sys.argv[1], sys.argv[2]
RADIUS = 3000.0
TERMINAL_AREA = (450.0, 150.0, 1150.0, 1300.0)  # east from, north from, east to, north to
# the middle of b3104 is the tall check-in hall, the rest of it are the two-storey concourses
HALL = Polygon([(690, 838), (722, 900), (745, 945), (790, 955), (835, 925), (900, 760), (915, 660), (880, 615),
                (800, 610), (770, 662), (728, 800)])
# the chart's west wall between concourses B and C lies further out than the map's outline
WEST_HALL = Polygon([(681, 855), (745, 646), (772, 662), (750, 760), (728, 858), (705, 868)])
HALL_ROOF = unary_union([HALL, WEST_HALL])
CONCOURSE_IDS = ("b3104", "b1025")
TOWER_AT, TOWER_FLOOR = (265.55, -889.65), -8.96
# buildings on the chart that the map lacks: middle (east, north), area on the chart in square metres, height (from the scan
# where it saw them, else by kind: the last seven are newer than the scan)
CHART_BUILDINGS = [((1056, 287), 5212, 8.5), ((70, -699), 461, 3.5), ((1027, 796), 372, 17.0), ((-576, 2204), 373, 7.0),
                   ((567, -552), 2963, 11.0), ((2014, 1849), 7128, 11.0), ((-1173, -727), 4438, 11.0), ((-1096, -608), 3186, 11.0),
                   ((-558, 1404), 600, 8.0), ((-628, 1404), 600, 8.0), ((-593, 1342), 600, 8.0)]
# new since the photo was taken, so the photo says nothing about their roofs
NEW_SINCE_PHOTO = {"b1025": (0.30, 0.31, 0.32), "hall": (0.72, 0.73, 0.72), "b4637": (0.66, 0.67, 0.68)}
GARAGES = ("b3695", "b5143", "b3124")
TOWERS = ("b4391",)
HOTEL_PARTS = ("b1671",)  # the block beside the hotel tower
# still building sites with cranes when the scan flew, so the map's height is the better one
UNFINISHED_IN_SCAN = ("b4391", "b1671", "b4637")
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


def roof_levels(shape, floor, most=10):
    """The roof as the laser scan saw it, cut into level parts: [(polygon, height of its top)]. None where the scan is empty."""
    middle, way, _, _ = rectangle(shape)
    side = np.array([-way[1], way[0]])
    turn = np.array([way, side])
    local = (np.array(shape.exterior.coords) - middle) @ turn.T
    low, high = np.floor(local.min(0)), np.ceil(local.max(0))
    columns, rows = (high - low).astype(int) + 1
    e0, n0, e1, n1 = shape.bounds
    east, north, z, kind, _ = scan_points(e0, e1, n0, n1)
    keep = (kind != 7) & (kind != 18) & (z - floor > 2.0) & (z - floor < 70.0)
    cell = np.round((np.c_[east[keep], north[keep]] - middle) @ turn.T - low).astype(int)
    ok = (cell >= 0).all(1) & (cell[:, 0] < columns) & (cell[:, 1] < rows)
    grid = np.zeros((rows, columns))
    np.maximum.at(grid, (cell[ok, 1], cell[ok, 0]), z[keep][ok] - floor)
    u, v = np.meshgrid(np.arange(columns) + low[0], np.arange(rows) + low[1])
    where = middle + u[..., None] * way + v[..., None] * side
    inside = shapely.contains_xy(shape.buffer(-1.0), where[..., 0], where[..., 1])
    seen = inside & (grid > 0)
    if seen.sum() < 0.3 * max(inside.sum(), 1):
        return None
    nearest = nd.distance_transform_edt(~seen, return_distances=False, return_indices=True)
    smooth = nd.median_filter(grid[tuple(nearest)], 5)
    values = smooth[inside]
    levels = np.unique(np.quantile(values, np.linspace(0.03, 0.97, 12)))
    for _ in range(20):
        label = np.abs(values[:, None] - levels[None]).argmin(1)
        levels = np.array([values[label == k].mean() for k in range(len(levels)) if (label == k).any()])
    weight = np.bincount(np.abs(values[:, None] - levels[None]).argmin(1), minlength=len(levels)).astype(float)
    levels, weight = list(levels), list(weight)
    while len(levels) > 1 and np.diff(levels).min() < 1.5:
        k = int(np.diff(levels).argmin())
        total = max(weight[k] + weight[k + 1], 1.0)
        levels[k] = (levels[k] * weight[k] + levels[k + 1] * weight[k + 1]) / total
        weight[k] = total
        del levels[k + 1], weight[k + 1]
    label = np.abs(smooth[..., None] - np.array(levels)).argmin(-1)
    pieces = []
    for k in range(len(levels)):
        parts, count = nd.label(inside & (label == k))
        for j in range(1, count + 1):
            mask = parts == j
            if mask.sum() >= max(70, 0.012 * shape.area):
                pieces.append((int(mask.sum()), float(np.median(smooth[mask])), mask))
    if not pieces:
        return [(shape, floor + float(np.median(values)))]
    pieces.sort(key=lambda piece: -piece[0])
    out, taken = [], Polygon()
    for _, height, mask in sorted(pieces[1:most], key=lambda piece: -piece[1]):
        grown = nd.binary_dilation(mask)
        found = features.shapes(grown.astype(np.uint8), mask=grown, transform=Affine(1, 0, low[0] - 0.5, 0, 1, low[1] - 0.5))
        for geometry, _value in found:
            ring = np.array(geometry["coordinates"][0])
            part = Polygon(middle + ring @ turn).simplify(1.6).buffer(0).intersection(shape).difference(taken)
            for piece in polygons(part):
                if piece.area > 30:
                    out.append((piece, floor + height))
                    taken = unary_union([taken, piece])
    for piece in polygons(shape.difference(taken)):
        if piece.area > 6:
            out.append((piece, floor + pieces[0][1]))
    return out


def scan_top(shape, floor, share, otherwise):
    """One height for a roof: the given quantile of what the scan saw over it."""
    e0, n0, e1, n1 = shape.bounds
    east, north, z, kind, _ = scan_points(e0, e1, n0, n1)
    keep = shapely.contains_xy(shape.buffer(-1.0), east, north) & (kind != 7) & (kind != 18) & (z - floor > 2.0) & (z - floor < 70.0)
    return float(np.quantile(z[keep], share)) - floor if keep.sum() > 0.2 * shape.area else otherwise


def light_pole(here, p, y):
    tube(here["metal"], (*p, y), (*p, y + 7.0), 0.13, 0.08, 6, (0.55, 0.57, 0.60))
    for way in ((1.0, 0.0), (-1.0, 0.0)):
        cuboid(here["metal"], p + np.array(way) * 0.5, np.array(way), 0.8, 0.4, y + 6.9, y + 7.1, (0.22, 0.23, 0.25))


def garage(here, shape, floor, foot, number, paint, levels):
    """Open decks with concrete top decks: painted stalls (drawn by the roof shader), parapets, stair towers, ramps and lamps."""
    deck = (0.55, 0.54, 0.51)
    for part, top in levels:
        wall(here["wall"], part, foot, top, floor, number * 16 + GARAGE, paint)
        flat(here["roof"], part, top, (-1.0, number), deck)
        if part.area < 200:
            continue
        parapet(here, part, top, floor, number, paint, height=1.1)
        room = part.buffer(-9.0)
        if room.is_empty:
            continue
        _, way, _, _ = rectangle(part)
        side = np.array([-way[1], way[0]])
        middle = np.array(part.representative_point().coords[0])
        for u in np.arange(-150.0, 151.0, 26.0):
            for v in np.arange(-150.0, 151.0, 34.0):
                p = middle + way * u + side * v
                if room.contains(Point(p)):
                    light_pole(here, p, top)
    whole = shape.buffer(-5.0, join_style="mitre")
    for part in polygons(whole):
        line = part.exterior
        for share in (0.08, 0.41, 0.73):
            d = share * line.length
            p = np.array(line.interpolate(d).coords[0])
            way = unit(np.array(line.interpolate(d + 1.0).coords[0]) - p)
            side = np.array([-way[1], way[0]])
            top = max((y for piece, y in levels if piece.distance(Point(p)) < 1.0), default=levels[0][1])
            stair = Polygon([p + way * a + side * b for a, b in ((-3.5, -3), (3.5, -3), (3.5, 3), (-3.5, 3))])
            wall(here["wall"], orient(stair, 1.0), top - 1.0, top + 4.2, floor, number * 16 + PLAIN, (0.62, 0.52, 0.42))
            flat(here["roof"], stair, top + 4.2, (0.0, number), (0.40, 0.40, 0.40))
            cuboid(here["metal"], p, way, 1.6, 6.1, top, top + 3.6, (0.13, 0.19, 0.25), GLASS, bottom=False)
    # a ramp with kerbs on the biggest deck
    part, top = max(levels, key=lambda level: level[0].area)
    _, way, _, _ = rectangle(part)
    side = np.array([-way[1], way[0]])
    middle = np.array(part.representative_point().coords[0]) + side * 9.0
    if part.buffer(-2).contains(LineString([middle - way * 16, middle + way * 16]).buffer(5)):
        cuboid(here["metal"], middle, way, 30.0, 7.0, top + 0.02, top + 0.12, (0.30, 0.30, 0.30), lift=3.0)
        for k in (-1, 1):
            cuboid(here["metal"], middle + side * k * 3.7, way, 30.0, 0.35, top, top + 1.0, paint, lift=3.0)


def control_tower(here):
    """BNA's tower as the scan shows it: a broad round shaft, a walkway at 45 m, a cab with outward-leaning glass, aerials."""
    mesh, (east, north), floor = here["metal"], TOWER_AT, TOWER_FLOOR
    concrete, pale, steel, dark = (0.74, 0.72, 0.67), (0.84, 0.83, 0.80), (0.45, 0.47, 0.50), (0.08, 0.10, 0.13)
    at = lambda turn, out, y: (east + np.cos(turn) * out, north + np.sin(turn) * out, floor + y)  # noqa: E731
    disc = lambda y0, y1, r0, r1, color, finish=PAINTED, sides=48: tube(  # noqa: E731
        mesh, (east, north, floor + y0), (east, north, floor + y1), r0, r1, sides, color, finish)
    disc(-1.0, 41.5, 4.7, 4.5, concrete)
    for y in np.arange(4.0, 41.0, 4.0):
        disc(y, y + 0.07, 4.73, 4.73, (0.55, 0.54, 0.50))
    for turn in np.radians((20.0, 200.0, 290.0)):
        out = np.array([np.cos(turn), np.sin(turn)])
        for y in np.arange(3.0, 39.0, 4.0):
            cuboid(mesh, np.array(TOWER_AT) + out * 4.62, out, 0.25, 0.7, floor + y, floor + y + 2.9, dark, GLASS)
    disc(41.5, 44.0, 4.5, 6.2, pale)
    disc(44.0, 44.4, 6.5, 6.5, (0.62, 0.62, 0.60))
    turns = np.linspace(0, 2 * np.pi, 33)
    for a, b in zip(turns, turns[1:]):
        tube(mesh, at(a, 6.4, 44.4), at(a, 6.4, 45.7), 0.06, 0.06, 4, steel)
        for rail in (45.0, 45.7):
            tube(mesh, at(a, 6.4, rail), at(b, 6.4, rail), 0.05, 0.05, 4, steel, caps=False)
    disc(44.4, 47.2, 4.6, 4.6, concrete, sides=12)
    disc(46.7, 47.3, 4.9, 4.9, pale, sides=12)
    disc(47.3, 50.4, 4.55, 5.55, (0.10, 0.17, 0.22), GLASS, sides=12)
    for turn in np.linspace(0, 2 * np.pi, 13)[:-1]:
        tube(mesh, at(turn, 4.57, 47.3), at(turn, 5.57, 50.4), 0.09, 0.09, 4, pale)
    disc(50.4, 51.0, 5.8, 5.6, pale, sides=24)
    disc(51.0, 51.4, 3.0, 2.6, steel, sides=16)
    for turn, out, tall in ((0.3, 4.6, 2.0), (1.7, 3.8, 1.3), (2.9, 4.9, 2.2), (4.2, 4.2, 1.6), (5.3, 1.2, 3.4)):
        tube(mesh, at(turn, out, 50.9), at(turn, out, 50.9 + tall), 0.06, 0.04, 4, (0.75, 0.20, 0.16) if tall > 3 else steel)
    tube(mesh, at(0.0, 0.0, 51.2), at(0.0, 0.0, 52.2), 0.9, 0.9, 12, pale)


def raised(here, shape, floor, foot, top, number, roof, photo_share):
    """A higher part of a concourse's roof: pale panels with one band of clerestory glass, not rows of house windows."""
    wall(here["wall"], shape, foot, top, floor, number * 16 + PLAIN, (0.78, 0.79, 0.79))
    if top - foot > 2.4:
        band = shape.buffer(0.06, join_style="mitre")
        wall(here["metal"], band, top - 1.9, top - 0.6, floor, 0.0, (0.13, 0.20, 0.27))
    flat(here["roof"], shape, top, (photo_share, number), roof)
    parapet(here, shape, top, floor, number, (0.80, 0.81, 0.81), height=0.5)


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
    along = (np.array([p for g in polygons(shape) for p in g.exterior.coords]) - centre) @ way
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


def aircraft_plan(at, fwd):
    """A 737-800 from above at a stand: `at` is the wall point, `fwd` the way its nose points."""
    left = np.array([-fwd[1], fwd[0]])
    nose = at - fwd * NOSE_GAP
    p = lambda back, out: nose - fwd * back + left * out  # noqa: E731
    half = [(0, 0.4), (3, 1.9), (13, 1.9), (13, 6.0), (17, 6.0), (24, 17.9), (26.5, 17.9), (23, 2.0), (34, 1.9), (38.5, 7.2),
            (40, 7.2), (39.5, 0.5)]
    return Polygon([p(b, o) for b, o in half] + [p(b, -o) for b, o in half[::-1]]).buffer(0)


NOSE_GAP = 9.7
# new gates of the satellite concourse on the side that the gate table leaves empty
SATELLITE_SIDE = 4


def satellite_stands(shape, others):
    """Wall points and normals for S1 to S8, spread along both long sides, their aircraft clear of each other and of walls."""
    middle, way, length, width = rectangle(shape)
    side = np.array([-way[1], way[0]])
    out, planes = [], []
    # the gate table already lines C4 to C11 along one side and both ends; only the free long side gets new stands
    for sign in (-1.0,):
        spread = (length + 20.0) / SATELLITE_SIDE
        for spacing in np.arange(spread + 4, 37.0, -1.0):
            trial = []
            for k in range(SATELLITE_SIDE):
                along = (k - (SATELLITE_SIDE - 1) / 2) * spacing
                ray = LineString([middle + way * along + side * sign * 80, middle + way * along])
                hit = ray.intersection(shape.exterior)
                point = np.array(min(getattr(hit, "geoms", [hit]), key=lambda g: g.distance(Point(ray.coords[0]))).coords[0]) \
                    if not hit.is_empty else middle + way * along + side * sign * width / 2
                trial.append((point, side * sign))
            shapes = [aircraft_plan(p, -n) for p, n in trial]
            if all(not a.intersects(others) for a in shapes) and all(not a.intersects(b) for i, a in enumerate(shapes) for b in shapes[i + 1:]):
                break
        else:
            say("satellite side does not fit", sign, "spacing", spacing)
        out += trial
        planes += shapes
    return [("S%d" % (k + 1), p, n) for k, (p, n) in enumerate(out)]


def jet_bridges(concourses, ground_y_of, satellite, buildings):
    """A docked bridge at each gate with a parked aircraft, a parked-back one at the others."""
    rows = lambda name: [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/airport/{name}")  # noqa: E731
                         if not line.startswith("#") and line.strip()][1:]
    parked = {r[0] for r in rows("parked.tsv")}
    stands = []
    for r in rows("gates.tsv"):
        spot = np.array([float(r[2]), float(r[3])])
        shape = min(concourses, key=lambda c: c.exterior.distance(Point(spot)))
        line = shape.exterior
        d = line.project(Point(spot))
        at = np.array(line.interpolate(d).coords[0])
        a, b = np.array(line.interpolate(d - 1.5).coords[0]), np.array(line.interpolate(d + 1.5).coords[0])
        normal = unit(np.array([(b - a)[1], -(b - a)[0]]))
        if shape.contains(Point(at + normal * 1.0)):
            normal = -normal
        stands.append((r[0], at, normal))
    stands += satellite_stands(satellite, unary_union(
        [buildings.difference(satellite.buffer(0.5)), *(aircraft_plan(at, -normal) for _, at, normal in stands)]))
    planes = {name: aircraft_plan(at, -normal) for name, at, normal in stands}
    parked |= {name for name in planes if name.startswith("S")}
    walls = buildings.buffer(0.3)
    taken, built, missed = [], 0, []
    for name, at, normal in sorted(stands, key=lambda s: s[0] not in parked):
        shape = min(concourses, key=lambda c: c.exterior.distance(Point(at)))
        floor, fwd = ground_y_of(shape), -normal
        left = np.array([-fwd[1], fwd[0]])
        docked = name in parked
        door = at - fwd * (NOSE_GAP + 5.0) + left * 1.9
        others = [planes[n] for n in planes if n in parked and n != name]
        choice = None
        for reach, out, hand in [(x, y, h) for h in (1.0, -1.0) for y in (4.0, 6.5, 2.8, 9.0, 11.5)
                                 for x in (15.0, 12.0, 18.0, 10.0, 21.0, 8.0, 6.0, 24.0, 28.0)]:
            if docked and hand < 0:
                continue
            hub = at + left * reach * hand + normal * out
            if docked:
                end = door + left * 3.3
            else:
                end = at + left * max(reach - 9.0, 7.0) * hand + normal * (out + 7.0)
            anchor = np.array(shape.exterior.interpolate(shape.exterior.project(Point(hub))).coords[0])
            if np.linalg.norm(anchor - hub) > 22.0 or shape.contains(Point(hub)):
                continue
            run = LineString([hub + unit(end - hub) * 2.6, end]).buffer(1.9, cap_style="flat")
            path = unary_union([run, Point(hub).buffer(2.4), Point(end).buffer(2.0)])
            if path.intersects(walls) or any(path.intersects(o) for o in taken) or any(path.intersects(o) for o in others):
                continue
            if docked and run.intersects(planes[name]):
                continue
            choice = (hub, end, anchor, path)
            break
        if choice is None:
            missed.append(name)
            continue
        hub, end, anchor, path = choice
        taken.append(path)
        bridge(node("gates"), anchor, hub, end, floor, float(ground(end)[0]), (door, left) if docked else None, fwd)
        built += 1
    if missed:
        say("no room for a bridge at gates", " ".join(missed))
    with open(f"{REPO}/assets/buildings/stands.tsv", "w") as file:
        file.write("# Where aircraft park nose-in: a point on the wall and the direction the nose points. Made by build_buildings.py; do not edit.\n")
        file.write("gate\teast [m]\tnorth [m]\theading [deg]\n")
        for name, at, normal in stands:
            file.write(f"{name}\t{at[0]:.2f}\t{at[1]:.2f}\t{np.degrees(np.arctan2(-normal[0], -normal[1])) % 360:.1f}\n")
    return built, len(stands)


def bridge(here, anchor, hub, end, floor, apron, dock, fwd):
    """Rotunda at the wall, telescoping boxes down to the cab, the driven leg and the service stairs under and beside the outer box."""
    metal = here["metal"]
    white, grey, dark = (0.82, 0.83, 0.82), (0.55, 0.57, 0.60), (0.14, 0.15, 0.16)
    deck = floor + 4.4
    # fixed walkway from the wall and the round rotunda on its column
    back = unit(anchor - hub)
    cuboid(metal, (anchor + hub) / 2, back, np.linalg.norm(anchor - hub) + 0.4, 2.5, deck, deck + 2.8, white, rib=0.7)
    tube(metal, (*hub, apron - 0.3), (*hub, deck), 0.55, 0.55, 10, grey)
    tube(metal, (*hub, deck - 0.15), (*hub, deck + 3.1), 2.15, 2.15, 16, white)
    tube(metal, (*hub, deck + 1.3), (*hub, deck + 2.2), 2.18, 2.18, 16, (0.10, 0.16, 0.22), GLASS, caps=False)
    tube(metal, (*hub, deck + 3.1), (*hub, deck + 3.35), 2.3, 2.3, 16, grey)
    way = unit(end - hub)
    side = np.array([-way[1], way[0]])
    sill = apron + 2.65 if dock else apron + 2.9
    first, last = 1.9, float(np.linalg.norm(end - hub))
    slope = lambda s: deck + (sill - deck) * min(max((s - first) / (last - first), 0.0), 1.0)  # noqa: E731
    count = 3 if last - first > 17.0 else 2
    step = (last - first) / count
    for k in range(count):
        s0, s1 = first + step * k - (0.6 if k else 0.0), first + step * (k + 1)
        width, height, tone = 2.55 + 0.22 * k, 2.6 + 0.14 * k, (white, (0.70, 0.72, 0.73), white)[k]
        y = slope(s0) - 0.04 * k
        rise = slope(s1) - slope(s0)
        middle = hub + way * (s0 + s1) / 2
        cuboid(metal, middle, way, s1 - s0, width, y, y + height, tone, rib=0.5, lift=rise)
        cuboid(metal, middle, way, s1 - s0, width + 0.1, y - 0.14, y + 0.12, dark, lift=rise)
        cuboid(metal, middle, way, s1 - s0, width + 0.08, y + height - 0.1, y + height + 0.06, grey, lift=rise)
        if k:
            cuboid(metal, hub + way * s0, way, 0.22, width + 0.2, slope(s0) - 0.2, slope(s0) + height + 0.1, grey)
    outer = 2.55 + 0.22 * (count - 1)
    # the cab: a round joint, then the box turned square to the fuselage
    tube(metal, (*end, sill - 0.2), (*end, sill + 3.0), 1.75, 1.75, 14, white)
    tube(metal, (*end, sill + 3.0), (*end, sill + 3.2), 1.85, 1.85, 14, grey)
    if dock:
        door, left = dock
        axis = -left
        cab = door + left * 2.05
    else:
        axis = way
        cab = end + way * 1.5
    cuboid(metal, cab, axis, 2.9, 3.3, sill - 0.14, sill + 2.85, white)
    cuboid(metal, cab, axis, 2.95, 3.36, sill + 1.25, sill + 2.2, (0.09, 0.14, 0.19), GLASS, bottom=False)
    cuboid(metal, cab, axis, 3.05, 3.45, sill + 2.85, sill + 3.05, grey)
    nose = cab + axis * 1.73
    # folding hood: ribbed rubber round the door, touching the skin
    for k in (-1, 1):
        across = np.array([-axis[1], axis[0]])
        cuboid(metal, nose + across * k * 1.2, axis, 0.62, 0.35, sill - 0.05, sill + 2.45, (0.07, 0.07, 0.08), RUBBER, rib=0.15)
    cuboid(metal, nose, axis, 0.62, 2.75, sill + 2.2, sill + 2.55, (0.07, 0.07, 0.08), RUBBER, rib=0.15)
    cuboid(metal, nose - axis * 0.1, axis, 0.7, 2.5, sill - 0.14, sill, dark)
    # driven leg: two columns clamped to the outer box, a crossbeam and a wheel on each side
    s = last - max(step * 0.45, 3.2)
    leg = hub + way * s
    for k in (-1, 1):
        col = leg + side * k * (outer / 2 + 0.16)
        cuboid(metal, col, way, 0.42, 0.3, apron + 0.8, slope(s) + 1.6, (0.66, 0.68, 0.70))
        wheel = leg + side * k * (outer / 2 - 0.1)
        tube(metal, (*(wheel - side * 0.26), apron + 0.55), (*(wheel + side * 0.26), apron + 0.55), 0.55, 0.55, 12, dark, RUBBER)
        tube(metal, (*(wheel - side * 0.28), apron + 0.55), (*(wheel + side * 0.28), apron + 0.55), 0.22, 0.22, 8, grey)
    cuboid(metal, leg, side, outer + 0.62, 0.55, apron + 0.95, apron + 1.35, (0.72, 0.58, 0.10))
    cuboid(metal, leg, side, outer + 0.62, 0.35, slope(s) - 0.42, slope(s) - 0.12, grey)
    # service stairs: a landing at the outer box's end, on the side towards the building, and one flight down
    hand = 1.0 if np.dot(side, fwd) > 0 else -1.0
    off = side * hand * (outer / 2 + 0.55)
    top_s = last - 2.0
    high = slope(top_s)
    cuboid(metal, hub + way * top_s + off, way, 1.2, 1.1, high - 0.12, high, grey)
    cuboid(metal, hub + way * top_s + off + side * hand * 0.55, way, 1.2, 0.06, high + 0.95, high + 1.05, (0.72, 0.58, 0.10))
    run, rise = (high - apron) * 1.25, high - apron
    steps = max(int(rise / 0.22), 4)
    for k in range(steps):
        p = hub + way * (top_s - 0.6 - run * (k + 0.5) / steps) + off
        y = high - rise * (k + 1) / steps
        cuboid(metal, p, way, run / steps + 0.04, 0.9, y, y + 0.06, grey)
    foot = hub + way * (top_s - 0.6 - run) + off
    for k in (-1, 1):
        a, b = foot + side * k * 0.47, hub + way * (top_s - 0.6) + off + side * k * 0.47
        tube(metal, (*a, apron + 0.05), (*b, high - 0.1), 0.07, 0.07, 4, dark)
        tube(metal, (*a, apron + 1.05), (*b, high + 1.0), 0.035, 0.035, 4, (0.72, 0.58, 0.10))
        for t in (0.0, 0.5, 1.0):
            p = a + (b - a) * t
            tube(metal, (*p, apron + rise * t), (*p, apron + rise * t + 1.05), 0.03, 0.03, 4, (0.72, 0.58, 0.10))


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

    on_airport = AIRPORT.intersects(shape)
    tall_kind = bid in TOWERS or bid in HOTEL_PARTS or kind in ("office", "hotel")
    big = on_airport and shape.area > 1500 and bid not in (*TANKS, *DOMES, *CONCOURSE_IDS, *UNFINISHED_IN_SCAN)

    if bid == "b3104":
        floor = float(ground(np.array([[700, 860], [640, 900], [760, 1000], [700, 500], [900, 620]])).mean())
        middle = shape.intersection(HALL_ROOF)
        for part in polygons(shape.difference(HALL_ROOF)):
            if part.area > 60:
                concourse(here, part, number, floor, foot, photo.colour(part), share, rng)
                if part.area < 1500:
                    continue
                for piece, y in roof_levels(part, floor) or []:
                    # taller readings here are cranes
                    if 12.1 < y - floor < 19.0 and piece.area > 150:
                        raised(here, piece, floor, floor + 10.6, y, number, photo.colour(piece), share)
        for part in polygons(middle):
            hall(here, part, number, floor, foot, floor + height, rng)
    elif bid == "b1025":
        concourse(here, shape, number, floor, foot, roof, share, rng)
    elif bid in TANKS:
        tank(here, shape, floor, top)
    elif bid in DOMES:
        dome(here, shape, floor, top)
    elif on_airport and shape.area < 150 and height < 9:
        # equipment huts on the airfield
        paint = (0.80, 0.80, 0.77) if number % 3 else (0.70, 0.72, 0.73)
        wall(here["wall"], shape, foot, top, floor, number * 16 + PLAIN, paint)
        flat(here["roof"], shape, top, (0.0, number), (0.60, 0.61, 0.62))
    elif bid in GARAGES or kind == "parking":
        paint = (0.73, 0.70, 0.64) if bid != "b3695" else (0.80, 0.78, 0.73)
        levels = roof_levels(shape, floor) if big else None
        garage(here, shape, floor, foot, number, paint, levels or [(shape, top)])
    elif big and not (works and fill > 0.72 and short > 12) and roof_levels(shape, floor):
        # everything beside the terminal is modern panel and ribbon glass, never brick
        office = tall_kind or height > 20 or (terminal and not works)
        style, paint = (OFFICE, (0.80, 0.77, 0.69)) if office else (METAL_WALL, pick(SHEETS)) if works else (BRICK, pick(BRICKS))
        levels = roof_levels(shape, floor)
        for part, y in levels:
            flat_building(here, part, floor, foot, y, number, style, paint, roof, share, rng, "shed" if office else "works")
        if bid in TOWERS:
            part, y = max(levels, key=lambda level: level[1])
            tower(here, part, floor, y)
    elif bid in TOWERS or (kind in ("office", "hotel") or (height > 20 and not works)):
        flat_building(here, shape, floor, foot, top, number, OFFICE, pick([(0.78, 0.74, 0.66), (0.70, 0.72, 0.74), (0.83, 0.82, 0.80)]),
                      roof, share, rng, "office")
        if bid in TOWERS:
            tower(here, shape, floor, top)
    elif works and fill > 0.72 and short > 12:
        if big:
            height = scan_top(shape, floor, 0.95, height)
            top = floor + height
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
    elif terminal:
        flat_building(here, shape, floor, foot, top, number, OFFICE, (0.80, 0.79, 0.75), roof, share, rng, "office")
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


def chart_items(items):
    """The chart's buildings that the map lacks, and the map without the pieces they replace."""
    black = polygons(unary_union([g.buffer(0) for g in pickle.load(open(CHART, "rb"))[1]]))
    black_all = [p for g in pickle.load(open(CHART, "rb"))[1] for p in polygons(g.buffer(0))]
    added = []
    for k, (middle, area, height) in enumerate(CHART_BUILDINGS):
        near = [p for p in black_all + black if p.centroid.distance(Point(middle)) < 45]
        if not near:
            say("not on the chart:", middle)
            continue
        shape = min(near, key=lambda p: abs(p.area - area) / area + p.centroid.distance(Point(middle)) / 50)
        say("chart building", middle, "area", int(shape.area), "of", area)
        added.append({"id": "c%02d" % k, "kind": "hangar" if area > 2000 and height >= 11 else "building", "height": height,
                      "points": list(np.array(shape.exterior.coords[:-1]).ravel())})
    covered = unary_union([Polygon(np.array(a["points"]).reshape(-1, 2)) for a in added])
    kept = []
    for item in items:
        shape = Polygon(np.array(item["points"]).reshape(-1, 2)).buffer(0)
        if item["id"] in CONCOURSE_IDS or shape.intersection(covered).area < 0.5 * shape.area:
            kept.append(item)
    return kept + added


AIRPORT = Polygon(np.array(json.load(open(f"{REPO}/data/airport/boundary.json"))["items"][0]["points"]).reshape(-1, 2)).buffer(0)


def main():
    photo = Photo()
    items = chart_items(json.load(open(f"{REPO}/data/airport/buildings.json"))["items"])
    built, terminal_shapes, concourses, floors, concourse_ids = 0, [], [], {}, []
    for number, item in enumerate(items):
        points = np.array(item["points"]).reshape(-1, 2)
        holes = [np.array(h).reshape(-1, 2) for h in item.get("holes", [])]
        shape = Polygon(points, holes)
        if item["id"] == "b3104":
            shape = max(polygons(unary_union([shape.buffer(0), WEST_HALL])), key=lambda p: p.area)
        # the tower's own round footprint gives way to the modelled tower
        if shape.area < 400 and shape.distance(Point(TOWER_AT)) < 4.0:
            continue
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
                        concourse_ids.append("b3104")
                        floors[piece.wkb] = float(ground(np.array([[700, 860], [640, 900], [760, 1000], [700, 500], [900, 620]])).mean())
            elif item["id"] == "b1025":
                concourses.append(part)
                concourse_ids.append("b1025")
                floors[part.wkb] = float(np.median(ground(np.array(part.exterior.coords))))
    say("buildings", built)
    control_tower(node("control_tower"))
    satellite = next(c for c, i in zip(concourses, concourse_ids) if i == "b1025")
    say("jet bridges", "%d of %d gates" % jet_bridges(concourses, lambda shape: floors[shape.wkb], satellite, unary_union(terminal_shapes)))
    say("light masts", light_masts(terminal_shapes))
    triangles = write_glb(f"{REPO}/assets/buildings/buildings.glb")
    say("triangles", triangles, "nodes", len(NODES))


if __name__ == "__main__":
    main()
