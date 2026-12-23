"""Reads the shapes of the FAA's airport diagram of BNA (AL-282) and places them on the airport's map.

Run: python read_chart.py CHART.pdf REPOSITORY
Needs pdftocairo (poppler). Writes tools/ground/chart.json: the pavement and the black shapes (buildings, runways, letters) in metres
east and north of the airport reference point. The runways of the chart are laid on the surveyed runway ends.
"""
import json
import re
import subprocess
import sys

import numpy as np
from shapely import affinity
from shapely.geometry import Polygon

CHART, REPO = sys.argv[1], sys.argv[2]
FILLS = {"rgb(81.": "paving", "rgb(0%,": "black"}
SMALLEST = 12.0  # square metres; below that there are only letters and dots


def corners(path):
    """The outlines of one drawn path, curves cut into six pieces."""
    words = re.findall(r"[MLCZHV]|-?\d+\.?\d*(?:e-?\d+)?", path)
    out, line, at, k, order = [], [], (0.0, 0.0), 0, None
    while k < len(words):
        if words[k] in "MLCZHV":
            order = words[k]
            k += 1
        if order == "Z":
            out.append(line)
            line = []
        elif order in ("M", "L"):
            at = (float(words[k]), float(words[k + 1]))
            k += 2
            if order == "M":
                out.append(line)
                line, order = [], "L"
            line.append(at)
        elif order == "C":
            a, b, c, d = np.array(at), *np.array([float(w) for w in words[k:k + 6]]).reshape(3, 2)
            k += 6
            for t in np.linspace(0, 1, 7)[1:]:
                line.append(tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d))
            at = tuple(d)
        else:
            k += 1
    return [np.array(q) for q in out + [line] if len(q) > 3]


def shape_of(path):
    area = Polygon()
    for ring in corners(path):
        area = area.symmetric_difference(Polygon(ring).buffer(0))
    return area


def ends_of(strip):
    """The middles of the two short sides of a runway, the upper one on the page first."""
    q = np.array(strip.minimum_rotated_rectangle.exterior.coords)[:4]
    sides = [np.hypot(*(q[(k + 1) % 4] - q[k])) for k in range(2)]
    k = int(np.argmin(sides))
    pair = (q[k] + q[(k + 1) % 4]) / 2, (q[(k + 2) % 4] + q[(k + 3) % 4]) / 2
    return sorted(pair, key=lambda p: p[1])


def surveyed_ends():
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/airport/runways.tsv") if not line.startswith("#")]
    table = [dict(zip(lines[0], line)) for line in lines[1:]]
    return {r["end"]: (float(r["east [m]"]), float(r["north [m]"])) for r in table}


drawing = subprocess.run(["pdftocairo", "-svg", CHART, "-"], check=True, capture_output=True, text=True).stdout
shapes = {"paving": [], "black": []}
for tag in re.findall(r"<path ([^>]*)/>", drawing[drawing.index("</defs>"):]):
    fill, path = re.search(r'fill="([^"]*)"', tag), re.search(r' d="([^"]*)"', " " + tag)
    kind = FILLS.get(fill.group(1)[:7]) if fill and path and "transform" not in tag else None
    if kind:
        shapes[kind].append(shape_of(path.group(1)))

# the four longest black bars are the runways; on the page they are told apart by where they lie
strips = sorted((s for s in shapes["black"] if s.area > 3), key=lambda s: -s.length)[:4]
wide = max(strips, key=lambda s: s.bounds[2] - s.bounds[0])
upright = sorted((s for s in strips if s is not wide), key=lambda s: s.bounds[0])
low = max(upright[:2], key=lambda s: s.bounds[3])
names = {id(wide): ("13", "31"), id(upright[2]): ("20L", "2R"), id(low): ("20C", "2C")}
known, drawn, real = surveyed_ends(), [], []
for strip in strips:
    drawn += ends_of(strip)
    real += [known[end] for end in names.get(id(strip), ("20R", "2L"))]
drawn, real = np.array(drawn), np.array(real)
place, *_ = np.linalg.lstsq(np.c_[drawn, np.ones(len(drawn))], real, rcond=None)
print("runway ends off by", np.round(np.hypot(*(np.c_[drawn, np.ones(len(drawn))] @ place - real).T), 2), "m")


def listed(kind):
    out = []
    for shape in shapes[kind]:
        moved = affinity.affine_transform(shape, [*place[:2, 0], *place[:2, 1], *place[2]])
        for part in getattr(moved, "geoms", [moved]):
            if part.geom_type == "Polygon" and part.area > SMALLEST:
                out.append({"points": [round(v, 2) for q in part.exterior.coords[:-1] for v in q],
                            "holes": [[round(v, 2) for q in h.coords[:-1] for v in q] for h in part.interiors]})
    return out


json.dump({"about": "Shapes of the FAA airport diagram AL-282, valid from 29 October to 26 November 2026, in metres east and north. Made by tools/ground/read_chart.py; do not edit.",
           "paving": listed("paving"), "black": listed("black")}, open(f"{REPO}/tools/ground/chart.json", "w"), separators=(",", ":"))
print({kind: len(listed(kind)) for kind in shapes})
