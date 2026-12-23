"""Takes shadows, single trees, cars and building sites out of the near aerial photo outside the airfield's pavement.

Run after build_surfaces.py "photo" and "map" and after build_shade.py: python -I clean_land.py GROUND_FOLDER REPOSITORY SCAN_FOLDER
Reads photo_paved.jpg, shade.npz, pavement.json and the grids of the laser scan (scan.py). Writes photo_near.jpg and adds
the share of yards to ground.png.
The game casts its own shadows and stands its own trees, cars and buildings there, so the photo must show the bare ground.
Where the photo cannot tell what lies in a shadow, the scan does: asphalt sends back less than half as much laser light as grass.
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO, SCAN = sys.argv[1:4]
WEST, NORTH, SIZE = -3040.0, 2740.0, 6080.0
SCAN_WEST, SCAN_NORTH = -2000, 2400
PIXELS = 10240
SCALE = PIXELS / SIZE
QUARTER = 4  # broad colours are worked out on blocks of this many pixels
PAVED, LAWN = 0, 1
FORCED = {"concrete": (178.0, 178.0, 172.0), "asphalt": (150.0, 153.0, 154.0), "lawn": (132.0, 124.0, 92.0)}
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


def to_pixels(grid):
    """A map with one cell a metre at the resolution of the photo."""
    at = np.clip(((np.arange(PIXELS) + 0.5) / SCALE).astype(int), 0, int(SIZE) - 1)
    return grid[at][:, at]


def laser_light():
    """How much laser light the bare ground sends back, for each metre of the photo. Gaps take the value of what lies around them, and
    the ground under large roofs counts as paved. Beyond the scan there is nothing (nan)."""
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
    whole = np.full((int(SIZE), int(SIZE)), np.nan, np.float32)
    top, left = int(NORTH) - SCAN_NORTH, SCAN_WEST - int(WEST)
    whole[top:top + rows, left:left + columns] = out
    return whole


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


def crowns():
    """The share of tree crowns within 15 m, for each metre of the photo."""
    trees = (np.load(f"{SCAN}/veg.npy", mmap_mode="r")[:] > 0) & (np.nan_to_num(np.load(f"{SCAN}/hag.npy", mmap_mode="r")) > 3)
    rows, columns = (n // 2 for n in trees.shape)
    trees = trees.reshape(rows, 2, columns, 2).any((1, 3))
    # a few points on roofs are called plants by mistake
    roofs = (np.load(f"{SCAN}/b6.npy", mmap_mode="r")[:] > 0).reshape(rows, 2, columns, 2).any((1, 3))
    trees &= nd.uniform_filter(roofs.astype(np.float32), 9) < 0.2
    share = nd.uniform_filter(trees.astype(np.float32), 31)
    whole = np.zeros((int(SIZE), int(SIZE)), np.float32)
    top, left = int(NORTH) - SCAN_NORTH, SCAN_WEST - int(WEST)
    whole[top:top + rows, left:left + columns] = share
    return whole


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
    photo = np.asarray(Image.open(f"{GROUND}/photo_paved.jpg"))
    airfield = draw([(p["points"], p["holes"]) for p in json.load(open(f"{GROUND}/pavement.json"))["items"]]).astype(bool)
    forced = {kind: draw([(p["points"], []) for p in json.load(open(f"{REPO}/tools/ground/paving.json"))["landside"] if p["kind"] == kind]).astype(bool) & ~airfield for kind in FORCED}
    grids, light, woods = np.load(f"{GROUND}/shade.npz"), laser_light(), crowns()
    scanned = to_pixels(~np.isnan(light))
    dull = to_pixels(np.nan_to_num(light, nan=9999.0) < 2450)
    hidden = to_pixels((grids["shade"] > 0) | (grids["tall"] > 4))
    roofs = draw([(b["points"], []) for b in json.load(open(f"{REPO}/data/airport/buildings.json"))["items"]]).astype(bool)
    hidden = nd.binary_dilation(hidden | roofs, iterations=3)
    # beside the airfield's pavement the photo is a blur of both
    rim = nd.binary_dilation(airfield, iterations=4) & ~airfield
    say("read")

    def classes(strip):
        lightness, _, yellow = lab(photo[strip])
        soft = nd.gaussian_filter(yellow, 0.9)
        grey = (soft < 7.6) & ((nd.gaussian_filter(lightness, 1.0) > 46) | (soft < 1.5))
        paved = np.where(hidden[strip] | rim[strip], dull[strip], grey)
        return [nd.binary_closing(nd.binary_opening(paved, iterations=1), iterations=1)]
    paved, = in_strips(classes)
    paved = without_specks(paved, ~(hidden | rim | airfield))
    paved |= forced["concrete"] | forced["asphalt"]
    paved &= ~forced["lawn"]
    unknown = hidden | rim | airfield
    for mask in forced.values():
        unknown |= mask
    say("classes", f"{(paved & scanned & ~airfield).mean():.1%} paved, {(unknown & scanned & ~airfield).mean():.1%} unknown")

    small = np.stack(each(lambda k: blocks(photo[..., k]), range(3)), -1)
    levels = np.stack(lab(np.clip(small, 0, 255).astype(np.uint8)), -1)
    bases, noises = [], []
    for kind in (PAVED, LAWN):
        own = paved if kind == PAVED else ~paved
        known = blocks(own & ~unknown) > 0.75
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

    keep_woods = to_pixels(np.clip((woods - 0.35) / 0.2, 0, 1).astype(np.float32))
    for mask in forced.values():
        keep_woods[mask] = 0.0
    random = np.random.default_rng(5)
    tile = sum(w * nd.gaussian_filter(random.normal(0, 1, (1024, 1024)), r, mode="wrap") * r * 3.5 for w, r in ((0.55, 0.7), (0.55, 1.8), (0.5, 5.0))).astype(np.float32)

    def finish(strip):
        rows = np.arange(strip.start, strip.stop)
        view = photo[strip].astype(np.float32)
        at = np.clip((rows + 0.5) / QUARTER - 0.5, 0, PIXELS // QUARTER - 1)
        first = np.minimum(at.astype(int), PIXELS // QUARTER - 2)
        share = (at - first).astype(np.float32)[:, None, None]
        own = paved[strip]
        pattern = np.tile(tile, (2, 10))[strip.start % 1024:strip.start % 1024 + len(rows), :PIXELS]
        fill = np.empty_like(view)
        for kind, base in enumerate(bases):
            band = base[first] * (1 - share) + base[first + 1] * share
            wide = np.stack([nd.zoom(band[..., k], (1, QUARTER), order=1, grid_mode=True, mode="nearest") for k in range(3)], -1)
            mine = own if kind == PAVED else ~own
            fill[mine] = (wide + (pattern * noises[kind])[..., None])[mine]
        for kind, mask in forced.items():
            inside = mask[strip]
            fill[inside] = (np.array(FORCED[kind], np.float32) + (pattern * noises[PAVED])[..., None])[inside]
        lightness, red, yellow = lab(photo[strip])
        base_light, base_red, base_yellow = lab(np.clip(fill - (pattern * 5.0)[..., None], 0, 255).astype(np.uint8))
        odd = np.where(own, (np.abs(lightness - base_light) > 7) | (np.abs(red - base_red) > 5) | (np.abs(yellow - base_yellow) > 5.5),
                       (np.abs(lightness - base_light) > 24) | (np.abs(red - base_red) > 11) | (yellow - base_yellow < -13))
        odd = nd.binary_dilation(odd, iterations=1) | unknown[strip]
        blend = np.clip(nd.gaussian_filter(odd.astype(np.float32), 1.1) * 1.7, 0, 1)
        blend[unknown[strip]] = 1.0
        blend = blend * scanned[strip] * (1 - keep_woods[strip])
        blend[airfield[strip]] = 0.0
        return [np.clip(view * (1 - blend[..., None]) + fill * blend[..., None], 0, 255).astype(np.uint8), (blend > 0.5)]
    clean, changed = in_strips(finish)
    Image.fromarray(clean).save(f"{GROUND}/photo_near.jpg", quality=92)
    # the ground map takes the yards as its fourth channel, soft enough for the edge to run straight between two pixels
    yards = nd.gaussian_filter((paved & ~airfield)[::2, ::2].astype(np.float32), 0.9)
    with Image.open(f"{GROUND}/ground.png") as sheet:
        colours = np.asarray(sheet.convert("RGB"))
    alpha = Image.fromarray((yards * 255).astype(np.uint8)).resize(colours.shape[:2], Image.BILINEAR)
    Image.fromarray(np.dstack([colours, np.asarray(alpha)])).save(f"{GROUND}/ground.png")
    say("cleaned", f"{changed.mean():.1%} of the photo")


if __name__ == "__main__":
    main()
