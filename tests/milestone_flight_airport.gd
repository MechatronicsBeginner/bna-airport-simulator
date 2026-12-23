extends TestCase
## Landings on BNA's real, uneven runways, through the same commands the player gives.

const SEEDS: int = 3


func test_every_runway_end_takes_landings() -> void:
	var ends: PackedStringArray = ["2L", "20R", "2R", "20L", "2C", "20C", "13", "31"]
	var results: Array[LandingReport] = []
	var lines: PackedStringArray = []
	results.resize(ends.size() * SEEDS)
	lines.resize(results.size())
	var work: Callable = func(index: int) -> void:
		var errors: PackedStringArray = []
		var sim := Sim.new(40 + index)
		var flights := FlightModule.at_airport(errors)
		sim.add_module(flights)
		sim.start()
		var runway: RunwayFrame = flights.runways[ends[index / SEEDS]]
		sim.submit(&"flight.weather", {"wind_from": runway.heading + 0.5, "wind_speed": 4.5})
		sim.submit(&"flight.land", {"type": "b738", "runway": runway.name, "distance": 4000.0})
		var one: Aircraft = flights.aircraft[0]
		for second: int in 160:
			sim.run_until((second + 1) * SimTime.SECOND)
		results[index] = one.report
		lines[index] = "        %3s: down at %4.0f m, %+.1f m off, sink %.2f m/s, %.1f m/s, stopped %4.0f m past the threshold, %s" % [
			runway.name, one.report.place, one.report.off_centre, one.report.sink, one.report.ground_speed,
			runway.along(one.airframe.east, one.airframe.north), one.state().phase]
	var group: int = WorkerThreadPool.add_group_task(work, results.size())
	WorkerThreadPool.wait_for_group_task_completion(group)
	for index: int in results.size():
		print(lines[index])
		var report: LandingReport = results[index]
		check(report.touched, "%s did not land" % ends[index / SEEDS])
		# The touchdown zone starts 500 ft past the threshold and is 3,000 ft long.
		within(report.place, 150.0, 915.0, "touchdown place on %s" % ends[index / SEEDS])
		within(report.sink, 0.1, 3.05, "sink rate on %s" % ends[index / SEEDS])
		check(not report.tail_strike and not report.pod_strike, "%s: something other than a wheel touched the runway" % ends[index / SEEDS])
