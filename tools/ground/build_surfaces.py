"""Finds the real edges of BNA's pavement in the aerial photo and makes the drawn ground from them.

Run after build_photo.py, build_height.py, build_canopy.py, build_bridges.py and build_tunnel.py:
python build_surfaces.py GROUND_FOLDER REPOSITORY [outline grade photo map mesh markings fixtures]
Needs shade.npz from build_shade.py, stands.tsv that build_buildings.py wrote on its last run, and rounds.json from tools/vehicles/plan_traffic.py. "outline" must run first, "grade" before "mesh", "photo" before "map", and "mesh" before "markings". The rest can run at the same time.
What the photo of 2021 does not show yet comes from the FAA's chart (chart.json, made by read_chart.py) and from paving.json.
Writes into GROUND_FOLDER:
  photo_paved.jpg  the photo without painted lines, parked aircraft, roofs and their shadows on the pavement, with drips on the stands
  ground.png       one pixel a metre. Red: distance to the pavement edge, 0.1 m a step, over 128 is inside. Green: height of trees, 0.2 m a step.
                   Blue: share of concrete, the rest is asphalt. clean_land.py adds alpha: share of yards and car parks
  pavement.json    outlines of all pavement, and which parts are newer than the photo
  pavement.glb     the pavement as a mesh on the measured heights. UV: place in the photo, UV2: lanes and slabs of the concrete
  height_drive.r16 and assets/ground/height_near.r16  levelled where new pavement was built
  runway_heights.tsv  the same runway surfaces for the wheels, copied to data/airport
  markings.glb     painted lines, cut so that they lie exactly on that mesh
  fixtures.tsv     places of runway and taxiway lights
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import mapbox_earcut
import numpy as np
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from scipy import sparse
from scipy.sparse.linalg import spsolve
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from skimage import measure

sys.path[:0] = [__file__.rsplit("/", 2)[0] + folder for folder in ("/hangar", "/vehicles")]
import bridge_way  # noqa: E402
import meshes  # noqa: E402
import ways  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO = sys.argv[1], sys.argv[2]
STAGES = sys.argv[3:] or ["outline", "grade", "photo", "map", "mesh", "markings", "fixtures"]
WEST, NORTH, SIZE = -3040.0, 2740.0, 6080.0
# only the airfield is searched for pavement: east from, east to, north from, north to
FIELD = (-1750.0, 1950.0, -2650.0, 2150.0)
RAISE = 0.03
CELL = 10.0
SKIRT = 0.8  # metres that the edges of the pavement reach into the ground
LANE, SLAB = 7.62, 6.096  # width and length of the concrete slabs: 25 by 20 ft, measured in the photo on 2R/20L, 13/31 and the terminal ramp
HEADING = 17.6515  # of the lanes, unless paving.json says otherwise
SMALLEST_LAWN = 300.0  # square metres; anything smaller is no lawn
start = time.time()


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


def channels(work, count=3):
    """Does the same work for each colour channel, all at once, and stacks the results."""
    with ThreadPoolExecutor(count) as pool:
        return np.stack(list(pool.map(work, range(count))), -1)


def rows(name):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/airport/{name}.tsv") if not line.startswith("#")]
    return [dict(zip(lines[0], line)) for line in lines[1:]]


def items(name):
    return json.load(open(f"{REPO}/data/airport/{name}.json"))["items"]


def ring(item):
    return np.array(item["points"]).reshape(-1, 2)


def shape_of(item):
    return Polygon(ring(item), [np.array(h).reshape(-1, 2) for h in item.get("holes", [])]).buffer(0)


NOTES = json.load(open(f"{REPO}/tools/ground/paving.json"))


def noted(kind):
    """Shapes from paving.json."""
    return [shape_of(p) for p in NOTES[kind]]


def listed(shape, **more):
    """A polygon as the .json files store it."""
    return {**more, "points": [round(v, 2) for q in shape.exterior.coords[:-1] for v in q], "holes": [[round(v, 2) for q in h.coords[:-1] for v in q] for h in shape.interiors]}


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


def newer(kind=None):
    """Pavement that was built after the photo was taken: all of it, or only "concrete" or "asphalt"."""
    return [shape_of(p) for p in json.load(open(f"{GROUND}/pavement.json"))["newer"] if kind in (None, p["kind"])]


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
    # small holes and specks are signs, lights and shadows
    small = int(SMALLEST_LAWN * SCALE * SCALE)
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
    # the chart is five years younger than the photo, and the search above did not look everywhere
    chart = unary_union([shape_of(p) for p in json.load(open(f"{REPO}/tools/ground/chart.json"))["paving"]]).buffer(0.3)
    window = shapely.box(FIELD[0], FIELD[2], FIELD[1], FIELD[3])
    added = chart.intersection(window).difference(area).buffer(-1.5).buffer(1.6, join_style="mitre")
    grown, late = [], []
    ramps = unary_union(noted("ramps"))
    for part in polygons(added):
        if part.area < 40:
            continue
        grown.append(part)
        spot = draw([part])
        if grey[spot].mean() < 0.7 and part.area > 300:
            late.append(listed(part, kind="concrete" if part.intersects(ramps) else "asphalt"))
    rebuilt = [(p["kind"], shape_of(p).intersection(unary_union([area, chart]))) for p in NOTES["rebuilt"]]
    rebuilt += [(p["kind"], shape_of(p).difference(unary_union([area, chart]))) for p in NOTES["built"]]
    late += [listed(p, kind=kind) for kind, shape in rebuilt for p in polygons(shape)]
    say("from the chart", len(grown), "pieces", f"{sum(p.area for p in grown):.0f} square metres, newer than the photo", len(late))
    area = unary_union([area] + grown + [shape for _, shape in rebuilt]).difference(unary_union(noted("unpaved")))
    # ragged edges and slits that the photo leaves, and lawns that lie under a roof
    area = area.buffer(1.2).buffer(-2.0).buffer(0.8).simplify(0.12)
    houses = unary_union([shape_of(b) for b in items("buildings")])
    covered = [Polygon(h) for part in polygons(area) for h in part.interiors]
    area = unary_union([area] + [h for h in covered if h.intersection(houses).area > 0.5 * h.area])
    area = unary_union([area] + [s.buffer(0.3, join_style="mitre") for s in strips]).buffer(0)
    # pieces from the chart, the notes and the photo do not meet everywhere. What stays open between them is too small for a lawn
    gaps = [Polygon(h) for part in polygons(area) for h in part.interiors if Polygon(h).area < SMALLEST_LAWN]
    slabs = unary_union([ramps] + [shape for kind, shape in rebuilt if kind == "concrete"]).buffer(1.0)
    late += [listed(gap, kind="concrete" if gap.intersects(slabs) else "asphalt") for gap in gaps]
    area = unary_union([area] + gaps).buffer(0)
    parts = [p for p in polygons(area) if p.area > 400]
    json.dump({"about": "Outlines of BNA's pavement, traced from USGS aerial photos and from the FAA's airport diagram. Made by tools/ground/build_surfaces.py; do not edit.",
               "items": [listed(p, id=f"p{i + 1:03d}") for i, p in enumerate(parts)], "newer": late},
              open(f"{GROUND}/pavement.json", "w"), separators=(",", ":"))
    say("outlines", len(parts), "pieces", sum(len(p.interiors) for p in parts), "lawns", f"{sum(p.area for p in parts) / 1e6:.2f} square km")


FRESH = {"concrete": (196.0, 193.0, 182.0), "asphalt": (134.0, 138.0, 136.0)}  # colours for the photo where pavement is newer than it


def shrink(picture, weights, quarter=4):
    """Mean colour of blocks of pixels, counting only pixels with weight, and the share of those in each block."""
    h, w = (n // quarter * quarter for n in weights.shape)
    share = weights[:h, :w].reshape(h // quarter, quarter, w // quarter, quarter).mean((1, 3), dtype=np.float32)
    return channels(lambda k: (picture[:h, :w, k] * weights[:h, :w]).reshape(h // quarter, quarter, w // quarter, quarter).mean((1, 3), dtype=np.float32) / np.maximum(share, 1e-3)), share


def spread(colors, known):
    """Fills what is not known from the known colours around it, from the closest that suffice."""
    out, done = colors * known[..., None], known.copy()
    for reach in (2, 4, 8, 16, 32, 64, 128):
        weight = nd.gaussian_filter(known.astype(np.float32), reach)
        fill = ~done & (weight > 0.08)
        if fill.any():
            out[fill] = channels(lambda k: (nd.gaussian_filter(colors[..., k] * known, reach) / np.maximum(weight, 1e-6))[fill])
            done |= fill
    out[~done] = np.median(colors[known], axis=0)
    return out


def fold(value, length):
    """A place on an endless line, mirrored back and forth into a piece of `length`."""
    value = np.mod(value, 2 * length)
    return np.where(value > length, 2 * length - value, value)


CLEAN = {"concrete": ((540.0, 1085.0), 110.0, 90.0), "asphalt": ((235.0, -1640.0), 130.0, 90.0)}  # middle, length and width of clean pavement


def stains(view, full, spots, kind, heading):
    """The fine pattern of a clean piece of pavement, laid along the lanes at `spots` (rows and columns)."""
    middle, long, wide = CLEAN[kind]
    ahead, right = axes(heading)
    place = np.c_[(spots[1] + left) / SCALE + WEST, NORTH - (spots[0] + top) / SCALE]
    along, across = fold(place @ ahead, long) - long / 2, fold(place @ right, wide) - wide / 2
    ahead, right = axes(HEADING)
    source = np.array(middle) + along[:, None] * ahead + across[:, None] * right
    at = [(NORTH - source[:, 1]) * SCALE - top, (source[:, 0] - WEST) * SCALE - left]
    r0, r1, c0, c1 = int(at[0].min()) - 2, int(at[0].max()) + 3, int(at[1].min()) - 2, int(at[1].max()) + 3
    rest = view[r0:r1, c0:c1].astype(np.float32) - full[r0:r1, c0:c1]
    return channels(lambda k: nd.map_coordinates(np.clip(rest[..., k], -14, 14), [at[0] - r0, at[1] - c0], order=1))


def axes(heading):
    """Unit vectors along a heading and to its right, as east and north."""
    ahead = np.array([np.sin(np.radians(heading)), np.cos(np.radians(heading))])
    return ahead, np.array([ahead[1], -ahead[0]])


def seen_by_scan(name):
    """A map of build_shade.py over the airfield window, at the resolution of the photo."""
    grid = np.load(f"{GROUND}/shade.npz")[name][int(NORTH - FIELD[3]):int(NORTH - FIELD[2]), int(FIELD[0] - WEST):int(FIELD[1] - WEST)]
    rows_ = np.clip(((np.arange(bottom - top) + 0.5) / SCALE).astype(int), 0, grid.shape[0] - 1)
    columns = np.clip(((np.arange(right - left) + 0.5) / SCALE).astype(int), 0, grid.shape[1] - 1)
    return grid[rows_][:, columns]


def enlarge(small, shape):
    big = channels(lambda k: nd.zoom(small[..., k], 4, order=1), small.shape[-1])
    return np.pad(big, ((0, shape[0] - big.shape[0]), (0, shape[1] - big.shape[1]), (0, 0)), mode="edge").astype(np.float32)


def drips():
    """How much darker aircraft have made their stands, in steps of the photo: oil and rubber where wheels and engines stand and roll."""
    out, noise = np.zeros((bottom - top, right - left), np.float32), np.random.default_rng(3)
    for _, stop, ahead in stands():
        side = np.array([ahead[1], -ahead[0]])
        c, r = int((stop[0] - WEST) * SCALE) - left, int((NORTH - stop[1]) * SCALE) - top
        reach = 125
        rr, cc = np.mgrid[r - reach:r + reach, c - reach:c + reach]
        e, n = (cc + 0.5 + left) / SCALE + WEST - stop[0], NORTH - (rr + 0.5 + top) / SCALE - stop[1]
        along, across = e * ahead[0] + n * ahead[1], e * side[0] + n * side[1]
        uneven = np.clip(1 + 0.9 * nd.gaussian_filter(noise.normal(0, 1, rr.shape), 2.0) * 4, 0.2, 2.2)
        dirt = 8 * np.exp(-(across / 0.7) ** 2) * np.clip((along + 60) / 45, 0, 1) * (along < 1.5)
        for back, away, size, dark in ((0, 0, 1.0, 13), (15.6, 2.9, 1.1, 13), (9.6, 4.8, 1.5, 9), (28, 0, 1.3, 9)):
            for x in {-away, away}:
                dirt += dark * np.exp(-((along + back) / (1.6 * size)) ** 2 - ((across - x) / size) ** 2)
        dirt += 5 * np.exp(-((along + 11) / 13) ** 2 - (across / 6) ** 2)
        out[r - reach:r + reach, c - reach:c + reach] = np.maximum(out[r - reach:r + reach, c - reach:c + reach], dirt * uneven)
    return out


def clean_photo():
    # photo without paint, roofs, parked aircraft and their shadows
    photo = np.asarray(Image.open(f"{GROUND}/near.jpg")).copy()
    view = photo[top:bottom, left:right]
    light, red, yellow = lab(view)
    mask = draw(paving())
    on_runway = draw([LineString([a, b]).buffer(15, cap_style="flat") for a, b in runways().values()])
    wide_runway = draw([LineString([a, b]).buffer(26, cap_style="flat") for a, b in runways().values()])
    roofs = draw([Polygon(ring(b)).buffer(2.5) for b in items("buildings")])
    ramps = draw(noted("ramps")) & mask
    hidden = (seen_by_scan("shade") > 0) | (seen_by_scan("tall") > 4)
    hidden = nd.binary_dilation(nd.binary_opening(hidden, iterations=1), iterations=3) & ~wide_runway
    # small pieces of new pavement look like what lies beside them
    fresh = {kind: draw([p.buffer(0.4) for p in newer(kind) if p.area > 2500]) & mask for kind in FRESH}
    unknown = roofs | hidden | (draw([p.buffer(0.4) for p in newer()]) & mask)
    inside = nd.binary_erosion(mask, iterations=2) & ~unknown
    small_view, share = shrink(view, inside)
    small_ramps = ramps[::4, ::4][:share.shape[0], :share.shape[1]]

    def ground_color(known):
        """The colour of the bare pavement, for blocks of 4 pixels. Ramps take it from their own concrete, not from the asphalt beside them."""
        found = []
        for own in (known, known & small_ramps):
            filled = spread(small_view, own)
            found.append(channels(lambda k: nd.median_filter(filled[..., k], size=13)))
        return np.where((small_ramps & (nd.gaussian_filter((known & small_ramps).astype(np.float32), 5) < 0.75))[..., None], found[1], found[0])

    # the second round leaves out what the first one found to be no pavement
    base = ground_color(share > 0.5)
    small_light, small_red, small_yellow = lab(np.clip(small_view, 0, 255).astype(np.uint8))
    base_light, base_red, base_yellow = lab(np.clip(base, 0, 255).astype(np.uint8))
    strange = (np.abs(small_light - base_light) > 6) | (np.abs(small_red - base_red) > 4) | (np.abs(small_yellow - base_yellow) > 4)
    base = ground_color((share > 0.5) & ~(nd.binary_dilation(strange, iterations=2) & small_ramps))
    full = enlarge(base, view.shape)
    for kind, color in FRESH.items():
        full[fresh[kind]] = color
    levels = enlarge(np.stack(lab(np.clip(base, 0, 255).astype(np.uint8)), -1), view.shape)
    bright, dark = light - levels[..., 0], levels[..., 0] - light
    odd = (bright > 5.5) | ((dark > 7) & ~on_runway) | (np.abs(red - levels[..., 1]) > 5) | (yellow - levels[..., 2] > 4)
    odd = nd.binary_dilation(odd & nd.binary_erosion(mask, iterations=1), iterations=2)
    blend = np.clip(nd.gaussian_filter(odd.astype(np.float32), 1.2) * 1.6, 0, 1)
    blend[unknown & mask] = 1.0
    blend = blend[..., None]
    # on the runways the dark rubber must stay, so paint there takes the colour of what lies beside it
    rubber = channels(lambda k: nd.grey_opening(nd.median_filter(view[..., k], 3), size=(21, 21))).astype(np.float32)
    replacement = np.where(on_runway[..., None], rubber + 6, full)
    # the threshold bars are too dense for that: take the bare strip between bars and numbers
    for end in rows("runways"):
        heading, shift = float(end["heading [deg]"]), float(end["displaced [m]"])
        ahead, _ = axes(heading)
        first = np.array([float(end["east [m]"]), float(end["north [m]"])]) + ahead * shift
        bare = draw([LineString([first + ahead * 54.5, first + ahead * 62]).buffer(20, cap_style="flat")])
        bars = draw([LineString([first - ahead * 2, first + ahead * 54.5]).buffer(23.5, cap_style="flat")])
        replacement[bars] = np.median(view[bare], axis=0)
        blend[bars] = 1.0
    grain = nd.gaussian_filter(np.random.default_rng(1).normal(0, 1, view.shape[:2]), 0.7)[..., None] * 3.0
    replacement += grain
    # large repaired areas would look flat, so they borrow the pattern of clean pavement
    turned = draw([shape_of(p) for p in NOTES["lanes"]])
    patterned = (blend[..., 0] > 0.02) & mask & ~wide_runway
    concrete = ramps | fresh["concrete"]
    for kind, where in (("concrete", concrete), ("asphalt", ~concrete)):
        for heading, side in ((HEADING, ~turned), (133.3094, turned)):
            spots = np.nonzero(patterned & where & side)
            replacement[spots] += stains(view, full, spots, kind, heading)
    view[:] = np.clip(view * (1 - blend) + replacement * blend - (drips() * mask)[..., None], 0, 255).astype(np.uint8)
    Image.fromarray(photo).save(f"{GROUND}/photo_paved.jpg", quality=95)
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
    Image.fromarray(np.stack([np.clip(128 + distance * 10, 0, 255), np.clip(trees * 5.0, 0, 255), concrete_map(distance > 0)], -1).astype(np.uint8)).save(f"{GROUND}/ground.png")
    say("ground map")


def concrete_map(paved):
    """Where the pavement is concrete, 0 to 255 for each metre. In the photo concrete is warm grey and asphalt bluish."""
    n = int(SIZE)
    photo = np.asarray(Image.open(f"{GROUND}/photo_paved.jpg").resize((n, n), Image.BOX)).astype(np.float32)
    known = nd.binary_erosion(paved, iterations=2).astype(np.float32)
    # over a few metres, and red minus blue weighed by the brightness, as rubber on concrete is darker but no less warm
    mean = [nd.gaussian_filter(photo[..., k] * known, 2.5) / np.maximum(nd.gaussian_filter(known, 2.5), 1e-3) for k in range(3)]
    warm = (mean[0] - mean[2]) / np.maximum(mean[1], 20.0)
    # the eastern strip of the photo is cooler, but asphalt is never that bright
    concrete = ((warm > 0.028) | (mean[1] > 184)) & (nd.gaussian_filter(known, 2.5) > 0.05)
    # patches under 400 square metres are stains
    for value in (True, False):
        labels, count = nd.label((concrete == value) & (paved if value else np.ones_like(paved)))
        sizes = np.bincount(labels.ravel(), minlength=count + 1)
        sizes[0] = 400
        concrete[(sizes < 400)[labels]] = not value
    canvas = Image.fromarray((concrete * 255).astype(np.uint8))
    pen = ImageDraw.Draw(canvas)
    # all four runways are concrete, also where rubber hides it
    strips = [LineString([a, b]).buffer(22.86, cap_style="flat") for a, b in runways().values()]
    for value, shapes in ((0, newer("asphalt")), (255, newer("concrete") + strips)):
        for shape in shapes:
            pen.polygon([(e - WEST, NORTH - y) for e, y in shape.exterior.coords], fill=value)
    say("concrete", f"{(concrete & paved).sum() / max(paved.sum(), 1):.0%} of the pavement")
    return np.asarray(canvas)


GRID = json.load(open(f"{GROUND}/height_near.json"))
HEIGHTS = np.fromfile(f"{GROUND}/height_drive.r16", "<u2").reshape(GRID["count"], -1) * GRID["scale"] + GRID["offset"]


def height(points):
    return nd.map_coordinates(HEIGHTS, [(GRID["north"] - points[:, 1]) / GRID["step"], (points[:, 0] - GRID["west"]) / GRID["step"]], order=1)


def on_grid(shape, box):
    """Which nodes of the height grid lie in a shape, for the rows and columns of `box`."""
    r0, r1, c0, c1 = box
    ee, nn = np.meshgrid(GRID["west"] + np.arange(c0, c1) * GRID["step"], GRID["north"] - np.arange(r0, r1) * GRID["step"])
    shapely.prepare(shape)
    return shapely.contains_xy(shape, ee, nn)


def grade():
    """Levels the ground under pavement that is newer than the height survey. It leaves the older pavement around it without a kink
    and meets the grass within `apron` metres."""
    apron = 16.0
    late = unary_union([p.buffer(2.0) for p in newer()])
    firm = unary_union(paving()).difference(late)
    drawn_file = f"{REPO}/assets/ground/height_near.r16"
    drawn = np.fromfile(drawn_file, "<u2").reshape(GRID["count"], -1)
    step = GRID["step"]
    for part in polygons(late.buffer(apron)):
        e0, n0, e1, n1 = part.bounds
        r0, r1 = int((GRID["north"] - n1) / step) - 3, int((GRID["north"] - n0) / step) + 4
        c0, c1 = int((e0 - GRID["west"]) / step) - 3, int((e1 - GRID["west"]) / step) + 4
        window = (r0, r1, c0, c1)
        built, old = on_grid(late.intersection(part), window), on_grid(firm, window)
        free = on_grid(part, window) & (~old | built)
        before = HEIGHTS[r0:r1, c0:c1].copy()
        away = nd.distance_transform_edt(~built) * step / apron
        number = np.full(free.shape, -1)
        number[free] = np.arange(free.sum())
        # as smooth as it goes: the second differences of all points that touch a free one shall vanish
        touched = nd.binary_dilation(free)
        rows_, columns, values, given = [], [], [], np.zeros(touched.sum())
        for (dr, dc), weight in (((0, 0), 4.0), ((1, 0), -1.0), ((-1, 0), -1.0), ((0, 1), -1.0), ((0, -1), -1.0)):
            r, c = np.nonzero(touched)
            other, known = number[r + dr, c + dc], before[r + dr, c + dc]
            rows_.append(np.nonzero(other >= 0)[0])
            columns.append(other[other >= 0])
            values.append(np.full((other >= 0).sum(), weight))
            given -= np.where(other < 0, weight * known, 0.0)
        smooth = sparse.csr_matrix((np.concatenate(values), (np.concatenate(rows_), np.concatenate(columns))), shape=(len(given), free.sum()))
        pull = np.where(built, 2e-4, 2e-3 + np.clip(away, 0, 1) ** 3)[free]
        level = spsolve((smooth.T @ smooth + sparse.diags(pull)).tocsc(), smooth.T @ given + pull * before[free])
        change = np.zeros(free.shape)
        change[free] = level - before[free]
        HEIGHTS[r0:r1, c0:c1] += change
        drawn[r0:r1, c0:c1] = np.round((drawn[r0:r1, c0:c1] * GRID["scale"] + change) / GRID["scale"]).astype(np.uint16)
        say("levelled", f"{built.sum() * step * step:.0f} square metres at {part.centroid.x:.0f}, {part.centroid.y:.0f}: up to {np.abs(change).max():.2f} m")
    np.round((HEIGHTS - GRID["offset"]) / GRID["scale"]).astype("<u2").tofile(f"{GROUND}/height_drive.r16")
    drawn.astype("<u2").tofile(drawn_file)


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
        slabs = np.c_[grid_x.ravel() / LANE, grid_a.ravel() / SLAB]
        return flat, self.up.T.ravel() + RAISE + 0.01, faces, slope, self.place(grid_a.ravel(), inner), slabs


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


def squares_of(area):
    """An area cut along a grid of CELL metres, so that it can follow the ground."""
    out = []
    for part in polygons(area):
        e0, n0, e1, n1 = part.bounds
        ee, nn = (q.ravel() for q in np.meshgrid(np.arange(np.floor(e0 / CELL), np.ceil(e1 / CELL)) * CELL, np.arange(np.floor(n0 / CELL), np.ceil(n1 / CELL)) * CELL))
        squares = shapely.box(ee, nn, ee + CELL, nn + CELL)
        shapely.prepare(part)
        whole = shapely.contains_properly(part, squares)
        edge = ~whole & shapely.intersects(part, squares)
        out += list(squares[whole]) + [g for piece in shapely.intersection(part, squares[edge]) for g in polygons(piece)]
    return out


def slab_place(flat, heading, middle):
    """Which lane and which slab of it a point lies in, counted from a whole slab near `middle` so that the numbers stay small."""
    out = np.zeros((len(flat), 2))
    for h in np.unique(heading):
        own = heading == h
        ahead, right = axes(h)
        start_at = np.round([middle @ right / LANE, middle @ ahead / SLAB])
        out[own] = np.c_[flat[own] @ right / LANE, flat[own] @ ahead / SLAB] - start_at
    return out


def skirt(part, flat, up, slabs, faces, rim):
    """Closes the gap between the rim of the pavement and ground that is drawn coarser."""
    sides = np.vstack([faces[:, [0, 1]], faces[:, [1, 2]], faces[:, [2, 0]]])
    _, first, count = np.unique(np.sort(sides, axis=1), axis=0, return_index=True, return_counts=True)
    sides = sides[first[count == 1]]
    middle = shapely.points((flat[sides[:, 0]] + flat[sides[:, 1]]) / 2)
    sides = sides[shapely.dwithin(rim, middle, 0.02)]
    a, b = sides[:, 0], sides[:, 1]
    n = len(sides)
    if n == 0:
        return
    out = np.c_[(flat[b] - flat[a])[:, 1], -(flat[b] - flat[a])[:, 0]]
    out /= np.maximum(np.hypot(*out.T), 1e-9)[:, None]
    corners = np.concatenate([a, b, a, b])
    levels = np.concatenate([up[a], up[b], up[a] - SKIRT, up[b] - SKIRT])
    k = np.arange(n)
    walls = np.vstack([np.c_[k, k + 2 * n, k + n], np.c_[k + n, k + 2 * n, k + 3 * n]])
    normal = np.tile(np.c_[-out[:, 1], np.zeros(n), -out[:, 0]], (4, 1))
    part.add("pavement", body(flat[corners], levels), walls, uv=flat[corners], normals=normal, uv2=slabs[corners])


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
        flat, up, faces, slope, seen, slabs = strip.mesh()
        faces = upward(flat, faces)
        # where two runways cross, the first one keeps the crossing
        middle = shapely.points(flat[faces].mean(1))
        faces = faces[~shapely.contains(taken.buffer(-6), middle)] if not taken.is_empty else faces
        taken = taken.union(strip.outline)
        normal = np.c_[slope[:, 1], np.ones(len(flat)), slope[:, 0]]
        part = meshes.Part("runway_" + strip.name.replace("/", "_"), (-(strip.first[1]), 0, -(strip.first[0])))
        part.add("runway", body(flat, up), faces, uv=seen, normals=normal / np.linalg.norm(normal, axis=1)[:, None], uv2=slabs)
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
    whole_area = unary_union(paving() + [s.outline for s in strips]).difference(unary_union(openings))
    rest = whole_area.difference(unary_union([s.outline.buffer(-0.6, join_style="mitre") for s in strips]))
    # places where the lanes of the concrete run another way
    lanes = [(p["heading [deg]"], shape_of(p)) for p in NOTES["lanes"]]
    turned = unary_union([shape for _, shape in lanes])
    cells = [(HEADING, cell) for cell in squares_of(rest.difference(turned))]
    for heading in sorted({h for h, _ in lanes}):
        cells += [(heading, cell) for cell in squares_of(rest.intersection(unary_union([shape for h, shape in lanes if h == heading])))]
    rim = whole_area.boundary
    shapely.prepare(rim)
    tiles = {}
    for heading, cell in cells:
        corners, faces = cut(cell)
        points, triangles = tiles.setdefault(tile_of(corners), ([], []))
        triangles.append((faces, len(corners)))
        points.append(np.c_[corners, np.full(len(corners), heading)])
    for (i, j), (points, triangles) in sorted(tiles.items()):
        flat, starts = np.vstack(points), np.cumsum([0] + [n for _, n in triangles])
        faces = np.vstack([f + s for (f, _), s in zip(triangles, starts)])
        flat, back = np.unique(np.round(flat, 4), axis=0, return_inverse=True)
        flat, heading = flat[:, :2], flat[:, 2]
        faces = back.ravel()[faces]
        faces = upward(flat, faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])])
        up = height(flat) + RAISE
        slope = np.c_[height(flat + [2, 0]) - height(flat - [2, 0]), height(flat + [0, 2]) - height(flat - [0, 2])] / 4
        normal = np.c_[slope[:, 1], np.ones(len(flat)), slope[:, 0]]
        slabs = slab_place(flat, heading, np.array([i + 0.5, j + 0.5]) * 500)
        part = meshes.Part(f"pavement_{i}_{j}", (-(j + 0.5) * 500, 0, -(i + 0.5) * 500))
        part.add("pavement", body(flat, up), faces, uv=flat, normals=normal / np.linalg.norm(normal, axis=1)[:, None], uv2=slabs)
        skirt(part, flat, up, slabs, faces, rim)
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
    "4": [[(14, 0), (14, 57.5), (2.5, 19), (20, 19)]],
    "5": [[(17.5, 57.5), (3, 57.5), (2.8, 34), (6.5, 37), (12, 37), (15.8, 34), (17.5, 28), (17.5, 11), (15.8, 5.5), (12, 2.5), (8, 2.5), (4.2, 5.5), (2.5, 11),
           (2.5, 14)]],
    "6": [[(17.5, 46), (17.5, 50), (15.8, 54.5), (12, 57.5), (8, 57.5), (4.2, 54.5), (2.5, 50), (2.5, 10), (4.2, 5.5), (8, 2.5), (12, 2.5), (15.8, 5.5),
           (17.5, 10), (17.5, 26), (15.8, 31), (12, 34), (8, 34), (4.2, 31), (2.5, 27)]],
    "7": [[(0, 57.5), (17.5, 57.5), (7, 0)]],
    "8": [[(8, 32), (4.4, 34.5), (2.9, 39), (2.9, 50), (4.4, 54.5), (8, 57.5), (12, 57.5), (15.6, 54.5), (17.1, 50), (17.1, 39), (15.6, 34.5), (12, 32), (8, 32),
           (4.2, 29), (2.5, 24), (2.5, 10), (4.2, 5.5), (8, 2.5), (12, 2.5), (15.8, 5.5), (17.5, 10), (17.5, 24), (15.8, 29), (12, 32)]],
    "9": [[(2.5, 14), (2.5, 10), (4.2, 5.5), (8, 2.5), (12, 2.5), (15.8, 5.5), (17.5, 10), (17.5, 50), (15.8, 54.5), (12, 57.5), (8, 57.5), (4.2, 54.5),
           (2.5, 50), (2.5, 34), (4.2, 29), (8, 26), (12, 26), (15.8, 29), (17.5, 33)]],
    "A": [[(2.5, 0), (2.5, 44), (10, 57.5), (17.5, 44), (17.5, 0)], [(2.5, 22), (17.5, 22)]],
    "B": [[(2.5, 2.5), (2.5, 57.5), (11.5, 57.5), (15.5, 55), (17, 50.5), (17, 38.5), (15.5, 34), (11.5, 31.5), (2.5, 31.5)],
          [(11.5, 31.5), (15.8, 28.5), (17.5, 23.5), (17.5, 10.5), (15.8, 5.2), (11.5, 2.5), (2.5, 2.5)]],
    "D": [[(2.5, 2.5), (2.5, 57.5), (10.5, 57.5), (15.5, 54), (17.5, 48), (17.5, 12), (15.5, 6), (10.5, 2.5), (2.5, 2.5)]],
    "T": [[(0, 57.5), (20, 57.5)], [(10, 0), (10, 57.5)]],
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
    """Where taxiways meet a runway: the side (1 or -1) on which the runway lies, the line across the taxiway, and what the red sign there says."""
    area = unary_union(paving())
    found = []
    for name, (a, b) in runways().items():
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
                    # the end named first has its threshold to the left of who waits there. Where takeoffs begin, only that end is named
                    text, spot = "-".join(name.split("/")[::side]), (middle - a) @ ahead
                    if min(spot, length - spot) < 75:
                        text = name.split("/")[0 if spot < 75 else 1]
                    found.append((to_runway, LineString([ends[0], ends[-1]]), text))
    return found


def stands():
    """Where aircraft park nose-in: the gate, the spot of the nose wheel of a 737 and the unit vector to the wall. Of stands that overlap,
    the one with an aircraft on it counts."""
    lines = {name: [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{name}") if not line.startswith("#")] for name in ("assets/buildings/stands.tsv", "data/airport/parked.tsv")}
    taken = {row[lines["data/airport/parked.tsv"][0].index("gate")] for row in lines["data/airport/parked.tsv"][1:]}
    found = []
    for name, east, north, heading in sorted(lines["assets/buildings/stands.tsv"][1:], key=lambda row: row[0] not in taken):
        ahead, _ = axes(float(heading))
        stop = np.array([float(east), float(north)]) - ahead * 13.9
        if all(np.hypot(*(stop - other)) > 14 for _, other, _ in found):
            found.append((name, stop, ahead))
    return found


def rounded(points):
    """A line with its corners cut off three times."""
    for _ in range(3):
        a, b = points[:-1], points[1:]
        points = np.vstack([points[:1], np.stack([a * 0.75 + b * 0.25, a * 0.25 + b * 0.75], 1).reshape(-1, 2), points[-1:]])
    return points


def written(text, height, place, up):
    """Letters as shapes, `height` metres tall, with the middle of their lower edge at `place`. `up` is the way they point."""
    f, right = height / 60.0, np.array([up[1], -up[0]])
    out, x = [], 0.0
    for sign in text:
        wide = 12.0 if sign == "-" else 20.0
        strokes = [[(1, 30), (11, 30)]] if sign == "-" else GLYPHS[sign]
        for stroke in strokes:
            shape = LineString(stroke).buffer(3.0, cap_style="flat", join_style="round").intersection(shapely.box(0, 0, wide, 60))
            out.append((shape, x))
        x += wide + 8.0
    middle = (x - 8.0) / 2
    return [shapely.transform(shape, lambda p, x=x: place + np.multiply.outer((p[:, 0] + x - middle) * f, right) + np.multiply.outer(p[:, 1] * f, up)) for shape, x in out], middle * f


def warnings(across, towards, name, centres):
    """What tells a pilot that a runway is near: broken lines beside the last 150 ft of the centre line, and the name of the runway
    in white on red beside it (FAA AC 150/5340-1M)."""
    out = {"yellow": [], "red": [], "white": [], "black": []}
    crossings = [(line, line.intersection(across)) for line in centres if line.intersects(across)]
    hits = [(line, hit if hit.geom_type == "Point" else hit.centroid) for line, hit in crossings if hit.geom_type in ("Point", "MultiPoint")]
    if not hits:
        return out
    line, hit = min(hits, key=lambda q: q[1].distance(across.centroid))
    d = line.project(hit)
    ahead = np.array(line.interpolate(min(d + 1, line.length)).coords[0]) - np.array(line.interpolate(max(d - 1, 0)).coords[0])
    back = -1.0 if ahead @ towards > 0 else 1.0
    for side in (-0.3048, 0.3048):
        for k in range(12):
            piece = [np.array(line.interpolate(np.clip(d + back * v, 0, line.length)).coords[0]) for v in (1.6 + k * 3.6576, 1.6 + k * 3.6576 + 2.7432)]
            way = piece[1] - piece[0]
            if np.hypot(*way) < 2.0:
                continue
            shift = np.array([way[1], -way[0]]) / np.hypot(*way) * side
            out["yellow"].append(LineString([piece[0] + shift, piece[1] + shift]).buffer(0.0762, cap_style="flat"))
            out["black"].append(LineString([piece[0] + shift, piece[1] + shift]).buffer(0.1524, cap_style="flat"))
    # the letters are 9 ft tall and stand 3 ft before the line, to the left of the centre line
    tall, left_of = 2.7432, np.array([-towards[1], towards[0]])
    foot = np.array(hit.coords[0]) - towards * (1.4 + 0.9144 + 0.3048 + tall)
    _, half = written(name, tall, foot, towards)
    middle = foot + left_of * (half + 0.3048 + 0.9144)
    letters, half = written(name, tall, middle, towards)
    field = shapely.transform(shapely.box(-half - 0.3048, -0.3048, half + 0.3048, tall + 0.3048), lambda p: middle - np.multiply.outer(p[:, 0], left_of) + np.multiply.outer(p[:, 1], towards))
    if across.length / 2 > 2 * half + 1.6:
        out["red"].append(field)
        out["black"].append(field.buffer(0.15, join_style="mitre"))
        out["white"] += letters
    return out


def table(name):
    """The rows of a table as dictionaries, without the units in the names of the columns."""
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/{name}") if not line.startswith("#")]
    names = [column.split(" [")[0] for column in lines[0]]
    return [dict(zip(names, line)) for line in lines[1:]]


def hatched(shape, way, apart, wide):
    """A border along the inside of a shape and stripes across it, as painted where nothing may stand."""
    stripes, side = [], np.array([-way[1], way[0]])
    middle, reach = np.array(shape.centroid.coords[0]), np.hypot(shape.bounds[2] - shape.bounds[0], shape.bounds[3] - shape.bounds[1])
    for k in np.arange(-reach / 2, reach / 2, apart):
        stripes.append(LineString([middle + side * k - way * reach, middle + side * k + way * reach]).buffer(wide / 2, cap_style="flat"))
    return unary_union([unary_union(stripes).intersection(shape), shape.difference(shape.buffer(-wide))])


# what must stay clear until a 737 has stopped: metres behind its nose and to one side
ENVELOPE = [(-3.0, 0.9), (-3.0, 3.2), (15.6, 20.9), (27.4, 20.9), (31.5, 10.8), (43.0, 10.8), (43.0, 1.5)]
# where nose wheels stop so that the front door meets the bridge: metres behind a 737-800's, and the side its number is painted on
STOPS = {"738": (0.0, 1), "320": (0.57, -1)}
NOSE_WHEEL = 4.33
NAMED = 40.0  # metres behind the nose wheel where the gate's name stands on the line, as at BNA
NAME, FRAME = 1.4, 0.10  # height of its letters and width of the frame around it, metres
RED_LINE, STRIPE = 0.15, 0.13


def lead_in(name, stop, ahead, network):
    """The lines on which aircraft roll to a stand, from every side that the taxi network knows, each ending where the nose wheel stops."""
    ways = [network["ways"][side["way"] - 1][4] for side in network["stands"].get(name, {"sides": []})["sides"]]  # counted from 1
    lines = [np.array(way).reshape(-1, 2) for way in ways] or [np.array([stop - ahead * 62.0, stop])]
    return [LineString(np.vstack([line, stop + ahead])) for line in lines]


def name_box(name, lines, stop, ahead):
    """The gate's name in a frame on its line, for the crew that taxis in: the field, the frame and the letters."""
    line = shapely.reverse(lines[0])
    at = line.project(Point(stop)) + NAMED
    if len(lines) > 1:
        # before the lines part
        apart = shapely.get_parts(line.difference(lines[1].buffer(0.5)))
        at = min(at, line.project(Point(stop)) + max(min((line.project(Point(p.coords[0])) for p in apart), default=at) - 3.0, 30.0))
    middle = np.array(line.interpolate(at).coords[0])
    up = np.array(line.interpolate(at - 0.5).coords[0]) - np.array(line.interpolate(at + 0.5).coords[0])
    letters, half = written(name, NAME, middle - up * NAME / 2, up)
    right = np.array([up[1], -up[0]])
    box = lambda more: Polygon([middle + right * x * (half + more) + up * y * (NAME / 2 + more) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])  # noqa: E731
    return box(0.45 + FRAME), box(0.35 + FRAME).difference(box(0.35)), letters


def stand_paint(free):
    """What is painted at the gates: yellow lines that lead aircraft in, bars where nose wheels stop, a red line round the place an aircraft
    needs, red stripes where the bridge drives, yellow ones before doors, and white stalls for equipment. Common practice in the United
    States, not copied from BNA."""
    out = {"yellow": [], "black": [], "red": [], "white": []}
    network = json.load(open(f"{REPO}/data/airport/taxi.json"))
    found, lead, zones, boxes = stands(), [], [], []
    for name, stop, ahead in found:
        right = np.array([ahead[1], -ahead[0]])
        lines = lead_in(name, stop, ahead, network)
        box, frame, letters = name_box(name, lines, stop, ahead)
        boxes.append(box)
        out["yellow"] += letters + [frame]
        for sign, (behind, side) in STOPS.items():
            spot = stop - ahead * behind
            lines.append(LineString([spot, spot + right * side * 0.75]))
            letters, half = written(sign, 0.32, spot + right * side * 1.25 - ahead * 0.16, ahead)
            out["yellow"] += letters
            out["black"].append(LineString([spot + right * (side * 1.25 - half - 0.1), spot + right * (side * 1.25 + half + 0.1)]).buffer(0.24, cap_style="flat"))
        lead += lines
        place = lambda b, s: stop + ahead * (NOSE_WHEEL - b) + right * s  # noqa: B023, E731
        zones.append([[place(b, s * side) for b, s in ENVELOPE] for side in (1, -1)])
    named = unary_union(boxes)
    yellow = unary_union([line.buffer(0.0762, cap_style="flat") for line in lead]).difference(named)
    edge = unary_union([line.buffer(0.1524, cap_style="square") for line in lead]).difference(named)
    out["black"].append(named)
    clear = []
    for (_, stop, ahead), sides in zip(found, zones):
        clear.append(Polygon(sides[0] + sides[1][::-1]).buffer(0))
    for k, sides in enumerate(zones):
        # where two places overlap, only one of the lines goes on
        others = unary_union([c for i, c in enumerate(clear) if i < k] + [edge.buffer(0.3)])
        for line in sides:
            line = LineString(line).difference(others)
            out["red"].append(line.buffer(RED_LINE / 2, join_style="mitre", cap_style="flat"))
            out["white"].append(line.buffer(RED_LINE, join_style="mitre", cap_style="flat").difference(line.buffer(RED_LINE / 2, join_style="mitre", cap_style="flat")))
    stripes = [bridge_zone(bridge) for bridge in bridge_way.bridges()]
    taken = unary_union(stripes).buffer(0.3)
    for row in table("assets/buildings/walls.tsv"):
        turn = np.radians(float(row["heading"]))
        at, outward, side = np.array([float(row["east"]), float(row["north"])]), np.array([np.sin(turn), np.cos(turn)]), np.array([np.cos(turn), -np.sin(turn)])
        box_of = lambda x0, x1, y0, y1: Polygon([at + side * x + outward * y for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])  # noqa: B023, E731
        doors = {"bay_doors": (-3.75, -0.55), "bay_hall": (-3.55, 3.55), "wall_door": (-0.7, 0.7)}
        if row["piece"] in doors:
            low, high = doors[row["piece"]]
            out["yellow"].append(hatched(box_of(low, high, 0.75, 3.3), (outward + side) / 1.4142, 0.9, 0.10).difference(taken))
        elif row["piece"] == "bay_store":
            stall = [box_of(x - 0.05, x + 0.05, 0.75, 5.4) for x in (-4.0, -1.35, 1.3, 3.95)]
            out["white"].append(unary_union(stall + [box_of(-4.05, 4.0, 5.3, 5.4)]).difference(taken))
    paint = {colour: [shape.difference(edge).intersection(free) for shape in shapes] for colour, shapes in out.items() if colour != "black"}
    paint["red"] += [shape.intersection(free) for shape in stripes]
    paint["yellow"].append(yellow.intersection(free))
    paint["black"] = [shape.intersection(free) for shape in out["black"]] + [edge.intersection(free)]
    return paint


def bridge_zone(bridge):
    """The ground that a bridge's driven wheels cross between its place at an aircraft and its place at rest."""
    zone = unary_union([bridge_way.wheels(bridge.hub, bridge.cab(share)) for share in bridge.shares(24)]).buffer(0.4).simplify(0.08)
    way = bridge_way.unit(bridge.door - bridge.hub)
    turned = np.array([way[0] - way[1], way[0] + way[1]]) / np.sqrt(2.0)
    return hatched(zone, turned, 1.15, STRIPE)


# roads for vehicles across the ramp (FAA AC 150/5340-1M): white edges, a broken middle line, and edges like a zipper where aircraft cross
ROAD = 3.7  # metres from the middle to the edge line
LINE = 0.1524
DASH, GAP = 4.572, 7.62
ZIP, ZIP_WIDE = 1.2192, 0.3048
CROSSED = 16.0  # metres from the middle of a taxilane within which the edges are zippers
BUS_LANE = 1.95


def dashes(line, dash, gap, start=0.0):
    return [LineString([line.interpolate(d), line.interpolate(min(d + dash / 2, line.length)), line.interpolate(min(d + dash, line.length))])
            for d in np.arange(start, line.length - dash / 2, dash + gap)]


def road_paint(free, yellow):
    """The white lines of the roads in data/airport/ramp_roads.tsv, and of the lanes on which only the buses drive."""
    corners = {}
    for row in table("data/airport/ramp_roads.tsv"):
        if row["painted"] == "1":
            corners.setdefault(row["road"], []).append([float(row[name]) for name in ("east", "north", "radius")])
    roads = {name: LineString(ways.rounded(np.array(c)[:, :2], np.array(c)[:, 2])) for name, c in corners.items()}
    lanes = unary_union([LineString(ring(t)) for t in items("taxiways")]).buffer(CROSSED)
    out = []
    for name, road in roads.items():
        others = unary_union([other.buffer(ROAD - LINE / 2, cap_style="flat") for key, other in roads.items() if key != name])
        for side in (-1, 1):
            edge = road.offset_curve(side * ROAD)
            for line in [part for part in shapely.get_parts(edge.difference(lanes)) if part.length > 0.5]:
                out.append(line.buffer(LINE / 2, cap_style="flat").difference(others))
            for line in [part for part in shapely.get_parts(edge.intersection(lanes)) if part.length > 0.5]:
                for shift, start in ((ZIP_WIDE / 2, 0.0), (-ZIP_WIDE / 2, ZIP)):
                    row = line.offset_curve(shift)
                    out += [piece.buffer(ZIP_WIDE / 2, cap_style="flat").difference(others) for piece in dashes(row, ZIP, ZIP, start)]
        out += [piece.buffer(LINE / 2, cap_style="flat").difference(others) for piece in dashes(road, DASH, GAP, GAP / 2)]
    ground = unary_union([road.buffer(ROAD + 0.4, cap_style="flat") for road in roads.values()])
    bus = np.array(json.load(open(f"{REPO}/assets/vehicles/rounds.json"))["rounds"]["bus"]["places"]).reshape(-1, 3)[:, :2]
    bus = LineString(np.vstack([bus, bus[:1]]))
    for side in (-1, 1):
        out.append(bus.offset_curve(side * BUS_LANE).buffer(LINE / 2, cap_style="flat").difference(unary_union([ground, bus.buffer(BUS_LANE - LINE / 2)])))
    clear = yellow.buffer(0.45)
    return [shape.intersection(free).difference(clear) for shape in out]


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
    paint = {"white": [], "yellow": [], "black": [], "red": []}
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
    centres = [LineString(ring(t)) for t in items("taxiways")]
    for line in centres + [LineString(rounded(ring(t))) for t in NOTES["centre_lines"]]:
        paint["yellow"].append(line.buffer(0.15, cap_style="flat").intersection(all_paving).difference(crossing))
        paint["black"].append(line.buffer(0.30, cap_style="flat").intersection(all_paving).difference(crossing))
    walls = unary_union([shape_of(b) for b in items("buildings")]).buffer(1.0)
    ramp = all_paving.difference(unary_union([crossing, walls]))
    for colour, shapes in stand_paint(ramp).items():
        paint[colour] += shapes
    paint["white"] += road_paint(ramp, unary_union(paint["yellow"]))
    for line, across, name in hold_lines():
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
        for colour, shapes in warnings(across, towards, name, centres).items():
            paint[colour] += [shape.intersection(all_paving) for shape in shapes]
    model = []
    red = unary_union(paint["red"])
    paint["yellow"] = [shape.difference(red) for shape in paint["yellow"]]
    for color, lift in (("black", 0.006), ("yellow", 0.010), ("red", 0.010), ("white", 0.014)):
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
        {"outline": make_outline, "grade": grade, "photo": clean_photo, "map": make_map, "mesh": make_mesh, "markings": make_markings, "fixtures": make_fixtures}[stage]()
