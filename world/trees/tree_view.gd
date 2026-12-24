class_name TreeView
extends Node3D
## Every tree around the airport as a card, one MultiMesh for each 500 m tile and layer.
##
## tools/ground/build_trees.py says where they stand, tools/trees/grow.py draws them.
## The cards turn in the shader, so nothing runs here after loading.

const FOLDER: String = "res://assets/trees/"
const GROUND: String = "res://assets/ground/"
## Bytes of one record in trees.bin.
const RECORD: int = 12
## Metres that a foot sinks, so that no tree floats where the drawn ground is coarser than the measured one.
const SINK: float = 0.3
## Floats of one instance: a transform and the custom data.
const STRIDE: int = 16
enum {ALWAYS, SINGLE, GROUP}
## Under the approaches a tile holds its trees twice: one by one for a camera close by, and in groups for one further away. Between
## these distances in metres the shader swaps them.
const GROUPED_FROM: float = 2200.0
const GROUPED_BEYOND: float = 2700.0
## Half the diagonal of a tile in metres.
const TILE_REACH: float = 360.0

## From coarse to fine.
var _maps: Array[Heights] = [Heights.new("far"), Heights.new("mid"), Heights.new("near")]
var _kinds: Array = []
var _about: Dictionary = {}


func _init() -> void:
	name = "Trees"
	_about = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "tiles.json")) as Dictionary
	var atlas: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FOLDER + "atlas.json")) as Dictionary
	_kinds = atlas["kinds"] as Array
	var material: ShaderMaterial = _material()
	var card: ArrayMesh = _card()
	var records: PackedByteArray = FileAccess.get_file_as_bytes(FOLDER + "trees.bin")
	var tiles: Array = _about["tiles"] as Array
	for tile: Array in tiles:
		var drawing: MultiMeshInstance3D = _tile(records, int(tile[2]), int(tile[3]), int(tile[4]), card, material)
		if int(tile[4]) != ALWAYS:
			drawing.set_instance_shader_parameter("layer", float(int(tile[4])))
		if int(tile[4]) == SINGLE:
			drawing.visibility_range_end = GROUPED_BEYOND + TILE_REACH
		elif int(tile[4]) == GROUP:
			drawing.visibility_range_begin = GROUPED_FROM - TILE_REACH
		add_child(drawing)


func _material() -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = preload("res://world/trees/tree.gdshader")
	material.set_shader_parameter("colour_atlas", load(FOLDER + "trees_color.png"))
	material.set_shader_parameter("relief_atlas", load(FOLDER + "trees_relief.png"))
	material.set_shader_parameter("regrouped", Vector2(GROUPED_FROM, GROUPED_BEYOND))
	GroundPhoto.dress(material)
	var means: PackedVector3Array = PackedVector3Array()
	for kind: Dictionary in _kinds:
		var mean: Array = kind["mean"] as Array
		means.append(Vector3(float(mean[0]), float(mean[1]), float(mean[2])))
	material.set_shader_parameter("mean_colour", means)
	return material


func _tile(records: PackedByteArray, first: int, count: int, layer: int, card: ArrayMesh, material: ShaderMaterial) -> MultiMeshInstance3D:
	var near_box: Array = _about["near"] as Array
	var rings: Array = _about["rings"] as Array
	var closest: float = float((rings[0] as Array)[1])
	var buffer: PackedFloat32Array = PackedFloat32Array()
	buffer.resize(count * STRIDE)
	var low: Vector3 = Vector3.ONE * INF
	var high: Vector3 = Vector3.ONE * -INF
	var widest: float = 0.0
	for index: int in count:
		var at: int = (first + index) * RECORD
		var east: float = records.decode_float(at)
		var north: float = records.decode_float(at + 4)
		var tall: float = records.decode_u8(at + 8) * 0.2
		var kind: int = records.decode_u8(at + 9)
		var tint: float = records.decode_u8(at + 10) / 255.0
		var wide: float = tall * float((_kinds[kind] as Dictionary)["width"])
		var several: float = 1.0
		# outside the near square one card stands for a group, wider where the cards stand further apart
		if layer != SINGLE and (east < float(near_box[0]) or east > float(near_box[1]) or north < float(near_box[2]) or north > float(near_box[3])):
			var ring: float = maxf(absf(east), absf(north))
			for limit: Array in rings:
				if ring < float(limit[0]):
					var wider: float = pow(float(limit[1]) / closest, 0.8) * 1.15
					wide *= wider
					several = maxf(roundf(wider), 1.0)
					break
		var foot: Vector3 = Vector3(east, _height(east, north) - SINK, -north)
		var into: int = index * STRIDE
		buffer[into] = wide
		buffer[into + 3] = foot.x
		buffer[into + 5] = tall
		buffer[into + 7] = foot.y
		buffer[into + 10] = 1.0
		buffer[into + 11] = foot.z
		buffer[into + 12] = kind
		buffer[into + 13] = tint
		# from the place, so that the same tree is mirrored the same way every time
		buffer[into + 14] = fposmod(east * 7.77 + north * 3.33, 1.0)
		buffer[into + 15] = several
		low = low.min(foot)
		high = high.max(foot + Vector3.UP * tall)
		widest = maxf(widest, wide)
	var many: MultiMesh = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.use_custom_data = true
	many.mesh = card
	many.instance_count = count
	many.buffer = buffer
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = many
	drawing.material_override = material
	var reach: Vector3 = Vector3(widest, 0.0, widest)
	drawing.custom_aabb = AABB(low - reach, high - low + reach * 2.0)
	return drawing


## The ground as the terrain shader draws it: each finer map fades into the next coarser one at its edge.
func _height(east: float, north: float) -> float:
	var level: float = 0.0
	for map: Heights in _maps:
		var share: float = map.share(east, north)
		if share > 0.0:
			level = lerpf(level, map.at(east, north), share)
	return level


static func _card() -> ArrayMesh:
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = PackedVector3Array([Vector3(-0.5, 0, 0), Vector3(0.5, 0, 0), Vector3(-0.5, 1, 0), Vector3(0.5, 1, 0)])
	arrays[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(1, 1), Vector2(0, 0), Vector2(1, 0)])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 2, 1, 1, 2, 3])
	var mesh: ArrayMesh = ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


## One of the three height maps.
class Heights:
	var west: float
	var north: float
	var step: float
	var count: int
	var _bytes: PackedByteArray

	func _init(grid: String) -> void:
		var about: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(GROUND + "height_%s.json" % grid)) as Dictionary
		west = float(about["west"])
		north = float(about["north"])
		step = float(about["step"])
		count = int(about["count"])
		_bytes = FileAccess.get_file_as_bytes(GROUND + "height_%s.r16" % grid)

	## 1 well inside the map, 0 at its edge and beyond.
	func share(east: float, northing: float) -> float:
		var size: float = step * (count - 1)
		var u: float = (east - west) / size
		var v: float = (north - northing) / size
		return smoothstep(0.0, 0.02, minf(minf(u, 1.0 - u), minf(v, 1.0 - v)))

	func at(east: float, northing: float) -> float:
		var x: float = clampf((east - west) / step, 0.0, count - 1.001)
		var y: float = clampf((north - northing) / step, 0.0, count - 1.001)
		var column: int = int(x)
		var row: int = int(y)
		var first: int = (row * count + column) * 2
		var under: int = first + count * 2
		var top: float = lerpf(_bytes.decode_u16(first), _bytes.decode_u16(first + 2), x - column)
		var bottom: float = lerpf(_bytes.decode_u16(under), _bytes.decode_u16(under + 2), x - column)
		return lerpf(top, bottom, y - row) * 0.01 - 100.0
