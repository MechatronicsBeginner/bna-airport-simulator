extends TestCase
## The game as the player runs it: real time, pictures between two ticks, and replays.


func _landing() -> Sim:
	var errors: PackedStringArray = []
	var sim := Sim.new(5)
	sim.add_module(FlightModule.at_airport(errors))
	check(errors.is_empty(), "\n".join(errors))
	sim.start()
	equal(sim.submit(FlightModule.LAND, {"type": "b738", "runway": "20R", "distance": 1500.0}), "", "landing")
	return sim


func _only(picture: FlightPicture) -> AircraftState:
	return picture.aircraft[0]


func _shown(replay: Replay) -> AircraftState:
	var before: Snapshot = replay.before()
	var after: Snapshot = replay.after()
	return AircraftState.between(_only(before.parts[&"flight"] as FlightPicture), _only(after.parts[&"flight"] as FlightPicture),
			clampf((replay.moment - before.time) / (after.time - before.time), 0.0, 1.0))


func test_the_tape_keeps_the_last_minutes_and_no_more() -> void:
	var tape: FlightRecorder = FlightRecorder.new()
	var first: WeakRef = null
	for tick: int in 9 * SimTime.MINUTE / PlayClock.TICK:
		var snapshot: Snapshot = Snapshot.new()
		snapshot.time = tick * PlayClock.TICK
		if first == null:
			first = weakref(snapshot)
		tape.add(snapshot)
		if snapshot.time > FlightRecorder.LONGEST and tick % 500 == 0:
			var kept: int = tape.times[-1] - tape.times[0]
			check(kept >= FlightRecorder.LONGEST - PlayClock.TICK and kept <= 2 * FlightRecorder.LONGEST, "%d ms kept" % kept)
			equal(tape.times.size(), tape.snapshots.size(), "a time for every snapshot")
	check(first.get_ref() == null, "what is off the tape is let go")
	equal(tape._old.size(), 0, "old snapshots still held after two more minutes")


func test_the_clock_follows_real_time() -> void:
	var clock := PlayClock.new(_landing())
	var chance := RandomNumberGenerator.new()
	chance.seed = 4
	var real: float = 0.0
	var last_north: float = INF
	for frame: int in 400:
		var delta: float = chance.randf_range(0.004, 0.03)
		clock.advance(delta)
		real += delta
		var shown: float = lerpf(clock.before.time, clock.after.time, clock.share()) / 1000.0
		near(shown, real, 0.0005, "game time after frame %d" % frame)
		var state: AircraftState = AircraftState.between(_only(clock.before.parts[&"flight"]), _only(clock.after.parts[&"flight"]), clock.share())
		check(state.north < last_north, "on the way south, frame %d goes back" % frame)
		last_north = state.north
	clock.speed = 4
	near(clock.advance(0.02), 0.08, 1e-9, "four times the speed")
	clock.paused = true
	near(clock.advance(0.02), 0.0, 0.0, "paused")
	clock.paused = false
	near(clock.advance(3.0), 4.0 * PlayClock.LONGEST_FRAME, 1e-9, "after a long stop the game does not rush")


func test_a_moment_between_two_ticks() -> void:
	var clock := PlayClock.new(_landing())
	clock.jump(10.0)
	var a: AircraftState = _only(clock.before.parts[&"flight"])
	var b: AircraftState = _only(clock.after.parts[&"flight"])
	for share: float in [0.0, 1.0]:
		var end: AircraftState = a if share == 0.0 else b
		var state: AircraftState = AircraftState.between(a, b, share)
		for property: Dictionary in (AircraftState as Script).get_script_property_list():
			var name: String = property["name"]
			if property["type"] == TYPE_FLOAT:
				near(state.get(name) as float, end.get(name) as float, 1e-9, name)
			elif property["type"] == TYPE_PACKED_FLOAT64_ARRAY:
				for i: int in 3:
					near((state.get(name) as PackedFloat64Array)[i], (end.get(name) as PackedFloat64Array)[i], 1e-9, name)
			elif property["type"] != TYPE_NIL:
				equal(state.get(name), b.get(name), name)


func test_a_replay_ends_where_the_landing_ended() -> void:
	var sim: Sim = _landing()
	var clock := PlayClock.new(sim)
	var tape := FlightRecorder.new()
	clock.ticked.connect(tape.add)
	clock.jump(60.0)
	near(tape.touchdown_of(2), -1.0, 0.0, "an aircraft that never landed")
	var touchdown: float = tape.touchdown_of(1)
	var last_in_air: AircraftState = _only(tape.flight(tape.index_at(touchdown) - 1))
	var first_down: AircraftState = _only(tape.flight(tape.index_at(touchdown) + 2))
	near(last_in_air.leg_load[0] + last_in_air.leg_load[1], 0.0, 0.0, "no weight on the wheels before the touchdown")
	check(first_down.leg_load[0] + first_down.leg_load[1] > 0.0, "weight on the wheels after it")
	# an aircraft that has stopped no longer counts seconds, but the touchdown stays where it was
	clock.jump(60.0)
	near(tape.touchdown_of(1), touchdown, 0.01, "the touchdown a minute later")
	var end: AircraftState = _only(clock.after.parts[&"flight"])
	var replay := Replay.new(tape)
	replay.start(touchdown)
	check(replay.active, "the replay runs")
	var begins: AircraftState = _only(replay.before().parts[&"flight"] as FlightPicture)
	near(begins.leg_load[0] + begins.leg_load[1], 0.0, 0.0, "it begins in the air")
	replay.speed = 0.5
	for _i: int in 20000:
		replay.advance(0.01)
	var state: AircraftState = _shown(replay)
	near(state.east, end.east, 0.1, "east")
	near(state.north, end.north, 0.1, "north")
	near(state.height, end.height, 0.1, "height")
	replay.seek(replay.first() + 5000.0)
	near(_shown(replay).north,
			tape.flight(tape.index_at(replay.first() + 5000.0)).aircraft[0].north, 1.5, "a jump goes where it should")


func test_the_picture_gets_simpler_only_when_the_chip_is_slow_for_long() -> void:
	var guard := SpeedGuard.new(null, null)
	equal(_steps_after(guard, 5.0, 9.0, 60.0, &"chase"), 0, "quick pictures")
	equal(_steps_after(guard, 1.0 / 60.0, 400.0, 60.0, &"chase"), 0, "one stutter")
	equal(_steps_after(guard, 20.0, 16.0, 60.0, &"chase"), 0, "every picture in time, though the chip takes it easy")
	equal(_steps_after(guard, 40.0, 9.0, 40.0, &"chase"), 0, "late pictures that are not the chip's fault")
	for _i: int in 6:
		_steps_after(guard, SpeedGuard.WATCH, 18.0, 50.0, &"chase")
		equal(_steps_after(guard, SpeedGuard.WATCH * SpeedGuard.REMEMBERED, 9.0, 60.0, &"chase"), 0, "a slow moment now and then")
	equal(_steps_after(guard, SpeedGuard.SETTLE + SpeedGuard.WATCH * (SpeedGuard.REASONS - 1), 18.0, 50.0, &"tower"), 0, "late for a while")
	equal(_steps_after(guard, SpeedGuard.WATCH + 0.1, 18.0, 50.0, &"tower"), 1, "late for long")
	equal(_steps_after(guard, SpeedGuard.SETTLE + SpeedGuard.WATCH * SpeedGuard.REASONS / 2.0 + 0.1, 30.0, 30.0, &"orbit"), 1, "far too late")
	guard.free()


func test_every_camera_has_its_own_picture() -> void:
	var guard := SpeedGuard.new(null, null)
	equal(_steps_after(guard, 40.0, 30.0, 30.0, &"orbit"), SpeedGuard.STEPS.size() - 1, "steps of a camera that stays too slow")
	equal(_steps_after(guard, 10.0, 9.0, 60.0, &"tower"), 0, "steps of a quick camera")
	equal(_steps_after(guard, 10.0, 9.0, 60.0, &"orbit"), SpeedGuard.STEPS.size() - 1, "steps of the slow camera a little later")
	_steps_after(guard, SpeedGuard.FORGIVEN, 9.0, 60.0, &"tower")
	equal(_steps_after(guard, 1.0, 9.0, 60.0, &"orbit"), SpeedGuard.STEPS.size() - 2, "steps of the slow camera much later")
	guard.free()


## Shows the guard so many `seconds` of play with `rate` pictures a second, on which the chip works for `took` milliseconds each.
func _steps_after(guard: SpeedGuard, seconds: float, took: float, rate: float, view: StringName) -> int:
	var steps: int = 0
	for _i: int in maxi(roundi(seconds * rate), 1):
		steps = guard.steps_after(1.0 / rate, took, view)
	return steps


func test_no_more_pictures_than_the_eye_needs() -> void:
	# a share of what the screen shows, so that every picture stays up equally long
	var expected: Dictionary[float, int] = {165.0: 55, 144.0: 72, 120.0: 60, 60.0: 60, 59.94: 60, 30.0: 30, -1.0: 60}
	for screen: float in expected:
		equal(SpeedGuard.pictures_a_second(screen), expected[screen], "a screen with %.0f pictures a second" % screen)
