extends SceneTree
## Flies approaches and takeoffs by the full physics and prints how long they take, for the times in data/ops/aircraft_times.tsv.
##
## Arguments after --: flights=6 (for every runway, wind and surface).

const WINDS: Array[float] = [-2.5, 0.0, 5.0, 10.0, 15.0]


func _init() -> void:
	var count: int = 6
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("flights="):
			count = int(argument.get_slice("=", 1))
	var errors: PackedStringArray = []
	var flights: FlightModule = FlightModule.at_airport(errors)
	var ops: OpsModule = OpsModule.new(flights, errors)
	assert(errors.is_empty(), "\n".join(errors))
	print("runway  headwind m/s  surface: to the threshold s, threshold to exit s, takeoff to airborne s, runway left then m (least, mean, most)")
	for end: String in ops.runways:
		for wind: float in WINDS:
			for surface: String in ["dry", "wet"]:
				_measure(ops, flights, end, wind, surface, count)
	quit()


func _measure(ops: OpsModule, flights: FlightModule, end: String, wind: float, surface: String, count: int) -> void:
	var heading: float = flights.runways[end].heading
	var sim: Sim = Sim.new(int(wind * 10.0) + 1000)
	sim.add_module(flights)
	flights.aircraft.clear()
	flights.news_to = &""
	flights.weather.change({"wind_from": heading if wind >= 0.0 else heading + PI, "wind_speed": absf(wind), "wind_gust": absf(wind) * 1.3, "surface": surface})
	sim.start()
	var choice: OpsModule.Choice = ops.ways_in(end, "C21", OpsModule.TYPE)[0]
	var approach: PackedFloat64Array = []
	var roll: PackedFloat64Array = []
	var start: PackedFloat64Array = []
	var left: PackedFloat64Array = []
	for index: int in count:
		var refusal: String = sim.submit(FlightModule.LAND, {"type": OpsModule.TYPE, "runway": end, "distance": ops.rules.approach_distance,
			"exits": [[choice.exit, OpsModule.EXIT_SPEED]]})
		assert(refusal == "", refusal)
		var began: int = sim.now
		var over: int = 0
		while not flights.aircraft.is_empty():
			sim.run_until(sim.now + 100)
			if over == 0 and not flights.aircraft.is_empty() and flights.aircraft[0].pilot.wheels_along() > 0.0:
				over = sim.now
				approach.append((over - began) / 1000.0)
		roll.append((sim.now - over) / 1000.0)
		refusal = sim.submit(FlightModule.TAKE_OFF, {"type": OpsModule.TYPE, "runway": end})
		assert(refusal == "", refusal)
		began = sim.now
		while flights.aircraft[0].pilot.phase != Pilot.Phase.CLIMB:
			sim.run_until(sim.now + 100)
		start.append((sim.now - began) / 1000.0)
		left.append(flights.runways[end].length - flights.aircraft[0].pilot.wheels_along())
		flights.aircraft.clear()
		# the flight module notices only at its next step that nobody is left
		sim.run_until(sim.now + 100)
	print("%-4s %6.1f %-4s  %s  %s  %s  %s" % [end, wind, surface, _words(approach), _words(roll), _words(start), _words(left)])


func _words(times: PackedFloat64Array) -> String:
	var sum: float = 0.0
	var sorted: PackedFloat64Array = times.duplicate()
	sorted.sort()
	for time: float in sorted:
		sum += time
	return "%6.1f %6.1f %6.1f" % [sorted[0], sum / sorted.size(), sorted[-1]]
