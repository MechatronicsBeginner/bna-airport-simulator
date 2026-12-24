extends TestCase
## The 737-800 in the air and on the ground: quick checks. The long ones are in milestone_flight.gd.

const KNOT: float = 1852.0 / 3600.0


func _new_aircraft(weather: Weather, seed_: int = 5, mass: float = 61500.0) -> Aircraft:
	var batch := FlightBatch.new("b738")
	var runway := RunwayFrame.straight(0.4, 3000.0)
	runway.exits = [1500.0, 1900.0, 2300.0, 2750.0]
	return Aircraft.new(1, batch.type, mass, runway, weather, batch.surfaces["dry"], seed_)


func test_a_parked_aircraft_stays_where_it_is() -> void:
	var one: Aircraft = _new_aircraft(Weather.new())
	one.air.gust_strength = 0.0
	one.pilot.begin_takeoff(one.air, FlightModule.FIRST_PLACE, GroundMap.new())
	var body: Airframe = one.airframe
	var ground := GroundMap.new()
	# Ten seconds to settle on the legs, then ten more in which nothing may move.
	var before: PackedFloat64Array = []
	for i: int in 1250:
		if i == 625:
			before = [body.north, body.east, body.height, body.pitch(), body.heading()]
		body.feel_ground(ground)
		one.air.pass_over(body.height, body.above_ground, body.airspeed, body.type.span, Aircraft.TICK)
		body.move_controls(one.air, Aircraft.TICK)
		for _j: int in 2:
			body.step(one.air, 0.5 * Aircraft.TICK)
	near(body.north, before[0], 0.02, "north")
	near(body.east, before[1], 0.02, "east")
	near(body.height, before[2], 0.001, "height")
	near(body.pitch(), before[3], 0.0002, "pitch")
	near(body.heading(), before[4], 0.0002, "heading")
	var weight: float = body.legs[0].load + body.legs[1].load + body.legs[2].load
	near(weight / (body.mass * Airframe.GRAVITY), 1.0, 0.002, "the legs carry the weight")
	within(body.legs[2].load / weight, 0.05, 0.15, "share on the nose wheels")


func test_a_calm_approach_follows_the_glide_path() -> void:
	var one: Aircraft = _new_aircraft(Weather.new())
	one.air.gust_strength = 0.0
	one.pilot.begin_approach(one.air, 18000.0)
	var ground := GroundMap.new()
	while one.pilot.phase == Pilot.Phase.APPROACH:
		one.tick(ground)
		var before: float = -one.pilot.wheels_along()
		if before > 7000.0:
			continue
		var wanted: float = Pilot.CROSSING_HEIGHT + before * tan(Pilot.GLIDE)
		near(one.airframe.main_wheel_height(), wanted, 1.5, "height %.0f m before the runway" % before)
		near(one.airframe.airspeed, one.pilot.target_speed, 1.2, "airspeed %.0f m before the runway" % before)
		near(one.airframe.flaps, 30.0, 0.0, "landing flaps are set")
		if not failures.is_empty():
			return


func test_wings_bend_with_their_load() -> void:
	var one: Aircraft = _new_aircraft(Weather.new(), 5, 62000.0)
	one.air.gust_strength = 0.0
	one.pilot.begin_approach(one.air, 1500.0)
	var ground := GroundMap.new()
	var standing: float = one.airframe.type.wing_bend(0.0)
	var flying: float = one.airframe.type.wing_bend(62000.0 * Airframe.GRAVITY)
	within(flying - standing, 0.6, 1.1, "how much higher the tips stand in flight, m")
	one.tick(ground)
	near(one.flex.bend_left, flying, 0.05, "a new flight begins with bent wings")
	var after: float = 0.0
	while one.pilot.phase != Pilot.Phase.STOPPED and after < 90.0:
		one.tick(ground)
		near(one.flex.bend_left, one.flex.bend_right, 1.0e-6, "both wings alike in calm air")
		within(one.flex.bend_left, standing - 0.15, flying + 0.35, "bend, m")
		within(absf(one.flex.nod_left), 0.0, 0.02, "engine nod, rad")
		if not failures.is_empty():
			return
		if one.pilot.phase == Pilot.Phase.ROLLOUT:
			after += Aircraft.TICK
			if after > 4.0:
				within(one.flex.bend_left, standing - 0.02, standing + 0.12, "the spoilers let the wings down, m")
	near(one.flex.bend_left, standing, 0.03, "wings at rest after the landing")


func test_a_roll_bends_the_wings_apart() -> void:
	var one: Aircraft = _new_aircraft(Weather.new())
	one.air.gust_strength = 0.0
	one.pilot.begin_approach(one.air, 18000.0)
	for i: int in 200:
		one.tick(GroundMap.new())
	one.airframe.rolling_air = 400000.0
	one.airframe.roll_gain = 0.0
	for i: int in 100:
		one.flex.move(one.air, Aircraft.TICK)
	within(one.flex.bend_left - one.flex.bend_right, 0.1, 0.4, "air that rolls the aircraft right lifts the left wing")


func test_the_same_seed_gives_the_same_landing() -> void:
	var results: Array[String] = []
	for _i: int in 2:
		var weather: Weather = FlightBatch.crosswind(0.4, 8.0, 0.0, true)
		var one: Aircraft = _new_aircraft(weather, 12)
		one.pilot.draw_habits()
		one.pilot.begin_approach(one.air, 1500.0)
		var ground := GroundMap.new()
		for _j: int in 2200:
			one.tick(ground)
		results.append(var_to_str(one.to_dictionary()))
	equal(results[0] == results[1], true, "both flights end the same")


func test_landings_in_any_weather() -> void:
	var batch := FlightBatch.new("b738")
	batch.land(40, 11)
	within(FlightBatch.average(batch.column("airspeed")), 73.1, 77.7, "average airspeed at touchdown, m/s")
	within(FlightBatch.average(batch.column("sink")), 0.5, 1.7, "average sink rate, m/s")
	within(FlightBatch.largest(batch.column("sink")), 0.0, 3.05, "hardest landing, m/s")
	within(FlightBatch.average(batch.column("braking")), 1.22, 1.50, "average braking, m/s2")
	within(FlightBatch.average(batch.column("place")), 300.0, 600.0, "average touchdown point, m")
	for report: LandingReport in batch.landings:
		check(not report.tail_strike and not report.pod_strike, "a tail or an engine touched the runway")


func test_landings_in_a_25_knot_crosswind() -> void:
	var batch := FlightBatch.new("b738")
	batch.land(24, 12, 25.0 * KNOT)
	check(batch.column("sink").size() >= 21, "too many crews went around: %s" % [batch.went_around])
	within(FlightBatch.largest(batch.column("most_off_centre")), 0.0, 8.0, "furthest from the centreline, m")
	within(FlightBatch.largest(batch.column("sink")), 0.0, 3.05, "hardest landing, m/s")


func test_smaller_steps_change_little() -> void:
	var usual := FlightBatch.new("b738")
	usual.land(16, 13)
	var fine := FlightBatch.new("b738")
	fine.substeps = 4
	fine.land(16, 13)
	for name: String in ["ground_speed", "place", "braking", "distance"]:
		var a: float = FlightBatch.average(usual.column(name))
		var b: float = FlightBatch.average(fine.column(name))
		near(a / b, 1.0, 0.01, name)
	near(FlightBatch.average(usual.column("sink")), FlightBatch.average(fine.column("sink")), 0.03, "sink rate, m/s")


func test_takeoffs() -> void:
	var batch := FlightBatch.new("b738")
	batch.take_off(24, 14)
	within(FlightBatch.average(batch.liftoff_airspeeds), 83.9, 89.1, "average liftoff speed, m/s")
	within(FlightBatch.average(batch.takeoff_runs), 1602.0, 1958.0, "average takeoff run, m")
	within(FlightBatch.average(batch.climb_rates), 9.8, 14.7, "average first climb, m/s")
	within(rad_to_deg(FlightBatch.largest(batch.tail_pitches)), 5.0, 11.0, "steepest pitch on the wheels, degrees")


func test_a_go_around_climbs_away() -> void:
	for height: float in [60.0, 15.0]:
		var one: Aircraft = _new_aircraft(FlightBatch.crosswind(0.4, 5.0, 0.0, false))
		equal(one.pilot.go_around() != "", false, "a crew on approach may go around")
		one = _new_aircraft(FlightBatch.crosswind(0.4, 5.0, 0.0, false))
		one.pilot.draw_habits()
		one.pilot.begin_approach(one.air, 1800.0)
		var ground := GroundMap.new()
		var lowest: float = INF
		for _i: int in 5000:
			one.tick(ground)
			lowest = minf(lowest, one.airframe.main_wheel_height())
			if one.pilot.phase <= Pilot.Phase.FLARE and one.airframe.main_wheel_height() < height:
				equal(one.pilot.go_around(), "", "going around at %.0f m" % height)
		check(lowest > 0.5, "from %.0f m it sank to %.1f m" % [height, lowest])
		check(one.airframe.main_wheel_height() > 300.0, "from %.0f m it only climbed to %.0f m" % [height, one.airframe.main_wheel_height()])
		near(one.airframe.gear, 0.0, 0.0, "the gear is up")


func test_a_crash_never_breaks_the_numbers() -> void:
	var ground := GroundMap.new()
	var chance := RandomNumberGenerator.new()
	chance.seed = 21
	for number: int in 40:
		var one: Aircraft = _new_aircraft(Weather.new(), number)
		one.pilot.begin_approach(one.air, 800.0)
		var body: Airframe = one.airframe
		body.height = 9.5
		body.velocity_down = chance.randf_range(2.0, 15.0)
		var attitude := Quaternion.from_euler(Vector3(chance.randf_range(-0.6, 0.6), 0.0, 0.0)) \
				* Quaternion.from_euler(Vector3(0.0, chance.randf_range(-0.35, 0.35), 0.0))
		body.qw = attitude.w
		body.qx = attitude.x
		body.qy = attitude.y
		body.qz = attitude.z
		body.update_matrix()
		var fastest: float = 0.0
		var deepest: float = 0.0
		for _i: int in 1200:
			body.feel_ground(ground)
			one.air.pass_over(body.height, body.above_ground, body.airspeed, body.type.span, Aircraft.TICK)
			body.move_controls(one.air, Aircraft.TICK)
			for _j: int in one.substeps:
				body.step(one.air, Aircraft.TICK / one.substeps)
			fastest = maxf(fastest, absf(body.roll_rate) + absf(body.pitch_rate) + absf(body.yaw_rate))
			deepest = minf(deepest, body.height)
		var sum: float = body.north + body.east + body.height + body.velocity_north + body.velocity_down + body.qw + body.roll_rate
		check(is_finite(sum), "crash %d ends in numbers that are not finite" % number)
		within(fastest, 0.0, 12.0, "crash %d: fastest turning, rad/s" % number)
		within(deepest, -1.0, 10.0, "crash %d: lowest point of the centre of gravity, m" % number)
