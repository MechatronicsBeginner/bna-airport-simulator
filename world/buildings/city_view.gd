class_name CityView
extends Node3D
## The ring of buildings under the approaches, from the airport's own out to 6 km, as tools/ground/build_city.py packs them.
##
## One mesh for each 1,000 m tile and size group. Small houses drop out of sight where they shrink to about two pixels,
## and only the tiles around the camera cast shadows.

const FOLDER: String = "res://assets/city/"
## Metres from the camera to the middle of a tile at which its houses and its large buildings are no longer drawn.
const HOUSE_REACH: float = 5500.0
const LARGE_REACH: float = 9000.0
## Tiles whose middle is nearer than this along the ground cast shadows.
const SHADOW_REACH: float = 1500.0
## Bytes of one vertex: position, normal, UV, UV2 and custom, one array after the other.
const VERTEX: int = 44

var _meshes: Array[MeshInstance3D] = []
var _data: PackedByteArray
var _tiles: Array = []
var _arrays: Array[Array] = []


func _init() -> void:
	name = "City"
	var about: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "city.json")) as Dictionary
	_tiles = about["tiles"] as Array
	_data = FileAccess.get_file_as_bytes(FOLDER + "city.bin")
	_arrays.resize(_tiles.size())
	# unpacking is most of the loading, so every core takes a share
	var group: int = WorkerThreadPool.add_group_task(_unpack, _tiles.size())
	WorkerThreadPool.wait_for_group_task_completion(group)
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = preload("res://world/buildings/city.gdshader")
	for index: int in _tiles.size():
		_add(index, material)
	_data = PackedByteArray()
	_arrays.clear()


func _process(_delta: float) -> void:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera == null:
		return
	var from: Vector2 = Vector2(camera.global_position.x, camera.global_position.z)
	for drawing: MeshInstance3D in _meshes:
		var near: bool = from.distance_to(Vector2(drawing.position.x, drawing.position.z)) < SHADOW_REACH
		drawing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED if near else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _unpack(index: int) -> void:
	var tile: Array = _tiles[index] as Array
	var count: int = int(tile[3])
	var indices: int = int(tile[4])
	var packed: PackedByteArray = _data.slice(int(tile[5]), int(tile[5]) + int(tile[6]))
	var raw: PackedByteArray = packed.decompress(count * VERTEX + indices * 4, FileAccess.COMPRESSION_ZSTD)
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = raw.slice(0, count * 12).to_vector3_array()
	arrays[Mesh.ARRAY_NORMAL] = raw.slice(count * 12, count * 24).to_vector3_array()
	arrays[Mesh.ARRAY_TEX_UV] = raw.slice(count * 24, count * 32).to_vector2_array()
	arrays[Mesh.ARRAY_TEX_UV2] = raw.slice(count * 32, count * 40).to_vector2_array()
	arrays[Mesh.ARRAY_CUSTOM0] = raw.slice(count * 40, count * VERTEX)
	arrays[Mesh.ARRAY_INDEX] = raw.slice(count * VERTEX).to_int32_array()
	_arrays[index] = arrays


func _add(index: int, material: ShaderMaterial) -> void:
	var tile: Array = _tiles[index] as Array
	var mesh: ArrayMesh = ArrayMesh.new()
	var format: int = Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, _arrays[index], [], {}, format)
	var drawing: MeshInstance3D = MeshInstance3D.new()
	drawing.mesh = mesh
	drawing.material_override = material
	# the distance for the range counts to the middle of the tile
	drawing.position = Vector3(float(tile[0]), 0.0, float(tile[1]))
	drawing.visibility_range_end = LARGE_REACH if int(tile[2]) == 1 else HOUSE_REACH
	drawing.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(drawing)
	_meshes.append(drawing)
