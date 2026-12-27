class_name TaxiPath
extends RefCounted
## Where an aircraft is when its nose wheel follows lines of the network, sample by sample: how it stands, how fast it may go there, which
## blocks it needs and where it could be told to wait. There are no times in it, so every flight over the same way can use the same one.
##
## A departure from a stand begins with the push: the way from where the push ends to the stand, followed backwards.

## The network is laid out for a 737-800: metres from its nose wheel to the nose and the tail.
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
	path._add_push(net.rails(rules).pushed(net.stands[stand], side))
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
	return clampi(at.bsearch(metres, false) - 1, 0, at.size() - 2)


## East, north and heading so many metres after the start.
func place_at(metres: float) -> Vector3:
	var index: int = sample_at(metres)
	var share: float = clampf((metres - at[index]) / (at[index + 1] - at[index]), 0.0, 1.0)
	return Vector3(lerpf(east[index], east[index + 1], share), lerpf(north[index], north[index + 1], share),
			heading[index] + angle_difference(heading[index], heading[index + 1]) * share)


func _add_push(push: TaxiRails.Piece) -> void:
	at.append_array(push.at)
	east.append_array(push.east)
	north.append_array(push.north)
	heading.append_array(push.heading)
	fastest.append_array(push.fastest)
	pushed = at.size() - 1


func _add_taxi() -> void:
	var begins: PackedFloat64Array = []
	var pieces: Array[TaxiRails.Piece] = _net.rails(_rules).along(steps, from_heading, to_heading, begins)
	var begin: float = at[pushed] if pushed > 0 else 0.0
	for index: int in pieces.size():
		var piece: TaxiRails.Piece = pieces[index]
		var here: float = begin + begins[index]
		# where the tug lets go there is a sample already
		var skipped: int = 1 if pushed > 0 and index == 0 else 0
		for metres: float in piece.at.slice(skipped):
			at.append(here + metres)
		east.append_array(piece.east.slice(skipped))
		north.append_array(piece.north.slice(skipped))
		heading.append_array(piece.heading.slice(skipped))
		fastest.append_array(piece.fastest.slice(skipped))
	length = at[-1]
	if to_stand != "":
		for index: int in range(at.size() - 1, -1, -1):
			if length - at[index] >= _rules.stand_distance:
				break
			fastest[index] = minf(fastest[index], _rules.stand_speed)
	entry_speed = _find_entry_speed()


## The highest speed at the start of the taxi that leaves room to slow down for every turn after it, and for the goal. Turns that are farther
## away than an aircraft needs to stop from full speed do not matter.
func _find_entry_speed() -> float:
	var enough: float = at[pushed] + _rules.taxi_speed ** 2 / (2.0 * _rules.slow_down)
	var last: int = pushed
	while last < at.size() - 1 and at[last] <= enough:
		last += 1
	var most: float = 0.0 if last == at.size() - 1 else fastest[last] ** 2
	for index: int in range(last - 1, pushed - 1, -1):
		most = minf(most + 2.0 * _rules.slow_down * (at[index + 1] - at[index]), fastest[index] ** 2)
	return sqrt(most)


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
	var firsts: Dictionary[int, float] = {}
	var lasts: Dictionary[int, float] = {}
	for index: int in own.size():
		var from: float = own_from[index]
		var until: float = own_until[index]
		firsts[own[index]] = minf(firsts.get(own[index], INF), from)
		lasts[own[index]] = maxf(lasts.get(own[index], -INF), until)
		for block: int in _net.near[own[index]]:
			if firsts.get(block, INF) > from:
				firsts[block] = from
			if lasts.get(block, -INF) < until:
				lasts[block] = until
	zone = PackedInt32Array(firsts.keys())
	zone_from = PackedFloat64Array(firsts.values())
	for block: int in zone:
		zone_until.append(lasts[block])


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
