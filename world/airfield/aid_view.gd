class_name AidView
extends Node3D
## Radio aids and end lights: localizer arrays, glide slope masts, their huts and the lamps across each runway end.
## It also holds the small mesh pieces that the other airfield views build with.

const TABLE: String = "res://assets/airfield/aids.tsv"
const ORANGE: Color = Color(0.82, 0.24, 0.04)
const WHITE: Color = Color(0.86, 0.86, 0.83)
const BEIGE: Color = Color(0.70, 0.65, 0.54)
const STEEL: Color = Color(0.50, 0.52, 0.53)
const CONCRETE: Color = Color(0.55, 0.54, 0.51)
const DARK: Color = Color(0.14, 0.14, 0.15)
const YELLOW: Color = Color(0.88, 0.60, 0.03)


## `heights` gives the ground at east and north.
func _init(heights: Callable) -> void:
	name = "Aids"
	var tool: SurfaceTool = start()
	var lamps: SurfaceTool = start()
	var glares: SurfaceTool = start()
	for row: Dictionary in load_aids():
		var kind: String = str(row["kind"])
		var place: Vector3 = ground_place(row, heights)
		var heading: float = deg_to_rad(float(row["heading"]))
		# +z of this frame points where the heading does, +x to the right of someone looking back at it
		var frame: Transform3D = Transform3D(Basis(Vector3.UP, PI - heading), place)
		match kind:
			"localizer":
				_localizer(tool, frame, float(row["extra"]))
			"glideslope":
				_glide_slope(tool, frame, float(row["height"]))
			"hut":
				_hut(tool, frame)
			"endlight":
				_end_light(tool, lamps, glares, frame, heading)
	add_child(drawing(tool, paint()))
	add_child(drawing(lamps, lamp_material("res://world/airfield/lamp_lens.gdshader")))
	add_child(drawing(glares, lamp_material("res://world/airfield/lamp_glare.gdshader")))


static func load_aids() -> Array[Dictionary]:
	var columns: Array[Tables.Column] = [
		Tables.text("kind"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0), Tables.number("height", "m", 0.0, 50.0), Tables.text("end"),
		Tables.number("extra", "1", -100.0, 100.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var rows: Array[Dictionary] = Tables.load_table(TABLE, columns, errors)
	for error: String in errors:
		push_error(error)
	return rows


static func ground_place(row: Dictionary, heights: Callable) -> Vector3:
	var east: float = float(row["east"])
	var north: float = float(row["north"])
	return Vector3(east, float(heights.call(east, north)), -north)


static func start() -> SurfaceTool:
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	return tool


static func drawing(tool: SurfaceTool, material: Material) -> MeshInstance3D:
	var shown: MeshInstance3D = MeshInstance3D.new()
	shown.mesh = tool.commit()
	shown.material_override = material
	return shown


static func paint() -> StandardMaterial3D:
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.vertex_color_is_srgb = true
	material.roughness = 0.6
	return material


static func lamp_material(shader: String) -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = load(shader) as Shader
	return material


## A flat face with its corners clockwise as seen from the front, starting top left.
static func quad(tool: SurfaceTool, corners: Array[Vector3], colour: Color, uvs: Array[Vector2] = []) -> void:
	var normal: Vector3 = (corners[2] - corners[0]).cross(corners[1] - corners[0]).normalized()
	for index: int in [0, 1, 2, 0, 2, 3]:
		tool.set_color(colour)
		tool.set_normal(normal)
		if not uvs.is_empty():
			tool.set_uv(uvs[index])
		tool.add_vertex(corners[index])


## A block of `size` around `middle`, turned as `frame` is.
static func box(tool: SurfaceTool, frame: Transform3D, middle: Vector3, size: Vector3, colour: Color) -> void:
	for axis: int in 3:
		for way: float in [-1.0, 1.0]:
			var normal: Vector3 = Vector3.ZERO
			normal[axis] = way
			var up: Vector3 = Vector3.BACK if axis == 1 else Vector3.UP
			var across: Vector3 = up.cross(normal)
			var half: Vector3 = size * 0.5
			var centre: Vector3 = middle + normal * half
			var x: Vector3 = across * absf(across.dot(half))
			var y: Vector3 = up * absf(up.dot(half))
			var corners: Array[Vector3] = [
				frame * (centre - x + y), frame * (centre + x + y), frame * (centre + x - y), frame * (centre - x - y),
			]
			quad(tool, corners, colour)


## A four-sided rod between two points of `frame`.
static func rod(tool: SurfaceTool, frame: Transform3D, from: Vector3, to: Vector3, half: float, colour: Color) -> void:
	var along: Vector3 = to - from
	var side: Vector3 = along.cross(Vector3.UP if absf(along.normalized().y) < 0.9 else Vector3.RIGHT).normalized()
	var turned: Transform3D = frame * Transform3D(Basis(side, along.normalized(), side.cross(along.normalized())), (from + to) * 0.5)
	box(tool, turned, Vector3.ZERO, Vector3(half * 2.0, along.length(), half * 2.0), colour)


## A row of antennas square to the runway: posts with a boom that carries short white rods, on a long pad.
static func _localizer(tool: SurfaceTool, frame: Transform3D, width: float) -> void:
	var antennas: int = maxi(8, roundi(width / 1.45))
	box(tool, frame, Vector3(0.0, -0.1, 0.0), Vector3(width + 3.0, 0.35, 5.0), CONCRETE)
	rod(tool, frame, Vector3(-width * 0.5, 0.7, -0.9), Vector3(width * 0.5, 0.7, -0.9), 0.05, ORANGE)
	for index: int in antennas:
		var x: float = width * (float(index) / (antennas - 1) - 0.5)
		for z: float in [-0.9, 0.9]:
			rod(tool, frame, Vector3(x, 0.0, z), Vector3(x, 2.1, z), 0.05, ORANGE)
		rod(tool, frame, Vector3(x, 2.1, -1.5), Vector3(x, 2.1, 1.6), 0.055, ORANGE)
		for element: int in 6:
			var z: float = -1.35 + element * 0.55
			var half: float = 0.55 - element * 0.04
			rod(tool, frame, Vector3(x - half, 2.1, z), Vector3(x + half, 2.1, z), 0.022, WHITE)
		rod(tool, frame, Vector3(x, 1.2, -0.9), Vector3(x, 2.05, 0.9), 0.025, STEEL)
	# the monitor mast in front of the row
	rod(tool, frame, Vector3(0.0, 0.0, 3.0), Vector3(0.0, 3.0, 3.0), 0.05, WHITE)
	box(tool, frame, Vector3(0.0, 3.0, 3.0), Vector3(0.9, 0.3, 0.15), ORANGE)


## A lattice mast in bands of orange and white, with three antenna panels that face the approach.
static func _glide_slope(tool: SurfaceTool, frame: Transform3D, height: float) -> void:
	box(tool, frame, Vector3(0.0, 0.0, 0.0), Vector3(2.2, 0.25, 2.2), CONCRETE)
	var bands: int = 7
	var step: float = height / bands
	var legs: Array[Vector3] = [Vector3(-0.35, 0.0, -0.3), Vector3(0.35, 0.0, -0.3), Vector3(0.0, 0.0, 0.3)]
	for band: int in bands:
		var colour: Color = ORANGE if band % 2 == 0 else WHITE
		var low: Vector3 = Vector3.UP * step * band
		var high: Vector3 = Vector3.UP * step * (band + 1)
		for index: int in 3:
			var here: Vector3 = legs[index]
			var next: Vector3 = legs[(index + 1) % 3]
			rod(tool, frame, here + low, here + high, 0.05, colour)
			rod(tool, frame, here + low, next + high, 0.022, colour)
			rod(tool, frame, here + high, next + high, 0.022, colour)
	for share: float in [0.34, 0.66, 0.97]:
		var y: float = height * share
		rod(tool, frame, Vector3(0.0, y, 0.3), Vector3(0.0, y, 0.75), 0.04, STEEL)
		box(tool, frame, Vector3(0.0, y, 0.85), Vector3(2.0, 0.55, 0.16), WHITE)
		box(tool, frame, Vector3(0.0, y, 0.95), Vector3(1.7, 0.09, 0.05), ORANGE)
	box(tool, frame, Vector3(0.0, height + 0.25, 0.0), Vector3(0.16, 0.3, 0.16), Color(0.65, 0.05, 0.03))


## The equipment shelter: 3 by 4 m, a flat roof with a lip, a door and a cooling unit.
static func _hut(tool: SurfaceTool, frame: Transform3D) -> void:
	box(tool, frame, Vector3(0.0, 0.0, 0.0), Vector3(4.2, 0.4, 5.2), CONCRETE)
	box(tool, frame, Vector3(0.0, 1.5, 0.0), Vector3(3.0, 2.6, 4.0), WHITE)
	box(tool, frame, Vector3(0.0, 2.86, 0.0), Vector3(3.2, 0.16, 4.2), BEIGE)
	box(tool, frame, Vector3(-0.4, 1.2, 2.02), Vector3(0.95, 2.0, 0.05), BEIGE)
	box(tool, frame, Vector3(-0.1, 1.2, 2.06), Vector3(0.07, 0.07, 0.05), DARK)
	box(tool, frame, Vector3(1.7, 1.3, 0.6), Vector3(0.45, 1.1, 1.0), STEEL)
	rod(tool, frame, Vector3(1.2, 2.9, -1.6), Vector3(1.2, 3.8, -1.6), 0.02, DARK)


static func _end_light(tool: SurfaceTool, lamps: SurfaceTool, glares: SurfaceTool, frame: Transform3D, heading: float) -> void:
	box(tool, frame, Vector3(0.0, 0.015, 0.0), Vector3(0.3, 0.03, 0.3), CONCRETE)
	rod(tool, frame, Vector3(0.0, 0.0, 0.0), Vector3(0.0, 0.24, 0.0), 0.03, YELLOW)
	box(tool, frame, Vector3(0.0, 0.33, 0.0), Vector3(0.20, 0.19, 0.20), STEEL)
	# one lens towards the runway (red), one towards the approach (green)
	for way: float in [1.0, -1.0]:
		var z: float = way * 0.104
		var corners: Array[Vector3] = [
			frame * Vector3(-0.075 * way, 0.40, z), frame * Vector3(0.075 * way, 0.40, z),
			frame * Vector3(0.075 * way, 0.27, z), frame * Vector3(-0.075 * way, 0.27, z),
		]
		lamps.set_uv2(Vector2(-1.0, heading))
		quad(lamps, corners, Color.WHITE)
	glare(glares, frame * Vector3(0.0, 0.34, 0.0), -1.0, heading)


## A point of light that stays a few pixels wide far away. `angle` is a PAPI lamp's angle in degrees, or -1 for an end light.
static func glare(tool: SurfaceTool, place: Vector3, angle: float, heading: float) -> void:
	for index: int in [0, 1, 2, 0, 2, 3]:
		tool.set_uv([Vector2(-1.0, 1.0), Vector2(1.0, 1.0), Vector2(1.0, -1.0), Vector2(-1.0, -1.0)][index] as Vector2)
		tool.set_uv2(Vector2(angle, heading))
		tool.add_vertex(place)
