extends SceneTree
## Plays the real game for a few seconds without a window and measures how fast everything on the roads and the ramp moves.
## Still pictures cannot show it when something races or stands still, so tools/deliver/build.sh runs this before every build.
## It also tries the key that switches parts of the picture off.
##
##   godot --headless --path . --script res://tests/play_motion.gd

## Seconds of real time between two looks, and how many looks.
const STEP: float = 0.1
const LOOKS: int = 40
## The fastest anything may go in metres a second, with room for the smoothing of the curves.
const LIMITS: Dictionary[String, float] = {"Traffic": 31.0, "RampTraffic": 9.0, "Crews": 3.0, "Riders": 9.0}
## Where the eye stands, and what it looks at there: between the gates of concourse C and the bus station, and beside I-40.
## Right, up and back in the engine's axes.
const EYES: Dictionary[Vector3, Array] = {Vector3(700.0, 25.0, -560.0): ["RampTraffic", "Crews", "Riders"], Vector3(60.0, -15.0, -1900.0): ["Traffic"]}
## Some of each kind must have moved this far after all looks, in metres.
const MOVED: float = 1.5
## Of all steps from look to look this share may be too long, because a car comes into sight. When everything races, nearly every step is.
const MOST_TOO_LONG: float = 0.05


func _init() -> void:
	_play()


func _play() -> void:
	var game: Game = (load("res://ui/main.tscn") as PackedScene).instantiate() as Game
	root.add_child(game)
	while not game.is_ready_to_play():
		await process_frame
	game.set_process(false)
	var failed: int = 0
	for speed: int in [1, 4]:
		game.clock.speed = speed
		for eye: Vector3 in EYES:
			for part: String in EYES[eye]:
				failed += int(not _watch(game, game.airport.get_node(part), eye, LIMITS[part]))
	failed += int(not _puts_everything_back(game))
	print("motion: %d failed" % failed)
	# Godot 4.8 can hang when it quits
	await create_timer(0.2).timeout
	OS.kill(OS.get_process_id())


## Presses the test key once for every part of the picture and says whether each time one thing at most was off, and none in the end.
func _puts_everything_back(game: Game) -> bool:
	var world: Environment = game.rig.get_world_3d().environment
	var state: Callable = func() -> Array: return [world.ssr_enabled, world.glow_enabled, root.msaa_3d, HeatHaze.shown]
	world.ssr_enabled = true
	var before: Array = state.call()
	var off: PackedInt32Array = []
	for _part: String in PictureTest.PARTS:
		game.picture_test.next()
		var now: Array = state.call()
		off.append(range(now.size()).filter(func(at: int) -> bool: return now[at] != before[at]).size())
	var good: bool = off == PackedInt32Array([1, 1, 1, 1, 0, 0])
	print("%s  test key: parts of the picture that were off: %s" % ["ok  " if good else "FAIL", off])
	return good


## Looks at everything below `part` for a few seconds and says whether it moves as it should.
func _watch(game: Game, part: Node, eye: Vector3, limit: float) -> bool:
	var before: Dictionary[Node3D, Vector3] = {}
	var longest: float = limit * STEP * game.clock.speed
	var fastest: float = 0.0
	var moved: float = 0.0
	var steps: int = 0
	var too_long: int = 0
	for look: int in LOOKS:
		game.show_now(game.clock.advance(STEP), STEP)
		game.rig.global_position = eye
		# without a window nothing is drawn, so nobody else says that a picture is about to be
		RenderingServer.frame_pre_draw.emit()
		var now: Dictionary[Node3D, Vector3] = {}
		for thing: Node in part.find_children("*", "Node3D", true, false):
			var body: Node3D = thing as Node3D
			if body.is_visible_in_tree():
				now[body] = body.global_position
		for body: Node3D in now:
			if not before.has(body):
				continue
			var way: float = now[body].distance_to(before[body])
			if way > longest:
				# the same drawing may show another car now, and another drawing this one
				for place: Vector3 in before.values():
					way = minf(way, now[body].distance_to(place))
			steps += 1
			if way > longest:
				too_long += 1
			else:
				fastest = maxf(fastest, way / (STEP * game.clock.speed))
				moved += way
		before = now
	var fine: bool = moved > MOVED and too_long <= steps * MOST_TOO_LONG
	print("%s  %s at %dx: up to %.1f m/s, %.0f m driven or walked, %d of %d steps too long" % ["ok   " if fine else "FAIL ", part.name,
			game.clock.speed, fastest, moved, too_long, steps])
	return fine
