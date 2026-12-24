extends TestCase
## The airport at work, with flights on paper: nobody touches anybody, everybody gets away, and a saved game goes on in the same way.

const MINUTE: int = 60 * 1000


func test_an_hour_without_a_touch() -> void:
	var ops: OpsModule = null
	var errors: PackedStringArray = []
	var sim: Sim = _airport(5, errors)
	ops = sim.module(&"ops") as OpsModule
	equal(errors, PackedStringArray(), "all tables read without errors")
	var watch: OpsWatch = OpsWatch.new()
	while sim.now < 60 * MINUTE:
		sim.run_until(sim.now + 4000)
		watch.look(ops, sim.snapshot().parts[&"ops"] as OpsPicture, sim.now, 4.0)
	equal(watch.touches, PackedStringArray(), "outlines that touch")
	equal(watch.jumps, PackedStringArray(), "aircraft that jump")
	equal(ops.squeezed, 0, "aircraft without a free way")
	check(ops.arrived >= 12 and ops.departed >= 8, "%d arrived and %d left" % [ops.arrived, ops.departed])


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


func _airport(seed_number: int, errors: PackedStringArray, begins: bool = true) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, errors))
	if begins:
		sim.start()
	return sim
