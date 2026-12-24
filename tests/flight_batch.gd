class_name FlightBatch
extends RefCounted
## Flies many landings or takeoffs for the tests, spread over all processor cores.

const KNOT: float = 1852.0 / 3600.0
const TOO_LONG: int = 15000

var type: AircraftType
var surfaces: Dictionary[String, Surface] = {}
## 2 is what the game uses.
var substeps: int = 2
var landings: Array[LandingReport] = []
## Why each crew went around, or "".
var went_around: PackedStringArray = []

var liftoff_speeds: PackedFloat64Array = []
var liftoff_airspeeds: PackedFloat64Array = []
var takeoff_runs: PackedFloat64Array = []
var tail_pitches: PackedFloat64Array = []
var climb_rates: PackedFloat64Array = []

var _plans: Array[Dictionary] = []


func _init(type_id: String) -> void:
	var errors: PackedStringArray = []
	type = AircraftType.load_type(type_id, errors)
	surfaces = Surface.load_all(errors)
	assert(errors.is_empty(), "\n".join(errors))


## Weather as it comes: mostly light wind, sometimes gusts, warm and cold days.
static func any_weather(chance: RandomNumberGenerator, heading: float) -> Weather:
	var weather := Weather.new()
	weather.temperature = chance.randfn(288.6, 9.0)
	weather.pressure = chance.randfn(101700.0, 600.0)
	# Weibull, fitted to an average wind of 3.5 m/s. Runways are chosen so that it blows from the front.
	weather.wind_speed = 3.95 * pow(-log(chance.randf_range(0.001, 1.0)), 1.0 / 1.8)
	weather.wind_from = heading + chance.randf_range(-PI / 2.0, PI / 2.0)
	if weather.wind_speed > 5.0 and chance.randf() < 0.4:
		weather.wind_gust = 1.55 * weather.wind_speed
	return weather


static func crosswind(heading: float, speed: float, gust: float, from_right: bool) -> Weather:
	var weather := Weather.new()
	weather.wind_speed = speed
	weather.wind_gust = gust
	weather.wind_from = heading + (PI / 2.0 if from_right else -PI / 2.0)
	return weather


## Lands this many times. A cross of zero means any weather.
func land(count: int, first_seed: int, cross: float = 0.0, gust: float = 0.0) -> void:
	_plan(count, first_seed, cross, gust, type.mass_landing, type.mass_landing_spread, type.mass_max_landing)
	landings.resize(count)
	went_around.resize(count)
	var results: Array[Aircraft] = []
	results.resize(count)
	_share_out(func(i: int) -> void: results[i] = _land_one(_plans[i]), count)
	for i: int in count:
		landings[i] = results[i].report
		went_around[i] = results[i].pilot.went_around


func take_off(count: int, first_seed: int, cross: float = 0.0) -> void:
	_plan(count, first_seed, cross, 0.0, type.mass_takeoff, type.mass_takeoff_spread, type.mass_max_takeoff)
	for list: PackedFloat64Array in [liftoff_speeds, liftoff_airspeeds, takeoff_runs, tail_pitches, climb_rates]:
		list.clear()
	var results: Array[PackedFloat64Array] = []
	results.resize(count)
	_share_out(func(i: int) -> void: results[i] = _take_off_one(_plans[i]), count)
	for result: PackedFloat64Array in results:
		liftoff_speeds.append(result[0])
		liftoff_airspeeds.append(result[1])
		takeoff_runs.append(result[2])
		tail_pitches.append(result[3])
		climb_rates.append(result[4])


## One number from every landing that was not broken off.
func column(name: String) -> PackedFloat64Array:
	var values: PackedFloat64Array = []
	for i: int in landings.size():
		if went_around[i] == "":
			values.append(landings[i].get(name) as float)
	return values


static func average(values: PackedFloat64Array) -> float:
	var sum: float = 0.0
	for value: float in values:
		sum += value
	return sum / values.size()


## Furthest from zero.
static func largest(values: PackedFloat64Array) -> float:
	var most: float = 0.0
	for value: float in values:
		most = maxf(most, absf(value))
	return most


func _plan(count: int, first_seed: int, cross: float, gust: float, mass: float, spread: float, heaviest: float) -> void:
	var chance := RandomNumberGenerator.new()
	chance.seed = first_seed
	_plans.clear()
	for i: int in count:
		var heading: float = chance.randf_range(0.0, TAU)
		_plans.append({
			"seed": chance.randi(),
			"heading": heading,
			"mass": clampf(chance.randfn(mass, spread), type.mass_empty, heaviest),
			"weather": any_weather(chance, heading) if cross == 0.0 else crosswind(heading, cross, gust, i % 2 == 0),
		})


## Threads of one program slow each other down, so several test programs side by side finish sooner. They set
## ONE_CORE, so that they do not also compete with threads of their own.
func _share_out(work: Callable, count: int) -> void:
	if OS.get_environment("ONE_CORE") != "":
		for i: int in count:
			work.call(i)
		return
	var group: int = WorkerThreadPool.add_group_task(work, count, -1, true)
	WorkerThreadPool.wait_for_group_task_completion(group)


## Every flight gets its own tables. Sharing one object between processor cores makes all of them wait.
func _start(plan: Dictionary) -> Aircraft:
	var errors: PackedStringArray = []
	var own_type: AircraftType = AircraftType.load_type(type.id, errors)
	var runway := RunwayFrame.straight(plan["heading"] as float, 3000.0)
	# Exits like those on a runway of this length. The crew brakes for the first one it can reach in comfort.
	runway.exits = [1500.0, 1900.0, 2300.0, 2750.0]
	var weather: Weather = plan["weather"]
	var own_surface: Surface = Surface.load_all(errors)[weather.surface]
	var one := Aircraft.new(1, own_type, plan["mass"] as float, runway, weather, own_surface, plan["seed"] as int)
	one.substeps = substeps
	one.pilot.draw_habits()
	return one


func _land_one(plan: Dictionary) -> Aircraft:
	var one: Aircraft = _start(plan)
	one.pilot.begin_approach(one.air, 2000.0)
	var ground := GroundMap.new()
	for _i: int in TOO_LONG:
		one.tick(ground)
		var slowed: bool = one.report.touched and one.report.end_speed > 0.0 and one.report.end_speed <= LandingReport.JUDGED_DOWN_TO
		if slowed or one.pilot.phase == Pilot.Phase.GO_AROUND:
			break
	return one


## Speed over the ground and through the air at liftoff, length of the run, steepest pitch on the ground, average climb.
func _take_off_one(plan: Dictionary) -> PackedFloat64Array:
	var one: Aircraft = _start(plan)
	one.pilot.begin_takeoff(one.air, FlightModule.FIRST_PLACE, GroundMap.new())
	var ground := GroundMap.new()
	var body: Airframe = one.airframe
	var start: float = one.pilot.wheels_along()
	var result: PackedFloat64Array = [0.0, 0.0, 0.0, 0.0, 0.0]
	var from_height: float = 0.0
	var climb_time: float = 0.0
	for _i: int in TOO_LONG:
		one.tick(ground)
		var height: float = body.main_wheel_height()
		if body.on_ground:
			result[3] = maxf(result[3], body.pitch())
		elif result[0] == 0.0 and height > 0.3:
			result[0] = sqrt(body.velocity_north * body.velocity_north + body.velocity_east * body.velocity_east)
			result[1] = body.airspeed
			result[2] = one.pilot.wheels_along() - start
		if height > 10.0:
			if climb_time == 0.0:
				from_height = height
			climb_time += Aircraft.TICK
			if height > 300.0:
				result[4] = (height - from_height) / climb_time
				break
	return result
