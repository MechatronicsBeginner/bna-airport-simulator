"""Places BNA's approach lights and the masts that hold them above the uneven ground.

Run after build_surfaces.py: python build_approach_lights.py GROUND_FOLDER REPOSITORY
Reads data/airport/runways.tsv and approach_light_layouts.tsv, writes assets/ground/approach_lights.tsv, one line a row of lamps.
"""
import json
import sys

import numpy as np
import shapely
from scipy import ndimage as nd
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

GROUND, REPO = sys.argv[1], sys.argv[2]
SEA_LEVEL = -182.5752  # heights in the game count from 599 ft
# FAA Order 6850.2C, paragraph 201: the lamps lie in one plane, level for 200 ft, then with one slope that stays inside these limits
LEVEL = 60.96
SLOPES = (0.0, 0.02)
FLASHER_SLOPES = (-0.025, 0.02)  # beyond the last bar of a MALSR only flashers follow, which may go down with the ground
# metres of room over public roads; the airport's own service roads do not count
OVER_ROADS = {"motorway": 5.2, "trunk": 5.2, "primary": 4.6, "secondary": 4.6, "tertiary": 4.6, "unclassified": 4.6, "residential": 4.6}
CLEAR = 0.6  # metres between the ground and the lowest lamp

GRID = json.load(open(f"{GROUND}/height_near.json"))
HEIGHTS = np.fromfile(f"{GROUND}/height_drive.r16", "<u2").reshape(GRID["count"], -1) * GRID["scale"] + GRID["offset"]


def rows(name):
    lines = [line.rstrip("\n").split("\t") for line in open(f"{REPO}/data/airport/{name}.tsv") if not line.startswith("#")]
    return [dict(zip(lines[0], line)) for line in lines[1:]]


def ground(points):
    points = np.atleast_2d(points)
    return nd.map_coordinates(HEIGHTS, [(GRID["north"] - points[:, 1]) / GRID["step"], (points[:, 0] - GRID["west"]) / GRID["step"]], order=1, mode="nearest")


def lowest_slope(level, start, reach, need, limits):
    """The smallest slope from `level` at `start` that passes over every height in `need`."""
    late = reach > start + 60.0  # close by, a hump of a hand's width would tilt everything
    return float(np.clip(np.max((need[late] - level) / (reach[late] - start)), *limits))


paved = unary_union([Polygon(np.array(p["points"]).reshape(-1, 2)) for p in json.load(open(f"{GROUND}/pavement.json"))["items"]])
roads = [(LineString(np.array(r["points"]).reshape(-1, 2)), r["kind"]) for r in json.load(open(f"{REPO}/data/airport/roads.json"))["items"] if r["kind"] in OVER_ROADS]
layouts, out = rows("approach_light_layouts"), []
for end in rows("runways"):
    system = [r for r in layouts if r["system"] == end["approach_lights"]]
    if not system:
        continue
    start = np.array([float(end["east [m]"]), float(end["north [m]"])])
    turn = np.radians(float(end["heading [deg]"]))
    away, right = -np.array([np.sin(turn), np.cos(turn)]), np.array([np.cos(turn), -np.sin(turn)])
    level = float(end["elevation [m]"]) + SEA_LEVEL
    last = {r["row"]: float(r["to [m]"]) for r in system}
    reach = np.arange(0.0, max(last.values()) + 1, 5.0)
    need = np.max([ground(start + np.outer(reach, away) + right * side) for side in (-4.0, 0.0, 4.0)], axis=0) + CLEAR
    line = LineString([start, start + away * reach[-1]])
    for road, kind in roads:
        for cross in getattr(line.intersection(road), "geoms", [line.intersection(road)]):
            if not cross.is_empty:
                near = int(round(line.project(cross.centroid) / 5.0))
                need[near] = max(need[near], ground(np.array(cross.centroid.coords[0]))[0] + OVER_ROADS[kind])
    bend = last["centre"]
    bars = reach <= bend
    slope = lowest_slope(level, LEVEL, reach[bars], need[bars], SLOPES)
    turned = level + slope * (bend - LEVEL)
    after = lowest_slope(turned, bend, reach[~bars], need[~bars], FLASHER_SLOPES) if (~bars).any() else 0.0
    tallest = 0.0
    for row in system:
        across = float(row["across [m]"])
        for along in np.arange(float(row["from [m]"]), float(row["to [m]"]) + 0.1, float(row["step [m]"])):
            for side in ([0.0] if across == 0 else [-across, across]):
                place = start + away * along + right * side
                foot = float(ground(place)[0])
                flush = paved.contains(shapely.Point(place))
                plane = level + slope * np.clip(along - LEVEL, 0.0, bend - LEVEL) + after * max(along - bend, 0.0)
                lamp = foot if flush else max(plane, foot + 0.4)
                if row["row"] == "flasher" and not flush:
                    lamp -= 0.45
                tallest = max(tallest, lamp - foot)
                out.append((end["end"], row["row"], row["colour"], row["lamps"], row["gap [m]"], f"{place[0]:.2f}", f"{place[1]:.2f}", end["heading [deg]"], f"{foot:.2f}", f"{lamp:.2f}"))
    print(end["end"], end["approach_lights"], "slope %.2f%% then %.2f%%" % (slope * 100, after * 100), "last mast %.1f m" % (lamp - foot), "tallest mast %.1f m" % tallest)
with open(f"{REPO}/assets/ground/approach_lights.tsv", "w") as file:
    file.write("# Rows of approach lights. Made by tools/ground/build_approach_lights.py; do not edit.\n")
    file.write("end\trow\tcolour\tlamps\tgap [m]\teast [m]\tnorth [m]\theading [deg]\tfoot [m]\tlamp [m]\n")
    for line in out:
        file.write("\t".join(line) + "\n")
print(len(out), "rows of lamps")
