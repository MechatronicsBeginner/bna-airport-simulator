class_name BusStationView
extends Node3D
## The two stops of the bus to the satellite, put together from finished pieces of the workshop. Their sliding doors open while a bus stands there.
## tools/ground/place_stations.py decides which piece stands where.

const TABLE: String = "res://assets/buildings/stations.tsv"
## Metres up to which doors, seats and signs are drawn.
const SMALL_REACH: float = 600.0
const SMALL: PackedStringArray = ["stop_leaf", "stop_bench", "dock_queue"]
const BUS: String = "cobus"


class Leaf:
	extends RefCounted
	var drawing: MeshInstance3D
	var stop: String
	var closed: Vector3
	## From its closed place to its open one.
	var way: Vector3


var _leaves: Array[Leaf] = []
var _open: Dictionary[String, float] = {}


func _init(models: KitModels = null) -> void:
	name = "BusStations"
	var kit: KitModels = models if models != null else KitModels.new()
	var columns: Array[Tables.Column] = [
		Tables.text("piece"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.number("stretch", "-", 0.05, 3.0),
		Tables.number("rise", "-", -0.2, 0.2), Tables.number("red", "-", 0.0, 1.0), Tables.number("green", "-", 0.0, 1.0),
		Tables.number("blue", "-", 0.0, 1.0), Tables.number("age", "-", 0.0, 1.0), Tables.text("stop"), Tables.number("slide", "m", -3.0, 3.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var piece: String = str(row["piece"])
		var turn: Basis = Basis(Vector3.UP, -deg_to_rad(float(row["heading"])))
		var along: Vector3 = turn.x
		# a piece of a slope is pushed up along its length, so that what stands on it stays upright
		turn.x = (along + Vector3.UP * float(row["rise"])) * float(row["stretch"])
		var place: Transform3D = Transform3D(turn, Vector3(float(row["east"]), float(row["height"]), -float(row["north"])))
		var look: Color = Color(float(row["red"]), float(row["green"]), float(row["blue"]), float(row["age"]))
		var drawing: MeshInstance3D = kit.copy(piece, place, look, piece == BUS)
		if piece in SMALL:
			drawing.visibility_range_end = SMALL_REACH
		if piece == BUS:
			RampTrafficView.hang_doors(kit, drawing, look)
		add_child(drawing)
		if str(row["stop"]) != "-":
			var leaf: Leaf = Leaf.new()
			leaf.drawing = drawing
			leaf.stop = str(row["stop"])
			leaf.closed = place.origin
			leaf.way = along * float(row["slide"])
			_leaves.append(leaf)
	for error: String in errors:
		push_error(error)


## Moves the doors. `open` holds how far those at each stop are open, from 0 to 1; those of other stops are closed.
func show_open(open: Dictionary[String, float]) -> void:
	if open == _open:
		return
	_open = open
	for leaf: Leaf in _leaves:
		leaf.drawing.position = leaf.closed + leaf.way * smoothstep(0.0, 1.0, float(open.get(leaf.stop, 0.0)))


## Which stops have doors.
func stops() -> PackedStringArray:
	var found: PackedStringArray = []
	for leaf: Leaf in _leaves:
		if leaf.stop not in found:
			found.append(leaf.stop)
	return found
