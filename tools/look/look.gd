extends Node3D
## A small studio for judging how things look: one aircraft, one sky, fixed cameras, pictures to files.
## Arguments after --: out=FOLDER cams=side,nose flaps=30 height=1.2 pitch=4.5

const SKY_SUN_COLUMN: float = 214.23
const SKY_SUN_HEIGHT: float = 47.86
const SKY_SUN: Color = Color(4.467, 4.507, 4.11)

var _options: Dictionary[String, String] = {"out": "/tmp/work/look_out", "cams": "side", "flaps": "30", "height": "1.2", "pitch": "4.5", "sun": "235", "strength": "0.8"}


func _ready() -> void:
	for argument: String in OS.get_cmdline_user_args():
		var pair: PackedStringArray = argument.split("=")
		if pair.size() == 2:
			_options[pair[0]] = pair[1]
	var strength: float = float(_options["strength"])
	var sun_heading: float = float(_options["sun"])
	var environment: Environment = Environment.new()
	var sky_material: ShaderMaterial = ShaderMaterial.new()
	sky_material.shader = preload("res://view/sky/photo_sky.gdshader")
	sky_material.set_shader_parameter("photo", load("res://assets/sky/clouds_noon.hdr"))
	sky_material.set_shader_parameter("turn", (SKY_SUN_COLUMN - sun_heading) / 360.0 - 0.5)
	sky_material.set_shader_parameter("strength", strength)
	var sky: Sky = Sky.new()
	sky.sky_material = sky_material
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = 1.15
	environment.ssao_enabled = true
	environment.ssao_radius = 1.6
	environment.ssao_intensity = 2.2
	environment.glow_enabled = true
	environment.glow_intensity = 0.35
	environment.adjustment_enabled = true
	environment.adjustment_contrast = 1.08
	environment.adjustment_saturation = 1.12
	var world: WorldEnvironment = WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	var sun: DirectionalLight3D = DirectionalLight3D.new()
	var peak: float = maxf(SKY_SUN.r, maxf(SKY_SUN.g, SKY_SUN.b))
	sun.light_color = Color(SKY_SUN.r / peak, SKY_SUN.g / peak, SKY_SUN.b / peak).linear_to_srgb()
	sun.light_energy = peak / PI * strength
	sun.light_angular_distance = 0.53
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 160.0
	sun.directional_shadow_blend_splits = true
	var h: float = deg_to_rad(sun_heading)
	var e: float = deg_to_rad(SKY_SUN_HEIGHT)
	add_child(sun)
	sun.look_at_from_position(Vector3(sin(h) * cos(e), sin(e), -cos(h) * cos(e)) * 100.0, Vector3.ZERO)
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
	# the wheels hang 3.07 m below the model's zero line
	plane_view.position = Vector3(0, 3.07 + float(_options["height"]), 0)
	plane_view.rotation.x = deg_to_rad(float(_options["pitch"]))
	plane_view.set_flaps(float(_options["flaps"]))
	var camera: Camera3D = Camera3D.new()
	camera.near = 0.3
	camera.far = 20000.0
	add_child(camera)
	camera.current = true
	var views: Dictionary[String, Array] = {
		"side": [Vector3(-75, 2.4, -8), Vector3(0, 5.0, -0.5), 34.0], "front": [Vector3(-34, 2.6, -44), Vector3(-1, 4.2, -6), 38.0], "nose": [Vector3(-9, 4.0, -27), Vector3(-0.5, 5.1, -15.5), 40.0],
		"engine": [Vector3(-13.5, 2.6, -13), Vector3(-4.5, 3.2, -2.5), 45.0], "rear": [Vector3(-32, 5.0, 38), Vector3(-2, 5.5, 3), 40.0], "flaps": [Vector3(-14, 3.6, 13), Vector3(-6.5, 4.0, 0.5), 45.0],
		"gear": [Vector3(-9.5, 1.9, 7.5), Vector3(-2.6, 2.4, 0.3), 40.0], "top": [Vector3(-26, 26, 22), Vector3(-3, 4, 0), 45.0], "tail": [Vector3(-20, 6, 26), Vector3(0, 8.5, 15), 45.0], "wing": [Vector3(-22, 8, 9), Vector3(-9, 4.6, 0), 45.0],
	}
	DirAccess.make_dir_recursive_absolute(_options["out"])
	for name: String in _options["cams"].split(","):
		var view: Array = views[name]
		camera.fov = float(view[2])
		camera.look_at_from_position(view[0] as Vector3, view[1] as Vector3)
		for frame: int in 4:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s.jpg" % [_options["out"], name], 0.92)
	get_tree().quit()
