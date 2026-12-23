class_name ApproachLightView
extends Node3D
## Approach lights: rows of lamps on lattice masts, all in one plane above the uneven ground.

const TABLE: String = "res://assets/ground/approach_lights.tsv"
const COLOURS: Dictionary[String, Color] = {"white": Color(1.0, 0.93, 0.80), "red": Color(1.0, 0.10, 0.04), "flash": Color(0.86, 0.92, 1.0)}
const ORANGE: Color = Color(0.80, 0.27, 0.05)
const STEEL: Color = Color(0.55, 0.56, 0.56)
const SECTION: float = 2.0 # metres of mast in one piece
const TALL: float = 1.6 # metres above which a lattice mast carries a row, below it two posts do
const FLASHES: float = 2.0 # a second

var _lamps: Array[ShaderMaterial] = []


func _init() -> void:
	name = "ApproachLights"
	var columns: Array[Tables.Column] = [
		Tables.text("end"), Tables.text("row"), Tables.text("colour"), Tables.whole("lamps", "", 1, 20), Tables.number("gap", "m", 0.0, 5.0),
		Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0), Tables.number("heading", "deg", 0.0, 360.0),
		Tables.number("foot", "m", -100.0, 100.0), Tables.number("lamp", "m", -100.0, 100.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var lamps: Dictionary[String, Array] = {"white": [], "red": [], "flash": []}
	var delays: PackedFloat32Array = PackedFloat32Array()
	var masts: Array[Transform3D] = []
	var bars: Array[Transform3D] = []
	var stations: Dictionary[String, int] = {}
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var place: Vector3 = Vector3(float(row["east"]), float(row["lamp"]), -float(row["north"]))
		var facing: Basis = Basis(Vector3.UP, -deg_to_rad(float(row["heading"])))
		var count: int = int(row["lamps"])
		var gap: float = float(row["gap"])
		var rise: float = float(row["lamp"]) - float(row["foot"])
		var colour: String = str(row["colour"])
		for index: int in count:
			lamps[colour].append(Transform3D(facing, place + facing.x * (index - (count - 1) * 0.5) * gap))
		if colour == "flash":
			var end: String = str(row["end"])
			stations[end] = stations.get(end, 0) + 1
			delays.append(stations[end])
			continue
		if rise < 0.1:
			continue
		bars.append(Transform3D(facing.scaled_local(Vector3((count - 1) * gap + 0.3, 1.0, 1.0)), place + Vector3.DOWN * 0.16))
		if rise > TALL:
			_stand(masts, place, facing, rise)
		else:
			for side: float in [-0.5, 0.5]:
				var foot: Vector3 = place + facing.x * (count - 1) * gap * side * 0.8 + Vector3.DOWN * rise
				var upright: Basis = facing * Basis(Vector3.BACK, PI / 2.0).scaled_local(Vector3(rise - 0.12, 1.0, 1.0))
				bars.append(Transform3D(upright, foot + Vector3.UP * (rise - 0.12) * 0.5))
	for error: String in errors:
		push_error(error)
	var paint: StandardMaterial3D = StandardMaterial3D.new()
	paint.vertex_color_use_as_albedo = true
	paint.vertex_color_is_srgb = true
	paint.roughness = 0.6
	_draw_many(_mast_section(), masts, paint)
	_draw_many(_bar(), bars, paint)
	for colour: String in lamps:
		var places: Array[Transform3D] = []
		places.assign(lamps[colour])
		var glow: ShaderMaterial = ShaderMaterial.new()
		glow.shader = preload("res://world/airfield/approach_lamp.gdshader")
		glow.set_shader_parameter("colour", COLOURS[colour])
		glow.set_shader_parameter("flashes", FLASHES if colour == "flash" else 0.0)
		_lamps.append(glow)
		_draw_many(_lamp(), places, glow, delays if colour == "flash" else PackedFloat32Array())


## Brightness of all lamps: 0 is off, 1 is the highest step.
func set_brightness(share: float) -> void:
	for glow: ShaderMaterial in _lamps:
		glow.set_shader_parameter("brightness", share)


static func _stand(masts: Array[Transform3D], place: Vector3, facing: Basis, rise: float) -> void:
	var pieces: int = ceili((rise - 0.2) / SECTION)
	var stretch: float = (rise - 0.2) / (pieces * SECTION)
	for piece: int in pieces:
		masts.append(Transform3D(facing.scaled_local(Vector3(1.0, stretch, 1.0)), place + Vector3.DOWN * (rise - piece * SECTION * stretch)))


func _draw_many(mesh: Mesh, places: Array[Transform3D], material: Material, delays: PackedFloat32Array = PackedFloat32Array()) -> void:
	var many: MultiMesh = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_custom_data = not delays.is_empty()
	many.mesh = mesh
	many.instance_count = places.size()
	for index: int in places.size():
		many.set_instance_transform(index, places[index])
		if many.use_custom_data:
			many.set_instance_custom_data(index, Color(delays[index], 0.0, 0.0))
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = many
	drawing.material_override = material
	add_child(drawing)


## Three legs with a zigzag between them, one section high.
static func _mast_section() -> ArrayMesh:
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_color(ORANGE)
	var legs: Array[Vector3] = []
	for side: int in 3:
		legs.append(Vector3(sin(TAU * side / 3.0), 0.0, cos(TAU * side / 3.0)) * 0.24)
	for side: int in 3:
		var here: Vector3 = legs[side]
		var next: Vector3 = legs[(side + 1) % 3]
		_rod(tool, here, here + Vector3.UP * SECTION, 0.03)
		for step: int in 4:
			var low: Vector3 = Vector3.UP * step * SECTION / 4.0
			var high: Vector3 = Vector3.UP * (step + 1) * SECTION / 4.0
			_rod(tool, (here if step % 2 == 0 else next) + low, (next if step % 2 == 0 else here) + high, 0.015)
	tool.generate_normals()
	return tool.commit()


## A crossbar one metre long, to be stretched.
static func _bar() -> ArrayMesh:
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_color(STEEL)
	_rod(tool, Vector3(-0.5, 0.0, 0.0), Vector3(0.5, 0.0, 0.0), 0.045)
	tool.generate_normals()
	return tool.commit()


## A four-sided rod.
static func _rod(tool: SurfaceTool, from: Vector3, to: Vector3, half: float) -> void:
	var along: Vector3 = (to - from).normalized()
	var side: Vector3 = along.cross(Vector3.UP if absf(along.y) < 0.9 else Vector3.RIGHT).normalized() * half
	var other: Vector3 = along.cross(side)
	var ring: Array[Vector3] = [side + other, other - side, -side - other, side - other]
	for index: int in 4:
		var a: Vector3 = ring[index]
		var b: Vector3 = ring[(index + 1) % 4]
		for corner: Vector3 in [from + a, from + b, to + a, from + b, to + b, to + a]:
			tool.add_vertex(corner)


## A round lamp that looks outward along the approach, tilted up a little. UV.x is 1 on the glass.
static func _lamp() -> ArrayMesh:
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var tilt: Basis = Basis(Vector3.RIGHT, deg_to_rad(-6.0))
	var rings: Array[Array] = [[0.0, -0.10], [0.05, -0.10], [0.105, 0.04], [0.105, 0.07], [0.0, 0.07]]
	for index: int in rings.size() - 1:
		tool.set_uv(Vector2(1.0 if index == rings.size() - 2 else 0.0, 0.0))
		tool.set_smooth_group(index)
		for side: int in 12:
			var corners: Array[Vector3] = []
			for pair: Array in [[index, side], [index, side + 1], [index + 1, side], [index + 1, side + 1]]:
				var angle: float = TAU * float(pair[1]) / 12.0
				var ring: Array = rings[int(pair[0])]
				corners.append(tilt * Vector3(cos(angle) * float(ring[0]), sin(angle) * float(ring[0]), float(ring[1])))
			for corner: int in [0, 2, 1, 1, 2, 3]:
				tool.add_vertex(corners[corner])
	tool.generate_normals()
	return tool.commit()
