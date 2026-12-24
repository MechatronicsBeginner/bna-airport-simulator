"""Takes shadows, single trees, cars and building sites out of the aerial photos outside the airfield's pavement.

Run after build_surfaces.py "photo" and "map", build_shade.py and build_city.py:
    python -I clean_land.py GROUND_FOLDER REPOSITORY SCAN_FOLDER MAP_FOLDER near
    python -I clean_land.py GROUND_FOLDER REPOSITORY SCAN_FOLDER MAP_FOLDER north
    python -I clean_land.py GROUND_FOLDER REPOSITORY SCAN_FOLDER MAP_FOLDER south
    python -I clean_land.py GROUND_FOLDER REPOSITORY SCAN_FOLDER MAP_FOLDER mid
near: reads photo_paved.jpg, writes photo_near.jpg and adds yards and water to ground.png. north and south: read the sharp photos of the
ground under the approaches. mid: reads mid.jpg, puts north and south into it, writes photo_mid.jpg.
near, north and south also write cars_*.png for place_vehicles.py: 255 where something brighter or more colourful than the pavement lies
on it, 128 in shadows.
Reads shade.npz, pavement.json, the canopy maps, the grids of the laser scan (scan.py) and the roads of the map (segment.parquet).

The game casts its own shadows and stands its own trees, cars and buildings there, so the photo must show the bare ground.
Where the photo cannot tell what lies in a shadow, the scan does: asphalt sends back less than half as much laser light as grass.
Beyond the scan it is whatever lies around the shadow.
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pyproj
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO, SCAN, MAP, SHEET = sys.argv[1:6]
# source, result, west, north and size in metres, map of the tree crowns
SOURCE, RESULT, WEST, NORTH, SIZE, CANOPY = {
    "near": ("photo_paved.jpg", "photo_near.jpg", -3040.0, 2740.0, 6080.0, "near"),
    "north": ("north.jpg", "photo_north.jpg", -1800.0, 8680.0, 6080.0, "far"),
    "south": ("south.jpg", "photo_south.jpg", -3600.0, -3200.0, 6080.0, "far"),
    "mid": ("mid.jpg", "photo_mid.jpg", -6080.0, 5780.0, 12160.0, "far"),
}[SHEET]
SCAN_WEST, SCAN_NORTH = -2000, 2400
PIXELS = 10240
SCALE = PIXELS / SIZE
QUARTER = 4  # broad colours are worked out on blocks of this many pixels
PAVED, LAWN = 0, 1
FORCED = {"concrete": (178.0, 178.0, 172.0), "asphalt": (150.0, 153.0, 154.0), "lawn": (132.0, 124.0, 92.0)}
# darker than this on the scale from 0 to 100 nothing is but shadow, water and the ground under trees
DARK = 27.0
# half the width in metres of what the map draws as a line
ROADS = {"motorway": 7.0, "trunk": 7.0, "primary": 7.0, "secondary": 6.0, "tertiary": 5.0, "residential": 3.6, "unclassified": 3.6, "living_street": 3.0, "service": 2.6}
start = time.time()


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


def each(work, things, count=4):
    with ThreadPoolExecutor(count) as pool:
        return list(pool.map(work, things))


def lab(picture):
    table = np.arange(256) / 255.0
    table = np.where(table <= 0.04045, table / 12.92, ((table + 0.055) / 1.055) ** 2.4).astype(np.float32)
    matrix = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32) / np.array([[0.95], [1.0], [1.089]], np.float32)
    f = np.cbrt(np.maximum(table[picture] @ matrix.T, 1e-4))
    return 116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])


def draw(shapes, value=1):
    canvas = Image.new("L", (PIXELS, PIXELS))
    pen = ImageDraw.Draw(canvas)
    for points, holes in shapes:
        pen.polygon([((e - WEST) * SCALE, (NORTH - n) * SCALE) for e, n in np.reshape(points, (-1, 2))], fill=value)
        for hole in holes:
            pen.polygon([((e - WEST) * SCALE, (NORTH - n) * SCALE) for e, n in np.reshape(hole, (-1, 2))], fill=0)
    return np.asarray(canvas)


def to_pixels(grid, west=None, north=None, step=1.0):
    """A map at the resolution of the photo. `west` and `north` are its corner if it is not the photo's own; beyond it there is nothing."""
    west, north = WEST if west is None else west, NORTH if north is None else north
    away = (np.arange(PIXELS) + 0.5) / SCALE
    rows, columns = np.floor((away + north - NORTH) / step).astype(int), np.floor((away + WEST - west) / step).astype(int)
    inside = np.ix_((rows >= 0) & (rows < grid.shape[0]), (columns >= 0) & (columns < grid.shape[1]))
    out = np.zeros((PIXELS, PIXELS), grid.dtype)
    out[inside] = grid[np.clip(rows, 0, grid.shape[0] - 1)[(rows >= 0) & (rows < grid.shape[0])]][:, columns[(columns >= 0) & (columns < grid.shape[1])]]
    return out


def laser_light():
    """How much laser light the bare ground sends back, for each metre of the scan. Gaps take the value of what lies around them, and
    the ground under large roofs counts as paved. Where the scan saw nothing it is nan."""
    light = np.load(f"{SCAN}/light05.npy")
    rows, columns = (n // 2 for n in light.shape)
    ground = (light > 0) & (np.nan_to_num(np.load(f"{SCAN}/hag.npy", mmap_mode="r"), nan=9.0) < 0.35)
    total = (light * ground).reshape(rows, 2, columns, 2).sum((1, 3))
    count = ground.reshape(rows, 2, columns, 2).sum((1, 3)).astype(np.float32)
    out, known = np.full((rows, columns), np.nan, np.float32), np.zeros((rows, columns), bool)
    for reach in (0.8, 2.0, 5.0, 12.0):
        weight = nd.gaussian_filter(count, reach)
        fill = ~known & (weight > 0.1)
        out[fill] = (nd.gaussian_filter(total, reach) / np.maximum(weight, 1e-6))[fill]
        known |= fill
    out[~known & (nd.uniform_filter((light > 0).reshape(rows, 2, columns, 2).any((1, 3)).astype(np.float32), 31) > 0.1)] = 0.0
    return out


def spread(colors, known):
    """Fills what is not known from the closest known colours, by way of ever coarser pictures."""
    weight = known.astype(np.float32)
    levels = [(colors * weight[..., None], weight)]
    while min(levels[-1][1].shape) > 10:
        total, weight = levels[-1]
        rows, columns = (n // 2 * 2 for n in weight.shape)
        halves = lambda v, r=rows, c=columns: v[:r, :c].reshape(r // 2, 2, c // 2, 2, *v.shape[2:]).sum((1, 3))  # noqa: E731
        total, weight = halves(total), halves(weight)
        # a few known spots are enough, more do not count for more
        levels.append((total / np.maximum(weight, 1.0)[..., None], np.minimum(weight, 1.0)))
    total, weight = levels.pop()
    out = total / np.maximum(weight, 1e-3)[..., None]
    for total, weight in reversed(levels):
        coarse = doubled(out, weight.shape)
        out = total + coarse * (1 - np.minimum(weight, 1.0))[..., None]
    return out


def doubled(values, shape):
    """Twice as many rows and columns, with values in between."""
    for axis, size in ((0, shape[0]), (1, shape[1])):
        at = np.clip((np.arange(size) + 0.5) / 2 - 0.5, 0, values.shape[axis] - 1)
        first = np.minimum(at.astype(int), max(values.shape[axis] - 2, 0))
        share = (at - first).astype(np.float32).reshape((-1, 1, 1) if axis == 0 else (1, -1, 1))
        values = np.take(values, first, axis) * (1 - share) + np.take(values, np.minimum(first + 1, values.shape[axis] - 1), axis) * share
    return values


def blocks(values):
    """Means over blocks of QUARTER by QUARTER pixels."""
    n = PIXELS // QUARTER
    return values.reshape(n, QUARTER, n, QUARTER).mean((1, 3), dtype=np.float32)


def crowns(scanned):
    """The share of tree crowns within 15 m, at the resolution of the photo."""
    about = json.load(open(f"{GROUND}/canopy_{CANOPY}.json"))
    heights = np.fromfile(f"{GROUND}/canopy_{CANOPY}.r8", np.uint8).reshape(about["count"], about["count"])
    share = nd.uniform_filter((heights >= 4).astype(np.float32), max(int(31 / about["step"]) // 2 * 2 + 1, 3))
    share = to_pixels(share, about["west"], about["north"], about["step"])
    if not scanned.any():
        return share
    trees = (np.load(f"{SCAN}/veg.npy", mmap_mode="r")[:] > 0) & (np.nan_to_num(np.load(f"{SCAN}/hag.npy", mmap_mode="r")) > 3)
    rows, columns = (n // 2 for n in trees.shape)
    trees = trees.reshape(rows, 2, columns, 2).any((1, 3))
    # a few points on roofs are called plants by mistake
    roofs = (np.load(f"{SCAN}/b6.npy", mmap_mode="r")[:] > 0).reshape(rows, 2, columns, 2).any((1, 3))
    trees &= nd.uniform_filter(roofs.astype(np.float32), 9) < 0.2
    return np.where(scanned, to_pixels(nd.uniform_filter(trees.astype(np.float32), 31), SCAN_WEST, SCAN_NORTH), share)


def on_map(name, wanted=None):
    """The kind and the points in metres of every line and area that the map has of the wanted kinds. An area ends where it begins."""
    table = pq.read_table(f"{MAP}/{name}.parquet", columns=["class", "geometry"])
    if wanted:
        table = table.filter(pc.is_in(table["class"], pa.array(list(wanted))))
    turn = pyproj.Transformer.from_crs("EPSG:4326", "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m", always_xy=True)
    for kind, shape in zip(table["class"].to_pylist(), shapely.from_wkb(table["geometry"].to_numpy(zero_copy_only=False))):
        for part in shapely.get_parts(shape):
            points = shapely.get_coordinates(part.exterior if part.geom_type == "Polygon" else part)
            yield kind, np.column_stack(turn.transform(points[:, 0], points[:, 1]))


def areas(name, wanted=None):
    return [(points, []) for _, points in on_map(name, wanted) if len(points) > 3 and (points[0] == points[-1]).all()]


def roads():
    """The map's roads as bands: all of them, and those outside car parks and yards. The photo alone would take fresh black asphalt for a shadow."""
    canvases = [Image.new("L", (PIXELS, PIXELS)) for _ in range(2)]
    pens = [ImageDraw.Draw(c) for c in canvases]
    for kind, points in on_map("segment", ROADS):
        for pen in pens[:1 if kind == "service" else 2]:
            pen.line([((e - WEST) * SCALE, (NORTH - n) * SCALE) for e, n in points], fill=1, width=max(int(round(2 * ROADS[kind] * SCALE)), 1), joint="curve")
    return [np.asarray(c).astype(bool) for c in canvases]


def outlines():
    """Every building, also those of the city around."""
    data = np.load(f"{REPO}/assets/city/outlines.npz")
    ring = np.split(data["points"].astype(float), np.cumsum(data["counts"])[:-1])
    return [(b["points"], []) for b in json.load(open(f"{REPO}/data/airport/buildings.json"))["items"]] + [(r, []) for r in ring]


def without_specks(paved, seen):
    """Patches of lawn or pavement that nobody has seen, because cars or shadows lay on them, and that are too small to be real, join
    what lies around them. Works on every second pixel."""
    small, clear = paved[::2, ::2].copy(), seen[::2, ::2]
    cell = 4 / SCALE ** 2
    for value, least in ((False, 120.0), (True, 40.0)):
        labels, count = nd.label(small == value)
        sizes = np.bincount(labels.ravel(), minlength=count + 1)
        shown = np.bincount(labels.ravel(), clear.ravel(), count + 1) / np.maximum(sizes, 1)
        drop = (sizes * cell < least) & ((shown < 0.6) | (sizes * cell < 12))
        drop[0] = False
        small[drop[labels]] = not value
    return np.repeat(np.repeat(small, 2, 0), 2, 1)


def in_strips(work):
    """Calls `work` for 16 strips of the photo with a margin around each, and puts the middles together."""
    high, margin = PIXELS // 16, 24

    def one(k):
        first = max(k * high - margin, 0)
        out = work(slice(first, min((k + 1) * high + margin, PIXELS)))
        return [part[k * high - first:k * high - first + high] for part in out]
    parts = each(one, range(16))
    return [np.concatenate([p[k] for p in parts]) for k in range(len(parts[0]))]


def main():
    photo = np.asarray(Image.open(f"{GROUND}/{SOURCE}").convert("RGB"))
    plan = json.load(open(f"{REPO}/tools/ground/paving.json"))
    airfield = draw([(p["points"], p["holes"]) for p in json.load(open(f"{GROUND}/pavement.json"))["items"]]).astype(bool)
    forced = {kind: draw([(p["points"], []) for p in plan["landside"] if p["kind"] == kind]).astype(bool) & ~airfield for kind in FORCED}
    # water and banks of broken rock look like nothing else and stay as they are
    water = draw([(p["points"], p.get("holes", [])) for p in json.load(open(f"{REPO}/data/airport/water.json"))["items"]] + areas("water")
                 + [(p["points"], []) for p in plan["ponds"]]).astype(bool)
    kept = nd.binary_dilation(water | draw([(p["points"], []) for p in plan["kept"]]).astype(bool), iterations=int(4 * SCALE)) & ~airfield
    roofs = draw(outlines()).astype(bool)
    streets, public = roads()
    streets &= ~airfield
    lightness = np.concatenate(each(lambda strip: lab(photo[strip])[0], [slice(k, k + 640) for k in range(0, PIXELS, 640)]))
    if SHEET == "near":
        grids, light = np.load(f"{GROUND}/shade.npz"), laser_light()
        scanned = to_pixels((~np.isnan(light)).astype(np.uint8), SCAN_WEST, SCAN_NORTH).astype(bool)
        dull = to_pixels(np.nan_to_num(light, nan=9999.0) < 2450, SCAN_WEST, SCAN_NORTH)
        shadow = to_pixels((grids["shade"] > 0) | (grids["tall"] > 16))
        beside_tall = to_pixels(nd.uniform_filter((grids["tall"] > 20).astype(np.float32), 41) > 1e-4)
    else:
        scanned, dull, shadow, beside_tall = (np.zeros((PIXELS, PIXELS), bool) for _ in range(4))
    woods = crowns(scanned)
    dark = nd.binary_opening((nd.gaussian_filter(lightness, 0.8) < DARK) & (woods < 0.4) & ~streets, iterations=1)
    del lightness
    # out on the airfield nothing stands about, and what looks odd or dark there is real: weeds, ditches, ponds
    lots = draw(areas("infrastructure", ["parking"])).astype(bool)
    busy = nd.binary_dilation((roofs | lots | public)[::4, ::4], iterations=int(40 * SCALE / 4))
    quiet = np.repeat(np.repeat(~busy, 4, 0), 4, 1) & draw([(p["points"], p.get("holes", [])) for p in json.load(open(f"{REPO}/data/airport/boundary.json"))["items"]]).astype(bool)
    hidden = nd.binary_dilation((shadow & scanned & (~quiet | beside_tall)) | roofs | (dark & ~quiet), iterations=2 if SHEET == "mid" else 3)
    # beside the airfield's pavement the photo is a blur of both
    rim = nd.binary_dilation(airfield, iterations=4) & ~airfield
    say("read")

    def classes(strip):
        light, _, yellow = lab(photo[strip])
        soft = nd.gaussian_filter(yellow, 0.9)
        grey = (soft < 7.6) & ((nd.gaussian_filter(light, 1.0) > 46) | (soft < 1.5))
        return [nd.binary_closing(nd.binary_opening(grey, iterations=1), iterations=1)]
    paved, = in_strips(classes)
    unseen = hidden | rim
    # what lies in a shadow is what the laser says, and beyond the scan what lies around it
    around = spread(blocks(paved)[..., None], blocks(~unseen & ~airfield & (woods < 0.4)) > 0.5)[..., 0]
    measured = scanned & ~quiet
    paved = np.where(unseen, np.where(measured, dull, np.repeat(np.repeat(around > 0.5, QUARTER, 0), QUARTER, 1)), paved)
    paved |= streets & (unseen | (SHEET == "mid"))
    paved = without_specks(paved, ~(unseen | airfield))
    paved |= forced["concrete"] | forced["asphalt"]
    paved &= ~forced["lawn"]
    paved = np.concatenate([part for part, in each(lambda k: (nd.gaussian_filter(paved[max(k - 8, 0):k + 648].astype(np.float32), 1.3)[k - max(k - 8, 0):][:640] > 0.5,), range(0, PIXELS, 640))])
    # where nothing has been measured, lawn and pavement run into each other, as an edge would be invented
    guessed = unseen & ~measured & ~streets & ~airfield
    unknown = unseen | airfield
    for mask in forced.values():
        unknown |= mask
    say("classes", f"{(paved & ~airfield).mean():.1%} paved, {(unknown & ~airfield).mean():.1%} unknown")

    small = np.stack(each(lambda k: blocks(photo[..., k]), range(3)), -1)
    levels = np.stack(lab(np.clip(small, 0, 255).astype(np.uint8)), -1)
    shady = levels[..., 0] < (35.0 if SHEET == "mid" else 32.0)
    bases, noises = [], []
    for kind in (PAVED, LAWN):
        own = paved if kind == PAVED else ~paved
        known = (blocks(own & ~unknown & ~kept) > 0.75) & ~shady
        base = spread(small, known)
        for limits in ((9, 6, 6), (6, 5, 5)):
            # what stands out from its surroundings is a car, paint or rubbish
            wide = np.stack(each(lambda k: np.repeat(np.repeat(nd.median_filter(base[::2, ::2, k], size=5), 2, 0), 2, 1), range(3)), -1)
            plain = np.stack(lab(np.clip(wide, 0, 255).astype(np.uint8)), -1)
            strange = (np.abs(levels - plain) > (np.array(limits) if kind == PAVED else np.array((16, 9, 14)))).any(-1)
            base = spread(small, known & ~strange)
        base = np.stack(each(lambda k: nd.gaussian_filter(nd.median_filter(base[..., k], size=5), 1.0), range(3)), -1)
        bases.append(base)
        noises.append(4.0 if kind == PAVED else 7.0)
        say("colours of", ("pavement", "lawns")[kind])

    keep_woods = np.clip((woods - 0.35) / 0.2, 0, 1)
    keep_woods[roofs] = 0.0
    for mask in forced.values():
        keep_woods[mask] = 0.0
    keep_woods[kept] = 1.0
    random = np.random.default_rng(5)
    tile = sum(w * nd.gaussian_filter(random.normal(0, 1, (1024, 1024)), r, mode="wrap") * r * 3.5 for w, r in ((0.55, 0.7), (0.55, 1.8), (0.5, 5.0))).astype(np.float32)

    def finish(strip):
        rows = np.arange(strip.start, strip.stop)
        view = photo[strip].astype(np.float32)
        at = np.clip((rows + 0.5) / QUARTER - 0.5, 0, PIXELS // QUARTER - 1)
        first = np.minimum(at.astype(int), PIXELS // QUARTER - 2)
        share = (at - first).astype(np.float32)[:, None, None]
        own = paved[strip].astype(np.float32)
        between = around[first] * (1 - share[..., 0]) + around[first + 1] * share[..., 0]
        between = np.clip((nd.zoom(between, (1, QUARTER), order=1, grid_mode=True, mode="nearest") - 0.3) / 0.4, 0, 1)
        own = np.where(guessed[strip], between, own)[..., None]
        pattern = np.tile(tile, (2, 10))[strip.start % 1024:strip.start % 1024 + len(rows), :PIXELS]
        fill = np.zeros_like(view)
        for kind, base in enumerate(bases):
            band = base[first] * (1 - share) + base[first + 1] * share
            wide = np.stack([nd.zoom(band[..., k], (1, QUARTER), order=1, grid_mode=True, mode="nearest") for k in range(3)], -1)
            fill += (wide + (pattern * noises[kind])[..., None]) * (own if kind == PAVED else 1 - own)
        own = paved[strip]
        for kind, mask in forced.items():
            inside = mask[strip]
            fill[inside] = (np.array(FORCED[kind], np.float32) + (pattern * noises[PAVED])[..., None])[inside]
        light, red, yellow = lab(photo[strip])
        base_light, base_red, base_yellow = lab(np.clip(fill - (pattern * 5.0)[..., None], 0, 255).astype(np.uint8))
        odd = np.where(own, (np.abs(light - base_light) > 7) | (np.abs(red - base_red) > 5) | (np.abs(yellow - base_yellow) > 5.5),
                       (np.abs(light - base_light) > 24) | (np.abs(red - base_red) > 11) | (yellow - base_yellow < -13))
        cars = own & ~(unknown | streets)[strip] & ((light - base_light > 9) | (np.abs(red - base_red) > 6) | (np.abs(yellow - base_yellow) > 7))
        cars = np.where(cars, 255, np.where(own & (light - base_light < -11), 128, 0)).astype(np.uint8)
        # further away the game has no cars, so those of the photo stay
        odd = (nd.binary_dilation(odd, iterations=1) & ~quiet[strip] & (SHEET != "mid")) | unknown[strip]
        blend = np.clip(nd.gaussian_filter(odd.astype(np.float32), 1.1) * 1.7, 0, 1)
        blend[unknown[strip]] = 1.0
        blend = blend * (1 - keep_woods[strip])
        blend[airfield[strip]] = 0.0
        return [np.clip(view * (1 - blend[..., None]) + fill * blend[..., None], 0, 255).astype(np.uint8), (blend > 0.5), cars]
    clean, changed, cars = in_strips(finish)
    if SHEET == "mid":
        clean = with_approaches(clean)
    else:
        # the strip along a roof's edge is often a piece of the roof
        cars[nd.binary_dilation(roofs, iterations=5)] = 0
        Image.fromarray(cars).save(f"{GROUND}/cars_{SHEET}.png")
    Image.fromarray(clean).save(f"{GROUND}/{RESULT}", quality=92)
    say("cleaned", f"{changed.mean():.1%} of the photo")
    if SHEET == "near":
        write_yards(paved & ~airfield & ~kept & (woods < 0.35), water & ~airfield, clean)


def with_approaches(clean):
    """The sharper photos of the ground under the approaches, where there are any, faded in over 60 m."""
    clean = clean.copy()
    for name, west, north in (("north", -1800.0, 8680.0), ("south", -3600.0, -3200.0)):
        try:
            sheet = Image.open(f"{GROUND}/photo_{name}.jpg")
        except FileNotFoundError:
            continue
        count = int(round(sheet.width / 2))
        sharp = np.asarray(sheet.resize((count, count), Image.BOX))
        with Image.open(f"{GROUND}/{name}.jpg") as source:
            seen = nd.binary_erosion(np.asarray(source.resize((count, count), Image.BOX)).max(-1) > 8, np.ones((5, 5)), border_value=0)
        share = np.clip(nd.distance_transform_edt(nd.binary_closing(np.pad(seen, 1), iterations=8)[1:-1, 1:-1]) / (60 * SCALE), 0, 1)[..., None]
        row, column = int(round((NORTH - north) * SCALE)), int(round((west - WEST) * SCALE))
        top, left = max(row, 0), max(column, 0)
        bottom, right = min(row + count, PIXELS), min(column + count, PIXELS)
        part = (slice(top - row, bottom - row), slice(left - column, right - column))
        place = (slice(top, bottom), slice(left, right))
        clean[place] = (clean[place] * (1 - share[part]) + sharp[part] * share[part]).astype(np.uint8)
    return clean


def write_yards(yards, water, clean):
    """The fourth channel of the ground map: 128 is ground, up to 255 the share of yards, down to 0 the share of water. Both are soft
    enough for an edge to run straight between two pixels."""
    # banks of broken rock are as grey as asphalt, but speckled
    grey = clean[::2, ::2].mean(-1, dtype=np.float32)
    mean = nd.uniform_filter(grey, 7)
    speckled = nd.uniform_filter(grey * grey, 7) - mean * mean > 11.0 ** 2
    yards = nd.gaussian_filter((yards[::2, ::2] & ~nd.binary_opening(speckled, iterations=2)).astype(np.float32), 0.9)
    water = nd.gaussian_filter(water[::2, ::2].astype(np.float32), 0.9)
    with Image.open(f"{GROUND}/ground.png") as sheet:
        colours = np.asarray(sheet.convert("RGB"))
    alpha = Image.fromarray(np.clip(128 + 127 * yards * (water < 0.01) - 128 * water, 0, 255).astype(np.uint8)).resize(colours.shape[:2], Image.BILINEAR)
    Image.fromarray(np.dstack([colours, np.asarray(alpha)])).save(f"{GROUND}/ground.png")
    say("yards", f"{(yards > 0.5).mean() * SIZE * SIZE / 1e6:.2f} square km, water {(water > 0.5).mean() * SIZE * SIZE / 1e6:.2f}")


if __name__ == "__main__":
    main()
