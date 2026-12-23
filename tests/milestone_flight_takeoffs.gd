extends TestCase
## The pass marks for the 737-800 in section 4 of docs/blueprint.md, over many flights: takeoffs.
##
## Measured averages come from OpenAP 2.6.2, which took them from thousands of real flights.

const LIFTOFF_SPEED: float = 86.54
const TAKEOFF_RUN: float = 1780.0


func _share(actual: float, measured: float, share: float, name: String) -> void:
	print("        %s: %.2f, measured %.2f (%+.1f%%)" % [name, actual, measured, 100.0 * (actual / measured - 1.0)])
	within(actual / measured, 1.0 - share, 1.0 + share, name)


func test_150_takeoffs_match_measured_flights() -> void:
	var batch := FlightBatch.new("b738")
	batch.take_off(150, 103)
	_share(FlightBatch.average(batch.liftoff_airspeeds), LIFTOFF_SPEED, 0.03, "liftoff speed through the air")
	_share(FlightBatch.average(batch.takeoff_runs), TAKEOFF_RUN, 0.10, "takeoff run")
	print("        liftoff speed over the ground: %.2f" % FlightBatch.average(batch.liftoff_speeds))
	within(rad_to_deg(FlightBatch.largest(batch.tail_pitches)), 5.0, 11.0, "steepest pitch on the wheels")
