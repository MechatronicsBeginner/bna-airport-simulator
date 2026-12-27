extends TestCase
## Ways put together from pieces that many trips share: smooth, the same for everybody, and quick to make.

## Metres and radians by which two neighbouring samples may differ from a smooth path at the most.
const SIDEWAYS: float = 0.6
const TURNED: float = 0.25

var _errors: PackedStringArray = []
var _ops: OpsModule = OpsModule.new(FlightModule.at_airport(_errors), _errors)


## A loaded game knows no pieces yet and must work out the same ones, whoever asks first.
func test_a_way_does_not_depend_on_who_asked_before() -> void:
	var other: OpsModule = OpsModule.new(FlightModule.at_airport(_errors), _errors)
	equal(_errors, PackedStringArray(), "all tables read without errors")
	var gates: PackedStringArray = ["B4", "C8", "C22", "D9", "T5"]
	var first: Array[TaxiPath] = _paths(_ops, gates)
	gates.reverse()
	other.warm_up()
	var second: Array[TaxiPath] = _paths(other, gates)
	check(first.size() > 50, "%d ways" % first.size())
	for path: TaxiPath in first:
		var same: bool = false
		for each: TaxiPath in second:
			if each.steps == path.steps and each.from_stand == path.from_stand and each.from_side == path.from_side and each.to_stand == path.to_stand:
				same = each.at == path.at and each.east == path.east and each.heading == path.heading and each.fastest == path.fastest and each.holds == path.holds
		check(same, "the way %s %s is the same" % [path.from_stand, path.to_stand])


## Whoever moves up in the line keeps its trip: up to where it would have slowed down nothing may change under it.
func test_a_way_that_leads_on_begins_in_the_same_way() -> void:
	var queue: TaxiNet.Queue = _ops.net.queues["20R"]
	for gate: String in ["B4", "C21", "D3", "T1"]:
		var choice: OpsModule.Choice = _ops.ways_out(gate, "20R", 2)[0]
		var path: TaxiPath = TaxiPath.leaving(_ops.net, _ops.rules, gate, choice.side, choice.way, queue.headings[2])
		var more: PackedInt32Array = _ops.net.routes(queue.places[2], queue.headings[2], queue.places[1], queue.headings[1], 1, true)[0]
		var longer: TaxiPath = path.longer(more, queue.headings[1])
		check(longer.length > path.length + 30.0, "the way of %s leads on" % gate)
		for sample: int in path.holds:
			equal(longer.at[sample], path.at[sample], "metres to a place where %s could wait" % gate)
			equal(longer.east[sample], path.east[sample], "and that place")


func test_ways_are_smooth_where_pieces_meet() -> void:
	var worst: float = 0.0
	var turned: float = 0.0
	for path: TaxiPath in _paths(_ops, ["B3", "B11", "C9", "C14", "C26", "D2", "D11", "T1", "T6"]):
		equal(path.at.size(), path.heading.size(), "headings")
		for index: int in range(path.pushed + 2, path.at.size()):
			var here: Vector2 = Vector2(path.east[index] - path.east[index - 1], path.north[index] - path.north[index - 1])
			var before: Vector2 = Vector2(path.east[index - 1] - path.east[index - 2], path.north[index - 1] - path.north[index - 2])
			check(path.at[index] > path.at[index - 1], "metres grow")
			worst = maxf(worst, absf(here.cross(before.normalized())))
			turned = maxf(turned, absf(angle_difference(path.heading[index], path.heading[index - 1])))
	check(worst < SIDEWAYS and turned < TURNED, "a sample lies %.2f m to the side and turns by %.2f" % [worst, turned])


## Counts the work, not the time, because computers differ: once everything is known, no way needs a new piece.
func test_after_warming_up_no_way_needs_new_pieces() -> void:
	_ops.warm_up()
	var known: int = _ops.net.rails(_ops.rules).size()
	check(known > 1000, "%d pieces" % known)
	_paths(_ops, ["B5", "C15", "C23", "D8", "T5"])
	equal(_ops.net.rails(_ops.rules).size(), known, "pieces after asking for ways")


func _paths(ops: OpsModule, gates: PackedStringArray) -> Array[TaxiPath]:
	var out: Array[TaxiPath] = []
	for gate: String in gates:
		var stand: TaxiNet.Stand = ops.net.stands[gate]
		for end: String in ops.runways:
			for choice: OpsModule.Choice in ops.ways_in(end, gate):
				out.append(TaxiPath.going(ops.net, ops.rules, [], choice.way, ops._flights.runways[end].heading, stand.heading, gate))
			for choice: OpsModule.Choice in ops.ways_out(gate, end, 0):
				out.append(TaxiPath.leaving(ops.net, ops.rules, gate, choice.side, choice.way, ops.net.queues[end].headings[0]))
	return out
