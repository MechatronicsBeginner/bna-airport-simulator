extends Node3D
## One thing on a plain floor under the game's sky, for a quick look while it is being made.
## Arguments after --: out=FOLDER what=plane eyes=NAME:X,Y,Z,X,Y,Z,LENS;... (where the camera stands, what it looks at, degrees)
## what=kit shows finished models from assets/kit: models=NAME:X,Z,HEADING,RED,GREEN,BLUE,AGE;...
## quick=1 leaves out what only makes edges and shade finer, for a first look in a third of the time
## For a plane: up=METRES pitch=DEGREES bend=LEFT,RIGHT nod=LEFT,RIGHT fan=SHARE apu=0..1 flaps=LEVER gear=0..1

const FLOOR: Color = Color(0.42, 0.41, 0.39)

var _options: Dictionary[String, String] = {
	"out": "/tmp/work/studio_out", "what": "plane", "eyes": "side:-34,3,-26,0,1.2,-2,32", "sky": "clouds_noon", "sun": "235", "strength": "0.8",
	"up": "0", "pitch": "0", "bend": "0,0", "nod": "0,0", "fan": "0.2", "flaps": "0", "gear": "1", "apu": "0",
}


func _ready() -> void:
	for argument: String in OS.get_cmdline_user_args():
		var cut: int = argument.find("=")
		_options[argument.left(cut)] = argument.substr(cut + 1)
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
	add_child(_kit() if _options["what"] == "kit" else _subject())
	if _options.has("haze"):
		for haze: Node in find_children("haze_*", "", true, false):
			((haze as MeshInstance3D).material_override as ShaderMaterial).set_shader_parameter("strength", float(_options["haze"]))
	if _options.has("wall"):
		_add_wall(float(_options["wall"]))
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
		var many: MultiMesh = MultiMesh.new()
		many.transform_format = MultiMesh.TRANSFORM_3D
		many.use_custom_data = true
		many.mesh = models.mesh(entry.get_slice(":", 0))
		many.instance_count = 1
		many.set_instance_transform(0, Transform3D(Basis(Vector3.UP, -deg_to_rad(numbers[2])), Vector3(numbers[0], 0.0, numbers[1])))
		many.set_instance_custom_data(0, Color(numbers[3], numbers[4], numbers[5], numbers[6]))
		var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
		drawing.multimesh = many
		all.add_child(drawing)
	return all


func _subject() -> Node3D:
	var plane: AircraftView = AircraftView.create("res://assets/aircraft/" + (_options["type"] if _options.has("type") else "b738"))
	var errors: PackedStringArray = []
	var type: AircraftType = AircraftType.load_type("b738", errors)
	var state: AircraftState = AircraftState.new()
	var up: float = float(_options["up"])
	state.height = type.cg_height + up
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
	plane.ready.connect(func() -> void: plane.show_state(state, 1.7, 0.0))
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
