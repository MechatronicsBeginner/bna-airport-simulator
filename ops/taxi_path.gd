class_name TaxiPath
extends RefCounted
## Where an aircraft is when its nose wheel follows lines of the network, sample by sample: how it stands, how fast it may go there, which
## blocks it needs and where it could be told to wait. There are no times in it, so every flight over the same way can use the same one.
##
## A departure from a stand begins with the push: the way from where the push ends to the stand, followed backwards.

## Metres between two samples; only the last piece of a way is a little shorter or longer, so a way that leads on farther begins with the
## same samples. Lines are followed twice as fine and smoothed over so many of the finer pieces to each side.
const SAMPLE: float = 2.0
const FINE: int = 2
const SMOOTHED: int = 8
const SMOOTHINGS: int = 2
## Metres in which the last small error of the heading goes away.
const SETTLED: float = 20.0
## The network is laid out for a 737-800: metres from its nose wheel to the main wheels, the nose and the tail.
const WHEELBASE: float = 15.6
const NOSE: float = 4.2
const TAIL: float = 35.3

var steps: PackedInt32Array = []
## The steps under the tail at the start, and the headings asked for at the start and at the goal. NAN: as the way leads.
var behind: PackedInt32Array = []
var from_heading: float = NAN
var to_heading: float = NAN
## The stand it leaves from and which of its sides, and the stand it goes to. Empty for others.
var from_stand: String = ""
var from_side: int = 0
var to_stand: String = ""

## By sample: metres since the start, the nose wheel's place, the aircraft's heading, and the highest speed.
var at: PackedFloat64Array = []
var east: PackedFloat64Array = []
var north: PackedFloat64Array = []
var heading: PackedFloat64Array = []
var fastest: PackedFloat64Array = []
## The sample where the tug lets go. 0 when nobody pushes.
var pushed: int = 0
## Metres.
var length: float = 0.0
## The blocks it rolls over, each from and until so many metres after the start. -INF: it stands there already. INF: it stays there.
var own: PackedInt32Array = []
var own_from: PackedFloat64Array = []
var own_until: PackedFloat64Array = []
## The blocks that nobody else may use because of that: its own and those near them.
var zone: PackedInt32Array = []
var zone_from: PackedFloat64Array = []
var zone_until: PackedFloat64Array = []
## Samples where it could wait.
var holds: PackedInt32Array = []
## Metres after the start at which the tail has left the runway it came from. 0 for others.
var off_runway: float = 0.0
## The highest speed at the start that leaves room to slow down for the first turn, m/s.
var entry_speed: float = 0.0

var _net: TaxiNet
var _rules: OpsRules


## From a stand's `side` to wherever the steps lead. They begin where the push ends.
static func leaving(net: TaxiNet, rules: OpsRules, stand: String, side: int, p_steps: PackedInt32Array, p_to_heading: float) -> TaxiPath:
	var path: TaxiPath = TaxiPath.new()
	path._net = net
	path._rules = rules
	path.from_stand = stand
	path.from_side = side
	path.steps = p_steps
	path.to_heading = p_to_heading
	var swing: TaxiNet.Swing = net.stands[stand].sides[side]
	for step: int in swing.tail:
		path.behind.insert(0, -step)
	path._add_push(swing.push, net.stands[stand].heading)
	path.from_heading = path.heading[path.pushed]
	path._add_taxi()
	path._find_blocks(swing)
	path._find_holds()
	return path


## From a runway exit or a place in a line. `p_behind` are the steps that lead to its start, for the blocks under the tail.
static func going(net: TaxiNet, rules: OpsRules, p_behind: PackedInt32Array, p_steps: PackedInt32Array, p_from_heading: float,
		p_to_heading: float, stand: String = "") -> TaxiPath:
	var path: TaxiPath = TaxiPath.new()
	path._net = net
	path._rules = rules
	path.behind = p_behind
	path.steps = p_steps
	path.from_heading = p_from_heading
	path.to_heading = p_to_heading
	path.to_stand = stand
	path._add_taxi()
	var swing: TaxiNet.Swing = null
	if stand != "":
		for each: TaxiNet.Swing in net.stands[stand].sides:
			if each.step == p_steps[-1]:
				swing = each
	path._find_blocks(swing)
	path._find_runway()
	path._find_holds()
	return path


## The same path, but it leads on over more steps. Up to shortly before the old goal nothing changes.
func longer(more: PackedInt32Array, p_to_heading: float) -> TaxiPath:
	var all: PackedInt32Array = steps + more
	if from_stand != "":
		return leaving(_net, _rules, from_stand, from_side, all, p_to_heading)
	return going(_net, _rules, behind, all, from_heading, p_to_heading)


## The last steps, as many as lie under an aircraft that stands at the goal.
func last_steps() -> PackedInt32Array:
	var out: PackedInt32Array = []
	var far: float = 0.0
	for index: int in range(steps.size() - 1, -1, -1):
		out.insert(0, steps[index])
		far += _net.way_of(steps[index]).length
		if far > TAIL:
			break
	return out


func to_dictionary() -> Dictionary:
	return {"from_stand": from_stand, "from_side": from_side, "steps": steps, "behind": behind, "from_heading": from_heading,
		"to_heading": to_heading, "to_stand": to_stand}


static func from_dictionary(net: TaxiNet, rules: OpsRules, values: Dictionary) -> TaxiPath:
	var p_steps: PackedInt32Array = PackedInt32Array(values["steps"])
	if values["from_stand"] != "":
		return leaving(net, rules, str(values["from_stand"]), int(values["from_side"]), p_steps, float(values["to_heading"]))
	return going(net, rules, PackedInt32Array(values["behind"]), p_steps, float(values["from_heading"]), float(values["to_heading"]),
			str(values["to_stand"]))


## The last sample at or before so many metres after the start, never the very last one.
func sample_at(metres: float) -> int:
	var index: int = clampi(int(metres / SAMPLE), 0, at.size() - 2)
	while index > 0 and at[index] > metres:
		index -= 1
	while index < at.size() - 2 and at[index + 1] <= metres:
		index += 1
	return index


func _add_push(push: PackedInt32Array, stand_heading: float) -> void:
	var rail: Array[PackedFloat64Array] = _rail(push, NAN, stand_heading)
	var last: int = rail[0].size() - 1
	for index: int in range(last, -1, -FINE):
		at.append(rail[3][last] - rail[3][index])
		east.append(rail[0][index])
		north.append(rail[1][index])
		heading.append(rail[2][index])
		fastest.append(_rules.tug_speed)
	pushed = at.size() - 1


func _add_taxi() -> void:
	var rail: Array[PackedFloat64Array] = _rail(steps, from_heading, to_heading)
	var begin: float = 0.0 if at.is_empty() else at[pushed]
	var last: int = rail[0].size() - 1
	var way: int = 0
	var way_end: float = _net.way_of(steps[0]).length
	for index: int in range(FINE if pushed > 0 else 0, last + 1, FINE):
		var here: float = rail[3][index]
		while here > way_end and way < steps.size() - 1:
			way += 1
			way_end += _net.way_of(steps[way]).length
		at.append(begin + here)
		east.append(rail[0][index])
		north.append(rail[1][index])
		heading.append(rail[2][index])
		fastest.append(_speed_on(_net.way_of(steps[way]), rail, index))
	length = at[-1]
	if to_stand != "":
		for index: int in at.size():
			if length - at[index] < _rules.stand_distance:
				fastest[index] = minf(fastest[index], _rules.stand_speed)
	var most: float = 0.0
	for index: int in range(at.size() - 2, pushed - 1, -1):
		most = minf(most + 2.0 * _rules.slow_down * (at[index + 1] - at[index]), fastest[index] ** 2)
	entry_speed = sqrt(most)


## The highest speed at one point of a rail: that of the way, or less in a turn.
func _speed_on(way: TaxiNet.Way, rail: Array[PackedFloat64Array], index: int) -> float:
	var most: float = _rules.lane_speed if way.kind == TaxiNet.Kind.STAND or way.is_lane else _rules.taxi_speed
	var before: int = maxi(index - FINE, 0)
	var after: int = mini(index + FINE, rail[0].size() - 1)
	if before == index or after == index:
		return most
	var turned: float = absf(angle_difference(atan2(rail[0][index] - rail[0][before], rail[1][index] - rail[1][before]),
			atan2(rail[0][after] - rail[0][index], rail[1][after] - rail[1][index])))
	var bend: float = turned / (rail[3][index] - rail[3][before])
	return most if bend * most * most < _rules.turn_push else maxf(sqrt(_rules.turn_push / bend), _rules.turn_speed)


## The path of the nose wheel along these steps: east, north, the heading of the aircraft and the metres since the start of every point.
## The main wheels are drawn along behind, so the heading follows from the path.
func _rail(p_steps: PackedInt32Array, first_heading: float, last_heading: float) -> Array[PackedFloat64Array]:
	var line_east: PackedFloat64Array = []
	var line_north: PackedFloat64Array = []
	for step: int in p_steps:
		var way: TaxiNet.Way = _net.way_of(step)
		var size: int = way.east.size()
		for index: int in range(0 if line_east.is_empty() else 1, size):
			var from: int = index if step > 0 else size - 1 - index
			line_east.append(way.east[from])
			line_north.append(way.north[from])
	var total: float = _net.length_of(p_steps)
	var pieces: int = maxi(roundi(total / SAMPLE), 1)
	var odd: float = total - (pieces - 1) * SAMPLE
	var count: int = pieces * FINE + 1
	var e: PackedFloat64Array = []
	var n: PackedFloat64Array = []
	var far: PackedFloat64Array = []
	e.resize(count)
	n.resize(count)
	far.resize(count)
	var corner: int = 0
	var passed: float = 0.0
	var piece: float = _between(line_east, line_north, 0)
	for index: int in count:
		var even: int = mini(index, count - 1 - FINE)
		far[index] = (even * SAMPLE + (index - even) * odd) / FINE
		while far[index] > passed + piece and corner < line_east.size() - 2:
			passed += piece
			corner += 1
			piece = _between(line_east, line_north, corner)
		var share: float = clampf((far[index] - passed) / piece, 0.0, 1.0)
		e[index] = lerpf(line_east[corner], line_east[corner + 1], share)
		n[index] = lerpf(line_north[corner], line_north[corner + 1], share)
	for _round: int in SMOOTHINGS:
		e = _smooth(e)
		n = _smooth(n)
	var turns: PackedFloat64Array = []
	turns.resize(count)
	var ahead: int = mini(FINE, count - 1)
	var now: float = atan2(e[ahead] - e[0], n[ahead] - n[0]) if is_nan(first_heading) else first_heading
	turns[0] = now
	for index: int in range(1, count):
		now += ((e[index] - e[index - 1]) * cos(now) - (n[index] - n[index - 1]) * sin(now)) / WHEELBASE
		turns[index] = now
	if not is_nan(last_heading):
		var missing: float = angle_difference(now, last_heading)
		for index: int in count:
			turns[index] += missing * smoothstep(total - SETTLED, total, far[index])
	return [e, n, turns, far]


## The mean of each point and its neighbours, of fewer near the ends so that those stay where they are.
static func _smooth(values: PackedFloat64Array) -> PackedFloat64Array:
	var count: int = values.size()
	var sums: PackedFloat64Array = [0.0]
	sums.resize(count + 1)
	for index: int in count:
		sums[index + 1] = sums[index] + values[index]
	var out: PackedFloat64Array = []
	out.resize(count)
	for index: int in count:
		var half: int = mini(mini(index, count - 1 - index), SMOOTHED)
		out[index] = (sums[index + half + 1] - sums[index - half]) / (2 * half + 1)
	return out


static func _between(line_east: PackedFloat64Array, line_north: PackedFloat64Array, index: int) -> float:
	return maxf(sqrt((line_east[index + 1] - line_east[index]) ** 2 + (line_north[index + 1] - line_north[index]) ** 2), 1.0e-6)


## All blocks it needs. The nose reaches a block before the nose wheel does, and the tail leaves it long after.
func _find_blocks(swing: TaxiNet.Swing) -> void:
	var begin: float = at[pushed]
	var goes: Dictionary[int, bool] = {}
	_add_blocks(behind, begin - _net.length_of(behind), goes)
	_add_blocks(steps, begin, goes)
	for index: int in own.size():
		if pushed == 0 and own_from[index] <= 0.0:
			own_from[index] = -INF
		elif own_until[index] <= begin + TAIL:
			# the tail comes over it while the tug still pushes
			own_from[index] = 0.0
	if pushed > 0:
		var push: PackedInt32Array = _net.stands[from_stand].sides[from_side].push
		for step: int in push:
			for block: int in _net.way_of(step).blocks:
				if goes.has(block):
					own_from[own.find(block)] = 0.0
				else:
					_add_own(block, 0.0, begin)
		_add_own(_net.block_of_stand(from_stand), -INF, begin)
		for other: String in swing.empty:
			_add_own(_net.block_of_stand(other), 0.0, begin)
	if to_stand != "":
		# once it is parked, it holds its gate and no taxiway
		for index: int in own.size():
			own_until[index] = minf(own_until[index], length)
		var turns_in: float = length - _net.way_of(steps[-1]).length - NOSE
		_add_own(_net.block_of_stand(to_stand), turns_in, INF)
		for other: String in swing.empty:
			_add_own(_net.block_of_stand(other), turns_in, length)
	else:
		for index: int in own.size():
			if own_until[index] > length:
				own_until[index] = INF
	var places: Dictionary[int, int] = {}
	for index: int in own.size():
		var blocks: PackedInt32Array = [own[index]]
		blocks.append_array(_net.near[own[index]])
		for block: int in blocks:
			if places.has(block):
				zone_from[places[block]] = minf(zone_from[places[block]], own_from[index])
				zone_until[places[block]] = maxf(zone_until[places[block]], own_until[index])
			else:
				places[block] = zone.size()
				zone.append(block)
				zone_from.append(own_from[index])
				zone_until.append(own_until[index])


func _add_blocks(p_steps: PackedInt32Array, begin: float, goes: Dictionary[int, bool]) -> void:
	for step: int in p_steps:
		var way: TaxiNet.Way = _net.way_of(step)
		var blocks: PackedInt32Array = way.blocks.duplicate()
		if step < 0:
			blocks.reverse()
		for block: int in blocks:
			var first: float = begin + (_net.block_begin[block] if step > 0 else way.length - _net.block_end[block])
			var last: float = begin + (_net.block_end[block] if step > 0 else way.length - _net.block_begin[block])
			if last + TAIL <= at[pushed]:
				continue
			if goes.has(block):
				own_until[own.find(block)] = maxf(own_until[own.find(block)], last + TAIL)
				continue
			goes[block] = true
			_add_own(block, maxf(first - NOSE, 0.0), last + TAIL)
		begin += way.length


func _add_own(block: int, from: float, until: float) -> void:
	own.append(block)
	own_from.append(from)
	own_until.append(until)


## Where the tail leaves the runway that the path begins on.
func _find_runway() -> void:
	if _net.runway_gap(east[0], north[0]) > 1.0:
		return
	for index: int in at.size():
		if _tail_gap(index) >= TaxiNet.HOLD_LINE:
			off_runway = at[index]
			return
	off_runway = length


func _tail_gap(index: int) -> float:
	return _net.runway_gap(east[index] - sin(heading[index]) * TAIL, north[index] - cos(heading[index]) * TAIL)


## Places to wait lie before the pieces where other ways come near for the first time, clear of the runways, and not too close together.
func _find_holds() -> void:
	var seen: Dictionary[int, bool] = {}
	var last: float = at[pushed]
	for index: int in own.size():
		var fresh: bool = false
		for block: int in _net.near[own[index]]:
			if not seen.has(block):
				fresh = true
				seen[block] = true
		var place: float = own_from[index] - _rules.hold_gap
		var gap: float = place - last
		if gap < _rules.hold_every or place > length - _rules.hold_every / 2.0 or gap < _rules.hold_at_least_every and not fresh:
			continue
		var sample: int = sample_at(place)
		var nose_east: float = east[sample] + sin(heading[sample]) * NOSE
		var nose_north: float = north[sample] + cos(heading[sample]) * NOSE
		if _net.runway_gap(nose_east, nose_north) < TaxiNet.HOLD_LINE or _tail_gap(sample) < TaxiNet.HOLD_LINE:
			continue
		holds.append(sample)
		last = at[sample]
