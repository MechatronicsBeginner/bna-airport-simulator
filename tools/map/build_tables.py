"""Turns the Overture map extract and the published runway figures into the tables under data/airport/.

Run it as: python -I tools/map/build_tables.py <extract folder>. Each run rewrites the same files,
so the output only changes when the input or this script does.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq
import shapely
from pyproj import Transformer
from shapely import wkb

FOOT: float = 0.3048
CUT: float = 4500.0
MIN_AREA: float = 1.0
PROJECTION: str = "+proj=aeqd +lat_0=36.1244753 +lon_0=-86.6781806 +datum=WGS84 +units=m"
SOURCE: str = "Overture Maps 2026-12-16.0, OpenStreetMap contributors, ODbL."
TO_METRES: Transformer = Transformer.from_crs("EPSG:4326", PROJECTION, always_xy=True)
# Differences to the airport's own map of December 2026. Concourse A was taken down. The buses to the satellite have had their station on
# C12 and C13 since October 2023, T6 took the place of B4, B13 is the same stand as B11, and the source's D6 is a stair.
CLOSED: tuple[str, ...] = ("B4", "B13", "C12", "C13", "D6")
# Buildings of the source that are gone: a shed in the baggage yard, where aircraft park at gate D10 since July 2025
GONE: tuple[str, ...] = ("b5501",)
# Concourse B counts two lower there.
BNA_NAMES: dict[str, str] = {"B3": "B1", "B5": "B3", "B7": "B5", "B9": "B7", "B6": "B4", "B8": "B6", "B10": "B8", "B12": "B10"}
# Along the terminal's west wall, and at the extension of concourse D that opened in July 2025. Read from that map, good to about two metres.
NEW_GATES: list[tuple[str, float, float]] = [
	("T1", 741.3, 666.7), ("T2", 726.7, 713.8), ("T3", 717.6, 743.0), ("T4", 707.9, 774.4), ("T5", 694.6, 817.2), ("T6", 675.8, 858.6),
	("D6", 1085.6, 458.2), ("D7", 1087.7, 422.1), ("D8", 1082.5, 389.9), ("D9", 1072.7, 309.9), ("D10", 1062.9, 278.0), ("D11", 1040.0, 237.0),
]
CLIP: shapely.Geometry = shapely.box(-CUT, -CUT, CUT, CUT)
HERE: Path = Path(__file__).resolve().parent
OUT: Path = HERE.parents[1] / "data" / "airport"

ROAD_WIDTHS: dict[str, float] = {
	"motorway": 11.0, "trunk": 11.0, "primary": 9.5, "secondary": 9.0, "tertiary": 8.0,
	"residential": 7.5, "unclassified": 7.0, "service": 5.0, "other": 5.0,
}
ROAD_SKIPS: set[str] = {"footway", "steps", "path", "track", "cycleway", "pedestrian"}
RAIL_WIDTH: float = 3.0
TAXI_WIDTH_WITH_REF: float = 23.0
TAXI_WIDTH_WITHOUT_REF: float = 18.0
STOREY_HEIGHT: float = 3.6
ROOF_EXTRA: float = 1.0
MIN_HEIGHT: float = 2.0
# Used only when nobody measured a building, so the height is marked as a guess.
GUESS_HEIGHTS: dict[str, float] = {
	"hangar": 12.0, "house": 5.5, "residential": 5.5, "warehouse": 7.0,
	"commercial": 7.0, "retail": 7.0, "office": 7.0, "roof": 5.0,
}
GUESS_DEFAULT: float = 6.0

Points = list[tuple[float, float]]
Pair = tuple[str, dict[str, Any]]


def to_metres(coords: np.ndarray) -> np.ndarray:
	x, y = TO_METRES.transform(coords[:, 0], coords[:, 1])
	return np.column_stack([x, y])


def project(raw: bytes) -> shapely.Geometry:
	return shapely.transform(wkb.loads(raw), to_metres)


def flatten(geom: shapely.Geometry) -> list[shapely.Geometry]:
	# Clipping can return collections, so the parts are taken one by one.
	if geom.geom_type in ("MultiPolygon", "MultiLineString", "GeometryCollection"):
		return [part for sub in geom.geoms for part in flatten(sub)]
	return [geom]


def ring(coords: Any, closed: bool) -> Points:
	# Rounding first, because the files hold 0.01 m and repeats must be found after rounding.
	points: Points = []
	for x, y in coords:
		point = (round(float(x), 2), round(float(y), 2))
		if not points or point != points[-1]:
			points.append(point)
	if closed and len(points) > 1 and points[0] == points[-1]:
		points.pop()
	return points


def signed_area(points: Points) -> float:
	pairs = zip(points, points[1:] + points[:1])
	return sum(a[0] * b[1] - b[0] * a[1] for a, b in pairs) / 2.0


def flat(points: Points) -> list[float]:
	return [value for point in points for value in point]


def lines(geom: shapely.Geometry) -> list[list[float]]:
	result: list[list[float]] = []
	for part in flatten(geom.intersection(CLIP)):
		if part.geom_type == "LineString":
			points = ring(part.coords, closed=False)
			if len(points) >= 2:
				result.append(flat(points))
	return result


def polygons(geom: shapely.Geometry) -> list[tuple[list[float], list[list[float]]]]:
	# Outlines run counter-clockwise and holes clockwise, as AirportMap expects.
	result: list[tuple[list[float], list[list[float]]]] = []
	for part in flatten(shapely.make_valid(geom).intersection(CLIP)):
		if part.geom_type != "Polygon" or part.area <= MIN_AREA:
			continue
		outline = ring(part.exterior.coords, closed=True)
		if signed_area(outline) < 0.0:
			outline.reverse()
		holes: list[list[float]] = []
		for hole_coords in part.interiors:
			hole = ring(hole_coords.coords, closed=True)
			if signed_area(hole) > 0.0:
				hole.reverse()
			if len(hole) >= 3:
				holes.append(flat(hole))
		if len(outline) >= 3:
			result.append((flat(outline), holes))
	return result


def number(prefix: str, pad: int, pairs: list[Pair]) -> list[dict[str, Any]]:
	# A stable sort keeps the parts of one feature in their order, so numbers repeat between runs.
	pairs.sort(key=lambda pair: pair[0])
	return [{"id": f"{prefix}{n:0{pad}d}", **fields} for n, (_, fields) in enumerate(pairs, start=1)]


def write_layer(name: str, about: str, items: list[dict[str, Any]]) -> None:
	body = ",\n".join(json.dumps(item) for item in items)
	text = '{"about": %s,\n"items": [\n%s\n]}\n' % (json.dumps(about + " " + SOURCE), body)
	(OUT / (name + ".json")).write_text(text, encoding="utf-8")
	print("%s: %d items" % (name, len(items)))


def named(row: dict[str, Any]) -> str:
	names = row.get("names")
	return names["primary"] or "" if names else ""


def tag(row: dict[str, Any], key: str) -> str:
	return dict(row.get("source_tags") or []).get(key) or ""


def read_runways(path: Path) -> list[dict[str, str]]:
	lines_in = [line for line in path.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
	header = [column.split(" [")[0] for column in lines_in[0].split("\t")]
	return [dict(zip(header, line.split("\t"))) for line in lines_in[1:]]


def degrees(text: str) -> float:
	# The source writes "36 08.476668", degrees and decimal minutes.
	whole, minutes = text.split()
	return float(whole) + float(minutes) / 60.0


# Systems that the FAA's 2026 airport diagram shows and the published figures lack.
CHART_APPROACH_LIGHTS = {"20L": "MALSR", "20R": "MALSF"}


def write_runways(source: Path) -> None:
	rows = read_runways(source)
	points: dict[str, tuple[float, float]] = {}
	for row in rows:
		# The source lists west longitudes without a sign.
		lon = -degrees(row["longitude"])
		east, north = TO_METRES.transform(lon, degrees(row["latitude"]))
		points[row["end"]] = (east, north)
	columns = ["end", "opposite", "east [m]", "north [m]", "elevation [m]", "heading [deg]", "displaced [m]",
		"takeoff_run [m]", "takeoff_distance [m]", "stop_distance [m]", "landing_distance [m]", "width [m]",
		"papi_side", "papi_angle [deg]", "approach_lights", "end_lights", "centerline_lights", "touchdown_lights"]
	lines_out = ["# Runway ends, metres from the BNA reference point. Made by tools/map/build_tables.py; do not edit."]
	lines_out.append("\t".join(columns))
	for row in rows:
		east, north = points[row["end"]]
		other_east, other_north = points[row["opposite"]]
		heading = math.degrees(math.atan2(other_east - east, other_north - north)) % 360.0
		cells = [
			row["end"], row["opposite"], "%.3f" % east, "%.3f" % north,
			"%.3f" % (float(row["elevation"]) * FOOT), "%.4f" % heading,
			"%.3f" % (float(row["displaced"]) * FOOT), "%.3f" % (float(row["takeoff_run"]) * FOOT),
			"%.3f" % (float(row["takeoff_distance"]) * FOOT), "%.3f" % (float(row["stop_distance"]) * FOOT),
			"%.3f" % (float(row["landing_distance"]) * FOOT), "%.3f" % (float(row["width"]) * FOOT),
			row["papi_side"], "%.2f" % float(row["papi_angle"]), CHART_APPROACH_LIGHTS.get(row["end"], row["approach_lights"]),
			row["end_lights"], row["centerline_lights"], row["touchdown_lights"],
		]
		lines_out.append("\t".join(cells))
	(OUT / "runways.tsv").write_text("\n".join(lines_out) + "\n", encoding="utf-8")
	print("runways.tsv: %d ends" % len(rows))


def write_gates(infra: list[dict[str, Any]]) -> None:
	gates: list[tuple[str, float, float]] = []
	for row in infra:
		if row["class"] == "airport_gate":
			x, y = project(row["geometry"]).coords[0]
			gates.append((tag(row, "ref"), x, y))
	# Two gates are tagged C6 in the source. The one near (712, 602) is really C12.
	c6 = [i for i, gate in enumerate(gates) if gate[0] == "C6"]
	nearest = min(c6, key=lambda i: math.hypot(gates[i][1] - 712.0, gates[i][2] - 602.0))
	print("C6 renamed to C12 at %.1f m from (712, 602)" % math.hypot(gates[nearest][1] - 712.0, gates[nearest][2] - 602.0))
	gates[nearest] = ("C12", gates[nearest][1], gates[nearest][2])
	gates = [(BNA_NAMES.get(name, name), x, y) for name, x, y in gates if name[0] != "A" and name not in CLOSED]
	gates += NEW_GATES

	def order(gate: tuple[str, float, float]) -> tuple[str, int]:
		return gate[0][0], int(re.sub(r"\D", "", gate[0]) or 0)

	lines_out = ["gate\tconcourse\teast [m]\tnorth [m]"]
	for name, x, y in sorted(gates, key=order):
		lines_out.append("%s\t%s\t%.2f\t%.2f" % (name, name[0], x, y))
	(OUT / "gates.tsv").write_text("\n".join(lines_out) + "\n", encoding="utf-8")
	print("gates.tsv: %d gates" % len(gates))


def taxiways(infra: list[dict[str, Any]]) -> list[Pair]:
	pairs: list[Pair] = []
	for row in infra:
		if row["class"] != "taxiway":
			continue
		ref = tag(row, "ref")
		for points in lines(project(row["geometry"])):
			fields: dict[str, Any] = {"kind": "taxiway"}
			if ref:
				fields["name"] = ref
			fields["width"] = TAXI_WIDTH_WITH_REF if ref else TAXI_WIDTH_WITHOUT_REF
			if tag(row, "bridge") == "yes":
				fields["level"] = 1
			fields["points"] = points
			pairs.append((row["id"], fields))
	return pairs


def aprons(infra: list[dict[str, Any]]) -> list[Pair]:
	pairs: list[Pair] = []
	for row in infra:
		if row["class"] != "apron":
			continue
		for outline, holes in polygons(project(row["geometry"])):
			fields: dict[str, Any] = {"kind": "apron"}
			if tag(row, "ref"):
				fields["name"] = tag(row, "ref")
			fields["points"] = outline
			if holes:
				fields["holes"] = holes
			pairs.append((row["id"], fields))
	return pairs


def boundaries(infra: list[dict[str, Any]]) -> list[Pair]:
	pairs: list[Pair] = []
	for row in infra:
		if row["class"] != "international_airport":
			continue
		for outline, holes in polygons(project(row["geometry"])):
			fields: dict[str, Any] = {"kind": "airport", "name": named(row), "points": outline}
			if holes:
				fields["holes"] = holes
			pairs.append((row["id"], fields))
	return pairs


def building_height(row: dict[str, Any], kind: str) -> tuple[float, bool]:
	if row["height"] is not None:
		height, known = float(row["height"]), True
	elif row["num_floors"] is not None:
		height, known = float(row["num_floors"]) * STOREY_HEIGHT + ROOF_EXTRA, True
	else:
		height, known = GUESS_HEIGHTS.get(kind, GUESS_DEFAULT), False
	return max(height, MIN_HEIGHT), known


def buildings(building: list[dict[str, Any]]) -> list[Pair]:
	pairs: list[Pair] = []
	for row in building:
		if row["is_underground"]:
			continue
		kind = row["class"] or row["subtype"] or "building"
		height, known = building_height(row, kind)
		for outline, holes in polygons(project(row["geometry"])):
			fields: dict[str, Any] = {"kind": kind}
			if named(row):
				fields["name"] = named(row)
			fields["height"] = round(height, 2)
			if not known:
				fields["height_known"] = False
			fields["points"] = outline
			if holes:
				fields["holes"] = holes
			pairs.append((row["id"], fields))
	return pairs


def roads(segment: list[dict[str, Any]]) -> list[Pair]:
	pairs: list[Pair] = []
	for row in segment:
		if row["subtype"] == "rail":
			kind, width = "rail", RAIL_WIDTH
		elif row["class"] in ROAD_SKIPS:
			continue
		else:
			kind = "other" if row["class"] == "unknown" else row["class"]
			if kind not in ROAD_WIDTHS:
				raise ValueError("road class %s has no width" % kind)
			width = ROAD_WIDTHS[kind]
		level = max([rule["value"] for rule in row["level_rules"] or []] + [0])
		for points in lines(project(row["geometry"])):
			fields: dict[str, Any] = {"kind": kind}
			if named(row):
				fields["name"] = named(row)
			fields["width"] = width
			if level > 0:
				fields["level"] = level
			fields["points"] = points
			pairs.append((row["id"], fields))
	return pairs


def water(water_rows: list[dict[str, Any]]) -> list[Pair]:
	pairs: list[Pair] = []
	for row in water_rows:
		if row["class"] == "swimming_pool" or row["geometry"] is None:
			continue
		for outline, holes in polygons(project(row["geometry"])):
			fields: dict[str, Any] = {"kind": row["class"]}
			if named(row):
				fields["name"] = named(row)
			fields["points"] = outline
			if holes:
				fields["holes"] = holes
			pairs.append((row["id"], fields))
	return pairs


def load(folder: Path, name: str) -> list[dict[str, Any]]:
	return pq.read_table(folder / (name + ".parquet")).to_pylist()


def main(argv: list[str]) -> None:
	if len(argv) != 2:
		sys.exit("usage: build_tables.py <extract folder>")
	folder = Path(argv[1])
	OUT.mkdir(parents=True, exist_ok=True)
	infra = load(folder, "infra")
	write_runways(HERE / "runways_published.tsv")
	write_gates(infra)
	write_layer("taxiways", "Taxiway centre lines.", number("t", 3, taxiways(infra)))
	write_layer("aprons", "Apron outlines.", number("a", 1, aprons(infra)))
	write_layer("boundary", "Airport boundary.", number("boundary", 1, boundaries(infra)))
	houses = number("b", 4, buildings(load(folder, "building")))
	write_layer("buildings", "Building outlines and roof heights.", [house for house in houses if house["id"] not in GONE])
	write_layer("roads", "Road and rail centre lines.", number("r", 4, roads(load(folder, "segment"))))
	write_layer("water", "Lake, river and pond outlines.", number("w", 2, water(load(folder, "water"))))


if __name__ == "__main__":
	main(sys.argv)
