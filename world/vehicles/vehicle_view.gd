class_name VehicleView
extends Node3D
## Every vehicle that stands still, on the ramp and in the car parks: one MultiMesh for each tile, kind and level of detail.

const TABLE: String = "res://assets/vehicles/places.tsv"
const CARS: PackedStringArray = ["saloon", "suv", "pickup", "van"]
## Cars are so many that their tiles are small, or the detailed ones would reach too far.
const CAR_TILE: float = 160.0
const RAMP_TILE: float = 500.0
## Metres to the middle of a tile where the plain mesh takes over, and where nothing is drawn any more.
const CAR_DETAIL: float = 190.0
const CAR_REACH: float = 4000.0
const RAMP_DETAIL: float = 700.0
const RAMP_REACH: float = 2000.0
const SMALL_REACH: float = 400.0
const SMALL: PackedStringArray = ["cone", "chocks"]


func _init() -> void:
	name = "Vehicles"
	var models: VehicleModels = VehicleModels.new()
	var columns: Array[Tables.Column] = [
		Tables.text("vehicle"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.number("colour", "", 0.0, 20.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var groups: Dictionary[String, Array] = {}
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var kind: String = str(row["vehicle"])
		var side: float = CAR_TILE if CARS.has(kind) else RAMP_TILE
		var key: String = "%s:%d:%d" % [kind, floori(float(row["east"]) / side), floori(float(row["north"]) / side)]
		if not groups.has(key):
			groups[key] = []
		groups[key].append(row)
	for error: String in errors:
		push_error(error)
	for key: String in groups:
		var kind: String = key.get_slice(":", 0)
		var rows: Array = groups[key]
		if CARS.has(kind):
			_add(models, kind, rows, false, 0.0, CAR_DETAIL)
			_add(models, kind, rows, true, CAR_DETAIL, CAR_REACH)
		elif SMALL.has(kind):
			_add(models, kind, rows, false, 0.0, SMALL_REACH)
		else:
			_add(models, kind, rows, false, 0.0, RAMP_DETAIL)
			_add(models, kind, rows, true, RAMP_DETAIL, RAMP_REACH)


func _add(models: VehicleModels, kind: String, rows: Array, far: bool, from: float, to: float) -> void:
	var middle: Vector3 = Vector3.ZERO
	for row: Dictionary in rows:
		middle += Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))
	middle /= rows.size()
	var many: MultiMesh = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_custom_data = true
	many.mesh = models.mesh(kind, far)
	many.instance_count = rows.size()
	for index: int in rows.size():
		var row: Dictionary = rows[index]
		var spot: Vector3 = Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))
		var turn: Basis = Basis(Vector3.UP, -deg_to_rad(float(row["heading"])))
		many.set_instance_transform(index, Transform3D(turn, spot - middle))
		many.set_instance_custom_data(index, VehicleModels.PAINTS[int(row["colour"])])
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = many
	drawing.material_override = models.material
	# the distance for the range counts to the middle of the vehicles
	drawing.position = middle
	drawing.visibility_range_begin = from
	drawing.visibility_range_end = to
	add_child(drawing)
