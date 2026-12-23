"""Places BNA's airfield signs, PAPI units, wind cones, localizers, glide slopes and runway end lights, and draws the sign faces.

Run after build_surfaces.py: python build_signs.py GROUND_FOLDER REPOSITORY [SCAN_TSV]
SCAN_TSV is the list of small objects from the 2022 laser scan, by default GROUND_FOLDER/../v2/infield_objects.tsv.
Writes assets/airfield/signs.tsv, aids.tsv and signs_atlas.png.
Sign rules follow FAA AC 150/5340-18: red holding signs, black location signs, yellow direction signs in the order of the turns.
"""
import os
import sys

import numpy as np
import shapely
from PIL import Image, ImageDraw, ImageFont
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

GROUND, REPO = sys.argv[1], sys.argv[2]
SCAN = sys.argv[3] if len(sys.argv) > 3 else os.path.join(GROUND, "..", "v2", "infield_objects.tsv")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.argv = sys.argv[:3]
import build_surfaces as surfaces  # noqa: E402

FOOT = 0.3048
FACE = 0.76  # metres, height of a sign face (size 2)
DISTANCE_FACE = (0.96, 1.10)  # width and height of a distance remaining sign
BEYOND_EDGE = 12.0  # metres left of the taxiway edge for a sign that the scan does not show
FONT = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
ATLAS = 2048
# metres east and north, read off the aerial photo: localizer arrays with their width, and glide slope huts with the mast's height
LOCALIZERS = {"2L": (58.7, 1779.0, 29.0), "2R": (1797.0, 1307.0, 29.0), "2C": (-70.0, 149.0, 31.0), "31": (-1613.0, 1928.0, 13.0)}
GLIDE_SLOPES = {"2L": (-526.5, -463.0, 15.9), "2R": (1169.6, -981.0, 13.0), "2C": (-885.0, -2011.0, 13.0), "20R": (-34.0, 1159.0, 13.0),
                "31": (568.0, 10.0, 13.0), "20L": (1707.0, 674.0, 13.0)}
# wind cones: from the FAA chart, moved onto the mast in the scan where it shows one
WIND_CONES = {"13": (-1537.0, 1586.0), "20R": (-325.0, 1174.0), "20L": (1536.0, 748.0), "2L": (-726.0, -436.0), "31": (409.0, -194.0),
              "20C": (-101.0, -195.0), "20C_b": (-27.0, -334.0), "2R": (926.0, -1071.0), "2C": (-761.0, -2224.0)}
PAPI_PAST = {"20C": 349.0}  # metres past the threshold where the scan shows the units, else 1,000 ft
PAPI_INNER, PAPI_GAP = 45.7, 9.14  # metres from the middle of the runway to the first unit, and between units


def unit(heading):
    """Unit vector (east, north) of a compass heading in degrees."""
    return np.array([np.sin(np.radians(heading)), np.cos(np.radians(heading))])


def compass(vector):
    return float(np.degrees(np.arctan2(vector[0], vector[1])) % 360)


def right_of(ahead):
    return np.array([ahead[1], -ahead[0]])


ENDS = {r["end"]: r for r in surfaces.rows("runways")}


def threshold_of(end):
    return np.array([float(ENDS[end]["east [m]"]), float(ENDS[end]["north [m]"])])


class Runway:
    def __init__(self, name, first, second):
        self.names = name.split("/")
        self.first, self.second = first, second
        self.length = np.linalg.norm(second - first)
        self.ahead = (second - first) / self.length
        self.right = right_of(self.ahead)
        self.line = LineString([first, second])

    def place(self, point):
        """Metres along from the first end and to the right of the middle."""
        return float((point - self.first) @ self.ahead), float((point - self.first) @ self.right)


RUNWAYS = [Runway(name, a, b) for name, (a, b) in surfaces.runways().items()]
TAXIWAYS = [(t.get("name", ""), LineString(surfaces.ring(t))) for t in surfaces.items("taxiways")]
NAMED = [(n, line) for n, line in TAXIWAYS if n]
PAVED = unary_union(surfaces.paving()).buffer(0)
shapely.prepare(PAVED)


def name_near(point):
    """The taxiway at `point`. Where a numbered connector and a long taxiway share the ground, the connector counts."""
    return min(NAMED, key=lambda t: (round(t[1].distance(Point(point)) / 3.0), not any(c.isdigit() for c in t[0])))[0]


def off_pavement(point, away, half):
    """Moves a sign along `away` until it, half as wide, stands clear of the pavement. None if 14 m are not enough."""
    for _ in range(15):
        if not PAVED.intersects(LineString([point - away * half, point + away * half]).buffer(0.6)):
            return point
        point = point + away * 1.0
    return None


# ---------------------------------------------------------------- the scan

def scan_signs():
    """Sign-like things in the scan: two short pieces in one line count as one."""
    table = np.array([line.split("\t") for line in open(SCAN) if line[0] not in "#e"], float)
    keep = (table[:, 5] >= 0.75) & (table[:, 5] <= 1.55) & (table[:, 3] >= 1.4) & (table[:, 3] <= 5.0) & (table[:, 4] <= 1.7) & (table[:, 8] < 0.2)
    pieces = [[r[:2].copy(), r[2], r[3], r[5]] for r in table[keep]]
    merged = []
    for spot, heading, length, top in sorted(pieces, key=lambda p: -p[2]):
        for other in merged:
            gap = spot - other[0]
            if np.linalg.norm(gap) < 4.0 and abs(gap @ right_of(unit(other[1]))) < 0.8:
                along = gap @ unit(other[1])
                other[0] = other[0] + unit(other[1]) * along * length / (length + other[2])
                other[2] = max(other[2], abs(along) + (length + other[2]) / 2)
                break
        else:
            merged.append([spot, heading, length, top])
    return merged


# ---------------------------------------------------------------- what the signs say

def runway_text(runway, spot, towards):
    """'2L-20R' for someone who looks `towards` the runway from `spot`: the end on the left comes first."""
    left = -right_of(towards)
    first = (threshold_of(runway.names[0]) - spot) @ left > (threshold_of(runway.names[1]) - spot) @ left
    a, b = runway.names if first else runway.names[::-1]
    return f"{a}-{b}"


def holding_positions():
    """Each hold line with the runway it guards, the direction towards it and the two edge points of the taxiway."""
    found = []
    for to_runway, line in surfaces.hold_lines():
        ends = np.array(line.coords)
        along = (ends[-1] - ends[0]) / np.linalg.norm(ends[-1] - ends[0])
        towards = to_runway * np.array([-along[1], along[0]])
        middle = ends.mean(0)
        runway = min(RUNWAYS, key=lambda r: r.line.distance(Point(middle + towards * 60)))
        found.append({"middle": middle, "towards": towards, "runway": runway, "ends": ends, "name": name_near(middle)})
    return found


def junctions_ahead(taxiway, station, sense):
    """Turns off `taxiway` in the next 180 m going `sense` (1 along the line, -1 back): (name, turn in degrees, positive right)."""
    name, line = taxiway
    hits = []
    for other_name, other in NAMED:
        if other_name == name or other.distance(line) > 4.0:
            continue
        crossing = line.intersection(other.buffer(4.0))
        for part in getattr(crossing, "geoms", [crossing]):
            if part.is_empty:
                continue
            at = line.project(part.centroid)
            gap = (at - station) * sense
            if -8 < gap < 180:
                hits.append((gap, at, other_name, other))
    if not hits:
        return []
    nearest = min(h[0] for h in hits)
    turns = {}
    for gap, at, other_name, other in hits:
        if gap > nearest + 45:
            continue
        junction = np.array(line.interpolate(at).coords[0])
        here = np.array(line.interpolate(np.clip(at - sense * 25, 0, line.length)).coords[0])
        ahead = junction - here
        if np.linalg.norm(ahead) < 5:
            ahead = np.array(line.interpolate(np.clip(at + sense * 25, 0, line.length)).coords[0]) - junction
        ahead = ahead / np.linalg.norm(ahead)
        s = other.project(Point(junction))
        for way in (-1, 1):
            far = np.clip(s + way * 70, 0, other.length)
            if abs(far - s) < 30:
                continue
            branch = np.array(other.interpolate(far).coords[0]) - junction
            turn = float(np.degrees(np.arctan2(branch @ right_of(ahead), branch @ ahead)))
            if 20 < abs(turn) < 160:
                side = 1 if turn > 0 else -1
                turns.setdefault((other_name, side), int(round(turn / 45.0)) * 45 or 45 * side)
    return [(other_name, max(-135, min(135, turn))) for (other_name, _), turn in turns.items()]


def taxi_face(taxiway, station, sense):
    """Panels for drivers who go `sense` along the taxiway: left turns, the name of the taxiway, right turns."""
    turns = junctions_ahead(taxiway, station, sense)[:4]
    left = [("direction", f"{n}<{-t}") for n, t in sorted(turns, key=lambda x: x[1]) if t < 0]
    right = [("direction", f"{n}>{t}") for n, t in sorted(turns, key=lambda x: x[1]) if t > 0]
    return left + [("location", taxiway[0])] + right


def exit_face(runway, spot, sense):
    """A runway exit sign: the next taxiway that leaves the runway on this sign's side, for those rolling `sense`."""
    along, across = runway.place(spot)
    side = 1 if across > 0 else -1
    best = None
    for name, line in NAMED:
        hit = line.intersection(runway.line.buffer(2.0))
        if hit.is_empty:
            continue
        at, _ = runway.place(np.array(hit.centroid.coords[0]))
        gap = (at - along) * sense
        out = max((runway.place(np.array(c))[1] * side for c in line.coords), default=0)
        if 0 < gap < 350 and out > 50 and (best is None or gap < best[0]):
            best = (gap, name)
    if best is None:
        return []
    turn = side * sense
    return [("direction", f"{best[1]}{'>' if turn > 0 else '<'}45")]


def build_signs():
    """Each sign: middle, axis to the face's right for face 1, and faces [(heading the face looks to, panels)]."""
    signs = []
    holds = holding_positions()
    scan = scan_signs()
    used = np.zeros(len(scan), bool)
    counts = {"scan": 0, "rule": 0}

    def add(spot, towards_viewer, front, back, source):
        if not front and not back:
            return
        if any(np.linalg.norm(spot - s["spot"]) < 6.0 for s in signs):
            return
        signs.append({"spot": spot, "face": towards_viewer / np.linalg.norm(towards_viewer), "front": front, "back": back, "source": source})
        counts[source] += 1

    # distance remaining signs, every 1,000 ft
    for runway in RUNWAYS:
        side, offset = 1, 22.86 + 18.0
        if "2C" in runway.names:
            side = -1 if runway.names[0] == "2C" else 1
            offset = 47.0
        if "13" in runway.names:
            side = -1 if runway.names[0] == "13" else 1
            offset = 46.5
        thousands = int(runway.length // (1000 * FOOT))
        for k in range(1, thousands + 1):
            at = runway.length - k * 1000 * FOOT
            if at < 150 or at > runway.length - 150:
                continue
            spot = runway.first + runway.ahead * at + runway.right * side * offset
            source = "rule"
            for i, (place, heading, length, top) in enumerate(scan):
                along, across = runway.place(place)
                if not used[i] and abs(along - at) < 25 and 28 < abs(across) < 56 and top > 1.25:
                    spot, source, used[i] = place, "scan", True
                    break
            if PAVED.intersects(Point(spot).buffer(1.2)):
                continue
            number = int(round((runway.length - runway.place(spot)[0]) / (1000 * FOOT)))
            other = int(round(runway.place(spot)[0] / (1000 * FOOT)))
            add(spot, -runway.ahead, [("distance", str(number))] if number else [], [("distance", str(other))] if other else [], source)

    # holding positions: left of the taxiway, and on the right as well where the scan shows one there
    for hold in holds:
        left = -right_of(hold["towards"])
        text = runway_text(hold["runway"], hold["middle"], hold["towards"])
        ends = sorted(hold["ends"], key=lambda e: -(e - hold["middle"]) @ left)
        placed = False
        for side, edge in ((1, ends[0]), (-1, ends[-1])):
            for i, (place, heading, length, top) in enumerate(scan):
                gap = place - edge
                if not used[i] and abs(gap @ hold["towards"]) < 9 and -3 < gap @ left * side < 30 and abs(unit(heading) @ hold["towards"]) < 0.5:
                    spot = off_pavement(place, left * side, 2.0)
                    if spot is None:
                        continue
                    used[i] = True
                    panels = [("location", hold["name"]), ("hold", text)] if side > 0 else [("hold", text), ("location", hold["name"])]
                    add(spot, -hold["towards"], panels, [], "scan")
                    placed = True
                    break
        if not placed:
            # left of the taxiway if there is lawn, else right of it
            for side, edge in ((1, ends[0]), (-1, ends[-1])):
                spot = off_pavement(edge + left * side * BEYOND_EDGE, left * side, 2.0)
                if spot is not None:
                    panels = [("location", hold["name"]), ("hold", text)] if side > 0 else [("hold", text), ("location", hold["name"])]
                    add(spot, -hold["towards"], panels, [], "rule")
                    break

    # the rest of the scan: exit signs beside the runways and signs beside the taxiways
    for i, (spot, heading, length, top) in enumerate(scan):
        if used[i] or PAVED.intersects(Point(spot)):
            continue
        normal = right_of(unit(heading))
        edge = PAVED.distance(Point(spot))
        if not 2.5 < edge < 35:
            continue
        runway = min(RUNWAYS, key=lambda r: r.line.distance(Point(spot)))
        away = runway.line.distance(Point(spot))
        if 28 < away < 58 and abs(normal @ runway.ahead) > 0.9:
            add(spot, -runway.ahead, exit_face(runway, spot, 1), exit_face(runway, spot, -1), "scan")
            continue
        if away < 70:
            continue
        options = []
        for taxiway in NAMED:
            line = taxiway[1]
            gap = line.distance(Point(spot))
            if gap > 50 or gap < 12:
                continue
            s = line.project(Point(spot))
            a, b = (np.array(line.interpolate(np.clip(s + k, 0, line.length)).coords[0]) for k in (-4, 4))
            tangent = (b - a) / max(np.linalg.norm(b - a), 1e-6)
            if abs(tangent @ normal) > 0.9:
                options.append((gap, s, tangent, taxiway))
        if not options:
            continue
        _, s, tangent, taxiway = min(options, key=lambda o: o[0])
        add(spot, -tangent, taxi_face(taxiway, s, 1), taxi_face(taxiway, s, -1), "scan")
    return signs, counts


# ---------------------------------------------------------------- pictures of the faces

RED, BLACK, YELLOW, WHITE = (168, 14, 20), (12, 12, 12), (250, 190, 0), (246, 246, 240)


def arrow(pen, cx, cy, size, angle, colour):
    """An FAA arrow of `size` pixels, turned `angle` degrees clockwise from straight up."""
    shape = np.array([(0, -0.5), (0.36, -0.08), (0.11, -0.08), (0.11, 0.5), (-0.11, 0.5), (-0.11, -0.08), (-0.36, -0.08)]) * size
    a = np.radians(angle)
    turned = shape @ np.array([[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]])
    pen.polygon([(cx + x, cy + y) for x, y in turned], fill=colour)


def panel_picture(kind, text, height):
    """One face, `height` pixels high, drawn four times as large and scaled down for sharp edges."""
    high = height * 4
    if kind == "distance":
        wide = int(high * DISTANCE_FACE[0] / DISTANCE_FACE[1])
        image = Image.new("RGB", (wide, high), BLACK)
        font = ImageFont.truetype(FONT, int(high * 1.0))
        while font.getlength(text) > wide * 0.84:
            font = ImageFont.truetype(FONT, int(font.size * 0.95))
        ImageDraw.Draw(image).text((wide / 2, high / 2), text, font=font, fill=WHITE, anchor="mm")
        return image.resize((wide // 4, height), Image.LANCZOS)
    turn, side = 0, 0
    for mark, sign in (("<", -1), (">", 1)):
        if mark in text:
            text, angle = text.split(mark)
            turn, side = int(angle), sign
    font = ImageFont.truetype(FONT, int(high * 0.80))
    words = int(font.getlength(text))
    pad, room = int(high * 0.22), int(high * 0.62) if side else 0
    wide = words + 2 * pad + room
    if kind == "location":
        wide = max(wide, int(high * 1.1))
    field = {"hold": RED, "location": BLACK, "direction": YELLOW}[kind]
    image = Image.new("RGB", (wide, high), field)
    pen = ImageDraw.Draw(image)
    ink = {"hold": WHITE, "location": YELLOW, "direction": BLACK}[kind]
    x = (wide - words - room) / 2 + (room if side < 0 else 0)
    outline = {"stroke_width": int(high * 0.035), "stroke_fill": BLACK} if kind == "hold" else {}
    pen.text((x, high / 2), text, font=font, fill=ink, anchor="lm", **outline)
    if side:
        cx = x - room * 0.55 if side < 0 else x + words + room * 0.55
        arrow(pen, cx, high / 2, high * 0.66, side * turn, ink)
    if kind == "location":
        gap, line = int(high * 0.07), int(high * 0.05)
        pen.rectangle([gap, gap, wide - 1 - gap, high - 1 - gap], outline=YELLOW, width=line)
    else:
        pen.rectangle([0, 0, wide - 1, high - 1], outline=BLACK, width=max(4, int(high * 0.025)))
    return image.resize((max(1, wide // 4), height), Image.LANCZOS)


def pack(keys):
    """The pictures in rows on one atlas, as large as they fit."""
    for height in range(192, 63, -8):
        pictures = {key: panel_picture(*key, height) for key in keys}
        places, x, y = {}, 0, 0
        for key in sorted(keys, key=lambda k: -pictures[k].width):
            width = pictures[key].width
            if x + width > ATLAS:
                x, y = 0, y + height + 4
            places[key] = (x, y)
            x += width + 4
        if y + height <= ATLAS:
            atlas = Image.new("RGB", (ATLAS, ATLAS), (60, 60, 60))
            for key, (px, py) in places.items():
                # a ring of the edge colour around each picture keeps mipmaps from bleeding
                atlas.paste(pictures[key].resize((pictures[key].width + 4, height + 4)), (px - 2, py - 2))
                atlas.paste(pictures[key], (px, py))
            return atlas, places, pictures, height
    raise SystemExit("the sign faces do not fit on the atlas")


def write_signs(signs):
    keys = sorted({panel for s in signs for panel in s["front"] + s["back"]})
    atlas, places, pictures, height = pack(keys)
    os.makedirs(f"{REPO}/assets/airfield", exist_ok=True)
    atlas.save(f"{REPO}/assets/airfield/signs_atlas.png", optimize=True)
    lines = []
    for number, sign in enumerate(signs, 1):
        for face, normal in ((sign["front"], sign["face"]), (sign["back"], -sign["face"])):
            tall = DISTANCE_FACE[1] if face and face[0][0] == "distance" else FACE
            widths = [tall * pictures[p].width / height for p in face]
            right = -right_of(normal)  # the right hand of someone who looks at this face
            at = -sum(widths) / 2
            for index, (panel, width) in enumerate(zip(face, widths)):
                middle = sign["spot"] + right * (at + width / 2)
                at += width
                px, py = places[panel]
                lines.append([str(number), str(index), panel[0], panel[1], "%.2f" % middle[0], "%.2f" % middle[1], "%.2f" % compass(normal),
                              "%.3f" % width, "%.2f" % tall, "%.5f" % (px / ATLAS), "%.5f" % (py / ATLAS),
                              "%.5f" % (pictures[panel].width / ATLAS), "%.5f" % (height / ATLAS)])
    with open(f"{REPO}/assets/airfield/signs.tsv", "w") as file:
        file.write("# Airfield signs, one line a panel; heading is where the face looks to. Made by tools/ground/build_signs.py; do not edit.\n")
        file.write("sign\tplace\tkind\ttext\teast [m]\tnorth [m]\theading [deg]\twidth [m]\theight [m]\tu [1]\tv [1]\tuw [1]\tvh [1]\n")
        for line in lines:
            file.write("\t".join(line) + "\n")
    print(len(keys), "faces on the atlas,", height, "pixels high,", len(lines), "panels")


# ---------------------------------------------------------------- lights and radio aids

def clear_of_pavement(point, reach):
    for radius in np.arange(0, 60, 3.0):
        for angle in np.arange(0, 360, 30):
            spot = point + unit(angle) * radius
            if not PAVED.intersects(Point(spot).buffer(reach)):
                return spot
    return point


def build_aids():
    out = []

    def add(kind, spot, heading, height, end, extra=0.0):
        out.append([kind, "%.2f" % spot[0], "%.2f" % spot[1], "%.2f" % (heading % 360), "%.2f" % height, end, "%.2f" % extra])

    for end, row in ENDS.items():
        heading = float(row["heading [deg]"])
        ahead = unit(heading)
        right = right_of(ahead)
        threshold = threshold_of(end) + ahead * float(row["displaced [m]"])
        side = 1 if row["papi_side"] == "right" else -1
        past = PAPI_PAST.get(end, 1000 * FOOT)
        angle = float(row["papi_angle [deg]"])
        for k, lamp in enumerate((0.5, 0.17, -0.17, -0.5)):
            spot = threshold + ahead * past + right * side * (PAPI_INNER + PAPI_GAP * k)
            add("papi", spot, heading + 180, 0.9, end, angle + lamp)
        # end lights: two groups of four across the threshold; heading is the landing direction
        for way in (-1, 1):
            for k in range(4):
                add("endlight", threshold + right * way * (26.4 - 3.0 * k) - ahead * 1.0, heading, 0.35, end)
    for end, (east, north, width) in LOCALIZERS.items():
        ahead = unit(float(ENDS[end]["heading [deg]"]))
        spot = np.array([east, north])
        add("localizer", spot, float(ENDS[end]["heading [deg]"]) + 180, 2.4, end, width)
        add("hut", clear_of_pavement(spot + right_of(ahead) * (width / 2 + 14), 3.0), float(ENDS[end]["heading [deg]"]), 3.0, end)
    for end, (east, north, height) in GLIDE_SLOPES.items():
        heading = float(ENDS[end]["heading [deg]"])
        spot = np.array([east, north])
        add("glideslope", spot - unit(heading) * 5.0, heading + 180, height, end)
        add("hut", spot, heading, 3.0, end)
    for end, (east, north) in WIND_CONES.items():
        add("windcone", clear_of_pavement(np.array([east, north]), 8.0), 0.0, 5.0, end.split("_")[0])
    with open(f"{REPO}/assets/airfield/aids.tsv", "w") as file:
        file.write("# Lights and radio aids. Made by tools/ground/build_signs.py; do not edit.\n")
        file.write("# heading is where the thing looks to (endlight: the landing direction). extra: PAPI angle in deg, localizer width in m.\n")
        file.write("kind\teast [m]\tnorth [m]\theading [deg]\theight [m]\tend\textra [1]\n")
        for line in out:
            file.write("\t".join(line) + "\n")
    print(len(out), "lights and aids")


signs, counts = build_signs()
print(len(signs), "signs:", counts)
write_signs(signs)
build_aids()
