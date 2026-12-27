extends TestCase
## The tower, the ground and the real flight physics together, as in the game: aircraft land, taxi to their gates, and others take off.

const MINUTES: int = 20
## A second of game time in steps of the flight physics.
const LOOK: int = 63 * Aircraft.TICK_MS


func test_twenty_minutes_with_real_flights() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(7)
	var flights: FlightModule = FlightModule.at_airport(errors)
	var ops: OpsModule = OpsModule.new(flights, errors)
	sim.add_module(flights)
	sim.add_module(ops)
	ops.keep_steady()
	flights.weather.wind_from = deg_to_rad(180.0)
	flights.weather.wind_speed = 5.0
	equal("\n".join(errors), "", "the airport")
	sim.start()
	var watch: OpsWatch = OpsWatch.new(ops, flights)
	var landed: Dictionary[int, bool] = {}
	var taken_off: Dictionary[int, bool] = {}
	while sim.now < MINUTES * 60 * SimTime.SECOND:
		sim.run_until(sim.now + LOOK)
		watch.look(ops, sim.now, SimTime.to_seconds(LOOK))
		for visit: Visit in ops.visits:
			if visit.phase == Visit.Phase.ROLLOUT:
				landed[visit.number] = true
			elif visit.phase == Visit.Phase.TAKEOFF:
				taken_off[visit.number] = true
	equal(watch.touches, PackedStringArray(), "outlines that touch")
	equal(watch.jumps, PackedStringArray(), "aircraft that jump, also when the flying part hands them over")
	equal(ops.squeezed, 0, "aircraft without a free way")
	equal(ops.gone_around, 0, "go-arounds in a steady wind")
	# about 22 an hour land, and the way to a gate takes five to seven minutes
	check(landed.size() >= 6, "only %d landed" % landed.size())
	check(ops.arrived >= 4, "only %d came from the air to a gate" % ops.arrived)
	check(taken_off.size() >= 2, "only %d took off" % taken_off.size())
