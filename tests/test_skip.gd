extends TestCase
## Skipping time: it ends where the player wants to be, with everybody on a real way again, and it does not matter in how many pieces the work is done.
## How well skipped days agree with watched ones is measured by tests/skip_days.gd.

## The pass mark is 10 seconds on Peter's laptop. Computers that run the tests for GitHub are slower.
const SEASON_SECONDS: float = 20.0
const LOOK: int = 63 * Aircraft.TICK_MS

var _errors: PackedStringArray = []


func test_the_next_landing() -> void:
	var sim: Sim = _airport(51, 10)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var flights: FlightModule = sim.module(&"flight") as FlightModule
	equal("\n".join(_errors), "", "the tables")
	for turn: int in 3:
		var landed: int = LogBook.total(ops.book.landings)
		var began: int = sim.now
		var skip: SkipAhead = SkipAhead.new(sim, ops, SkipAhead.Goal.LANDING)
		skip.finish()
		check(skip.found, "nobody lands")
		equal(ops.pace, OpsModule.WATCHED, "the pace after a skip")
		var next: float = INF
		for one: Aircraft in flights.aircraft:
			next = minf(next, flights.seconds_to_threshold(one.number, sim.now))
		within(next, 20.0, 75.0, "seconds until somebody lands, with the real physics")
		_watch(sim, 100)
		check(LogBook.total(ops.book.landings) > landed, "nobody has landed")
		check(sim.now - began < SimTime.HOUR, "it skipped more than an hour in the middle of the day")


func test_the_next_morning() -> void:
	var sim: Sim = _airport(52, 14)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	SkipAhead.new(sim, ops, SkipAhead.Goal.MORNING).finish()
	equal(SimTime.text(sim.now), "Day 2, 05:00:00", "the clock")
	within(ops.visits.size(), 14.0, 28.0, "aircraft that stayed the night")
	var left: int = ops.departed
	sim.submit(OpsModule.PACE, {"pace": OpsModule.BY_TABLES})
	sim.run_until(sim.now + 80 * SimTime.MINUTE)
	check(ops.departed >= left + 6, "only %d left in the first hour and a half" % (ops.departed - left))


## The state right after a long skip, in the busiest time of the day.
func test_everybody_has_a_real_way_after_a_long_skip() -> void:
	var sim: Sim = _airport(53, 6)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	SkipAhead.new(sim, ops, SkipAhead.Goal.TIME, 2 * SimTime.DAY + 16 * SimTime.HOUR).finish()
	var moving: int = 0
	for visit: Visit in ops.visits:
		if visit.is_on_ground() and visit.phase != Visit.Phase.PARKED:
			moving += 1
			check(visit.trip != null, "%s has no way" % visit.callsign)
	check(moving >= 2, "only %d are on the move" % moving)
	_watch(sim, 300)
	equal(ops.squeezed, 0, "aircraft without a free way")


func test_a_season_and_the_pieces_of_a_skip() -> void:
	var sim: Sim = _airport(54, 6)
	var began: int = Time.get_ticks_msec()
	SkipAhead.new(sim, sim.module(&"ops") as OpsModule, SkipAhead.Goal.SEASON).finish()
	var seconds: float = (Time.get_ticks_msec() - began) / 1000.0
	print("        a season took %.1f s" % seconds)
	check(seconds < SEASON_SECONDS, "a season took %.1f s" % seconds)
	equal(SimTime.text(sim.now), "Day 92, 00:00:00", "the clock")
	var states: Array[PackedByteArray] = []
	for piece: int in [1, 100000]:
		var other: Sim = _airport(55, 20)
		var skip: SkipAhead = SkipAhead.new(other, other.module(&"ops") as OpsModule, SkipAhead.Goal.TIME, 2 * SimTime.DAY)
		while not skip.work(piece):
			within(skip.share(), 0.0, 1.0, "how far it is")
		states.append(var_to_bytes(other.save_state()))
	check(states[0] == states[1], "the pieces change what comes out")


## An aircraft that follows its table goes over to the physics where it is, and one that is too low for that finishes as it began. Nobody jumps.
func test_from_the_tables_to_the_physics() -> void:
	for before: float in [60.0, 25.0, 5.0, -3.0, -20.0]:
		var sim: Sim = Sim.new(8)
		var flights: FlightModule = FlightModule.at_airport(_errors)
		sim.add_module(flights)
		sim.submit(FlightModule.BY_TABLES, {"on": true})
		sim.submit(FlightModule.LAND, {"type": "b738", "runway": "20R", "distance": 9000.0, "exits": [[2228.6, 7.7]], "number": 1})
		var over: float = flights.seconds_to_threshold(1, 0)
		sim.run_until(SimTime.from_seconds(over - before))
		var last: AircraftState = _picture(sim)
		sim.submit(FlightModule.BY_TABLES, {"on": false})
		var first: AircraftState = _picture(sim)
		var gap: float = Vector3(first.east - last.east, first.height - last.height, first.north - last.north).length()
		check(gap < 6.0, "it jumps %.1f m, %.0f s before the threshold" % [gap, before])
		equal(flights.aircraft.size(), 1 if before > 15.0 else 0, "flights by the physics, %.0f s before the threshold" % before)
		var place: Vector2 = Vector2(first.east, first.north)
		while sim.next_event_time() >= 0 and sim.now < 200 * SimTime.SECOND:
			sim.run_until(sim.now + 500)
			var now: AircraftState = _picture(sim)
			if now == null:
				break
			var next: Vector2 = Vector2(now.east, now.north)
			check(next.distance_to(place) < 50.0, "it jumps %.0f m in half a second" % next.distance_to(place))
			place = next
	# and a takeoff
	var sim: Sim = Sim.new(9)
	var flights: FlightModule = FlightModule.at_airport(_errors)
	sim.add_module(flights)
	sim.submit(FlightModule.TAKE_OFF, {"type": "b738", "runway": "20L", "number": 1})
	for second: int in [12, 30, 70]:
		sim.run_until(second * SimTime.SECOND)
		var last: AircraftState = _picture(sim)
		sim.submit(FlightModule.BY_TABLES, {"on": second % 20 != 10})
		var first: AircraftState = _picture(sim)
		var gap: float = Vector2(first.east - last.east, first.north - last.north).length()
		check(gap < 6.0, "it jumps %.1f m after %d s of the takeoff" % [gap, second])
	equal("\n".join(_errors), "", "the tables")


func _picture(sim: Sim) -> AircraftState:
	var picture: FlightPicture = sim.snapshot().parts[&"flight"] as FlightPicture
	return null if picture.aircraft.is_empty() else picture.aircraft[0]


## Looks on for so many seconds and finds nobody who touches somebody or jumps.
func _watch(sim: Sim, seconds: int) -> void:
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var watch: OpsWatch = OpsWatch.new(ops, sim.module(&"flight") as FlightModule)
	var end: int = sim.now + seconds * SimTime.SECOND
	while sim.now < end:
		sim.run_until(sim.now + LOOK)
		watch.look(ops, sim.now, SimTime.to_seconds(LOOK))
	equal(watch.touches, PackedStringArray(), "outlines that touch")
	equal(watch.jumps, PackedStringArray(), "aircraft that jump")


func _airport(seed_number: int, hour: int) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: FlightModule = FlightModule.at_airport(_errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, _errors))
	sim.run_until(hour * SimTime.HOUR)
	sim.start()
	return sim
