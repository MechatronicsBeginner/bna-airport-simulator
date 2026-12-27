extends TestCase
## The airport at work, with flights on paper: nobody touches anybody, everybody gets away, and a saved game goes on in the same way.

const MINUTE: int = 60 * 1000


func test_an_hour_without_a_touch() -> void:
	var ops: OpsModule = null
	var errors: PackedStringArray = []
	var sim: Sim = _airport(5, errors)
	ops = sim.module(&"ops") as OpsModule
	equal(errors, PackedStringArray(), "all tables read without errors")
	var watch: OpsWatch = OpsWatch.new(ops, sim.module(&"flight") as FlightModule)
	while sim.now < 60 * MINUTE:
		sim.run_until(sim.now + 4000)
		watch.look(ops, sim.now, 4.0)
	equal(watch.touches, PackedStringArray(), "outlines that touch")
	equal(watch.jumps, PackedStringArray(), "aircraft that jump")
	equal(ops.squeezed, 0, "aircraft without a free way")
	check(ops.arrived >= 12 and ops.departed >= 8, "%d arrived and %d left" % [ops.arrived, ops.departed])


## Whoever has to wait for somebody waits close to where their ways meet, not a mile before, and the player sees who goes first.
func test_who_gives_way_stops_near_the_others() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = _airport(50, errors)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var seen: Dictionary[GroundTrip, bool] = {}
	var gaps: Array[float] = []
	var nameless: int = 0
	while sim.now < 180 * MINUTE:
		sim.run_until(sim.now + 500)
		for visit: Visit in ops.visits:
			if visit.trip == null or seen.has(visit.trip) or visit.trip.stops.is_empty():
				continue
			seen[visit.trip] = true
			for sample: int in visit.trip.stops:
				var other: Visit = null
				for each: Visit in ops.visits:
					if each.callsign == visit.gives_way_to.get(sample, ""):
						other = each
				if other == null:
					nameless += 1
				else:
					gaps.append(_metres_to(ops.plan, visit, other, visit.trip.path.at[sample]))
	check(gaps.size() > 30, "only %d stops" % gaps.size())
	check(nameless * 10 <= gaps.size(), "%d stops without a name, %d with one" % [nameless, gaps.size()])
	gaps.sort()
	print("        %d stops, half of them within %.0f m of the other one's way" % [gaps.size(), gaps[gaps.size() / 2]])
	check(gaps[gaps.size() / 2] < 150.0, "half of the stops are more than %.0f m before the others" % gaps[gaps.size() / 2])


## From a stop to the first block ahead that the other one has in its plan.
static func _metres_to(plan: GroundPlan, visit: Visit, other: Visit, stop: float) -> float:
	var path: TaxiPath = visit.trip.path
	var nearest: float = INF
	for index: int in path.own.size():
		var row: PackedInt64Array = plan.of_block(path.own[index])
		for at: int in range(0, row.size(), 3):
			if row[at + 2] == other.number and path.own_from[index] >= stop:
				nearest = minf(nearest, path.own_from[index] - stop)
	return nearest


## The game in which Peter saw it: Southwest 4206 left the runway ten seconds later than planned, Southwest 1817 had been cleared to push back
## by the old plan, and so the arrival stood still for 90 seconds with nobody in sight.
func test_a_late_exit_stops_nobody_for_a_push() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(1798394129)
	var flights: FlightModule = FlightModule.at_airport(errors)
	sim.add_module(flights)
	var ops: OpsModule = OpsModule.new(flights, errors)
	sim.add_module(ops)
	sim.run_until(6 * SimTime.HOUR)
	sim.start()
	sim.run_until(6 * SimTime.HOUR + 3 * MINUTE)
	var arrival: Visit = null
	var pushed: int = 0
	for visit: Visit in ops.visits:
		if visit.callsign == "Southwest 4206":
			arrival = visit
		elif visit.phase == Visit.Phase.TAXI_OUT:
			pushed += 1
	check(arrival != null and arrival.phase == Visit.Phase.TAXI_IN, "the arrival is not on its way in")
	check(pushed > 0, "nobody is pushed back, so that this tests nothing")
	if arrival != null and arrival.trip != null:
		equal(arrival.trip.stops.size(), 0, "stops of the arrival")


func test_a_saved_airport_goes_on_exactly() -> void:
	var errors: PackedStringArray = []
	var first: Sim = _airport(9, errors)
	first.run_until(25 * MINUTE)
	var kept: Variant = bytes_to_var(var_to_bytes(first.save_state()))
	first.run_until(40 * MINUTE)
	var second: Sim = _airport(9, errors, false)
	second.load_state(kept as Dictionary)
	second.run_until(40 * MINUTE)
	check(var_to_bytes(second.save_state()) == var_to_bytes(first.save_state()), "the state after 40 minutes is the same")


## When the wind turns, the aircraft on their way are let through first, then everybody uses the other ends.
func test_the_airport_turns_around_with_the_wind() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = _airport(3, errors)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var flights: PaperFlights = sim.module(&"flight") as PaperFlights
	sim.run_until(15 * MINUTE)
	equal(ops.flow, 0, "it begins with landings to the south")
	flights.weather.wind_from = deg_to_rad(18.0)
	flights.weather.wind_speed = 6.0
	sim.run_until(45 * MINUTE)
	equal(ops.flow, 1, "landings to the north after the wind came from there")
	for visit: Visit in ops.visits:
		if visit.phase == Visit.Phase.APPROACH:
			check(visit.runway in ["2L", "2R"], "%s approaches %s" % [visit.callsign, visit.runway])
	equal(ops.squeezed, 0, "aircraft without a free way")


## Most of the time nothing changes, and then the same picture is published. When something changes, the old picture stays as it was.
func test_a_picture_stays_until_something_changes() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = _airport(4, errors)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var last: OpsPicture = null
	var before: Dictionary[int, Visit.Phase] = {}
	var pictures: int = 0
	while sim.now < 10 * MINUTE:
		sim.run_until(sim.now + 500)
		var picture: OpsPicture = sim.snapshot().parts[&"ops"] as OpsPicture
		if last != null and picture != last:
			for visit: Visit in last.visits:
				equal(visit.phase, before[visit.number], "phase of %s in the picture that was kept" % visit.callsign)
		if picture != last:
			pictures += 1
			before.clear()
			for visit: Visit in picture.visits:
				before[visit.number] = visit.phase
		for visit: Visit in ops.visits:
			var copy: Visit = picture.find(visit.number)
			check(copy != null and copy.phase == visit.phase and copy.trip == visit.trip, "%s is up to date" % visit.callsign)
		last = picture
	check(pictures > 5 and pictures < 200, "%d pictures in ten minutes" % pictures)


func _airport(seed_number: int, errors: PackedStringArray, begins: bool = true) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, errors)
	sim.add_module(flights)
	var ops: OpsModule = OpsModule.new(flights, errors)
	ops.keep_steady()
	sim.add_module(ops)
	if begins:
		sim.start()
	return sim
