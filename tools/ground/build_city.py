"""Builds the ring of buildings under the approaches, from where job 3's buildings stop out to 6 km.

Run: python build_city.py GROUND_FOLDER REPOSITORY [OVERTURE_PARQUET]
Writes assets/city/city.bin and city.json for world/buildings/city_view.gd, and outlines.npz for build_trees.py.

city.bin holds one zstd block for each 1,000 m tile and size group: positions (3 floats), normals (3 floats),
UV (2), UV2 (2), custom (4 bytes) and indices (uint32), all little-endian and one array after the other.
  UV     metres along the wall and above the floor; on flat roofs east and north; on slopes along and down
  UV2    wall length, a number of the building between 0 and 1
  custom paint (sRGB), style * 20
"""
import json
import sys
import time
from pathlib import Path

import mapbox_earcut
import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import shapely
from PIL import Image, ImageDraw
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).parent))
from heights import Ground  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO = sys.argv[1], Path(sys.argv[2])
SOURCE = sys.argv[3] if len(sys.argv) > 3 else "/tmp/work/wide/building.parquet"
PROJECTION = "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m"
REACH = 6080.0  # half the side of the middle photo
TILE = 1000.0
SEED = 615

PLAIN, HOUSE, SHINGLE, FLAT, RIBBED, SHOP, OFFICE, PANEL = range(8)

BRICK = [(0.52, 0.33, 0.27), (0.45, 0.29, 0.24), (0.58, 0.42, 0.34), (0.40, 0.31, 0.26), (0.66, 0.54, 0.43)]
SIDING = [(0.86, 0.85, 0.81), (0.80, 0.73, 0.60), (0.73, 0.68, 0.57), (0.57, 0.63, 0.68), (0.62, 0.65, 0.56), (0.88, 0.83, 0.68)]
CONCRETE = [(0.68, 0.66, 0.62), (0.74, 0.69, 0.60), (0.58, 0.58, 0.57), (0.80, 0.79, 0.76)]
SHEET = [(0.82, 0.83, 0.82), (0.72, 0.68, 0.58), (0.55, 0.60, 0.66), (0.62, 0.63, 0.64), (0.78, 0.76, 0.70)]
SHINGLES = [(0.27, 0.27, 0.29), (0.36, 0.30, 0.26), (0.45, 0.43, 0.42), (0.42, 0.24, 0.20), (0.33, 0.35, 0.38), (0.52, 0.45, 0.37)]
TRIM = (0.82, 0.81, 0.78)

start = time.time()
random = np.random.default_rng(SEED)


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


def pick(colours):
    return np.array(colours[int(random.integers(len(colours)))])


class Photo:
    """Roof colours, with the blue of the air taken out the way the game's ground does it."""

    def __init__(self):
        self.maps = [(np.asarray(Image.open(f"{GROUND}/{name}.jpg").convert("RGB")), west, north, side)
                     for name, west, north, side in (("near", -3040.0, 2740.0, 6080.0), ("mid", -6080.0, 5780.0, 12160.0))]

    def roof(self, shape):
        inner = shape.buffer(-1.5, join_style="mitre")
        if inner.is_empty or inner.area < 8:
            inner = shape.buffer(-0.4, join_style="mitre")
        if inner.is_empty:
            inner = shape
        inner = max(getattr(inner, "geoms", [inner]), key=lambda g: g.area)
        points = np.array(inner.exterior.coords)
        for image, west, north, side in self.maps:
            scale = image.shape[1] / side
            px = np.c_[(points[:, 0] - west) * scale, (north - points[:, 1]) * scale]
            x0, y0 = np.floor(px.min(0)).astype(int)
            x1, y1 = np.ceil(px.max(0)).astype(int) + 1
            if x0 >= 0 and y0 >= 0 and x1 < image.shape[1] and y1 < image.shape[0]:
                break
        else:
            return None
        mask = Image.new("1", (int(x1 - x0), int(y1 - y0)))
        ImageDraw.Draw(mask).polygon([(x - x0, y - y0) for x, y in px], fill=1)
        inside = image[y0:y1, x0:x1][np.asarray(mask)]
        if len(inside) < 3:
            return None
        seen = (np.median(inside, axis=0) / 255.0) ** 2.2
        clear = np.maximum((seen - (0.0, 0.035, 0.047)) * (1.0, 1.05, 1.069), 0.012)
        return clear ** (1 / 2.2)


class Mesh:
    """Flat faces of one tile. Heights are added above each building's floor once the ground is known."""

    def __init__(self):
        self.pos, self.nor, self.uv, self.uv2, self.col, self.idx = [], [], [], [], [], []
        self.building, self.below = [], []

    def face(self, corners, uvs, paint, style, info, building, faces=None, out=None, below=()):
        """Corners are (east, north, height over the floor). `below` names the corners that go down to the ground's lowest spot."""
        base = len(self.pos)
        c = [(e, h, -n) for e, n, h in corners]
        if faces is None:
            faces = [(0, k, k + 1) for k in range(1, len(c) - 1)]
        a, b, d = c[faces[0][0]], c[faces[0][1]], c[faces[0][2]]
        ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
        vx, vy, vz = d[0] - a[0], d[1] - a[1], d[2] - a[2]
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        length = (nx * nx + ny * ny + nz * nz) ** 0.5
        if length < 1e-9:
            return
        nx, ny, nz = nx / length, ny / length, nz / length
        want = (0.0, 1.0, 0.0) if out is None else (out[0], 0.0, -out[1])
        if nx * want[0] + ny * want[1] + nz * want[2] < 0:
            nx, ny, nz = -nx, -ny, -nz
        rgb = [int(min(max(v, 0.0), 1.0) * 255) for v in paint]
        for k, p in enumerate(c):
            self.pos.append(p)
            self.nor.append((nx, ny, nz))
            self.uv.append(uvs[k])
            self.uv2.append(info)
            self.col.append((*rgb, style * 20))
            self.building.append(building)
            self.below.append(k in below)
        for i, j, k in faces:
            # Godot's front faces run clockwise
            a, b, d = c[i], c[j], c[k]
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            vx, vy, vz = d[0] - a[0], d[1] - a[1], d[2] - a[2]
            turn = (uy * vz - uz * vy) * nx + (uz * vx - ux * vz) * ny + (ux * vy - uy * vx) * nz
            self.idx += (base + i, base + k, base + j) if turn > 0 else (base + i, base + j, base + k)


def walls(mesh, ring, top, paint, style, seed, number):
    """Upright faces round a counterclockwise ring, from under the ground to `top`."""
    n = len(ring)
    for k in range(n):
        (ax, ay), (bx, by) = ring[k], ring[(k + 1) % n]
        length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        if length < 0.3:
            continue
        mesh.face([(ax, ay, 0.0), (bx, by, 0.0), (bx, by, top), (ax, ay, top)], [(0, -1.5), (length, -1.5), (length, top), (0, top)],
                  paint, style, (length, seed), number, out=((by - ay) / length, -(bx - ax) / length), below=(0, 1))


def box(mesh, middle, way, length, width, y0, y1, paint, style, seed, number):
    side = np.array([-way[1], way[0]])
    ring = [middle + way * s * length / 2 + side * t * width / 2 for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for k in range(4):
        a, b = ring[k], ring[(k + 1) % 4]
        d = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        mesh.face([(*a, y0), (*b, y0), (*b, y1), (*a, y1)], [(0, 0), (1, 0), (1, 1), (0, 1)], paint, PLAIN, (1.0, seed), number,
                  out=(d[1], -d[0]))
    mesh.face([(*p, y1) for p in ring], [tuple(p) for p in ring], paint, style, (0.0, seed), number)


def frame(shape):
    """Middle and long direction of the smallest box round a shape."""
    c = np.array(shape.minimum_rotated_rectangle.exterior.coords[:-1])
    a, b = c[1] - c[0], c[2] - c[1]
    long = a if np.linalg.norm(a) >= np.linalg.norm(b) else b
    return c.mean(0), long / max(np.linalg.norm(long), 1e-9)


def rectangles(shape, most):
    """The outline as up to `most` rectangles in its own frame: the main body first, then wings and porches."""
    middle, way = frame(shape)
    side = np.array([-way[1], way[0]])
    local = (np.array(shape.exterior.coords) - middle) @ np.c_[way, side]
    low, high = local.min(0), local.max(0)
    place = lambda u0, v0, u1, v1: (middle + way * (u0 + u1) / 2 + side * (v0 + v1) / 2, u1 - u0, v1 - v0)  # noqa: E731
    whole = (high - low).prod()
    if shape.area > 0.86 * whole:
        shrink = (shape.area / whole) ** 0.5
        return way, [place(*(low * shrink), *(high * shrink))]
    cuts = []
    for axis in (0, 1):
        values = [low[axis]]
        for v in np.sort(local[:, axis]):
            if v - values[-1] > 1.2:
                values.append(v)
        values[-1] = high[axis]
        cuts.append(np.array(values))
    us, vs = cuts
    if len(us) < 2 or len(vs) < 2:
        return way, [place(*low, *high)]
    cu, cv = np.meshgrid((us[1:] + us[:-1]) / 2, (vs[1:] + vs[:-1]) / 2, indexing="ij")
    filled = shapely.contains_xy(shapely.Polygon(local), cu, cv)
    found = []
    for _ in range(most):
        best, chosen = 12.0, None
        for i in range(len(us) - 1):
            for k in range(i + 1, len(us)):
                column = filled[i:k].all(0)
                j = 0
                while j < len(vs) - 1:
                    if not column[j]:
                        j += 1
                        continue
                    end = j
                    while end < len(vs) - 1 and column[end]:
                        end += 1
                    area = (us[k] - us[i]) * (vs[end] - vs[j])
                    if area > best and min(us[k] - us[i], vs[end] - vs[j]) > 2.0:
                        best, chosen = area, (i, j, k, end)
                    j = end
        if chosen is None:
            break
        i, j, k, end = chosen
        filled[i:k, j:end] = False
        found.append(place(us[i], vs[j], us[k], vs[end]))
    return way, found or [place(*low, *high)]


def pitched(mesh, middle, way, length, width, eave, rise, hip, paint, roof, style, seed, number, over=0.4):
    """A rectangle with a gable or hip roof whose ridge runs along its long side."""
    if width > length:
        way, length, width = np.array([-way[1], way[0]]), width, length
    side = np.array([-way[1], way[0]])
    at = lambda s, t: middle + way * s + side * t  # noqa: E731
    hl, hw = length / 2, width / 2
    walls(mesh, [at(-hl, -hw), at(hl, -hw), at(hl, hw), at(-hl, hw)], eave, paint, style, seed, number)
    slope = rise / hw
    low, ridge = eave - over * slope + 0.1, eave + rise + 0.1
    long, wide = hl + over, hw + over
    end = max(hl - hw, 0.05) if hip else long
    down = (wide ** 2 + (ridge - low) ** 2) ** 0.5
    for t in (-1, 1):
        mesh.face([(*at(-long, t * wide), low), (*at(long, t * wide), low), (*at(end, 0), ridge), (*at(-end, 0), ridge)],
                  [(-long, down), (long, down), (end, 0), (-end, 0)], roof, SHINGLE, (0.0, seed), number)
    for s in (-1, 1):
        if hip:
            mesh.face([(*at(s * long, -wide), low), (*at(s * long, wide), low), (*at(s * end, 0), ridge)],
                      [(-wide, down), (wide, down), (0, 0)], roof * 0.93, SHINGLE, (0.0, seed), number)
        else:
            mesh.face([(*at(s * hl, -hw), eave), (*at(s * hl, hw), eave), (*at(s * hl, 0), eave + rise)],
                      [(0, eave), (width, eave), (hw, eave + rise)], paint, PLAIN, (width, seed), number, out=tuple(way * s))


def house(mesh, shape, high, roof, seed, number, shed):
    """One or two storeys under pitched roofs, with a garage wing or porch where the outline has one."""
    brick = random.random() < 0.4
    paint = pick(BRICK if brick else SIDING)
    way, parts = rectangles(shape, 3)
    hip = random.random() < 0.35
    two = high > 6.0
    for index, (middle, length, width) in enumerate(parts):
        short = min(length, width)
        total = 3.0 if shed else float(np.clip(high, 4.0, 7.2))
        eave = 2.3 if shed else (5.0 if two else 2.9)
        if index:
            eave = min(eave, 2.7)
            total = min(total, eave + 1.8)
        rise = float(np.clip(total - eave, 0.22 * short, 0.34 * short))
        rise = min(rise, 3.2)
        porch = index and short < 3.6
        if porch:
            # a lean-to roof on posts, seen from above as a slab
            side = np.array([-way[1], way[0]])
            box(mesh, middle, way, length, width, 2.45, 2.65, roof * 1.08, PLAIN, seed, number)
            for s, t in ((-1, -1), (1, 1)):
                box(mesh, middle + way * s * (length / 2 - 0.2) + side * t * (width / 2 - 0.2), way, 0.18, 0.18, -0.4, 2.45, np.array(TRIM),
                    PLAIN, seed, number)
        else:
            pitched(mesh, middle, way, length, width, eave - 0.02 * index, rise, hip, paint, roof * (1.0 - 0.02 * index), HOUSE, seed,
                    number, over=0.15 if shed else 0.4)
    middle, length, width = parts[0]
    if not shed and random.random() < 0.3:
        spot = middle + way * length * random.uniform(-0.3, 0.3)
        box(mesh, spot, way, 0.8, 0.6, 2.8, float(np.clip(high, 4.0, 7.2)) + 0.6, pick(BRICK), PLAIN, seed, number)


def flat_roofed(mesh, shape, top, paint, style, roof, seed, number, parapet, plant):
    rings = [np.array(r.coords[:-1]) for r in [shape.exterior, *shape.interiors]]
    for ring in rings:
        walls(mesh, ring, top + parapet, paint, style, seed, number)
    corners = np.vstack(rings)
    ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
    faces = mapbox_earcut.triangulate_float64(corners, ends).reshape(-1, 3)
    if len(faces):
        mesh.face([(e, n, top) for e, n in corners], [tuple(p) for p in corners], roof, FLAT, (0.0, seed), number,
                  faces=[tuple(f) for f in faces])
    if not plant:
        return
    _, way = frame(shape)
    room = shape.buffer(-2.5)
    if room.is_empty:
        return
    x0, y0, x1, y1 = room.bounds
    spots = random.uniform((x0, y0), (x1, y1), (int(min(shape.area / 220, 10)) + 1, 2))
    for p in spots[shapely.contains_xy(room, spots[:, 0], spots[:, 1])]:
        grey = random.uniform(0.45, 0.8)
        box(mesh, p, way, random.uniform(1.5, 3.4), random.uniform(1.2, 2.4), top, top + random.uniform(0.6, 1.5),
            np.array((grey, grey, grey)), PLAIN, seed, number)


def building(meshes, key, shape, kind, high, floors, seen, number):
    """Picks the kind from area, class, floors and shape and draws it. Returns the kind's name."""
    area = shape.area
    seed = float(random.random())
    tall = (floors >= 3 or high > 11.5) and area > 250
    homes = kind in (None, "house", "detached", "residential", "terrace", "cabin", "hut")
    shed = kind in ("shed", "garage", "garages", "barn", "outbuilding") and area < 250 or kind is None and area < 70
    big = area > 2500 or (area > 350 and kind != "house") or tall
    mesh = meshes.setdefault((*key, int(big)), Mesh())
    grey = None if seen is None else float(np.dot(seen, (0.3, 0.6, 0.1)))
    if not big:
        # trees hang over many small roofs, so a green or very odd colour is not the roof's
        if seen is None or (seen[1] > seen[0] * 1.04 and seen[1] > seen[2] * 1.04) or grey < 0.16:
            roof = pick(SHINGLES)
        else:
            roof = np.clip((seen * 0.8 + grey * 0.2) * random.uniform(0.95, 1.25), 0.18, 0.9)
        if kind == "roof":
            box(mesh, np.array(shape.centroid.coords[0]), frame(shape)[1], area ** 0.5, area ** 0.5, 3.0, 3.3, roof, PLAIN, seed, number)
            return "canopy"
        house(mesh, shape, high, roof, seed, number, shed)
        return "shed" if shed else "house"
    roof = np.array((0.62, 0.62, 0.60)) if seen is None else np.clip(seen, 0.12, 0.93)
    if kind in ("church", "school") and area < 1500 or kind in ("apartments",) and area < 1400 or homes and area < 700 and not tall:
        way, parts = rectangles(shape, 3)
        paint = pick(BRICK if random.random() < 0.6 else SIDING)
        shingle = pick(SHINGLES) if seen is None or grey < 0.16 else roof
        eave = float(np.clip(high - 2.0, 3.0, 9.0)) if kind != "church" else 5.0
        for index, (middle, length, width) in enumerate(parts):
            pitched(mesh, middle, way, length, width, eave - 0.1 * index, min(0.25 * min(length, width), 4.0), random.random() < 0.5, paint,
                    shingle, HOUSE, seed, number)
        return "pitched"
    shape = shapely.geometry.polygon.orient(shape, 1.0)
    if tall or kind in ("apartments", "hotel", "office", "hospital", "dormitory"):
        top = float(np.clip(high if high > 7 else floors * 3.2, 9.0, 60.0))
        paint = pick(BRICK[:3] + CONCRETE + SIDING[:2])
        flat_roofed(mesh, shape, top, paint, OFFICE, roof, seed, number, 0.8, True)
        return "office"
    if area > 2500 and kind not in ("school", "church", "retail", "commercial"):
        # one white roof beside the next still differs in age and dirt
        roof = np.clip(roof * random.uniform(0.84, 1.04) * np.array((1.0, 1.0, random.uniform(0.94, 1.02))), 0.1, 0.93)
        top = float(np.clip(high, 6.0, 14.0))
        metal = random.random() < 0.55
        flat_roofed(mesh, shape, top, pick(SHEET if metal else CONCRETE), RIBBED if metal else PANEL, roof, seed, number, 0.4, False)
        # roof lights and a few units in rows along the long side
        middle, way = frame(shape)
        side = np.array([-way[1], way[0]])
        room = shape.buffer(-5.0)
        for u in np.arange(-150, 151, 22.0):
            for v in np.arange(-105, 106, 18.0):
                p = middle + way * u + side * v
                if not room.is_empty and shapely.contains_xy(room, p[0], p[1]):
                    if random.random() < 0.12:
                        box(mesh, p, way, 2.8, 2.0, top, top + 1.2, np.array((0.6, 0.62, 0.64)), PLAIN, seed, number)
                    elif random.random() < 0.55:
                        light = [p + way * a + side * b for a, b in ((-1.6, -0.9), (1.6, -0.9), (1.6, 0.9), (-1.6, 0.9))]
                        dome = np.array((0.86, 0.88, 0.9) if roof.mean() < 0.65 else (0.38, 0.42, 0.48))
                        mesh.face([(*q, top + 0.15) for q in light], [tuple(q) for q in light], dome, PLAIN, (0.0, seed), number)
        return "warehouse"
    front = kind in ("retail", "commercial", "industrial") or random.random() < 0.6
    top = float(np.clip(high, 4.2, 9.0))
    flat_roofed(mesh, shape, top, pick(BRICK + CONCRETE + SIDING[1:3]), SHOP if front else PANEL, roof, seed, number, 0.9, True)
    return "shop" if front else "flat block"


def main():
    table = pq.read_table(SOURCE, columns=["geometry", "height", "num_floors", "class", "is_underground"]).to_pydict()
    shapes = shapely.from_wkb(table["geometry"])
    there = Transformer.from_crs("EPSG:4326", PROJECTION, always_xy=True)
    shapes = shapely.transform(shapes, lambda p: np.column_stack(there.transform(p[:, 0], p[:, 1])))
    old = json.loads((REPO / "data" / "airport" / "buildings.json").read_text())["items"]
    taken = shapely.STRtree([shapely.make_valid(shapely.Polygon(np.array(i["points"]).reshape(-1, 2))) for i in old])
    centres = shapely.get_coordinates(shapely.centroid(shapes))
    inside = np.max(np.abs(centres), axis=1) < REACH
    inside[taken.query(shapes, predicate="intersects")[0]] = False
    say("read", len(shapes), "buildings,", int(inside.sum()), "in the ring")

    photo = Photo()
    meshes, outlines, floors_at, feet, counts = {}, [], [], [], {}
    number = 0
    for i in np.flatnonzero(inside):
        if table["is_underground"][i]:
            continue
        shape = shapes[i]
        if shape.geom_type != "Polygon":
            shape = max(shape.geoms, key=lambda g: g.area)
        shape = shape.simplify(0.5)
        if shape.geom_type != "Polygon" or shape.area < 14 or not shape.is_valid:
            continue
        kind, high, floors = table["class"][i], table["height"][i], table["num_floors"][i] or 0
        if high is None:
            usual = 9.0 if shape.area > 2500 else 6.0 if shape.area > 350 else 5.0
            high = floors * 3.2 if floors else usual * random.uniform(0.8, 1.25)
        key = tuple(int(v) for v in np.floor(centres[i] / TILE))
        name = building(meshes, key, shape, kind, float(high), floors, photo.roof(shape), number)
        counts[name] = counts.get(name, 0) + 1
        ring = np.array(shape.exterior.coords)[:-1]
        outlines.append(ring.astype(np.float32))
        feet.append(np.vstack([ring, centres[i]]))
        number += 1
        if number % 10000 == 0:
            say(number, "built")

    say("ground")
    levels = Ground(GROUND).at(np.vstack(feet))
    ends = np.cumsum([len(f) for f in feet])
    starts = np.r_[0, ends[:-1]]
    lowest = np.array([levels[a:b].min() for a, b in zip(starts, ends)])
    floor = np.array([np.median(levels[a:b]) for a, b in zip(starts, ends)])

    out = REPO / "assets" / "city"
    out.mkdir(parents=True, exist_ok=True)
    blob, tiles, triangles = bytearray(), [], 0
    for (column, row, big), mesh in sorted(meshes.items()):
        if not mesh.idx:
            continue
        pos = np.array(mesh.pos, np.float32)
        owner = np.array(mesh.building)
        below = np.array(mesh.below)
        uv = np.array(mesh.uv, np.float32)
        pos[:, 1] += np.where(below, lowest[owner] - 1.5, floor[owner])
        uv[:, 1] = np.where(below, lowest[owner] - 1.5 - floor[owner], uv[:, 1])
        middle = np.array(((column + 0.5) * TILE, 0.0, -(row + 0.5) * TILE), np.float32)
        # rounded values pack far better
        arrays = [np.round((pos - middle) * 32) / 32, np.round(np.array(mesh.nor) * 128) / 128, np.round(uv * 16) / 16,
                  np.round(np.array(mesh.uv2) * 64) / 64]
        raw = b"".join(a.astype("<f4").tobytes() for a in arrays)
        raw += np.array(mesh.col, np.uint8).tobytes() + np.array(mesh.idx, "<u4").tobytes()
        packed = pa.Codec("zstd", compression_level=12).compress(raw, asbytes=True)
        low, high = pos.min(0) - middle, pos.max(0) - middle
        tiles.append([float(middle[0]), float(middle[2]), big, len(pos), len(mesh.idx), len(blob), len(packed),
                      float(low[1]), float(high[1])])
        blob += packed
        triangles += len(mesh.idx) // 3
    (out / "city.bin").write_bytes(blob)
    about = {"size": TILE, "columns": "middle x, middle z, large, vertices, indices, first byte, bytes, lowest, highest", "tiles": tiles}
    (out / "city.json").write_text(json.dumps(about, separators=(",", ":")) + "\n")
    np.savez_compressed(out / "outlines.npz", points=np.vstack(outlines), counts=np.array([len(o) for o in outlines], np.int32))
    say(number, "buildings", counts)
    say(triangles, "triangles,", len(tiles), "meshes,", round(len(blob) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
