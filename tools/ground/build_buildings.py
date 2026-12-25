"""Builds BNA's buildings, jet bridges and apron light masts from the map outlines.

Run: python build_buildings.py GROUND_FOLDER REPOSITORY SCAN_FOLDER
Reads the aerial photo, the ground heights, the laser scan (scan.py) and the FAA's chart (read_chart.py), writes assets/buildings/buildings.glb.

Vertex data, read by world/buildings/*.gdshader:
  wall   UV = metres along the wall, metres above the floor; UV2 = wall length, building number * 16 + style; COLOR = paint
  roof   UV = east, north; UV2 = share of the aerial photo, building number; COLOR = roof colour
  metal  UV = metres along, metres above; UV2 = rib period (0 is smooth), finish (0 paint, 1 glass, 2 rubber); COLOR = paint
"""
import json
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

sys.path.append(__file__.rsplit("/", 1)[0])
sys.path.append(__file__.rsplit("/", 2)[0] + "/terminal")
sys.path.append(__file__.rsplit("/", 2)[0] + "/ops")
import concourse as pier  # noqa: E402
import concourse_d  # noqa: E402
from scan import Scan  # noqa: E402
from solid import (BRICK, CONCOURSE, CURTAIN, GARAGE, GLASS, HOUSE, METAL_WALL, NODES, OFFICE, PAINTED, PLAIN, RUBBER,  # noqa: E402
                   cuboid, flat, node, parapet, polygons, rectangle, rings, tube, unit, wall, walls_of, write_glb)
from sweeps import Sweeps  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO, SCAN = sys.argv[1], sys.argv[2], Scan(sys.argv[3])
RADIUS = 3000.0
TERMINAL_AREA = (450.0, 150.0, 1150.0, 1300.0)  # east from, north from, east to, north to
WALL_ROWS = []
CONCOURSE_IDS = ("b3104", "b1025", "b3367")
TOWER_AT, TOWER_FLOOR = (265.55, -889.65), -8.96
# buildings on the chart that the map lacks: middle (east, north), area on the chart in square metres, height (from the scan
# where it saw them, else by kind: the last seven are newer than the scan). The chart's rough bar at (1056, 287) is the longer concourse D.
CHART_BUILDINGS = [((70, -699), 461, 3.5), ((1027, 796), 372, 17.0), ((-576, 2204), 373, 7.0),
                   ((567, -552), 2963, 11.0), ((2014, 1849), 7128, 11.0), ((-1173, -727), 4438, 11.0), ((-1096, -608), 3186, 11.0),
                   ((-558, 1404), 600, 8.0), ((-628, 1404), 600, 8.0), ((-593, 1342), 600, 8.0)]
# new since the photo was taken, so the photo says nothing about their roofs
NEW_SINCE_PHOTO = {"b1025": (0.30, 0.31, 0.32), "b3367": (0.78, 0.78, 0.77)}
TANKS = ("b0732", "b1393", "b3729", "b4825", "b4881", "b5002")  # the fuel farm beside Donelson Pike
DOMES = ("b2020",)
TUNNEL_BLOCKS = ("b2961", "b6064")  # beside the mouth of Murfreesboro Pike's tunnel, drawn by build_tunnel.py
# drawn by tools/terminal: the north check-in hall, the curbs with their canopies, the hotel, the garages and the end of concourse D
TERMINAL = ("b2448", "b4637", "b0521", "b2167", "b4391", "b1671", "b3124", "b5143", "b3695", "b3367")
INSIDE_CONCOURSE_D = ("b0216", "b4997")  # on the map, but the concourse stands there since 2020


start = time.time()


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


GRID = json.load(open(f"{GROUND}/height_near.json"))
HEIGHTS = np.fromfile(f"{GROUND}/height_drive.r16", "<u2").reshape(GRID["count"], -1) * GRID["scale"] + GRID["offset"]


def ground(points):
    points = np.atleast_2d(points)
    return nd.map_coordinates(HEIGHTS, [(GRID["north"] - points[:, 1]) / GRID["step"], (points[:, 0] - GRID["west"]) / GRID["step"]],
                              order=1, mode="nearest")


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


def roof_things(here, shape, y, rng, kind, taken=()):
    """Air conditioners, ducts and skylights, more on larger roofs. `taken` are places with their radius that stay free."""
    room = shape.buffer(-3.0)
    if room.is_empty:
        return
    area = shape.area
    _, way, _, _ = rectangle(shape)
    side = np.array([-way[1], way[0]])
    e0, n0, e1, n1 = room.bounds
    taken = list(taken)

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
    for _ in range(int(min(area / {"garage": 1e9, "pier": 650}.get(kind, 260), 60)) + (1 if area > 250 and kind != "garage" else 0)):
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
    if area > 1500 and kind not in ("garage", "pier"):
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
    east, north, z, kind, _ = SCAN.points(e0, e1, n0, n1)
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
    east, north, z, kind, _ = SCAN.points(e0, e1, n0, n1)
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


def built_of_bays(shape):
    return pier.HALL_ROOF.buffer(80).intersects(shape) and not pier.is_newest(shape)


def rise_of(shape):
    """Concourse C, south of the hall, stands a little higher than A and B."""
    return pier.RISE_OF_C if shape.centroid.y < 750 else 0.0


def bays(here, shape, number, floor, foot, roof, photo_share, rng):
    """Concourses A, B and C: walls of finished pieces, a flat roof behind their parapet, and a dark core under the upper floor."""
    top = floor + rise_of(shape) + pier.ROOF
    rows = pier.dress(shape, floor, rise_of(shape), pier.inside(shape), lambda p: float(ground(p)[0]), rng)
    WALL_ROWS.extend(rows)
    flat(here["roof"], shape.buffer(-0.28, join_style="mitre"), top, (0.25, number), pier.MEMBRANE)
    for part in pier.shell(shape, rows):
        wall(here["wall"], part, foot, floor + 4.0, floor, number * 16 + PLAIN, (0.20, 0.20, 0.21))
    metal, taken = here["metal"], []
    for a, b in pier.JOINTS:
        cover = LineString([a, b])
        if shape.contains(cover.centroid):
            cover = cover.buffer(0.55, cap_style="flat").intersection(shape.buffer(-0.3))
            wall(metal, cover, top, top + 0.30, floor, 0.0, (0.82, 0.81, 0.77))
            flat(metal, cover, top + 0.30, (0.0, PAINTED), (0.82, 0.81, 0.77))
    for spot, way in pier.SKYLIGHTS:
        if shape.contains(Point(spot)):
            skylight(metal, np.array(spot), unit(np.array(way)), top)
            taken.append((np.array(spot), 7.0))
    for spot, radius in pier.DOMES:
        if shape.contains(Point(spot)):
            tube(metal, (*spot, top), (*spot, top + 0.55), radius + 0.15, radius + 0.15, 24, (0.80, 0.81, 0.80))
            tube(metal, (*spot, top + 0.55), (*spot, top + 0.55 + radius * 0.22), radius, radius * 0.62, 24, TEAL, GLASS)
            tube(metal, (*spot, top + 0.55 + radius * 0.22), (*spot, top + 0.55 + radius * 0.33), radius * 0.62, 0.05, 24, TEAL, GLASS)
            taken.append((np.array(spot), radius + 2.0))
    roof_things(here, shape, top, rng, "pier", taken)


TEAL = (0.36, 0.56, 0.54)


def skylight(mesh, at, way, y, long=10.0, wide=5.0, rise=1.25):
    """A gable of teal glass on a kerb, its ridge along `way`, with ribs between the panes."""
    side, frame, kerb = np.array([-way[1], way[0]]), (0.72, 0.74, 0.73), 0.5
    cuboid(mesh, at, way, long + 0.3, wide + 0.3, y, y + kerb, (0.80, 0.81, 0.80), bottom=False)
    corner = lambda a, b, up: (*(at + way * a + side * b), y + kerb + up)  # noqa: E731
    ends, half = (-long / 2, long / 2), wide / 2
    for s in (-1, 1):
        n = unit(np.array([*(side * s * rise), half]))
        points = [corner(ends[0], s * half, 0), corner(ends[1], s * half, 0), corner(ends[1], 0, rise), corner(ends[0], 0, rise)]
        mesh.face(points if s < 0 else points[::-1], tuple(n), [(0, 0), (long, 0), (long, wide / 2), (0, wide / 2)][::1 if s < 0 else -1], (0.0, GLASS), TEAL)
        for a in np.linspace(*ends, 8):
            tube(mesh, corner(a, s * half, 0.02), corner(a, 0, rise + 0.02), 0.05, 0.05, 4, frame, caps=False)
        end = ends[(s + 1) // 2]
        triangle = [corner(end, -half, 0), corner(end, half, 0), corner(end, 0, rise)]
        mesh.face(triangle if s > 0 else triangle[::-1], (*(way * s), 0.0), [(0, 0), (wide, 0), (wide / 2, rise)][::1 if s > 0 else -1], (0.0, GLASS), TEAL)
    tube(mesh, corner(ends[0], 0, rise + 0.02), corner(ends[1], 0, rise + 0.02), 0.07, 0.07, 4, frame, caps=False)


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
# the finished bridges (tools/workshop/models/jet_bridge.py) have three tunnels each: how far the cab can stand from the round joint, and the
# length of one tunnel. The long ones belong to the satellite, whose aircraft stand far from their doors
SHORTEST, LONGEST, TUNNEL = 12.3, 20.4, 7.6
LONG_SHORTEST, LONG_LONGEST, LONG_TUNNEL = 17.7, 36.6, 13.0
DRAWN = 0.70  # a long bridge waits drawn in to this share of its way to the aircraft
DECK = 4.4  # a concourse's upper floor above its lower one
# the body narrows towards the nose, so a docked cab turns with the skin, or its hood would stand off on that side. Then where the middle of
# the hood stands in the cab: ahead of the point the cab turns on, and to its right (tools/workshop/models/jet_bridge.py)
TAPER, HOOD_AHEAD, HOOD_RIGHT = np.radians(6.5), 2.30, 0.18
SILL, AWAY_SILL = 2.65, 2.9  # the cab's floor above the apron: at a 737's door, and parked back
WALK_SLOPE = 0.07  # the fixed walkway takes some of the way down, so that the tunnels stay flatter


def round_joints(shape, at, left, normal):
    """Where the round joint of a gate's bridge may stand, and where its walkway leaves the wall. The best places come first."""
    if built_of_bays(shape):
        # in front of the closed blocks that the real bridges start from
        blocks = [(a, b) for a, b in pier.fronts(shape, pier.inside(shape)) if np.linalg.norm((a + b) / 2 - at) < 40.0]
        for a, b in sorted(blocks, key=lambda f: np.linalg.norm((f[0] + f[1]) / 2 - at)):
            way, length = unit(b - a), float(np.linalg.norm(b - a))
            out_way, room = np.array([way[1], -way[0]]), min(2.4, length / 2)
            spots = sorted((a + way * room, b - way * room, (a + b) / 2), key=lambda p: np.linalg.norm(p - at))
            for out in (4.6, 6.0, 3.6, 7.5):
                for spot in spots:
                    yield spot + out_way * out, spot
    for hand in (1.0, -1.0):
        for out in (4.0, 6.5, 2.8, 9.0, 11.5):
            for reach in (18.0, 16.0, 20.0, 14.0, 12.0, 22.0, 10.0, 8.0, 6.0, 24.0, 28.0):
                hub = at + left * reach * hand + normal * out
                yield hub, np.array(shape.exterior.interpolate(shape.exterior.project(Point(hub))).coords[0])


# how far a bridge swings away from its aircraft before that leaves, radians, the best first. The red stripes that build_surfaces.py paints
# for its driven wheels reach as far as the first one
SWINGS = (0.42, 0.36, 0.50, 0.30, 0.60, 0.72)
ROLLS_IN = np.arange(0.0, 30.0, 1.5)  # metres before its stand where an aircraft already rolls straight ahead
LONG_SWINGS = (0.20, 0.26, 0.14, 0.32, 0.08, 0.40)  # a long one draws in as well, so it needs less
# how far the bridge of a gate without flights turns away from the straight line out of the wall, degrees, the best first
DRAWN_IN = (18, 0, 36, -18, 55, -40, 75, -60, 90, -80, -95)


def service_ground(at, fwd):
    """Where the vehicles of a gate with flights stand and drive, on the right of the aircraft (tools/vehicles/flight_gates.py)."""
    right, nose = np.array([fwd[1], -fwd[0]]), at - fwd * NOSE_GAP
    corners = lambda *spots: Polygon([nose - fwd * back + right * side for back, side in spots])  # noqa: E731
    return unary_union([corners((-9.2, 3.0), (-9.2, 18.0), (18.5, 18.0), (18.5, 3.0)), corners((2.0, 17.5), (2.0, 21.4), (28.0, 21.4), (28.0, 17.5))])


def tug_ground(at, fwd):
    """Where the tug that pushes an aircraft back waits and hooks on, between the wall and the nose."""
    nose = at - fwd * NOSE_GAP
    return LineString([nose - fwd * -9.0, nose - fwd * -0.2]).buffer(1.6, cap_style="flat")


def jet_bridges(concourses, ground_y_of, buildings):
    """At a gate with flights a bridge that can reach the aircraft's door and stand aside, at one with a parked aircraft a docked one, and a
    drawn-back one at the others."""
    rows = lambda name: [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/{name}")  # noqa: E731
                         if not line.startswith("#") and line.strip()][1:]
    known = {r[0]: [np.array([float(v) for v in r[a:a + 2]]) for a in (1, 4, 6)] + [np.radians(float(r[3]))] for r in rows("airport/measured_stands.tsv")}
    fixed = {r[0] for r in rows("airport/parked.tsv")}
    flying = {gate for r in rows("ops/airlines.tsv") for gate in r[-1].split()}
    stands = []
    for r in rows("airport/gates.tsv"):
        if r[0] in known:
            nose, _, _, turn = known[r[0]]
            normal = -np.array([np.sin(turn), np.cos(turn)])
            stands.append((r[0], nose - normal * NOSE_GAP, normal))
            continue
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
    # the ground that each aircraft needs: where it stands, and where it rolls in and is pushed back
    planes = {name: aircraft_plan(at, -normal) if name in fixed else
              unary_union([aircraft_plan(at + normal * back, -normal) for back in ROLLS_IN]) for name, at, normal in stands if name in fixed | flying}
    walls = buildings.buffer(0.3)
    taken, built, missed, table = [], 0, [], []
    sweeps = Sweeps(REPO)
    service = [service_ground(at, -normal) for name, at, normal in stands if name in flying]
    for name, at, normal in sorted(stands, key=lambda s: s[0] not in planes):
        shape = min(concourses, key=lambda c: c.exterior.distance(Point(at)))
        floor, fwd = ground_y_of(shape), -normal
        left = np.array([-fwd[1], fwd[0]])
        docked, far_away = name in planes, name in known
        shortest, longest = (LONG_SHORTEST, LONG_LONGEST) if far_away else (SHORTEST, LONGEST)
        door = at - fwd * (NOSE_GAP + 5.0) + left * 1.9
        # the hood stays at the door while the cab behind it swings towards the nose
        look = -left * np.cos(TAPER) - fwd * np.sin(TAPER)
        hood = door + left * 3.3 - left * HOOD_AHEAD - fwd * HOOD_RIGHT

        def places(hub, turn, share=1.0):
            """The middle of the cab at the aircraft or None, and where it waits, or where it is at this share of the way there."""
            hand = 1.0 if (hub - at) @ left > 0 else -1.0
            if not docked and not far_away:
                # drawn in, and swung a little towards the stand
                a = np.radians(turn)
                return None, hub + (normal * np.cos(a) - left * hand * np.sin(a)) * SHORTEST
            end = hood - look * HOOD_AHEAD - np.array([look[1], -look[0]]) * HOOD_RIGHT
            way, side = (end - hub) @ normal, (end - hub) @ left
            c, s = np.cos(turn * share), np.sin(turn * share)
            length = float(np.linalg.norm(end - hub))
            drawn = 1.0 - share * (1.0 - max(DRAWN, (LONG_SHORTEST + 0.3) / length)) if far_away else 1.0
            return end if docked else None, hub + (normal * (way * c - side * s) + left * (way * s + side * c)) * drawn

        def ground_under(hub, end):
            run = LineString([hub + unit(end - hub) * 2.6, end]).buffer(1.9, cap_style="flat")
            return run, unary_union([run, Point(hub).buffer(2.4), Point(end).buffer(2.0)])

        choice = None
        turns = LONG_SWINGS if far_away else DRAWN_IN if not docked else (0,) if name in fixed else SWINGS
        spots = [(known[name][2], known[name][1])] if far_away else list(round_joints(shape, at, left, normal))
        # a bridge that nobody uses leaves the vehicles beside it their room, and one at a flight's gate the tug, where that is possible
        for (hub, anchor), turn, polite in [(place, d, p) for p in ((True, False) if name not in fixed else (False,)) for place in spots
                                            for d in turns]:
            if docked and (hub - at) @ left <= 0:
                continue
            end, rest = places(hub, turn)
            far = float(np.linalg.norm((rest if end is None else end) - hub))
            if not shortest - 0.01 <= far <= longest or np.linalg.norm(anchor - hub) > 22.0 or shape.contains(Point(hub)):
                continue
            # everything that it covers on the way from one place to the other
            steps = [rest] if end is None else [places(hub, turn, share)[1] for share in np.linspace(0.0, 1.0, 5)]
            path = unary_union([ground_under(hub, step)[1] for step in steps])
            if path.intersects(walls) or any(path.intersects(o) for o in taken) or any(path.intersects(o) for n, o in planes.items() if n != name):
                continue
            if polite and (path.intersects(tug_ground(at, fwd)) if docked else any(path.intersects(ground) for ground in service)):
                continue
            if docked and ground_under(hub, end)[0].intersects(aircraft_plan(at, fwd)):
                continue
            # no other aircraft may pass there on its way, and its own one only while the bridge waits
            if sweeps.hits(path, name) or sweeps.hits(ground_under(hub, rest)[1]):
                continue
            if name in flying and ground_under(hub, rest)[1].intersects(planes[name]):
                continue
            choice = (hub, end if docked else rest, rest, anchor, path)
            break
        if choice is None:
            missed.append(name)
            continue
        hub, end, rest, anchor, path = choice
        taken.append(path)
        low, facing = float(ground(hub)[0]), look if docked else unit(end - hub)
        deck = floor + (rise_of(Point(at)) + pier.UPPER_FLOOR if built_of_bays(shape) else DECK)
        spots = []
        for spot, way, sill in ((end, facing, SILL if docked else AWAY_SILL), (rest, unit(rest - hub) if name in flying else facing, AWAY_SILL)):
            if name in fixed:
                sill = SILL
            apron = float(ground(spot)[0])
            spots += [*spot, apron + sill, apron, np.degrees(np.arctan2(*way)) % 360]
        table.append([name, *anchor, deck, *hub, deck - WALK_SLOPE * max(float(np.linalg.norm(anchor - hub)) - 1.9, 0.0), low, *spots[:5], int(docked), *spots[5:],
                      LONG_TUNNEL if far_away else TUNNEL])
        built += 1
    if missed:
        say("no room for a bridge at gates", " ".join(missed))
    with open(f"{REPO}/assets/buildings/bridges.tsv", "w") as file:
        file.write("# The jet bridges: where each leaves the wall, its round joint, the middle its cab turns on and the way the cab looks. The cab's first "
                   "place is at\n# the aircraft where docked is 1, the last one is where it waits. `tunnel` is the length of one of its three tunnels. "
                   "Made by build_buildings.py; do not edit.\n")
        file.write("gate\twall_east [m]\twall_north [m]\twall_floor [m]\thub_east [m]\thub_north [m]\thub_floor [m]\thub_ground [m]\t"
                   "cab_east [m]\tcab_north [m]\tcab_floor [m]\tcab_ground [m]\tcab_heading [deg]\tdocked\t"
                   "rest_east [m]\trest_north [m]\trest_floor [m]\trest_ground [m]\trest_heading [deg]\ttunnel [m]\n")
        for r in sorted(table):
            file.write("\t".join([r[0]] + [str(x) if isinstance(x, int) else f"{x:.3f}" for x in r[1:]]) + "\n")
    with open(f"{REPO}/assets/buildings/stands.tsv", "w") as file:
        file.write("# Where aircraft park nose-in: a point on the wall and the direction the nose points. Made by build_buildings.py; do not edit.\n")
        file.write("gate\teast [m]\tnorth [m]\theading [deg]\n")
        for name, at, normal in stands:
            file.write(f"{name}\t{at[0]:.2f}\t{at[1]:.2f}\t{np.degrees(np.arctan2(-normal[0], -normal[1])) % 360:.1f}\n")
    return built, len(stands)


def write_walls():
    with open(f"{REPO}/assets/buildings/walls.tsv", "w") as file:
        file.write("# Finished pieces that make up the walls of concourses A, B and C. A piece is drawn `stretch` times as long as it was made. "
                   "Made by build_buildings.py; do not edit.\n")
        file.write("piece\teast [m]\tnorth [m]\theight [m]\theading [deg]\tstretch [-]\tred [-]\tgreen [-]\tblue [-]\tage [-]\n")
        for r in WALL_ROWS:
            file.write("\t".join([r[0], *(f"{x:.3f}" for x in r[1:4]), f"{r[4]:.2f}", *(f"{x:.3f}" for x in r[5:])]) + "\n")
    return len(WALL_ROWS)


def light_masts(terminal_shapes):
    """High masts along the edge of the terminal apron, clear of taxiways, runways and buildings, and of the wings of all aircraft."""
    outlines = json.load(open(f"{REPO}/data/airport/aprons.json"))["items"]
    aprons = [Polygon(np.array(i["points"]).reshape(-1, 2)).buffer(0) for i in outlines]
    ways = unary_union([LineString(np.array(i["points"]).reshape(-1, 2))
                        for i in json.load(open(f"{REPO}/data/airport/taxiways.json"))["items"]])
    buildings = unary_union(terminal_shapes)
    area = box(TERMINAL_AREA[0] - 150, TERMINAL_AREA[1] - 150, TERMINAL_AREA[2] + 100, TERMINAL_AREA[3] + 100)
    placed, sweeps = [], Sweeps(REPO)
    for apron in aprons:
        if not apron.intersects(area) or apron.area < 50000:
            continue
        line = apron.exterior
        for d in np.arange(0, line.length, 80.0):
            for aside in (0.0, 8.0, -8.0, 16.0, -16.0, 24.0, -24.0):
                p = np.array(line.interpolate((d + aside) % line.length).coords[0])
                point = Point(p)
                if not area.contains(point) or ways.distance(point) < 24 or buildings.distance(point) < 8 or sweeps.hits(point.buffer(2.0)):
                    continue
                if any(np.linalg.norm(p - q) < 55 for q in placed):
                    continue
                placed.append(p)
                mast(node("masts"), p, unit(np.array(apron.representative_point().coords[0]) - p))
                break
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
    tall_kind = kind in ("office", "hotel")
    big = on_airport and shape.area > 1500 and bid not in (*TANKS, *DOMES, *CONCOURSE_IDS)

    if bid == "b3104":
        floor = float(ground(np.array([[700, 860], [640, 900], [760, 1000], [700, 500], [900, 620]])).mean())
        for part in pier.pieces(shape):
            if pier.is_newest(part):  # tools/terminal draws it, except for the ramp level
                whole, _ = concourse_d.shape_of()
                rows, _ = pier.ramp_level(whole, pier.inside(whole), concourse_d.towards_ramp, lambda p: float(ground(p)[0]), np.random.default_rng(4))
                WALL_ROWS.extend(rows)
                continue
            simple = built_of_bays(part)
            (bays if simple else concourse)(here, part, number, floor, foot, photo.colour(part), share, rng)
            if part.area < 1500:
                continue
            above = floor + (rise_of(part) + pier.ROOF if simple else 10.6)
            # tools/terminal draws what rises above the gates T1 to T6
            for piece, y in [] if part.within(pier.WEST_GATES.buffer(0.5)) else roof_levels(part, floor) or []:
                # taller readings here are cranes
                if 12.1 < y - floor < 19.0 and piece.area > 150:
                    raised(here, piece, floor, above, y, number, photo.colour(piece), share)
    elif bid in CONCOURSE_IDS:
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
    elif kind == "parking":
        paint = (0.73, 0.70, 0.64)
        levels = roof_levels(shape, floor) if big else None
        garage(here, shape, floor, foot, number, paint, levels or [(shape, top)])
    elif big and not (works and fill > 0.72 and short > 12) and roof_levels(shape, floor):
        # everything beside the terminal is modern panel and ribbon glass, never brick
        office = tall_kind or height > 20 or (terminal and not works)
        style, paint = (OFFICE, (0.80, 0.77, 0.69)) if office else (METAL_WALL, pick(SHEETS)) if works else (BRICK, pick(BRICKS))
        levels = roof_levels(shape, floor)
        for part, y in levels:
            flat_building(here, part, floor, foot, y, number, style, paint, roof, share, rng, "shed" if office else "works")
    elif tall_kind or (height > 20 and not works):
        flat_building(here, shape, floor, foot, top, number, OFFICE, pick([(0.78, 0.74, 0.66), (0.70, 0.72, 0.74), (0.83, 0.82, 0.80)]),
                      roof, share, rng, "office")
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


def chart_items(items):
    """The chart's buildings that the map lacks, and the map without the pieces they replace."""
    chart = [Polygon(np.array(p["points"]).reshape(-1, 2), [np.array(h).reshape(-1, 2) for h in p["holes"]]).buffer(0)
             for p in json.load(open(f"{REPO}/tools/ground/chart.json"))["black"]]
    black, black_all = polygons(unary_union(chart)), [p for g in chart for p in polygons(g)]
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
            shape = max(polygons(unary_union([shape.buffer(0), pier.WEST_HALL])), key=lambda p: p.area)
        # the tower's own round footprint gives way to the modelled tower
        if shape.area < 400 and shape.distance(Point(TOWER_AT)) < 4.0:
            continue
        if shape.distance(Point(0, 0)) > RADIUS or item["id"] in TUNNEL_BLOCKS + INSIDE_CONCOURSE_D:
            continue
        shape = shape.buffer(0).simplify(0.15)
        for part in polygons(shape):
            if part.area < 6:
                continue
            if item["id"] not in TERMINAL:
                building(item, number, part, photo)
                built += 1
            if part.intersects(box(*TERMINAL_AREA)):
                terminal_shapes.append(part)
            if item["id"] == "b3104":
                for piece in pier.pieces(part):
                    concourses.append(piece)
                    concourse_ids.append("b3104")
                    floors[piece.wkb] = pier.D_FLOOR if pier.is_newest(piece) else float(ground(np.array([[700, 860], [640, 900], [760, 1000], [700, 500], [900, 620]])).mean())
            elif item["id"] in CONCOURSE_IDS:
                concourses.append(part)
                concourse_ids.append(item["id"])
                floors[part.wkb] = pier.D_FLOOR if item["id"] == "b3367" else float(np.median(ground(np.array(part.exterior.coords))))
    say("buildings", built)
    control_tower(node("control_tower"))
    say("jet bridges", "%d of %d gates" % jet_bridges(concourses, lambda shape: floors[shape.wkb], unary_union(terminal_shapes)))
    say("pieces of concourse walls", write_walls())
    say("light masts", light_masts(terminal_shapes))
    triangles = write_glb(f"{REPO}/assets/buildings/buildings.glb")
    say("triangles", triangles, "nodes", len(NODES))


if __name__ == "__main__":
    main()
