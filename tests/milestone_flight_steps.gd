extends TestCase
## The pass marks for the 737-800 in section 4 of docs/blueprint.md, over many flights: the size of the time step.


func test_steps_half_as_long_agree() -> void:
	var usual := FlightBatch.new("b738")
	usual.land(60, 104)
	var fine := FlightBatch.new("b738")
	fine.substeps = 4
	fine.land(60, 104)
	for name: String in ["ground_speed", "airspeed", "place", "braking", "distance"]:
		var ratio: float = FlightBatch.average(usual.column(name)) / FlightBatch.average(fine.column(name))
		print("        %s: 125 steps a second give %+.2f%% against 250" % [name, 100.0 * (ratio - 1.0)])
		near(ratio, 1.0, 0.01, name)
	near(FlightBatch.average(usual.column("sink")), FlightBatch.average(fine.column("sink")), 0.02, "sink rate")
