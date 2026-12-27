class_name QuickTower
extends RefCounted
## Runs the airport while time is skipped: the same flights, gates, services and rules for the runways, but nobody's way over the ground is
## planned. What a way takes without anybody else is known, and how long others hold somebody up is drawn from what the real tower needed,
## see TowerWaits. A few events for each visit take the place of four looks a second.

## What an event is about. Saved games hold these numbers.
enum Step {ARRIVAL, APPROACH, LANDED, DOCKED, LATE, READY, AT_LINE, RUNWAY, AIRBORNE, ROLLS}

const SECOND: float = 1000.0
## Milliseconds from the threshold until the wheels touch, and until somebody may enter the runway behind.
const FLARE: int = 6 * 1000
const STATE: PackedStringArray = ["landings", "serves"]

## By runway end: when those on approach cross the threshold, in milliseconds, the next one first. And when it is looked at again.
var landings: Dictionary = {}
var serves: Dictionary = {}
var waits: TowerWaits

## Seconds that the ways take without anybody else, by the key of the way. Can always be worked out again.
var _ways: Dictionary[String, float] = {}


func _init(errors: PackedStringArray) -> void:
	waits = TowerWaits.load_waits(errors)


## Takes the airport over from the tower that plans every way.
func begin(sim: Sim, ops: OpsModule) -> void:
	landings.clear()
	serves.clear()
	for end: String in ops.runways:
		landings[end] = PackedInt64Array()
		serves[end] = GroundPlan.FOREVER
	for visit: Visit in ops.visits.duplicate():
		var use: RunwayUse = ops.runways.get(visit.runway)
		match visit.phase:
			Visit.Phase.EXPECTED:
				_tell(sim, ops, sim.now, Step.APPROACH, visit.number)
			Visit.Phase.APPROACH:
				_will_land(sim, ops, visit, sim.now + int(ops.seconds_to_threshold(visit.number, sim.now) * SECOND))
			Visit.Phase.ROLLOUT, Visit.Phase.TAXI_IN:
				_tell(sim, ops, maxi(visit.trip.end(), sim.now), Step.DOCKED, visit.number)
			Visit.Phase.PARKED:
				_wait_at_gate(sim, ops, visit)
			Visit.Phase.TAXI_OUT, Visit.Phase.WAITING:
				_tell(sim, ops, maxi(visit.trip.end(), sim.now), Step.AT_LINE, visit.number)
			Visit.Phase.LINE_UP:
				use.last_airborne = maxi(visit.trip.end(), sim.now) + int(ops.times[visit.type_id].takeoff_roll * SECOND)
				_tell(sim, ops, use.last_airborne, Step.AIRBORNE, visit.number)
			Visit.Phase.TAKEOFF:
				# who is in the air already has been counted
				if use.busy.has(visit.number):
					use.last_airborne = maxi(int(use.busy[visit.number]), sim.now)
					_tell(sim, ops, use.last_airborne, Step.AIRBORNE, visit.number)
				else:
					ops.say_goodbye(sim, visit)
		visit.trip = null
	for end: String in ops.runways:
		var use: RunwayUse = ops.runways[end]
		use.arrivals.clear()
		use.busy.clear()
	_tell(sim, ops, maxi(ops.next_arrival, sim.now), Step.ARRIVAL, 0)


## Leaves the airport so that the tower can go on: whoever is on the way is back at the beginning of a way or already at its end. That
## smooths out while the tower runs for some minutes before anybody looks.
func end(sim: Sim, ops: OpsModule) -> void:
	for visit: Visit in ops.visits.duplicate():
		match visit.phase:
			Visit.Phase.APPROACH:
				var takes: AircraftTimes = ops.times[visit.type_id]
				var left: float = (visit.pushed_at - sim.now) / SECOND
				visit.distance = clampf(left / takes.approach_time, 0.0, 1.0) * ops.rules.approach_distance
				visit.enter(Visit.Phase.EXPECTED, sim.now)
				if visit.distance < ops.rules.first_distance:
					ops.book.note_landing(sim.now)
					ops.settle(visit, sim.now)
			Visit.Phase.TAXI_IN:
				ops.settle(visit, sim.now)
			Visit.Phase.TAXI_OUT, Visit.Phase.WAITING, Visit.Phase.LINE_UP, Visit.Phase.TAKEOFF:
				ops.book.note_takeoff(sim.now)
				ops.say_goodbye(sim, visit)
	for end_name: String in ops.runways:
		var use: RunwayUse = ops.runways[end_name]
		use.arrivals.clear()
		use.queue.clear()
		use.busy.clear()
		use.last_airborne = mini(use.last_airborne, sim.now)


func handle(sim: Sim, ops: OpsModule, data: Dictionary) -> void:
	var step: Step = data["step"]
	if step == Step.ARRIVAL:
		var next: Visit = ops.expect_next(sim)
		if next != null:
			_approach(sim, ops, next)
		_tell(sim, ops, ops.next_arrival, Step.ARRIVAL, 0)
		return
	if step == Step.RUNWAY:
		var end_name: String = data["end"]
		if int(serves[end_name]) == sim.now:
			serves[end_name] = GroundPlan.FOREVER
			_serve(sim, ops, end_name)
		return
	var visit: Visit = ops.find(int(data["number"]))
	match step:
		Step.APPROACH:
			_approach(sim, ops, visit)
		Step.LANDED:
			_land(sim, ops, visit)
		Step.DOCKED:
			ops.settle(visit, sim.now)
			_wait_at_gate(sim, ops, visit)
		Step.LATE:
			if visit != null and visit.phase == Visit.Phase.PARKED:
				ops.watch_lateness(sim, visit)
		Step.READY:
			_leave(sim, ops, visit)
		Step.AT_LINE:
			visit.enter(Visit.Phase.WAITING, sim.now)
			_serve(sim, ops, visit.runway)
		Step.ROLLS:
			visit.enter(Visit.Phase.TAKEOFF, sim.now)
		Step.AIRBORNE:
			ops.book.note_takeoff(sim.now)
			ops.say_goodbye(sim, visit)
			_serve(sim, ops, visit.runway)


## Finds a time on a runway, as OpsModule does for a real approach.
func _approach(sim: Sim, ops: OpsModule, visit: Visit) -> void:
	var earliest: int = sim.now + ops.approach_takes(visit)
	var best: OpsModule.Choice = null
	var lands: int = GroundPlan.FOREVER
	for end_name: String in ops.ends_in_use():
		var use: RunwayUse = ops.runways[end_name]
		var gap: float = ops.rules.landing_gap if use.queue.is_empty() else ops.rules.landing_gap_mixed
		var last: int = use.last_landing if landings[end_name].is_empty() else int(landings[end_name][-1])
		var free: int = maxi(earliest, last + int(gap * SECOND))
		for choice: OpsModule.Choice in ops.ways_in(end_name, visit.gate, visit.type_id):
			if free < lands or free == lands and choice.cost < best.cost:
				best = choice
				lands = free
			break
	visit.runway = best.end
	visit.enter(Visit.Phase.APPROACH, sim.now)
	_will_land(sim, ops, visit, lands + int(waits.draw(TowerWaits.APPROACH, moving(ops), _chance(sim)) * SECOND))


func _will_land(sim: Sim, ops: OpsModule, visit: Visit, time: int) -> void:
	var row: PackedInt64Array = landings[visit.runway]
	row.insert(row.bsearch(time), time)
	landings[visit.runway] = row
	# while it is on approach nobody else uses this number
	visit.pushed_at = time
	_tell(sim, ops, time, Step.LANDED, visit.number)


func _land(sim: Sim, ops: OpsModule, visit: Visit) -> void:
	var row: PackedInt64Array = landings[visit.runway]
	row.remove_at(row.bsearch(sim.now))
	landings[visit.runway] = row
	ops.runways[visit.runway].last_landing = sim.now
	ops.book.note_landing(sim.now + FLARE)
	visit.enter(Visit.Phase.TAXI_IN, sim.now)
	var takes: float = ops.times[visit.type_id].roll_time
	for choice: OpsModule.Choice in ops.ways_in(visit.runway, visit.gate, visit.type_id):
		if not _ways.has(choice.key):
			_ways[choice.key] = ops.seconds_of(choice, visit.gate, 0)
		takes += _ways[choice.key]
		break
	takes += waits.draw(TowerWaits.TAXI_IN, moving(ops), _chance(sim))
	_tell(sim, ops, sim.now + int(takes * SECOND), Step.DOCKED, visit.number)
	_serve(sim, ops, visit.runway)


func _wait_at_gate(sim: Sim, ops: OpsModule, visit: Visit) -> void:
	_tell(sim, ops, maxi(visit.ready_at, sim.now), Step.READY, visit.number)
	var late: int = visit.due_out + LogBook.LATE_FROM
	if late >= sim.now and visit.ready_at + int(ops.rules.push_notice * SECOND) >= late:
		_tell(sim, ops, late, Step.LATE, visit.number)


func _leave(sim: Sim, ops: OpsModule, visit: Visit) -> void:
	if sim.now < visit.ready_at:
		# it had to wait for a tug that came home late
		_wait_at_gate(sim, ops, visit)
		return
	var best: OpsModule.Choice = null
	for end_name: String in ops.ends_in_use():
		var place: int = ops.runways[end_name].queue.size()
		if place < int(ops.rules.most_waiting):
			for choice: OpsModule.Choice in ops.ways_out(visit.gate, end_name, place):
				if best == null or choice.cost < best.cost:
					best = choice
	if best == null:
		_tell(sim, ops, sim.now + int(ops.rules.retry * SECOND), Step.READY, visit.number)
		return
	visit.runway = best.end
	# whoever arrives at the line later has moved up by then
	var takes: float = visit.pause
	for choice: OpsModule.Choice in ops.ways_out(visit.gate, best.end, 0):
		if not _ways.has(choice.key):
			_ways[choice.key] = ops.seconds_of(choice, visit.gate, 0)
		takes += _ways[choice.key]
		break
	var traffic: int = moving(ops)
	visit.pushed_at = sim.now + int((ops.rules.push_notice + waits.draw(TowerWaits.PUSH, traffic, _chance(sim))) * SECOND)
	# before it leaves the gate: the reason for a delay depends on when it docked
	ops.note_push(sim, visit)
	ops.runways[best.end].queue.append(visit.number)
	visit.enter(Visit.Phase.TAXI_OUT, sim.now)
	takes += waits.draw(TowerWaits.TAXI_OUT, traffic, _chance(sim))
	_tell(sim, ops, visit.pushed_at + int(takes * SECOND), Step.AT_LINE, visit.number)


## Lets the first one in the line take off as soon as the rules for the runway allow it.
func _serve(sim: Sim, ops: OpsModule, end_name: String) -> void:
	var use: RunwayUse = ops.runways[end_name]
	if use.queue.is_empty():
		return
	var rules: OpsRules = ops.rules
	var visit: Visit = null
	for number: int in use.queue:
		var one: Visit = ops.find(number)
		if one.phase == Visit.Phase.WAITING:
			visit = one
			break
	if visit == null:
		return
	# nobody lines up before the last one is in the air, or right in front of somebody who lands
	var enters: int = maxi(sim.now, use.last_airborne)
	for lands: int in landings[end_name]:
		if enters + int(rules.line_up_before * SECOND) > lands:
			enters = maxi(enters, lands)
	if enters > sim.now:
		if enters < int(serves[end_name]):
			serves[end_name] = enters
			sim.schedule(enters, OpsModule.QUICK, {"turn": ops.turn, "step": Step.RUNWAY, "end": end_name})
		return
	var takes: AircraftTimes = ops.times[visit.type_id]
	var rolls: int = maxi(sim.now + int(rules.line_up_takes * SECOND), use.last_landing + int(takes.roll_time * SECOND))
	rolls = maxi(rolls, use.last_airborne + int(rules.takeoff_gap * SECOND))
	use.last_airborne = rolls + int((takes.takeoff_roll) * SECOND)
	use.queue.remove_at(use.queue.find(visit.number))
	visit.enter(Visit.Phase.LINE_UP, sim.now)
	_tell(sim, ops, rolls, Step.ROLLS, visit.number)
	_tell(sim, ops, use.last_airborne, Step.AIRBORNE, visit.number)


## How many aircraft are on their way over the ground.
static func moving(ops: OpsModule) -> int:
	var count: int = 0
	for visit: Visit in ops.visits:
		if visit.phase != Visit.Phase.EXPECTED and visit.phase != Visit.Phase.PARKED and visit.phase != Visit.Phase.TAKEOFF:
			count += 1
	return count


## A stream of its own, so that a skipped day brings the same flights as one that is watched.
static func _chance(sim: Sim) -> RandomNumberGenerator:
	return sim.random.stream(&"quick")


static func _tell(sim: Sim, ops: OpsModule, time: int, step: Step, number: int) -> void:
	sim.schedule(time, OpsModule.QUICK, {"turn": ops.turn, "step": step, "number": number})
