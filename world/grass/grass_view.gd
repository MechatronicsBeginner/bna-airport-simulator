class_name GrassView
extends Node3D
## Real blades of grass around the camera. Further away the ground picture takes over.
##
## Grass is planted in square patches of 1, 2, 4 and 8 m. A larger patch has as many blades as a small one,
## so the count of blades stays about the same however far the camera sees.

const FOLDER: String = "res://assets/ground/"
const BLADES: int = 300
## Patches along one side of a field; a field is what the engine leaves out when it is behind the camera.
const FIELD: int = 8
const SIZES: Array[float] = [1.0, 2.0, 4.0, 8.0]
## Metres from the camera to where each patch size ends, for a normal lens.
const RANGES: Array[float] = [14.0, 28.0, 56.0, 100.0]
## The map of tools/ground/build_grass.py: x and z of its first corner in metres, and its squares along a side. A square is as large as the
## smallest field.
const MAP_CORNER: Vector2 = Vector2(-3072.0, -2752.0)
const MAP_SQUARES: int = 768

var _material: ShaderMaterial = ShaderMaterial.new()
var _pattern: MultiMesh = MultiMesh.new()
var _fields: Array[MultiMeshInstance3D] = []
## For every size of field, where any grass grows at all. On concrete and roads the chip would work for blades that nobody sees.
var _grows: Array[PackedByteArray] = []


## `heights` and `ground_map` are the pictures that the terrain uses too.
func _init(heights: Texture2D, height_box: Vector4) -> void:
	name = "Grass"
	_material.shader = preload("res://world/grass/grass.gdshader")
	GroundPhoto.dress(_material)
	_material.set_shader_parameter("ground_map", load(FOLDER + "ground.png"))
	_material.set_shader_parameter("road_map", load("res://assets/roads/road_map.png"))
	_material.set_shader_parameter("heights_near", heights)
	_material.set_shader_parameter("height_near_box", height_box)
	var map: Image = (load(FOLDER + "grass.png") as Texture2D).get_image()
	map.clear_mipmaps()
	map.convert(Image.FORMAT_L8)
	for _size: float in SIZES:
		_grows.append(map.get_data())
		map.shrink_x2()
	_pattern.transform_format = MultiMesh.TRANSFORM_3D
	_pattern.mesh = _patch()
	_pattern.instance_count = FIELD * FIELD
	for index: int in FIELD * FIELD:
		_pattern.set_instance_transform(index, Transform3D(Basis.IDENTITY, Vector3(index % FIELD, 0.0, index / FIELD)))


func follow(camera: Camera3D, ground: float) -> void:
	var eye: Vector3 = camera.global_position
	var half_lens: float = tan(deg_to_rad(camera.fov) / 2.0)
	var zoom: float = clampf(0.7 / half_lens, 1.0, 3.5)
	_material.set_shader_parameter("eye", eye)
	_material.set_shader_parameter("pixel", 2.0 * half_lens / camera.get_viewport().get_visible_rect().size.y)
	_material.set_shader_parameter("reach", RANGES[-1] * zoom)
	var planes: Array[Plane] = camera.get_frustum()
	var used: int = 0
	for level: int in SIZES.size():
		var side: float = SIZES[level] * FIELD
		var end: float = RANGES[level] * zoom
		var count: int = ceili(end / side) + 2
		var home: Vector2 = (Vector2(eye.x, eye.z) / side).floor()
		for row: int in range(-count, count + 1):
			for column: int in range(-count, count + 1):
				var corner: Vector2 = (home + Vector2(column, row)) * side
				if not _belongs(corner, side, level, zoom, eye) or not grows(corner, level):
					continue
				if not _in_view(Vector3(corner.x + side / 2.0, ground, corner.y + side / 2.0), Vector3(side / 2.0, 25.0, side / 2.0), planes):
					continue
				if used == _fields.size():
					_add_field()
				var field: MultiMeshInstance3D = _fields[used]
				used += 1
				field.transform = Transform3D(Basis.from_scale(Vector3(SIZES[level], 1.0, SIZES[level])), Vector3(corner.x, 0.0, corner.y))
				field.custom_aabb = AABB(Vector3(0.0, ground - 30.0, 0.0), Vector3(FIELD, 60.0, FIELD))
				field.visible = true
	for index: int in range(used, _fields.size()):
		_fields[index].visible = false


## Whether there is any grass in the field of this size whose first corner is here. Beyond the map nobody knows, so there may be some.
func grows(corner: Vector2, level: int) -> bool:
	var place: Vector2i = Vector2i(((corner - MAP_CORNER) / (SIZES[level] * FIELD)).round())
	var along: int = MAP_SQUARES >> level
	if place.x < 0 or place.y < 0 or place.x >= along or place.y >= along:
		return true
	return _grows[level][place.y * along + place.x] > 0


## A square belongs to the coarsest size whose finer sizes do not reach it. Squares of one size line up with the next size.
func _belongs(corner: Vector2, side: float, level: int, zoom: float, eye: Vector3) -> bool:
	var end: float = RANGES[level] * zoom
	if level > 0 and _gap(corner, side, eye) < RANGES[level - 1] * zoom:
		return false
	if level == SIZES.size() - 1:
		return _gap(corner, side, eye) < end
	# the finer sizes fill every square of the next size that starts inside their range
	var parent: Vector2 = (corner / (side * 2.0)).floor() * side * 2.0
	return _gap(parent, side * 2.0, eye) < end


static func _gap(corner: Vector2, side: float, eye: Vector3) -> float:
	var x: float = maxf(maxf(corner.x - eye.x, eye.x - corner.x - side), 0.0)
	var z: float = maxf(maxf(corner.y - eye.z, eye.z - corner.y - side), 0.0)
	return sqrt(x * x + z * z)


static func _in_view(middle: Vector3, half: Vector3, planes: Array[Plane]) -> bool:
	for plane: Plane in planes:
		if plane.distance_to(middle) > absf(plane.normal.x) * half.x + absf(plane.normal.y) * half.y + absf(plane.normal.z) * half.z:
			return false
	return true


func _add_field() -> void:
	var field: MultiMeshInstance3D = MultiMeshInstance3D.new()
	field.multimesh = _pattern
	field.material_override = _material
	field.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(field)
	_fields.append(field)


static func _patch() -> ArrayMesh:
	var random: RandomNumberGenerator = RandomNumberGenerator.new()
	random.seed = 1
	var points: PackedVector3Array = PackedVector3Array()
	var blade: PackedVector2Array = PackedVector2Array()
	var root: PackedVector2Array = PackedVector2Array()
	var chance: PackedColorArray = PackedColorArray()
	var corners: PackedInt32Array = PackedInt32Array()
	var steps: PackedFloat32Array = PackedFloat32Array([0.0, 0.45, 0.8])
	for index: int in BLADES:
		var first: int = points.size()
		# an even spread with jitter covers better than pure chance
		var place: Vector2 = Vector2(fmod(index * 0.754877666, 1.0), fmod(index * 0.569840296, 1.0)) + Vector2(random.randf(), random.randf()) * 0.04
		var luck: Color = Color(random.randf(), random.randf(), random.randf(), random.randf())
		for step: float in steps:
			for side: float in [0.0, 1.0]:
				points.append(Vector3(side, step, 0.0))
				blade.append(Vector2(side, step))
		points.append(Vector3(0.5, 1.0, 0.0))
		blade.append(Vector2(0.5, 1.0))
		for corner: int in 7:
			root.append(place)
			chance.append(luck)
		corners.append_array([first, first + 1, first + 2, first + 1, first + 3, first + 2, first + 2, first + 3, first + 4, first + 3, first + 5, first + 4, first + 4, first + 5, first + 6])
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	arrays[Mesh.ARRAY_TEX_UV] = blade
	arrays[Mesh.ARRAY_TEX_UV2] = root
	arrays[Mesh.ARRAY_COLOR] = chance
	arrays[Mesh.ARRAY_INDEX] = corners
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
