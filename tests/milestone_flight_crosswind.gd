extends TestCase
## The pass marks for the 737-800 in section 4 of docs/blueprint.md, over many flights: strong crosswinds.

const KNOT: float = 1852.0 / 3600.0


func test_150_landings_in_a_25_knot_crosswind() -> void:
	for gust: float in [0.0, 35.0 * KNOT]:
		var batch := FlightBatch.new("b738")
		batch.land(75, 102, 25.0 * KNOT, gust)
		var off: PackedFloat64Array = batch.column("most_off_centre")
		var sink: PackedFloat64Array = batch.column("sink")
		print("        gusts %.0f kt: furthest off %.1f m, sink average %.2f, hardest %.2f, landings %d of 75" %
				[gust / KNOT, FlightBatch.largest(off), FlightBatch.average(sink), FlightBatch.largest(sink), sink.size()])
		within(FlightBatch.largest(off), 0.0, 8.0, "furthest from the centreline")
		check(sink.size() >= 60, "%d of 75 crews went around" % (75 - sink.size()))
