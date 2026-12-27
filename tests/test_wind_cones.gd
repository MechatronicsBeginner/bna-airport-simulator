extends TestCase
## The wind cones: count, ground placement, and downwind heading, without graphics.


static func _flat(_east: float, _north: float) -> float:
	return 0.0


static func _sock_node(view: WindConeView) -> MultiMeshInstance3D:
	for child: Node in view.get_children():
		if child is MultiMeshInstance3D:
			return child as MultiMeshInstance3D
	return null


static func _mast_mesh(view: WindConeView) -> ArrayMesh:
	for child: Node in view.get_children():
		if child is MeshInstance3D and not child is MultiMeshInstance3D:
			return (child as MeshInstance3D).mesh as ArrayMesh
	return null


static func _wind_cone_rows() -> Array[Dictionary]:
	var found: Array[Dictionary] = []
	for row: Dictionary in AidView.load_aids():
		if str(row["kind"]) == "windcone":
			found.append(row)
	return found


func test_there_are_nine_wind_cones_on_the_ground() -> void:
	var errors: PackedStringArray = []
	var ends: Array[AirportMap.RunwayEnd] = AirportMap.load_runway_ends(errors)
	var ground: GroundMap = GroundMap.at_airport(ends, errors)
	check(errors.is_empty(), "\n".join(errors))
	var rows: Array[Dictionary] = _wind_cone_rows()
	equal(rows.size(), 9, "windcone rows in aids.tsv")
	var view: WindConeView = WindConeView.new(ground.height_at)
	var socks: MultiMeshInstance3D = _sock_node(view)
	var masts: ArrayMesh = _mast_mesh(view)
	check(socks != null and socks.multimesh != null, "wind cone sock MultiMeshInstance3D is missing")
	check(masts != null and masts.get_surface_count() > 0, "wind cone mast mesh is missing")
	equal(socks.multimesh.instance_count, 9, "wind cone instance count")
	var vertices: PackedVector3Array = masts.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] as PackedVector3Array
	for index: int in rows.size():
		var row: Dictionary = rows[index]
		var east: float = float(row["east"])
		var north: float = float(row["north"])
		var ground_y: float = ground.height_at(east, north)
		var origin: Vector3 = view.cone_transform(index).origin
		near(origin.x, east, 0.001, "cone %d east" % index)
		near(origin.z, -north, 0.001, "cone %d south" % index)
		near(origin.y, ground_y + WindConeView.MAST, 0.001, "cone %d mouth height above ground" % index)
		var lowest: float = INF
		var highest: float = -INF
		for vertex: Vector3 in vertices:
			if Vector2(vertex.x - east, vertex.z + north).length() <= 1.0:
				lowest = minf(lowest, vertex.y)
				highest = maxf(highest, vertex.y)
		var hoop_y: float = ground_y + WindConeView.MAST
		check(lowest <= ground_y + 0.001 and lowest >= ground_y - 0.2, "cone %d pad sits on ground: %f vs %f" % [index, lowest, ground_y])
		check(highest > hoop_y, "cone %d mast reaches the sock hoop: %f vs %f" % [index, highest, hoop_y])
	view.free()


func test_tail_points_downwind_for_every_cardinal_wind() -> void:
	var view: WindConeView = WindConeView.new(_flat)
	var socks: MultiMeshInstance3D = _sock_node(view)
	check(socks != null and socks.multimesh != null, "wind cone sock MultiMeshInstance3D is missing")
	var mesh: ArrayMesh = socks.multimesh.mesh as ArrayMesh
	var vertices: PackedVector3Array = mesh.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] as PackedVector3Array
	var tail_tip: float = 0.0
	for vertex: Vector3 in vertices:
		tail_tip = maxf(tail_tip, vertex.x)
	near(tail_tip, WindConeView.LONG, 0.001, "sock tail lies along local +x")
	# compass heading where the wind comes from (radians), and expected downwind world direction (+x east, +z south)
	var cases: Array[Array] = [
		["north", 0.0, Vector3(0.0, 0.0, 1.0)],
		["east", PI * 0.5, Vector3(-1.0, 0.0, 0.0)],
		["south", PI, Vector3(0.0, 0.0, -1.0)],
		["west", PI * 1.5, Vector3(1.0, 0.0, 0.0)],
	]
	var speed: float = 7.72
	for entry: Array in cases:
		var label: String = str(entry[0])
		var heading: float = float(entry[1])
		var expected: Vector3 = entry[2] as Vector3
		view.set_wind(heading, speed)
		var material: ShaderMaterial = socks.material_override as ShaderMaterial
		near(float(material.get_shader_parameter("speed")), speed, 0.001, "shader wind speed for wind from " + label)
		for index: int in socks.multimesh.instance_count:
			var direction: Vector3 = (view.cone_transform(index).basis * Vector3(tail_tip, 0.0, 0.0)).normalized()
			var message: String = "wind from %s cone %d: got %s, expected %s" % [label, index, direction, expected]
			check(direction.distance_to(expected) < 0.001, message)
	view.free()
