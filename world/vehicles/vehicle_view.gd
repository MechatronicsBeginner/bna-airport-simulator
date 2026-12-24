class_name VehicleView
extends Node3D
## Every vehicle that stands still. Cars and the ramp's plain vehicles: one MultiMesh for each tile, kind and level of detail.
## Finished models from tools/workshop: one node a piece, each with the detail its own distance needs.

const TABLE: String = "res://assets/vehicles/places.tsv"
const RAMP: String = "res://assets/vehicles/ramp.tsv"
const CARS: PackedStringArray = ["saloon", "suv", "pickup", "van"]
## Cars are so many that their tiles are small, or the detailed ones would reach too far.
const CAR_TILE: float = 160.0
const RAMP_TILE: float = 500.0
## Metres to the middle of a tile where the plain mesh takes over, and where nothing is drawn any more.
const CAR_DETAIL: float = 190.0
const CAR_REACH: float = 4000.0
const RAMP_DETAIL: float = 700.0
const RAMP_REACH: float = 2000.0
const SMALL_REACH: float = 500.0
const SMALL: PackedStringArray = ["cone", "chocks", "extinguisher_cart"]

var _kit: KitModels


func _init(kit: KitModels = null) -> void:
	name = "Vehicles"
	_kit = kit if kit != null else KitModels.new()
	var models: VehicleModels = VehicleModels.new()
	var columns: Array[Tables.Column] = [
		Tables.text("vehicle"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.number("colour", "", 0.0, 20.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var rows: Array[Dictionary] = Tables.load_table(TABLE, columns, errors)
	columns.append(Tables.number("age", "", 0.0, 1.0))
	for row: Dictionary in Tables.load_table(RAMP, columns, errors):
		if KitModels.has(str(row["vehicle"])):
			_add_finished(row)
		else:
			rows.append(row)
	for error: String in errors:
		push_error(error)
	_add_plain(models, rows)


func _add_finished(row: Dictionary) -> void:
	var kind: String = str(row["vehicle"])
	var look: Color = VehicleModels.PAINTS[int(row["colour"])]
	look.a = float(row["age"])
	var drawing: MeshInstance3D = _kit.copy(kind, _place(row), look)
	drawing.visibility_range_end = SMALL_REACH if SMALL.has(kind) else RAMP_REACH
	add_child(drawing)


static func _place(row: Dictionary) -> Transform3D:
	var spot: Vector3 = Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))
	return Transform3D(Basis(Vector3.UP, -deg_to_rad(float(row["heading"]))), spot)


func _add_plain(models: VehicleModels, rows: Array[Dictionary]) -> void:
	var groups: Dictionary[String, Array] = {}
	for row: Dictionary in rows:
		var kind: String = str(row["vehicle"])
		var side: float = CAR_TILE if CARS.has(kind) else RAMP_TILE
		var key: String = "%s:%d:%d" % [kind, floori(float(row["east"]) / side), floori(float(row["north"]) / side)]
		if not groups.has(key):
			groups[key] = []
		groups[key].append(row)
	for key: String in groups:
		var kind: String = key.get_slice(":", 0)
		var near: float = CAR_DETAIL if CARS.has(kind) else RAMP_DETAIL
		_add_tile(models, kind, groups[key], false, 0.0, near)
		_add_tile(models, kind, groups[key], true, near, CAR_REACH if CARS.has(kind) else RAMP_REACH)


func _add_tile(models: VehicleModels, kind: String, rows: Array, far: bool, from: float, to: float) -> void:
	var middle: Vector3 = Vector3.ZERO
	for row: Dictionary in rows:
		middle += _place(row).origin
	middle /= rows.size()
	var many: MultiMesh = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_custom_data = true
	many.mesh = models.mesh(kind, far)
	many.instance_count = rows.size()
	for index: int in rows.size():
		var place: Transform3D = _place(rows[index])
		many.set_instance_transform(index, Transform3D(place.basis, place.origin - middle))
		many.set_instance_custom_data(index, VehicleModels.PAINTS[int(rows[index]["colour"])])
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = many
	drawing.material_override = models.material
	# the distance for the range counts to the middle of the vehicles
	drawing.position = middle
	drawing.visibility_range_begin = from
	drawing.visibility_range_end = to
	add_child(drawing)
