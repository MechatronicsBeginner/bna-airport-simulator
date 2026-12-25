extends Node3D
## One thing on a plain floor under the game's sky, for a quick look while it is being made.
## Arguments after --: out=FOLDER what=plane eyes=NAME:X,Y,Z,X,Y,Z,LENS;... (where the camera stands, what it looks at, degrees)
## what=kit shows finished models from assets/kit: models=NAME:X,Z,HEADING,RED,GREEN,BLUE,AGE[,UP[,BOX]];...
## (BOX from 0 to 1: how far the box of a catering truck is raised)
## rolling=METRES,DEGREES turns their wheels that far and steers the front ones to the left
## simple=8 draws every model with the detail it has eight times farther away
## quick=1 leaves out what only makes edges and shade finer, for a first look in a third of the time
## what=people shows people from assets/people: people=NAME:X,Z,HEADING,MOVE,SECONDS;...
## what=gate gate=B7 shows the plane at that gate with its jet bridge. The nose points to -z, its tip is at z 9.7, and the bridge comes from -x.
## at=SECONDS: how much of its work the bridge has done, 0 where it waits. alone=1 leaves the bridge out
## For a plane: livery=NAME up=METRES pitch=DEGREES bend=LEFT,RIGHT nod=LEFT,RIGHT fan=SHARE apu=0..1 flaps=LEVER gear=0..1
## far=1 shows it in its simple shape for far away

const FLOOR: Color = Color(0.42, 0.41, 0.39)
## How much lower than the door's sill the cab's floor is, as in tools/ground/bridge_way.py.
const STEP: float = 0.12

var _options: Dictionary[String, String] = {
	"out": "/tmp/work/studio_out", "what": "plane", "eyes": "side:-34,3,-26,0,1.2,-2,32", "sky": "clouds_noon", "sun": "235", "strength": "0.8",
	"up": "0", "pitch": "0", "bend": "0,0", "nod": "0,0", "fan": "0.2", "flaps": "0", "gear": "1", "apu": "0", "at": "62",
}

## East, north and heading in degrees of the gate on show.
var _stand: PackedFloat64Array = [0.0, 0.0, 0.0]


func _ready() -> void:
	for argument: String in OS.get_cmdline_user_args():
		var cut: int = argument.find("=")
		_options[argument.left(cut)] = argument.substr(cut + 1)
	if _options["what"] == "gate":
		_stand = _find_stand(_options["gate"])
		# the sun stands where it does at the real gate
		_options["sun"] = str(fposmod(float(_options["sun"]) - _stand[2], 360.0))
	var daylight: Daylight = Daylight.new(_options["sky"], deg_to_rad(float(_options["sun"])), float(_options["strength"]), true)
	add_child(daylight)
	if _options.has("quick"):
		get_viewport().msaa_3d = Viewport.MSAA_DISABLED
		get_viewport().screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		daylight.environment.ssao_enabled = false
		daylight.environment.glow_enabled = false
		daylight.environment.sky.radiance_size = Sky.RADIANCE_SIZE_128
	var floor_mesh: PlaneMesh = PlaneMesh.new()
	floor_mesh.size = Vector2(3000.0, 3000.0)
	var paint: StandardMaterial3D = StandardMaterial3D.new()
	paint.albedo_color = FLOOR
	paint.roughness = 0.9
	floor_mesh.material = paint
	var floor_: MeshInstance3D = MeshInstance3D.new()
	floor_.mesh = floor_mesh
	add_child(floor_)
	match _options["what"]:
		"kit":
			add_child(_kit())
		"people":
			add_child(_people())
		"gate":
			add_child(_gate())
		_:
			add_child(_subject())
	if _options.has("haze"):
		for haze: Node in find_children("haze_*", "", true, false):
			((haze as MeshInstance3D).material_override as ShaderMaterial).set_shader_parameter("strength", float(_options["haze"]))
	if _options.has("wall"):
		_add_wall(float(_options["wall"]))
	if _options.has("simple"):
		# as if everything stood this many times farther away, to look at the versions made for the distance
		get_viewport().mesh_lod_threshold = float(_options["simple"])
	var camera: Camera3D = Camera3D.new()
	camera.near = 0.2
	camera.far = 5000.0
	add_child(camera)
	camera.current = true
	DirAccess.make_dir_recursive_absolute(_options["out"])
	for eye: String in _options["eyes"].split(";", false):
		var numbers: PackedFloat64Array = eye.get_slice(":", 1).split_floats(",")
		camera.look_at_from_position(Vector3(numbers[0], numbers[1], numbers[2]), Vector3(numbers[3], numbers[4], numbers[5]))
		camera.fov = numbers[6]
		for frame: int in (1 if _options.has("quick") else 3):
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s.jpg" % [_options["out"], eye.get_slice(":", 0)], 0.93)
		print(eye.get_slice(":", 0), " after ", Time.get_ticks_msec(), " ms")
	# Godot 4.8 hangs for ever if it quits while shaders still compile in the background
	OS.kill(OS.get_process_id())


func _kit() -> Node3D:
	var models: KitModels = KitModels.new()
	var all: Node3D = Node3D.new()
	for entry: String in _options["models"].split(";", false):
		var numbers: PackedFloat64Array = entry.get_slice(":", 1).split_floats(",")
		var up: float = numbers[7] if numbers.size() > 7 else 0.0
		var place: Transform3D = Transform3D(Basis(Vector3.UP, -deg_to_rad(numbers[2])), Vector3(numbers[0], up, numbers[1]))
		var look: Color = Color(numbers[3], numbers[4], numbers[5], numbers[6])
		if _options.has("rolling"):
			var turned: PackedFloat64Array = _options["rolling"].split_floats(",")
			var vehicle: MeshInstance3D = models.driving(entry.get_slice(":", 0), place, look)
			vehicle.set_instance_shader_parameter("rolling", Vector2(turned[0], deg_to_rad(turned[1])))
			all.add_child(vehicle)
		elif numbers.size() > 8:
			var truck: MeshInstance3D = models.lifting(entry.get_slice(":", 0), place, look)
			truck.set_instance_shader_parameter("lifted", numbers[8])
			all.add_child(truck)
		else:
			all.add_child(models.copy(entry.get_slice(":", 0), place, look))
	return all


func _people() -> Node3D:
	var models: PeopleModels = PeopleModels.new()
	var all: Node3D = Node3D.new()
	for entry: String in _options["people"].split(";", false):
		var parts: PackedStringArray = entry.get_slice(":", 1).split(",")
		var place: Transform3D = Transform3D(Basis(Vector3.UP, -deg_to_rad(float(parts[2]))), Vector3(float(parts[0]), 0.0, float(parts[1])))
		all.add_child(models.copy(entry.get_slice(":", 0), place, parts[3], float(parts[4]), PeopleModels.Look.new()))
	return all


func _find_stand(gate: String) -> PackedFloat64Array:
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0),
	]
	var errors: PackedStringArray = []
	for row: Dictionary in Tables.load_table(FlightsView.STANDS, columns, errors):
		if str(row["gate"]) == gate:
			return PackedFloat64Array([float(row["east"]), float(row["north"]), float(row["heading"])])
	push_error("no gate " + gate)
	return _stand


func _gate() -> Node3D:
	var all: Node3D = Node3D.new()
	var plane: AircraftView = _subject()
	all.add_child(plane)
	var bridges: JetBridgeView = JetBridgeView.new()
	for bridge: Node3D in bridges.get_children():
		bridge.visible = bridge.name == "Bridge" + _options["gate"] and not _options.has("alone")
	# the nose wheel stands on the floor
	var place: Transform3D = Transform3D(Basis(Vector3.UP, -deg_to_rad(_stand[2])), Vector3(_stand[0], _find_ground(_options["gate"]), -_stand[1]))
	bridges.transform = place.affine_inverse()
	all.add_child(bridges)
	var work: GateWork = GateWork.new()
	work.jobs[BridgeSteps.JOB] = Vector2(-float(_options["at"]), INF)
	var steps: BridgeSteps = BridgeSteps.new([])
	bridges.ready.connect(func() -> void:
		bridges.show_work({_options["gate"]: work}, 0.0)
		plane.show_doors({FlightsView.ENTRY: steps.share(BridgeSteps.DOOR, steps.clock(work, 0.0))}, KitModels.new()))
	return all


## The height of the ground below the nose wheel, from the floor of the cab, which lies a step below the door's sill.
func _find_ground(gate: String) -> float:
	var errors: PackedStringArray = []
	var sill: float = float(Tables.load_table("res://data/aircraft_doors/b738.tsv", [Tables.number("sill", "m", 0.0, 10.0)], errors)[0]["sill"])
	var columns: Array[Tables.Column] = [Tables.text("gate"), Tables.number("cab_floor", "m", -100.0, 100.0)]
	for row: Dictionary in Tables.load_table(JetBridgeView.TABLE, columns, errors):
		if str(row["gate"]) == gate:
			return float(row["cab_floor"]) - sill + STEP
	return 0.0


func _subject() -> AircraftView:
	var folder: String = "res://assets/aircraft/" + (_options["type"] if _options.has("type") else "b738")
	var plane: AircraftView = AircraftView.create(folder)
	var livery: String = _options["livery"] if _options.has("livery") else AircraftMaterials.OWN
	var pictures: Dictionary[String, Texture2D] = AircraftMaterials.coat(folder, livery)
	var colours: Dictionary = AircraftMaterials.liveries(folder.get_file())[livery]
	plane.wear(livery, pictures, colours, AircraftMaterials.far(folder, pictures, colours))
	var errors: PackedStringArray = []
	var type: AircraftType = AircraftType.load_type("b738", errors)
	var state: AircraftState = AircraftState.new()
	var up: float = float(_options["up"])
	state.height = type.cg_height + up
	if _options["what"] == "gate":
		state.north = -FlightsView.NOSE_WHEEL_BACK - type.wheelbase + type.main_back()
	state.face(0.0, deg_to_rad(float(_options["pitch"])) + (type.parked_pitch if up == 0.0 else 0.0))
	state.gear = float(_options["gear"])
	state.flaps = float(_options["flaps"])
	state.wing_bend_left = _options["bend"].split_floats(",")[0]
	state.wing_bend_right = _options["bend"].split_floats(",")[1]
	state.engine_nod_left = _options["nod"].split_floats(",")[0]
	state.engine_nod_right = _options["nod"].split_floats(",")[1]
	state.fan_left = float(_options["fan"])
	state.fan_right = state.fan_left
	state.apu = float(_options["apu"])
	if up == 0.0:
		for i: int in 3:
			state.leg_strut[i] = type.parked_leg(i == 2)[0]
			state.leg_tyre[i] = type.parked_leg(i == 2)[1]
	plane.ready.connect(func() -> void:
		plane.show_state(state, 1.7, 0.0)
		plane.be_far(_options.has("far")))
	return plane


## A wall of posts and boards this far to the right of the subject, to see what shimmers in front of it.
func _add_wall(far: float) -> void:
	for i: int in 80:
		var board: MeshInstance3D = MeshInstance3D.new()
		var box: BoxMesh = BoxMesh.new()
		box.size = Vector3(0.3, 9.0, 0.6)
		var paint: StandardMaterial3D = StandardMaterial3D.new()
		paint.albedo_color = Color(0.75, 0.74, 0.70) if i % 2 == 0 else Color(0.16, 0.20, 0.26)
		box.material = paint
		board.mesh = box
		board.position = Vector3(far, 4.5, -20.0 + i * 0.9)
		add_child(board)
