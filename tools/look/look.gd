extends Node3D
## A small studio for judging how things look: one aircraft, one sky, fixed cameras, pictures to files.
## Arguments after --: out=FOLDER cams=side,nose flaps=30 height=1.2 pitch=4.5 (height of the free hanging wheels, below 0 presses the legs in)
## strut=0.28 tyre=0.07 spoilers=1 reverse=1 gear=1 steer=20 fan=0.6 aileron=0 elevator=0 rudder=0
## A camera of your own: cams=name:eye x:y:z:aim x:y:z:lens, for example cams=slat:-14:7:-9:-9:4:-1:30

var _options: Dictionary[String, String] = {"out": "/tmp/work/look_out", "cams": "side", "flaps": "30", "height": "1.2", "pitch": "4.5", "sun": "235", "strength": "0.8",
	"strut": "0", "tyre": "0", "spoilers": "0", "reverse": "0", "gear": "1", "steer": "0", "fan": "0.6", "aileron": "0", "elevator": "0", "rudder": "0", "exposure": ""}


func _ready() -> void:
	for argument: String in OS.get_cmdline_user_args():
		var pair: PackedStringArray = argument.split("=")
		if pair.size() == 2:
			_options[pair[0]] = pair[1]
	add_child(Daylight.new("clouds_noon", deg_to_rad(float(_options["sun"])), float(_options["strength"])))
	var ground: MeshInstance3D = MeshInstance3D.new()
	var plane: PlaneMesh = PlaneMesh.new()
	plane.size = Vector2(3000, 3000)
	ground.mesh = plane
	var grass: StandardMaterial3D = StandardMaterial3D.new()
	grass.albedo_color = Color(0.30, 0.33, 0.20)
	grass.roughness = 0.95
	ground.material_override = grass
	add_child(ground)
	var strip: MeshInstance3D = MeshInstance3D.new()
	var road: PlaneMesh = PlaneMesh.new()
	road.size = Vector2(45.7, 2400)
	strip.mesh = road
	strip.position.y = 0.02
	var tar: StandardMaterial3D = StandardMaterial3D.new()
	tar.albedo_color = Color(0.36, 0.36, 0.36)
	tar.roughness = 0.9
	strip.material_override = tar
	add_child(strip)
	var plane_view: AircraftView = AircraftView.create("res://assets/aircraft/b738")
	add_child(plane_view)
	plane_view.show_state(_state(), 0.0, 0.0)
	var camera: Camera3D = Camera3D.new()
	camera.near = 0.3
	camera.far = 20000.0
	add_child(camera)
	camera.current = true
	var views: Dictionary[String, Array] = {
		"side": [Vector3(-75, 2.4, -8), Vector3(0, 5.0, -0.5), 34.0], "front": [Vector3(-34, 2.6, -44), Vector3(-1, 4.2, -6), 38.0], "nose": [Vector3(-9, 4.0, -27), Vector3(-0.5, 5.1, -15.5), 40.0],
		"engine": [Vector3(-13.5, 2.6, -13), Vector3(-4.5, 3.2, -2.5), 45.0], "rear": [Vector3(-32, 5.0, 38), Vector3(-2, 5.5, 3), 40.0], "flaps": [Vector3(-14, 3.6, 13), Vector3(-6.5, 4.0, 0.5), 45.0],
		"gear": [Vector3(-9.5, 1.9, 7.5), Vector3(-2.6, 2.4, 0.3), 40.0], "leg": [Vector3(-3.6, 1.0, -4.6), Vector3(-2.7, 1.45, 0.2), 40.0],
		"nose_leg": [Vector3(-3.4, 1.0, -18.6), Vector3(0.0, 1.4, -15.6), 36.0], "belly": [Vector3(-1.2, 0.35, -6.5), Vector3(0.0, 2.2, 0.8), 70.0], "top": [Vector3(-26, 26, 22), Vector3(-3, 4, 0), 45.0], "tail": [Vector3(-20, 6, 26), Vector3(0, 8.5, 15), 45.0], "wing": [Vector3(-22, 8, 9), Vector3(-9, 4.6, 0), 45.0],
	}
	DirAccess.make_dir_recursive_absolute(_options["out"])
	for name: String in _options["cams"].split(","):
		var own: PackedStringArray = name.split(":")
		if own.size() == 8:
			var at: Array[float] = []
			for number: int in range(1, 8):
				at.append(float(own[number]))
			views[own[0]] = [Vector3(at[0], at[1], at[2]), Vector3(at[3], at[4], at[5]), at[6]]
			name = own[0]
		var view: Array = views[name]
		camera.fov = float(view[2])
		camera.look_at_from_position(view[0] as Vector3, view[1] as Vector3)
		for frame: int in 4:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s.jpg" % [_options["out"], name], 0.92)
	# Godot 4.8 hangs for ever if it quits while shaders still compile in the background
	RenderingServer.render_loop_enabled = false
	await get_tree().create_timer(8.0).timeout
	get_tree().quit()


func _number(option: String) -> float:
	return float(_options[option])


func _state() -> AircraftState:
	var errors: PackedStringArray = []
	var type: AircraftType = AircraftType.load_type("b738", errors)
	var state: AircraftState = AircraftState.new()
	var pitch: float = deg_to_rad(_number("pitch"))
	state.turn_w = cos(pitch / 2.0)
	state.turn_y = sin(pitch / 2.0)
	state.height = _number("height") + type.leg_hang(false) * cos(pitch) + type.main_back() * sin(pitch)
	state.north = type.main_back()
	state.flaps = _number("flaps")
	state.gear = _number("gear")
	state.leg_strut = [_number("strut"), _number("strut"), _number("strut")]
	state.leg_load = [_number("strut"), _number("strut"), _number("strut")]
	state.leg_tyre = [_number("tyre"), _number("tyre"), _number("tyre")]
	state.spoiler_left = _number("spoilers")
	state.spoiler_right = _number("spoilers")
	state.reverser_left = _number("reverse")
	state.reverser_right = _number("reverse")
	state.steering = deg_to_rad(_number("steer"))
	state.fan_left = _number("fan")
	state.fan_right = _number("fan")
	state.aileron = _number("aileron")
	state.elevator = deg_to_rad(_number("elevator"))
	state.rudder = deg_to_rad(_number("rudder"))
	return state
