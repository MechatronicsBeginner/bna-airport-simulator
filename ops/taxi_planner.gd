class_name TaxiPlanner
extends RefCounted
## Finds when an aircraft may set off on a path and where it must wait, so that it meets nobody who already has a plan.
##
## Delays are counted in steps of a few seconds. For every stretch between two places to wait it finds the delays with which the aircraft
## would meet somebody, and then the cheapest way through what is left. Planning a whole trip at once is what rules out jams: nobody ever
## moves into a place that they cannot leave.

## Milliseconds.
const STEP: int = 5000
const SECOND: float = 1000.0
## The search takes stops as sudden. Where a real trip then comes too close to somebody, it searches again with gaps this much wider.
const TRIES: int = 3
const WIDER: int = 10000

var _rules: OpsRules
var _plan: GroundPlan
## Trips without anybody else of those who ask again and again, by number and path.
var _bases: Dictionary[int, Dictionary] = {}


func _init(rules: OpsRules, plan: GroundPlan) -> void:
	_rules = rules
	_plan = plan


## The best trip on this path, or null. It begins at `earliest`, or up to `patience` milliseconds later, and takes at most `longest` milliseconds
## more than without anybody else. An aircraft that already rolls has no patience. `pause` is what it needs after a push, and `more` how much
## it keeps away from others on top of the rule, both in seconds.
func find(number: int, path: TaxiPath, now: int, earliest: int, patience: int, longest: int, first_speed: float, pause: float,
		more: float = 0.0) -> GroundTrip:
	var bases: Dictionary = _bases.get_or_add(number, {})
	var base: GroundTrip = bases.get(path)
	if base == null or base.first_speed != first_speed or base.pause != pause:
		base = GroundTrip.along(path, _rules, earliest, first_speed, pause, {})
		bases[path] = base
	base = base.moved_to(earliest)
	var apart: int = int((_rules.apart + more) * SECOND)
	if not _plan.clashes(number, base, now, apart):
		return base
	for turn: int in TRIES:
		var found: GroundTrip = _search(number, base, now, patience, longest, apart + WIDER * turn)
		if found == null or not _plan.clashes(number, found, now, apart):
			return found
	return null


## To be called once somebody has a trip.
func forget(number: int) -> void:
	_bases.erase(number)


func _search(number: int, base: GroundTrip, now: int, patience: int, longest: int, apart: int) -> GroundTrip:
	var path: TaxiPath = base.path
	var stages: int = path.holds.size() + 1
	var count: int = longest / STEP + 1
	var hold_metres: PackedFloat64Array = []
	var hold_time: PackedInt64Array = []
	for sample: int in path.holds:
		hold_metres.append(path.at[sample])
		hold_time.append(base.time_at(path.at[sample]))
	# for each stage the changes of how many others stand in the way, by delay, and for each hold the longest delay after it, by the delay before
	var closed: Array[PackedInt32Array] = []
	var most: Array[PackedInt64Array] = []
	for stage: int in stages:
		var row: PackedInt32Array = []
		row.resize(count + 1)
		closed.append(row)
		var limits: PackedInt64Array = []
		limits.resize(count)
		limits.fill(GroundPlan.FOREVER)
		most.append(limits)
	for index: int in path.own.size():
		var row: PackedInt64Array = _plan.of_block(path.own[index])
		if row.is_empty():
			continue
		var held: bool = path.own_from[index] == -INF
		var first: int = base.takes(path.own_from[index], now)
		var last: int = base.leaves(path.own_until[index])
		var from_stage: int = 0 if held else hold_metres.bsearch(path.own_from[index])
		var to_stage: int = hold_metres.bsearch(path.own_until[index])
		for at: int in range(0, row.size(), 3):
			if row[at + 2] == number:
				continue
			var over: int = row[at] - apart
			var free: int = row[at + 1] + apart
			# with which delays it would come before the other one has gone
			var early: int = _early(first, free, held, count)
			var began: int = first
			for stage: int in range(from_stage, to_stage):
				if early >= 0:
					most[stage][early] = mini(most[stage][early], over - hold_time[stage])
				began = hold_time[stage]
				early = _early(began, free, false, count)
			var late: int = maxi(floori(float(over - last) / STEP) + 1, 0)
			if late <= early:
				closed[to_stage][late] += 1
				closed[to_stage][early + 1] -= 1
	return _cheapest(base, patience, count, closed, most, hold_time)


## The longest delay, in steps, with which something that begins at `first` still begins before `free`. -1 when none does.
static func _early(first: int, free: int, held: bool, count: int) -> int:
	if held:
		return count - 1 if first < free else -1
	return clampi(ceili(float(free - first) / STEP) - 1, -1, count - 1)


func _cheapest(base: GroundTrip, patience: int, count: int, closed: Array[PackedInt32Array], most: Array[PackedInt64Array],
		hold_time: PackedInt64Array) -> GroundTrip:
	var stages: int = closed.size()
	var costs: PackedFloat64Array = []
	costs.resize(count)
	costs.fill(INF)
	var others: int = 0
	for delay: int in mini(patience / STEP, count - 1) + 1:
		others += closed[0][delay]
		if others == 0:
			costs[delay] = delay * STEP / SECOND
	var came: Array[PackedInt32Array] = []
	for stage: int in range(1, stages):
		var speed: float = base.speed_at(base.path.holds[stage - 1])
		var shortest: int = maxi(ceili(speed * (0.5 / _rules.slow_down + 0.5 / _rules.speed_up) * SECOND / STEP), 1)
		# a limit for one delay holds for all shorter ones too
		var limits: PackedInt64Array = most[stage - 1]
		for delay: int in range(count - 2, -1, -1):
			limits[delay] = mini(limits[delay], limits[delay + 1])
		var next: PackedFloat64Array = []
		next.resize(count)
		next.fill(INF)
		var from: PackedInt32Array = []
		from.resize(count)
		# those who could wait here, the cheapest first. Limits grow with the delay, so whoever came first must also go on first
		var waiting: PackedInt32Array = []
		var head: int = 0
		others = 0
		for delay: int in count:
			others += closed[stage][delay]
			var before: int = delay - shortest
			if before >= 0 and costs[before] < INF:
				while waiting.size() > head and costs[waiting[-1]] + (before - waiting[-1]) * STEP / SECOND >= costs[before]:
					waiting.remove_at(waiting.size() - 1)
				waiting.append(before)
			while head < waiting.size() and limits[waiting[head]] < delay * STEP:
				head += 1
			if others > 0:
				continue
			if costs[delay] < INF and limits[delay] >= delay * STEP:
				next[delay] = costs[delay]
				from[delay] = delay
			if head < waiting.size():
				var cost: float = costs[waiting[head]] + (delay - waiting[head]) * STEP / SECOND + _rules.stop_cost
				if cost < next[delay]:
					next[delay] = cost
					from[delay] = waiting[head]
		came.append(from)
		costs = next
	var best: int = 0
	for delay: int in count:
		if costs[delay] < costs[best]:
			best = delay
	if costs[best] == INF:
		return null
	var delays: PackedInt32Array = [best]
	for stage: int in range(stages - 2, -1, -1):
		best = came[stage][best]
		delays.insert(0, best)
	var stops: Dictionary[int, float] = {}
	for stage: int in range(1, stages):
		if delays[stage] > delays[stage - 1]:
			var sample: int = base.path.holds[stage - 1]
			var speeding_up: float = base.speed_at(sample) * 0.5 / _rules.speed_up
			stops[sample] = (hold_time[stage - 1] - base.begin + (delays[stage] - delays[0]) * STEP) / SECOND - speeding_up
	return GroundTrip.along(base.path, _rules, base.begin + delays[0] * STEP, base.first_speed, base.pause, stops)
