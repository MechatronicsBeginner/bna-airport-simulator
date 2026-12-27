class_name OpsModule
extends SimModule
## The airport at work: brings aircraft in, sends them to their gates, serves them there and lets them leave again.
##
## Four times a second the tower looks around and lets everybody take the next step for whom the way is free. A step is always planned to its end
## before it begins. What happens in the air comes as news from the flight module, which flies by the full physics.
##
## Time can go by at three paces. Watched: as above. By tables: the tower works in the same way, and the flight module follows its tables. Quick:
## the QuickTower takes over, for days and weeks, and nothing can be drawn. SkipAhead changes from one to the next.

const LOOK: StringName = &"ops.look"
const NEWS: StringName = &"ops.news"
const QUICK: StringName = &"ops.quick"
## The command, with "pace": one of the PACES.
const PACE: StringName = &"ops.pace"
## The command, with "pool" and "size": how many crews or vehicles of a kind there are.
const SIZE_POOL: StringName = &"ops.size_pool"
const WATCHED: String = "watched"
const BY_TABLES: String = "by tables"
const QUICKLY: String = "quick"
const PACES: Array[String] = [WATCHED, BY_TABLES, QUICKLY]
const LOOK_EVERY: int = 250
## How many ways the tower thinks through in one look, for whomever, so that no look holds up the picture. Whoever is left out comes next time.
const TRIES_A_LOOK: int = 1
const LOOK_PRIORITY: int = 9
const SECOND: float = 1000.0
## The runway ends that are used together, by direction.
const FLOWS: Array[Array] = [["20R", "20L"], ["2L", "2R"]]
const TYPE: String = "b738"
## How many ways to the same goal are tried.
const WAYS: int = 3
## Seconds that one more aircraft in the line counts when a runway is chosen, and the speed that turns the way there into seconds.
const LINE_COST: float = 90.0
const USUAL_SPEED: float = 8.0
## Metres that must be left of a trip to lead it on without a stop.
const STILL_ROLLING: float = 150.0
## Seconds before the hold line from which an aircraft may be cleared onto the runway while it still rolls.
const ALMOST_THERE: float = 45.0
## Tries after which an arrival takes another gate.
const GIVE_UP: int = 60
## Milliseconds that a tug waits at the gate for a way that is planned already, and that an aircraft may lose on its way. The first time around
## the tower only takes what goes smoothly.
const PATIENCE: Array[int] = [30 * 1000, 240 * 1000]
const LONGEST: Array[int] = [60 * 1000, 600 * 1000]
## Milliseconds until the next try of somebody who waits for a gap between two arrivals, or for the next place in the line.
const SOON: int = 4000
## A path takes about 60 kB.
const PATHS_KEPT: int = 600
## Milliseconds before somebody is ready to leave when the tower first thinks about its ways, if it has nothing else to do.
const THINKS_AHEAD: int = 60 * 1000
const EXIT_SPEED: float = 15.0 * 1852.0 / 3600.0
## So many of the last problems are remembered.
const PROBLEMS_KEPT: int = 100
## How far luck can bring an airline forward that is not next by its share of the flights, counted in flights.
const LUCK: float = 1.0

var net: TaxiNet
var rules: OpsRules
var times: Dictionary[String, AircraftTimes] = {}
var demand: Demand
var services: Services
var book: LogBook = LogBook.new()
var plan: GroundPlan
var airlines: Array[Airline] = []
var visits: Array[Visit] = []
var runways: Dictionary[String, RunwayUse] = {}
## Which of the FLOWS is in use, and whether the tower waits until it is empty to turn the airport around.
var flow: int = 0
var turning: bool = false
var arrived: int = 0
var departed: int = 0
var gone_around: int = 0
var turned_around: int = 0
## How often no free way was left for an aircraft that had to go on. Must stay 0.
var squeezed: int = 0
## Flights that could not come because no gate of their airline, or of any, was free.
var turned_away: int = 0

## Every flight that left its gate, or would have to leave it, much too late: when, who, where.
var problems: Array[Dictionary] = []
var pace: String = WATCHED
## Goes up with every change of the pace, so that looks and steps of the last one are not believed any more.
var turn: int = 0
var next_arrival: int = 0

var _quick: QuickTower
var _flights: FlightModule
var _planner: TaxiPlanner
var _next_number: int = 1
## By airline: how many flights its share would have given it, less those that it had.
var _owed: Dictionary[String, float] = {}
var _ways: Dictionary[String, Array] = {}
var _paths: Dictionary[String, TaxiPath] = {}
var _published: OpsPicture
## How many ways the tower may still think through in this look. Counted for the way, not for the time that it takes, so that a fast and a slow
## computer play the same game.
var _tries_left: int = 0
## When it last had to think at once because somebody landed. The look right after that only watches.
var _landed_at: int = -LOOK_EVERY


func _init(flights: FlightModule, errors: PackedStringArray) -> void:
	_flights = flights
	_flights.news_to = NEWS
	net = TaxiNet.load_net(errors)
	rules = OpsRules.load_rules(errors)
	times = AircraftTimes.load_all(flights.types.keys(), errors)
	services = Services.load_all(errors)
	demand = Demand.load_table(errors)
	airlines = Airline.load_all(net, errors)
	_quick = QuickTower.new(errors)
	plan = GroundPlan.new(net.near.size())
	_planner = TaxiPlanner.new(rules, plan)
	for ends: Array in FLOWS:
		for end: String in ends:
			runways[end] = RunwayUse.new(end)


func id() -> StringName:
	return &"ops"


func event_kinds() -> Array[StringName]:
	return [LOOK, NEWS, QUICK]


func command_types() -> Array[StringName]:
	return [PACE, SIZE_POOL]


func apply(sim: Sim, command: Command) -> String:
	if command.type == SIZE_POOL:
		return _size_pool(sim, command.data)
	var wanted: String = command.data.get("pace", "")
	if wanted not in PACES:
		return "Unknown pace: %s." % wanted
	_change_pace(sim, wanted)
	return ""


func _size_pool(sim: Sim, data: Dictionary) -> String:
	var pool: Services.Pool = services.pools.get(data.get("pool", ""))
	if pool == null:
		return "There is no such crew."
	var size: int = data.get("size", 0)
	if size < 1 or size > pool.most:
		return "%s: from 1 to %d." % [pool.name, pool.most]
	pool.size = size
	services.plan_again(visits, sim.now, times)
	return ""


func _change_pace(sim: Sim, wanted: String) -> void:
	if wanted == pace:
		return
	turn += 1
	var before: String = pace
	pace = wanted
	if wanted == QUICKLY:
		flow = _wanted_flow()
		turning = false
		_quick.begin(sim, self)
		for visit: Visit in visits:
			plan.give_back(visit.number)
	elif before == QUICKLY:
		_quick.end(sim, self)
		for visit: Visit in visits:
			if visit.phase == Visit.Phase.PARKED:
				plan.park(visit.number, net, net.block_of_stand(visit.gate), sim.now)
	if wanted != QUICKLY:
		_landed_at = -LOOK_EVERY
		sim.schedule(sim.now, LOOK, {"turn": turn}, LOOK_PRIORITY)
	sim.schedule(sim.now, FlightModule.BY_TABLES, {"on": wanted != WATCHED, "clear": wanted == QUICKLY})


func start(sim: Sim) -> void:
	flow = _wanted_flow()
	var chance: RandomNumberGenerator = sim.random.stream(&"ops")
	var count: int = int(rules.filled_at_start)
	for index: int in count:
		var visit: Visit = _expect(sim)
		if visit == null:
			break
		visit.enter(Visit.Phase.PARKED, sim.now)
		var takes: AircraftTimes = times[visit.type_id]
		visit.ready_at = sim.now + int((index + chance.randf()) / count * takes.gate_time_most * SECOND)
		if demand.is_before_the_push_ends(sim.now):
			var leaves: int = demand.morning_after(sim.now, chance)
			# whoever would have left before the game began is gone, and another one stands there. Nobody waits for tomorrow's morning
			if SimTime.day_of(leaves) == SimTime.day_of(sim.now):
				visit.ready_at = maxi(leaves, visit.ready_at)
		visit.due_out = visit.ready_at
		# it came before the game began, so that its turnaround is already going on
		visit.since = mini(sim.now, visit.ready_at - int(chance.randf_range(takes.gate_time_least, takes.gate_time_most) * SECOND))
		services.plan(visit, visits, takes.gate_time_least)
		plan.park(visit.number, net, net.block_of_stand(visit.gate), sim.now)
	var first: Visit = _expect(sim)
	if first != null:
		first.distance = rules.first_distance
	next_arrival = _next_after(sim)
	sim.schedule(sim.now, LOOK, {"turn": turn}, LOOK_PRIORITY)


func handle(sim: Sim, event: SimEvent) -> void:
	if event.kind == NEWS:
		if pace != QUICKLY:
			_hear(sim, event.data)
		return
	if int(event.data["turn"]) != turn:
		return
	if event.kind == QUICK:
		_quick.handle(sim, self, event.data)
		return
	_look(sim)
	sim.schedule(sim.now + LOOK_EVERY, LOOK, {"turn": turn}, LOOK_PRIORITY)


func find(number: int) -> Visit:
	for visit: Visit in visits:
		if visit.number == number:
			return visit
	return null


func publish(_sim: Sim, snapshot: Snapshot) -> void:
	if not _is_up_to_date():
		var next: OpsPicture = OpsPicture.new()
		for visit: Visit in visits:
			var old: Visit = _published.find(visit.number) if _published != null else null
			next.visits.append(old if old != null and old.changes == visit.changes else visit.copy())
		next.ends = PackedStringArray(FLOWS[flow])
		next.arrived = arrived
		next.departed = departed
		_published = next
	snapshot.parts[id()] = _published


## Whether the picture that was published last still shows how things are.
func _is_up_to_date() -> bool:
	if _published == null or _published.visits.size() != visits.size() or _published.ends[0] != FLOWS[flow][0]:
		return false
	for index: int in visits.size():
		var copy: Visit = _published.visits[index]
		if copy.number != visits[index].number or copy.changes != visits[index].changes:
			return false
	return true


## The next step for everybody who can take one.
func _look(sim: Sim) -> void:
	if sim.now >= next_arrival:
		expect_next(sim)
	for end: String in runways:
		runways[end].tidy(sim.now)
	_choose_flow()
	var asking: Array[Visit] = []
	for visit: Visit in visits:
		match visit.phase:
			Visit.Phase.EXPECTED:
				asking.append(visit)
			Visit.Phase.APPROACH:
				_watch_approach(sim, visit)
			Visit.Phase.TAXI_IN:
				if visit.trip.is_over(sim.now):
					_dock(sim, visit)
			Visit.Phase.PARKED:
				watch_lateness(sim, visit)
				if sim.now >= visit.ready_at:
					asking.append(visit)
					if services.hold_tug(visit, visits, sim.now):
						services.plan_again(visits, sim.now, times, Services.PUSH)
			Visit.Phase.LINE_UP:
				_try_takeoff(sim, visit)
			Visit.Phase.ROLLOUT, Visit.Phase.TAKEOFF:
				runways[visit.runway].still_there(visit.number, sim.now + LOOK_EVERY)
	_tries_left = TRIES_A_LOOK if sim.now - _landed_at >= LOOK_EVERY else 0
	for end: String in runways:
		_move_line(sim, runways[end])
	if turning:
		return
	# arrivals first, then whoever has waited longest
	asking.sort_custom(func(one: Visit, other: Visit) -> bool: return _asked_at(one) < _asked_at(other))
	for visit: Visit in asking:
		while _tries_left > 0 and visit.next_try <= sim.now and (visit.phase == Visit.Phase.EXPECTED or visit.phase == Visit.Phase.PARKED):
			_tries_left -= 1
			if visit.phase == Visit.Phase.EXPECTED:
				_try_approach(sim, visit)
			else:
				_try_departure(sim, visit)
	if _tries_left > 0:
		_think_ahead(sim)


## While nobody asks: works out one path that somebody will need soon. That only fills the store of paths, so the game comes out the same without it.
func _think_ahead(sim: Sim) -> void:
	for visit: Visit in visits:
		var leaves: bool = visit.phase == Visit.Phase.PARKED and visit.ready_at < sim.now + THINKS_AHEAD
		if not leaves and visit.phase != Visit.Phase.EXPECTED:
			continue
		for end: String in FLOWS[flow]:
			var place: int = mini(runways[end].queue.size(), int(rules.most_waiting) - 1)
			for choice: Choice in ways_out(visit.gate, end, place) if leaves else ways_in(end, visit.gate, visit.type_id):
				if not _paths.has(choice.key):
					if leaves:
						_path_out(visit.gate, choice, place)
					else:
						_path_in(visit.gate, choice)
					return


## A number to sort by. No two are the same, so the order never depends on how they are sorted.
func _asked_at(visit: Visit) -> int:
	return visit.number if visit.phase == Visit.Phase.EXPECTED else visit.ready_at * 1000 + visit.number % 1000 + GroundPlan.FOREVER


func _hear(sim: Sim, news: Dictionary) -> void:
	var visit: Visit = find(int(news["number"]))
	if visit == null:
		return
	var use: RunwayUse = runways[visit.runway]
	match StringName(str(news["what"])):
		FlightModule.TOUCHED_DOWN:
			visit.enter(Visit.Phase.ROLLOUT, sim.now)
			use.forget(visit.number)
			use.last_landing = sim.now
			book.note_landing(sim.now)
			_shift(sim, visit, sim.now + int(float(news["seconds"]) * SECOND), visit.trip.first_speed, rules.unsure)
			use.busy[visit.number] = visit.trip.time_at(visit.trip.path.off_runway)
		FlightModule.AT_EXIT:
			visit.handed_over = news["state"]
			_shift(sim, visit, sim.now, float(visit.handed_over["speed"]), 0.0)
			visit.enter(Visit.Phase.TAXI_IN, sim.now)
			use.busy[visit.number] = visit.trip.time_at(visit.trip.path.off_runway)
			_note_offset(visit)
		FlightModule.AIRBORNE:
			use.busy.erase(visit.number)
			use.last_airborne = sim.now
			book.note_takeoff(sim.now)
		FlightModule.WENT_AROUND:
			use.forget(visit.number)
			plan.give_back(visit.number)
			gone_around += 1
		FlightModule.GONE:
			if visit.phase == Visit.Phase.TAKEOFF:
				say_goodbye(sim, visit)
			else:
				visit.enter(Visit.Phase.EXPECTED, sim.now)
				visit.distance = rules.approach_distance
				visit.next_try = sim.now + int(rules.again_after * SECOND)


## How far from its path the flight module left the aircraft. The picture lets it glide over.
func _note_offset(visit: Visit) -> void:
	var type: AircraftType = _flights.types[visit.type_id]
	var path: TaxiPath = visit.trip.path
	var to_nose: float = type.wheelbase - type.main_back()
	var heading: float = visit.handed_over["heading"]
	visit.handed_over["off_east"] = float(visit.handed_over["east"]) + sin(heading) * to_nose - path.east[0]
	visit.handed_over["off_north"] = float(visit.handed_over["north"]) + cos(heading) * to_nose - path.north[0]
	visit.handed_over["off_heading"] = angle_difference(path.heading[0], heading)


# Who comes, and when

## Keeps the airport full day and night, for tests. To be called before the game begins.
func keep_steady() -> void:
	demand.steady = rules.steady_arrivals


func _next_after(sim: Sim) -> int:
	return demand.next_after(sim.now, sim.random.stream(&"ops").randf_range(0.5, 1.5))


## Lets the next flight come, or turns it away and returns null, and says when the one after it does.
func expect_next(sim: Sim) -> Visit:
	var visit: Visit = _expect(sim)
	if visit == null:
		turned_away += 1
	next_arrival = _next_after(sim)
	return visit


## A new flight for a gate that is free, or null when none is.
func _expect(sim: Sim) -> Visit:
	var chance: RandomNumberGenerator = sim.random.stream(&"ops")
	var able: Array[Airline] = []
	var total: float = 0.0
	for airline: Airline in airlines:
		if not _free_gates(airline).is_empty():
			able.append(airline)
			total += airline.share
	if able.is_empty():
		return null
	# with luck alone a whole concourse would sometimes stay empty for an hour
	var chosen: Airline = null
	var most: float = -INF
	for airline: Airline in able:
		_owed[airline.id] = _owed.get(airline.id, 0.0) + airline.share / total
		var claim: float = _owed[airline.id] + chance.randf_range(0.0, LUCK)
		if claim > most:
			most = claim
			chosen = airline
	_owed[chosen.id] -= 1.0
	var here: PackedStringArray = []
	for other: Visit in visits:
		here.append(other.paint)
	var gates: PackedStringArray = _free_gates(chosen)
	var visit: Visit = Visit.new()
	visit.number = _next_number
	_next_number += 1
	visit.airline = chosen.name
	visit.paint = chosen.pick_paint(chance, here)
	visit.callsign = chosen.pick_callsign(chance)
	visit.type_id = TYPE
	visit.gate = gates[chance.randi_range(0, gates.size() - 1)]
	visit.distance = rules.approach_distance
	visit.pause = chance.randf_range(rules.start_up_least, rules.start_up_most)
	var takes: AircraftTimes = times[visit.type_id]
	visit.due_in = sim.now + int((takes.approach_time + rules.planned_in) * SECOND)
	visit.due_out = visit.due_in + int(chance.randf_range(takes.gate_time_least, takes.gate_time_most) * SECOND)
	if demand.stays_overnight(sim.now, chance):
		visit.due_out = maxi(demand.morning_after(sim.now, chance), visit.due_out)
	visit.enter(Visit.Phase.EXPECTED, sim.now)
	visits.append(visit)
	return visit


func _free_gates(airline: Airline) -> PackedStringArray:
	var taken: Dictionary[String, bool] = {}
	for visit: Visit in visits:
		if visit.phase <= Visit.Phase.PARKED:
			taken[visit.gate] = true
	var free: PackedStringArray = []
	for gate: String in airline.gates:
		if taken.has(gate):
			continue
		var is_free: bool = true
		for other: String in net.stands[gate].excludes:
			if taken.has(other):
				is_free = false
		if is_free:
			free.append(gate)
	return free


# Runways

## The direction in which nobody has to land with more wind from behind than allowed.
func _wanted_flow() -> int:
	var worst: float = 0.0
	for end: String in FLOWS[flow]:
		worst = maxf(worst, -_flights.weather.headwind(_flights.runways[end].heading))
	return flow if worst <= rules.tailwind_most else 1 - flow


func _choose_flow() -> void:
	turning = _wanted_flow() != flow
	if not turning:
		return
	for end: String in FLOWS[flow]:
		if not runways[end].is_empty():
			return
	flow = 1 - flow
	turning = false
	turned_around += 1


## Milliseconds of game time when the last aircraft on approach crosses the threshold, or the last one did.
func last_arrival(use: RunwayUse, now: int) -> int:
	if use.arrivals.is_empty():
		return use.last_landing
	return now + int(_flights.seconds_to_threshold(use.arrivals[-1], now) * SECOND)


func _next_landing(use: RunwayUse, now: int) -> int:
	return GroundPlan.FOREVER if use.arrivals.is_empty() else now + int(_flights.seconds_to_threshold(use.arrivals[0], now) * SECOND)


## One way that an aircraft could take, and about how many seconds it costs.
class Choice:
	extends RefCounted
	var end: String
	var cost: float
	var way: PackedInt32Array
	## For arrivals where they leave the runway, in metres past the threshold; for departures the side to which the tug pushes.
	var exit: float
	var side: int
	var key: String

	func _init(p_end: String, p_cost: float, p_way: PackedInt32Array, p_key: String) -> void:
		end = p_end
		cost = p_cost
		way = p_way
		key = p_key


static func _is_south(end: String) -> bool:
	return FLOWS[0].has(end)


## All ways from the first good exit of a runway to a gate.
func ways_in(end: String, gate: String, type_id: String = TYPE) -> Array[Choice]:
	var key: String = "in %s %s %s" % [type_id, end, gate]
	if _ways.has(key):
		return _ways[key]
	var stand: TaxiNet.Stand = net.stands[gate]
	var south: bool = _is_south(end)
	var choices: Array[Choice] = []
	for exit: Array in net.exits[end]:
		if float(exit[1]) < times[type_id].exit_from or not choices.is_empty():
			continue
		for way: PackedInt32Array in net.routes(int(exit[0]), _flights.runways[end].heading, stand.node, stand.heading, WAYS, south):
			var choice: Choice = Choice.new(end, net.cost_of(way, south) / USUAL_SPEED, way, "%s %d" % [key, choices.size()])
			choice.exit = exit[1]
			choices.append(choice)
	_ways[key] = choices
	return choices


## All ways from a gate to a place in the line of a runway.
func ways_out(gate: String, end: String, place: int) -> Array[Choice]:
	var key: String = "out %s %s %d" % [gate, end, place]
	if _ways.has(key):
		return _ways[key]
	var stand: TaxiNet.Stand = net.stands[gate]
	var queue: TaxiNet.Queue = net.queues[end]
	var south: bool = _is_south(end)
	var choices: Array[Choice] = []
	for side: int in stand.sides.size():
		var first: int = stand.sides[side].push[0]
		for way: PackedInt32Array in net.routes(net.start_of(first), net.first_heading(first), queue.places[place], queue.headings[place], WAYS, south):
			var choice: Choice = Choice.new(end, net.cost_of(way, south) / USUAL_SPEED + place * LINE_COST, way, "%s %d" % [key, choices.size()])
			choice.side = side
			choices.append(choice)
	_ways[key] = choices
	return choices


## The next one to think through: first all of them in a hurry, then all with patience, then a pause. Null when there is none.
func _next_choice(sim: Sim, visit: Visit, choices: Array[Choice]) -> Choice:
	if choices.is_empty():
		visit.next_try = sim.now + SOON
		return null
	choices.sort_custom(func(one: Choice, other: Choice) -> bool: return one.cost < other.cost)
	var turn: int = visit.tries
	visit.tries += 1
	if visit.tries % (2 * choices.size()) == 0:
		visit.next_try = sim.now + int(rules.retry * SECOND)
	return choices[turn % choices.size()]


## 0 the first time around, then 1.
static func _calm(visit: Visit, choices: Array[Choice]) -> int:
	return ((visit.tries - 1) / choices.size()) % 2


## Milliseconds from the beginning of its approach to the threshold.
func approach_takes(visit: Visit) -> int:
	var takes: AircraftTimes = times[visit.type_id]
	var wind: float = _flights.weather.headwind(_flights.runways[FLOWS[flow][0]].heading)
	return int((takes.approach_time + takes.approach_wind * wind) * visit.distance / rules.approach_distance * SECOND)


func seconds_to_threshold(number: int, now: int) -> float:
	return _flights.seconds_to_threshold(number, now)


## The runway ends that are used now.
func ends_in_use() -> Array:
	return FLOWS[flow]


## Seconds that a way takes if nobody is in the way: from the exit to the gate, or from the beginning of the push to a place in the line.
func seconds_of(choice: Choice, gate: String, place: int) -> float:
	var goes_in: bool = choice.key.begins_with("in")
	var path: TaxiPath = _path_in(gate, choice) if goes_in else _path_out(gate, choice, place)
	return GroundTrip.along(path, rules, 0, minf(path.entry_speed, EXIT_SPEED) if goes_in else 0.0, 0.0, {}).end() / SECOND


## Lets an expected flight begin its approach, once it has a time on the runway and a free way to its gate.
func _try_approach(sim: Sim, visit: Visit) -> void:
	if visit.tries > GIVE_UP:
		visit.tries = 0
		for airline: Airline in airlines:
			var gates: PackedStringArray = _free_gates(airline)
			if airline.name == visit.airline and not gates.is_empty():
				visit.gate = gates[0]
				visit.changes += 1
	var takes: AircraftTimes = times[visit.type_id]
	var lands: int = sim.now + approach_takes(visit)
	var choices: Array[Choice] = []
	for end: String in FLOWS[flow]:
		var use: RunwayUse = runways[end]
		var gap: float = rules.landing_gap if use.queue.is_empty() else rules.landing_gap_mixed
		if last_arrival(use, sim.now) + int(gap * SECOND) <= lands:
			choices.append_array(ways_in(end, visit.gate, visit.type_id))
	var choice: Choice = _next_choice(sim, visit, choices)
	if choice == null:
		return
	var path: TaxiPath = _path_in(visit.gate, choice)
	var trip: GroundTrip = _planner.find(visit.number, path, sim.now, lands + int(takes.roll_time * SECOND), 0, LONGEST[_calm(visit, choices)],
			minf(path.entry_speed, EXIT_SPEED), 0.0, rules.unsure)
	if trip == null:
		return
	visit.runway = choice.end
	visit.trip = trip
	visit.enter(Visit.Phase.APPROACH, sim.now)
	# whoever is cleared to push back meanwhile must not count on the very second
	plan.take(visit.number, trip, sim.now, int(rules.unsure * SECOND))
	_note_who_goes_first(sim, visit)
	_planner.forget(visit.number)
	runways[choice.end].arrivals.append(visit.number)
	sim.schedule(sim.now, FlightModule.LAND, {"number": visit.number, "type": visit.type_id, "paint": visit.paint, "callsign": visit.callsign,
		"runway": choice.end, "distance": visit.distance, "exits": [[choice.exit, trip.first_speed]]})


## Sends an aircraft around when the runway will not be free for it.
func _watch_approach(sim: Sim, visit: Visit) -> void:
	var left: float = _flights.seconds_to_threshold(visit.number, sim.now)
	if left > 0.0 and left <= rules.decision_time and not runways[visit.runway].is_clear(sim.now + int(left * SECOND), visit.number):
		sim.schedule(sim.now, FlightModule.GO_AROUND, {"number": visit.number})


## Moves the plan of an arrival to the time when it leaves the runway, and looks for another one if somebody is in the way then. `spare` seconds
## are kept free around it while that time is still a guess.
func _shift(sim: Sim, visit: Visit, begin: int, speed: float, spare: float) -> void:
	_landed_at = sim.now
	var old: GroundTrip = visit.trip
	var stops: Dictionary[int, float] = {}
	for sample: int in old.stops:
		stops[sample] = old.stops[sample] + (old.begin - begin) / SECOND
	var trip: GroundTrip = GroundTrip.along(old.path, rules, begin, speed, 0.0, stops)
	if plan.clashes(visit.number, trip, sim.now, int(rules.apart * SECOND)):
		var other: GroundTrip = _planner.find(visit.number, old.path, sim.now, begin, 0, LONGEST[1], speed, 0.0)
		if other == null:
			var stand: TaxiNet.Stand = net.stands[visit.gate]
			for way: PackedInt32Array in net.routes(net.start_of(old.path.steps[0]), old.path.from_heading, stand.node, stand.heading, WAYS,
					_is_south(visit.runway)):
				if other == null:
					other = _planner.find(visit.number, _going([], way, old.path.from_heading, stand.heading, visit.gate), sim.now, begin, 0, LONGEST[1],
							speed, 0.0)
		if other == null:
			squeezed += 1
			push_warning("No free way for %s from %s to %s" % [visit.callsign, visit.runway, visit.gate])
		else:
			trip = other
	visit.trip = trip
	plan.take(visit.number, trip, sim.now, int(spare * SECOND))
	_note_who_goes_first(sim, visit)
	_planner.forget(visit.number)


func _dock(sim: Sim, visit: Visit) -> void:
	settle(visit, visit.trip.end())
	visit.next_try = sim.now


## It has stopped at its gate.
func settle(visit: Visit, when: int) -> void:
	visit.enter(Visit.Phase.PARKED, when)
	services.plan(visit, visits, times[visit.type_id].gate_time_least)
	arrived += 1


## The tug begins to push. That is when it shows how late the aircraft is, and when the next one gets the tug.
func note_push(sim: Sim, visit: Visit) -> void:
	visit.cause = services.cause(visit, visit.pushed_at, times[visit.type_id].gate_time_least)
	book.note_push(visit.pushed_at, visit.due_out, visit.cause)
	if services.note_push(visit, visits):
		services.plan_again(visits, sim.now, times, Services.PUSH)


func say_goodbye(sim: Sim, visit: Visit) -> void:
	visits.erase(visit)
	services.note_gone(visit, sim.now)
	departed += 1


## Notes a flight that should have left the gate long ago.
func watch_lateness(sim: Sim, visit: Visit) -> void:
	if visit.is_problem or sim.now < visit.due_out + LogBook.LATE_FROM:
		return
	visit.is_problem = true
	problems.append({"time": sim.now, "number": visit.number, "callsign": visit.callsign, "gate": visit.gate,
		"cause": services.cause(visit, sim.now, times[visit.type_id].gate_time_least)})
	if problems.size() > PROBLEMS_KEPT:
		problems.pop_front()


# Leaving

## Lets an aircraft push back, once there is a place for it in a line and a free way there.
func _try_departure(sim: Sim, visit: Visit) -> void:
	var choices: Array[Choice] = []
	for end: String in FLOWS[flow]:
		var place: int = runways[end].queue.size()
		if place < int(rules.most_waiting):
			choices.append_array(ways_out(visit.gate, end, place))
	var choice: Choice = _next_choice(sim, visit, choices)
	if choice == null:
		return
	var use: RunwayUse = runways[choice.end]
	var place: int = use.queue.size()
	var calm: int = _calm(visit, choices)
	var path: TaxiPath = _path_out(visit.gate, choice, place)
	var earliest: int = sim.now + int(rules.push_notice * SECOND)
	var trip: GroundTrip = _planner.find(visit.number, path, sim.now, earliest, PATIENCE[calm], LONGEST[calm], 0.0, visit.pause)
	if trip == null:
		return
	visit.place = place
	visit.runway = choice.end
	visit.pushed_at = trip.begin
	note_push(sim, visit)
	use.queue.append(visit.number)
	_go(sim, visit, trip, Visit.Phase.TAXI_OUT)


func _go(sim: Sim, visit: Visit, trip: GroundTrip, phase: Visit.Phase) -> void:
	visit.trip = trip
	visit.enter(phase, sim.now)
	plan.take(visit.number, trip, sim.now)
	_note_who_goes_first(sim, visit)
	_planner.forget(visit.number)


## For each stop on its trip: whom it would meet if it did not wait there. The player sees the name.
func _note_who_goes_first(sim: Sim, visit: Visit) -> void:
	visit.gives_way_to = {}
	for sample: int in visit.trip.stops:
		var others: Dictionary[int, float] = visit.trip.stops.duplicate()
		others.erase(sample)
		var onward: GroundTrip = GroundTrip.along(visit.trip.path, rules, visit.trip.begin, visit.trip.first_speed, visit.trip.pause, others)
		var ahead: int = 0
		# an arrival also stops for those who would only come close, because more is kept free around it
		for apart: float in [rules.apart, rules.apart + rules.unsure]:
			if ahead == 0:
				ahead = plan.who_is_ahead(visit.number, onward, onward.path.at[sample], sim.now, int(apart * SECOND))
		var first: Visit = find(ahead)
		if first != null:
			visit.gives_way_to[sample] = first.callsign


## Lets everybody in the line move up, and the first one onto the runway.
func _move_line(sim: Sim, use: RunwayUse) -> void:
	var queue: TaxiNet.Queue = net.queues[use.name]
	for index: int in use.queue.size():
		var visit: Visit = find(use.queue[index])
		if visit.phase == Visit.Phase.TAXI_OUT and visit.trip.is_over(sim.now):
			visit.enter(Visit.Phase.WAITING, sim.now)
		if visit.place > index and sim.now >= visit.next_try and _tries_left > 0:
			_tries_left -= 1
			visit.next_try = sim.now + SOON
			if _lead_on(sim, visit, queue.places[index], queue.headings[index], Visit.Phase.TAXI_OUT):
				visit.place = index
	if use.queue.is_empty():
		return
	var first: Visit = find(use.queue[0])
	if first.place != 0 or sim.now < first.next_try or _tries_left == 0:
		return
	# whoever still rolls toward the line needs the runway later
	var rolls: float = maxf((first.trip.end() - sim.now) / SECOND, 0.0)
	if rolls > ALMOST_THERE:
		return
	if _next_landing(use, sim.now) < sim.now + int((rules.line_up_before + rolls) * SECOND):
		return
	for number: int in use.busy:
		if find(number) != null and find(number).phase >= Visit.Phase.LINE_UP:
			return
	_tries_left -= 1
	first.next_try = sim.now + SOON
	if _lead_on(sim, first, queue.line_up, queue.line_up_heading, Visit.Phase.LINE_UP):
		use.queue.remove_at(0)
		use.busy[first.number] = GroundPlan.FOREVER


## Plans the way from an aircraft's present goal to the next one. If it still rolls, it goes on without a stop.
func _lead_on(sim: Sim, visit: Visit, goal: int, heading: float, phase: Visit.Phase) -> bool:
	var old: TaxiPath = visit.trip.path
	for way: PackedInt32Array in net.routes(net.end_of(old.steps[-1]), old.to_heading, goal, heading, 1, _is_south(visit.runway)):
		var trip: GroundTrip = null
		if visit.trip.is_over(sim.now):
			trip = _planner.find(visit.number, _going(old.last_steps(), way, old.to_heading, heading, ""), sim.now, sim.now, PATIENCE[0], LONGEST[0],
					0.0, 0.0)
		elif old.length - visit.trip.metres_at(sim.now) > STILL_ROLLING:
			trip = GroundTrip.along(_longer(old, way, heading), rules, visit.trip.begin, visit.trip.first_speed, visit.trip.pause, visit.trip.stops)
			if plan.clashes(visit.number, trip, sim.now, int(rules.apart * SECOND)):
				trip = null
		if trip != null:
			_go(sim, visit, trip, phase)
			return true
	return false


func _try_takeoff(sim: Sim, visit: Visit) -> void:
	var use: RunwayUse = runways[visit.runway]
	if not visit.trip.is_over(sim.now) or not use.is_clear(sim.now, visit.number):
		return
	if sim.now < use.last_airborne + int(rules.takeoff_gap * SECOND) or _next_landing(use, sim.now) < sim.now + int(rules.takeoff_before * SECOND):
		return
	var type: AircraftType = _flights.types[visit.type_id]
	var path: TaxiPath = visit.trip.path
	var place: float = _flights.runways[visit.runway].along(path.east[-1], path.north[-1]) - type.wheelbase + type.main_back()
	plan.give_back(visit.number)
	visit.enter(Visit.Phase.TAKEOFF, sim.now)
	use.busy[visit.number] = sim.now + int(times[visit.type_id].takeoff_roll * SECOND)
	sim.schedule(sim.now, FlightModule.TAKE_OFF, {"number": visit.number, "type": visit.type_id, "paint": visit.paint, "callsign": visit.callsign,
		"runway": visit.runway, "place": place})


## Works out the shape of all lines on all ways that flights could ever take, about a second of work, so that no picture has to wait for it later.
## The game comes out the same without it.
func warm_up() -> void:
	var rails: TaxiRails = net.rails(rules)
	var seen: Dictionary[PackedInt32Array, bool] = {}
	for airline: Airline in airlines:
		for gate: String in airline.gates:
			var stand: TaxiNet.Stand = net.stands[gate]
			for end: String in runways:
				for choice: Choice in ways_in(end, gate):
					rails.along(choice.way, _flights.runways[end].heading, stand.heading, [])
				for place: int in int(rules.most_waiting):
					for choice: Choice in ways_out(gate, end, place):
						var heading: float = rails.pushed(stand, choice.side).heading[-1]
						rails.along(choice.way, heading, net.queues[end].headings[place], [])
						_warm_up_line(rails, choice.way, heading, end, place, seen)


## The same for whoever moves up in the line, or onto the runway, before it has stopped at its place.
func _warm_up_line(rails: TaxiRails, way: PackedInt32Array, from_heading: float, end: String, place: int, seen: Dictionary[PackedInt32Array, bool]) -> void:
	# what lies farther back than an aircraft remembers has been worked out with the way itself
	var first: int = way.size()
	var far: float = 0.0
	while first > 0 and far < 2.0 * TaxiRails.REMEMBERS:
		first -= 1
		far += net.way_of(way[first]).length
	var key: PackedInt32Array = way.slice(first)
	key.append(place)
	if seen.has(key):
		return
	seen[key] = true
	var queue: TaxiNet.Queue = net.queues[end]
	for next: int in range(-1, place):
		if next < 0 and place > 0:
			continue
		var heading: float = queue.line_up_heading if next < 0 else queue.headings[next]
		for more: PackedInt32Array in net.routes(queue.places[place], queue.headings[place], queue.line_up if next < 0 else queue.places[next], heading, 1,
				_is_south(end)):
			rails.along(way + more, from_heading, heading, [])
			if next == 0:
				_warm_up_line(rails, way + more, from_heading, end, 0, seen)


## Looks for all ways that flights could ever take. For tools/ops/save_routes.gd.
func find_all_ways() -> void:
	for airline: Airline in airlines:
		for gate: String in airline.gates:
			for end: String in runways:
				ways_in(end, gate)
				for place: int in int(rules.most_waiting):
					ways_out(gate, end, place)


# Working out a path takes a while, so the last ones are kept

func _kept_path(key: String) -> TaxiPath:
	var path: TaxiPath = _paths.get(key)
	if path != null:
		# the one that nobody has asked for longest stands first
		_paths.erase(key)
		_paths[key] = path
	return path


func _keep(key: String, path: TaxiPath) -> TaxiPath:
	if _paths.size() >= PATHS_KEPT:
		for oldest: String in _paths:
			_paths.erase(oldest)
			break
	_paths[key] = path
	return path


func _path_in(gate: String, choice: Choice) -> TaxiPath:
	var path: TaxiPath = _kept_path(choice.key)
	return path if path != null else _keep(choice.key, TaxiPath.going(net, rules, [], choice.way, _flights.runways[choice.end].heading,
			net.stands[gate].heading, gate))


func _path_out(gate: String, choice: Choice, place: int) -> TaxiPath:
	var path: TaxiPath = _kept_path(choice.key)
	return path if path != null else _keep(choice.key, TaxiPath.leaving(net, rules, gate, choice.side, choice.way, net.queues[choice.end].headings[place]))


func _going(behind: PackedInt32Array, way: PackedInt32Array, from_heading: float, to_heading: float, gate: String) -> TaxiPath:
	var key: String = "%s %s %s" % [behind, way, gate]
	var path: TaxiPath = _kept_path(key)
	return path if path != null else _keep(key, TaxiPath.going(net, rules, behind, way, from_heading, to_heading, gate))


func _longer(path: TaxiPath, way: PackedInt32Array, to_heading: float) -> TaxiPath:
	var key: String = "%s %d %s %s" % [path.from_stand, path.from_side, path.steps, way]
	var longer: TaxiPath = _kept_path(key)
	return longer if longer != null else _keep(key, path.longer(way, to_heading))


func save_state() -> Dictionary:
	var all: Array[Dictionary] = []
	for visit: Visit in visits:
		var values: Dictionary = SaveFields.read(visit, Visit.STATE)
		if visit.trip != null:
			values["trip"] = visit.trip.to_dictionary()
		all.append(values)
	var uses: Dictionary = {}
	for end: String in runways:
		uses[end] = SaveFields.read(runways[end], RunwayUse.STATE)
	var sizes: Dictionary = {}
	for pool: String in services.pools:
		sizes[pool] = services.pools[pool].size
	return {"pools": sizes, "visits": all, "runways": uses, "flow": flow, "turning": turning, "arrived": arrived, "departed": departed, "gone_around": gone_around,
		"turned_around": turned_around, "turned_away": turned_away, "squeezed": squeezed, "next_number": _next_number, "next_arrival": next_arrival,
		"landed_at": _landed_at, "owed": _owed.duplicate(), "steady": demand.steady, "problems": problems.duplicate(true),
		"pace": pace, "turn": turn, "quick": SaveFields.read(_quick, QuickTower.STATE), "book": SaveFields.read(book, LogBook.STATE),
		"plan": plan.save_state()}


func load_state(state: Dictionary) -> void:
	visits.clear()
	_published = null
	for values: Dictionary in state["visits"]:
		var visit: Visit = Visit.new()
		var fields: Dictionary = values.duplicate()
		fields.erase("trip")
		SaveFields.write(visit, fields)
		if values.has("trip"):
			visit.trip = GroundTrip.from_dictionary(net, rules, values["trip"] as Dictionary)
		visits.append(visit)
	for end: String in runways:
		SaveFields.write(runways[end], state["runways"][end] as Dictionary)
	flow = state["flow"]
	turning = state["turning"]
	arrived = state["arrived"]
	departed = state["departed"]
	gone_around = state["gone_around"]
	turned_around = state["turned_around"]
	turned_away = state["turned_away"]
	squeezed = state["squeezed"]
	demand.steady = state["steady"]
	services.forget()
	for pool: String in state["pools"]:
		services.pools[pool].size = state["pools"][pool]
	problems.assign(state["problems"] as Array)
	pace = state["pace"]
	turn = state["turn"]
	SaveFields.write(_quick, state["quick"] as Dictionary)
	book = LogBook.new()
	SaveFields.write(book, state["book"] as Dictionary)
	_next_number = state["next_number"]
	next_arrival = state["next_arrival"]
	_landed_at = state["landed_at"]
	_owed.assign(state["owed"] as Dictionary)
	plan.load_state(state["plan"] as Dictionary)
