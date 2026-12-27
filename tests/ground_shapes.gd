class_name GroundShapes
extends RefCounted
## Outlines of aircraft, jet bridges and vehicles seen from above, for tests that look for things in each other's way.
## Points are east and north in metres.

const STANDS: String = "res://assets/buildings/stands.tsv"
const BRIDGES: String = "res://assets/buildings/bridges.tsv"
const PARKED: String = "res://data/airport/parked.tsv"
const SIZES: String = "res://assets/kit/sizes.tsv"
## A stand is written down as the point so far ahead of its nose wheel.
const NOSE_WHEEL_BACK: float = 13.9
## Half the width of the walkway between the wall and a bridge's round joint.
const WALKWAY: float = 1.25
## A 737-800 as metres ahead of the nose wheel and to its right: the body, one wing with its winglet, one engine, half the tailplane.
const BODY: Array = [Vector2(4.3, 0.4), Vector2(2.8, 1.4), Vector2(1.3, 1.88), Vector2(-26.0, 1.88), Vector2(-34.4, 0.5),
	Vector2(-34.4, -0.5), Vector2(-26.0, -1.88), Vector2(1.3, -1.88), Vector2(2.8, -1.4), Vector2(4.3, -0.4)]
const SIDES: Dictionary[String, Array] = {
	"wing": [Vector2(-9.6, 1.8), Vector2(-19.3, 17.9), Vector2(-21.3, 17.9), Vector2(-18.4, 6.0), Vector2(-18.4, 1.8)],
	"engine": [Vector2(-10.2, 3.9), Vector2(-10.2, 6.1), Vector2(-15.5, 6.1), Vector2(-15.5, 3.9)],
	"tailplane": [Vector2(-28.8, 1.0), Vector2(-33.2, 7.2), Vector2(-35.2, 7.2), Vector2(-33.8, 1.0)],
}


## One outline.
class Shape:
	extends RefCounted
	var name: String
	var points: PackedVector2Array
	var around: Rect2

	func _init(p_name: String, p_points: PackedVector2Array) -> void:
		name = p_name
		points = p_points
		around = Rect2(points[0], Vector2.ZERO)
		for point: Vector2 in points:
			around = around.expand(point)

	func touches(other: Shape) -> bool:
		return around.intersects(other.around) and not Geometry2D.intersect_polygons(points, other.points).is_empty()


## The nose wheel at every stand: east, north and the heading in radians.
static func stands(errors: PackedStringArray) -> Dictionary[String, Vector3]:
	var out: Dictionary[String, Vector3] = {}
	var columns: Array[Tables.Column] = [Tables.text("gate"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
			Tables.number("heading", "deg", 0.0, 360.0)]
	for row: Dictionary in Tables.load_table(STANDS, columns, errors):
		var heading: float = deg_to_rad(float(row["heading"]))
		out[str(row["gate"])] = Vector3(float(row["east"]) - sin(heading) * NOSE_WHEEL_BACK, float(row["north"]) - cos(heading) * NOSE_WHEEL_BACK, heading)
	return out


## The gates where an aircraft can stand, those with flights and those with one that never leaves, each with the paint of the latter or nothing.
static func taken(airlines: Array[Airline], errors: PackedStringArray) -> Dictionary[String, String]:
	var out: Dictionary[String, String] = {}
	for airline: Airline in airlines:
		for gate: String in airline.gates:
			out[gate] = ""
	for row: Dictionary in Tables.load_table(PARKED, [Tables.text("gate"), Tables.text("livery")] as Array[Tables.Column], errors):
		out[str(row["gate"])] = str(row["livery"])
	return out


## An aircraft with its nose wheel at a place, given as east, north and heading. `slim` makes its body so much narrower on each side.
static func aircraft(name: String, nose: Vector3, slim: float = 0.0) -> Array[Shape]:
	var ahead: Vector2 = Vector2(sin(nose.z), cos(nose.z))
	var right: Vector2 = Vector2(ahead.y, -ahead.x)
	var body: PackedVector2Array = []
	for spot: Vector2 in BODY:
		body.append(Vector2(nose.x, nose.y) + ahead * spot.x + right * signf(spot.y) * maxf(absf(spot.y) - slim, 0.1))
	var out: Array[Shape] = [Shape.new("the body of the aircraft at " + name, body)]
	for part: String in SIDES:
		for side: float in [-1.0, 1.0]:
			var points: PackedVector2Array = []
			for spot: Vector2 in SIDES[part]:
				points.append(Vector2(nose.x, nose.y) + ahead * spot.x + right * spot.y * side)
			out.append(Shape.new("the %s of the aircraft at %s" % [part, name], points))
	return out


## The box around a model that stands at a place in the drawing's axes. `size`: how far it reaches to the front, back, left and right.
static func box(name: String, place: Transform3D, size: Vector4, room: float = 0.0) -> Shape:
	var points: PackedVector2Array = []
	for corner: Vector2 in [Vector2(-size.z - room, -size.x - room), Vector2(size.w + room, -size.x - room), Vector2(size.w + room, size.y + room),
			Vector2(-size.z - room, size.y + room)]:
		var spot: Vector3 = place * Vector3(corner.x, 0.0, corner.y)
		points.append(Vector2(spot.x, -spot.z))
	return Shape.new(name, points)


## How far every model reaches to the front, back, left and right.
static func sizes(errors: PackedStringArray) -> Dictionary[String, Vector4]:
	var out: Dictionary[String, Vector4] = {}
	var columns: Array[Tables.Column] = [Tables.text("model")]
	for reach: String in ["front", "back", "left", "right"]:
		columns.append(Tables.number(reach, "m", -20.0, 50.0))
	for row: Dictionary in Tables.load_table(SIZES, columns, errors):
		out[str(row["model"])] = Vector4(float(row["front"]), float(row["back"]), float(row["left"]), float(row["right"]))
	return out


## The walkway from the wall to the round joint of every bridge.
static func walkways(errors: PackedStringArray) -> Dictionary[String, Shape]:
	var out: Dictionary[String, Shape] = {}
	var columns: Array[Tables.Column] = [Tables.text("gate")]
	for part: String in ["wall_east", "wall_north", "hub_east", "hub_north"]:
		columns.append(Tables.number(part, "m", -5000.0, 5000.0))
	for row: Dictionary in Tables.load_table(BRIDGES, columns, errors):
		var wall: Vector2 = Vector2(float(row["wall_east"]), float(row["wall_north"]))
		var hub: Vector2 = Vector2(float(row["hub_east"]), float(row["hub_north"]))
		var aside: Vector2 = (hub - wall).normalized().orthogonal() * WALKWAY
		out[str(row["gate"])] = Shape.new("the walkway of " + str(row["gate"]), PackedVector2Array([wall + aside, hub + aside, hub - aside, wall - aside]))
	return out


## Everything of a bridge as it is drawn now: its parts are the children of one node, named like their models.
static func bridge(gate: String, drawing: Node3D, reaches: Dictionary[String, Vector4]) -> Array[Shape]:
	var out: Array[Shape] = []
	for child: Node in drawing.get_children():
		if not reaches.has(String(child.name)):
			continue
		var place: Transform3D = drawing.transform * (child as Node3D).transform
		out.append(box("%s of %s" % [child.name, gate], place, reaches[String(child.name)]))
		if child.has_node("bridge_hood"):
			out.append(box("bridge_hood of " + gate, place * (child.get_node("bridge_hood") as Node3D).transform, reaches["bridge_hood"]))
	return out


## The first two of these outlines that touch, as words, or nothing.
static func touch(some: Array[Shape], others: Array[Shape]) -> String:
	for one: Shape in some:
		for other: Shape in others:
			if one.touches(other):
				return "%s and %s" % [one.name, other.name]
	return ""


static func around(shapes: Array[Shape]) -> Rect2:
	var out: Rect2 = shapes[0].around
	for shape: Shape in shapes:
		out = out.merge(shape.around)
	return out
