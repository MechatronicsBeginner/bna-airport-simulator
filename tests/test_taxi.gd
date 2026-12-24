extends TestCase
## The lines that aircraft taxi on, and the ways over them.

## The longest way from an exit to a stand and from a stand to the runway, in metres.
const LONGEST_IN: float = 3700.0
const LONGEST_OUT: float = 3700.0

var errors: PackedStringArray = []
var ops: OpsModule = OpsModule.new(FlightModule.at_airport(errors), errors)


func test_every_gate_can_be_reached_and_left() -> void:
	equal(errors, PackedStringArray(), "all tables read without errors")
	for airline: Airline in ops.airlines:
		for gate: String in airline.gates:
			for end: String in ops.runways:
				var ways_in: Array[OpsModule.Choice] = ops._ways_in(end, gate)
				check(not ways_in.is_empty() and ops.net.length_of(ways_in[0].way) < LONGEST_IN, "%s can be reached from %s" % [gate, end])
				for place: int in int(ops.rules.most_waiting):
					var ways_out: Array[OpsModule.Choice] = ops._ways_out(gate, end, place)
					check(not ways_out.is_empty() and ops.net.length_of(ways_out[0].way) < LONGEST_OUT,
							"%s can be left for place %d at %s" % [gate, place, end])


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
	var choice: OpsModule.Choice = ops._ways_out(gate, end, place)[0]
	return TaxiPath.leaving(ops.net, ops.rules, gate, choice.side, choice.way, ops.net.queues[end].headings[place])
