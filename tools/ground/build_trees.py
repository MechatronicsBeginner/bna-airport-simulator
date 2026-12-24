"""Places every tree around BNA where the canopy height map and the aerial photo say it stands.

Run: /tmp/venv/bin/python -I build_trees.py GROUND_FOLDER REPOSITORY
Writes assets/trees/trees.bin, 12 bytes a tree, little-endian: east (float32, m), north (float32, m),
height (uint8, 0.2 m), kind (uint8, the cell in the tree atlas), tint (uint8), layer (uint8).
The records are sorted by 500 m tile and layer; assets/trees/tiles.json gives each tile's first record and count.

Reads the ring's outlines from assets/city/outlines.npz, so run build_city.py first. Beside the ring's buildings, out to
4,500 m, a record is one tree too.

In the near square a record is one tree. Further out it is a card that stands for a small group, and the
further from the airport, the wider apart the cards are (TreeView widens them to match, from tiles.json).
Under the approaches, where aircraft fly low, there are both: single trees for a camera close by (layer 1), and groups
for one further away (layer 2). Everything else is layer 0 and always drawn.
"""
import json
import multiprocessing
import sys
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from scipy import ndimage

SEED = 615
TILE = 500.0
LIMIT = 450_000  # without the single trees under the approaches
# cells of the tree atlas, in the order of tools/trees/grow.py
SPREADING, TALL, VASE, ROUND, SYCAMORE, OAK, CEDAR, CEDAR_BROAD, PINE, THICKET, GROUP_A, GROUP_B = range(12)
# near square: distance between trees as a share of their height, and the least
CROWN, CLOSEST = 0.42, 4.9
# far square: (up to this many metres from the airport, east or north, metres between cards)
RINGS = [(4500.0, 16.0), (6500.0, 29.0), (9500.0, 55.0)]
ROOM = {"pavement": 6.0, "building": 1.5, "water": 0.0}
# single trees beside the ring's houses: out to this far, this close to a building, and wider apart than in the near square
YARD_REACH, YARD_SIDE, YARD_SPREAD = 4500.0, 45.0, 1.5
# single trees under the approaches: out to this far from the threshold, this far to each side there and at the far end, and
# how much wider apart than in the near square
PATH_LONG, PATH_WIDE, PATH_SPREAD = 6500.0, (1000.0, 1400.0), 1.2
ALWAYS, SINGLE, GROUP = range(3)

Image.MAX_IMAGE_PIXELS = None


def ring_outlines(repository):
    """The buildings of the ring under the approaches, from build_city.py."""
    data = np.load(repository / "assets" / "city" / "outlines.npz")
    return [shapely.Polygon(ring) for ring in np.split(data["points"].astype(float), np.cumsum(data["counts"])[:-1])]


def polygons(path):
    """The outlines of one table, with their holes."""
    found = []
    for item in json.loads(path.read_text())["items"]:
        ring = np.array(item["points"], float).reshape(-1, 2)
        holes = [np.array(h, float).reshape(-1, 2) for h in item.get("holes", []) if len(h) >= 6]
        shape = shapely.Polygon(ring, holes)
        found.append(shape if shape.is_valid else shapely.make_valid(shape))
    return found


class Ground:
    """Where nothing may grow."""

    def __init__(self, ground, repository):
        data = repository / "data" / "airport"
        pavement = repository / "assets" / "ground" / "pavement.json"
        shapes = []
        for name, path in (("pavement", pavement if pavement.exists() else ground / "pavement.json"),
                           ("building", data / "buildings.json"), ("water", data / "water.json")):
            shapes += [s.buffer(ROOM[name], quad_segs=2) if ROOM[name] else s for s in polygons(path)]
        ring = ring_outlines(repository)
        self.houses = shapely.STRtree(ring)
        shapes += [s.buffer(ROOM["building"], quad_segs=2) for s in ring]
        self.taken = shapely.STRtree(shapes)
        self.airfield = shapely.union_all(polygons(data / "boundary.json"))
        shapely.prepare(self.airfield)

    def beside_house(self, east, north, reach):
        """Which places lie within `reach` metres of a building of the ring."""
        found = np.zeros(len(east), bool)
        found[self.houses.query(shapely.points(east, north), predicate="dwithin", distance=reach)[0]] = True
        return found

    def free(self, east, north, height):
        keep = np.ones(len(east), bool)
        hit = self.taken.query(shapely.points(east, north), predicate="intersects")[0]
        keep[hit] = False
        # the height map takes signs and vehicles on the airfield's lawns for bushes
        keep &= ~((height < 4.0) & shapely.contains_xy(self.airfield, east, north))
        return keep


class Photo:
    """The colour around a place, from an aerial photo of December."""

    def __init__(self, path, west, north, size, pixels):
        self.west, self.north, self.step = west, north, size / pixels
        self.pixels = np.asarray(Image.open(path).convert("RGB").resize((pixels, pixels), Image.BOX))

    def at(self, east, north):
        column = np.clip(((east - self.west) / self.step).astype(int), 0, self.pixels.shape[1] - 1)
        row = np.clip(((self.north - north) / self.step).astype(int), 0, self.pixels.shape[0] - 1)
        return self.pixels[row, column].astype(float)


def canopy(ground, name):
    about = json.loads((ground / f"canopy_{name}.json").read_text())
    n = about["count"]
    return np.fromfile(ground / f"canopy_{name}.r8", np.uint8).reshape(n, n), about


def space(east, north, height):
    """Takes places in the order given and drops those too close to one already taken."""
    cell = 8.0
    taken = {}
    keep = np.zeros(len(east), bool)
    apart = np.maximum(CLOSEST, CROWN * height)
    for i, (x, y, s) in enumerate(zip(east.tolist(), north.tolist(), apart.tolist())):
        column, row = int(x // cell), int(y // cell)
        reach = int(s // cell) + 1
        limit = s * s
        clear = True
        for c in range(column - reach, column + reach + 1):
            for r in range(row - reach, row + reach + 1):
                for px, py in taken.get((c, r), ()):
                    if (px - x) * (px - x) + (py - y) * (py - y) < limit:
                        clear = False
                        break
                if not clear:
                    break
            if not clear:
                break
        if clear:
            keep[i] = True
            taken.setdefault((column, row), []).append((x, y))
    return keep


def near_trees(ground, land, random):
    """One record a tree: the peaks of the height map first, then whatever room is left under the canopy."""
    heights, about = canopy(ground, "near")
    smooth = ndimage.gaussian_filter(heights.astype(np.float32), 1.0)
    peaks = (smooth >= ndimage.maximum_filter(smooth, 5)) & (heights >= 2)
    rows, columns = np.nonzero(peaks)
    order = np.argsort(-(smooth[rows, columns] + random.random(len(rows))), kind="stable")
    rows, columns = rows[order], columns[order]
    # one jittered try in every 3 m square fills flat canopy, which has no peaks
    count = heights.shape[0] // 3
    fill_rows = np.repeat(np.arange(count) * 3, count) + random.integers(0, 3, count * count)
    fill_columns = np.tile(np.arange(count) * 3, count) + random.integers(0, 3, count * count)
    wooded = heights[fill_rows, fill_columns] >= 2
    order = random.permutation(int(wooded.sum()))
    rows = np.concatenate([rows, fill_rows[wooded][order]])
    columns = np.concatenate([columns, fill_columns[wooded][order]])
    east = about["west"] + (columns + 0.5) * about["step"] + random.uniform(-0.4, 0.4, len(rows))
    north = about["north"] - (rows + 0.5) * about["step"] + random.uniform(-0.4, 0.4, len(rows))
    tall = ndimage.maximum_filter(heights, 3)[rows, columns].astype(float)
    keep = land.free(east, north, tall)
    east, north, tall = east[keep], north[keep], tall[keep]
    keep = space(east, north, tall)
    return east[keep], north[keep], tall[keep]


def far_trees(ground, land, random, near_box):
    """One record a group, on a jittered grid that widens with the distance from the airport."""
    heights, about = canopy(ground, "far")
    wooded = ndimage.uniform_filter((heights >= 4).astype(np.float32), 3)
    top = ndimage.maximum_filter(heights, 3)
    west, south, span = about["west"], about["north"] - about["count"] * about["step"], about["count"] * about["step"]
    all_east, all_north, all_tall = [], [], []
    inner = 0.0
    for outer, apart in RINGS:
        count = int(span / apart)
        jitter = random.uniform(0.15, 0.85, (2, count, count))
        east = (west + (np.arange(count)[None, :] + jitter[0]) * apart).ravel()
        north = (south + (np.arange(count)[:, None] + jitter[1]) * apart).ravel()
        ring = np.maximum(np.abs(east), np.abs(north))
        inside_near = (east > near_box[0]) & (east < near_box[1]) & (north > near_box[2]) & (north < near_box[3])
        keep = (ring >= inner) & (ring < outer) & ~inside_near
        east, north = east[keep], north[keep]
        column = np.clip(((east - west) / about["step"]).astype(int), 0, about["count"] - 1)
        row = np.clip(((about["north"] - north) / about["step"]).astype(int), 0, about["count"] - 1)
        # a card goes where enough of its patch is wooded; single trees get one by chance
        keep = (top[row, column] >= 5) & (wooded[row, column] > random.uniform(0.1, 0.55, len(east)))
        all_east.append(east[keep])
        all_north.append(north[keep])
        all_tall.append(top[row, column][keep].astype(float))
        inner = outer
    east, north, tall = np.concatenate(all_east), np.concatenate(all_north), np.concatenate(all_tall)
    keep = land.free(east, north, tall)
    return east[keep], north[keep], tall[keep]


def yard_trees(ground, land, random, near_box, room):
    """Single trees in the yards of the ring, at most `room` of them."""
    heights, about = canopy(ground, "far")
    rows, columns = np.nonzero(heights >= 4)
    east = about["west"] + (columns + random.uniform(0.1, 0.9, len(rows))) * about["step"]
    north = about["north"] - (rows + random.uniform(0.1, 0.9, len(rows))) * about["step"]
    inside_near = (east > near_box[0]) & (east < near_box[1]) & (north > near_box[2]) & (north < near_box[3])
    keep = (np.maximum(np.abs(east), np.abs(north)) < YARD_REACH) & ~inside_near
    east, north, tall = east[keep], north[keep], heights[rows, columns][keep].astype(float)
    keep = land.beside_house(east, north, YARD_SIDE)
    east, north, tall = east[keep], north[keep], tall[keep]
    # a crown may hang over a roof's edge, but not sit on the house
    keep = land.free(east, north, tall)
    keep[land.houses.query(shapely.points(east, north), predicate="dwithin", distance=3.0)[0]] = False
    east, north, tall = east[keep], north[keep], tall[keep]
    order = random.permutation(len(east))
    east, north, tall = east[order], north[order], tall[order]
    keep = space(east, north, tall * YARD_SPREAD)
    east, north, tall = east[keep][:room], north[keep][:room], tall[keep][:room]
    return east, north, tall


def approaches(repository):
    """The ground under the last miles before each runway end."""
    lines = [line.split("\t") for line in (repository / "data" / "airport" / "runways.tsv").read_text().splitlines() if line[0] != "#"]
    column = {name.split(" [")[0]: k for k, name in enumerate(lines[0])}
    ends = {row[column["end"]]: np.array([float(row[column["east"]]), float(row[column["north"]])]) for row in lines[1:]}
    opposite = {row[column["end"]]: row[column["opposite"]] for row in lines[1:]}
    paths = []
    for name, start in ends.items():
        out = start - ends[opposite[name]]
        out /= np.hypot(*out)
        side = np.array([out[1], -out[0]])
        corners = [start + side * PATH_WIDE[0], start + out * PATH_LONG + side * PATH_WIDE[1], start + out * PATH_LONG - side * PATH_WIDE[1], start - side * PATH_WIDE[0]]
        paths.append(shapely.Polygon(corners))
    area = shapely.union_all(paths)
    shapely.prepare(area)
    return area


def approach_trees(ground, land, random, near_box, area):
    """One record a tree under the approaches, outside the near square."""
    heights, about = canopy(ground, "far")
    rows, columns = np.nonzero(heights >= 3)
    east = about["west"] + (columns + 0.5) * about["step"]
    north = about["north"] - (rows + 0.5) * about["step"]
    inside_near = (east > near_box[0]) & (east < near_box[1]) & (north > near_box[2]) & (north < near_box[3])
    keep = ~inside_near & shapely.contains_xy(area, east, north)
    rows, columns = rows[keep], columns[keep]
    east = east[keep] + random.uniform(-0.45, 0.45, len(rows)) * about["step"]
    north = north[keep] + random.uniform(-0.45, 0.45, len(rows)) * about["step"]
    tall = heights[rows, columns].astype(float)
    keep = land.free(east, north, tall)
    keep[land.houses.query(shapely.points(east, north), predicate="dwithin", distance=2.5)[0]] = False
    east, north, tall = east[keep], north[keep], tall[keep]
    # the tallest first, as they shade out the others
    order = np.argsort(-(tall + random.uniform(0.0, 6.0, len(tall))))
    east, north, tall = east[order], north[order], tall[order]
    keep = space(east, north, tall * PATH_SPREAD)
    return east[keep], north[keep], tall[keep]


def colours(photo, east, north):
    """Which places look evergreen, and which carry brown leaves."""
    around = sum(photo.at(east + dx, north + dy) for dx in (-1.5, 1.5) for dy in (-1.5, 1.5)) / 4.0
    red, green, blue = around[:, 0], around[:, 1], around[:, 2]
    light = around.mean(1)
    evergreen = (green - red > 6.0) & (green - blue > 5.0) & (light > 30.0) & (light < 92.0)
    rusty = (red - green > 14.0) & (red - blue > 30.0) & (light < 150.0)
    return evergreen, rusty


def near_kinds(photo, random, east, north, tall):
    n = len(east)
    evergreen, rusty = colours(photo, east, north)
    # trees with no other close by grow wide, trees in a wood grow up
    places = np.c_[east, north]
    tree = shapely.STRtree(shapely.points(places))
    pairs = tree.query(shapely.points(places), predicate="dwithin", distance=13.0)
    lonely = np.bincount(pairs[0], minlength=n) <= 3
    # stands: kinds are mixed in patches, not tree by tree
    stand = (np.sin(east / 61.0 + np.sin(north / 83.0) * 2.0) + np.sin(north / 47.0 + np.sin(east / 71.0) * 2.0))
    luck = random.random(n)
    kind = np.select([luck < 0.27, luck < 0.55, luck < 0.76, luck < 0.81], [TALL, VASE, ROUND, SYCAMORE], SPREADING)
    kind = np.where((stand > 0.9) & (random.random(n) < 0.45), TALL, kind)
    open_luck = random.random(n)
    kind = np.where(lonely, np.where(open_luck < 0.45, SPREADING, np.where(open_luck < 0.75, ROUND, VASE)), kind)
    kind = np.where(random.random(n) < np.where(stand < -0.9, 0.1, 0.015), OAK, kind)
    kind = np.where(rusty & (random.random(n) < 0.35), OAK, kind)
    kind = np.where((tall < 6.0) | ((tall < 9.0) & (random.random(n) < 0.35) & ~lonely), THICKET, kind)
    pine = random.random(n) < np.where((tall > 12.0) & (stand > 0.4), 0.45, 0.08)
    needle = np.where(pine & (tall > 8.0), PINE, np.where(random.random(n) < 0.6, CEDAR, CEDAR_BROAD))
    kind = np.where(evergreen, needle, kind)
    return kind.astype(np.uint8)


def far_kinds(photo, random, east, north, tall):
    n = len(east)
    evergreen, rusty = colours(photo, east, north)
    kind = np.where(random.random(n) < 0.5, GROUP_A, GROUP_B)
    kind = np.where(rusty & (random.random(n) < 0.3), OAK, kind)
    kind = np.where(random.random(n) < 0.02, OAK, kind)
    kind = np.where(evergreen, np.where(random.random(n) < 0.75, CEDAR_BROAD, PINE), kind)
    return kind.astype(np.uint8)


def main():
    ground, repository = Path(sys.argv[1]), Path(sys.argv[2])
    random = np.random.default_rng(SEED)
    land = Ground(ground, repository)
    _, about = canopy(ground, "near")
    size = about["count"] * about["step"]
    near_box = (about["west"], about["west"] + size, about["north"] - size, about["north"])
    area = approaches(repository)
    # spacing the trees out is slow, so the approaches have a program of their own
    with multiprocessing.get_context("fork").Pool(1) as pool:
        waiting = pool.apply_async(approach_trees, (ground, land, np.random.default_rng(SEED + 1), near_box, area))
        east, north, tall = near_trees(ground, land, random)
        path_east, path_north, path_tall = waiting.get()
    kind = near_kinds(Photo(ground / "near.jpg", about["west"], about["north"], size, 5120), random, east, north, tall)
    close = len(east)
    middle = Photo(ground / "mid.jpg", -6080.0, 5780.0, 12160.0, 8192)
    wide = Photo(ground / "far.jpg", -11900.0, 11900.0, 23800.0, 8192)
    far_east, far_north, far_tall = far_trees(ground, land, random, near_box)
    # in the yards single trees replace the cards of whole groups, which would bury the houses
    keep = ~((np.maximum(np.abs(far_east), np.abs(far_north)) < YARD_REACH) & land.beside_house(far_east, far_north, 25.0))
    keep |= shapely.contains_xy(area, far_east, far_north)
    far_east, far_north, far_tall = far_east[keep], far_north[keep], far_tall[keep]
    far_kind = far_kinds(wide, random, far_east, far_north, far_tall)
    far_layer = np.where(shapely.contains_xy(area, far_east, far_north), GROUP, ALWAYS)
    yard_east, yard_north, yard_tall = yard_trees(ground, land, random, near_box, LIMIT - 500 - close - len(far_east))
    keep = ~shapely.contains_xy(area, yard_east, yard_north)
    yard_east, yard_north, yard_tall = yard_east[keep], yard_north[keep], yard_tall[keep]
    yard_kind = near_kinds(middle, random, yard_east, yard_north, yard_tall)
    path_kind = near_kinds(middle, random, path_east, path_north, path_tall)
    beyond = near_kinds(wide, random, path_east, path_north, path_tall)
    path_kind = np.where((np.abs(path_east) < 6000.0) & (path_north < 5700.0) & (path_north > -6300.0), path_kind, beyond)
    print(f"near {close}, groups {len(far_east)}, yards {len(yard_east)}, approaches {len(path_east)}")
    layer = np.concatenate([np.full(close, ALWAYS), far_layer, np.full(len(yard_east), ALWAYS), np.full(len(path_east), SINGLE)])
    east, north = np.concatenate([east, far_east, yard_east, path_east]), np.concatenate([north, far_north, yard_north, path_north])
    tall, kind = np.concatenate([tall, far_tall, yard_tall, path_tall]), np.concatenate([kind, far_kind, yard_kind, path_kind])

    records = np.zeros(len(east), np.dtype([("east", "<f4"), ("north", "<f4"), ("height", "u1"), ("kind", "u1"),
                                            ("tint", "u1"), ("layer", "u1")]))
    records["east"], records["north"], records["layer"] = east, north, layer
    # the map rounds to whole metres; without a spread, tree tops line up like a hedge
    records["height"] = np.clip(np.round(tall * random.uniform(0.88, 1.14, len(tall)) / 0.2), 8, 255)
    records["kind"] = kind
    records["tint"] = random.integers(0, 256, len(east))
    column = np.floor(records["east"] / TILE).astype(int)
    row = np.floor(records["north"] / TILE).astype(int)
    order = np.lexsort((layer, column, row))
    records, column, row, layer = records[order], column[order], row[order], layer[order]
    starts = np.flatnonzero(np.r_[True, (column[1:] != column[:-1]) | (row[1:] != row[:-1]) | (layer[1:] != layer[:-1])])
    counts = np.diff(np.r_[starts, len(records)])
    tiles = [[int(column[s] * TILE), int(row[s] * TILE), int(s), int(c), int(layer[s])] for s, c in zip(starts, counts)]

    out = repository / "assets" / "trees"
    out.mkdir(parents=True, exist_ok=True)
    records.tofile(out / "trees.bin")
    about = {"size": TILE, "near": near_box, "rings": RINGS, "columns": "west edge m, south edge m, first record, count, layer", "tiles": tiles}
    (out / "tiles.json").write_text(json.dumps(about, separators=(",", ":")) + "\n")
    print(f"together {len(east)} in {len(tiles)} tiles")
    print("by kind", np.bincount(kind, minlength=12).tolist())


if __name__ == "__main__":
    main()
