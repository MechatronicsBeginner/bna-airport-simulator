class_name PictureRun
extends Node
## Takes pictures of a landing without a player, then ends the program.
##
## Arguments after --: cam=chase at=SECONDS out=FILE, as often as wanted. The seconds count from the start of the landing.
## A camera also takes zoom=, turn= and drag=X,Y as one wish before the picture. replay=SECONDS shows the replay at this many
## seconds after the touchdown.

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
		if key == "out":
			await _take(shot, began)
			for once: String in ["zoom", "turn", "drag"]:
				shot.erase(once)
	# Godot 4.8 hangs for ever if it quits while shaders still compile in the background
	OS.kill(OS.get_process_id())


func _take(shot: Dictionary[String, String], began: int) -> void:
	var clock: PlayClock = _game.clock
	var wait: float = float(shot["at"]) - SimTime.to_seconds(_game.sim.now - began)
	clock.jump(maxf(wait, 0.0))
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
	for _i: int in 3:
		await get_tree().process_frame
	await RenderingServer.frame_post_draw
	var file: String = shot["out"]
	DirAccess.make_dir_recursive_absolute(file.get_base_dir())
	get_viewport().get_texture().get_image().save_jpg(file, 0.92)
	var state: AircraftState = _game.aircraft.state_of(_game.number)
	print("%s: %s at %.1f m, camera %s, lens %.1f" % [file, state.phase, state.height, _game.rig.position, _game.rig.fov])
