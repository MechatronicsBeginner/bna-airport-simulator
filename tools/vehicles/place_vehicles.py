"""Stands the vehicles in the car parks, in yards and on the ramp, and lays the lanes that traffic drives along.

Run after build_vehicles.py, clean_land.py, build_roads.py and plan_traffic.py: python -I place_vehicles.py GROUND_FOLDER REPOSITORY SCAN_FOLDER [ramp]
With ramp at the end only the ramp is arranged anew, which takes seconds instead of a minute and a half.
SCAN_FOLDER holds hag.npy, the heights above the ground from the 2022 laser scan, and veg.npy (scan.py). The car parks come from the map.
Beyond the scan clean_land.py has marked the cars of the aerial photo in cars_*.png.
Writes:
  assets/vehicles/places.tsv   one standing vehicle a line, outside the ramp
  assets/vehicles/doors.tsv    the doors of parked aircraft that stand open for them
  assets/vehicles/hoses.tsv    the way of every hose: air from the unit under the jet bridge to the belly, fuel from the truck to the wing
  assets/vehicles/ramp.tsv     one vehicle or piece of equipment a line on the ramp, with its age. data/airport/turnaround.tsv says what
                               stands around an aircraft; finished models from tools/workshop go by their own names
  assets/vehicles/service.json what comes and goes with every flight at its gate, and on which way (flight_gates.py). Nothing stands or
                               drives where aircraft pass: tools/ops/save_sweeps.gd has written down where that is
  assets/roads/stalls.tsv      the painted lines between the stalls of the car parks
  assets/roads/lamps.tsv       the light masts that the scan shows in the car parks
  assets/vehicles/lanes.tsv    the lanes of I-40, Murfreesboro Pike and Donelson Pike as points
"""
import functools
import json
import math
import multiprocessing
import struct
import sys

import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import fft
from scipy import ndimage as nd
from scipy.interpolate import CubicSpline, PchipInterpolator
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

HERE = __file__.rsplit("/", 2)[0]
GROUND, REPO, SCAN = sys.argv[1], sys.argv[2], sys.argv[3] + "/hag.npy"
RAMP_ONLY = sys.argv[4:] == ["ramp"]
sys.path.insert(0, HERE + "/hangar")
sys.path.insert(0, HERE + "/map")
sys.path.insert(0, HERE + "/ground")
sys.path.insert(0, HERE + "/terminal")
sys.path.insert(0, HERE + "/vehicles")
sys.path.insert(0, HERE + "/ops")
sys.argv = [sys.argv[0], GROUND, REPO]
import build_roads  # noqa: E402  (reads its folders from the arguments)
import curbs  # noqa: E402
import flight_gates  # noqa: E402
import plaza  # noqa: E402
import ways  # noqa: E402
from sweeps import OUTLINE, Sweeps  # noqa: E402

Image.MAX_IMAGE_PIXELS = None

# the scan: columns from east -2000, rows from north 2400 southwards
SCAN_WEST, SCAN_NORTH, CELL = -2000.0, 2400.0, 0.5
TERMINAL = (350.0, 0.0, 1250.0, 1350.0)
# the garages' top decks without a roof: outline, height, and how much of them stays empty
DECKS = ((plaza.OPEN_DECK, plaza.NORTH_DECK, 0.0), (plaza.SOUTH, plaza.SOUTH_DECK, 0.35))
# The game draws a parked 737 with its nose 10.3 m from the wall point, the picture scene with 9.2 m. Between the two, both look right.
NOSE_FROM_WALL = 9.7
NOSE_WHEEL, MAIN_WHEELS, TRACK = 4.33, 20.12, 2.86

WHITE, BLACK, GREY, SILVER, RED, BLUE, BROWN, YELLOW, COMPANY, LIME, GREEN = range(11)
WINTER = {WHITE: 0.26, BLACK: 0.20, GREY: 0.20, SILVER: 0.17, RED: 0.08, BLUE: 0.06, BROWN: 0.03}


def say(*words):
    print(*words, flush=True)


def height_map(name):
    about = json.load(open(f"{REPO}/assets/ground/height_{name}.json"))
    return about, np.fromfile(f"{REPO}/assets/ground/height_{name}.r16", "<u2").reshape(about["count"], -1) * about["scale"] + about["offset"]


MAPS = [height_map(name) for name in ("near", "mid")]


def ground(points):
    points = np.atleast_2d(points)
    out = np.full(len(points), np.nan)
    for about, heights in MAPS:
        row, column = (about["north"] - points[:, 1]) / about["step"], (points[:, 0] - about["west"]) / about["step"]
        inside = np.isnan(out) & (np.minimum(row, column) >= 0) & (np.maximum(row, column) <= about["count"] - 1)
        out[inside] = nd.map_coordinates(heights, [row[inside], column[inside]], order=1)
    return out


def read_glb(path):
    data = open(path, "rb").read()
    size = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20:20 + size]), data[28 + size:]


def values(doc, blob, accessor):
    a = doc["accessors"][accessor]
    view = doc["bufferViews"][a["bufferView"]]
    width = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[a["type"]]
    kind = {5126: "<f4", 5125: "<u4", 5123: "<u2"}[a["componentType"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    return np.frombuffer(blob, kind, a["count"] * width, start).reshape(a["count"], -1)


def table(path):
    """The rows of a table as lists of cells, without comments and header."""
    return [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{path}") if line.strip() and not line.startswith("#")][1:]


def sizes():
    """Length, width and height of every vehicle, and how far it reaches to the front."""
    doc, _ = read_glb(f"{REPO}/assets/vehicles/vehicles.glb")
    out, front = {}, {}
    for mesh in doc["meshes"]:
        a = doc["accessors"][mesh["primitives"][0]["attributes"]["POSITION"]]
        out[mesh["name"]] = (a["max"][2] - a["min"][2], a["max"][0] - a["min"][0], a["max"][1])
        front[mesh["name"]] = out[mesh["name"]][0] / 2
    for row in table("assets/kit/sizes.tsv"):
        ahead, back, left, right, up = map(float, row[1:])
        out[row[0]], front[row[0]] = (ahead + back, 2 * max(left, right), up), ahead
    return out, front


SIZES, FRONT = sizes()
places = []
# the gate of a parked aircraft and one of its doors that stands open
open_doors = []
# the gate of a parked aircraft, what runs through the hose and the points it lies on
hoses = []


def place(kind, east, north, heading, colour, height=None):
    if height is None:
        height = float(ground(np.array([[east, north]]))[0])
    places.append((kind, east, north, height, heading % 360, colour))


def footprint(kind, east, north, heading, margin=0.0):
    length, width, _ = SIZES[kind]
    front, back = FRONT[kind] + margin, length - FRONT[kind] + margin
    half = width / 2 + margin
    ahead = np.array([np.sin(np.radians(heading)), np.cos(np.radians(heading))])
    right = np.array([ahead[1], -ahead[0]])
    middle = np.array([east, north])
    return Polygon([middle + ahead * a + right * b for a, b in ((-back, -half), (front, -half), (front, half), (-back, half))])


# ---------------------------------------------------------------- car parks

def winter(rng):
    return int(rng.choice(list(WINTER), p=np.array(list(WINTER.values())) / sum(WINTER.values())))


def car_kind(height, rng):
    if height < 1.62:
        return "saloon" if rng.random() < 0.93 else "suv"
    if height < 1.95:
        return "suv" if rng.random() < 0.85 else "van"
    return "pickup" if rng.random() < 0.7 else "van"


def mixed_kind(rng):
    return str(rng.choice(["saloon", "suv", "pickup", "van"], p=[0.45, 0.35, 0.14, 0.06]))


def raster(shape, west, north, columns, rows, cell=CELL):
    canvas = Image.new("L", (columns, rows))
    pen = ImageDraw.Draw(canvas)
    parts = [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "Polygon" and not g.is_empty]
    for part in parts:
        pen.polygon([((e - west) / cell, (north - n) / cell) for e, n in part.exterior.coords], fill=1)
        for hole in part.interiors:
            pen.polygon([((e - west) / cell, (north - n) / cell) for e, n in hole.coords], fill=0)
    return np.asarray(canvas, bool).copy()


def filled(values_):
    """Cells without a return take the mean of their neighbours."""
    known = ~np.isnan(values_)
    total = nd.uniform_filter(np.where(known, values_, 0.0), 3, mode="constant")
    share = nd.uniform_filter(known.astype(float), 3, mode="constant")
    return np.where(known, values_, np.where(share > 0.05, total / np.maximum(share, 0.05), 0.0))


def rectangle(angle, length, width):
    """A template of a car whose long side runs at `angle` radians from north."""
    half = int(np.ceil(np.hypot(length, width) / 2 / CELL)) + 1
    y, x = np.mgrid[-half:half + 1, -half:half + 1] * CELL
    east, north = x, -y
    along = east * np.sin(angle) + north * np.cos(angle)
    across = east * np.cos(angle) - north * np.sin(angle)
    return along, across


STEP = 6
ANGLES = np.radians(np.arange(0, 180, STEP))
SHADOW = 3  # cells
STEEP = 0.10  # metres up per metre, more than any yard here


def car_axes(mask):
    """The directions of the cars that stand clear of their neighbours: east, north, angle from north."""
    labels, count = nd.label(mask)
    out = []
    for k, part in enumerate(nd.find_objects(labels), 1):
        y, x = np.nonzero(labels[part] == k)
        area = len(x) * CELL * CELL
        if not 5.0 < area < 13.0:
            continue
        points = np.c_[x, -y] * CELL
        spread, vectors = np.linalg.eigh(np.cov(points.T))
        if spread[1] < 2.0 * spread[0]:
            continue
        axis = vectors[:, 1]
        out.append((part[1].start + x.mean(), part[0].start + y.mean(), np.arctan2(axis[0], axis[1]) % np.pi))
    return np.array(out).reshape(-1, 3)


def local_axis(axes, column, row, everywhere):
    """The commonest direction of the clear cars within 30 m, or of the whole car park."""
    if len(axes):
        near = np.hypot(axes[:, 0] - column, axes[:, 1] - row) < 30 / CELL
        if near.sum() >= 4:
            turns = np.exp(2j * axes[near, 2])
            weight = np.exp(6 * np.abs(turns[:, None] - turns[None, :]).__neg__()).sum(1)
            return float(axes[near, 2][np.argmax(weight)])
    return everywhere


@functools.lru_cache(maxsize=4)
def templates(rows, columns):
    """The spectra of a car at every angle, less a third of the gaps beside it, and of its shadow, for pictures of one size."""
    half = rectangle(0.0, 6.0, 3.6)[0].shape[0] // 2
    size = fft.next_fast_len(rows + 2 * half, real=True), fft.next_fast_len(columns + 2 * half, real=True)
    cars, shadows = [], []
    for angle in ANGLES:
        along, across = rectangle(angle, 6.0, 3.6)
        inner = ((np.abs(along) <= 2.0) & (np.abs(across) <= 0.8)).astype(np.float32)
        sides = ((np.abs(along) <= 2.0) & (np.abs(np.abs(across) - 1.35) <= 0.25)).astype(np.float32)
        cars.append(fft.rfft2((inner / inner.sum() - 0.35 * sides / sides.sum())[::-1, ::-1], size))
        # the sun of the photo stands in the south
        body = (np.abs(along) <= 2.2) & (np.abs(across) <= 0.95)
        shadow = (np.roll(body, -SHADOW, 0) & ~body).astype(np.float32)
        shadows.append(fft.rfft2((shadow / shadow.sum())[::-1, ::-1], size))
    return size, half, cars, shadows


def car_scores(mask, dark=None):
    """For every angle how well a car fits around each cell. With `dark`, only where a shadow lies north of it."""
    size, half, cars, shadows = templates(*mask.shape)
    part = slice(half, half + mask.shape[0]), slice(half, half + mask.shape[1])
    match = lambda picture, spectra: np.array([fft.irfft2(picture * s, size)[part] for s in spectra], np.float32)  # noqa: E731
    scores = match(fft.rfft2(mask.astype(np.float32), size), cars)
    if dark is not None:
        scores = np.minimum(scores, match(fft.rfft2(dark.astype(np.float32), size), shadows) * 1.1)
    return scores


def find_cars(mask, heights, rng, dark=None):
    """Fits car-sized rectangles to what the scan shows. Yields column, row, angle and height above the ground."""
    axes = car_axes(mask)
    everywhere = None
    if len(axes):
        turns = np.exp(2j * axes[:, 2])
        everywhere = float(np.angle(turns.sum()) / 2 % np.pi)
    scores = car_scores(mask, dark)
    best = scores.max(0)
    peak = (best > 0.42) & (best >= nd.maximum_filter(best, 3) - 1e-6) & mask
    rows, columns = np.nonzero(peak)
    order = np.argsort(-best[rows, columns], kind="stable")
    taken = np.zeros(mask.shape, bool)
    for r, c in zip(rows[order], columns[order]):
        axis = local_axis(axes, c, r, everywhere)
        if axis is None:
            angle = float(ANGLES[np.argmax(scores[:, r, c])])
        else:
            near = [int(round(np.degrees(axis) / STEP) + k) % len(ANGLES) for k in (-1, 0, 1)]
            if max(scores[k, r, c] for k in near) < 0.42:
                continue
            angle = axis
        along, across = rectangle(angle, 6.0, 3.6)
        half = along.shape[0] // 2
        if r - half < 0 or c - half < 0 or r + half >= mask.shape[0] or c + half >= mask.shape[1]:
            continue
        body = (np.abs(along) <= 2.1) & (np.abs(across) <= 0.85)
        window = (slice(r - half, r + half + 1), slice(c - half, c + half + 1))
        if (taken[window] & body).sum() > 0.1 * body.sum():
            continue
        taken[window] |= (np.abs(along) <= 2.4) & (np.abs(across) <= 1.05)
        yield c, r, angle, float(np.percentile(heights[window][body & mask[window]], 92)) if (body & mask[window]).any() else 1.5


def scan_cars(shape, scan, deck=None, rng=None):
    """Cars of the laser scan inside a car park or on a garage's top deck. Returns how many, and where the scan reaches."""
    e0, n0, e1, n1 = shape.bounds
    c0, c1 = int(np.floor((e0 - SCAN_WEST) / CELL)) - 8, int(np.ceil((e1 - SCAN_WEST) / CELL)) + 8
    r0, r1 = int(np.floor((SCAN_NORTH - n1) / CELL)) - 8, int(np.ceil((SCAN_NORTH - n0) / CELL)) + 8
    rows, columns = r1 - r0, c1 - c0
    raw = np.full((rows, columns), np.nan, np.float32)
    a, b = max(r0, 0), min(r1, scan.shape[0])
    c, d = max(c0, 0), min(c1, scan.shape[1])
    if a < b and c < d:
        raw[a - r0:b - r0, c - c0:d - c0] = scan[a:b, c:d]
    reached = nd.uniform_filter((~np.isnan(raw)).astype(float), 41) > 0.3
    west, north = SCAN_WEST + c0 * CELL, SCAN_NORTH - r0 * CELL
    inside = raster(shape, west, north, columns, rows)
    heights = filled(raw)
    if deck is not None:
        heights = heights - nd.percentile_filter(heights, 25, size=25)
    tall = nd.binary_dilation(heights > 2.9, iterations=1)
    mask = (heights > 0.75) & (heights < 2.6) & ~tall & inside
    mask = nd.binary_opening(mask, np.ones((2, 2))) & mask
    count = 0
    for column, row, angle, high in find_cars(mask, heights, rng):
        east, north_ = west + (column + 0.5) * CELL, north - (row + 0.5) * CELL
        heading = np.degrees(angle) + (180 if rng.random() < 0.3 else 0) + rng.normal(0, 1.2)
        place(car_kind(high, rng), east, north_, heading, winter(rng), deck)
        count += 1
    return count, (reached, west, north)


def rule_cars(shape, rng, height=None, skip=None):
    """Rows along the longest side, 2.7 by 5.5 m stalls with 7 m lanes between pairs of rows, 65% full."""
    corners = np.array(shape.minimum_rotated_rectangle.exterior.coords)[:4]
    sides = [corners[(k + 1) % 4] - corners[k] for k in range(2)]
    along = max(sides, key=np.linalg.norm)
    along = along / np.linalg.norm(along)
    across = np.array([-along[1], along[0]])
    middle = np.array(shape.centroid.coords[0])
    reach = np.linalg.norm(sides[0]) + np.linalg.norm(sides[1])
    inner = shape.buffer(-0.8)
    shapely.prepare(inner)
    heading = np.degrees(np.arctan2(across[0], across[1]))
    count = 0
    for module in np.arange(-reach / 2, reach / 2, 18.0):
        for row, turn in ((0.0, 180.0), (5.6, 0.0)):
            for s in np.arange(-reach / 2, reach / 2, 2.7):
                if rng.random() > 0.65:
                    continue
                spot = middle + along * s + across * (module + row)
                if not inner.contains(footprint("saloon", *spot, heading)) or (skip is not None and skip(spot)):
                    continue
                place(mixed_kind(rng), *spot, heading + turn + rng.normal(0, 1.0), winter(rng), height)
                count += 1
    return count


def buildings():
    items = json.load(open(f"{REPO}/data/airport/buildings.json"))["items"]
    return {i["id"]: (Polygon(np.array(i["points"]).reshape(-1, 2)).buffer(0), float(i["height"])) for i in items}


def road_cover():
    """True where a road is drawn, one cell a metre."""
    return np.asarray(Image.open(f"{GROUND}/road_cover.png")) > 128


def on_lots(first, surfaces):
    """Sets the vehicles from number `first` on onto the drawn car parks."""
    heights = surfaces.heights(np.array([p[1:3] for p in places[first:]]).reshape(-1, 2), "road")
    for k, height in enumerate(heights, first):
        if not np.isnan(height):
            places[k] = (*places[k][:3], float(height), *places[k][4:])


STALL, STALL_LONG = 2.65, 5.2


def stall_lines(cars):
    """The painted lines of one car park: each row of parked cars gets one between any two stalls, the empty ones included.
    Returns the middle and the direction of every line."""
    out = []
    left = [(p[1], p[2], np.radians(p[4]) % np.pi) for p in cars]
    while len(left) >= 3:
        turns = np.array([q[2] for q in left])
        near = np.abs((turns[:, None] - turns[None, :] + np.pi / 2) % np.pi - np.pi / 2) < np.radians(6)
        pick = near[np.argmax(near.sum(1))]
        heading = float(np.angle(np.exp(2j * turns[pick]).sum()) / 2)
        spots = np.array([q[:2] for q, own in zip(left, pick) if own])
        left = [q for q, own in zip(left, pick) if not own]
        ahead = np.array([np.sin(heading), np.cos(heading)])
        right = np.array([ahead[1], -ahead[0]])
        along, across = spots @ ahead, spots @ right
        order = np.argsort(along)
        for row in np.split(order, np.nonzero(np.diff(along[order]) > 0.9)[0] + 1):
            row = row[np.argsort(across[row])]
            x, y = across[row], along[row]
            lines, run = [], []
            for k in range(len(row)):
                gap = x[k] - x[k - 1] if k else 1e9
                many = max(1, int(round(gap / STALL)))
                if many > 7 or abs(y[k] - y[k - 1]) > 1.2 or not 0.87 < gap / many / STALL < 1.16:
                    if len(run) > 2:
                        lines += run + [(x[k - 1] + STALL / 2, y[k - 1])]
                    run = [(x[k] - STALL / 2, y[k])]
                    continue
                run += [(x[k - 1] + gap * (m + 0.5) / many, y[k - 1] + (y[k] - y[k - 1]) * (m + 0.5) / many) for m in range(many)]
            if len(run) > 2:
                lines += run + [(x[-1] + STALL / 2, y[-1])]
            out += [(right * a + ahead * b, heading) for a, b in lines]
    return out


def lamp_masts(shape, scan):
    """Thin things in a car park that stand alone and carry a flat top: its lights, 8 to 24 m high. A tree's top is ragged."""
    e0, n0, e1, n1 = shape.bounds
    r0, r1 = int((SCAN_NORTH - n1) / CELL), int((SCAN_NORTH - n0) / CELL)
    c0, c1 = int((e0 - SCAN_WEST) / CELL), int((e1 - SCAN_WEST) / CELL)
    if r0 < 0 or c0 < 0 or r1 > scan.shape[0] or c1 > scan.shape[1]:
        return []
    heights = np.nan_to_num(np.asarray(scan[r0:r1, c0:c1]))
    labels, _ = nd.label(heights > 5.5, np.ones((3, 3)))
    # how many cells within 8 m hold something higher than a van
    company = nd.uniform_filter((heights > 3.0).astype(np.float32), 33, mode="constant") * 33 * 33
    out = []
    for k, part in enumerate(nd.find_objects(labels), 1):
        own = labels[part] == k
        levels = heights[part][own]
        high = float(levels.max())
        top = levels[levels > high - 3.0]
        if own.sum() <= 60 and max(own.shape) <= 11 and 8 < high < 24 and top.std() < 0.45 and company[part][own].max() < own.sum() + 24:
            rows, columns = np.nonzero(own)
            spot = np.array([e0 + (part[1].start + columns.mean() + 0.5) * CELL, n1 - (part[0].start + rows.mean() + 0.5) * CELL])
            if shape.buffer(4.0).contains(Point(spot)):
                out.append((spot, high))
    return out


def write_marks(lines, lamps, surfaces):
    """Stall lines and lamps with the height of the ground they are on."""
    middles, turns = np.array([m for m, _ in lines]), np.array([h for _, h in lines])
    half = np.c_[np.sin(turns), np.cos(turns)] * STALL_LONG / 2
    behind, before = surfaces.heights(middles - half, "road"), surfaces.heights(middles + half, "road")
    with open(f"{REPO}/assets/roads/stalls.tsv", "w") as file:
        file.write("# Painted lines between parking stalls, 5.2 m long. Made by tools/vehicles/place_vehicles.py; do not edit.\n")
        file.write("east [m]\tnorth [m]\theading [deg]\theight behind [m]\theight before [m]\n")
        count = 0
        for (e, n), turn, a, b in zip(middles, turns, behind, before):
            if not np.isnan(a + b):
                file.write(f"{e:.2f}\t{n:.2f}\t{np.degrees(turn) % 180:.1f}\t{a:.3f}\t{b:.3f}\n")
                count += 1
    spots = np.array([spot for spot, _ in lamps])
    with open(f"{REPO}/assets/roads/lamps.tsv", "w") as file:
        file.write("# Light masts of the car parks as the laser scan of 2022 shows them. Made by tools/vehicles/place_vehicles.py; do not edit.\n")
        file.write("east [m]\tnorth [m]\tfoot [m]\theight [m]\n")
        for (e, n), foot, high in zip(spots, ground(spots), [high for _, high in lamps]):
            file.write(f"{e:.1f}\t{n:.1f}\t{foot:.2f}\t{high:.1f}\n")
    say("stall lines", count, "light masts", len(lamps))


def car_parks(all_buildings, surfaces):
    scan = np.load(SCAN, mmap_mode="r")
    lots = build_roads.car_parks()
    lines, lamps = [], []
    houses = unary_union([shape for shape, _ in all_buildings.values()]).buffer(1.0)
    road = road_cover()

    def on_road(spot):
        column, row = int(spot[0] - build_roads.WEST), int(build_roads.NORTH - spot[1])
        return 0 <= row < road.shape[0] and 0 <= column < road.shape[1] and bool(road[row, column])

    shapely.prepare(houses)
    done = Polygon()
    scanned = ruled = 0
    for number, lot in enumerate(lots):
        rng = np.random.default_rng(1000 + number)
        area = lot.difference(done).difference(houses)
        done = done.union(lot)
        for part in getattr(area, "geoms", [area]):
            if part.geom_type != "Polygon" or part.area < 250:
                continue
            start = len(places)
            count, (reached, west, north) = scan_cars(part, scan, rng=rng)
            kept = [p for p in places[start:] if not on_road((p[1], p[2]))]
            del places[start:]
            places.extend(kept)
            scanned += len(kept)

            def seen(spot):
                column, row = int((spot[0] - west) / CELL), int((north - spot[1]) / CELL)
                return on_road(spot) or (0 <= row < reached.shape[0] and 0 <= column < reached.shape[1] and bool(reached[row, column]))

            if reached.mean() < 0.97:
                ruled += rule_cars(part, rng, skip=seen)
            on_lots(start, surfaces)
            lines += stall_lines(places[start:])
            lamps += lamp_masts(part, scan)
    write_marks(lines, lamps, surfaces)
    for number, (corners, deck, empty) in enumerate(DECKS):
        shape = plaza.outline(corners).buffer(-1.5)
        for tower in plaza.TOWERS:
            shape = shape.difference(tower.buffer(6.0))
        rng = np.random.default_rng(3000 + number)
        start = len(places)
        scan_cars(shape, scan, deck, rng)
        found = len(places) - start
        # a deck that the scan shows almost empty is filled by rule
        if found < shape.area / 120:
            del places[start:]
            ruled += rule_cars(shape.buffer(-0.5), rng, deck, skip=lambda _spot, rng=rng, empty=empty: rng.random() < empty)
        else:
            scanned += found
    say("cars from the scan", scanned, "by rule", ruled)


# ---------------------------------------------------------------- yards

def block_cars(job):
    """The cars whose middle lies in one block: column, row, angle, height."""
    mask, heights, dark, (top, left, margin, side), number = job
    out = []
    for column, row, angle, high in find_cars(mask, heights, np.random.default_rng(number), dark):
        if margin[0] <= row < margin[0] + side and margin[1] <= column < margin[1] + side:
            out.append((column - margin[1] + left, row - margin[0] + top, angle, high))
    return out


def slope(spot):
    """How steep the ground is where a car would stand. Rocks and banks pass for cars in the scan, but nobody parks there."""
    east, north = spot
    west_, east_, south_, north_ = ground([(east - 2.4, north), (east + 2.4, north), (east, north - 2.4), (east, north + 2.4)])
    return float(np.hypot(east_ - west_, north_ - south_) / 4.8)


def in_blocks(mask, heights, west, north, rng, dark=None, colour=None):
    """Finds the cars of a large map piece by piece."""
    side, margin = 480, 40
    jobs = []
    for top in range(0, mask.shape[0], side):
        for left in range(0, mask.shape[1], side):
            before = min(margin, top), min(margin, left)
            part = slice(top - before[0], top + side + margin), slice(left - before[1], left + side + margin)
            if mask[part].sum() > 16:
                jobs.append((mask[part], heights[part], None if dark is None else dark[part], (top, left, before, side), len(jobs)))
    count = 0
    with multiprocessing.get_context("fork").Pool(4) as pool:
        for column, row, angle, high in (car for found in pool.imap(block_cars, jobs, 4) for car in found):
            spot = west + (column + 0.5) * CELL, north - (row + 0.5) * CELL
            if slope(spot) > STEEP:
                continue
            kind = car_kind(high, rng) if colour is None else mixed_kind(rng)
            heading = np.degrees(angle) + (180 if rng.random() < 0.3 else 0) + rng.normal(0, 1.2)
            place(kind, *spot, heading, winter(rng) if colour is None else colour(*spot, rng))
            count += 1
    return count


def cells(picture, west, north, size, box_):
    """A square picture that shows `size` metres, as a map of CELL metres for the box west, south, east, north."""
    rows = ((north - box_[3]) + (np.arange(int((box_[3] - box_[1]) / CELL)) + 0.5) * CELL) / size * picture.shape[0]
    columns = ((box_[0] - west) + (np.arange(int((box_[2] - box_[0]) / CELL)) + 0.5) * CELL) / size * picture.shape[1]
    return picture[np.ix_(rows.astype(int), columns.astype(int))]


def paint_seen(name, west, north, size):
    """The colour of the car that the aerial photo shows at a spot."""
    photo = Image.open(f"{GROUND}/{name}.jpg").convert("RGB")
    scale = photo.width / size
    photo = np.asarray(photo)

    def colour(east, north_, rng):
        row, column = int((north - north_) * scale), int((east - west) * scale)
        red, green, blue = photo[row - 1:row + 2, column - 1:column + 2].reshape(-1, 3).mean(0)
        if red > green + 22:
            return RED
        if blue > red + 22:
            return BLUE
        return int(rng.choice([WHITE, WHITE, SILVER] if green > 185 else [SILVER, GREY, BROWN]))
    return colour


def yard_cars(all_buildings):
    """The cars in yards that the map does not call car parks: from the laser scan, and beyond it from the aerial photos."""
    lots = unary_union(build_roads.car_parks()).buffer(1.5)
    houses = unary_union([shape for shape, _ in all_buildings.values()]).buffer(0.8)
    near = (build_roads.WEST, build_roads.NORTH - build_roads.SIZE, build_roads.WEST + build_roads.SIZE, build_roads.NORTH)
    rng = np.random.default_rng(77)

    heights = np.load(SCAN, mmap_mode="r")
    scanned = (SCAN_WEST, SCAN_NORTH - heights.shape[0] * CELL, SCAN_WEST + heights.shape[1] * CELL, SCAN_NORTH)
    heights = np.nan_to_num(heights, nan=0.0)
    with Image.open(f"{GROUND}/ground.png") as sheet:
        yards = np.asarray(sheet.getchannel("A")) > 190
    mask = (heights > 0.75) & (heights < 2.6) & ~nd.binary_dilation(heights > 2.9) & cells(yards, near[0], near[3], build_roads.SIZE, scanned)
    mask &= ~cells(road_cover(), near[0], near[3], build_roads.SIZE, scanned) & (np.load(SCAN.replace("hag", "veg"), mmap_mode="r")[:] == 0)
    mask &= ~raster(unary_union([lots, houses]), scanned[0], scanned[3], mask.shape[1], mask.shape[0])
    mask = nd.binary_opening(mask, np.ones((2, 2))) & mask
    from_scan = in_blocks(mask, heights, scanned[0], scanned[3], rng)
    del heights, yards

    from_photo = 0
    done = [scanned]
    for name, west, north in (("near", near[0], near[3]), ("north", -1800.0, 8680.0), ("south", -3600.0, -3200.0)):
        try:
            seen = np.asarray(Image.open(f"{GROUND}/cars_{name}.png"))
        except FileNotFoundError:
            continue
        size = build_roads.SIZE
        whole = (west, north - size, west + size, north)
        seen = cells(seen, west, north, size, whole)
        mask, dark = seen > 200, (seen > 100) & (seen < 200)
        mask &= ~raster(unary_union([lots] + [box(*b) for b in done]), west, north, mask.shape[1], mask.shape[0])
        mask = nd.binary_opening(mask, np.ones((2, 2))) & mask
        from_photo += in_blocks(mask, np.zeros(mask.shape, np.float32), west, north, rng, dark, paint_seen(name, west, north, size))
        done.append(whole)
    say("cars in yards from the scan", from_scan, "from the photo", from_photo)


# ---------------------------------------------------------------- ramp

class Obstacles:
    """The lowest thing the buildings hold above each quarter metre of the ramp."""
    STEP = 0.25

    def __init__(self, all_buildings):
        self.west, self.south, east, north = TERMINAL
        self.north = north
        columns, rows = int((east - self.west) / self.STEP), int((north - self.south) / self.STEP)
        doc, blob = read_glb(f"{REPO}/assets/buildings/buildings.glb")
        pieces = []
        for node in doc["nodes"]:
            if node["name"] not in ("gates", "masts"):
                continue
            move = np.array(node.get("translation", (0, 0, 0)))
            for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                p = values(doc, blob, primitive["attributes"]["POSITION"]) + move
                f = values(doc, blob, primitive["indices"]).reshape(-1, 3)
                flat = np.c_[p[:, 0], -p[:, 2]]
                low = p[:, 1] - ground(flat)
                inside = (flat[:, 0] > self.west) & (flat[:, 0] < east) & (flat[:, 1] > self.south) & (flat[:, 1] < north)
                for tri in f[inside[f].all(1)]:
                    pieces.append((float(low[tri].min()), flat[tri]))
        pieces += self.bridges()
        canvas = Image.new("F", (columns, rows), 100.0)
        pen = ImageDraw.Draw(canvas)
        # from high to low, so that the lowest thing over a cell stays
        for low, tri in sorted(pieces, key=lambda piece: -piece[0]):
            points = [((e - self.west) / self.STEP, (north - n) / self.STEP) for e, n in tri]
            pen.polygon(points, fill=low, outline=low)
        self.low = np.asarray(canvas, np.float32).copy()
        walls = unary_union([shape for shape, _ in all_buildings.values() if shape.intersects(box(*TERMINAL))]).buffer(0.6)
        self.low[raster(walls, self.west, north, columns, rows, self.STEP)] = 0.0

    @staticmethod
    def bridges():
        """What the jet bridges leave free below them. The sizes are those of world/buildings/jet_bridge_view.gd."""
        out = []

        def between(a, b, share):
            """A place on the way of the cab from a to b, seen from the round joint: it swings and stretches."""
            turn = np.angle(complex(*b) / complex(*a)) * share
            far = np.linalg.norm(a) + (np.linalg.norm(b) - np.linalg.norm(a)) * share
            spot = complex(*a) / abs(complex(*a)) * np.exp(1j * turn) * far
            return np.array([spot.real, spot.imag])

        # every bridge at the door, where it waits, and on its way between the two
        rows = [(row, share) for row in table("assets/buildings/bridges.tsv") for share in ((0.0,) if row[8:12] == row[14:18] else np.linspace(0, 1, 6))]
        for row, share in rows:
            wall, hub, cab, rest = (np.array([float(row[i]), float(row[i + 1])]) for i in (1, 4, 8, 14))
            cab = hub + between(cab - hub, rest - hub, share)
            hub_free = float(row[6]) - float(row[7])
            cab_free = (float(row[10]) - float(row[11])) * (1 - share) + (float(row[16]) - float(row[17])) * share
            way = (cab - hub) / np.linalg.norm(cab - hub)
            side, far = np.array([way[1], -way[0]]), float(np.linalg.norm(cab - hub))

            def across(a, b, left, right, free):
                """From a to b metres along the tunnel, counted from the round joint."""
                out.append((free, np.array([hub + way * s + side * x for s, x in ((a, -left), (b, -left), (b, right), (a, right))])))

            across(0.0, far * 0.35, 1.5, 1.5, hub_free - 1.0)
            across(far * 0.35, far, 1.7, 1.7, cab_free - 1.6)
            across(far - 4.4, far - 2.2, 1.9, 1.9, 0.0)  # the driven wheels
            across(far - 10.0, far - 4.1, 0.0, 2.6, 0.0)  # the stairs
            across(-1.6, 1.6, 1.6, 1.6, 0.0)  # the column and its posts
            corner = [cab + np.array([np.cos(a), np.sin(a)]) * 3.0 for a in np.linspace(0, 2 * np.pi, 12, endpoint=False)]
            out.append((cab_free - 0.6, np.array(corner)))
            out.append((hub_free - 0.4, np.array(LineString([wall, hub]).buffer(1.4, cap_style="flat").exterior.coords)))
        return out

    def free(self, shape, height):
        e0, n0, e1, n1 = shape.bounds
        ee, nn = np.meshgrid(np.arange(e0, e1, self.STEP), np.arange(n0, n1, self.STEP))
        inside = shapely.contains_xy(shape, ee, nn)
        column = ((ee[inside] - self.west) / self.STEP).astype(int)
        row = ((self.north - nn[inside]) / self.STEP).astype(int)
        if len(column) == 0:
            return True
        if column.min() < 0 or row.min() < 0 or column.max() >= self.low.shape[1] or row.max() >= self.low.shape[0]:
            return False
        return bool(self.low[row, column].min() > height + 0.3)


class Stand:
    """Places relative to a parked 737: `back` metres behind its nose, `side` metres to its right."""

    def __init__(self, gate, wall, heading):
        self.gate, self.heading = gate, heading
        turn = np.radians(heading)
        self.ahead = np.array([np.sin(turn), np.cos(turn)])
        self.right = np.array([self.ahead[1], -self.ahead[0]])
        self.wall = np.array(wall)
        self.nose = self.wall - self.ahead * NOSE_FROM_WALL

    def at(self, back, side):
        return self.nose - self.ahead * back + self.right * side

    def aircraft(self):
        """The outline of the parked aircraft with the height that is free under each part."""
        return [(Polygon([self.at(b, s) for b, s in points]), clear) for points, clear in OUTLINE]


# The air unit hangs under the outer of a bridge's three tunnels: that tunnel's length, the lengths of the round joint and the cab before
# and behind the tunnels (world/buildings/jet_bridge_view.gd), and the outlet from the tunnel's inner end: ahead, aside, up.
TUNNEL, ROTUNDA, CAB = 7.6, 1.9, 1.6
OUTLET = (3.75, 0.72, -1.70)
# the coupling for conditioned air under a 737's belly: metres behind the nose and above the ground, from Boeing's planning manual
AIR_PORT = (15.1, 1.20)
HOSE_RADIUS, HOSE_PIECE = 0.165, 0.11
# the drawn pavement is up to this much higher than the height map between its corners
CLEAR = 0.02
# the pressure connection for fuel: behind the nose, to its right, and the wing's underside above the ground there; the nozzle's length
FUEL_PORT, NOZZLE = (19.2, 7.70, 2.635), 0.36
FUEL_RADIUS, FUEL_STEP = 0.038, 0.06
BRIDGE = ("wall_east", "wall_north", "wall_floor", "hub_east", "hub_north", "hub_floor", "hub_ground", "cab_east", "cab_north", "cab_floor", "cab_ground",
          "cab_heading", "docked")


def air_hose(stand, bridge, rng):
    """From the unit straight down, over the ground in lazy bends and up to the belly. Points every HOSE_PIECE metres."""
    hub, hub_floor = np.array([bridge["hub_east"], bridge["hub_north"]]), bridge["hub_floor"]
    cab, cab_floor = np.array([bridge["cab_east"], bridge["cab_north"]]), bridge["cab_floor"]
    flat = (cab - hub) / np.linalg.norm(cab - hub)
    start, stop = np.append(hub + flat * ROTUNDA, hub_floor), np.append(cab - flat * CAB, cab_floor)
    way = (stop - start) / np.linalg.norm(stop - start)
    side = np.array([flat[1], -flat[0]])
    # out on the side that looks towards the tail
    if side @ stand.ahead > 0:
        side = -side
    outlet = stop - way * (TUNNEL - OUTLET[0]) + np.append(side * OUTLET[1], OUTLET[2])

    def lying(spot):
        return np.append(spot, float(ground(spot[None])[0]) + HOSE_RADIUS + CLEAR)

    foot = lying(outlet[:2] + side * 0.10)
    marks = [outlet, outlet - [0, 0, 0.6], foot + [0, 0, 0.22], lying(outlet[:2] + side * 0.55)]
    # nobody lays a hose straight
    first, last = marks[-1][:2], stand.at(AIR_PORT[0] - 1.1, -0.55)
    run = last - first
    across = np.array([run[1], -run[0]]) / np.linalg.norm(run)
    phase, size = rng.uniform(0, math.tau), rng.uniform(0.40, 0.65)
    for t in (0.17, 0.34, 0.50, 0.66, 0.83):
        marks.append(lying(first + run * t + across * size * math.sin(phase + 0.9 * t * np.linalg.norm(run)) * min(1.0, t / 0.2, (1 - t) / 0.25)))
    marks.append(lying(last))
    belly = float(ground(stand.at(AIR_PORT[0], 0)[None])[0])
    for back, height in ((-0.35, 0.30), (-0.04, 0.62), (0.0, 0.90), (0.0, AIR_PORT[1] + 0.02)):
        marks.append(np.append(stand.at(AIR_PORT[0] + back, -0.10 if back < -0.1 else 0.0), belly + height))
    return laid(marks, HOSE_PIECE, stand.gate, "air")


def laid(marks, step, gate, kind):
    """A smooth line through the marks, one point every `step` metres. Seen from above it bends softly, and it never dips below the marks."""
    marks = np.array(marks)
    gone = np.concatenate([[0], np.cumsum(np.sqrt(np.linalg.norm(np.diff(marks, axis=0), axis=1)))])
    spots = np.linspace(0, gone[-1], 1200)
    fine = np.column_stack([CubicSpline(gone, marks[:, :2])(spots), PchipInterpolator(gone, marks[:, 2])(spots)])
    along = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    places = np.linspace(0, along[-1], max(2, round(along[-1] / step)) + 1)
    say(f"  {kind} hose at", gate, "%.1f m" % along[-1])
    return np.stack([np.interp(places, along, fine[:, k]) for k in range(3)], 1)


def fuel_hose(stand, reel=(20.02, 14.62)):
    """From the reel of the truck, which stands where turnaround.tsv puts it, over the ground to the connection under the right wing."""
    lies, port = np.array(reel) + (0.50, -0.62), np.array([19.85, 8.12])
    across = np.array([-(port - lies)[1], (port - lies)[0]]) / np.linalg.norm(port - lies)
    marks = []
    for back, side, up in ((*reel, 1.36), (reel[0] + 0.18, reel[1] - 0.20, 1.02), (reel[0] + 0.34, reel[1] - 0.38, 0.50), (*lies, None),
                           *((*(lies + (port - lies) * share + across * aside), None) for share, aside in ((0.18, 0.50), (0.42, -0.10), (0.63, 0.45), (0.86, 0.05))),
                           (*port, None), (19.38, 7.80, 0.55), (19.24, 7.72, 1.30), (FUEL_PORT[0], FUEL_PORT[1], FUEL_PORT[2] - NOZZLE)):
        spot = stand.at(back, side)
        marks.append(np.append(spot, float(ground(spot[None])[0]) + (FUEL_RADIUS + CLEAR if up is None else up)))
    return laid(marks, FUEL_STEP, stand.gate, "fuel")


def driven():
    """The ground that moving vehicles need: the painted roads, and every round with room for what cuts the corners behind a tractor."""
    corners, out = {}, []
    for road, east, north, radius, painted in table("data/airport/ramp_roads.tsv"):
        if painted == "1":
            corners.setdefault(road, []).append([float(east), float(north), float(radius)])
    for points in corners.values():
        points = np.array(points)
        out.append(LineString(ways.rounded(points[:, :2], points[:, 2])).buffer(3.9))
    for one in json.load(open(f"{REPO}/assets/vehicles/rounds.json"))["rounds"].values():
        way = np.array(one["places"]).reshape(-1, 3)[:, :2]
        out.append(LineString(np.vstack([way, way[:1]])).buffer(2.4))
    return list(shapely.get_parts(unary_union(out)))


def stations():
    """The ground under both stops of the bus to the satellite, with the raised road there."""
    # how far each reaches in the axes of data/airport/bus_stations.tsv: to its left, right, back and front
    reach = {"hall": (-17.4, 23.8, -11.2, 11.2), "walkway": (-9.6, 9.6, -2.7, 2.7), "lobby": (-4.3, 4.3, -0.5, 5.5), "satellite": (-215.0, -40.0, -0.5, 13.9)}
    out = []
    for place, east, north, _, heading in table("data/airport/bus_stations.tsv"):
        turn = np.radians(float(heading))
        right, front = np.array([np.cos(turn), -np.sin(turn)]), np.array([np.sin(turn), np.cos(turn)])
        x0, x1, y0, y1 = reach[place]
        out.append(Polygon([np.array([float(east), float(north)]) + right * x + front * y for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]))
    return out


class Ramp:
    def __init__(self, obstacles, sweeps):
        self.obstacles, self.sweeps = obstacles, sweeps
        self.taken = driven() + stations()
        self.aircraft = []

    def fits(self, kind, spot, heading, margin=0.15, under=False):
        shape = footprint(kind, *spot, heading, margin)
        height = SIZES[kind][2]
        if not self.obstacles.free(shape, height):
            return None
        if not under and any(height > clear and shape.intersects(other) for other, clear in self.aircraft):
            return None
        if any(shape.intersects(other) for other in self.taken) or self.sweeps.hits(shape):
            return None
        return shape

    def put(self, kind, spot, heading, colour, margin=0.15, under=False):
        shape = self.fits(kind, spot, heading, margin, under)
        if shape is None:
            return False
        self.taken.append(shape)
        place(kind, *spot, heading, colour)
        return True


COLOURS = {"pushback": [WHITE, YELLOW], "tug": [WHITE, WHITE, YELLOW], "cart": [GREY, SILVER, COMPANY], "cart_empty": [GREY, SILVER, COMPANY],
           "belt_loader": [WHITE, YELLOW], "belt_loader_front": [WHITE, YELLOW], "belt_loader_low": [WHITE, YELLOW], "power_unit": [YELLOW, WHITE],
           "fuel_truck": [WHITE], "catering_truck": [WHITE], "catering_truck_low": [WHITE], "lavatory": [COMPANY, WHITE], "crewvan": [WHITE],
           "deicer": [WHITE], "airstairs": [WHITE, COMPANY], "cone": [WHITE], "chocks": [WHITE], "towbar": [YELLOW, RED],
           "dumpster": [GREEN, BLUE, BROWN, GREY], "firetruck": [LIME], "extinguisher_cart": [RED]}


def colour_of(kind, rng):
    return int(rng.choice(COLOURS.get(kind, [WHITE])))


def busy_stand(ramp, stand, leaving, rng):
    """What data/airport/turnaround.tsv lists for an aircraft that is being loaded or about to leave. What does not fit stays away."""
    stands = False
    for state, kind, back, side, turn, chance, spread, swing, under, along, opens, _ in table("data/airport/turnaround.tsv"):
        if state != ("leaving" if leaving else "loading") or (along == "1" and not stands):
            continue
        stands = rng.random() <= float(chance)
        if not stands:
            continue
        spot = stand.at(float(back), float(side)) + rng.uniform(-1, 1, 2) * float(spread)
        if kind == "fuel_hose":
            hoses.append((stand.gate, "fuel", fuel_hose(stand)))
            continue
        if kind == "power_cable":
            # it lies on the ground, where wheels may roll over it
            place(kind, *spot, stand.heading, 0)
            continue
        belongs = under == "1"
        stands = ramp.put(kind, spot, stand.heading + float(turn) + rng.uniform(-1, 1) * float(swing), colour_of(kind, rng),
                          margin=-0.25 if belongs else -0.12, under=belongs)
        if not stands:
            say("  no room at", stand.gate, "for", kind, back, side)
        elif opens != "-":
            open_doors.append((stand.gate, opens))


def idle_stand(ramp, stand, rng):
    """An empty stand: equipment parked close to the wall."""
    heading = stand.heading

    def spot(deep, side):
        return stand.wall - stand.ahead * deep + stand.right * side

    side = rng.uniform(-14, -6)
    for _ in range(rng.integers(3, 7)):
        ramp.put("cart_empty" if rng.random() < 0.8 else "cart", spot(rng.uniform(5.5, 6.5), side), heading + rng.uniform(-4, 4), colour_of("cart", rng))
        side += 2.1
    for kind, many in (("tug", 2), ("belt_loader_low", 1), ("power_unit", 1), ("pushback", 1), ("towbar", 1), ("dumpster", 1), ("airstairs", 1)):
        for _ in range(many):
            if rng.random() > (0.3 if kind == "airstairs" else 0.75):
                continue
            for _try in range(30):
                turn = rng.choice([0, 180]) if kind != "dumpster" else 90
                if ramp.put(kind, spot(rng.uniform(3, 13), rng.uniform(-18, 18)), heading + turn + rng.uniform(-6, 6), colour_of(kind, rng), margin=0.4):
                    break
    for k in range(-3, 4):
        ramp.put("cone", spot(16.0 + rng.uniform(-0.3, 0.3), k * 5.5), 0.0, 0, margin=0.0)


def apron_shapes():
    items = json.load(open(f"{REPO}/data/airport/aprons.json"))["items"]
    return unary_union([Polygon(np.array(i["points"]).reshape(-1, 2)).buffer(0) for i in items]).intersection(box(*TERMINAL))


def lines(name):
    items = json.load(open(f"{REPO}/data/airport/{name}.json"))["items"]
    return unary_union([LineString(np.array(i["points"]).reshape(-1, 2)) for i in items])


def edge_rows(ramp, aprons, stands, rng):
    """Parked rows along the outer edges of the ramp, away from taxiways and the stands."""
    ways = lines("taxiways")
    near_stands = unary_union([Polygon([s.at(-9, -20), s.at(-9, 20), s.at(48, 20), s.at(48, -20)]) for s in stands])
    kinds = ["tug", "cart_empty", "cart", "cart_empty", "power_unit", "belt_loader_low", "pushback", "tug", "cart_empty", "deicer", "airstairs",
             "fuel_truck", "catering_truck_low", "lavatory", "dumpster", "crewvan", "towbar", "firetruck", "tug", "cart_empty", "cart"]
    shapely.prepare(aprons)
    for part in getattr(aprons, "geoms", [aprons]):
        if part.area < 3000:
            continue
        ring = LineString(part.exterior.coords)
        d, left, kind = 0.0, 0, "cart"
        while d < ring.length:
            if left == 0:
                kind = str(rng.choice(kinds))
                # carts and tractors stand in long rows, the big trucks one or two together
                left = int(rng.integers(3, 9)) if kind in ("cart", "cart_empty", "tug", "power_unit", "towbar") else int(rng.integers(1, 3))
                d += rng.uniform(1, 10)
            length, width, _ = SIZES[kind]
            a, b = np.array(ring.interpolate(d).coords[0]), np.array(ring.interpolate(d + 1.0).coords[0])
            along = (b - a) / max(np.linalg.norm(b - a), 1e-6)
            inward = np.array([-along[1], along[0]])
            if not aprons.contains(Point(a + inward * 2.0)):
                inward = -inward
            spot = a + inward * (length / 2 + 2.0)
            heading = np.degrees(np.arctan2(inward[0], inward[1])) + rng.uniform(-3, 3)
            shape = footprint(kind, *spot, heading)
            if aprons.contains(shape) and ways.distance(shape) > 22 and not shape.intersects(near_stands):
                ramp.put(kind, spot, heading, colour_of(kind, rng))
            d += width + 0.8
            left -= 1


def pushed_back():
    """For each gate the nose wheel and the aircraft's heading [rad] wherever a push can end."""
    net, out = json.load(open(f"{REPO}/data/airport/taxi.json")), {}
    for gate, stand in net["stands"].items():
        for side in stand["sides"]:
            points = np.array(net["ways"][abs(side["push"][0]) - 1][4]).reshape(-1, 2)[:: 1 if side["push"][0] > 0 else -1]
            out.setdefault(gate, []).append((points[0], math.atan2(*(points[1] - points[0]))))
    return out


def check_ways(ramp):
    """Says where walls, masts, wheels of bridges or a standing aircraft are on the ground that aircraft of the flights pass over."""
    sweeps = ramp.sweeps
    labels, count = nd.label(nd.binary_dilation((sweeps.seen != 0) & (ramp.obstacles.low < 1.0), iterations=4))
    for k, part in enumerate(nd.find_objects(labels), 1):
        row, column = np.nonzero((labels[part] == k) & (sweeps.seen[part] != 0) & (ramp.obstacles.low[part] < 1.0))
        bits = int(np.bitwise_or.reduce(sweeps.seen[part][row, column]))
        east, north = sweeps.west + (part[1].start + column.mean()) * Obstacles.STEP, sweeps.north - (part[0].start + row.mean()) * Obstacles.STEP
        say(f"  PROBLEM: something stands in the way at {east:.0f}, {north:.0f} of aircraft at", *(gate for gate, bit in sweeps.bits.items() if bits & int(bit)))
    for shape, _ in ramp.aircraft:
        if sweeps.hits(shape):
            say("  PROBLEM: a standing aircraft is in the way at", *(round(v) for v in shape.centroid.coords[0]))


def ramp_vehicles(all_buildings):
    obstacles = Obstacles(all_buildings)
    stands = [Stand(gate, (float(east), float(north)), float(heading)) for gate, east, north, heading in table("assets/buildings/stands.tsv")]
    # an aircraft that runs its own power unit is about to leave
    busy = {row[0]: row[3] == "1" for row in table("data/airport/parked.tsv")}
    flying = {gate for row in table("data/ops/airlines.tsv") for gate in row[-1].split(" ")}
    ramp = Ramp(obstacles, Sweeps(REPO, TERMINAL))
    for stand in stands:
        if stand.gate in busy:
            ramp.aircraft += stand.aircraft()
    check_ways(ramp)
    start = len(places)
    docked = {row[0]: dict(zip(BRIDGE, map(float, row[1:]))) for row in table("assets/buildings/bridges.tsv")}
    for number, stand in enumerate(s for s in stands if s.gate in busy):
        if not busy[stand.gate] and docked.get(stand.gate, {}).get("docked") == 1.0:
            hoses.append((stand.gate, "air", air_hose(stand, docked[stand.gate], np.random.default_rng(number + 700))))
        busy_stand(ramp, stand, busy[stand.gate], np.random.default_rng(sum(map(ord, stand.gate)) * 97 + number))
    gates = flight_gates.Gates(sys.modules[__name__], ramp, [s for s in stands if s.gate in flying])
    gates.lay_out(docked, pushed_back())
    gates.write(f"{REPO}/assets/vehicles/service.json")
    for stand in stands:
        if stand.gate not in busy and stand.gate not in flying:
            idle_stand(ramp, stand, np.random.default_rng(sum(map(ord, stand.gate)) * 131))
    aprons = apron_shapes()
    rng = np.random.default_rng(5)
    edge_rows(ramp, aprons, stands, rng)
    say("vehicles on the ramp", len(places) - start)


# ---------------------------------------------------------------- lanes

ROADS = ("I-40", "Murfreesboro Pike", "Donelson Pike")
SPEEDS = {"motorway": 29.0, "trunk": 24.0, "primary": 19.0, "secondary": 17.0}


class Surfaces:
    """The road surfaces as they are drawn, so that wheels meet them."""

    def __init__(self):
        doc, blob = read_glb(f"{REPO}/assets/roads/roads.glb")
        found = {"road": [], "bridge": []}
        for node in doc["nodes"]:
            kind = node["name"].split("_")[0]
            if kind not in found or "mesh" not in node:
                continue
            move = np.array(node.get("translation", (0, 0, 0)))
            for primitive in doc["meshes"][node["mesh"]]["primitives"]:
                if doc["materials"][primitive["material"]]["name"] not in ("motorway", "main", "lot"):
                    continue
                p = values(doc, blob, primitive["attributes"]["POSITION"]) + move
                f = values(doc, blob, primitive["indices"]).reshape(-1, 3)
                found[kind].append(np.stack([p[:, 0], -p[:, 2], p[:, 1]], 1)[f])
        self.triangles = {k: np.concatenate(v) for k, v in found.items()}
        self.trees = {k: shapely.STRtree(shapely.polygons(v[..., :2])) for k, v in self.triangles.items()}

    def heights(self, points, kind):
        """The highest surface of this kind at each point; nothing where there is none."""
        out = np.full(len(points), -np.inf)
        which, index = self.trees[kind].query(shapely.points(points), predicate="intersects")
        for i, k in zip(which, index):
            a, b, c = self.triangles[kind][k]
            normal = np.cross(b - a, c - a)
            if abs(normal[2]) > 1e-9:
                out[i] = max(out[i], a[2] - ((points[i] - a[:2]) @ normal[:2]) / normal[2])
        return np.where(np.isinf(out), np.nan, out)


def directed_edges():
    lanes = {}
    for line in open(f"{REPO}/data/airport/road_lanes.tsv"):
        cells = line.rstrip("\n").split("\t")
        if not line.startswith("#") and cells[0] != "id":
            lanes[cells[0]] = (int(cells[4]), int(cells[5]), float(cells[7]), float(cells[8]))
    edges = {}
    for s in build_roads.read_stretches():
        # the map leaves I-40's motorway stretches without a name here
        road = "I-40" if s.kind == "motorway" and not s.name else s.name
        if s.link or s.id not in lanes or road not in ROADS:
            continue
        s.forward, s.backward, s.left, s.right = lanes[s.id]
        for way, many in ((1, s.forward), (-1, s.backward)):
            if many == 0:
                continue
            points = np.array(s.line.coords)[::way]
            offsets = [s.lane(k, way) for k in range(many)]
            edges.setdefault(road, []).append({"line": points, "map": s.line, "way": way, "offsets": offsets, "bridge": s.bridge,
                                                 "speed": SPEEDS.get(s.kind, 18.0)})
    return edges


def heading_of(a, b):
    d = b - a
    return float(np.arctan2(d[0], d[1]))


def chains(edges):
    """Stretches joined end to end in the direction of travel, the straightest way on."""
    def turn(a, b):
        return abs((a - b + np.pi) % (2 * np.pi) - np.pi)

    def joins(a, b):
        gap = b["line"][0] - a["line"][-1]
        out = heading_of(a["line"][-2], a["line"][-1])
        on = heading_of(b["line"][0], b["line"][1])
        away = float(np.linalg.norm(gap))
        if away < 3.0:
            bend = turn(out, on)
            return bend if bend < 0.8 else None
        # across a tunnel, or where the map's line was replaced
        if away < 330.0 and turn(out, on) < 0.35 and turn(out, heading_of(a["line"][-1], b["line"][0])) < 0.3:
            return 1.0 + away / 1000.0
        return None

    following = {}
    for i, a in enumerate(edges):
        options = [(score, j) for j, b in enumerate(edges) if j != i and (score := joins(a, b)) is not None]
        following[i] = [j for _, j in sorted(options)]
    preceded = {j for options in following.values() for j in options}
    used, out = set(), []
    for first in sorted(range(len(edges)), key=lambda i: (i in preceded, i)):
        if first in used:
            continue
        chain, i = [], first
        while i is not None:
            used.add(i)
            chain.append(edges[i])
            i = next((j for j in following[i] if j not in used), None)
        out.append(chain)
    return out


def lane_points(chain, lane, surfaces):
    points, heights = [], []
    for edge in chain:
        offset = edge["offsets"][min(lane, len(edge["offsets"]) - 1)]
        line = LineString(edge["map"].coords)
        at = np.linspace(0, line.length, max(2, int(np.ceil(line.length / 4.0)) + 1))
        centre = shapely.get_coordinates(shapely.line_interpolate_point(line, at))
        ahead = np.gradient(centre, axis=0)
        ahead /= np.maximum(np.linalg.norm(ahead, axis=1), 1e-9)[:, None]
        right = np.c_[ahead[:, 1], -ahead[:, 0]]
        here = centre + right * (offset(centre, right)[:, None] if callable(offset) else offset)
        here = here[::edge["way"]]
        z = surfaces.heights(here, "bridge" if edge["bridge"] else "road")
        if edge["bridge"]:
            z = np.where(np.isnan(z), surfaces.heights(here, "road"), z)
        points.append(here)
        heights.append(z)
    points, heights = np.vstack(points), np.concatenate(heights)
    step = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    keep = np.r_[True, np.diff(step) > 0.2]
    points, heights, step = points[keep], heights[keep], step[keep]
    at = np.arange(0.0, step[-1], 4.0)
    xy = np.c_[np.interp(at, step, points[:, 0]), np.interp(at, step, points[:, 1])]
    known = ~np.isnan(heights)
    if known.sum() < 2:
        return None
    z = np.interp(at, step[known], heights[known])
    # changes of lane position where stretches meet become gentle swerves
    if len(at) > 12:
        smooth = np.c_[[nd.uniform_filter1d(xy[:, k], 7, mode="nearest") for k in (0, 1)]].T
        ends = np.clip(np.minimum(at, at[-1] - at) / 12.0, 0, 1)[:, None]
        xy = xy + (smooth - xy) * ends
    return np.c_[xy, z]


def write_lanes(surfaces):
    out, total = [], 0.0
    for name, edges in sorted(directed_edges().items()):
        for chain in chains(edges):
            length = sum(LineString(e["line"]).length for e in chain)
            if length < 150:
                continue
            # as many lanes as most of the way has, but never two that would run on top of each other for long
            counts = np.repeat([len(e["offsets"]) for e in chain], [max(1, int(LineString(e["line"]).length)) for e in chain])
            many = max(1, int(np.percentile(counts, 15)))
            speed = max(e["speed"] for e in chain)
            for lane in range(many):
                points = lane_points(chain, lane, surfaces)
                if points is not None:
                    out.append((speed, points))
                    total += length
            say("lane chain", name, f"{length:.0f} m, {many} lanes")
    with open(f"{REPO}/assets/vehicles/lanes.tsv", "w") as file:
        file.write("# Lanes that traffic drives along, a point every 4 m in the direction of travel. Made by place_vehicles.py; do not edit.\n")
        file.write("lane\tspeed [m/s]\teast [m]\tnorth [m]\theight [m]\n")
        for number, (speed, points) in enumerate(out):
            for e, n, z in points:
                file.write(f"{number}\t{speed:.0f}\t{e:.2f}\t{n:.2f}\t{z:.2f}\n")
    say("lanes", len(out), f"{total / 1000:.1f} km")


def curbside():
    """Cars and shuttle buses that have stopped at the pavements of the terminal's two roads. Traffic runs to the south there."""
    rng = np.random.default_rng(9)
    straight = lambda u, south, north: curbs.place(np.full(2, u), np.array([north, south]))  # noqa: E731
    lane = 1.45  # from the kerb to the middle of a stopped car
    rows = [  # the way of the row, its height, the share of cars, vans and buses, and the longest gap
        (straight(curbs.FIRST + lane, -10.0, 86.0), curbs.upper, (0.36, 0.42, 0.18, 0.04), 7.0),
        (curbs.bent(17.6 - lane, 132.0, 168.0)[::-1], curbs.upper, (0.40, 0.42, 0.18, 0.0), 16.0),
        (curbs.bent(17.6 - lane, -80.0, -52.0)[::-1], curbs.upper, (0.40, 0.42, 0.18, 0.0), 12.0),
        (curbs.bent(curbs.EDGE - curbs.SECOND - lane, -34.0, 116.0)[::-1], curbs.upper, (0.38, 0.40, 0.16, 0.06), 14.0),
        (straight(82.5 + lane, -26.0, 96.0), curbs.lower, (0.38, 0.44, 0.18, 0.0), 6.0),
        (straight(93.4 + lane, -38.0, 106.0), curbs.lower, (0.40, 0.40, 0.18, 0.02), 14.0),
        (straight(109.2 + lane, -38.0, 106.0), curbs.lower, (0.10, 0.10, 0.25, 0.55), 18.0)]
    count = 0
    for way, height, shares, gap in rows:
        line = LineString(way)
        crossings = curbs.UPPER_CROSSINGS if height is curbs.upper else curbs.LOWER_CROSSINGS
        d = rng.uniform(1.0, 6.0)
        while True:
            kind = str(rng.choice(["saloon", "suv", "van", "shuttle"], p=shares))
            length = SIZES[kind][0]
            if d + length > line.length:
                break
            a, b = (np.array(line.interpolate(d + length / 2 + s).coords[0]) for s in (-1.0, 1.0))
            spot = (a + b) / 2
            if min(abs(curbs.own(*spot)[1] - v) for v in crossings) < length / 2 + 2.4:
                d += 1.0  # nobody stops on a crosswalk
                continue
            d += length + 1.0 + rng.uniform(0.0, gap) * rng.random()
            heading = np.degrees(np.arctan2(*(b - a))) + rng.normal(0, 0.8)
            place(kind, *spot, heading, COMPANY if kind == "shuttle" and rng.random() < 0.5 else winter(rng), float(height(spot)[0]))
            count += 1
    say("vehicles at the kerb", count)


def write_places(name, about, first, last):
    """Finished models also need their age, from 0 to 1."""
    rng = np.random.default_rng(11)
    with open(f"{REPO}/assets/vehicles/{name}.tsv", "w") as file:
        file.write(f"# {about}. Made by tools/vehicles/place_vehicles.py; do not edit.\n")
        file.write("vehicle\teast [m]\tnorth [m]\theight [m]\theading [deg]\tcolour" + ("\tage" if name == "ramp" else "") + "\n")
        for kind, east, north, height, heading, colour in places[first:last]:
            row = f"{kind}\t{east:.2f}\t{north:.2f}\t{height:.2f}\t{heading % 360:.1f}\t{colour}"
            file.write(row + (f"\t{rng.uniform(0.2, 0.85):.2f}" if name == "ramp" else "") + "\n")
    counts = {}
    for row in places[first:last]:
        counts[row[0]] = counts.get(row[0], 0) + 1
    say(name, last - first, counts)


def main():
    all_buildings = buildings()
    if not RAMP_ONLY:
        surfaces = Surfaces()
        car_parks(all_buildings, surfaces)
        yard_cars(all_buildings)
        curbside()
        write_places("places", "Vehicles that stand still outside the ramp", 0, len(places))
        write_lanes(surfaces)
    first = len(places)
    ramp_vehicles(all_buildings)
    write_places("ramp", "Vehicles and equipment on the ramp", first, len(places))
    with open(f"{REPO}/assets/vehicles/doors.tsv", "w") as file:
        print("# Doors of parked aircraft that stand open, because something stands in front of them. Made by place_vehicles.py; do not edit.", file=file)
        print("gate\tdoor", file=file)
        for row in open_doors:
            print(*row, sep="\t", file=file)
    with open(f"{REPO}/assets/vehicles/hoses.tsv", "w") as file:
        print("# The hoses of parked aircraft from their machine to the aircraft: the points they run through. Made by place_vehicles.py; do not edit.", file=file)
        print("gate\those\teast [m]\tnorth [m]\theight [m]", file=file)
        for gate, kind, points in hoses:
            for e, n, h in points:
                print(f"{gate}\t{kind}\t{e:.3f}\t{n:.3f}\t{h:.3f}", file=file)


main()
