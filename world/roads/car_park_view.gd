class_name CarParkView
extends Node3D
## What stands and what is painted in the car parks: the lines between the stalls and the light masts.

const STALLS: String = "res://assets/roads/stalls.tsv"
const LAMPS: String = "res://assets/roads/lamps.tsv"
const FOLDER: String = "res://assets/roads/"
const GROUND: String = "res://assets/ground/"
const TILE: float = 250.0
const STALL_LONG: float = 5.2
const LINE_WIDE: float = 0.1
## The paint lies this much above the asphalt, in metres.
const LIFT: float = 0.035
const STALL_REACH: float = 1100.0
const LAMP_REACH: float = 1800.0
const STEEL: Color = Color(0.33, 0.34, 0.35)
## Masts higher than this carry four lamps at the top and two more halfway, as the laser scan shows them, in metres.
const HIGH_MAST: float = 14.0
const MIDDLE_LAMPS: float = 9.9


func _init() -> void:
	name = "CarParks"
	var errors: PackedStringArray = PackedStringArray()
	var place: Array[Tables.Column] = [Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0)]
	var stalls: Array[Tables.Column] = place.duplicate()
	stalls.append_array([Tables.number("heading", "deg", 0.0, 180.0), Tables.number("height behind", "m", -100.0, 500.0),
			Tables.number("height before", "m", -100.0, 500.0)])
	_draw(Tables.load_table(STALLS, stalls, errors), _stall_mesh(), _stall_place, STALL_REACH, false)
	var lamps: Array[Tables.Column] = place.duplicate()
	lamps.append_array([Tables.number("foot", "m", -100.0, 500.0), Tables.number("height", "m", 1.0, 30.0)])
	var masts: Array[Dictionary] = Tables.load_table(LAMPS, lamps, errors)
	_draw(masts, _mast_mesh(), _mast_place, LAMP_REACH, true)
	var heads: Array[Dictionary] = []
	for mast: Dictionary in masts:
		heads.append(mast.merged({"turn": 0.0}))
		if float(mast["height"]) > HIGH_MAST:
			heads.append(mast.merged({"turn": PI / 2.0}))
			heads.append(mast.merged({"turn": 0.0, "height": MIDDLE_LAMPS}, true))
	_draw(heads, _head_mesh(), _head_place, LAMP_REACH, true)
	for error: String in errors:
		push_error(error)


func _draw(rows: Array[Dictionary], mesh: Mesh, place: Callable, reach: float, shadows: bool) -> void:
	var tiles: Dictionary[Vector2i, Array] = {}
	for row: Dictionary in rows:
		var key: Vector2i = Vector2i(floori(float(row["east"]) / TILE), floori(float(row["north"]) / TILE))
		if not tiles.has(key):
			tiles[key] = []
		tiles[key].append(row)
	for key: Vector2i in tiles:
		var first: Transform3D = place.call(tiles[key][0])
		var many: MultiMesh = MultiMesh.new()
		many.transform_format = MultiMesh.TRANSFORM_3D
		many.mesh = mesh
		many.instance_count = tiles[key].size()
		for index: int in tiles[key].size():
			var here: Transform3D = place.call(tiles[key][index])
			here.origin -= first.origin
			many.set_instance_transform(index, here)
		var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
		drawing.multimesh = many
		drawing.position = first.origin
		drawing.visibility_range_end = reach
		drawing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(drawing)


func _stall_place(row: Dictionary) -> Transform3D:
	var behind: float = float(row["height behind"])
	var before: float = float(row["height before"])
	var turn: Basis = Basis(Vector3.UP, -deg_to_rad(float(row["heading"]))) * Basis(Vector3.RIGHT, atan2(before - behind, STALL_LONG))
	return Transform3D(turn, Vector3(float(row["east"]), (behind + before) / 2.0 + LIFT, -float(row["north"])))


func _mast_place(row: Dictionary) -> Transform3D:
	return Transform3D(Basis.from_scale(Vector3(1.0, float(row["height"]), 1.0)), Vector3(float(row["east"]), float(row["foot"]), -float(row["north"])))


func _head_place(row: Dictionary) -> Transform3D:
	return Transform3D(Basis(Vector3.UP, float(row["turn"])), Vector3(float(row["east"]), float(row["foot"]) + float(row["height"]), -float(row["north"])))


func _stall_mesh() -> Mesh:
	var line: PlaneMesh = PlaneMesh.new()
	line.size = Vector2(LINE_WIDE, STALL_LONG)
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = preload("res://world/roads/road.gdshader")
	material.set_shader_parameter("kind", 7)
	material.set_shader_parameter("paint_reach", STALL_REACH)
	GroundPhoto.dress(material)
	material.set_shader_parameter("broad", load(FOLDER + "road_colour.jpg"))
	material.set_shader_parameter("asphalt", load(GROUND + "asphalt_04_color.jpg"))
	material.set_shader_parameter("concrete", load(GROUND + "asphalt_06_color.jpg"))
	line.material = material
	return line


func _steel() -> StandardMaterial3D:
	var steel: StandardMaterial3D = StandardMaterial3D.new()
	steel.albedo_color = STEEL
	steel.roughness = 0.6
	steel.metallic = 0.3
	return steel


func _mast_mesh() -> Mesh:
	var mast: CylinderMesh = CylinderMesh.new()
	mast.height = 1.0
	mast.bottom_radius = 0.11
	mast.top_radius = 0.06
	mast.radial_segments = 8
	mast.rings = 1
	mast.cap_bottom = false
	mast.material = _steel()
	var tool: SurfaceTool = SurfaceTool.new()
	# its foot at the origin, so that the height only stretches it
	tool.append_from(mast, 0, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.5, 0.0)))
	tool.set_material(mast.material)
	return tool.commit()


func _head_mesh() -> Mesh:
	var tool: SurfaceTool = SurfaceTool.new()
	for side: float in [-1.0, 1.0]:
		var arm: BoxMesh = BoxMesh.new()
		arm.size = Vector3(0.7, 0.06, 0.06)
		tool.append_from(arm, 0, Transform3D(Basis.IDENTITY, Vector3(side * 0.35, -0.08, 0.0)))
		var head: BoxMesh = BoxMesh.new()
		head.size = Vector3(0.7, 0.13, 0.34)
		tool.append_from(head, 0, Transform3D(Basis.IDENTITY, Vector3(side * 1.02, -0.08, 0.0)))
	tool.set_material(_steel())
	return tool.commit()
