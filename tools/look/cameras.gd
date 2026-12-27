extends Node3D
## The cameras over the airport, with one 737 landing on runway 20R again and again.
##
## Without arguments it is playable: the scene file adds the player's controls as a child. With arguments after -- it writes pictures and quits:
## cam=chase at=SECONDS out=FILE, several in one run; grass=0, sky=clouds_noon, sun=235, strength=0.8, scale=1.25.
## A camera also takes zoom=, turn=, drag=X,Y as one wish before the picture, and glide=SECONDS to stop mid-change.

## The world, the camera and the aircraft stand; the controls take over from here.
signal built(rig: CameraRig, aircraft: Array[Node3D], length: float, playing: bool)

const RUNWAY_START: Vector2 = Vector2(-34.701, 1483.220) # the 20R end, east and north
const RUNWAY_HEADING: float = 197.6515
const RUNWAY_LENGTH: float = 2347.570
## Metres past the runway's start where the wheels touch.
const TOUCHDOWN: float = 520.0
const APPROACH_SPEED: float = 72.0
const BRAKING: float = 2.0
const GLIDE_SLOPE: float = 3.0
## Seconds into the flight at which the wheels touch, and the rest after stopping.
const TOUCH_TIME: float = 20.0
const PAUSE: float = 6.0
## The wheels hang this far below the model's zero line, and the main wheels this far behind it.
const WHEELS_BELOW: float = 3.07
const WHEELS_BACK: float = 0.29
const APPROACH_PITCH: float = 2.8
const DEROTATE: float = 4.0
const LENGTH: float = 39.5
## Eyes of the tower camera: east, height above the ground and north. The building model has no cab to stand in,
## so they are just high enough to see over everything on its roof.
const TOWER: Vector3 = Vector3(925.0, 73.0, 750.0)
const PARKED: PackedStringArray = ["T2", "T4", "T6", "B1", "B3", "B5", "B8", "B9", "B11"]

var _options: Dictionary[String, String] = {"sky": "clouds_noon", "sun": "235", "strength": "0.8", "grass": "1"}
var _shots: Array[Dictionary] = []
var _ground: GroundPoints = GroundPoints.new()
# a Callable does not keep its object alive, so both readers are held here
var _roofs: RoofMap = RoofMap.new()
var _rig: CameraRig
var _terrain: TerrainView
var _grass: GrassView = null
var _aircraft: AircraftView
var _all: Array[Node3D] = []
var _time: float = 0.0


func _ready() -> void:
	var shot: Dictionary[String, String] = {}
	for argument: String in OS.get_cmdline_user_args():
		var key: String = argument.get_slice("=", 0)
		var value: String = argument.substr(key.length() + 1)
		if _options.has(key):
			_options[key] = value
			continue
		shot[key] = value
		if key == "out":
			_shots.append(shot.duplicate())
			for once: String in ["zoom", "turn", "drag", "glide", "out"]:
				shot.erase(once)
	_build_world()
	_rig = CameraRig.new(_ground.height_at, _roofs.height_at, _roofs.screen_at)
	_rig.near = 1.0
	add_child(_rig)
	_rig.current = true
	_rig.set_touchdown(_on_runway(TOUCHDOWN), deg_to_rad(RUNWAY_HEADING), RUNWAY_LENGTH - TOUCHDOWN)
	_rig.set_tower(Vector3(TOWER.x, _ground.height_at(TOWER.x, TOWER.z) + TOWER.y, -TOWER.z))
	_place_aircraft(0.0)
	_rig.follow(_aircraft, LENGTH)
	built.emit(_rig, _all, LENGTH, _shots.is_empty())
	if _shots.is_empty():
		# after every camera has moved and before the picture is drawn
		RenderingServer.frame_pre_draw.connect(_draw_around)
	else:
		set_process(false)
		_take_pictures()


func _process(delta: float) -> void:
	_time = fmod(_time + delta, TOUCH_TIME + APPROACH_SPEED / BRAKING + PAUSE)
	_place_aircraft(_time)


func _build_world() -> void:
	add_child(Daylight.new(_options["sky"], deg_to_rad(float(_options["sun"])), float(_options["strength"]), true))
	_terrain = TerrainView.new()
	add_child(_terrain)
	for part: Node3D in [PavementView.new(), TreeView.new(), BuildingView.new(), WallView.new(), JetBridgeView.new(), FixtureView.new(_ground.height_at), ApproachLightView.new()]:
		add_child(part)
	if _options["grass"] == "1":
		_grass = GrassView.new(_terrain.near_heights, _terrain.near_box)
		add_child(_grass)
	_aircraft = AircraftView.create("res://assets/aircraft/b738")
	add_child(_aircraft)
	_aircraft.set_flaps(30.0)
	_aircraft.lights.switch("strobe", false)
	_all.append(_aircraft)
	_park()


## The landing as it stands this many seconds after the start.
func _place_aircraft(time: float) -> void:
	var rolling: float = clampf(time - TOUCH_TIME, 0.0, APPROACH_SPEED / BRAKING)
	var along: float = TOUCHDOWN + minf(time - TOUCH_TIME, 0.0) * APPROACH_SPEED + APPROACH_SPEED * rolling - BRAKING * rolling * rolling / 2.0
	var pitch: float = deg_to_rad(APPROACH_PITCH) * (1.0 - smoothstep(0.0, DEROTATE, time - TOUCH_TIME))
	var height: float = maxf(TOUCHDOWN - along, 0.0) * tan(deg_to_rad(GLIDE_SLOPE))
	# before the touchdown the path is straight, whatever the ground does
	var spot: Vector3 = _on_runway(maxf(along, TOUCHDOWN))
	var ahead: Vector2 = Vector2(sin(deg_to_rad(RUNWAY_HEADING)), cos(deg_to_rad(RUNWAY_HEADING)))
	var short: float = minf(along - TOUCHDOWN, 0.0)
	spot += Vector3(ahead.x * short, 0.0, -ahead.y * short)
	_aircraft.position = spot + Vector3.UP * (height + WHEELS_BELOW * cos(pitch) + WHEELS_BACK * sin(pitch))
	_aircraft.rotation = Vector3(pitch, -deg_to_rad(RUNWAY_HEADING), 0.0)
	var spoilers: float = smoothstep(0.3, 1.5, time - TOUCH_TIME)
	for side: String in ["l", "r"]:
		for number: int in [1, 2, 3, 4, 5, 6]:
			_aircraft.move(StringName("spoiler_%s%d" % [side, number]), spoilers)


func _draw_around() -> void:
	_terrain.follow(_rig)
	if _grass != null:
		_grass.follow(_rig, _ground.height_at(_rig.position.x, -_rig.position.z))


func _take_pictures() -> void:
	var began: int = Time.get_ticks_msec()
	for shot: Dictionary in _shots:
		var time: float = float(shot.get("at", "10"))
		var wanted: StringName = StringName(str(shot.get("cam", "chase")))
		_place_aircraft(time)
		var changed: bool = wanted != _rig.view
		if changed:
			_rig.choose(wanted)
		var wishes: CameraWishes = CameraWishes.new()
		wishes.zoom = float(shot.get("zoom", "0"))
		wishes.turn = float(shot.get("turn", "0"))
		var drag: PackedStringArray = str(shot.get("drag", "0,0")).split(",")
		wishes.look = Vector2(float(drag[0]), float(drag[1]))
		# a long first frame ends the glide, unless the picture is wanted in the middle of one
		_rig.advance(float(shot.get("glide", "1.0")), wishes)
		if not shot.has("glide"):
			_rig.advance(1.0, CameraWishes.new())
		_draw_around()
		for frame: int in 3:
			await get_tree().process_frame
		await RenderingServer.frame_post_draw
		var file: String = str(shot["out"])
		DirAccess.make_dir_recursive_absolute(file.get_base_dir())
		get_viewport().get_texture().get_image().save_jpg(file, 0.92)
		var about: Array = [file, Time.get_ticks_msec() - began, _rig.position, _rig.fov, _aircraft.position]
		print("%s after %d ms: camera %s lens %.1f, aircraft %s" % about)
	# one more frame would cost half a minute without a graphics chip
	RenderingServer.render_loop_enabled = false
	# Godot 4.8 hangs for ever if it quits while shaders still compile in the background
	await get_tree().create_timer(8.0).timeout
	get_tree().quit()


## Aircraft at their gates, so that there is something to select.
func _park() -> void:
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table("res://assets/buildings/stands.tsv", columns, errors):
		if not PARKED.has(str(row["gate"])):
			continue
		var heading: float = deg_to_rad(float(row["heading"]))
		var middle: Vector2 = Vector2(float(row["east"]), float(row["north"])) - Vector2(sin(heading), cos(heading)) * 29.5
		var parked: AircraftView = AircraftView.create("res://assets/aircraft/b738")
		parked.position = Vector3(middle.x, _ground.height_at(middle.x, middle.y) + WHEELS_BELOW, -middle.y)
		parked.rotation.y = -heading
		for circuit: String in ["landing", "taxi", "strobe", "beacon"]:
			parked.lights.switch(circuit, false)
		add_child(parked)
		_all.append(parked)


## A point on the ground this many metres along the runway from its start.
func _on_runway(along: float) -> Vector3:
	var heading: float = deg_to_rad(RUNWAY_HEADING)
	var place: Vector2 = RUNWAY_START + Vector2(sin(heading), cos(heading)) * along
	return Vector3(place.x, _ground.height_at(place.x, place.y), -place.y)


## Reads single heights from the map. The simulation gets its own reader when the ground job is done.
class GroundPoints:
	var _bytes: PackedByteArray = FileAccess.get_file_as_bytes("res://assets/ground/height_near.r16")

	func height_at(east: float, north: float) -> float:
		var x: float = clampf((east + 3040.0) / 2.0, 0.0, 3039.0)
		var y: float = clampf((2740.0 - north) / 2.0, 0.0, 3039.0)
		var column: int = int(x)
		var row: int = int(y)
		var top: float = lerpf(_at(row, column), _at(row, column + 1), x - column)
		return lerpf(top, lerpf(_at(row + 1, column), _at(row + 1, column + 1), x - column), y - row)

	func _at(row: int, column: int) -> float:
		return _bytes.decode_u16((row * 3041 + column) * 2) * 0.01 - 100.0
