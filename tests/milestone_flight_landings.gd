extends TestCase
## The pass marks for the 737-800 in section 4 of docs/blueprint.md, over many flights: landings.
##
## Measured averages come from OpenAP 2.6.2, which took them from thousands of real flights. Its source does
## not say if the touchdown speed is over the ground or through the air, so both must fit.

const TOUCHDOWN_SPEED: float = 75.37
const BRAKING: float = 1.36


func _share(actual: float, measured: float, share: float, name: String) -> void:
	print("        %s: %.2f, measured %.2f (%+.1f%%)" % [name, actual, measured, 100.0 * (actual / measured - 1.0)])
	within(actual / measured, 1.0 - share, 1.0 + share, name)


func test_180_landings_match_measured_flights() -> void:
	var batch := FlightBatch.new("b738")
	batch.land(180, 101)
	_share(FlightBatch.average(batch.column("airspeed")), TOUCHDOWN_SPEED, 0.03, "touchdown speed through the air")
	_share(FlightBatch.average(batch.column("ground_speed")), TOUCHDOWN_SPEED, 0.03, "touchdown speed over the ground")
	_share(FlightBatch.average(batch.column("braking")), BRAKING, 0.10, "braking")
	var sink: PackedFloat64Array = batch.column("sink")
	print("        sink rate: average %.2f, hardest %.2f, landings %d of 180" %
			[FlightBatch.average(sink), FlightBatch.largest(sink), sink.size()])
	within(FlightBatch.average(sink), 0.5, 1.7, "average sink rate")
	within(FlightBatch.largest(sink), 0.0, 3.05, "hardest landing")
	check(sink.size() >= 178, "%d crews went around" % (180 - sink.size()))
	var struck: int = 0
	for report: LandingReport in batch.landings:
		struck += 1 if report.tail_strike or report.pod_strike else 0
	equal(struck, 0, "landings with a tail or engine on the runway")
