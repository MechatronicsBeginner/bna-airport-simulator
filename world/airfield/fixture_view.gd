class_name FixtureView
extends Node3D
## Lamps beside runways and taxiways: a foot plate, a yellow stem that breaks off when hit, and a glass dome.

const TABLE: String = "res://assets/ground/fixtures.tsv"
const GLASS: Dictionary[String, Color] = {"runway": Color(0.86, 0.88, 0.88), "taxiway": Color(0.05, 0.16, 0.75)}
const STEM: Color = Color(0.86, 0.55, 0.05)
const PLATE: Color = Color(0.30, 0.30, 0.30)
const SIDES: int = 12


## `heights` gives the ground at east and north.
func _init(heights: Callable) -> void:
	name = "Fixtures"
	var columns: Array[Tables.Column] = [
		Tables.text("kind"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	var places: Dictionary[String, Array] = {"runway": [], "taxiway": []}
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var east: float = float(row["east"])
		var north: float = float(row["north"])
		places[str(row["kind"])].append(Vector3(east, float(heights.call(east, north)) + 0.03, -north))
	for error: String in errors:
		push_error(error)
	var material: StandardMaterial3D = StandardMaterial3D.new()
	material.vertex_color_use_as_albedo = true
	material.vertex_color_is_srgb = true
	material.roughness = 0.35
	for kind: String in places:
		var many: MultiMesh = MultiMesh.new()
		many.transform_format = MultiMesh.TRANSFORM_3D
		many.mesh = _lamp(GLASS[kind])
		many.instance_count = places[kind].size()
		for index: int in many.instance_count:
			many.set_instance_transform(index, Transform3D(Basis.IDENTITY, places[kind][index] as Vector3))
		var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
		drawing.multimesh = many
		drawing.material_override = material
		add_child(drawing)


static func _lamp(glass: Color) -> ArrayMesh:
	# radius and height of each ring, with the colour of the band above it
	var rings: Array[Array] = [
		[0.15, 0.0, PLATE], [0.15, 0.03, PLATE], [0.035, 0.035, STEM], [0.035, 0.20, STEM], [0.085, 0.22, PLATE],
		[0.085, 0.25, glass], [0.075, 0.33, glass], [0.045, 0.385, glass], [0.0, 0.40, glass],
	]
	var tool: SurfaceTool = SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	for index: int in rings.size() - 1:
		var low: Array = rings[index]
		var high: Array = rings[index + 1]
		tool.set_color(low[2] as Color)
		tool.set_smooth_group(index)
		for side: int in SIDES:
			var corners: Array[Vector3] = []
			for pair: Array in [[low, side], [low, side + 1], [high, side], [high, side + 1]]:
				var angle: float = TAU * float(pair[1]) / SIDES
				var ring: Array = pair[0] as Array
				corners.append(Vector3(cos(angle) * float(ring[0]), float(ring[1]), sin(angle) * float(ring[0])))
			for corner: int in [0, 1, 2, 1, 3, 2]:
				tool.add_vertex(corners[corner])
	tool.generate_normals()
	return tool.commit()
