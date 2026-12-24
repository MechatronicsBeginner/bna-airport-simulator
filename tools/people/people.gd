extends SceneTree
## Turns the numbers that make.py wrote into what the game loads: assets/people/NAME.res and moves.res. Arguments after --: names, or moves.

const FROM: String = "res://tools/people/out/%s"
const TO: String = "res://assets/people/%s.res"
const FLOAT: int = 4
const BONES: int = 71
## half floats, four a texel, two texels a bone, two sets of bones
const TEXEL: int = 8
const WIDE: int = BONES * 2 * 2


func _init() -> void:
	for thing: String in OS.get_cmdline_user_args():
		if thing == "moves":
			_moves()
		else:
			_person(thing)
	quit()


func _moves() -> void:
	var numbers: PackedByteArray = FileAccess.get_file_as_bytes(ProjectSettings.globalize_path(FROM % "moves.bin"))
	var high: int = numbers.size() / (WIDE * TEXEL)
	var picture: Image = Image.create_from_data(WIDE, high, false, Image.FORMAT_RGBAH, numbers)
	_save(ImageTexture.create_from_image(picture), "moves")


func _person(person: String) -> void:
	var file: FileAccess = FileAccess.open(ProjectSettings.globalize_path(FROM % (person + ".person")), FileAccess.READ)
	var mesh: ArrayMesh = ArrayMesh.new()
	for surface: Dictionary in JSON.parse_string(file.get_line()):
		var corners: int = int(surface["corners"])
		var arrays: Array = []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = file.get_buffer(corners * 3 * FLOAT).to_vector3_array()
		arrays[Mesh.ARRAY_NORMAL] = file.get_buffer(corners * 3 * FLOAT).to_vector3_array()
		arrays[Mesh.ARRAY_TEX_UV] = file.get_buffer(corners * 2 * FLOAT).to_vector2_array()
		arrays[Mesh.ARRAY_COLOR] = file.get_buffer(corners * 4 * FLOAT).to_color_array()
		arrays[Mesh.ARRAY_CUSTOM0] = file.get_buffer(corners * 4)
		arrays[Mesh.ARRAY_CUSTOM1] = file.get_buffer(corners * 4)
		var lists: Array[PackedInt32Array] = []
		for count: float in surface["triangles"]:
			lists.append(file.get_buffer(int(count) * 3 * FLOAT).to_int32_array())
		arrays[Mesh.ARRAY_INDEX] = lists[0]
		var simpler: Dictionary = {}
		for level: int in (surface["errors"] as Array).size():
			simpler[float(surface["errors"][level])] = lists[level + 1]
		var layout: int = Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES | (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) \
				| (Mesh.ARRAY_CUSTOM_RGBA8_UNORM << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
		mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], simpler, layout)
		mesh.surface_set_name(mesh.get_surface_count() - 1, str(surface["name"]))
	_save(mesh, person)


func _save(thing: Resource, to: String) -> void:
	var problem: Error = ResourceSaver.save(thing, TO % to, ResourceSaver.FLAG_COMPRESS)
	if problem != OK:
		push_error("%s: %s" % [to, error_string(problem)])
