class_name TerrainView
extends Node3D
## The ground around the airport: measured heights dressed in aerial photos.
##
## The ground is drawn in squares. Squares near the camera have fine cells, far ones coarse cells.
## Between two sizes the shader slides the extra corners into place, so no step and no crack shows.

const FOLDER: String = "res://assets/ground/"
## Cells along one side of a square.
const SQUARE: int = 32
const FINEST_CELL: float = 1.0
const LEVELS: int = 9
## Cells from the camera to where a level ends.
const REACH: float = 128.0
## Lowest and highest ground on the map, for leaving out squares behind the camera.
const LOWEST: float = -170.0
const HIGHEST: float = 220.0

## The detailed height map and its west edge, north edge, step and count, for others that stand on the ground.
var near_heights: Texture2D
var near_box: Vector4

var _squares: MultiMesh = MultiMesh.new()
var _material: ShaderMaterial = ShaderMaterial.new()
var _found: PackedFloat32Array = PackedFloat32Array()


func _init() -> void:
	name = "Terrain"
	_material.shader = preload("res://world/terrain/terrain.gdshader")
	GroundPhoto.dress(_material)
	_material.set_shader_parameter("ground_map", load(FOLDER + "ground.png"))
	_material.set_shader_parameter("road_map", load("res://assets/roads/road_map.png"))
	_material.set_shader_parameter("dry_grass", load(FOLDER + "withered_grass_color.jpg"))
	_material.set_shader_parameter("dry_grass_relief", load(FOLDER + "withered_grass_relief.jpg"))
	_material.set_shader_parameter("green_grass", load(FOLDER + "grass_ground_color.jpg"))
	_material.set_shader_parameter("asphalt", load(FOLDER + "asphalt_04_color.jpg"))
	_material.set_shader_parameter("rock", load(FOLDER + "marble_cliff_03_color.jpg"))
	_material.set_shader_parameter("reach", REACH)
	for grid: String in ["near", "mid", "far"]:
		var about: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "height_%s.json" % grid)) as Dictionary
		var count: int = int(about["count"])
		var bytes: PackedByteArray = FileAccess.get_file_as_bytes(FOLDER + "height_%s.r16" % grid)
		if grid == "near":
			_dig(bytes, count)
		var image: Image = Image.create_from_data(count, count, false, Image.FORMAT_R16, bytes)
		var texture: ImageTexture = ImageTexture.create_from_image(image)
		var box: Vector4 = Vector4(float(about["west"]), float(about["north"]), float(about["step"]), count)
		_material.set_shader_parameter("heights_" + grid, texture)
		_material.set_shader_parameter("height_%s_box" % grid, box)
		if grid == "near":
			near_heights = texture
			near_box = box
	_open_mouths()
	_squares.transform_format = MultiMesh.TRANSFORM_3D
	_squares.mesh = _grid()
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = _squares
	drawing.material_override = _material
	drawing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	drawing.custom_aabb = AABB(Vector3(-13000.0, LOWEST, -13000.0), Vector3(26000.0, HIGHEST - LOWEST, 26000.0))
	drawing.layers |= GroundShade.GROUND_LAYER
	add_child(drawing)


## Roads under bridges. The map holds the decks, because wheels roll on them, but the drawn ground lies below.
static func _dig(bytes: PackedByteArray, count: int) -> void:
	var cuttings: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "cuttings.json")) as Dictionary
	var cells: Array = cuttings["cells"] as Array
	for at: int in range(0, cells.size(), 3):
		bytes.encode_u16((int(cells[at]) * count + int(cells[at + 1])) * 2, int(cells[at + 2]))


## Tells the shader where tunnels begin.
func _open_mouths() -> void:
	var places: Array[Vector4] = []
	var sizes: Array[Vector4] = []
	for mouth: Dictionary in (JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "mouths.json")) as Dictionary)["mouths"] as Array:
		places.append(Vector4(float(mouth["east"]), float(mouth["north"]), float(mouth["into_east"]), float(mouth["into_north"])))
		sizes.append(Vector4(float(mouth["half"]), float(mouth["road"]), float(mouth["top"]), float(mouth["tilt"])))
	_material.set_shader_parameter("mouth_place", places)
	_material.set_shader_parameter("mouth_size", sizes)


## Chooses the squares for this camera. Call it whenever the camera has moved.
func follow(camera: Camera3D) -> void:
	var eye: Vector3 = camera.global_position
	# a long lens shows distant ground as large as a wide one shows near ground
	var zoom: float = clampf(tan(deg_to_rad(35.0)) / tan(deg_to_rad(camera.fov) / 2.0), 1.0, 4.0)
	_material.set_shader_parameter("eye", eye)
	_material.set_shader_parameter("reach", REACH * zoom)
	_found.clear()
	var planes: Array[Plane] = camera.get_frustum()
	var top: int = LEVELS - 1
	var side: float = SQUARE * FINEST_CELL * (1 << top)
	for row: int in 3:
		for column: int in 3:
			_visit(Vector2((column - 1.5) * side, (row - 1.5) * side), top, eye, zoom, planes)
	var count: int = _found.size() / 12
	if _squares.instance_count < count:
		_squares.instance_count = count + 256
	_squares.visible_instance_count = count
	var buffer: PackedFloat32Array = _found.duplicate()
	buffer.resize(_squares.instance_count * 12)
	_squares.buffer = buffer


func _visit(corner: Vector2, level: int, eye: Vector3, zoom: float, planes: Array[Plane]) -> void:
	var cell: float = FINEST_CELL * (1 << level)
	var side: float = SQUARE * cell
	var middle: Vector3 = Vector3(corner.x + side / 2.0, (LOWEST + HIGHEST) / 2.0, corner.y + side / 2.0)
	var half: Vector3 = Vector3(side, HIGHEST - LOWEST, side) / 2.0
	for plane: Plane in planes:
		var spread: float = absf(plane.normal.x) * half.x + absf(plane.normal.y) * half.y + absf(plane.normal.z) * half.z
		if plane.distance_to(middle) > spread:
			return
	var gap: Vector2 = Vector2(maxf(absf(eye.x - middle.x) - half.x, 0.0), maxf(absf(eye.z - middle.z) - half.z, 0.0))
	if level > 0 and gap.length() < REACH * zoom * cell / 2.0:
		for quarter: int in 4:
			_visit(corner + Vector2(quarter & 1, quarter >> 1) * side / 2.0, level - 1, eye, zoom, planes)
		return
	_found.append_array([cell, 0.0, 0.0, corner.x, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, cell, corner.y])


static func _grid() -> ArrayMesh:
	var points: PackedVector3Array = PackedVector3Array()
	var numbers: PackedVector2Array = PackedVector2Array()
	var corners: PackedInt32Array = PackedInt32Array()
	for row: int in SQUARE + 1:
		for column: int in SQUARE + 1:
			points.append(Vector3(column, 0.0, row))
			numbers.append(Vector2(column, row))
	for row: int in SQUARE:
		for column: int in SQUARE:
			var first: int = row * (SQUARE + 1) + column
			corners.append_array([first, first + 1, first + SQUARE + 1, first + 1, first + SQUARE + 2, first + SQUARE + 1])
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_TEX_UV] = numbers
	arrays[Mesh.ARRAY_INDEX] = corners
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
