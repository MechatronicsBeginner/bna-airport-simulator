extends Node3D
## A stand-in BNA with as much to draw as the finished game: the real pavement, buildings and roads, 60 aircraft,
## 300 vehicles, 3,000 people and 20,000 trees. It only loads the graphics chip. The real world is made in world/.

enum View { LANDING, TERMINAL, TOWER }

const VIEW_NAMES: PackedStringArray = ["landing on 2L", "terminal", "tower"]
const HERE: String = "res://tools/laptop_check/"
const MODELS: PackedStringArray = ["b738", "a320dal", "b737swa", "e175"]
## Half the length of each model, in metres.
const HALF_LENGTH: PackedFloat32Array = [19.7, 18.8, 19.7, 15.4]
const AIRCRAFT: int = 60
const VEHICLES: int = 300
const PEOPLE: int = 3000
const TREES: int = 20000
const MAP_HALF: float = 4500.0
const CELL: float = 10.0
const APPROACH_SPEED: float = 74.0
const GLIDE: float = deg_to_rad(3.0)
const WALLS: PackedColorArray = [
	Color(0.50, 0.44, 0.37), Color(0.42, 0.27, 0.21), Color(0.60, 0.57, 0.51), Color(0.36, 0.36, 0.36),
	Color(0.55, 0.49, 0.38), Color(0.31, 0.21, 0.17), Color(0.65, 0.64, 0.61),
]

var environment := Environment.new()
var sun := DirectionalLight3D.new()
var problems: PackedStringArray = []

var _random := RandomNumberGenerator.new()
var _camera := Camera3D.new()
var _noise: ImageTexture
var _ends: Dictionary[String, AirportMap.RunwayEnd] = {}
var _buildings: Array[AirportMap.Shape] = []
var _roads: Array[AirportMap.Shape] = []
var _gates: Array[AirportMap.Gate] = []
var _lander: MeshInstance3D
var _vehicles: MultiMesh
var _vehicle_homes: PackedVector3Array = []
## True where a building or a road stands, in squares of CELL metres.
var _taken: PackedByteArray = []
var _side: int = int(2.0 * MAP_HALF / CELL)


## Collects triangles for one mesh. Corners run clockwise as seen from the front.
class Builder:
	var vertices: PackedVector3Array = []
	var normals: PackedVector3Array = []
	var uvs: PackedVector2Array = []
	var colors: PackedColorArray = []

	func corner(place: Vector3, normal: Vector3, uv: Vector2, color: Color) -> void:
		vertices.append(place)
		normals.append(normal)
		uvs.append(uv)
		colors.append(color)

	func quad(places: PackedVector3Array, normal: Vector3, uv: PackedVector2Array, color: Color) -> void:
		for i: int in [0, 1, 2, 0, 2, 3]:
			corner(places[i], normal, uv[i], color)

	## A level area at the given height. Points are east and north.
	func level(points: PackedVector2Array, height: float, color: Color) -> void:
		var order: PackedInt32Array = Geometry2D.triangulate_polygon(points)
		for i: int in range(0, order.size(), 3):
			var a: Vector2 = points[order[i]]
			var b: Vector2 = points[order[i + 1]]
			var c: Vector2 = points[order[i + 2]]
			for point: Vector2 in ([a, c, b] if (b - a).cross(c - a) > 0.0 else [a, b, c]):
				corner(Vector3(point.x, height, -point.y), Vector3.UP, point, color)

	## A strip along a line, with round corners where it bends.
	func strip(points: PackedVector2Array, width: float, height: float, color: Color) -> void:
		for i: int in range(1, points.size()):
			var a: Vector2 = points[i - 1]
			var b: Vector2 = points[i]
			var ahead: Vector2 = (b - a).normalized()
			var left: Vector2 = Vector2(-ahead.y, ahead.x) * width * 0.5
			var places: PackedVector3Array = []
			var uv: PackedVector2Array = []
			for point: Vector2 in [a + left, b + left, b - left, a - left]:
				places.append(Vector3(point.x, height, -point.y))
				uv.append(point)
			quad(places, Vector3.UP, uv, color)
			if i > 1 and absf((a - points[i - 2]).angle_to(b - a)) > 0.03:
				for k: int in 12:
					corner(Vector3(a.x, height, -a.y), Vector3.UP, a, color)
					for turn: float in [-k, -k - 1]:
						var rim: Vector2 = a + Vector2.from_angle(turn * TAU / 12.0) * width * 0.5
						corner(Vector3(rim.x, height, -rim.y), Vector3.UP, rim, color)

	func mesh() -> ArrayMesh:
		var arrays: Array = []
		arrays.resize(Mesh.ARRAY_MAX)
		arrays[Mesh.ARRAY_VERTEX] = vertices
		arrays[Mesh.ARRAY_NORMAL] = normals
		arrays[Mesh.ARRAY_TEX_UV] = uvs
		arrays[Mesh.ARRAY_COLOR] = colors
		var tool := SurfaceTool.new()
		tool.create_from_arrays(arrays)
		tool.index()
		return tool.commit()


## Builds everything. The report function hears the name of each step, so the screen can show progress.
func build(report: Callable) -> void:
	_random.seed = 1937
	# Nothing is drawn until everything stands, so building does not wait for the graphics chip.
	visible = false
	_taken.resize(_side * _side)
	var steps: Dictionary[String, Callable] = {
		"light and sky": _add_light, "map": _read_map, "ground": _add_ground, "pavement": _add_pavement,
		"runways": _add_runways, "roads and water": _add_roads, "buildings": _add_buildings, "trees": _add_trees,
		"aircraft": _add_aircraft, "vehicles and people": _add_crowds,
	}
	for step: String in steps:
		report.call(step)
		await get_tree().process_frame
		await get_tree().process_frame
		steps[step].call()
	visible = true


## Puts the camera and everything that moves where they belong after this many seconds.
func show_view(view: View, seconds: float) -> void:
	var end: AirportMap.RunwayEnd = _ends["2L"]
	var ahead := Vector3(sin(end.heading), 0.0, -cos(end.heading))
	var right := Vector3(cos(end.heading), 0.0, sin(end.heading))
	var to_go: float = 1000.0 - APPROACH_SPEED * seconds
	var plane: Vector3 = Vector3(end.east, 12.0, -end.north) - ahead * to_go + Vector3.UP * to_go * tan(GLIDE)
	_lander.basis = Basis(Vector3.UP, -end.heading) * Basis(Vector3.RIGHT, deg_to_rad(2.5))
	_lander.position = plane
	match view:
		View.LANDING:
			_camera.position = plane - ahead * 46.0 - right * 13.0 + Vector3.UP * 10.0
			_camera.look_at(plane + ahead * 60.0 - Vector3.UP * 1.0)
			_camera.fov = 50.0
		View.TERMINAL:
			var turn: float = 0.6 + seconds * 0.05
			_camera.position = Vector3(640.0 - 330.0 * cos(turn), 55.0, -430.0 + 330.0 * sin(turn))
			_camera.look_at(Vector3(720.0, 5.0, -480.0))
			_camera.fov = 55.0
		View.TOWER:
			_camera.position = Vector3(292.0, 70.0, 890.0)
			_camera.rotation = Vector3(deg_to_rad(-7.0), deg_to_rad(20.0 - 6.0 * seconds), 0.0)
			_camera.fov = 60.0
	for i: int in _vehicle_homes.size():
		var angle: float = seconds * 0.25 + i
		var place: Vector3 = _vehicle_homes[i] + Vector3(cos(angle), 0.0, sin(angle)) * 12.0
		_vehicles.set_instance_transform(i, Transform3D(Basis(Vector3.UP, -angle), place))


func _add_light() -> void:
	var source := FastNoiseLite.new()
	source.seed = 7
	source.frequency = 0.012
	source.fractal_octaves = 6
	var picture: Image = source.get_seamless_image(1024, 1024)
	picture.generate_mipmaps()
	_noise = ImageTexture.create_from_image(picture)

	var sky_material := ProceduralSkyMaterial.new()
	sky_material.sky_top_color = Color(0.22, 0.38, 0.62)
	sky_material.sky_horizon_color = Color(0.72, 0.79, 0.86)
	sky_material.sky_curve = 0.11
	sky_material.ground_horizon_color = Color(0.66, 0.70, 0.72)
	sky_material.ground_bottom_color = Color(0.3, 0.3, 0.27)
	var sky := Sky.new()
	sky.sky_material = sky_material
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = 1.3
	environment.adjustment_enabled = true
	environment.adjustment_contrast = 1.1
	environment.adjustment_saturation = 1.12
	environment.fog_enabled = true
	environment.fog_light_color = Color(0.70, 0.77, 0.85)
	environment.fog_density = 0.00007
	environment.fog_sky_affect = 0.0
	environment.ssao_radius = 1.5
	environment.volumetric_fog_density = 0.0004
	environment.volumetric_fog_length = 600.0
	var holder := WorldEnvironment.new()
	holder.environment = environment
	add_child(holder)

	# A December afternoon: the sun stands 27 degrees high in the south-west.
	var bearing: float = deg_to_rad(222.0)
	var height: float = deg_to_rad(27.0)
	var to_sun := Vector3(sin(bearing) * cos(height), sin(height), -cos(bearing) * cos(height))
	sun.light_energy = 1.9
	sun.light_color = Color(1.0, 0.93, 0.83)
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 1500.0
	add_child(sun)
	sun.look_at_from_position(to_sun, Vector3.ZERO)
	_camera.near = 0.3
	_camera.far = 40000.0
	add_child(_camera)
	_camera.make_current()


func _read_map() -> void:
	for end: AirportMap.RunwayEnd in AirportMap.load_runway_ends(problems):
		_ends[end.name] = end
	_gates = AirportMap.load_gates(problems)
	_buildings = AirportMap.load_layer("buildings", problems)
	_roads = AirportMap.load_layer("roads", problems)


func _shader(file: String) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = load(HERE + file)
	material.set_shader_parameter("noise", _noise)
	return material


func _show(mesh: Mesh, material: Material, shadows: bool = false) -> MeshInstance3D:
	var instance := MeshInstance3D.new()
	instance.mesh = mesh
	instance.material_override = material
	if not shadows:
		instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(instance)
	return instance


func _add_ground() -> void:
	var material: ShaderMaterial = _shader("ground.gdshader")
	# As many triangles as the real terrain will have, although this one is flat.
	var near := PlaneMesh.new()
	near.size = Vector2.ONE * 2.0 * MAP_HALF
	near.subdivide_width = 511
	near.subdivide_depth = 511
	_show(near, material)
	var far := PlaneMesh.new()
	far.size = Vector2.ONE * 70000.0
	far.subdivide_width = 63
	far.subdivide_depth = 63
	_show(far, material).position.y = -1.0


func _add_pavement() -> void:
	var builder := Builder.new()
	for apron: AirportMap.Shape in AirportMap.load_layer("aprons", problems):
		builder.level(apron.points, 0.04, Color.WHITE)
	for taxiway: AirportMap.Shape in AirportMap.load_layer("taxiways", problems):
		builder.strip(taxiway.points, taxiway.width, 0.05, Color.WHITE)
	_show(builder.mesh(), _shader("pavement.gdshader"))


func _add_runways() -> void:
	var height: float = 0.08
	for name: String in ["2C", "2R", "2L", "13"]:
		var a: AirportMap.RunwayEnd = _ends[name]
		var b: AirportMap.RunwayEnd = _ends[a.opposite]
		var from := Vector2(a.east, a.north)
		var to := Vector2(b.east, b.north)
		var length: float = from.distance_to(to)
		var ahead: Vector2 = (to - from) / length
		var right: Vector2 = Vector2(ahead.y, -ahead.x) * a.width * 0.5
		var places: PackedVector3Array = []
		for point: Vector2 in [from - right, to - right, to + right, from + right]:
			places.append(Vector3(point.x, height, -point.y))
		var half: float = a.width * 0.5
		var builder := Builder.new()
		var uv: PackedVector2Array = [Vector2(-half, 0), Vector2(-half, length), Vector2(half, length), Vector2(half, 0)]
		builder.quad(places, Vector3.UP, uv, Color.WHITE)
		var material: ShaderMaterial = _shader("runway.gdshader")
		material.set_shader_parameter("runway_length", length)
		material.set_shader_parameter("displaced", Vector2(a.displaced, b.displaced))
		_show(builder.mesh(), material)
		# The crossing runways would otherwise flicker where they meet.
		height += 0.01


func _add_roads() -> void:
	var builder := Builder.new()
	for road: AirportMap.Shape in _roads:
		if road.kind != "rail":
			builder.strip(road.points, road.width, 0.02 + 0.6 * road.level, Color.WHITE)
		for i: int in range(1, road.points.size()):
			var a: Vector2 = road.points[i - 1]
			var b: Vector2 = road.points[i]
			var count: int = int(a.distance_to(b) / CELL) + 1
			for k: int in count + 1:
				_take(a.lerp(b, float(k) / count), 1)
	var material: ShaderMaterial = _shader("pavement.gdshader")
	material.set_shader_parameter("tint", Color(0.32, 0.32, 0.33))
	material.set_shader_parameter("slab", 5000.0)
	_show(builder.mesh(), material)
	var lakes := Builder.new()
	for lake: AirportMap.Shape in AirportMap.load_layer("water", problems):
		lakes.level(lake.points, 0.03, Color.WHITE)
		_take_box(lake.points)
	var water := StandardMaterial3D.new()
	water.albedo_color = Color(0.03, 0.055, 0.06)
	water.roughness = 0.04
	_show(lakes.mesh(), water)


func _add_buildings() -> void:
	# Squares of 1.5 km, so the chip can skip the ones behind the camera.
	var squares: Dictionary[Vector2i, Builder] = {}
	for building: AirportMap.Shape in _buildings:
		var outline: PackedVector2Array = building.points
		var square := Vector2i((outline[0] / 1500.0).floor())
		if not squares.has(square):
			squares[square] = Builder.new()
		var builder: Builder = squares[square]
		var color: Color = WALLS[_random.randi() % WALLS.size()]
		var area: float = AirportMap.signed_area(outline)
		color.a = 0.75 if building.name.contains("Terminal") else (0.45 if area > 400.0 else 0.3)
		var along: float = 0.0
		for i: int in outline.size():
			var a: Vector2 = outline[i]
			var b: Vector2 = outline[(i + 1) % outline.size()]
			var next: float = along + a.distance_to(b)
			var places: PackedVector3Array = [
				Vector3(a.x, 0, -a.y), Vector3(a.x, building.height, -a.y),
				Vector3(b.x, building.height, -b.y), Vector3(b.x, 0, -b.y),
			]
			var uv: PackedVector2Array = [
				Vector2(along, 0), Vector2(along, building.height), Vector2(next, building.height), Vector2(next, 0),
			]
			builder.quad(places, Vector3(b.y - a.y, 0.0, b.x - a.x).normalized(), uv, color)
			along = next
		builder.level(outline, building.height, color)
		_take_box(outline)
	var material: ShaderMaterial = _shader("building.gdshader")
	for square: Vector2i in squares:
		_show(squares[square].mesh(), material, true)


func _take(point: Vector2, around: int) -> void:
	var x: int = int((point.x + MAP_HALF) / CELL)
	var y: int = int((point.y + MAP_HALF) / CELL)
	for row: int in range(maxi(y - around, 0), mini(y + around + 1, _side)):
		for column: int in range(maxi(x - around, 0), mini(x + around + 1, _side)):
			_taken[row * _side + column] = 1


func _take_box(points: PackedVector2Array) -> void:
	var box := Rect2(points[0], Vector2.ZERO)
	for point: Vector2 in points:
		box = box.expand(point)
	var y: float = box.position.y
	while y <= box.end.y + CELL:
		var x: float = box.position.x
		while x <= box.end.x + CELL:
			_take(Vector2(x, y).min(box.end), 0)
			x += CELL
		y += CELL


func _add_trees() -> void:
	var boundary: PackedVector2Array = AirportMap.load_layer("boundary", problems)[0].points
	var woods := FastNoiseLite.new()
	woods.seed = 3
	woods.frequency = 0.0016
	# Squares of 1.5 km, so the chip can skip the ones behind the camera.
	var groups: Dictionary[Vector2i, Array] = {}
	var planted: int = 0
	while planted < TREES:
		var place := Vector2(_random.randf_range(-MAP_HALF, MAP_HALF), _random.randf_range(-MAP_HALF, MAP_HALF))
		var x: int = int((place.x + MAP_HALF) / CELL)
		var y: int = int((place.y + MAP_HALF) / CELL)
		if _taken[mini(y, _side - 1) * _side + mini(x, _side - 1)] == 1 or Geometry2D.is_point_in_polygon(place, boundary):
			continue
		if woods.get_noise_2dv(place) < 0.05 and _random.randf() > 0.25:
			continue
		groups.get_or_add(Vector2i((place / 1500.0).floor()), []).append(place)
		planted += 1
	var crown := StandardMaterial3D.new()
	crown.vertex_color_use_as_albedo = true
	crown.roughness = 0.95
	crown.metallic_specular = 0.15
	for group: Array in groups.values():
		var trees := MultiMesh.new()
		trees.transform_format = MultiMesh.TRANSFORM_3D
		trees.use_colors = true
		trees.mesh = _tree()
		trees.instance_count = group.size()
		for i: int in group.size():
			var size: float = _random.randf_range(0.65, 1.35)
			var place: Vector2 = group[i]
			var turned: Basis = Basis(Vector3.UP, _random.randf() * TAU).scaled(Vector3(size, size * _random.randf_range(0.85, 1.25), size))
			trees.set_instance_transform(i, Transform3D(turned, Vector3(place.x, 0.0, -place.y)))
			var bare := Color(0.17, 0.14, 0.105)
			trees.set_instance_color(i, bare.lerp(Color(0.055, 0.085, 0.035), 1.0 if _random.randf() < 0.4 else 0.15))
		var instance := MultiMeshInstance3D.new()
		instance.multimesh = trees
		instance.material_override = crown
		add_child(instance)


## Three lumpy crowns on a trunk, about 150 triangles.
func _tree() -> ArrayMesh:
	var tool := SurfaceTool.new()
	var ball := SphereMesh.new()
	ball.radial_segments = 7
	ball.rings = 3
	var shape := RandomNumberGenerator.new()
	shape.seed = 5
	for i: int in 3:
		var size: float = shape.randf_range(4.0, 6.0)
		var place := Vector3(shape.randf_range(-1.8, 1.8), shape.randf_range(5.0, 10.0), shape.randf_range(-1.8, 1.8))
		tool.append_from(ball, 0, Transform3D(Basis.from_scale(Vector3(size, size * 1.1, size)), place))
	var trunk := CylinderMesh.new()
	trunk.radial_segments = 6
	trunk.rings = 1
	trunk.cap_top = false
	trunk.cap_bottom = false
	trunk.top_radius = 0.15
	trunk.bottom_radius = 0.3
	trunk.height = 6.0
	tool.append_from(trunk, 0, Transform3D(Basis.IDENTITY, Vector3(0, 3, 0)))
	return tool.commit()


func _add_aircraft() -> void:
	var meshes: Array[Mesh] = []
	for model: String in MODELS:
		meshes.append(load(HERE + "assets/%s.res" % model))
	var stands: Array[Transform3D] = []
	for i: int in _gates.size():
		var wall: Transform2D = _nearest_wall(Vector2(_gates[i].east, _gates[i].north))
		var outward: Vector2 = wall.x
		var place: Vector2 = wall.origin + outward * (HALF_LENGTH[i % MODELS.size()] + 7.0)
		# The nose is at -z, so a parked aircraft looks at the wall when its +z points away from it.
		stands.append(Transform3D(Basis(Vector3.UP, atan2(outward.x, -outward.y)), Vector3(place.x, 0.05, -place.y)))
	# The rest wait in line beside runway 2L.
	var end: AirportMap.RunwayEnd = _ends["2L"]
	for i: int in AIRCRAFT - stands.size() - 1:
		var along: float = 900.0 + 65.0 * i
		var place := Vector2(end.east + sin(end.heading) * along, end.north + cos(end.heading) * along)
		place += Vector2(cos(end.heading), -sin(end.heading)) * 122.0
		stands.append(Transform3D(Basis(Vector3.UP, PI - end.heading), Vector3(place.x, 0.05, -place.y)))
	for i: int in stands.size():
		_show(meshes[i % meshes.size()], null, true).transform = stands[i]
	_lander = _show(meshes[0], null, true)


## The nearest point on a large building's wall. The x axis of the result points away from the building.
func _nearest_wall(from: Vector2) -> Transform2D:
	var best := Vector2(1e9, 1e9)
	var outward := Vector2.RIGHT
	for building: AirportMap.Shape in _buildings:
		if building.points[0].distance_to(from) > 700.0 or AirportMap.signed_area(building.points) < 1500.0:
			continue
		for i: int in building.points.size():
			var a: Vector2 = building.points[i]
			var b: Vector2 = building.points[(i + 1) % building.points.size()]
			var near: Vector2 = Geometry2D.get_closest_point_to_segment(from, a, b)
			# Short walls are corners and stairs, not places to park.
			if a.distance_to(b) > 12.0 and near.distance_to(from) < best.distance_to(from):
				best = near
				outward = Vector2(b.y - a.y, a.x - b.x).normalized()
	return Transform2D(outward, outward.orthogonal(), best)


func _add_crowds() -> void:
	var body := SurfaceTool.new()
	var box := BoxMesh.new()
	for part: Array in [[Vector3(2.2, 0.9, 5.0), Vector3(0, 0.85, 0)], [Vector3(2.0, 0.9, 2.6), Vector3(0, 1.7, -0.6)]]:
		box.size = part[0]
		body.append_from(box, 0, Transform3D(Basis.IDENTITY, part[1]))
	var wheel := CylinderMesh.new()
	wheel.top_radius = 0.42
	wheel.bottom_radius = 0.42
	wheel.height = 0.3
	wheel.radial_segments = 24
	for x: float in [-1.0, 1.0]:
		for z: float in [-1.6, 1.6]:
			body.append_from(wheel, 0, Transform3D(Basis(Vector3.BACK, PI / 2.0), Vector3(x, 0.42, z)))
	var paint := StandardMaterial3D.new()
	paint.vertex_color_use_as_albedo = true
	paint.roughness = 0.4
	_vehicles = MultiMesh.new()
	_vehicles.transform_format = MultiMesh.TRANSFORM_3D
	_vehicles.use_colors = true
	_vehicles.mesh = body.commit()
	_vehicles.instance_count = VEHICLES
	for i: int in VEHICLES:
		var gate: AirportMap.Gate = _gates[i % _gates.size()]
		_vehicle_homes.append(Vector3(gate.east + _random.randf_range(-60, 60), 0.05, -gate.north + _random.randf_range(-60, 60)))
		_vehicles.set_instance_color(i, [Color(0.8, 0.8, 0.8), Color(0.75, 0.55, 0.1), Color(0.12, 0.2, 0.35)][i % 3])
	var fleet := MultiMeshInstance3D.new()
	fleet.multimesh = _vehicles
	fleet.material_override = paint
	add_child(fleet)

	var person := CapsuleMesh.new()
	person.radius = 0.24
	person.height = 1.75
	person.radial_segments = 14
	person.rings = 5
	var people := MultiMesh.new()
	people.transform_format = MultiMesh.TRANSFORM_3D
	people.use_colors = true
	people.mesh = person
	people.instance_count = PEOPLE
	var walls: Array[Transform2D] = []
	for gate: AirportMap.Gate in _gates:
		walls.append(_nearest_wall(Vector2(gate.east, gate.north)))
	for i: int in PEOPLE:
		var wall: Transform2D = walls[_random.randi() % walls.size()]
		var spot: Vector2 = wall * Vector2(_random.randf_range(1.5, 14.0), _random.randfn(0.0, 22.0))
		var place := Vector3(spot.x, 0.93, -spot.y)
		people.set_instance_transform(i, Transform3D(Basis.IDENTITY, place))
		people.set_instance_color(i, Color.from_hsv(_random.randf(), 0.4, _random.randf_range(0.1, 0.6)))
	var crowd := MultiMeshInstance3D.new()
	crowd.multimesh = people
	crowd.material_override = paint
	add_child(crowd)
