class_name TaxiRails
extends RefCounted
## The path of the nose wheel over the lines of the network, in pieces that all trips over the same lines share.
##
## Where an aircraft is on a line, how it stands there and how fast it may go depends only on the lines shortly before and after, not on the
## whole way. So each line is worked out once for each surrounding, and a new way of three kilometres is put together from pieces that are known
## already. What a piece looks like never depends on who asked first, so a loaded game gets the same ones.

## Metres between two samples where aircraft turn or are pushed, and the most between two on a straight line.
const SAMPLE: float = 2.0
const APART_MOST: float = 8.0
## Lines are followed twice as fine and smoothed over so many of the finer pieces to each side.
const FINE: int = 2
const SMOOTHED: int = 8
const SMOOTHINGS: int = 2
## Metres in which the last small error of the heading goes away.
const SETTLED: float = 20.0
## Metres from the nose wheel to the main wheels. The network is laid out for a 737-800.
const WHEELBASE: float = 15.6
## The aircraft's heading forgets what lies farther back than this, in metres: e to the power of -120/15.6 is less than a thousandth.
const REMEMBERS: float = 120.0
## Metres before and after a piece that its smoothing and its turns look at.
const LOOKS: float = 20.0
## A line shorter than this, in metres, gets no sample of its own.
const TINY: float = 1.0
## How far samples that are left out may lie from the line between their neighbours: metres to the side, and radians.
const STRAIGHT: float = 0.01
const STEADY: float = 0.002
## Headings count as the same up to this many parts of a radian.
const HEADING_PARTS: float = 1.0e6
## No heading is asked for at this end of the way, and this is no end of the way.
const NO_HEADING: int = 1 << 30
const NOT_AN_END: int = NO_HEADING + 1


## Samples in order, the first one where the piece begins: metres since then, place, heading, and the highest speed.
class Piece:
	extends RefCounted
	var at: PackedFloat64Array = []
	var east: PackedFloat64Array = []
	var north: PackedFloat64Array = []
	var heading: PackedFloat64Array = []
	var fastest: PackedFloat64Array = []


var _net: TaxiNet
var _rules: OpsRules
var _pieces: Dictionary[PackedInt32Array, Piece] = {}
var _pushes: Dictionary[String, Piece] = {}
var _lengths: PackedFloat64Array = []


func _init(net: TaxiNet, rules: OpsRules) -> void:
	_net = net
	_rules = rules
	for way: TaxiNet.Way in net.ways:
		_lengths.append(way.length)


func is_for(rules: OpsRules) -> bool:
	return _rules == rules


func size() -> int:
	return _pieces.size()


## The pieces of a way in order. Each begins so many metres after its start as `begins` says afterwards; both headings may be NAN.
func along(steps: PackedInt32Array, from_heading: float, to_heading: float, begins: PackedFloat64Array) -> Array[Piece]:
	var count: int = steps.size()
	var from: PackedFloat64Array = [0.0]
	from.resize(count + 1)
	for index: int in count:
		from[index + 1] = from[index] + _lengths[absi(steps[index]) - 1]
	var total: float = from[count]
	# the first and the last piece hold as many lines as the ends of the way have an influence on
	var first: int = 1
	while first < count and from[first] < LOOKS:
		first += 1
	var last: int = count - 1
	while last > 0 and total - from[last] < LOOKS:
		last -= 1
	var start_mark: int = _mark_of(from_heading)
	var end_mark: int = _mark_of(to_heading)
	var out: Array[Piece] = []
	if last < first:
		out.append(_piece(steps, 0, count, 0, count, start_mark, end_mark))
		begins.append(0.0)
		return out
	var before: int = 0
	var after: int = first
	var index: int = 0
	while index < count:
		var until: int = first if index == 0 else (count if index == last else index + 1)
		if until < count and from[until] - from[index] < TINY:
			index = until
			continue
		while before < index and from[index] - from[before + 1] >= REMEMBERS:
			before += 1
		after = maxi(after, until)
		while after < count and from[after] - from[until] < LOOKS:
			after += 1
		# whoever comes near an end of the way sees that it is one
		out.append(_piece(steps, index, until, before, after, start_mark if before == 0 else NOT_AN_END, end_mark if until == count else NOT_AN_END))
		begins.append(from[index])
		index = until
	return out


## The way of an aircraft that a tug pushes back out of a stand: the way into it from where the push ends, followed backwards.
func pushed(stand: TaxiNet.Stand, side: int) -> Piece:
	var key: String = "%s %d" % [stand.name, side]
	if _pushes.has(key):
		return _pushes[key]
	var push: PackedInt32Array = stand.sides[side].push
	var total: float = _net.length_of(push)
	var there: Piece = _make(push, 0.0, total, total, true, true, NAN, stand.heading, false)
	var back: Piece = Piece.new()
	for index: int in range(there.at.size() - 1, -1, -1):
		back.at.append(there.at[-1] - there.at[index])
		back.east.append(there.east[index])
		back.north.append(there.north[index])
		back.heading.append(there.heading[index])
		back.fastest.append(_rules.tug_speed)
	_pushes[key] = back
	return back


static func _mark_of(heading: float) -> int:
	return NO_HEADING if is_nan(heading) else roundi(wrapf(heading, -PI, PI) * HEADING_PARTS)


static func _heading_of(mark: int) -> float:
	return NAN if mark >= NO_HEADING else mark / HEADING_PARTS


func _piece(steps: PackedInt32Array, index: int, until: int, before: int, after: int, start_mark: int,
		end_mark: int) -> Piece:
	var key: PackedInt32Array = steps.slice(before, after)
	key.append(index - before)
	key.append(until - before)
	key.append(start_mark)
	key.append(end_mark)
	var known: Piece = _pieces.get(key)
	if known != null:
		return known
	# measured from its own first line and with the rounded headings, or the last digits would depend on who asked for it first
	var here: PackedInt32Array = steps.slice(before, after)
	var made: Piece = _make(here, _net.length_of(here.slice(0, index - before)), _net.length_of(here.slice(0, until - before)), _net.length_of(here),
			index == before, until == steps.size(), _heading_of(start_mark), _heading_of(end_mark))
	_pieces[key] = made
	return made


## Works out the piece from `begin` to `end`, in metres along some lines that are `total` metres long. `is_first` and `is_last` say whether it
## begins and ends with these lines, because the way itself does.
func _make(steps: PackedInt32Array, begin: float, end: float, total: float, is_first: bool, is_last: bool, first_heading: float,
		last_heading: float, may_thin: bool = true) -> Piece:
	var line_east: PackedFloat64Array = []
	var line_north: PackedFloat64Array = []
	var way_ends: PackedFloat64Array = []
	var highest: PackedFloat64Array = []
	for step: int in steps:
		var way: TaxiNet.Way = _net.way_of(step)
		var size: int = way.east.size()
		for index: int in range(0 if line_east.is_empty() else 1, size):
			var from: int = index if step > 0 else size - 1 - index
			line_east.append(way.east[from])
			line_north.append(way.north[from])
		way_ends.append(way.length + (0.0 if way_ends.is_empty() else way_ends[-1]))
		highest.append(_rules.lane_speed if way.kind == TaxiNet.Kind.STAND or way.is_lane else _rules.taxi_speed)
	# the finer points lie so that one of them is where the piece begins, and another one where the way ends
	var fine: float = SAMPLE / FINE
	var lead: int = int(begin / fine)
	var far: PackedFloat64Array = []
	if is_last:
		var pieces: int = maxi(roundi((total - begin) / SAMPLE), 1)
		var odd: float = total - begin - (pieces - 1) * SAMPLE
		for index: int in range(-lead, (pieces - 1) * FINE + 1):
			far.append(begin + index * fine)
		for index: int in range(1, FINE + 1):
			far.append(begin + (pieces - 1) * SAMPLE + index * odd / FINE)
	else:
		for index: int in range(-lead, int((total - begin) / fine) + 1):
			far.append(begin + index * fine)
	var count: int = far.size()
	var e: PackedFloat64Array = []
	var n: PackedFloat64Array = []
	e.resize(count)
	n.resize(count)
	var corner: int = 0
	var passed: float = 0.0
	var piece: float = _between(line_east, line_north, 0)
	for index: int in count:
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
	var out: Piece = Piece.new()
	var way: int = 0
	for index: int in range(lead, count, FINE):
		# where the next piece begins it has a sample of its own
		if not is_last and index > lead and far[index] > end - TINY:
			break
		while far[index] > way_ends[way] and way < steps.size() - 1:
			way += 1
		out.at.append(far[index] - begin)
		out.east.append(e[index])
		out.north.append(n[index])
		out.heading.append(turns[index])
		out.fastest.append(_speed_at(highest[way], e, n, far, index, 0 if is_first else -1))
	return _thinned(out) if may_thin else out


## The highest speed at one point: that of the way, or less in a turn. At both ends of a way nobody can say how it bends.
func _speed_at(most: float, e: PackedFloat64Array, n: PackedFloat64Array, far: PackedFloat64Array, index: int, no_turn: int) -> float:
	var before: int = maxi(index - FINE, 0)
	var after: int = mini(index + FINE, e.size() - 1)
	if index == no_turn or before == index or after == index:
		return most
	var turned: float = absf(angle_difference(atan2(e[index] - e[before], n[index] - n[before]), atan2(e[after] - e[index], n[after] - n[index])))
	var bend: float = turned / (far[index] - far[before])
	return most if bend * most * most < _rules.turn_push else maxf(sqrt(_rules.turn_push / bend), _rules.turn_speed)


## Leaves out samples between which nothing changes.
static func _thinned(all: Piece) -> Piece:
	var out: Piece = Piece.new()
	var kept: int = 0
	_copy(all, 0, out)
	while kept < all.at.size() - 1:
		var next: int = kept + 1
		while next + 1 < all.at.size() and all.at[next + 1] - all.at[kept] <= APART_MOST and _is_even(all, kept, next + 1):
			next += 1
		_copy(all, next, out)
		kept = next
	return out


static func _is_even(all: Piece, from: int, to: int) -> bool:
	var long: float = all.at[to] - all.at[from]
	if all.fastest[to] != all.fastest[from]:
		return false
	for index: int in range(from + 1, to):
		var share: float = (all.at[index] - all.at[from]) / long
		if all.fastest[index] != all.fastest[from] or absf(lerpf(all.east[from], all.east[to], share) - all.east[index]) > STRAIGHT \
				or absf(lerpf(all.north[from], all.north[to], share) - all.north[index]) > STRAIGHT \
				or absf(lerpf(all.heading[from], all.heading[to], share) - all.heading[index]) > STEADY:
			return false
	return true


static func _copy(all: Piece, index: int, out: Piece) -> void:
	out.at.append(all.at[index])
	out.east.append(all.east[index])
	out.north.append(all.north[index])
	out.heading.append(all.heading[index])
	out.fastest.append(all.fastest[index])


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
