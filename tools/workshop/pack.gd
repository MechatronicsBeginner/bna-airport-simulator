extends SceneTree
## Turns the numbers that pack.py wrote into meshes the game loads: assets/kit/NAME.res. Arguments after --: the names.

const FROM: String = "res://tools/workshop/out/%s.kit"
const TO: String = "res://assets/kit/%s.res"
const FLOAT: int = 4


func _init() -> void:
	for model: String in OS.get_cmdline_user_args():
		_pack(model)
	quit()


func _pack(model: String) -> void:
	var file: FileAccess = FileAccess.open(ProjectSettings.globalize_path(FROM % model), FileAccess.READ)
	var mesh: ArrayMesh = ArrayMesh.new()
	# shadows and depth need places only, and corners that differ just in colour count once there
	var shadow: ArrayMesh = ArrayMesh.new()
	for surface: Dictionary in JSON.parse_string(file.get_line()):
		var corners: int = int(surface["corners"])
		var arrays: Array = []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = file.get_buffer(corners * 3 * FLOAT).to_vector3_array()
		arrays[Mesh.ARRAY_NORMAL] = file.get_buffer(corners * 3 * FLOAT).to_vector3_array()
		arrays[Mesh.ARRAY_TEX_UV] = file.get_buffer(corners * 2 * FLOAT).to_vector2_array()
		arrays[Mesh.ARRAY_TEX_UV2] = file.get_buffer(corners * 2 * FLOAT).to_vector2_array()
		arrays[Mesh.ARRAY_COLOR] = file.get_buffer(corners * 4 * FLOAT).to_color_array()
		if bool(surface["wheels"]):
			arrays[Mesh.ARRAY_CUSTOM0] = file.get_buffer(corners * 2 * FLOAT)
		var lists: Array[PackedInt32Array] = []
		for count: float in surface["triangles"]:
			lists.append(file.get_buffer(int(count) * 3 * FLOAT).to_int32_array())
		_add(mesh, arrays, lists, surface["errors"])
		mesh.surface_set_name(mesh.get_surface_count() - 1, str(surface["name"]))
		_add(shadow, _places_only(arrays, lists), lists, surface["errors"])
	mesh.shadow_mesh = shadow
	var problem: Error = ResourceSaver.save(mesh, TO % model, ResourceSaver.FLAG_COMPRESS)
	if problem != OK:
		push_error("%s: %s" % [model, error_string(problem)])


func _add(mesh: ArrayMesh, arrays: Array, lists: Array[PackedInt32Array], errors: Array) -> void:
	arrays[Mesh.ARRAY_INDEX] = lists[0]
	var simpler: Dictionary = {}
	for level: int in errors.size():
		# a surface that vanishes keeps one triangle without size, because Godot takes no empty lists
		simpler[float(errors[level])] = lists[level + 1] if not lists[level + 1].is_empty() else PackedInt32Array([0, 0, 0])
	var how: int = Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES
	if arrays[Mesh.ARRAY_CUSTOM0] != null:
		how |= Mesh.ARRAY_CUSTOM_RGBA_HALF << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], simpler, how)


## Joins corners at the same place and makes the lists count the joined ones.
func _places_only(arrays: Array, lists: Array[PackedInt32Array]) -> Array:
	var places: PackedVector3Array = []
	var known: Dictionary[Vector3, int] = {}
	var joined: PackedInt32Array = []
	for corner: Vector3 in (arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array):
		if not known.has(corner):
			known[corner] = places.size()
			places.append(corner)
		joined.append(known[corner])
	for list: int in lists.size():
		var counted: PackedInt32Array = lists[list].duplicate()
		for index: int in counted.size():
			counted[index] = joined[counted[index]]
		lists[list] = counted
	var out: Array = []
	out.resize(Mesh.ARRAY_MAX)
	out[Mesh.ARRAY_VERTEX] = places
	return out
