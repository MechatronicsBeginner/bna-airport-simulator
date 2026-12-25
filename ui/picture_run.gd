class_name PictureRun
extends Node
## Takes pictures of the game without a player, then ends the program.
##
## Arguments after --: cam=chase at=SECONDS out=FILE, as often as wanted. The seconds count from the first approach.
## who= names what the followed aircraft does: approach, rollout, taxi_in, parked, taxi_out, waiting, line_up or takeoff. The clock runs on
## until somebody does. It also takes a gate or the number of a flight. for=SECONDS waits until it has done so for that long.
## A camera also takes zoom=, turn= and drag=X,Y as one wish before the picture. replay=SECONDS shows the replay at this many
## seconds after the touchdown. beside=BACK,SIDE,UP,BACK,SIDE,UP,LENS puts the eye somewhere beside the followed aircraft and looks at another
## spot there: metres behind the nose, to its right and above the ground. detail=2 before the first picture lets a picture of half the size
## show the same detail as the whole screen, so that its triangles count as they do there.

## Seconds of game time after which nobody is looked for any more.
const LONGEST_SEARCH: float = 5400.0
## Metres from the aircraft's middle to its nose.
const NOSE: float = 19.83

var _game: Game


func _init(game: Game) -> void:
	_game = game
	name = "PictureRun"


func _ready() -> void:
	var shot: Dictionary[String, String] = {"cam": "chase", "at": "0"}
	_game.set_process(false)
	var began: int = _game.sim.now
	for argument: String in OS.get_cmdline_user_args():
		var key: String = argument.get_slice("=", 0)
		shot[key] = argument.substr(key.length() + 1)
		if key == "detail":
			get_viewport().mesh_lod_threshold /= float(shot[key])
		if key == "out":
			await _take(shot, began)
			for once: String in ["zoom", "turn", "drag", "who", "for", "replay", "beside"]:
				shot.erase(once)
	# Godot 4.8 hangs for ever if it quits while shaders still compile in the background
	OS.kill(OS.get_process_id())


func _take(shot: Dictionary[String, String], began: int) -> void:
	var clock: PlayClock = _game.clock
	var wait: float = float(shot["at"]) - SimTime.to_seconds(_game.sim.now - began)
	clock.jump(maxf(wait, 0.0))
	if shot.has("who"):
		_find(shot["who"], float(shot.get("for", "0")))
	if shot.has("replay"):
		_game.start_replay()
		_game.replay.seek(_game.replay.moment + (Replay.LEAD + float(shot["replay"])) * 1000.0)
	_game.show_now(1.0 / 60.0, 1.0)
	if _game.rig.view != StringName(shot["cam"]):
		_game.rig.choose(StringName(shot["cam"]))
	var wishes: CameraWishes = CameraWishes.new()
	wishes.zoom = float(shot.get("zoom", "0"))
	wishes.turn = float(shot.get("turn", "0"))
	var drag: PackedStringArray = str(shot.get("drag", "0,0")).split(",")
	wishes.look = Vector2(float(drag[0]), float(drag[1]))
	_game.rig.advance(1.0, wishes)
	_game.rig.advance(1.0, CameraWishes.new())
	if shot.has("beside"):
		_stand_beside(shot["beside"].split_floats(","))
	for _i: int in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var file: String = shot["out"]
	DirAccess.make_dir_recursive_absolute(file.get_base_dir())
	get_viewport().get_texture().get_image().save_jpg(file, 0.92)
	var visit: Visit = _game.ops.find(_game.number)
	print("%s: number %d %s, camera %s, lens %.1f, game time %.0f s; %s" % [file, _game.number,
		"%s %s at gate %s" % [visit.callsign, Visit.NAMES[visit.phase], visit.gate] if visit != null else "", _game.rig.position, _game.rig.fov,
		SimTime.to_seconds(_game.sim.now), _drawing()])


## How much the graphics chip had to do for the last picture.
func _drawing() -> String:
	var parts: PackedStringArray = []
	var names: Dictionary[int, String] = {
		RenderingServer.VIEWPORT_RENDER_INFO_TYPE_VISIBLE: "in sight", RenderingServer.VIEWPORT_RENDER_INFO_TYPE_SHADOW: "for shadows"}
	for type: int in names:
		var counts: PackedInt32Array = []
		for info: int in [RenderingServer.VIEWPORT_RENDER_INFO_PRIMITIVES_IN_FRAME, RenderingServer.VIEWPORT_RENDER_INFO_DRAW_CALLS_IN_FRAME]:
			counts.append(RenderingServer.viewport_get_render_info(get_viewport().get_viewport_rid(), type, info))
		parts.append("%.2f M triangles in %d orders %s" % [counts[0] / 1e6, counts[1], names[type]])
	return ", ".join(parts)


func _stand_beside(numbers: PackedFloat64Array) -> void:
	var aircraft: Transform3D = _game.aircraft.view_of(_game.number).global_transform
	var type: AircraftType = _game.flights.types[Game.TYPE]
	var spots: Array[Vector3] = []
	for first: int in [0, 3]:
		spots.append(aircraft * Vector3(numbers[first + 1], numbers[first + 2] - type.cg_height, numbers[first] - NOSE))
	_game.rig.look_at_from_position(spots[0], spots[1])
	_game.rig.fov = numbers[6]
	_game.rig.near = 0.3
	_game.aircraft.look_from(_game.rig.position, _game.rig.fov)
	_game.airport.follow(_game.rig, _game.seconds_on_screen())


## Lets the airport run until somebody does what is wanted, and follows them.
func _find(who: String, already: float) -> void:
	var searched: float = 0.0
	while searched < LONGEST_SEARCH:
		for visit: Visit in _game.ops.visits:
			var does: bool = visit.phase < Visit.NAMES.size() and Visit.Phase.keys()[visit.phase] == who.to_upper()
			if (does and SimTime.to_seconds(_game.sim.now - visit.since) >= already) or visit.gate == who and visit.phase == Visit.Phase.PARKED \
					or str(visit.number) == who:
				_game.show_now(0.0, 0.0)
				_game.follow(visit.number)
				return
		_game.clock.jump(1.0)
		searched += 1.0
	print("nobody found for who=%s" % who)
