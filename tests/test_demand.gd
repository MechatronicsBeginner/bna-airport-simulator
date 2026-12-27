extends TestCase
## Who comes at which hour of the day, and what is done for everybody at every gate.

const EVENING: int = 18
const MIDNIGHT: int = 24
## Two aircraft can leave the gates of a quiet hour of the night, no more.
const QUIET_MOVEMENTS: int = 3


## From one evening to the next: a bank of arrivals that stays the night, a quiet night, a push in the morning, and waves by day.
func test_a_day_has_its_hours() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = _airport(12, EVENING, errors)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	equal("\n".join(errors), "", "the tables")
	sim.run_until(MIDNIGHT * SimTime.HOUR + 3 * SimTime.HOUR)
	var stayed: int = ops.visits.size()
	sim.run_until((EVENING + 24) * SimTime.HOUR)
	var book: LogBook = ops.book
	print("        from %d:00 landings %s\n        and pushes %s" % [EVENING, book.landings.slice(EVENING), book.pushes.slice(EVENING)])
	print("        %d stayed the night, %d turned away, %.1f min late on average" % [stayed, ops.turned_away, book.average_delay() / 60.0])
	within(LogBook.total(book.landings, EVENING, MIDNIGHT), 90.0, 130.0, "landings in the evening")
	within(stayed, 14.0, 27.0, "aircraft that stay the night")
	for hour: int in range(MIDNIGHT + 1, MIDNIGHT + 5):
		check(book.landings[hour] + book.pushes[hour] <= QUIET_MOVEMENTS, "hour %d is not quiet" % (hour - MIDNIGHT))
	within(LogBook.total(book.pushes, MIDNIGHT + 5, MIDNIGHT + 8), 15.0, 45.0, "aircraft that leave from 5 to 8 in the morning")
	check(LogBook.total(book.pushes, MIDNIGHT + 5, MIDNIGHT + 7) > 2 * LogBook.total(book.landings, MIDNIGHT + 5, MIDNIGHT + 7), "no push in the morning")
	within(LogBook.total(book.landings), 270.0, 360.0, "landings a day")
	equal(ops.squeezed, 0, "aircraft without a free way")


## A game begins in the middle of the morning push. Everybody at the gates leaves in the course of that morning.
func test_nobody_stands_all_day_when_a_game_begins() -> void:
	var errors: PackedStringArray = []
	for seed_number: int in 8:
		var ops: OpsModule = _airport(40 + seed_number, 6, errors).module(&"ops") as OpsModule
		check(ops.visits.size() > 5, "only %d aircraft" % ops.visits.size())
		for visit: Visit in ops.visits:
			check(visit.due_out < 9 * SimTime.HOUR, "%s leaves at %s" % [visit.callsign, SimTime.text(visit.due_out)])


func test_the_next_flight_comes_when_the_hours_say() -> void:
	var errors: PackedStringArray = []
	var demand: Demand = Demand.load_table(errors)
	equal("\n".join(errors), "", "the table")
	for hour: int in 24:
		var count: float = 0.0
		var time: int = hour * SimTime.HOUR
		var end: int = time + SimTime.HOUR
		while time < end:
			time = demand.next_after(time, 0.5)
			count += 0.5 if time < end else 0.0
		near(count, demand.arrivals_at(hour * SimTime.HOUR), 0.51, "flights in hour %d" % hour)
	check(demand.next_after(SimTime.HOUR * 2, 1.0) >= SimTime.HOUR * 5, "somebody comes although nobody wants to")
	demand.steady = 22.0
	equal(demand.next_after(0, 1.0), SimTime.HOUR / 22, "the gap when the airport is kept full")


## Whether a vehicle has a way of its own to a gate only decides if it is drawn: passengers, bags, fuel and catering are looked after everywhere.
func test_every_gate_gets_every_service() -> void:
	var errors: PackedStringArray = []
	var ops: OpsModule = OpsModule.new(FlightModule.at_airport(errors), errors)
	var pose: GroundPose = GroundPose.new(ops.net, GroundMap.at_airport(AirportMap.load_runway_ends(errors), errors), {})
	var turnaround: Turnaround = Turnaround.new(pose, errors)
	equal("\n".join(errors), "", "the tables")
	var gates: int = 0
	for airline: Airline in ops.airlines:
		for gate: String in airline.gates:
			gates += 1
			var visit: Visit = Visit.new()
			visit.number = gates
			visit.gate = gate
			visit.phase = Visit.Phase.PARKED
			visit.since = SimTime.HOUR
			visit.ready_at = visit.since + int(ops.times[OpsModule.TYPE].gate_time_least * SimTime.SECOND)
			var chains: Dictionary[String, Vector2] = turnaround.work_for(visit).chains
			for chain: String in GateJobs.CHAINS + [GateJobs.PUSH]:
				check(chains.has(chain), "nobody looks after %s at %s" % [chain, gate])
				if chains.has(chain):
					var time: Vector2 = chains[chain]
					check(time.x * 1000.0 >= visit.since and time.y > time.x and time.y * 1000.0 <= visit.ready_at, "%s at %s: %s" % [chain, gate, time])
	equal(gates, 27, "gates with flights")


func _airport(seed_number: int, hour: int, errors: PackedStringArray) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, errors))
	sim.run_until(hour * SimTime.HOUR)
	sim.start()
	return sim
