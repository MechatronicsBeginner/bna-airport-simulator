class_name HoseView
extends Node3D
## The hoses between parked aircraft and what feeds them. tools/vehicles/place_vehicles.py works out the way of each.
## The yellow air hose is laid from short finished pieces, the smooth black fuel hose is one tube.

const TABLE: String = "res://assets/vehicles/hoses.tsv"
## The aircraft that never leave. Their hoses always lie there, all others only during their job.
const PARKED: String = "res://data/airport/parked.tsv"
## Length of one finished piece of air hose in metres, as tools/workshop/models/hoses.py made it.
const PIECE: float = 0.11
const FUEL_RADIUS: float = 0.038
const SIDES: int = 10
const REACH: float = 600.0
## Paint and age. The pieces have their own colours, only the age counts.
const LOOK: Color = Color(1.0, 1.0, 1.0, 0.95)

var _kit: KitModels
var _rubber: StandardMaterial3D = StandardMaterial3D.new()
## The hoses at gates with flights: [gate, job, both drawings].
var _changing: Array[Array] = []


func _init(kit: KitModels) -> void:
	name = "Hoses"
	_kit = kit
	_rubber.albedo_color = Color(0.045, 0.045, 0.048)
	_rubber.roughness = 0.72
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.text("hose"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var ways: Dictionary[String, PackedVector3Array] = {}
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var key: String = "%s:%s" % [row["hose"], row["gate"]]
		if not ways.has(key):
			ways[key] = PackedVector3Array()
		ways[key].append(Vector3(float(row["east"]), float(row["height"]), -float(row["north"])))
	var stay: PackedStringArray = []
	columns = [Tables.text("gate")]
	for row: Dictionary in Tables.load_table(PARKED, columns, errors):
		stay.append(str(row["gate"]))
	for error: String in errors:
		push_error(error)
	for key: String in ways:
		var way: PackedVector3Array = ways[key]
		var air: bool = key.begins_with("air:")
		var frames: Array[Basis] = _frames(way)
		var middle: Vector3 = (way[0] + way[way.size() - 1]) / 2.0
		var hose: GeometryInstance3D = _pieces(way, frames, middle) if air else _tube(way, frames, middle)
		# the distance for the range counts to the middle of the hose
		hose.position = middle
		hose.visibility_range_end = REACH
		add_child(hose)
		var ahead: Vector3 = (way[way.size() - 1] - way[0]) * Vector3(1.0, 0.0, 1.0)
		var end: MeshInstance3D = _kit.copy("air_cuff" if air else "fuel_nozzle", Transform3D(Basis.looking_at(ahead), way[way.size() - 1]), LOOK, false)
		if not air:
			# the hose ends where the nozzle begins
			end.position.y += 0.36
		end.visibility_range_end = REACH
		add_child(end)
		if not stay.has(key.get_slice(":", 1)):
			_changing.append([key.get_slice(":", 1), key.get_slice(":", 0), hose, end])
	show_work({}, 0.0)


## `works` holds the work at every gate with an aircraft, by the gate's name. `now` is in seconds of game time.
func show_work(works: Dictionary[String, GateWork], now: float) -> void:
	for row: Array in _changing:
		var work: GateWork = works.get(row[0])
		var lies: bool = work != null and work.is_on(row[1] as String, now)
		(row[2] as Node3D).visible = lies
		(row[3] as Node3D).visible = lies


## The way each point looks: z back along the hose, x and y across it. Carried along from point to point, so that nothing twists.
func _frames(way: PackedVector3Array) -> Array[Basis]:
	var frames: Array[Basis] = []
	var up: Vector3 = Vector3.RIGHT
	for index: int in way.size():
		var ahead: Vector3 = (way[mini(index + 1, way.size() - 1)] - way[maxi(index - 1, 0)]).normalized()
		if index == 0:
			up = Vector3.RIGHT if absf(ahead.y) > 0.7 else Vector3.UP
		var side: Vector3 = ahead.cross(up).normalized()
		up = side.cross(ahead)
		frames.append(Basis(side, up, -ahead))
	return frames


func _pieces(way: PackedVector3Array, frames: Array[Basis], middle: Vector3) -> MultiMeshInstance3D:
	var places: Array[Transform3D] = []
	for index: int in way.size() - 1:
		var step: Vector3 = way[index + 1] - way[index]
		var ahead: Vector3 = step.normalized()
		var side: Vector3 = ahead.cross(frames[index].y).normalized()
		places.append(Transform3D(Basis(side, side.cross(ahead), -step / PIECE), way[index] - middle))
	return _kit.cluster("air_hose", places, LOOK)


func _tube(way: PackedVector3Array, frames: Array[Basis], middle: Vector3) -> MeshInstance3D:
	var points: PackedVector3Array = PackedVector3Array()
	var normals: PackedVector3Array = PackedVector3Array()
	var corners: PackedInt32Array = PackedInt32Array()
	for index: int in way.size():
		for side: int in SIDES:
			var turn: float = TAU * side / SIDES
			var out: Vector3 = frames[index].x * cos(turn) + frames[index].y * sin(turn)
			points.append(way[index] - middle + out * FUEL_RADIUS)
			normals.append(out)
			if index > 0:
				var here: int = index * SIDES + side
				var next: int = index * SIDES + (side + 1) % SIDES
				corners.append_array([here - SIDES, next, here, here - SIDES, next - SIDES, next])
	var parts: Array = []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = points
	parts[Mesh.ARRAY_NORMAL] = normals
	parts[Mesh.ARRAY_INDEX] = corners
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, parts)
	mesh.surface_set_material(0, _rubber)
	var drawing: MeshInstance3D = MeshInstance3D.new()
	drawing.mesh = mesh
	return drawing
