class_name VehicleView
extends Node3D
## Every vehicle that stands still, as a finished model from tools/workshop. On the ramp and at the curbs each is a node of its own, with
## the detail its own distance needs. The thousands of cars in the car parks are drawn field by field from far away, tile by tile when
## they come closer, and one by one beside the camera.

const TABLE: String = "res://assets/vehicles/places.tsv"
const RAMP: String = "res://assets/vehicles/ramp.tsv"
const CARS: PackedStringArray = ["saloon", "suv", "pickup", "van"]
const FIELD: float = 400.0
const TILE: float = 80.0
## Metres to the middle of a tile where its cars become single ones, to the middle of a field where it falls into tiles, and where
## nothing is drawn any more.
const SINGLE_WITHIN: float = 130.0
const TILES_WITHIN: float = 700.0
const CAR_REACH: float = 4000.0
const RAMP_REACH: float = 2000.0
const SMALL_REACH: float = 500.0
const SMALL: PackedStringArray = ["cone", "chocks", "extinguisher_cart"]
## Age of the youngest and the oldest car, and of the buses at the curb.
const CAR_AGE: Vector2 = Vector2(0.02, 0.30)
const BUS_AGE: float = 0.25

var _kit: KitModels


func _init(kit: KitModels = null) -> void:
	name = "Vehicles"
	_kit = kit if kit != null else KitModels.new()
	var columns: Array[Tables.Column] = [
		Tables.text("vehicle"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.number("colour", "", 0.0, 20.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var cars: Array[Dictionary] = []
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		if CARS.has(str(row["vehicle"])):
			row["age"] = lerpf(CAR_AGE.x, CAR_AGE.y, absf(fposmod(float(row["east"]) * 0.731 + float(row["north"]) * 0.417, 1.0)))
			cars.append(row)
		else:
			row["age"] = BUS_AGE
			_add_single(row)
	columns.append(Tables.number("age", "", 0.0, 1.0))
	for row: Dictionary in Tables.load_table(RAMP, columns, errors):
		_add_single(row)
	for error: String in errors:
		push_error(error)
	_add_cars(cars)


func _add_single(row: Dictionary) -> void:
	var kind: String = str(row["vehicle"])
	var drawing: MeshInstance3D = _kit.copy(kind, _place(row), _look(row))
	drawing.visibility_range_end = SMALL_REACH if SMALL.has(kind) else RAMP_REACH
	add_child(drawing)


static func _place(row: Dictionary) -> Transform3D:
	var spot: Vector3 = Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))
	return Transform3D(Basis(Vector3.UP, -deg_to_rad(float(row["heading"]))), spot)


static func _look(row: Dictionary) -> Color:
	return Color(VehicleModels.PAINTS[int(row["colour"])], float(row["age"]))


## Each drawing is hidden while the camera is beyond its range, and shows its children once the camera comes closer than that.
func _add_cars(rows: Array[Dictionary]) -> void:
	var plain: VehicleModels = VehicleModels.new()
	var meshes: Dictionary[String, Mesh] = {}
	for kind: String in CARS:
		meshes[kind] = _kit.distant(kind)
	for field: Array[Dictionary] in _sorted(rows, FIELD):
		var kind: String = str(field[0]["vehicle"])
		var middle: Vector3 = _middle(field)
		var far: MultiMeshInstance3D = _many(plain.mesh(kind, true), field, middle)
		far.material_override = plain.material
		far.position = middle
		far.visibility_range_begin = TILES_WITHIN
		far.visibility_range_end = CAR_REACH
		add_child(far)
		for tile: Array[Dictionary] in _sorted(field, TILE):
			var spot: Vector3 = _middle(tile)
			var drawing: MultiMeshInstance3D = _many(meshes[kind], tile, spot)
			drawing.position = spot - middle
			drawing.visibility_parent = ^".."
			drawing.visibility_range_begin = SINGLE_WITHIN
			far.add_child(drawing)
			var single: Node3D = Node3D.new()
			single.visibility_parent = ^".."
			drawing.add_child(single)
			for row: Dictionary in tile:
				var place: Transform3D = _place(row)
				single.add_child(_kit.copy(kind, Transform3D(place.basis, place.origin - spot), _look(row), false))


## The cars of one kind in one square of the ground, for every kind and square.
static func _sorted(rows: Array[Dictionary], side: float) -> Array[Array]:
	var groups: Dictionary[Vector3i, Array] = {}
	for row: Dictionary in rows:
		var key: Vector3i = Vector3i(CARS.find(str(row["vehicle"])), floori(float(row["east"]) / side), floori(float(row["north"]) / side))
		if not groups.has(key):
			var empty: Array[Dictionary] = []
			groups[key] = empty
		groups[key].append(row)
	return groups.values()


static func _middle(rows: Array[Dictionary]) -> Vector3:
	var total: Vector3 = Vector3.ZERO
	for row: Dictionary in rows:
		total += _place(row).origin
	return total / rows.size()


static func _many(mesh: Mesh, rows: Array[Dictionary], middle: Vector3) -> MultiMeshInstance3D:
	var many: MultiMesh = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_custom_data = true
	many.mesh = mesh
	many.instance_count = rows.size()
	for index: int in rows.size():
		var place: Transform3D = _place(rows[index])
		many.set_instance_transform(index, Transform3D(place.basis, place.origin - middle))
		many.set_instance_custom_data(index, _look(rows[index]))
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = many
	return drawing
