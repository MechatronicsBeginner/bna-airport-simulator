"""Finds the real edges of BNA's pavement in the aerial photo and makes the drawn ground from them.

Run after build_photo.py, build_height.py, build_canopy.py and build_bridges.py: python build_surfaces.py GROUND_FOLDER REPOSITORY [outline photo map mesh markings fixtures]
"outline" must run first, and "mesh" before "markings". The rest can run at the same time.
Writes into GROUND_FOLDER:
  photo_near.jpg   the photo without painted lines, parked aircraft and their shadows on the pavement
  ground.png       one pixel a metre. Red: distance to the pavement edge, 0.1 m a step, over 128 is inside. Green: height of trees, 0.2 m a step
  pavement.json    outlines of all pavement
  pavement.glb     the pavement as a mesh on the measured heights
  runway_heights.tsv  the same runway surfaces for the wheels, copied to data/airport
  markings.glb     painted lines, cut so that they lie exactly on that mesh
  fixtures.tsv     places of runway and taxiway lights
"""
import json
import sys
import time

import mapbox_earcut
import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union
from skimage import measure

sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/hangar")
import meshes  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO = sys.argv[1], sys.argv[2]
STAGES = sys.argv[3:] or ["outline", "photo", "map", "mesh", "markings", "fixtures"]
WEST, NORTH, SIZE = -3040.0, 2740.0, 6080.0
# only the airfield is searched for pavement: east from, east to, north from, north to
FIELD = (-1750.0, 1950.0, -2650.0, 2150.0)
RAISE = 0.03
CELL = 10.0
start = time.time()


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


def rows(name):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/airport/{name}.tsv") if not line.startswith("#")]
    return [dict(zip(lines[0], line)) for line in lines[1:]]


def items(name):
    return json.load(open(f"{REPO}/data/airport/{name}.json"))["items"]


def ring(item):
    return np.array(item["points"]).reshape(-1, 2)


def runways():
    """Each runway once: its two ends and the unit vector along it."""
    ends = {r["end"]: np.array([float(r["east [m]"]), float(r["north [m]"])]) for r in rows("runways")}
    pairs = {tuple(sorted((r["end"], r["opposite"]))) for r in rows("runways")}
    return {"/".join(p): (ends[p[0]], ends[p[1]]) for p in sorted(pairs)}


def lab(picture):
    table = np.arange(256) / 255.0
    table = np.where(table <= 0.04045, table / 12.92, ((table + 0.055) / 1.055) ** 2.4).astype(np.float32)
    matrix = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32) / np.array([[0.95], [1.0], [1.089]], np.float32)
    f = np.cbrt(np.maximum(table[picture] @ matrix.T, 1e-4))
    return 116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])


SCALE = 10240 / SIZE
left, right = (int((e - WEST) * SCALE) for e in FIELD[:2])
top, bottom = (int((NORTH - n) * SCALE) for n in (FIELD[3], FIELD[2]))


def draw(shapes, size=None):
    """Shapes in metres to a mask over the airfield window."""
    size = size or (bottom - top, right - left)
    out = Image.new("L", (size[1], size[0]))
    pen = ImageDraw.Draw(out)
    for shape in shapes:
        for part in getattr(shape, "geoms", [shape]):
            pen.polygon([((e - WEST) * SCALE - left, (NORTH - n) * SCALE - top) for e, n in part.exterior.coords], fill=1)
            for hole in part.interiors:
                pen.polygon([((e - WEST) * SCALE - left, (NORTH - n) * SCALE - top) for e, n in hole.coords], fill=0)
    return np.asarray(out).astype(bool)


def paving():
    """The outlines that the first stage wrote."""
    return [Polygon(ring(p), [np.array(h).reshape(-1, 2) for h in p["holes"]]) for p in json.load(open(f"{GROUND}/pavement.json"))["items"]]


def make_outline():
    photo = np.asarray(Image.open(f"{GROUND}/near.jpg"))
    light, red, yellow = lab(photo[top:bottom, left:right])
    strips = [LineString([a, b]).buffer(22.86, cap_style="flat") for a, b in runways().values()]
    aprons = [Polygon(ring(a)).buffer(0) for a in items("aprons")]
    taxiways = [LineString(ring(t)) for t in items("taxiways")]
    near_paving = draw([unary_union([s.buffer(14, join_style="mitre") for s in strips] + [LineString([a, b]).buffer(24, cap_style="square").union(LineString([a - (b - a) / np.hypot(*(b - a)) * 125, b + (b - a) / np.hypot(*(b - a)) * 125]).buffer(24, cap_style="flat")) for a, b in runways().values()]
                                    + [a.buffer(18) for a in aprons] + [t.buffer(42) for t in taxiways])])
    always = draw(strips + [a.buffer(-4) for a in aprons] + [t.buffer(6) for t in taxiways])
    grey = nd.gaussian_filter(yellow, 0.8) < 7.6
    # sealed shoulders are dark and bluish, shaded bushes are dark and brownish
    grey &= (nd.gaussian_filter(light, 1.0) > 50) | (nd.gaussian_filter(yellow, 1.0) < 1.5)
    mask = (grey & near_paving) | always
    mask = nd.binary_closing(mask, np.ones((3, 3)), iterations=3)
    mask = nd.binary_opening(mask, np.ones((3, 3)), iterations=3)
    # holes and specks smaller than 300 square metres are signs, lights and shadows, not lawns
    small = int(300 * SCALE * SCALE)
    for value in (False, True):
        labels, count = nd.label(mask == value)
        sizes = np.bincount(labels.ravel(), minlength=count + 1)
        sizes[0] = small
        mask[(sizes < small)[labels]] = not value
    say("mask", f"{mask.sum() / SCALE ** 2 / 1e6:.2f} square km")

    # outlines at half strength of the softened mask, which puts them between pixels
    field = nd.gaussian_filter(mask.astype(np.float32), 1.6)
    field[[0, -1]] = 0
    field[:, [0, -1]] = 0
    loops = []
    for loop in measure.find_contours(field, 0.5):
        if len(loop) > 20:
            loops.append(np.c_[(loop[:, 1] + 0.5 + left) / SCALE + WEST, NORTH - (loop[:, 0] + 0.5 + top) / SCALE])
    shapes = [Polygon(q).buffer(0) for q in loops]
    shapes = sorted((s for s in shapes if s.area > 60), key=lambda s: -s.area)
    area = Polygon()
    for shape in shapes:
        # loops lie inside each other: lawns inside pavement, pavement inside lawns
        area = area.symmetric_difference(shape)
    area = unary_union([area.simplify(0.16)] + [s.buffer(0.3, join_style="mitre") for s in strips]).buffer(0)
    parts = [p for p in getattr(area, "geoms", [area]) if p.area > 400]
    json.dump({"about": "Outlines of BNA's pavement, traced from USGS aerial photos. Made by tools/ground/build_surfaces.py; do not edit.",
               "items": [{"id": f"p{i + 1:03d}", "points": [round(v, 2) for q in p.exterior.coords[:-1] for v in q], "holes": [[round(v, 2) for q in h.coords[:-1] for v in q] for h in p.interiors]} for i, p in enumerate(parts)]},
              open(f"{GROUND}/pavement.json", "w"), separators=(",", ":"))
    say("outlines", len(parts), "pieces", sum(len(p.interiors) for p in parts), "lawns", f"{sum(p.area for p in parts) / 1e6:.2f} square km")


def clean_photo():
    # photo without paint, parked aircraft and their shadows
    photo = np.asarray(Image.open(f"{GROUND}/near.jpg")).copy()
    view = photo[top:bottom, left:right]
    light, red, yellow = lab(view)
    mask = draw(paving())
    quarter = 4
    h, w = (view.shape[0] // quarter * quarter, view.shape[1] // quarter * quarter)
    inside = nd.binary_erosion(mask, iterations=2)
    weights = inside[:h, :w].reshape(h // quarter, quarter, w // quarter, quarter).mean((1, 3))
    base = []
    for k in range(3):
        small_view = (view[:h, :w, k] * inside[:h, :w]).reshape(h // quarter, quarter, w // quarter, quarter).mean((1, 3)) / np.maximum(weights, 1e-3)
        filled = np.where(weights > 0.5, small_view, np.nan)
        index = nd.distance_transform_edt(np.isnan(filled), return_distances=False, return_indices=True)
        base.append(nd.median_filter(filled[tuple(index)], size=13))
    base = np.stack(base, -1)
    full = np.stack([nd.zoom(base[..., k], quarter, order=1) for k in range(3)], -1)
    full = np.pad(full, ((0, view.shape[0] - h), (0, view.shape[1] - w), (0, 0)), mode="edge")
    base_light, base_red, base_yellow = lab(np.clip(full, 0, 255).astype(np.uint8))
    on_runway = draw([LineString([a, b]).buffer(15, cap_style="flat") for a, b in runways().values()])
    bright, dark = light - base_light, base_light - light
    odd = (bright > 5.5) | ((dark > 7) & ~on_runway) | (np.abs(red - base_red) > 5) | (yellow - base_yellow > 4)
    odd = nd.binary_dilation(odd & inside, iterations=2)
    blend = np.clip(nd.gaussian_filter(odd.astype(np.float32), 1.2) * 1.6, 0, 1)[..., None]
    # on the runways the dark rubber must stay, so paint there takes the colour of what lies beside it
    rubber = np.stack([nd.grey_opening(nd.median_filter(view[..., k], 3), size=(21, 21)) for k in range(3)], -1).astype(np.float32)
    replacement = np.where(on_runway[..., None], rubber + 6, full)
    # the threshold bars are too dense for that: take the bare strip between bars and numbers
    for end in rows("runways"):
        heading, shift = np.radians(float(end["heading [deg]"])), float(end["displaced [m]"])
        ahead = np.array([np.sin(heading), np.cos(heading)])
        first = np.array([float(end["east [m]"]), float(end["north [m]"])]) + ahead * shift
        bare = draw([LineString([first + ahead * 54.5, first + ahead * 62]).buffer(20, cap_style="flat")])
        bars = draw([LineString([first - ahead * 2, first + ahead * 54.5]).buffer(23.5, cap_style="flat")])
        replacement[bars] = np.median(view[bare], axis=0)
        blend[bars] = 1.0
    grain = nd.gaussian_filter(np.random.default_rng(1).normal(0, 1, view.shape[:2]), 0.7)[..., None] * 3.0
    view[:] = np.clip(view * (1 - blend) + (replacement + grain) * blend, 0, 255).astype(np.uint8)
    Image.fromarray(photo).save(f"{GROUND}/photo_near.jpg", quality=92)
    say("clean photo", f"{blend.mean():.1%} repainted")


def make_map():
    # distance to the edge and tree heights at one pixel a metre
    n = int(SIZE)
    canvas = Image.new("L", (n * 2, n * 2))
    pen = ImageDraw.Draw(canvas)
    for part in paving():
        pen.polygon([((e - WEST) * 2, (NORTH - y) * 2) for e, y in part.exterior.coords], fill=1)
    for part in paving():
        for hole in part.interiors:
            pen.polygon([((e - WEST) * 2, (NORTH - y) * 2) for e, y in hole.coords], fill=0)
    paved = np.asarray(canvas).astype(bool)
    window = slice(int((NORTH - FIELD[3]) * 2), int((NORTH - FIELD[2]) * 2)), slice(int((FIELD[0] - WEST) * 2), int((FIELD[1] - WEST) * 2))
    distance = np.full((n * 2, n * 2), -20.0, np.float32)
    distance[window] = (nd.distance_transform_edt(paved[window]) - nd.distance_transform_edt(~paved[window])) / 2
    distance = distance.reshape(n, 2, n, 2).mean((1, 3))
    trees = np.fromfile(f"{GROUND}/canopy_near.r8", np.uint8).reshape(n, n)
    trees = np.where(distance > -4, 0, trees)
    Image.fromarray(np.stack([np.clip(128 + distance * 10, 0, 255), np.clip(trees * 5.0, 0, 255), np.zeros((n, n))], -1).astype(np.uint8)).save(f"{GROUND}/ground.png")
    say("ground map")


GRID = json.load(open(f"{GROUND}/height_near.json"))
HEIGHTS = np.fromfile(f"{GROUND}/height_drive.r16", "<u2").reshape(GRID["count"], -1) * GRID["scale"] + GRID["offset"]


def height(points):
    return nd.map_coordinates(HEIGHTS, [(GRID["north"] - points[:, 1]) / GRID["step"], (points[:, 0] - GRID["west"]) / GRID["step"]], order=1)


class Strip:
    """A runway surface: its own mesh, straight along the runway, with the crown in the middle."""
    ACROSS = np.array([-22.86, -19.5, -13.0, -6.5, 0.0, 6.5, 13.0, 19.5, 22.86])

    def __init__(self, name, first, second):
        self.name, self.first = name, first
        self.length = np.hypot(*(second - first))
        self.ahead = (second - first) / self.length
        self.right = np.array([self.ahead[1], -self.ahead[0]])
        self.along = np.linspace(0, self.length, int(round(self.length / 10)) + 1)
        fine = np.arange(-60, self.length + 60, 2.0)
        lanes = []
        for x in self.ACROSS:
            line = height(self.place(fine, np.full(len(fine), x * 0.99)))
            # the laser scan scatters by a few centimetres, the real surface does not
            lanes.append(np.interp(self.along, fine, nd.gaussian_filter1d(line, 8.0)))
        lanes = np.array(lanes)
        self.up = (lanes + lanes[::-1]) / 2 + nd.gaussian_filter1d((lanes - lanes[::-1]) / 2, 6.0, axis=1)
        self.outline = Polygon([self.place(a, x) for a, x in ((0, -22.86), (self.length, -22.86), (self.length, 22.86), (0, 22.86))])

    def place(self, along, across):
        return self.first + np.multiply.outer(along, self.ahead) + np.multiply.outer(across, self.right)

    def at(self, along, across):
        """Heights between the measured rows and lanes."""
        row = np.clip(along / self.along[1], 0, len(self.along) - 1)
        return nd.map_coordinates(self.up, [np.interp(across, self.ACROSS, np.arange(len(self.ACROSS))), row], order=1)

    def meet(self, first):
        """Where this runway crosses `first`, it takes over that surface and comes back to its own within 60 m."""
        grid_a, grid_x = np.meshgrid(self.along, self.ACROSS, indexing="ij")
        spots = self.place(grid_a.ravel(), grid_x.ravel()) - first.first
        along, across = spots @ first.ahead, spots @ first.right
        near_a, near_x = np.clip(along, 0, first.length), np.clip(across, first.ACROSS[0], first.ACROSS[-1])
        away = np.hypot(along - near_a, across - near_x)
        edge = first.place(np.zeros(1), np.zeros(1)) + near_a[:, None] * first.ahead + near_x[:, None] * first.right - self.first
        gap = first.at(near_a, near_x) - self.at(edge @ self.ahead, np.clip(edge @ self.right, self.ACROSS[0], self.ACROSS[-1]))
        fade = np.clip(1 - away / 60, 0, 1)
        # inside the crossing it lies a little lower, so that only one of the two surfaces shows
        under = np.where(away == 0, np.minimum(0.03, 0.01 * (first.ACROSS[-1] - np.abs(across))), 0)
        self.up = self.up + (fade * fade * (3 - 2 * fade) * gap - under).reshape(grid_a.shape).T

    def mesh(self):
        grid_a, grid_x = np.meshgrid(self.along, self.ACROSS, indexing="ij")
        flat = self.place(grid_a.ravel(), grid_x.ravel())
        # the photo is soft at the edges, so the outer lanes repeat what lies further in
        inner = np.clip(grid_x, -21.3, 21.3).ravel()
        faces = quads(*grid_a.shape)
        slope_a = np.gradient(self.up.T, self.along, axis=0).ravel()
        slope_x = np.gradient(self.up.T, self.ACROSS, axis=1).ravel()
        slope = np.multiply.outer(slope_a, self.ahead) + np.multiply.outer(slope_x, self.right)
        return flat, self.up.T.ravel() + RAISE + 0.01, faces, slope, self.place(grid_a.ravel(), inner)


def quads(rows_count, columns):
    corner = (np.arange(rows_count - 1)[:, None] * columns + np.arange(columns - 1)).ravel()
    return np.vstack([np.c_[corner, corner + columns, corner + 1], np.c_[corner + 1, corner + columns, corner + columns + 1]])


def upward(flat, faces):
    """All faces turned so that they are seen from above."""
    a, b, c = flat[faces[:, 0]], flat[faces[:, 1]], flat[faces[:, 2]]
    turned = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) < 0
    faces = faces.copy()
    faces[turned] = faces[turned][:, ::-1]
    return faces


def cut(shape):
    """Triangles of a flat shape with holes."""
    corners, ends = np.array(shape.exterior.coords[:-1]), [len(shape.exterior.coords) - 1]
    for hole in shape.interiors:
        corners = np.vstack([corners, np.array(hole.coords[:-1])])
        ends.append(len(corners))
    return corners, mapbox_earcut.triangulate_float64(corners, np.array(ends, np.uint32)).reshape(-1, 3)


def polygons(shape):
    return [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "Polygon" and g.area > 1e-3]


def body(flat, up):
    """Ground coordinates to the axes that the mesh kit expects."""
    return np.c_[-flat[:, 1], up, -flat[:, 0]]


def tile_of(points):
    return int(np.floor(points[:, 0].mean() / 500)), int(np.floor(points[:, 1].mean() / 500))


def make_mesh():
    # the runway with the instrument approaches keeps its shape at the crossing
    strips = sorted((Strip(name, a, b) for name, (a, b) in runways().items()), key=lambda s: s.name != "20R/2L")
    for k, strip in enumerate(strips):
        for first in strips[:k]:
            if strip.outline.intersects(first.outline):
                strip.meet(first)
    model, surface = [], []
    taken = Polygon()
    for strip in strips:
        flat, up, faces, slope, seen = strip.mesh()
        faces = upward(flat, faces)
        # where two runways cross, the first one keeps the crossing
        middle = shapely.points(flat[faces].mean(1))
        faces = faces[~shapely.contains(taken.buffer(-6), middle)] if not taken.is_empty else faces
        taken = taken.union(strip.outline)
        normal = np.c_[slope[:, 1], np.ones(len(flat)), slope[:, 0]]
        part = meshes.Part("runway_" + strip.name.replace("/", "_"), (-(strip.first[1]), 0, -(strip.first[0])))
        part.add("runway", body(flat, up), faces, uv=seen, normals=normal / np.linalg.norm(normal, axis=1)[:, None])
        model.append(part)
        surface.append((flat, up, faces))
    with open(f"{GROUND}/runway_heights.tsv", "w") as file:
        file.write("# Runway surfaces as drawn, metres above 599 ft: rows from the named end, columns by metres right of the centre line.\n")
        file.write("# Made by tools/ground/build_surfaces.py; do not edit. Where two runways cross, the first one in this table counts.\n")
        file.write("\t".join(["from", "along [m]"] + [f"{x:.2f} [m]" for x in Strip.ACROSS]) + "\n")
        for strip in strips:
            for along, lanes in zip(strip.along, strip.up.T + RAISE + 0.01):
                file.write("\t".join([strip.name.split("/")[0], f"{along:.3f}"] + [f"{z:.3f}" for z in lanes]) + "\n")
    openings = [Polygon(p) for p in json.load(open(f"{GROUND}/openings.json"))]
    rest = unary_union(paving()).difference(unary_union([s.outline.buffer(-0.6, join_style="mitre") for s in strips] + openings))
    cells = []
    for part in polygons(rest):
        e0, n0, e1, n1 = part.bounds
        ee, nn = (q.ravel() for q in np.meshgrid(np.arange(np.floor(e0 / CELL), np.ceil(e1 / CELL)) * CELL, np.arange(np.floor(n0 / CELL), np.ceil(n1 / CELL)) * CELL))
        squares = shapely.box(ee, nn, ee + CELL, nn + CELL)
        shapely.prepare(part)
        whole = shapely.contains_properly(part, squares)
        edge = ~whole & shapely.intersects(part, squares)
        cells += list(squares[whole]) + [g for piece in shapely.intersection(part, squares[edge]) for g in polygons(piece)]
    tiles = {}
    for cell in cells:
        corners, faces = cut(cell)
        points, triangles = tiles.setdefault(tile_of(corners), ([], []))
        triangles.append((faces, len(corners)))
        points.append(corners)
    for (i, j), (points, triangles) in sorted(tiles.items()):
        flat, starts = np.vstack(points), np.cumsum([0] + [n for _, n in triangles])
        faces = np.vstack([f + s for (f, _), s in zip(triangles, starts)])
        flat, back = np.unique(np.round(flat, 4), axis=0, return_inverse=True)
        faces = back.ravel()[faces]
        faces = upward(flat, faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])])
        up = height(flat) + RAISE
        slope = np.c_[height(flat + [2, 0]) - height(flat - [2, 0]), height(flat + [0, 2]) - height(flat - [0, 2])] / 4
        normal = np.c_[slope[:, 1], np.ones(len(flat)), slope[:, 0]]
        part = meshes.Part(f"pavement_{i}_{j}", (-(j + 0.5) * 500, 0, -(i + 0.5) * 500))
        part.add("pavement", body(flat, up), faces, uv=flat, normals=normal / np.linalg.norm(normal, axis=1)[:, None])
        model.append(part)
        surface.append((flat, up, faces))
    count = meshes.write_glb(f"{GROUND}/pavement.glb", model, {})
    corners = np.concatenate([np.c_[flat, up][faces] for flat, up, faces in surface])
    np.save(f"{GROUND}/pavement_triangles.npy", corners.astype(np.float32))
    say("mesh", len(model), "parts", count, "triangles")


# painted lines, sizes from FAA AC 150/5340-1M, checked against the aerial photo of 20R
FOOT = 0.3048
GLYPHS = {  # middle lines of the figures on a field of 20 x 60 ft, drawn with a 5 ft brush
    "0": [[(2.5, 10), (2.5, 50), (4.2, 54.5), (8, 57.5), (12, 57.5), (15.8, 54.5), (17.5, 50), (17.5, 10), (15.8, 5.5), (12, 2.5), (8, 2.5), (4.2, 5.5), (2.5, 10)]],
    "1": [[(10, 0), (10, 60)], [(10, 57.5), (4, 48)]],
    "2": [[(2.5, 44), (2.5, 49), (4.2, 54.5), (8, 57.5), (12, 57.5), (15.8, 54.5), (17.5, 49), (17.5, 42), (15.5, 35), (4.5, 14), (2.5, 7), (2.5, 2.5), (20, 2.5)]],
    "3": [[(2.5, 46), (2.5, 50), (4.2, 54.5), (8, 57.5), (12, 57.5), (15.8, 54.5), (17.5, 50), (17.5, 40), (15.5, 34.5), (12, 32), (8, 32)], [(12, 32), (15.5, 29.5), (17.5, 24), (17.5, 10), (15.8, 5.5), (12, 2.5), (8, 2.5), (4.2, 5.5), (2.5, 10), (2.5, 14)]],
    "L": [[(2.5, 60), (2.5, 2.5), (20, 2.5)]],
    "R": [[(2.5, 0), (2.5, 57.5), (12, 57.5), (15.8, 55), (17.5, 50), (17.5, 38), (15.8, 33), (12, 30.5), (2.5, 30.5)], [(9, 30.5), (17.5, 0)]],
    "C": [[(17.5, 44), (17.5, 50), (15.8, 54.5), (12, 57.5), (8, 57.5), (4.2, 54.5), (2.5, 50), (2.5, 10), (4.2, 5.5), (8, 2.5), (12, 2.5), (15.8, 5.5), (17.5, 10), (17.5, 16)]],
}


def runway_paint(end, opposite, length):
    """White paint of one landing direction, as shapes in metres: along the landing direction and to the right of the middle."""
    f = FOOT
    bar = lambda a, x, long, wide: box_at(a * f, x * f, long * f, wide * f)  # noqa: E731
    white = [bar(0, -75, 10, 150)]
    for k in range(6):
        for side in (-1, 1):
            x = 5.75 + k * 11.5
            white.append(bar(20, x if side > 0 else -x - 5.75, 150, 5.75))
    along = 170 + 40
    digits = "".join(c for c in end if c.isdigit()).lstrip("0")
    letter = "".join(c for c in end if c.isalpha())
    for text in ([letter] if letter else []) + [digits]:
        wide = len(text) * 20 + (len(text) - 1) * 15
        for k, sign in enumerate(text):
            for stroke in GLYPHS[sign]:
                shape = LineString([((along + y) * f, (x - wide / 2 + k * 35) * f) for x, y in stroke]).buffer(2.5 * f, cap_style="flat", join_style="round")
                white.append(shape.intersection(bar(along, -wide / 2 + k * 35, 60, 20)))
        along += 80
    first = along - 20 + 40
    middle = length / f / 2
    for start_at, bars in ((520, 3), (1020, 0), (1520, 2), (2020, 2), (2520, 1), (3020, 1)):
        # nothing is painted within 900 ft of the middle of the runway
        if start_at + 75 > middle - 900 and bars:
            continue
        for side in (-1, 1):
            if bars == 0:
                white.append(bar(start_at, 36 if side > 0 else -66, 150, 30))
            for k in range(bars):
                x = 36 + k * 11
                white.append(bar(start_at, x if side > 0 else -x - 6, 75, 6))
    return white, first * f


def box_at(along, across, long, wide):
    return shapely.box(along, across, along + long, across + wide)


HOLD = 86.5  # metres from the middle of the runway to the hold lines, measured in the photo of 2L/20R


def hold_lines():
    """Where taxiways meet a runway: the line across the taxiway, and the side (1 or -1) on which the runway lies."""
    area = unary_union(paving())
    found = []
    for a, b in runways().values():
        length = np.hypot(*(b - a))
        ahead = (b - a) / length
        right = np.array([ahead[1], -ahead[0]])
        inner = LineString([a, b]).buffer(35, cap_style="flat")
        for side in (-1, 1):
            wait = LineString([a + right * side * HOLD - ahead * 60, b + right * side * HOLD + ahead * 60])
            for taxiway in items("taxiways"):
                line = LineString(ring(taxiway))
                if not line.intersects(inner):
                    continue
                for hit in getattr(line.intersection(wait), "geoms", [line.intersection(wait)]):
                    if hit.geom_type != "Point" or any(hit.distance(f[1]) < 25 for f in found):
                        continue
                    d = line.project(hit)
                    p, q = (np.array(line.interpolate(np.clip(d + k, 0, line.length)).coords[0]) for k in (-2, 2))
                    along = (q - p) / np.hypot(*(q - p))
                    over = np.array([along[1], -along[0]])
                    middle = np.array(hit.coords[0])
                    cut_line = LineString([middle - over * 45, middle + over * 45]).intersection(area)
                    piece = min(getattr(cut_line, "geoms", [cut_line]), key=lambda g: g.distance(hit))
                    if not 14 < piece.length < 75:
                        continue
                    ends = np.array(piece.coords)
                    normal = np.array([-(ends[-1] - ends[0])[1], (ends[-1] - ends[0])[0]])
                    to_runway = 1 if normal @ (-right * side) > 0 else -1
                    found.append((to_runway, LineString([ends[0], ends[-1]])))
    return found


def make_fixtures():
    """Places of lights: one row each with kind, east, north and heading in degrees."""
    out = []
    strips = [LineString([a, b]).buffer(24, cap_style="square") for a, b in runways().values()]
    for name, (a, b) in runways().items():
        length = np.hypot(*(b - a))
        ahead = (b - a) / length
        right = np.array([ahead[1], -ahead[0]])
        heading = np.degrees(np.arctan2(*ahead)) % 360
        count = int(round(length / 60.0))
        others = [s for s, n in zip(strips, runways()) if n != name]
        for k in range(count + 1):
            for side in (-1, 1):
                spot = a + ahead * length * k / count + right * side * 26.4
                if not any(o.contains(shapely.Point(spot)) for o in others):
                    out.append(("runway", spot, heading))
    area = unary_union(paving())
    lit = unary_union([LineString(ring(t)).buffer(34) for t in items("taxiways")])
    dark = unary_union([LineString([a, b]).buffer(37, cap_style="flat") for a, b in runways().values()])
    for part in polygons(area.buffer(-2.0)):
        for edge in [part.exterior, *part.interiors]:
            for d in np.arange(10, edge.length, 38.0):
                spot = edge.interpolate(d)
                if lit.contains(spot) and not dark.contains(spot):
                    out.append(("taxiway", np.array(spot.coords[0]), 0.0))
    with open(f"{GROUND}/fixtures.tsv", "w") as file:
        file.write("# Lights beside runways and taxiways. Made by tools/ground/build_surfaces.py; do not edit.\n")
        file.write("kind\teast [m]\tnorth [m]\theading [deg]\n")
        for kind, spot, heading in out:
            file.write(f"{kind}\t{spot[0]:.2f}\t{spot[1]:.2f}\t{heading:.1f}\n")
    say("fixtures", len(out))


def make_markings():
    triangles = np.load(f"{GROUND}/pavement_triangles.npy").astype(float)
    tree = shapely.STRtree(shapely.polygons(triangles[..., :2]))
    paint = {"white": [], "yellow": [], "black": []}
    info = {r["end"]: r for r in rows("runways")}
    crossing = Polygon()
    for name, (a, b) in runways().items():
        length = np.hypot(*(b - a))
        for end, first, second in ((name.split("/")[0], a, b), (name.split("/")[1], b, a)):
            ahead = (second - first) / length
            right = np.array([ahead[1], -ahead[0]])
            shift = float(info[end]["displaced [m]"])
            away = float(info[info[end]["opposite"]]["displaced [m]"])

            def put(shape, shift=shift, first=first, ahead=ahead, right=right):
                q = first + ahead * shift
                return shapely.transform(shape, lambda p: q + np.multiply.outer(p[:, 0], ahead) + np.multiply.outer(p[:, 1], right))
            usable = length - shift - away
            white, start_middle = runway_paint(end, info[end]["opposite"], usable)
            paint["white"] += [put(w).difference(crossing) for w in white]
            if end == name.split("/")[0]:
                stop = usable - runway_paint(info[end]["opposite"], end, usable)[1]
                count = int((stop - start_middle + 24.384) // 60.96)
                spare = (stop - start_middle - count * 60.96 + 24.384) / max(count - 1, 1)
                for k in range(count):
                    paint["white"].append(put(box_at(start_middle + k * (60.96 + spare), -0.4572, 36.576, 0.9144)).difference(crossing))
                for x in (-22.86, 22.86 - 0.9144):
                    paint["white"].append(put(box_at(0, x, usable, 0.9144)).difference(crossing))
            if shift < 1:
                # chevrons on the blast pad before the threshold
                for k in range(3):
                    tip = -4 - k * 15.24
                    for side in (-1, 1):
                        line = LineString([(tip, 0), (tip - 21, side * 21)]).buffer(0.4572, cap_style="flat")
                        paint["yellow"].append(put(line.intersection(shapely.box(-46, -22, -1, 22))))
        crossing = crossing.union(LineString([a, b]).buffer(22.86, cap_style="flat"))
    all_paving = unary_union(paving())
    for taxiway in items("taxiways"):
        line = LineString(ring(taxiway))
        paint["yellow"].append(line.buffer(0.15, cap_style="flat").intersection(all_paving).difference(crossing))
        paint["black"].append(line.buffer(0.30, cap_style="flat").intersection(all_paving).difference(crossing))
    for line, across in hold_lines():
        field = across.buffer(1.4, cap_style="flat").intersection(all_paving)
        paint["black"].append(field)
        ahead = np.array(across.coords[1]) - np.array(across.coords[0])
        ahead = ahead / np.hypot(*ahead)
        towards = line * np.array([-ahead[1], ahead[0]])
        # two solid lines on the side where aircraft wait, two broken ones on the runway side
        for k in range(4):
            shift = (-0.9144 + k * 0.6096) * towards
            stroke = shapely.transform(across, lambda q, shift=shift: q + shift)
            if k >= 2:
                stroke = unary_union([LineString([stroke.interpolate(d), stroke.interpolate(min(d + 0.9144, stroke.length))]) for d in np.arange(0, stroke.length, 1.8288)])
            paint["yellow"].append(stroke.buffer(0.1524, cap_style="flat").intersection(field))
    model = []
    for color, lift in (("black", 0.006), ("yellow", 0.010), ("white", 0.010)):
        shape = unary_union([p for q in paint[color] for p in polygons(q)])
        pieces = polygons(shape)
        which, index = tree.query(pieces, predicate="intersects")
        cuts = shapely.intersection(np.array(pieces, dtype=object)[which], tree.geometries[index])
        tiles = {}
        for piece, k in zip(cuts, index):
            a, b, c = triangles[k]
            normal = np.cross(b - a, c - a)
            for part in polygons(piece):
                flat, faces = cut(part)
                if len(faces) == 0:
                    continue
                up = a[2] - ((flat - a[:2]) @ normal[:2]) / normal[2] + lift
                points, all_faces, normals = tiles.setdefault(tile_of(flat), ([], [], []))
                all_faces.append(upward(flat, faces) + sum(len(p) for p in points))
                points.append(np.c_[flat, up])
                normals.append(np.repeat((normal / np.linalg.norm(normal) * np.sign(normal[2]))[None], len(flat), 0))
        for (i, j), (points, all_faces, normals) in sorted(tiles.items()):
            p, n = np.vstack(points), np.vstack(normals)
            part = meshes.Part(f"{color}_{i}_{j}", (-(j + 0.5) * 500, 0, -(i + 0.5) * 500))
            part.add(color, body(p[:, :2], p[:, 2]), np.vstack(all_faces), uv=p[:, :2], normals=np.c_[-n[:, 1], n[:, 2], -n[:, 0]])
            model.append(part)
    say("markings", meshes.write_glb(f"{GROUND}/markings.glb", model, {}), "triangles")


if __name__ == "__main__":
    for stage in STAGES:
        {"outline": make_outline, "photo": clean_photo, "map": make_map, "mesh": make_mesh, "markings": make_markings, "fixtures": make_fixtures}[stage]()
