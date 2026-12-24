"""Draws the roads around BNA as asphalt and concrete with lanes, paint and bridges, and the car parks with their kerbs.

Run after build_surfaces.py and clean_land.py: python -I build_roads.py GROUND_FOLDER REPOSITORY [EXTRACT]
EXTRACT is Overture's segment.parquet, by default the copy in GROUND_FOLDER, where infra.parquet with the car parks lies too.
Writes:
  data/airport/road_lanes.tsv   one line a stretch: lanes, edges and where the numbers come from
  assets/roads/roads.glb        surfaces, paint and bridges, one part a 500 m tile and material
  assets/roads/road_map.png     one pixel a metre: distance to the edge of roads and car parks, 0.1 m a step, over 128 is inside, no bridges
  GROUND_FOLDER/road_cover.png  one pixel a metre: where roads run, without the car parks
  assets/roads/road_colour.jpg  the photo's broad colour along the roads, without their cars
"""
import json
import sys
import time

import mapbox_earcut
import numpy as np
import pyarrow.parquet as pq
import shapely
from PIL import Image, ImageDraw
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import substring, unary_union

HERE = __file__.rsplit("/", 2)[0]
sys.path.insert(0, HERE + "/hangar")
sys.path.insert(0, HERE + "/map")
sys.path.insert(0, HERE + "/ground")
sys.path.insert(0, HERE + "/terminal")
import curbs  # noqa: E402
import meshes  # noqa: E402
from build_tables import named, project  # noqa: E402
from build_tunnel import Lanes, Tunnel  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
GROUND, REPO = sys.argv[1], sys.argv[2]
EXTRACT = sys.argv[3] if len(sys.argv) > 3 else f"{GROUND}/segment.parquet"
WEST, NORTH, SIZE = -3040.0, 2740.0, 6080.0
NEAR = shapely.box(WEST, NORTH - SIZE, WEST + SIZE, NORTH)
RAISE = 0.06
LIFT = 0.008
CELL = 16.0
LANE = 3.6
THICK = 1.3
CLEARANCE = 4.9
start = time.time()


def say(*words):
    print(f"{time.time() - start:5.1f} s", *words, flush=True)


# rank: who keeps the paint where two roads cross
RANK = {"motorway": 6.0, "trunk": 5.0, "primary": 4.0, "secondary": 3.0, "tertiary": 2.0, "residential": 1.0, "unclassified": 1.0, "unknown": 0.0, "service": 0.0}
# one-way: fewest, usual and most lanes, metres of shoulders together. Two-way: the same for both directions together
ONE_WAY = {"motorway": (2, 4, 5, 5.0), "trunk": (2, 2, 4, 3.0), "primary": (1, 2, 4, 1.4), "secondary": (1, 2, 3, 1.0), "tertiary": (1, 1, 2, 0.8), "link": (1, 1, 2, 2.4)}
TWO_WAY = {"motorway": (4, 6, 8, 5.0), "trunk": (2, 4, 6, 3.0), "primary": (2, 4, 5, 1.6), "secondary": (2, 2, 4, 1.0), "tertiary": (2, 2, 3, 0.6), "link": (2, 2, 2, 0.6)}
# roads without paint: usual, narrowest and widest, in metres
PLAIN = {"residential": (6.5, 5.0, 8.0), "unclassified": (6.5, 5.0, 8.5), "unknown": (4.5, 3.5, 6.0), "service": (5.5, 3.5, 8.0)}

# What the photo shows and measuring cannot tell. (name, class, one-way) -> lanes along the map line, lanes against it
BY_NAME = {
    ("Donelson Pike", "primary", False): (2, 2), ("Donelson Pike", "primary", True): (2, 0),
    ("Murfreesboro Pike", "primary", False): (3, 3), ("Murfreesboro Pike", "primary", True): (3, 0),
    ("Terminal Drive", "secondary", True): (2, 0), ("Elm Hill Pike", "secondary", False): (2, 2),
}
# The map already has Donelson Pike where it was moved to after the photo and the height survey were taken.
NOT_BUILT = ("91163d1d", "3857516b", "61c0c03c", "833ae31b")
# Donelson Pike as the photo shows it, traced by hand: east and north of its middle
OLD_PIKE_NORTH = [(1135, 1572), (1190, 1495), (1222, 1450), (1258, 1390), (1288, 1330), (1308, 1250), (1319, 1170), (1310, 1050), (1266, 870), (1235, 792), (1188, 669),
                  (1183, 670), (1167, 613), (1156.6, 556), (1152.3, 499), (1153, 441), (1157, 384), (1162.3, 327), (1168.6, 270), (1168, 241), (1166.6, 199), (1165, 156), (1163.4, 110),
                  (1161, 70), (1158, 27), (1155.7, -1), (1153, -44), (1149, -67), (1144.3, -96), (1141.3, -129), (1133.8, -152.8)]
OLD_PIKE_SOUTH = [(1088.4, -275.8), (1069, -338), (1050, -399), (1013, -520), (976, -645)]
REPLACED = ("e6038452", "b82da69e")


TUNNEL, LANES = Tunnel(None), Lanes()
HATCHED = [(-245.0, 0.0), (307.0, 552.0)]  # where bars fill the strip between the yellow lines, and wherever that is wider than a turn lane
TURN_LANE = 4.4


class Crossing:
    """The two tunnels of Donelson Pike, with the figures of build_bridges.py. `s` runs south, `t` east."""
    CORNER = np.array([1107.7, -144.6])
    ALONG = np.array([-0.2985, -0.9544])
    ACROSS = np.array([0.9544, -0.2985])

    def __init__(self, survey):
        self.stations, self.levels = [-8.0, 65.2, 139.0], []
        for s in self.stations:
            t = np.linspace(8, 32, 13)
            self.levels.append(np.polyfit(t, sample(survey, self.place(np.full(13, s), t)), 1))
        self.levels = np.array(self.levels)

    def place(self, s, t):
        return self.CORNER + np.multiply.outer(s, self.ALONG) + np.multiply.outer(t, self.ACROSS)

    def find(self, points):
        away = points - self.CORNER
        return away @ self.ALONG, away @ self.ACROSS

    def road(self, s, t):
        slope, level = (np.interp(s, self.stations, self.levels[:, k]) for k in (0, 1))
        return level + slope * t

    def inside(self):
        return Polygon(self.place(np.array([0.0, 0.0, 131.0, 131.0]), np.array([-4.0, 45.0, 45.0, -4.0])))


def sample(grid, points):
    return nd.map_coordinates(grid, [(NORTH - points[..., 1]) / 2.0, (points[..., 0] - WEST) / 2.0], order=1, mode="nearest")


def read_grid(name):
    about = json.load(open(f"{GROUND}/height_near.json"))
    return np.fromfile(f"{GROUND}/{name}", "<u2").reshape(about["count"], -1) * about["scale"] + about["offset"]


def lab_yellow_light(picture):
    table = np.arange(256) / 255.0
    table = np.where(table <= 0.04045, table / 12.92, ((table + 0.055) / 1.055) ** 2.4).astype(np.float32)
    matrix = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32) / np.array([[0.95], [1.0], [1.089]], np.float32)
    light, yellow = np.empty(picture.shape[:2], np.float32), np.empty(picture.shape[:2], np.float32)
    for row in range(0, picture.shape[0], 1024):
        f = np.cbrt(np.maximum(table[picture[row:row + 1024]] @ matrix.T, 1e-4))
        light[row:row + 1024] = 116 * f[..., 1] - 16
        yellow[row:row + 1024] = 200 * (f[..., 1] - f[..., 2])
    return yellow, light


def smoothed(points, rounds=2):
    """Corners cut off twice, so that curves of the map are curves and not polygons."""
    p = np.asarray(points, float)
    for _ in range(rounds):
        if len(p) < 3:
            break
        a, b = p[:-1], p[1:]
        length = np.linalg.norm(b - a, axis=1)[:, None]
        cut_back = np.minimum(length * 0.25, 8.0) / np.maximum(length, 1e-6)
        q = np.empty((2 * len(a), 2))
        q[0::2], q[1::2] = a + (b - a) * cut_back, b - (b - a) * cut_back
        p = np.vstack([p[:1], q[1:-1], p[-1:]])
    keep = np.r_[True, np.linalg.norm(np.diff(p, axis=0), axis=1) > 0.02]
    return p[keep]


def stations(line, step):
    at = np.linspace(0, line.length, max(2, int(np.ceil(line.length / step)) + 1))
    points = shapely.get_coordinates(shapely.line_interpolate_point(line, at))
    ahead = np.gradient(points, axis=0)
    ahead /= np.maximum(np.linalg.norm(ahead, axis=1), 1e-9)[:, None]
    return at, points, np.c_[ahead[:, 1], -ahead[:, 0]]


def shifted(line, offset, step=4.0):
    """The line moved `offset` metres to the right. The offset may also be a function of the points and their directions to the right."""
    _, points, right = stations(line, step)
    return LineString(points + right * (offset(points, right)[:, None] if callable(offset) else offset))


def traced(place):
    """An offset for shifted(), from the place across Murfreesboro Pike as a function of the distance along it."""
    def offset(points, right):
        s, t = TUNNEL.find(points)
        return (place(s) - t) * np.sign(right @ TUNNEL.ACROSS)
    return offset


class Stretch:
    def __init__(self, ident, line, row, ends, bridge, one_way):
        self.id, self.line, self.ends, self.bridge, self.one_way = ident, line, ends, bridge, one_way
        self.kind, self.name = row["class"], named(row)
        self.link = row.get("subclass") == "link"
        self.rank = RANK[self.kind] - (0.5 if self.link else 0.0)
        self.material = "motorway" if self.kind == "motorway" or (self.kind == "trunk" and not self.link) else "main" if RANK[self.kind] >= 1 else "lot"
        self.forward = self.backward = 0
        self.turn = False
        self.left = self.right = 0.0
        self.source = "class"
        s, t = TUNNEL.find(np.array(line.coords))
        self.traced = self.name == "Murfreesboro Pike" and not one_way and s.min() > LANES.FROM - 2 and s.max() < LANES.TO + 2 and np.abs(t).max() < 12

    @property
    def middle(self):
        return (self.right - self.left) / 2

    @property
    def width(self):
        return self.right + self.left

    def lane(self, number, way):
        """The offset of a lane's middle. Lane 0 is the one at the right hand kerb, `way` is -1 for lanes against the map line."""
        if self.traced:
            def offset(points, right):
                side = np.sign(right[0] @ TUNNEL.ACROSS) * way
                column = LANES.YELLOW_RIGHT if side > 0 else LANES.YELLOW_LEFT
                return traced(lambda s: LANES.at(column, s) + side * (LANES.EACH_WAY - number - 0.5) * LANES.WIDTH)(points, right)
            return offset
        return self.middle + way * ((self.forward + self.backward) / 2 - number - 0.5) * LANE

    def outline(self):
        if self.traced:
            sides = [np.array(shifted(self.line, traced(lambda s, c=c: LANES.at(c, s))).coords) for c in (LANES.EDGE_LEFT, LANES.EDGE_RIGHT)]
            return Polygon(np.vstack([sides[0], sides[1][::-1]])).buffer(0.05, join_style="mitre")
        return shifted(self.line, self.middle).buffer(self.width / 2, quad_segs=2, cap_style="round" if not self.bridge else "flat")


def read_stretches():
    box = NEAR.buffer(-2)
    found = []
    table = sorted(pq.read_table(EXTRACT).to_pylist(), key=lambda r: r["id"])
    for row in table:
        if row["subtype"] != "road" or row["class"] not in RANK or row.get("subclass") in ("parking_aisle", "driveway", "alley") or row["id"].startswith(NOT_BUILT + REPLACED):
            continue
        line = project(row["geometry"])
        if not line.intersects(box):
            continue
        one_way = any(a["access_type"] == "denied" and (a.get("when") or {}).get("heading") == "backward" for a in row.get("access_restrictions") or [])
        spans = {"is_bridge": [], "is_tunnel": []}
        for flag in row.get("road_flags") or []:
            for key in spans:
                if key in flag["values"]:
                    spans[key].append(tuple(flag.get("between") or (0.0, 1.0)))
        marks = {0.0: None, 1.0: None}
        for c in row.get("connectors") or []:
            marks[round(float(c["at"]), 6)] = c["connector_id"]
        for a, b in spans["is_bridge"] + spans["is_tunnel"]:
            for v in (a, b):
                marks.setdefault(round(float(v), 6), None)
        cuts = sorted(marks)
        for k, (a, b) in enumerate(zip(cuts[:-1], cuts[1:])):
            half = (a + b) / 2
            if (b - a) * line.length < 0.3 or any(x <= half <= y for x, y in spans["is_tunnel"]):
                continue
            piece = substring(line, a, b, normalized=True)
            if not piece.intersects(box) or piece.geom_type != "LineString":
                continue
            bridge = any(x <= half <= y for x, y in spans["is_bridge"])
            for part in getattr(piece.intersection(box), "geoms", [piece.intersection(box)]):
                if part.geom_type == "LineString" and part.length > 0.3:
                    ends = (marks[a] or f"{row['id']}{a}", marks[b] or f"{row['id']}{b}")
                    found.append(Stretch(f"{row['id'][:13]}-{k}", LineString(smoothed(part.coords)), row, ends, bridge, one_way))
    for ident, points in (("old-pike-north", OLD_PIKE_NORTH), ("old-pike-south", OLD_PIKE_SOUTH)):
        row = {"class": "primary", "names": {"primary": "Donelson Pike"}}
        s = Stretch(ident, LineString(smoothed(points)), row, (ident + "a", ident + "b"), False, False)
        s.source = "by hand"
        found.append(s)
    return found


def measure(stretches, yellow, light):
    """Edges of the pavement from cross sections of the photo every 5 m."""
    scale = yellow.shape[0] / SIZE
    grey = (nd.gaussian_filter(yellow, 0.6) < 7.6) & (nd.gaussian_filter(light, 0.6) > 36)
    step = 0.3
    keep = []
    for s in stretches:
        plain = s.kind in PLAIN
        if plain:
            usual, narrow, wide = PLAIN[s.kind]
            reach = wide / 2 + 2.0
        else:
            table = (ONE_WAY if s.one_way else TWO_WAY)["link" if s.link else s.kind]
            fewest, usual_lanes, most, shoulder = table
            reach = (most * LANE + shoulder) / 2 + 3.0
        _, points, right = stations(s.line, 5.0)
        offsets = np.arange(0.0, reach + step, step)
        edges, seen = [], []
        for sign in (-1, 1):
            spots = points[:, None] + right[:, None] * (offsets * sign)[None, :, None]
            column = np.clip(((spots[..., 0] - WEST) * scale).astype(int), 0, grey.shape[1] - 1)
            row = np.clip(((NORTH - spots[..., 1]) * scale).astype(int), 0, grey.shape[0] - 1)
            on = grey[row, column]
            # paint, cars and cracks leave gaps of up to 1.5 m
            on = nd.binary_closing(np.pad(on, ((0, 0), (6, 6)), mode="edge"), np.ones((1, 6)))[:, 6:-6]
            run = np.where(on.all(1), len(offsets), np.argmin(on, axis=1))
            edges.append(run * step)
            seen.append((run > 0) & (run < len(offsets)))
        good = seen[0] & seen[1]
        paved = float(((edges[0] > 0) | (edges[1] > 0)).mean())
        if s.kind in ("service", "unknown", "unclassified") and paved < 0.45 and s.source != "by hand":
            continue
        measured = good.sum() >= max(2, 0.35 * len(points))
        width = shift = 0.0
        if measured:
            width = float(np.median((edges[0] + edges[1])[good]))
            shift = float(np.median((edges[1] - edges[0])[good])) / 2
        if plain:
            measured = measured and narrow <= width <= wide
            width = width if measured else usual
            shift = float(np.clip(shift, -1.5, 1.5)) if measured else 0.0
            s.forward, s.backward = (1, 0) if s.one_way else (1, 1)
        else:
            measured = measured and fewest * LANE - 1.0 <= width <= most * LANE + shoulder + 1.5
            lanes = int(np.clip(round((width - shoulder) / LANE), fewest, most)) if measured else usual_lanes
            if s.one_way:
                s.forward, s.backward = lanes, 0
            else:
                s.forward, s.backward = (lanes + 1) // 2, lanes // 2
            hand = BY_NAME.get((s.name, s.kind, s.one_way)) if not s.link else None
            if hand:
                s.forward, s.backward = hand
                s.source = "by hand"
            total = s.forward + s.backward
            if s.traced:
                s_along = TUNNEL.find(points)[0]
                edges = [LANES.at(c, s_along).mean() for c in (LANES.EDGE_LEFT, LANES.EDGE_RIGHT)]
                s.left, s.right, s.source = round(-edges[0], 2), round(edges[1], 2), "traced"
                keep.append(s)
                continue
            width = total * LANE + shoulder
            limit = 2.5 if s.kind != "motorway" else 3.5
            shift = float(np.clip(shift, -limit, limit)) if measured else 0.0
            s.turn = not s.one_way and total == 5 or (not s.one_way and s.forward > s.backward and total == 3)
        if s.name == "Donelson Pike" and s.id.startswith("old-pike"):
            shift, width = 0.0, 19.6
        s.left, s.right = round(width / 2 - shift, 2), round(width / 2 + shift, 2)
        if s.source != "by hand":
            s.source = "measured" if measured else "class"
        keep.append(s)
    return keep


def write_lanes(stretches):
    with open(f"{REPO}/data/airport/road_lanes.tsv", "w") as file:
        file.write("# Roads around BNA, edges in metres from the map line. Made by tools/ground/build_roads.py; do not edit.\n")
        file.write("id\tname\tclass\toneway\tforward\tbackward\tturn\tleft [m]\tright [m]\tsource\n")
        for s in stretches:
            kind = s.kind + ("_link" if s.link else "")
            file.write(f"{s.id}\t{s.name}\t{kind}\t{int(s.one_way)}\t{s.forward}\t{s.backward}\t{int(s.turn)}\t{s.left:.2f}\t{s.right:.2f}\t{s.source}\n")


def polygons(shape):
    return [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "Polygon" and g.area > 0.01]


def lines_of(shape):
    return [g for g in getattr(shape, "geoms", [shape]) if g.geom_type == "LineString" and g.length > 0.2]


def junctions(stretches):
    """Places where roads meet: connector -> list of (stretch, which end)."""
    nodes = {}
    for s in stretches:
        for k in (0, 1):
            nodes.setdefault(s.ends[k], []).append((s, k))
    return nodes


def ground_shapes(stretches, nodes, cut_away):
    """The pavement of all roads at ground level, by material, with rounded corners at junctions."""
    flat = [s for s in stretches if not s.bridge]
    outlines = [s.outline() for s in flat]
    everything = shapely.union_all(outlines, grid_size=0.01)
    say("union", len(outlines))
    tree = shapely.STRtree(outlines)
    fillets = []
    for key in sorted(nodes):
        meeting = nodes[key]
        if len(meeting) < 3:
            continue
        s, k = meeting[0]
        spot = Point(s.line.coords[-k])
        disc = spot.buffer(max(m.width for m, _ in meeting) / 2 + 10.0, quad_segs=4)
        near = unary_union([outlines[i] for i in sorted(tree.query(disc, predicate="intersects"))]).intersection(disc.buffer(9.0))
        closed = near.buffer(8.0, quad_segs=2).buffer(-8.0, quad_segs=2).intersection(disc)
        fillets += polygons(closed.difference(near))
    say("corners", len(fillets))
    shapes = {}
    taken = cut_away
    for material in ("motorway", "main", "lot"):
        own = [o for o, s in zip(outlines, flat) if s.material == material]
        area = shapely.union_all(own, grid_size=0.01)
        if material == "main" and fillets:
            motor = shapes.get("motorway", Polygon())
            area = area.union(shapely.union_all(fillets, grid_size=0.01).difference(motor))
        area = shapely.set_precision(shapely.make_valid(area.simplify(0.3)), 0.01)
        shapes[material] = area.difference(taken)
        taken = shapely.union(taken, area, grid_size=0.01)
        say(material, f"{shapes[material].area / 1e6:.2f} square km")
    return shapes, unary_union([everything] + fillets).difference(cut_away)


def car_parks():
    """The car parks of the map, in metres."""
    found = [r for r in pq.read_table(f"{GROUND}/infra.parquet").to_pylist() if r["class"] == "parking"]
    shapes = [project(r["geometry"]).buffer(0) for r in sorted(found, key=lambda r: r["id"])]
    return [s for s in shapes if s.geom_type in ("Polygon", "MultiPolygon")]


def car_park_ground(roads, cut_away):
    """The pavement of the car parks beside roads, airfield and buildings."""
    items = json.load(open(f"{REPO}/data/airport/buildings.json"))["items"]
    houses = unary_union([Polygon(np.array(b["points"]).reshape(-1, 2)).buffer(0) for b in items]).buffer(0.8, join_style="mitre")
    lots = unary_union(car_parks()).intersection(NEAR)
    # slits between a car park and the road beside it belong to it
    joined = unary_union([lots, roads.intersection(lots.buffer(12))])
    lots = unary_union([lots, joined.buffer(1.5, join_style="mitre").buffer(-1.5, join_style="mitre")]).difference(unary_union([roads, cut_away, houses]))
    lots = lots.buffer(-0.7).buffer(0.7, join_style="mitre").simplify(0.25)
    return shapely.set_precision(unary_union([p for p in polygons(lots) if p.area > 120]), 0.01)


def kerbs(model, lots, beside, heights):
    """Concrete kerbs, 15 cm wide and high, where a car park meets grass."""
    edge = lots.boundary.difference(beside.buffer(1.2))
    shapely.prepare(lots)
    edge = shapely.line_merge(edge) if edge.geom_type == "MultiLineString" else edge
    total = 0.0
    for line in lines_of(edge):
        if line.length < 3:
            continue
        p = shapely.get_coordinates(shapely.segmentize(line.simplify(0.05), 7.0))
        way = np.gradient(p, axis=0)
        way /= np.maximum(np.linalg.norm(way, axis=1), 1e-9)[:, None]
        out = np.c_[way[:, 1], -way[:, 0]]
        middle = len(p) // 2
        if lots.contains(Point((p[middle - 1] + p[middle]) / 2 + out[middle] * 0.4)):
            out = -out
        level = sample(heights, p) + RAISE
        rows = [np.c_[p + out * a, level + b] for a, b in ((0.0, -0.02), (0.02, 0.14), (0.16, 0.14), (0.17, -0.3))]
        n = len(p)
        k = np.arange(n - 1)
        faces = np.vstack([np.vstack([np.c_[k, k + n, k + 1], np.c_[k + 1, k + n, k + n + 1]]) + r * n for r in range(3)])
        model.add("kerb", "structure", np.vstack(rows), faces)
        total += line.length
    say("kerbs", f"{total / 1000:.1f} km")


def rasterize(shape, scale):
    canvas = Image.new("L", (int(SIZE * scale), int(SIZE * scale)))
    pen = ImageDraw.Draw(canvas)
    parts = polygons(shape)
    place = lambda ring: [((e - WEST) * scale, (NORTH - n) * scale) for e, n in ring.coords]  # noqa: E731
    # large pieces first, so that islands inside the holes of others stay
    for part in sorted(parts, key=lambda p: -Polygon(p.exterior).area):
        pen.polygon(place(part.exterior), fill=255)
        for hole in part.interiors:
            pen.polygon(place(hole), fill=0)
    return canvas


def road_maps(area, photo):
    n = int(SIZE)
    cover = np.asarray(rasterize(area, 2), np.float32).reshape(n, 2, n, 2).mean((1, 3)) / 255.0
    inside = cover > 0.5
    # the map holds no more than 13 m either way, so blocks with a margin are enough, and much faster
    distance = np.empty((n, n))
    for row in range(0, n, 256):
        for column in range(0, n, 256):
            block = inside[max(row - 14, 0):row + 270, max(column - 14, 0):column + 270]
            if block.all() or not block.any():
                signed = np.where(block, 14.0, -14.0)
            else:
                signed = nd.distance_transform_edt(block) - nd.distance_transform_edt(~block)
            top, left = row - max(row - 14, 0), column - max(column - 14, 0)
            part = signed[top:top + 256, left:left + 256]
            distance[row:row + part.shape[0], column:column + part.shape[1]] = np.clip(part, -14.0, 14.0)
    distance = np.where(inside, distance - 0.5, distance + 0.5) + np.where(np.abs(distance) <= 1, cover - 0.5, 0)
    Image.fromarray(np.clip(np.round(128 + distance * 10), 0, 255).astype(np.uint8)).save(f"{REPO}/assets/roads/road_map.png")
    # broad colour at two metres a pixel, from pavement only, so no grass bleeds in and cars fade
    half = n // 2
    small = np.asarray(Image.fromarray(photo).resize((half, half), Image.BOX), np.float32)
    mask = (cover.reshape(half, 2, half, 2).mean((1, 3)) > 0.7).astype(np.float32)
    weight = nd.gaussian_filter(mask, 5.0)
    colour = np.stack([nd.gaussian_filter(small[..., k] * mask, 5.0) / np.maximum(weight, 1e-4) for k in range(3)], -1)
    colour[weight < 0.02] = 120
    Image.fromarray(np.clip(colour, 0, 255).astype(np.uint8)).save(f"{REPO}/assets/roads/road_colour.jpg", quality=88)
    say("maps")
    return inside


def road_heights(survey, inside, crossing, tunnel):
    """The survey smoothed over about 20 m, using only what lies on a road, so that banks do not bleed in."""
    mask = nd.maximum_filter(inside[1::2, 1::2], 3)
    mask = np.pad(mask, ((0, 1), (0, 1)), mode="edge").astype(float)
    weight = nd.gaussian_filter(mask, 3.0)
    smooth = np.where(weight > 0.01, nd.gaussian_filter(survey * mask, 3.0) / np.maximum(weight, 0.01), survey)
    # into the tunnels without a step: there build_bridges.py has laid the floor 5 cm above its own line
    rows, columns = np.mgrid[0:survey.shape[0], 0:survey.shape[1]]
    s, t = crossing.find(np.stack([WEST + columns * 2.0, NORTH - rows * 2.0], -1))
    along = np.clip(1 - np.maximum(np.maximum(-12 - s, s - 143), 0) / 25.0, 0, 1)
    across = np.clip(1 - np.maximum(np.maximum(-6 - t, t - 46), 0) / 8.0, 0, 1)
    share = along * across
    smooth = smooth * (1 - share) + (crossing.road(s, t) + 0.05 - RAISE) * share
    # Murfreesboro Pike meets the floor of its tunnel, which lies 3 cm under build_tunnel.py's own line
    s, t = tunnel.find(np.stack([WEST + columns * 2.0, NORTH - rows * 2.0], -1))
    share = np.clip(1 - (np.maximum(np.maximum(tunnel.FIRST - s, s - tunnel.LAST), 0) - 4.0) / 45.0, 0, 1) * np.clip(1 - (np.abs(t) - 18.0) / 6.0, 0, 1)
    return smooth * (1 - share) + (tunnel.road(s, t) - 0.03 - RAISE) * share


def chains(stretches):
    """Bridge pieces that continue one another become one bridge."""
    rest = [s for s in stretches if s.bridge]
    out = []
    while rest:
        chain = [rest.pop(0)]
        for end in (1, 0):
            while True:
                tip = np.array(chain[-1 if end else 0].line.coords[-1 if end else 0])
                found = next((s for s in rest if s.kind == chain[0].kind and np.linalg.norm(np.array(s.line.coords[0 if end else -1]) - tip) < 0.3), None)
                if found is None:
                    break
                rest.remove(found)
                chain.insert(len(chain) if end else 0, found)
        out.append(chain)
    return out


class Bridge:
    def __init__(self, chain, heights, area):
        points = np.vstack([np.array(c.line.coords)[0 if i == 0 else 1:] for i, c in enumerate(chain)])
        self.line = LineString(points)
        first = chain[0]
        self.stretch = Stretch(first.id, self.line, {"class": first.kind, "names": {"primary": first.name}}, (chain[0].ends[0], chain[-1].ends[1]), True, first.one_way)
        for key in ("forward", "backward", "turn", "left", "right", "link", "rank", "material", "source"):
            setattr(self.stretch, key, getattr(first, key))
        at, centre, _ = stations(self.line, 4.0)
        h0, h1 = sample(heights, centre[[0, -1]]) + RAISE
        level = h0 + (h1 - h0) * at / at[-1]
        below = shapely.contains_xy(area, centre[:, 0], centre[:, 1]) & (at > 8) & (at < at[-1] - 8)
        ground = sample(heights, centre) + RAISE
        # a road that lies nearly as high as the deck runs beside it, not under it
        below &= level - ground > 2.5
        short = (ground + CLEARANCE + THICK - level)[below]
        self.raised = float(max(short.max(), 0.0)) if len(short) else 0.0
        self.at, self.level = at, level + self.raised

    def height(self, points):
        return np.interp(shapely.line_locate_point(self.line, shapely.points(points)), self.at, self.level)


def raise_approaches(bridges, heights):
    rows, columns = np.mgrid[0:heights.shape[0], 0:heights.shape[1]]
    lift = np.zeros_like(heights)
    for bridge in bridges:
        if bridge.raised < 0.01:
            continue
        for k in (0, -1):
            e, n = bridge.line.coords[k]
            away = np.hypot(WEST + columns * 2.0 - e, NORTH - rows * 2.0 - n)
            lift = np.maximum(lift, bridge.raised * 0.5 * (1 + np.cos(np.pi * np.clip(away / 70.0, 0, 1))))
    return heights + lift


def cut(shape):
    corners, ends = np.array(shape.exterior.coords[:-1]), [len(shape.exterior.coords) - 1]
    for hole in shape.interiors:
        corners = np.vstack([corners, np.array(hole.coords[:-1])])
        ends.append(len(corners))
    return corners, mapbox_earcut.triangulate_float64(corners, np.array(ends, np.uint32)).reshape(-1, 3)


def upward(flat, faces):
    a, b, c = flat[faces[:, 0]], flat[faces[:, 1]], flat[faces[:, 2]]
    turned = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]) < 0
    faces = faces.copy()
    faces[turned] = faces[turned][:, ::-1]
    return faces


def body(flat, up):
    return np.c_[-flat[:, 1], up, -flat[:, 0]]


class Model:
    """Collects triangles by 500 m tile and material."""

    def __init__(self):
        self.parts = {}

    def add(self, name, material, points, faces):
        """`points` are east, north, up. Faces are seen from where their corners run counter-clockwise."""
        if len(faces) == 0:
            return
        middle = points[:, :2].mean(0)
        key = (name, int(np.floor(middle[0] / 500)), int(np.floor(middle[1] / 500)), material)
        self.parts.setdefault(key, []).append((points, faces))

    def write(self, path):
        parts = []
        for key in sorted(self.parts):
            name, i, j, material = key
            sheets = self.parts[key]
            base = np.cumsum([0] + [len(p) for p, _ in sheets])
            points = np.vstack([p for p, _ in sheets])
            faces = np.vstack([f + b for (_, f), b in zip(sheets, base)])
            points, back = np.unique(np.round(points, 3), axis=0, return_inverse=True)
            faces = back.ravel()[faces]
            faces = faces[(faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])]
            seen = body(points[:, :2], points[:, 2])
            part = meshes.Part(f"{name}_{material}_{i}_{j}", (-(j + 0.5) * 500, 0, -(i + 0.5) * 500))
            # upright faces keep their own corners, so that the surfaces on top stay smooth
            crease = 50 if name in ("bridge", "kerb") or material == "skirt" else None
            # the mesh kit turns faces the other way round than east, north, up
            part.add(material, seen, faces, uv=points[:, :2], crease=crease)
            parts.append(part)
        return meshes.write_glb(path, parts, {})


def surface(model, shapes, heights):
    """Cells of 8 m on the road heights. Returns the triangles for the paint."""
    corners_all = []
    for material, area in shapes.items():
        tiles = {}
        for part in polygons(area):
            e0, n0, e1, n1 = part.bounds
            for i in range(int(np.floor(e0 / 500)), int(np.floor(e1 / 500)) + 1):
                for j in range(int(np.floor(n0 / 500)), int(np.floor(n1 / 500)) + 1):
                    clipped = shapely.intersection(part, shapely.box(i * 500, j * 500, i * 500 + 500, j * 500 + 500))
                    tiles.setdefault((i, j), []).extend(polygons(clipped))
        for (i, j), pieces in sorted(tiles.items()):
            cells = []
            for piece in pieces:
                e0, n0, e1, n1 = piece.bounds
                ee, nn = (q.ravel() for q in np.meshgrid(np.arange(np.floor(e0 / CELL), np.ceil(e1 / CELL)) * CELL, np.arange(np.floor(n0 / CELL), np.ceil(n1 / CELL)) * CELL))
                squares = shapely.box(ee, nn, ee + CELL, nn + CELL)
                shapely.prepare(piece)
                whole = shapely.contains_properly(piece, squares)
                edge = ~whole & shapely.intersects(piece, squares)
                cells += list(squares[whole]) + [g for q in shapely.intersection(piece, squares[edge]) for g in polygons(q)]
            points, triangles, count = [], [], 0
            for cell in cells:
                corners, faces = cut(cell)
                points.append(corners)
                triangles.append(faces + count)
                count += len(corners)
            if not points:
                continue
            flat, faces = np.vstack(points), np.vstack(triangles)
            faces = upward(flat, faces)
            xyz = np.c_[flat, sample(heights, flat) + RAISE]
            model.add("road", material, xyz, faces)
            corners_all.append(xyz[faces])
    return np.concatenate(corners_all)


def skirts(model, outline, heights, survey):
    for part in polygons(shapely.make_valid(outline.simplify(0.6))):
        for ring in [part.exterior, *part.interiors]:
            p = shapely.get_coordinates(shapely.segmentize(ring, 24.0))
            top = sample(heights, p) + RAISE - 0.005
            low = np.minimum(top - 0.6, sample(survey, p) - 0.4)
            n = len(p)
            points = np.vstack([np.c_[p, top], np.c_[p, low]])
            k = np.arange(n - 1)
            # where the ground already reaches the edge, no gap can show
            k = k[(top - sample(survey, p) > 0.02)[:-1] | (top - sample(survey, p) > 0.02)[1:]]
            faces = np.vstack([np.c_[k, k + n, k + 1], np.c_[k + 1, k + n, k + n + 1]])
            model.add("road", "skirt", points, faces)


def box(model, centre, ahead, along, across, low, high):
    """An upright block of a bridge: `low` and `high` are heights."""
    right = np.array([ahead[1], -ahead[0]])
    ring = [centre + ahead * a * along / 2 + right * b * across / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    points = np.array([[*p, z] for z in (low, high) for p in ring])
    faces = [[4, 5, 6], [4, 6, 7], [0, 2, 1], [0, 3, 2]]
    for k in range(4):
        a, b = k, (k + 1) % 4
        faces += [[a, b, b + 4], [a, b + 4, a + 4]]
    faces = np.array(faces)
    mid = points.mean(0)
    for f in faces:
        a, b, c = points[f]
        if np.cross(b - a, c - a) @ ((a + b + c) / 3 - mid) < 0:
            f[1], f[2] = f[2], f[1]
    model.add("bridge", "structure", points, faces)


def ribbon(model, material, first, second, flip=False):
    """A sheet between two rows of east, north, up; `flip` turns it over."""
    n = len(first)
    points = np.vstack([first, second])
    k = np.arange(n - 1)
    faces = np.vstack([np.c_[k, k + n, k + 1], np.c_[k + 1, k + n, k + n + 1]])
    if flip:
        faces = faces[:, ::-1]
    model.add("bridge", material, points, faces)


def build_bridge(model, bridge, heights, area):
    s = bridge.stretch
    at, centre, right = stations(bridge.line, 6.0)
    up = np.interp(at, bridge.at, bridge.level)
    edge = lambda offset, z: np.c_[centre + right * offset, z]  # noqa: E731
    west, east = -s.left - 0.35, s.right + 0.35
    top_left, top_right = edge(-s.left, up), edge(s.right, up)
    ribbon(model, s.material, top_left, top_right, False)
    ribbon(model, "structure", edge(west, up - 0.25), edge(east, up - 0.25), True)
    # outer faces and walls, both sides
    for outer, inner, sign in ((west, -s.left, 1), (east, s.right, -1)):
        ribbon(model, "structure", edge(outer, up - 0.45), edge(outer, up + 0.9), sign > 0)
        ribbon(model, "structure", edge(outer, up + 0.9), edge(inner, up + 0.9), sign > 0)
        ribbon(model, "structure", edge(inner, up + 0.9), edge(inner, up), sign > 0)
        ribbon(model, "structure", edge(outer, up - 0.45), edge(outer + sign * 0.5, up - 0.45), sign < 0)
    girders = max(2, int(s.width / 3.2))
    for offset in np.linspace(-s.left + 0.7, s.right - 0.7, girders):
        for side, turn in ((-0.25, True), (0.25, False)):
            ribbon(model, "structure", edge(offset + side, up - THICK), edge(offset + side, up - 0.25), turn)
        ribbon(model, "structure", edge(offset - 0.25, up - THICK), edge(offset + 0.25, up - THICK), True)
    # closing faces over the abutments, then the piers
    length = bridge.line.length
    spans = max(1, int(np.ceil(length / 30.0)))
    for k in range(spans + 1):
        d = length * k / spans
        for nudge in (0.0, 3.0, -3.0, 6.0, -6.0):
            x = float(np.clip(d + nudge, 0.4, length - 0.4))
            a, b, c = (np.array(bridge.line.interpolate(np.clip(x + q, 0, length)).coords[0]) for q in (-1, 0, 1))
            ahead = (c - a) / max(np.linalg.norm(c - a), 1e-6)
            across = np.array([ahead[1], -ahead[0]])
            end = k in (0, spans)
            feet = [0.0] if s.width < 11 else [-s.width / 3.5, s.width / 3.5]
            spots = [b + across * (s.middle + f) for f in feet]
            if not end and any(area.intersects(Point(q).buffer(1.6)) for q in spots):
                continue
            top = float(np.interp(x, bridge.at, bridge.level)) - THICK
            if end:
                box(model, b + across * s.middle, ahead, 0.8, s.width + 0.5, float(sample(heights, b[None])[0]) - 0.6, top + 1.05)
            elif top - float(sample(heights, b[None])[0]) > 1.0:
                for q in spots:
                    box(model, q, ahead, 1.0, 1.0, float(sample(heights, q[None])[0]) - 0.6, top - 0.7)
                box(model, b + across * s.middle, ahead, 1.2, s.width - 0.4, top - 0.75, top + 0.02)
            break


def arrow(spot, ahead, turn):
    """A lane arrow 3.4 m long whose head points straight on (0) or to the left (-1)."""
    right = np.array([ahead[1], -ahead[0]])
    at = lambda a, x: spot + ahead * a + right * x  # noqa: E731
    shaft = Polygon([at(0, -0.11), at(0, 0.11), at(2.2, 0.11), at(2.2, -0.11)])
    if turn == 0:
        return [shaft, Polygon([at(2.2, -0.45), at(2.2, 0.45), at(3.5, 0)])]
    return [shaft, Polygon([at(1.98, 0.11), at(2.2, 0.11), at(2.2, -0.6), at(1.98, -0.6)]), Polygon([at(1.6, -0.55), at(2.58, -0.55), at(2.09, -1.45)])]


def layout(s):
    """Painted lines of a stretch: (offset to the right of the map line, colour, broken)."""
    if s.kind in PLAIN or s.width < 6.0:
        return []
    total = s.forward + s.backward
    half = total * LANE / 2
    c = s.middle
    out = []
    edges = s.kind in ("motorway", "trunk", "primary") or s.link
    if s.one_way:
        if edges or s.kind == "secondary":
            out += [(c - half, "yellow", False), (c + half, "white", False)]
        out += [(c - half + k * LANE, "white", True) for k in range(1, total)]
    else:
        split = c - half + s.backward * LANE
        if total == 5:
            # a turn lane in the middle: solid yellow outside, broken inside
            for side in (-1, 1):
                out += [(c + side * (LANE / 2 + 0.12), "yellow", False), (c + side * (LANE / 2 - 0.12), "yellow", True)]
            out += [(c + side * LANE * 1.5, "white", True) for side in (-1, 1)]
        else:
            out += [(split - 0.12, "yellow", False), (split + 0.12, "yellow", False)]
            out += [(c - half + k * LANE, "white", True) for k in range(1, total) if k != s.backward]
        if edges:
            out += [(c - half, "white", False), (c + half, "white", False)]
    return out


def painted_lines(s):
    """The painted lines of a stretch: (line, colour, broken, width in metres)."""
    if not s.traced:
        return [(shifted(s.line, offset, 4.0).simplify(0.04), colour, broken, 0.12) for offset, colour, broken in layout(s)]
    out = [(shifted(s.line, traced(place), 4.0).simplify(0.04), colour, broken, 0.12) for place, colour, broken in LANES.lines()]
    ends = np.sort(TUNNEL.find(np.array(s.line.coords)[[0, -1]])[0])
    left, right = (lambda along, c=c: LANES.at(c, along) for c in (LANES.YELLOW_LEFT, LANES.YELLOW_RIGHT))
    turn = []
    for along in np.arange(np.ceil(ends[0] / 8.0) * 8.0, ends[1], 8.0):
        wide = right(along) - left(along)
        if wide > TURN_LANE or any(a <= along <= b for a, b in HATCHED):
            bar = TUNNEL.place(np.array([along - wide / 2, along + wide / 2]), np.array([left(along) + 0.1, right(along) - 0.1]))
            out.append((LineString(bar), "yellow", False, 0.3))
            where = np.array([along, along + 8.0])
            out += [(LineString(TUNNEL.place(where, place(where) + inwards)), "yellow", False, 0.12) for place, inwards in ((left, 0.26), (right, -0.26))]
        else:
            turn.append(along)
    for first, last in ((a, a + 8.0) for a in turn):
        # a lane for turning left from both directions: broken lines inside the solid ones
        for place, inwards in ((left, 0.24), (right, -0.24)):
            where = np.array([first + 1.0, first + 4.05])
            out.append((LineString(TUNNEL.place(where, place(where) + inwards)), "yellow", False, 0.12))
    return out


def paint_shapes(stretches, nodes, extra):
    """All paint of the given stretches as polygons by colour. `extra` collects stop lines and arrows."""
    outlines = {id(s): s.outline() for s in stretches if not s.bridge and s.rank >= 2}
    keys = list(outlines)
    ranks = {id(s): s.rank for s in stretches}
    tree = shapely.STRtree([outlines[k] for k in keys])
    crossings, big = [], []
    for key in sorted(nodes):
        meeting = [(s, k) for s, k in nodes[key] if s.rank >= 1]
        if len(meeting) < 3:
            continue
        s, k = meeting[0]
        spot = np.array(s.line.coords[-k])
        radius = float(sorted(m.width for m, _ in meeting)[-2]) / 2 + 1.5
        mainline = any(m.kind == "motorway" and not m.link for m, _ in meeting)
        if mainline or any(m.link for m, _ in meeting):
            continue
        crossings.append(Point(spot).buffer(radius, quad_segs=6))
        if sum(m.rank >= 2 for m, _ in meeting) >= 3 and len({m.name for m, _ in meeting}) >= 2:
            big.append((spot, radius, meeting))
    cross_tree = shapely.STRtree(crossings)
    paint = {"white": [], "yellow": []}
    for s in stretches:
        for line, colour, broken, wide in painted_lines(s):
            if not s.bridge:
                higher = [outlines[keys[i]] for i in tree.query(line, predicate="intersects") if ranks[keys[i]] > s.rank]
                holes = [crossings[i] for i in cross_tree.query(line, predicate="intersects")]
                if higher or holes:
                    line = line.difference(unary_union(higher + holes))
            for piece in lines_of(line):
                if broken:
                    runs = [substring(piece, d, min(d + 3.05, piece.length)) for d in np.arange(1.5, piece.length, 12.19)]
                else:
                    runs = [piece]
                paint[colour] += [r.buffer(wide / 2, cap_style="flat", join_style="mitre", mitre_limit=2) for r in runs if r.length > 0.2]
    for spot, radius, meeting in big:
        for s, k in meeting:
            if s.rank < 2 or s.bridge or s.kind == "motorway":
                continue
            lanes = s.forward if k == 1 else s.backward
            if lanes < 1 or s.line.length < radius + 16:
                continue
            at = s.line.length - radius - 1.0 if k == 1 else radius + 1.0
            step = -1.0 if k == 1 else 1.0
            here, before = (np.array(s.line.interpolate(at + step * d).coords[0]) for d in (0.0, 1.0))
            ahead = (here - before) / np.linalg.norm(here - before)
            right = np.array([ahead[1], -ahead[0]])
            # in the direction of travel the map line's offsets change sign with the direction
            middle = s.middle if k == 1 else -s.middle
            half = (s.forward + s.backward) * LANE / 2
            inner, wide = middle + half - lanes * LANE, LANE
            if s.traced:
                column = LANES.YELLOW_RIGHT if right @ TUNNEL.ACROSS > 0 else LANES.YELLOW_LEFT
                inner, wide = float(traced(lambda along: LANES.at(column, along))(here[None], right[None])[0]), LANES.WIDTH
            line = LineString([here + right * inner, here + right * (inner + lanes * wide)])
            extra["white"].append(line.buffer(0.3, cap_style="flat"))
            for lane in range(lanes):
                centre = here - ahead * 11.0 + right * (inner + (lane + 0.5) * wide)
                extra["white"] += arrow(centre, ahead, -1 if lane == 0 and lanes > 1 else 0)
    return paint


def lay_paint(model, name, paint, triangles):
    """Cuts paint along the triangles under it and lifts it 8 mm."""
    tree = shapely.STRtree(shapely.polygons(triangles[..., :2]))
    for colour, shapes in paint.items():
        pieces = [p for q in shapes for p in polygons(q.buffer(0) if not q.is_valid else q)]
        if not pieces:
            continue
        merged = polygons(shapely.union_all(pieces, grid_size=0.01))
        which, index = tree.query(merged, predicate="intersects")
        cuts = shapely.intersection(np.array(merged, dtype=object)[which], tree.geometries[index])
        tiles = {}
        for piece, k in zip(cuts, index):
            a, b, c = triangles[k]
            normal = np.cross(b - a, c - a)
            for part in polygons(piece):
                flat, faces = cut(part)
                if len(faces) == 0 or part.area < 0.02:
                    continue
                up = a[2] - ((flat - a[:2]) @ normal[:2]) / normal[2] + LIFT
                middle = flat.mean(0)
                key = (int(np.floor(middle[0] / 500)), int(np.floor(middle[1] / 500)))
                points, all_faces, count = tiles.setdefault(key, ([], [], [0]))
                all_faces.append(upward(flat, faces) + count[0])
                points.append(np.c_[flat, up])
                count[0] += len(flat)
        for key in sorted(tiles):
            points, all_faces, _ = tiles[key]
            model.add(name, colour, np.vstack(points), np.vstack(all_faces))


def main():
    crossing = Crossing(read_grid("height_near.r16"))
    survey = read_grid("height_drive.r16")
    photo = np.asarray(Image.open(f"{GROUND}/near.jpg"))
    stretches = read_stretches()
    say("stretches", len(stretches))
    stretches = measure(stretches, *lab_yellow_light(photo))
    write_lanes(stretches)
    say("measured", {k: sum(s.source == k for s in stretches) for k in ("measured", "class", "by hand")})
    nodes = junctions(stretches)
    pavement = [Polygon(np.array(p["points"]).reshape(-1, 2), [np.array(h).reshape(-1, 2) for h in p["holes"]]) for p in json.load(open(f"{GROUND}/pavement.json"))["items"]]
    openings = unary_union([Polygon(p) for p in json.load(open(f"{GROUND}/openings.json"))])
    first, last, half = TUNNEL.FIRST - TUNNEL.OUTSIDE, TUNNEL.LAST + TUNNEL.OUTSIDE, TUNNEL.HALF
    tunnel = Polygon(TUNNEL.place(np.array([first, first, last, last]), np.array([-half, half, half, -half])))
    clean = np.asarray(Image.open(f"{GROUND}/photo_near.jpg"))
    # the two roads in front of the terminal come from tools/terminal/front.py
    elsewhere = unary_union([crossing.inside(), tunnel, curbs.FOOTPRINT])
    cut_away = shapely.set_precision(unary_union(pavement).difference(openings).union(elsewhere).intersection(NEAR), 0.01)
    shapes, area = ground_shapes(stretches, nodes, cut_away)
    rasterize(area, 1).save(f"{GROUND}/road_cover.png")
    lots = car_park_ground(area, cut_away)
    say("car parks", f"{lots.area / 1e6:.2f} square km")
    roads, area = area, shapely.union(area, lots, grid_size=0.01)
    shapes["lot"] = shapely.union(shapes["lot"], lots, grid_size=0.01)
    inside = road_maps(area, clean)
    heights = road_heights(survey, inside, crossing, TUNNEL)
    bridges = [Bridge(chain, heights, area) for chain in chains(stretches)]
    heights = raise_approaches(bridges, heights)
    say("bridges", len(bridges), "raised", [(b.stretch.name or b.stretch.kind, round(b.raised, 1)) for b in bridges if b.raised > 0.3])
    model = Model()
    triangles = surface(model, shapes, heights)
    say("surface", len(triangles), "triangles")
    skirts(model, area, heights, read_grid("height_near.r16"))
    kerbs(model, lots, shapely.union(roads, cut_away), heights)
    extra = {"white": [], "yellow": []}
    paint = paint_shapes(stretches, nodes, extra)
    lay_paint(model, "paint", {k: paint[k] + extra[k] for k in paint}, triangles)
    say("paint")
    deck_tops = []
    for bridge in bridges:
        build_bridge(model, bridge, heights, area)
        s = bridge.stretch
        at, centre, right = stations(bridge.line, 6.0)
        up = np.interp(at, bridge.at, bridge.level)
        a, b = np.c_[centre - right * s.left, up], np.c_[centre + right * s.right, up]
        deck_tops = np.array([[a[k], b[k], a[k + 1]] for k in range(len(at) - 1)] + [[a[k + 1], b[k], b[k + 1]] for k in range(len(at) - 1)])
        lay_paint(model, "paint", paint_shapes([s], {}, extra), deck_tops)
    for material in ("motorway", "main", "lot", "skirt", "white", "yellow", "structure"):
        say(material, sum(len(f) for key, sheets in model.parts.items() if key[3] == material for _, f in sheets))
    count = model.write(f"{REPO}/assets/roads/roads.glb")
    say("triangles", count)


if __name__ == "__main__":
    main()
