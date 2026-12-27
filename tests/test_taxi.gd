extends TestCase
## The lines that aircraft taxi on, and the ways over them.

## The longest way from an exit to a stand and from a stand to the runway, in metres.
const LONGEST_IN: float = 3700.0
const LONGEST_OUT: float = 3700.0

## Metres that two neighbouring samples of a way may lie farther apart than the line between them is long. Where a line is smoothed they
## shift a little against each other.
const JUMP: float = 0.8

var errors: PackedStringArray = []
var ops: OpsModule = OpsModule.new(FlightModule.at_airport(errors), errors)


func test_every_gate_can_be_reached_and_left() -> void:
	equal(errors, PackedStringArray(), "all tables read without errors")
	for airline: Airline in ops.airlines:
		for gate: String in airline.gates:
			for end: String in ops.runways:
				var ways_in: Array[OpsModule.Choice] = ops.ways_in(end, gate)
				check(not ways_in.is_empty() and ops.net.length_of(ways_in[0].way) < LONGEST_IN, "%s can be reached from %s" % [gate, end])
				for place: int in int(ops.rules.most_waiting):
					var ways_out: Array[OpsModule.Choice] = ops.ways_out(gate, end, place)
					check(not ways_out.is_empty() and ops.net.length_of(ways_out[0].way) < LONGEST_OUT,
							"%s can be left for place %d at %s" % [gate, place, end])


## A push that does not lead to its stand throws the aircraft across the airport when the tug begins. This happened at C22 in version 4.1: a
## corner of the line into the stand lay on a node of the taxilane, and half of the line counted as a way of its own.
func test_every_push_is_one_chain_that_ends_at_its_stand() -> void:
	for stand: TaxiNet.Stand in ops.net.stands.values():
		for side: int in stand.sides.size():
			var name: String = "side %d of %s" % [side, stand.name]
			var push: PackedInt32Array = stand.sides[side].push
			for index: int in range(1, push.size()):
				equal(ops.net.start_of(push[index]), ops.net.end_of(push[index - 1]), "node where step %d of the push on %s begins" % [index, name])
			equal(ops.net.end_of(push[-1]), stand.node, "node where the push on %s ends" % name)
			equal(push[-1], stand.sides[side].step, "last step of the push on %s" % name)


func test_nobody_jumps_on_the_way_from_a_gate() -> void:
	for airline: Airline in ops.airlines:
		for gate: String in airline.gates:
			var node: int = ops.net.stands[gate].node
			for end: String in ops.runways:
				for choice: OpsModule.Choice in ops.ways_out(gate, end, 0):
					var path: TaxiPath = TaxiPath.leaving(ops.net, ops.rules, gate, choice.side, choice.way, ops.net.queues[end].headings[0])
					var widest: float = Vector2(path.east[0] - ops.net.node_east[node], path.north[0] - ops.net.node_north[node]).length()
					for index: int in range(1, path.east.size()):
						var moved: float = Vector2(path.east[index] - path.east[index - 1], path.north[index] - path.north[index - 1]).length()
						widest = maxf(widest, moved - (path.at[index] - path.at[index - 1]))
					check(widest < JUMP, "jump of %.1f m on the way from %s, side %d, to %s" % [widest, gate, choice.side, end])


## Without the table of all ways the search would stop the picture for a moment whenever somebody asks for a way.
func test_all_ways_are_worked_out_ahead() -> void:
	var known: int = ops.net._found.size()
	ops.find_all_ways()
	check(known > 1000, "%d ways are known" % known)
	equal(ops.net._found.size(), known, "ways after asking for all of them; if there are more, run tools/ops/save_routes.gd")


## Aircraft in a line must not need the same block, or only one of them could ever wait there.
func test_the_places_in_a_line_are_free_of_each_other() -> void:
	for end: String in ops.runways:
		var queue: TaxiNet.Queue = ops.net.queues[end]
		for place: int in range(1, queue.places.size()):
			var here: TaxiPath = _path_to("D6", end, place)
			var next: TaxiPath = _path_to("D6", end, place - 1)
			for index: int in here.own.size():
				var at: int = next.zone.find(here.own[index])
				if here.own_until[index] == INF and at >= 0:
					check(next.zone_until[at] != INF, "places %d and %d at %s share a block" % [place, place - 1, end])


func _path_to(gate: String, end: String, place: int) -> TaxiPath:
	var choice: OpsModule.Choice = ops.ways_out(gate, end, place)[0]
	return TaxiPath.leaving(ops.net, ops.rules, gate, choice.side, choice.way, ops.net.queues[end].headings[place])
