extends Node3D
## The airfield as the player will see it, from fixed cameras, one picture a file.
## Arguments after --: out=FOLDER cams=spotter,terminal sky=clouds_noon sun=235 strength=0.8 along=520 height=1.5 grass=0 at=EAST,NORTH,HEADING
## Without a gate, eyes are east, height above the ground and north, or with vehicle=2 right, up and ahead of that vehicle on the ramp.
## level=1 counts heights from the airport's zero instead, for places on decks and roofs.
## near=1 leaves out what stands far from the terminal. gate=B6 "eyes=NAME:X,Y,Z,X,Y,Z,LENS;..." looks at a gate from its own axes: from and to
## in metres, x to the right of the aircraft, y above the ground, z behind the wall, so that the aircraft stands between z 10 and 50.
## quick=1 leaves out what only makes edges finer. light="ssil_enabled=true ssao_intensity=3" tries other settings of sky and sun.
## wet=1 shows the airfield after rain. brightest=1 tells how bright the brightest pixel is, see Brightest.
## now=20 shows the crews at the gates as they are 20 seconds after the start, moments=22,24 takes more pictures of each view.
## tries="NAME:SETTINGS;..." takes each view again with other settings (shadow_map=8192 is one too). probe=1 puts a reflection probe over the gate (its settings: probe.NAME).

const RUNWAY_START: Vector2 = Vector2(-34.701, 1483.220) # the 20R end, east and north
const RUNWAY_HEADING: float = 197.6515

var _options: Dictionary[String, String] = {
	"out": "/tmp/work/field_out", "cams": "spotter", "sky": "clouds_noon", "sun": "235", "strength": "0.8", "along": "520", "height": "1.5", "pitch": "4.0", "flaps": "30", "grass": "1", "strobe": "0", "parked": "", "mirror": "1", "near": "0", "gate": "", "eyes": "", "now": "20",
}
var _ground: GroundPoints
var _probe: ReflectionProbe = null


func _ready() -> void:
	var began: int = Time.get_ticks_msec()
	for argument: String in OS.get_cmdline_user_args():
		var cut: int = argument.find("=")
		if cut > 0:
			_options[argument.left(cut)] = argument.substr(cut + 1)
	_ground = GroundPoints.new()
	var daylight: Daylight = Daylight.new(_options["sky"], deg_to_rad(float(_options["sun"])), float(_options["strength"]), _options["mirror"] == "1")
	add_child(daylight)
	var wet: bool = _options.get("wet", "0") == "1"
	RenderingServer.global_shader_parameter_set(&"ground_wetness", 1.0 if wet else 0.0)
	daylight.environment.ssr_enabled = wet
	if _options.has("quick"):
		get_viewport().msaa_3d = Viewport.MSAA_DISABLED
		get_viewport().screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		daylight.environment.sky.radiance_size = Sky.RADIANCE_SIZE_128
	_adjust(daylight, _options.get("light", ""))
	var terrain: TerrainView = TerrainView.new()
	add_child(terrain)
	add_child(PavementView.new())
	add_child(StandWearView.new(_ground.height_at))
	add_child(RoadView.new())
	var buildings: BuildingView = BuildingView.new()
	add_child(buildings)
	var kit: KitModels = KitModels.new()
	add_child(JetBridgeView.new(kit))
	add_child(WallView.new(kit))
	var stations: BusStationView = BusStationView.new(kit)
	add_child(stations)
	if _options["near"] == "0":
		for part: Node3D in [TreeView.new(), CityView.new(), CarParkView.new(), TrafficView.new(kit)]:
			add_child(part)
	add_child(FixtureView.new(_ground.height_at))
	add_child(ApproachLightView.new())
	add_child(SignView.new(_ground.height_at))
	add_child(PapiView.new(_ground.height_at))
	add_child(WindConeView.new(_ground.height_at))
	add_child(AidView.new(_ground.height_at))
	add_child(VehicleView.new(kit))
	add_child(HoseView.new(kit))
	var people: PeopleModels = PeopleModels.new()
	var crews: CrewView = CrewView.new(people, kit)
	add_child(crews)
	var ramp: RampTrafficView = RampTrafficView.new(kit, people)
	add_child(ramp)
	var riders: RidersView = RidersView.new(people, ramp)
	add_child(riders)
	var grass: GrassView = null
	if _options["grass"] == "1":
		grass = GrassView.new(terrain.near_heights, terrain.near_box)
		add_child(grass)
	var aircraft: AircraftView = AircraftView.create("res://assets/aircraft/b738")
	add_child(aircraft)
	var along: float = float(_options["along"])
	var spot: Vector3 = _on_runway(along, 0.0)
	# the wheels hang 3.07 m below the model's zero line
	aircraft.position = spot + Vector3.UP * (3.07 + float(_options["height"]))
	aircraft.rotation = Vector3(deg_to_rad(float(_options["pitch"])), -deg_to_rad(RUNWAY_HEADING), 0.0)
	if _options.has("at"):
		# standing on its wheels: east, north and heading in degrees
		var stand: PackedStringArray = _options["at"].split(",")
		aircraft.position = _on_ground(Vector3(float(stand[0]), 3.07, float(stand[1])))
		aircraft.rotation = Vector3(0.0, -deg_to_rad(float(stand[2])), 0.0)
	aircraft.set_flaps(float(_options["flaps"]))
	aircraft.lights.switch("strobe", _options["strobe"] == "1")
	if _options["parked"] != "none":
		var flights: FlightsView = FlightsView.new(_ground.height_at)
		add_child(flights)
		flights.park()
	if _options.has("probe") and not _options["gate"].is_empty():
		_add_probe()
	var camera: Camera3D = Camera3D.new()
	camera.near = 0.5
	camera.far = 30000.0
	add_child(camera)
	camera.current = true
	var brightest: Brightest = null
	if _options.has("brightest"):
		brightest = Brightest.new()
		camera.compositor = Compositor.new()
		camera.compositor.compositor_effects = [brightest]
	print("loaded in %d ms" % (Time.get_ticks_msec() - began))
	# from: metres along the runway ahead of the aircraft, to the right of the middle, above the ground; to: the same; lens in degrees
	var views: Dictionary[String, Array] = {
		"spotter": [Vector3(46, 74, 6.5), Vector3(8.5, 0, 5.6), 24.0],
		"flare": [Vector3(75, 52, 4.5), Vector3(4, 0, 4.4), 24.0],
		"close": [Vector3(38, 34, 2.2), Vector3(4, 0, 5.0), 34.0],
		"approach": [Vector3(-900, 0, 60.0), Vector3(200, 0, 0.0), 30.0],
		"over": [Vector3(500, 700, 260.0), Vector3(0, -200, 0.0), 40.0],
		"grass": [Vector3(20, 60, 1.6), Vector3(-20, 10, 0.5), 40.0],
	}
	# these stand still, whatever the aircraft does: east, height above the ground, north
	var places: Dictionary[String, Array] = {
		"terminal": [Vector3(330, 14, 760), Vector3(700, 6, 860), 40.0],
		"concourse": [Vector3(455, 5, 1010), Vector3(600, 5, 905), 45.0],
		"tower": [Vector3(265.5, 48.8, -889.7), Vector3(600, 0, 300), 55.0],
		"woods": [Vector3(-60, 6, 1420), Vector3(100, 8, 2600), 40.0],
		"pike": [Vector3(470, 75, -2060), Vector3(900, 0, -950), 50.0],
		"tunnel": [Vector3(1040, 11.5, -430), Vector3(1106, 5.5, -200), 20.0],
		"valley": [Vector3(560, 45, -1830), Vector3(930, -4, -1190), 42.0],
		"approach_2r": [Vector3(716, 7, -2080), Vector3(935, 2, -1340), 30.0],
		"tunnel_north": [Vector3(1190, 24, 90), Vector3(1118, 0, -190), 45.0],
		"interchange": [Vector3(820, 150, 1420), Vector3(1100, 0, 1850), 50.0],
		"loop": [Vector3(1170, 170, 560), Vector3(850, 0, 990), 50.0],
		"i40": [Vector3(560, 45, 1760), Vector3(800, 0, 1850), 50.0],
		# the airfield's signs, lights and aids
		"signs_2l": [Vector3(-838, 2.6, -696), Vector3(-806, 0.6, -688), 50.0],
		"sign_close": [Vector3(-825, 1.6, -678), Vector3(-814, 0.7, -680.5), 40.0],
		"papi": [Vector3(329, 60, 2627), Vector3(-135, 0, 1180), 16.0],
		"papi_close": [Vector3(-162, 4.4, 1277), Vector3(-184, 0.6, 1211), 30.0],
		"endlights": [Vector3(-41, 3.0, 1512), Vector3(-40, 0.0, 1475), 65.0],
		"distance_sign": [Vector3(-221, 2.0, 1024), Vector3(-230, 0.9, 1001), 35.0],
		"runway_20r": [Vector3(-34.7, 4.0, 1483.2), Vector3(-130, 2.0, 1183), 50.0],
		"localizer": [Vector3(82, 5.0, 1748), Vector3(56, 1.2, 1779), 45.0],
		"glideslope": [Vector3(-556, 6.0, -440), Vector3(-528, 6.0, -470), 50.0],
		"windcone": [Vector3(-93, 3.0, -212), Vector3(-101, 4.0, -195), 40.0],
		"control_tower": [Vector3(160, 12, -832), Vector3(265.5, 30, -889.7), 55.0],
		"satellite": [Vector3(470, 90, 330), Vector3(590, 0, 190), 50.0],
		"bridge": [Vector3(686, 6.5, 922), Vector3(656, 3.2, 907), 52.0],
		"stand": [Vector3(566, 3, 950), Vector3(603, 2.5, 943), 55.0],
		# Murfreesboro Pike's tunnel, whose road lies about 7 m under the ground above it, and the jet blast deflectors
		"portal_west": [Vector3(-732, 1.7, -1413), Vector3(-680, 3.0, -1434), 50.0],
		"portal_east": [Vector3(-345.8, 1.7, -1602.4), Vector3(-400, 3.0, -1580), 50.0],
		"portal_inside": [Vector3(-662, -5.6, -1452), Vector3(-560, -5.6, -1503), 60.0],
		"portal_over": [Vector3(-790, 38, -1330), Vector3(-650, 0, -1450), 45.0],
		"portal_over_east": [Vector3(-280, 38, -1560), Vector3(-410, 0, -1575), 45.0],
		"blast_i40": [Vector3(-1552, 2.5, 1872), Vector3(-1632, 4.0, 1945), 40.0],
		"blast_i40_back": [Vector3(-1690, 6, 2010), Vector3(-1632, 4.0, 1935), 50.0],
		"blast_h6": [Vector3(1545, 2.5, 985), Vector3(1455, 1.5, 985), 50.0],
		"blast_31": [Vector3(925, 2.5, -462), Vector3(980, 1.5, -505), 45.0],
		"ramp": [Vector3(560, 1.8, 760), Vector3(660, 2.0, 800), 60.0],
		"taxiway": [Vector3(-262, 4.5, 620), Vector3(-200, 0.0, 860), 60.0],
		"garage": [Vector3(700, 60, 1000), Vector3(980, 8, 850), 50.0],
		# car parks: the full one east of the garages, the half empty one near I-40, and from between the cars
		"parking": [Vector3(1050, 38, 1090), Vector3(1170, 0, 1205), 50.0],
		"parking_north": [Vector3(690, 34, 1590), Vector3(780, 0, 1690), 50.0],
		"parking_close": [Vector3(1100, 1.7, 1175), Vector3(1130, 1.0, 1195), 60.0],
		"aviation": [Vector3(330, 60, -960), Vector3(150, 0, -700), 55.0],
		"pond": [Vector3(165, -4, 700), Vector3(75, -33, 765), 55.0],
		"lake": [Vector3(1330, -2, -600), Vector3(1560, -30, -330), 60.0],
	}
	# from and to as east, metres above the airport's 599 ft and north: these look out beyond the near height map
	var aloft: Dictionary[String, Array] = {
		"final_20r": [Vector3(592, 117, 3445), Vector3(289, 65, 2492), 45.0],
		"final_2r": [Vector3(-440, 233, -5585), Vector3(949, -3, -1305), 45.0],
		"suburb": [Vector3(-120, 126, 3520), Vector3(180, -30, 3960), 50.0],
		# where a photographer stood in a helicopter: the fourth number is the camera's roll in degrees
		"aerial": [Vector3(1060.8, 217.5, 1182.1), Vector3(722.8, -20.9, 747.5), 37.92, -0.43],
	}
	DirAccess.make_dir_recursive_absolute(_options["out"])
	var eyes: Dictionary[String, Array] = _own_eyes(ramp)
	places.merge(eyes)
	for view_name: String in _options["cams"].split(",") if eyes.is_empty() else PackedStringArray(eyes.keys()):
		var view: Array = views.get(view_name, places.get(view_name, aloft.get(view_name)))
		var from: Vector3 = view[0] as Vector3
		var to: Vector3 = view[1] as Vector3
		camera.fov = float(view[2])
		if aloft.has(view_name):
			camera.look_at_from_position(Vector3(from.x, from.y, -from.z), Vector3(to.x, to.y, -to.z))
			if view.size() > 3:
				camera.rotate_object_local(Vector3.BACK, deg_to_rad(float(view[3])))
		elif views.has(view_name):
			camera.look_at_from_position(_on_runway(along + from.x, from.y) + Vector3.UP * from.z, _on_runway(along + to.x, to.y) + Vector3.UP * to.z)
		else:
			camera.look_at_from_position(_on_ground(from), _on_ground(to))
		terrain.follow(camera)
		daylight.follow(camera.position.y - _ground.height_at(camera.position.x, -camera.position.z))
		kit.set_now(float(_options["now"]))
		buildings.set_now(float(_options["now"]))
		crews.show_at(float(_options["now"]), camera.position)
		ramp.show_at(float(_options["now"]), camera.position)
		riders.show_at(float(_options["now"]), camera.position)
		stations.show_open(ramp.open_stops(float(_options["now"])))
		if grass != null:
			grass.follow(camera, _ground.height_at(camera.position.x, -camera.position.z))
		for frame: int in (1 if _options.has("quick") else 3):
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg("%s/%s.jpg" % [_options["out"], view_name], 0.93)
		for trial: String in _options.get("tries", "").split(";", false):
			var undo: String = _adjust(daylight, trial.get_slice(":", 1))
			for frame: int in 3:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [_options["out"], view_name, trial.get_slice(":", 0)], 0.93)
			_adjust(daylight, undo)
		for moment: String in _options.get("moments", "").split(",", false):
			kit.set_now(float(moment))
			buildings.set_now(float(moment))
			crews.show_at(float(moment), camera.position)
			ramp.show_at(float(moment), camera.position)
			riders.show_at(float(moment), camera.position)
			stations.show_open(ramp.open_stops(float(moment)))
			await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [_options["out"], view_name, moment], 0.93)
		for grade: String in _options.get("grades", "").split(";", false):
			var set: PackedStringArray = grade.split(",")
			var picture: Environment = daylight.environment
			picture.tonemap_mode = {"agx": Environment.TONE_MAPPER_AGX, "aces": Environment.TONE_MAPPER_ACES, "filmic": Environment.TONE_MAPPER_FILMIC}[set[0]]
			picture.tonemap_exposure = float(set[1])
			picture.tonemap_agx_contrast = float(set[2])
			picture.tonemap_agx_white = float(set[3])
			picture.tonemap_white = float(set[3])
			picture.adjustment_contrast = float(set[4])
			picture.adjustment_saturation = float(set[5])
			for frame: int in 2:
				await get_tree().process_frame
			await RenderingServer.frame_post_draw
			get_viewport().get_texture().get_image().save_jpg("%s/%s_%s.jpg" % [_options["out"], view_name, grade.replace(",", "_")], 0.93)
		if brightest != null:
			print("%s: %s" % [view_name, brightest.report()])
		print("%s after %d ms, %d triangles" % [view_name, Time.get_ticks_msec() - began, RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)])
	# one more frame would cost half a minute without a graphics chip
	RenderingServer.render_loop_enabled = false
	# Godot 4.8 hangs for ever if it quits while shaders still compile in the background
	await get_tree().create_timer(8.0).timeout
	get_tree().quit()


## Sets parts of the light, like "ssil_enabled=true light_energy=2.0 probe.visible=true". Gives back the settings that undo it.
func _adjust(daylight: Daylight, settings: String) -> String:
	var undo: PackedStringArray = PackedStringArray()
	for setting: String in settings.split(" ", false):
		var part: String = setting.get_slice("=", 0)
		if part == "shadow_map":
			undo.append("shadow_map=%d" % int(ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size")))
			RenderingServer.directional_shadow_atlas_set_size(int(setting.get_slice("=", 1)), true)
		for thing: Object in [_probe] if part.begins_with("probe.") else [daylight.environment, daylight.sun]:
			var property: String = part.trim_prefix("probe.")
			if thing != null and property in thing:
				undo.append("%s=%s" % [part, var_to_str(thing.get(property)).replace(" ", "")])
				thing.set(property, str_to_var(setting.get_slice("=", 1)))
				break
	return " ".join(undo)


## The pictures asked for, as fixed places: east, height above the ground and north, or in the axes of a gate or of a vehicle that drives.
func _own_eyes(ramp: RampTrafficView) -> Dictionary[String, Array]:
	var eyes: Dictionary[String, Array] = {}
	if _options["gate"].is_empty():
		var place: Transform3D = Transform3D.IDENTITY
		if _options.has("vehicle"):
			var vehicle: Node3D = ramp.movers()[int(_options["vehicle"])].drawings[0]
			ramp.show_at(float(_options["now"]), vehicle.position)
			place = vehicle.transform
		for entry: String in _options["eyes"].split(";", false):
			var numbers: PackedFloat64Array = entry.get_slice(":", 1).split_floats(",")
			var ends: Array[Vector3] = []
			for start: int in [0, 3]:
				var spot: Vector3 = place * Vector3(numbers[start], numbers[start + 1], -numbers[start + 2])
				if _options.has("vehicle") or _options.has("level"):
					spot.y -= _ground.height_at(spot.x, -spot.z)
				ends.append(Vector3(spot.x, spot.y, -spot.z))
			eyes[entry.get_slice(":", 0)] = [ends[0], ends[1], numbers[6]]
		return eyes
	var stand: Dictionary = {}
	for row: Dictionary in _stands():
		if str(row["gate"]) == _options["gate"]:
			stand = row
	var heading: float = deg_to_rad(float(stand["heading"]))
	var right: Vector2 = Vector2(cos(heading), -sin(heading))
	var back: Vector2 = -Vector2(sin(heading), cos(heading))
	var spot: Vector2 = Vector2(float(stand["east"]), float(stand["north"]))
	var level: float = _ground.height_at(spot.x + back.x * 20.0, spot.y + back.y * 20.0)
	for entry: String in _options["eyes"].split(";", false):
		var numbers: PackedFloat64Array = entry.get_slice(":", 1).split_floats(",")
		var ends: Array[Vector3] = []
		for start: int in [0, 3]:
			var place: Vector2 = spot + right * numbers[start] + back * numbers[start + 2]
			ends.append(Vector3(place.x, numbers[start + 1] + level - _ground.height_at(place.x, place.y), place.y))
		eyes[entry.get_slice(":", 0)] = [ends[0], ends[1], numbers[6]]
	return eyes


## A probe over the gate that photographs its surroundings once, for reflections and for the light from below.
func _add_probe() -> void:
	for row: Dictionary in _stands():
		if str(row["gate"]) != _options["gate"]:
			continue
		_probe = ReflectionProbe.new()
		var heading: float = deg_to_rad(float(row["heading"]))
		var middle: Vector2 = Vector2(float(row["east"]), float(row["north"])) - Vector2(sin(heading), cos(heading)) * 28.0
		_probe.size = Vector3(60.0, 24.0, 64.0)
		_probe.position = Vector3(middle.x, _ground.height_at(middle.x, middle.y) + 6.0, -middle.y)
		_probe.rotation.y = -heading
		_probe.origin_offset = Vector3(12.0, -3.0, -4.0)
		_probe.box_projection = true
		_probe.blend_distance = 6.0
		_probe.max_distance = 400.0
		_probe.update_mode = ReflectionProbe.UPDATE_ONCE
		_probe.enable_shadows = true
		_probe.visible = _options["probe"] == "1"
		add_child(_probe)


func _stands() -> Array[Dictionary]:
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	return Tables.load_table("res://assets/buildings/stands.tsv", columns, errors)


## A point on the ground: metres from the 20R end along the runway, and to the right of its middle.
func _on_runway(along: float, right: float) -> Vector3:
	var heading: float = deg_to_rad(RUNWAY_HEADING)
	var place: Vector2 = RUNWAY_START + Vector2(sin(heading), cos(heading)) * along + Vector2(cos(heading), -sin(heading)) * right
	return Vector3(place.x, _ground.height_at(place.x, place.y), -place.y)


## From east, height above the ground and north to the engine's axes.
func _on_ground(point: Vector3) -> Vector3:
	return Vector3(point.x, _ground.height_at(point.x, point.z) + point.y, -point.z)


## Reads single heights from the map. The simulation gets its own reader when the ground job is done.
class GroundPoints:
	var _bytes: PackedByteArray = FileAccess.get_file_as_bytes("res://assets/ground/height_near.r16")

	func height_at(east: float, north: float) -> float:
		var x: float = (east + 3040.0) / 2.0
		var y: float = (2740.0 - north) / 2.0
		var column: int = int(x)
		var row: int = int(y)
		var top: float = lerpf(_at(row, column), _at(row, column + 1), x - column)
		return lerpf(top, lerpf(_at(row + 1, column), _at(row + 1, column + 1), x - column), y - row)

	func _at(row: int, column: int) -> float:
		return _bytes.decode_u16((clampi(row, 0, 3040) * 3041 + clampi(column, 0, 3040)) * 2) * 0.01 - 100.0
