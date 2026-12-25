extends SceneTree
## Makes the simple shape in which an aircraft on the ground is drawn far away: all its parts as they are while it stands, joined into a few
## surfaces, so that two dozen of them take a few drawing orders instead of thousands. Run it after every change of the model.
## usage: godot --headless --path . --script res://tools/hangar/far.gd -- b738

## The version of every part to begin with: the coarsest one that is not further off than this, metres.
const OFF: float = 0.03
## What the engine's own importer takes: edges sharper than this stay sharp, in degrees.
const SHARP: float = 60.0
## Parts that nobody can make out from there. In place of the fan blades it takes the disc that they blur into.
const LEFT_OUT: PackedStringArray = ["fan_", "link_"]


func _init() -> void:
	var type_id: String = OS.get_cmdline_user_args()[0]
	var folder: String = "res://assets/aircraft/" + type_id
	var errors: PackedStringArray = []
	var type: AircraftType = AircraftType.load_type(type_id, errors)
	var view: AircraftView = AircraftView.create(folder)
	var state: AircraftState = AircraftState.new()
	state.type_id = type_id
	state.face(0.0, type.parked_pitch)
	state.gear = 1.0
	state.wing_bend_left = type.wing_bend(0.0)
	state.wing_bend_right = state.wing_bend_left
	for i: int in 3:
		var pressed: PackedFloat64Array = type.parked_leg(i == 2)
		state.leg_strut[i] = pressed[0]
		state.leg_tyre[i] = pressed[1]
	view.show_state(state, 0.0)
	var tools: Dictionary[String, SurfaceTool] = {}
	for each: String in AircraftMaterials.FAR:
		tools[each] = SurfaceTool.new()
		tools[each].begin(Mesh.PRIMITIVE_TRIANGLES)
	var triangles: int = 0
	for node: Node in view.find_children("*", "MeshInstance3D", true, false):
		var part: MeshInstance3D = node as MeshInstance3D
		if view.part(StringName(part.name)) != part or Array(LEFT_OUT).any(func(start: String) -> bool: return part.name.begins_with(start)):
			continue
		var place: Transform3D = part.transform
		var above: Node3D = part.get_parent() as Node3D
		while above != view:
			place = above.transform * place
			above = above.get_parent() as Node3D
		for surface: int in part.mesh.get_surface_count():
			triangles += _add(tools, part.mesh as ArrayMesh, surface, place)
	var joined: ImporterMesh = ImporterMesh.new()
	for each: String in AircraftMaterials.FAR:
		tools[each].index()
		if each in AircraftMaterials.PAINTED:
			tools[each].generate_tangents()
		joined.add_surface(Mesh.PRIMITIVE_TRIANGLES, tools[each].commit_to_arrays(), [], {}, null, each)
	joined.generate_lods(SHARP, SHARP, [])
	var mesh: ArrayMesh = joined.get_mesh()
	for index: int in mesh.get_surface_count():
		mesh.surface_set_name(index, joined.get_surface_name(index))
	var file: String = "%s/%s_far.res" % [folder, type_id]
	var failed: Error = ResourceSaver.save(mesh, file, ResourceSaver.FLAG_COMPRESS)
	var versions: PackedStringArray = []
	for index: int in joined.get_surface_count():
		var finest: PackedInt32Array = joined.get_surface_arrays(index)[Mesh.ARRAY_INDEX]
		var last: int = joined.get_surface_lod_count(index) - 1
		var coarsest: PackedInt32Array = joined.get_surface_lod_indices(index, last) if last >= 0 else finest
		versions.append("%s %d down to %d" % [joined.get_surface_name(index), finest.size() / 3, coarsest.size() / 3])
	print("%s: %s, %d triangles: %s" % [file, error_string(failed), triangles, ", ".join(versions)])
	view.free()
	quit()


## Adds one surface of a part to the joined surface that it belongs to, in the coarsest version that is good enough.
func _add(tools: Dictionary[String, SurfaceTool], mesh: ArrayMesh, surface: int, place: Transform3D) -> int:
	var material: String = mesh.surface_get_material(surface).resource_name
	var arrays: Array = mesh.surface_get_arrays(surface)
	var corners: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
	for lod: Dictionary in RenderingServer.mesh_get_surface(mesh.get_rid(), surface).get("lods", []):
		if float(lod["edge_length"]) <= OFF:
			var bytes: PackedByteArray = lod["index_data"]
			var short: bool = points.size() <= 65536
			corners.resize(bytes.size() / (2 if short else 4))
			for index: int in corners.size():
				corners[index] = bytes.decode_u16(index * 2) if short else bytes.decode_u32(index * 4)
	var into: String = material if material in AircraftMaterials.FAR else "rest"
	var colour: Color = AircraftMaterials.plain_colour(material)
	var normals: PackedVector3Array = arrays[Mesh.ARRAY_NORMAL]
	var spots: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV] if arrays[Mesh.ARRAY_TEX_UV] != null else PackedVector2Array()
	var turned: Basis = place.basis.inverse().transposed()
	for index: int in corners.size():
		# a mirrored part shows its triangles from behind
		var corner: int = corners[index if place.basis.determinant() > 0.0 else index - index % 3 + 2 - index % 3]
		tools[into].set_normal((turned * normals[corner]).normalized())
		if into == "rest":
			tools[into].set_color(colour)
		elif into in AircraftMaterials.PAINTED:
			tools[into].set_uv(spots[corner])
		tools[into].add_vertex(place * points[corner])
	return corners.size() / 3
