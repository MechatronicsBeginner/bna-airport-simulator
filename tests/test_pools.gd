extends TestCase
## Crews and vehicles that all gates share: with enough of them aircraft leave when they should, with too few they wait, and so do those after them.

const HOUR_BEGINS: int = 6
const HOUR_ENDS: int = 22
const FEW_TRUCKS: int = 4

var _errors: PackedStringArray = []


## The pass mark of Sprint 3. A day with the real tower, on paper flights.
func test_enough_crews_and_too_few() -> void:
	var enough: OpsModule = _day({})
	equal("\n".join(_errors), "", "the tables")
	var few: OpsModule = _day({"fuel_trucks": FEW_TRUCKS})
	_print("enough", enough)
	_print("%d fuel trucks" % FEW_TRUCKS, few)
	within(enough.book.average_delay(), 0.0, 180.0, "seconds late on average with enough crews")
	check(_late(enough, "fuel") * 20 < LogBook.total(enough.book.pushes), "the fuel makes aircraft late although there are enough trucks")
	check(few.book.average_delay() > enough.book.average_delay() + 600.0, "too few trucks cost nothing")
	var fuel: int = _late(few, "fuel")
	for cause: String in few.book.causes:
		check(cause == "fuel" or _late(few, cause) < fuel, "%s counts as a worse reason than the fuel" % cause)
	# It spreads: whoever waits holds the gate and the truck, so the next ones find neither
	var turned: int = few.turned_away - enough.turned_away
	check(turned > 0 or LogBook.total(few.book.pushes) < LogBook.total(enough.book.pushes) - 5, "it spreads to nobody")


## With enough crews an aircraft is ready at the time the table promises, and every chain is done before that.
func test_the_time_at_the_gate() -> void:
	var services: Services = Services.load_all(_errors)
	var takes: AircraftTimes = AircraftTimes.load_all([OpsModule.TYPE], _errors)[OpsModule.TYPE]
	equal("\n".join(_errors), "", "the tables")
	for number: int in 200:
		var alone: Array[Visit] = [_docked(number, 0, takes)]
		services.forget()
		services.plan(alone[0], alone, takes.gate_time_least)
		equal(alone[0].ready_at, int(takes.gate_time_least * SimTime.SECOND), "when aircraft %d is ready" % number)
		check(int(alone[0].services[Services.UNLOAD][Services.ENDS]) <= int(alone[0].services[Services.LOAD][Services.BEGINS]), "bags in and out at once")


## Three aircraft and one truck: each waits for the one before.
func test_one_truck_for_three() -> void:
	var services: Services = Services.load_all(_errors)
	var takes: AircraftTimes = AircraftTimes.load_all([OpsModule.TYPE], _errors)[OpsModule.TYPE]
	services.pools["fuel_trucks"].size = 1
	var visits: Array[Visit] = []
	for number: int in 3:
		visits.append(_docked(number + 1, number * SimTime.MINUTE, takes))
		services.plan(visits[-1], visits, takes.gate_time_least)
	var fuel: Services.Service = services.all["fuel"]
	for index: int in range(1, 3):
		var before: Array = visits[index - 1].services["fuel"]
		var mine: Array = visits[index].services["fuel"]
		equal(mine[Services.BEGINS], before[Services.FREE], "the truck goes on to aircraft %d" % index)
		equal(visits[index].critical, "fuel", "what decides")
		check(visits[index].ready_at - visits[index].due_out > index * int(fuel.takes * 0.7) * SimTime.SECOND, "aircraft %d does not wait" % index)
		equal(services.cause(visits[index], visits[index].ready_at, takes.gate_time_least), "fuel", "the reason")
	equal(services.busy("fuel_trucks", visits, visits[0].services["fuel"][Services.BEGINS]), 1, "trucks at work")
	# the player buys more
	services.pools["fuel_trucks"].size = 3
	services.plan_again(visits, 2 * SimTime.MINUTE, {OpsModule.TYPE: takes})
	for visit: Visit in visits:
		equal(visit.ready_at, visit.due_out, "aircraft %d is on time again" % visit.number)


func test_the_player_sizes_the_crews() -> void:
	var sim: Sim = _airport(62, 12)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	for bad: Dictionary in [{}, {"pool": "pilots", "size": 3}, {"pool": "tugs", "size": 0}, {"pool": "tugs", "size": 1000}]:
		check(sim.submit(OpsModule.SIZE_POOL, bad) != "", "%s was taken" % bad)
	equal(sim.submit(OpsModule.SIZE_POOL, {"pool": "tugs", "size": 2}), "", "two tugs")
	sim.run_until(15 * SimTime.HOUR)
	check(_late(ops, Services.PUSH) > 5, "two tugs are enough: %s" % ops.book.causes)
	var saved: Dictionary = sim.save_state()
	var other: Sim = _airport(1, 0)
	other.load_state(saved)
	equal((other.module(&"ops") as OpsModule).services.pools["tugs"].size, 2, "tugs in the loaded game")
	sim.run_until(17 * SimTime.HOUR)
	other.run_until(17 * SimTime.HOUR)
	check(var_to_bytes(sim.save_state()) == var_to_bytes(other.save_state()), "the loaded game goes another way")


## Never more crews at work than there are, whatever tugs that are late do to the plan.
func test_nobody_is_in_two_places() -> void:
	var sim: Sim = _airport(63, HOUR_BEGINS)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	sim.submit(OpsModule.SIZE_POOL, {"pool": "tugs", "size": 4})
	sim.submit(OpsModule.SIZE_POOL, {"pool": "bag_crews", "size": 8})
	# whoever is at work already finishes
	sim.run_until(sim.now + SimTime.HOUR)
	for minute: int in 8 * 60:
		sim.run_until(sim.now + SimTime.MINUTE)
		for pool: String in ops.services.pools:
			var busy: int = ops.services.busy(pool, ops.visits, sim.now)
			check(busy <= ops.services.pools[pool].size, "%s: %d %s at work" % [SimTime.text(sim.now), busy, pool])


## Days that are skipped give the same reasons as days that are watched.
func test_skipped_days_know_the_reasons() -> void:
	var sim: Sim = _airport(64, HOUR_BEGINS)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	sim.submit(OpsModule.SIZE_POOL, {"pool": "fuel_trucks", "size": FEW_TRUCKS})
	sim.submit(OpsModule.PACE, {"pace": OpsModule.QUICKLY})
	sim.run_until(HOUR_ENDS * SimTime.HOUR)
	_print("%d fuel trucks, skipped" % FEW_TRUCKS, ops)
	check(ops.book.average_delay() > 600.0, "too few trucks cost nothing")
	for cause: String in ops.book.causes:
		check(cause == "fuel" or _late(ops, cause) < _late(ops, "fuel"), "%s counts as a worse reason than the fuel" % cause)


func _docked(number: int, since: int, takes: AircraftTimes) -> Visit:
	var visit: Visit = Visit.new()
	visit.number = number
	visit.type_id = OpsModule.TYPE
	visit.phase = Visit.Phase.PARKED
	visit.since = since
	visit.due_out = since + int(takes.gate_time_least * SimTime.SECOND)
	return visit


func _day(sizes: Dictionary) -> OpsModule:
	var sim: Sim = _airport(61, HOUR_BEGINS)
	for pool: String in sizes:
		equal(sim.submit(OpsModule.SIZE_POOL, {"pool": pool, "size": sizes[pool]}), "", "the command")
	sim.run_until(HOUR_ENDS * SimTime.HOUR)
	return sim.module(&"ops") as OpsModule


func _late(ops: OpsModule, cause: String) -> int:
	return ops.book.causes.get(cause, [0, 0])[0]


func _print(name: String, ops: OpsModule) -> void:
	print("        %s: %d pushed back, %.1f min late on average, %d turned away, causes %s" % [name, LogBook.total(ops.book.pushes),
			ops.book.average_delay() / 60.0, ops.turned_away, ops.book.causes])


func _airport(seed_number: int, hour: int) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, _errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, _errors))
	sim.run_until(hour * SimTime.HOUR)
	sim.start()
	return sim
