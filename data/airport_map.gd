class_name AirportMap
extends RefCounted
## The real BNA, as surveyed: runways, pavement, gates, buildings, roads and water.
##
## Shapes hold metres east (x) and north (y) of the airport reference point, in 32-bit numbers.
## That is good to half a millimetre here, which is enough to draw them and to build the taxi
## graph. On screen a point stands at (east, height, -north). tools/map/build_tables.py makes
## the files, so never edit them by hand.

const FOLDER: String = "res://data/airport/"
const LAYERS: PackedStringArray = ["taxiways", "aprons", "buildings", "roads", "water", "boundary"]


## One end of a runway, seen by a pilot who lands there.
class RunwayEnd:
	var name: String
	var opposite: String
	## The start of the pavement that counts as runway, not the displaced threshold.
	var east: float
	var north: float
	## Metres above sea level.
	var elevation: float
	## Radians clockwise from true north.
	var heading: float
	## Metres from the start of the runway to the landing threshold.
	var displaced: float
	var takeoff_run: float
	var takeoff_distance: float
	var stop_distance: float
	var landing_distance: float
	var width: float
	var papi_side: String
	## Radians above the horizon.
	var papi_angle: float
	var approach_lights: String
	var end_lights: bool
	var centerline_lights: bool
	var touchdown_lights: bool


class Shape:
	var id: String
	var kind: String
	var name: String
	## Pavement or road width. Zero for areas.
	var width: float
	## Roof height above the ground. Zero for anything that is not a building.
	var height: float
	## False when nobody measured the height and the tool had to guess it.
	var height_known: bool
	## Above zero for bridges.
	var level: int
	## A line, or the outline of an area. Outlines run counter-clockwise and do not repeat the first point.
	var points: PackedVector2Array
	var holes: Array[PackedVector2Array]


class Gate:
	var name: String
	var concourse: String
	var east: float
	var north: float


static func load_runway_ends(errors: PackedStringArray) -> Array[RunwayEnd]:
	var columns: Array[Tables.Column] = [
		Tables.text("end"), Tables.text("opposite"),
		Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("elevation", "m", 100.0, 250.0), Tables.number("heading", "deg", 0.0, 360.0),
		Tables.number("displaced", "m", 0.0, 500.0), Tables.number("takeoff_run", "m", 1500.0, 4000.0),
		Tables.number("takeoff_distance", "m", 1500.0, 4000.0), Tables.number("stop_distance", "m", 1500.0, 4000.0),
		Tables.number("landing_distance", "m", 1500.0, 4000.0), Tables.number("width", "m", 30.0, 65.0),
		Tables.text("papi_side"), Tables.number("papi_angle", "deg", 2.5, 4.0), Tables.text("approach_lights"),
		Tables.whole("end_lights", "", 0, 1), Tables.whole("centerline_lights", "", 0, 1),
		Tables.whole("touchdown_lights", "", 0, 1),
	]
	var ends: Array[RunwayEnd] = []
	for row: Dictionary in Tables.load_table(FOLDER + "runways.tsv", columns, errors):
		var end := RunwayEnd.new()
		end.name = row["end"]
		end.opposite = row["opposite"]
		end.east = row["east"]
		end.north = row["north"]
		end.elevation = row["elevation"]
		end.heading = deg_to_rad(row["heading"])
		end.displaced = row["displaced"]
		end.takeoff_run = row["takeoff_run"]
		end.takeoff_distance = row["takeoff_distance"]
		end.stop_distance = row["stop_distance"]
		end.landing_distance = row["landing_distance"]
		end.width = row["width"]
		end.papi_side = row["papi_side"]
		end.papi_angle = deg_to_rad(row["papi_angle"])
		end.approach_lights = row["approach_lights"]
		end.end_lights = row["end_lights"] == 1
		end.centerline_lights = row["centerline_lights"] == 1
		end.touchdown_lights = row["touchdown_lights"] == 1
		ends.append(end)
	return ends


static func load_gates(errors: PackedStringArray) -> Array[Gate]:
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.text("concourse"),
		Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
	]
	var gates: Array[Gate] = []
	for row: Dictionary in Tables.load_table(FOLDER + "gates.tsv", columns, errors):
		var gate := Gate.new()
		gate.name = row["gate"]
		gate.concourse = row["concourse"]
		gate.east = row["east"]
		gate.north = row["north"]
		gates.append(gate)
	return gates


## Reads one of LAYERS.
static func load_layer(layer: String, errors: PackedStringArray) -> Array[Shape]:
	var shapes: Array[Shape] = []
	var path: String = FOLDER + layer + ".json"
	var content: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if content is not Dictionary or (content as Dictionary).get("items") is not Array:
		errors.append("%s is missing or damaged" % path)
		return shapes
	for item: Dictionary in content["items"]:
		var shape := Shape.new()
		shape.id = item.get("id", "")
		shape.kind = item.get("kind", "")
		shape.name = item.get("name", "")
		shape.width = item.get("width", 0.0)
		shape.height = item.get("height", 0.0)
		shape.height_known = item.get("height_known", true)
		shape.level = int(item.get("level", 0))
		shape.points = _points(item["points"])
		for hole: Array in item.get("holes", []):
			shape.holes.append(_points(hole))
		shapes.append(shape)
	return shapes


## The files hold east, north, east, north and so on in one flat list.
static func _points(flat: Array) -> PackedVector2Array:
	var points: PackedVector2Array = []
	@warning_ignore("integer_division")
	points.resize(flat.size() / 2)
	for i: int in points.size():
		points[i] = Vector2(flat[2 * i], flat[2 * i + 1])
	return points


## Square metres. Positive when the outline runs counter-clockwise.
static func signed_area(points: PackedVector2Array) -> float:
	var twice: float = 0.0
	for i: int in points.size():
		var a: Vector2 = points[i]
		var b: Vector2 = points[(i + 1) % points.size()]
		twice += float(a.x) * b.y - float(b.x) * a.y
	return twice / 2.0
