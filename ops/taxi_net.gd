class_name TaxiNet
extends RefCounted
## The lines that aircraft taxi on, as tools/ops/build_taxi.py joined them. All of them are the path of the nose wheel. Nothing here
## changes during a game.
##
## A step is a way followed in one direction: the way's number plus 1, negative where it is followed backwards.

const FILE: String = "res://data/airport/taxi.json"
const ONE_WAYS: String = "res://data/ops/one_ways.tsv"
## All ways that flights take, worked out by tools/ops/save_routes.gd.
const ROUTES: String = "res://data/airport/taxi_routes.json"
## An aircraft never turns more than this where two ways meet, because every real curve is a way of its own. Radians.
const BEND_MOST: float = PI * 42.0 / 180.0
## The heading at the end of a way is that of its last few metres.
const END_PIECE: float = 6.0
## How near the heading at the goal must come to the one asked for, in radians.
const GOAL_BEND: float = 0.2
## This runway is not in use, so aircraft may cross it without asking.
const CROSSED: String = "13"
## Metres from the middle of a runway to the lines behind which aircraft wait, as painted by tools/ground/build_surfaces.py.
const HOLD_LINE: float = 86.5
## Every further way to the same place counts the steps of the earlier ones as this much longer, so that it leads somewhere else.
const WORSE: float = 1.4
## How many times as long a way counts against the one-way rules.
const AGAINST: float = 3.0
## The same for lanes between gates, so that only those pass there who have to.
const LANE: float = 2.0
## Their names begin with one of these letters.
const LANES: String = "YZW"

enum Kind {TAXI, RUNWAY, STAND}


class Way:
	extends RefCounted
	var from: int
	var to: int
	var kind: Kind
	var name: String
	var east: PackedFloat64Array = []
	var north: PackedFloat64Array = []
	var length: float = 0.0
	## Headings in radians at both ends, for somebody who follows it forward.
	var first: float
	var last: float
	## Its pieces in order. Each block begins and ends so many metres after the beginning of its way.
	var blocks: PackedInt32Array = []
	## Whether it is a lane between gates, where aircraft are pushed back.
	var is_lane: bool = false
	## While aircraft land and take off to the south, it is used forward where this is 1, backward where it is -1, and both ways where it is 0.
	var stream: int = 0


## One direction from which an aircraft can swing onto a stand and in which a tug can push it back out.
class Swing:
	extends RefCounted
	var step: int
	## Stands that nobody may occupy while an aircraft swings.
	var empty: PackedStringArray = []
	## The steps from where the push ends to the stand, and those under the tail at that moment.
	var push: PackedInt32Array = []
	var tail: PackedInt32Array = []


class Stand:
	extends RefCounted
	var name: String
	var node: int
	var heading: float
	## Stands that must stay empty while this one is taken, because two wings would touch.
	var excludes: PackedStringArray = []
	var sides: Array[Swing] = []


## Where departures of one runway end wait and line up.
class Queue:
	extends RefCounted
	var line_up: int
	var line_up_heading: float
	## The place at the hold line first.
	var places: PackedInt32Array = []
	var headings: PackedFloat64Array = []


var ways: Array[Way] = []
var node_east: PackedFloat64Array = []
var node_north: PackedFloat64Array = []
## For every block the way it lies on, and where on it.
var block_way: PackedInt32Array = []
var block_begin: PackedFloat64Array = []
var block_end: PackedFloat64Array = []
## For every block the others on which nobody else may move at the same time. After the blocks of the ways comes one for each stand.
var near: Array[PackedInt32Array] = []
var stands: Dictionary[String, Stand] = {}
## Where arrivals may leave a runway, by runway end: node, and metres past the landing threshold.
var exits: Dictionary[String, Array] = {}
var queues: Dictionary[String, Queue] = {}

## The steps that lead away from each node, and those that may follow each step, both by _index().
var _away: Array[PackedInt32Array] = []
var _onward: Array[PackedInt32Array] = []
## Nodes on the runways in use, where a way may begin or end but not pass.
var _closed: PackedByteArray = []
## East and north of both ends of each runway in use.
var _runways: Array[PackedFloat64Array] = []
var _stand_block: Dictionary[String, int] = {}
var _found: Dictionary[String, Array] = {}
var _rails: TaxiRails


static func load_net(errors: PackedStringArray) -> TaxiNet:
	var net: TaxiNet = TaxiNet.new()
	var file: Variant = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	if file is not Dictionary:
		errors.append("%s cannot be read" % FILE)
		return net
	net._read(file as Dictionary)
	net._read_one_ways(errors)
	net._read_routes()
	return net


## Keeps all ways found so far for the next start, because the search takes too long while somebody plays.
func save_routes() -> void:
	var lines: PackedStringArray = []
	for key: String in _found:
		lines.append("%s: %s" % [JSON.stringify(key), JSON.stringify(_found[key]).replace(" ", "")])
	lines.sort()
	var file: FileAccess = FileAccess.open(ROUTES, FileAccess.WRITE)
	file.store_string("{\n\"of\": \"%s\",\n%s\n}\n" % [_mark(), ",\n".join(lines)])


## How aircraft follow these lines under some rules. Everybody who uses this network shares it.
func rails(rules: OpsRules) -> TaxiRails:
	if _rails == null or not _rails.is_for(rules):
		_rails = TaxiRails.new(self, rules)
	return _rails


## The node where a step ends.
func end_of(step: int) -> int:
	return ways[step - 1].to if step > 0 else ways[-step - 1].from


func start_of(step: int) -> int:
	return end_of(-step)


## The heading of an aircraft where it begins a step, and where it ends it.
func first_heading(step: int) -> float:
	return ways[step - 1].first if step > 0 else ways[-step - 1].last + PI


func last_heading(step: int) -> float:
	return first_heading(-step) + PI


func way_of(step: int) -> Way:
	return ways[absi(step) - 1]


func length_of(steps: PackedInt32Array) -> float:
	var sum: float = 0.0
	for step: int in steps:
		sum += way_of(step).length
	return sum


## The block that stands for a gate itself: whoever parks there holds it, and the neighbours whose wings would touch must stay empty.
func block_of_stand(name: String) -> int:
	return _stand_block[name]


## Metres to the middle line of the nearest runway in use.
func runway_gap(east: float, north: float) -> float:
	var least: float = INF
	for line: PackedFloat64Array in _runways:
		var de: float = line[2] - line[0]
		var dn: float = line[3] - line[1]
		var share: float = clampf(((east - line[0]) * de + (north - line[1]) * dn) / (de * de + dn * dn), 0.0, 1.0)
		least = minf(least, sqrt((east - line[0] - de * share) ** 2 + (north - line[1] - dn * share) ** 2))
	return least


## Up to `count` ways from a node to another, the cheapest first. `heading` is the aircraft's own, `goal_heading` the one it must have at
## the goal, or NAN. `south` tells to which side aircraft land and take off, because the one-way rules follow from that. Empty when no way
## leads there.
func routes(node: int, heading: float, goal: int, goal_heading: float, count: int, south: bool) -> Array[PackedInt32Array]:
	var key: String = "%d %.2f %d %.2f %d%s" % [node, heading, goal, goal_heading, count, "S" if south else "N"]
	if _found.has(key):
		return _found[key]
	var found: Array[PackedInt32Array] = []
	var worse: Dictionary[int, float] = {}
	for _try: int in count:
		var steps: PackedInt32Array = _cheapest(node, heading, goal, goal_heading, south, worse)
		if steps.is_empty():
			break
		if steps not in found:
			found.append(steps)
		for step: int in steps:
			worse[absi(step)] = worse.get(absi(step), 1.0) * WORSE
	_found[key] = found
	return found


## Metres, but more of them on lanes between gates and where a way goes against the one-way rules.
func cost_of(steps: PackedInt32Array, south: bool) -> float:
	var sum: float = 0.0
	for step: int in steps:
		sum += _cost(step, south)
	return sum


func _cost(step: int, south: bool) -> float:
	var way: Way = way_of(step)
	if way.is_lane:
		return way.length * LANE
	if way.stream == 0 or (step > 0) == ((way.stream > 0) == south):
		return way.length
	return way.length * AGAINST


## Dijkstra's search over steps instead of nodes, because an aircraft cannot turn on the spot.
func _cheapest(node: int, heading: float, goal: int, goal_heading: float, south: bool, worse: Dictionary[int, float]) -> PackedInt32Array:
	var before: Dictionary[int, int] = {}
	var heap: Heap = Heap.new()
	# only who lines up may go along a runway
	var lines_up: bool = _closed[goal] == 1
	for step: int in _away[node]:
		if absf(angle_difference(heading, first_heading(step))) < BEND_MOST and (lines_up or way_of(step).kind != Kind.RUNWAY):
			heap.push(_cost(step, south) * worse.get(absi(step), 1.0), step, 0)
	while not heap.is_empty():
		var far: float = heap.far[0]
		var step: int = heap.steps[0]
		var last: int = heap.lasts[0]
		heap.pop()
		if before.has(step):
			continue
		before[step] = last
		var here: int = end_of(step)
		if here == goal and (is_nan(goal_heading) or absf(angle_difference(last_heading(step), goal_heading)) < GOAL_BEND):
			var steps: PackedInt32Array = []
			while step != 0:
				steps.append(step)
				step = before[step]
			steps.reverse()
			return steps
		if _closed[here] == 1 and not lines_up:
			continue
		for next: int in _onward[_index(step)]:
			if not before.has(next) and (lines_up or way_of(next).kind != Kind.RUNWAY):
				heap.push(far + _cost(next, south) * worse.get(absi(next), 1.0), next, step)
	return []


## A row of steps to look at, from which the nearest comes out first.
class Heap:
	extends RefCounted
	var far: PackedFloat64Array = []
	var steps: PackedInt32Array = []
	var lasts: PackedInt32Array = []

	func is_empty() -> bool:
		return far.is_empty()

	func push(new_far: float, step: int, last: int) -> void:
		var at: int = far.size()
		far.append(new_far)
		steps.append(step)
		lasts.append(last)
		while at > 0:
			var above: int = (at - 1) >> 1
			if far[above] <= new_far:
				break
			_move(above, at)
			at = above
		_put(at, new_far, step, last)

	func pop() -> void:
		var size: int = far.size() - 1
		var new_far: float = far[size]
		var step: int = steps[size]
		var last: int = lasts[size]
		far.resize(size)
		steps.resize(size)
		lasts.resize(size)
		if size == 0:
			return
		var at: int = 0
		while true:
			var below: int = at * 2 + 1
			if below >= size:
				break
			if below + 1 < size and far[below + 1] < far[below]:
				below += 1
			if far[below] >= new_far:
				break
			_move(below, at)
			at = below
		_put(at, new_far, step, last)

	func _move(from: int, to: int) -> void:
		_put(to, far[from], steps[from], lasts[from])

	func _put(at: int, new_far: float, step: int, last: int) -> void:
		far[at] = new_far
		steps[at] = step
		lasts[at] = last


func _read_one_ways(errors: PackedStringArray) -> void:
	var columns: Array[Tables.Column] = [Tables.text("taxiway"), Tables.number("heading", "deg", 0.0, 360.0), Tables.text("why")]
	for row: Dictionary in Tables.load_table(ONE_WAYS, columns, errors):
		var heading: float = deg_to_rad(float(row["heading"]))
		for way: Way in ways:
			if way.name == row["taxiway"]:
				var along: float = cos(angle_difference(heading, atan2(way.east[-1] - way.east[0], way.north[-1] - way.north[0])))
				way.stream = 0 if absf(along) < 0.5 else int(signf(along))


func _read_routes() -> void:
	var file: Variant = JSON.parse_string(FileAccess.get_file_as_string(ROUTES)) if FileAccess.file_exists(ROUTES) else null
	if file is not Dictionary or (file as Dictionary)["of"] != _mark():
		push_warning("%s does not belong to %s, so ways are searched while the game runs. Run tools/ops/save_routes.gd" % [ROUTES, FILE])
		return
	for key: String in file as Dictionary:
		if key == "of":
			continue
		var found: Array[PackedInt32Array] = []
		for steps: Array in (file as Dictionary)[key]:
			found.append(PackedInt32Array(steps))
		_found[key] = found


## Changes whenever the ways or the rules for them do.
static func _mark() -> String:
	return FileAccess.get_md5(FILE) + FileAccess.get_md5(ONE_WAYS) + " %.1f %.1f %.1f" % [WORSE, AGAINST, LANE]


static func _index(step: int) -> int:
	return step * 2 - 2 if step > 0 else -step * 2 - 1


func _read(file: Dictionary) -> void:
	for place: Array in file["nodes"]:
		node_east.append(place[0])
		node_north.append(place[1])
	_away.resize(node_east.size())
	_closed.resize(node_east.size())
	for row: Array in file["ways"]:
		_add_way(row)
	for row: Array in file["blocks"]:
		var way: int = int(row[0])
		ways[way].blocks.append(block_way.size())
		block_way.append(way)
		block_begin.append(row[1])
		block_end.append(row[2])
	for row: Array in file["near"]:
		near.append(PackedInt32Array(row))
	for way: int in ways.size():
		for step: int in [way + 1, -way - 1]:
			var onward: PackedInt32Array = []
			for next: int in _away[end_of(step)]:
				if absf(angle_difference(last_heading(step), first_heading(next))) < BEND_MOST:
					onward.append(next)
			_onward.append(onward)
	var all_stands: Dictionary = file["stands"]
	for name: String in all_stands:
		stands[name] = _stand(name, all_stands[name] as Dictionary)
		_stand_block[name] = near.size()
		near.append(PackedInt32Array())
	for name: String in stands:
		for other: String in stands[name].excludes:
			near[_stand_block[name]].append(_stand_block[other])
	_find_runways()
	var all_exits: Dictionary = file["exits"]
	for name: String in all_exits:
		exits[name] = all_exits[name]
	var all_queues: Dictionary = file["queues"]
	for name: String in all_queues:
		var queue: Queue = Queue.new()
		var about: Dictionary = all_queues[name]
		queue.line_up = int(about["line_up"][0])
		queue.line_up_heading = deg_to_rad(float(about["line_up"][1]))
		for place: Array in about["places"]:
			queue.places.append(int(place[0]))
			queue.headings.append(deg_to_rad(float(place[1])))
		queues[name] = queue


func _find_runways() -> void:
	var lines: Dictionary[String, PackedFloat64Array] = {}
	for way: Way in ways:
		if way.kind != Kind.RUNWAY or way.name.begins_with(CROSSED):
			continue
		var line: PackedFloat64Array = lines.get(way.name, PackedFloat64Array([way.east[0], way.north[0], way.east[0], way.north[0]]))
		for node: int in [way.from, way.to]:
			var place: PackedFloat64Array = [node_east[node], node_north[node]]
			# the ways come in any order, so whichever end is nearer to the new node moves there if that makes the line longer
			var length: float = _far(line[0], line[1], line[2], line[3])
			if _far(place[0], place[1], line[2], line[3]) > maxf(length, _far(line[0], line[1], place[0], place[1])):
				line = PackedFloat64Array([place[0], place[1], line[2], line[3]])
			elif _far(line[0], line[1], place[0], place[1]) > length:
				line = PackedFloat64Array([line[0], line[1], place[0], place[1]])
		lines[way.name] = line
	_runways.assign(lines.values())


static func _far(east: float, north: float, other_east: float, other_north: float) -> float:
	return sqrt((east - other_east) ** 2 + (north - other_north) ** 2)


func _add_way(row: Array) -> void:
	var way: Way = Way.new()
	way.from = int(row[0])
	way.to = int(row[1])
	way.kind = [&"taxi", &"runway", &"stand"].find(StringName(str(row[2]))) as Kind
	way.name = str(row[3])
	way.is_lane = way.kind == Kind.TAXI and way.name != "" and LANES.contains(way.name[0])
	var flat: Array = row[4]
	for index: int in range(0, flat.size(), 2):
		way.east.append(flat[index])
		way.north.append(flat[index + 1])
		if index > 0:
			var at: int = way.east.size() - 1
			way.length += _apart(way, at - 1, at)
	way.first = _heading_from(way, 0, 1)
	way.last = _heading_from(way, way.east.size() - 1, -1) + PI
	ways.append(way)
	_away[way.from].append(ways.size())
	_away[way.to].append(-ways.size())
	if way.kind == Kind.RUNWAY and not way.name.begins_with(CROSSED):
		_closed[way.from] = 1
		_closed[way.to] = 1


func _stand(name: String, about: Dictionary) -> Stand:
	var stand: Stand = Stand.new()
	stand.name = name
	stand.node = int(about["node"])
	stand.heading = deg_to_rad(float(about["heading"]))
	stand.excludes = PackedStringArray(about["excludes"] as Array)
	for each: Dictionary in about["sides"]:
		var side: Swing = Swing.new()
		side.step = int(each["way"])
		side.empty = PackedStringArray(each["empty"] as Array)
		side.push = PackedInt32Array(each["push"] as Array)
		side.tail = PackedInt32Array(each["tail"] as Array)
		stand.sides.append(side)
	return stand


static func _apart(way: Way, a: int, b: int) -> float:
	return _far(way.east[a], way.north[a], way.east[b], way.north[b])


## The heading from one end of a way to the place END_PIECE metres along it, going `by` 1 or -1 through its points.
static func _heading_from(way: Way, at: int, by: int) -> float:
	var left: float = minf(END_PIECE, way.length)
	var here: int = at
	while true:
		var piece: float = _apart(way, here, here + by)
		var last: bool = here + by * 2 < 0 or here + by * 2 >= way.east.size()
		if piece >= left or last:
			var share: float = minf(left / maxf(piece, 1.0e-6), 1.0)
			return atan2(lerpf(way.east[here], way.east[here + by], share) - way.east[at], lerpf(way.north[here], way.north[here + by], share) - way.north[at])
		left -= piece
		here += by
	return 0.0
