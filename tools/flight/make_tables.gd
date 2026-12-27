extends SceneTree
## Flies landings and takeoffs by the full physics for many kinds of weather and weights, and writes how long they take into
## data/flight_tables. Flights that nobody watches follow these tables, see flight/flight_tables.gd. Run it again after every change in flight/
## or data/aircraft/.
##
## Work for all processor cores, about 15 minutes with four of them:
##   for p in 0 1 2 3; do G --headless --path . --script res://tools/flight/make_tables.gd -- part=$p of=4 & done; wait
##   G --headless --path . --script res://tools/flight/make_tables.gd -- join=4
## Other arguments: flights=30 (of each kind), type=b738.

const HEADWINDS: Array[float] = [-2.5, 0.0, 5.0, 10.0, 15.0]
const CROSSWINDS: Array[float] = [0.0, 5.0, 10.0]
const SURFACES: Array[String] = ["dry", "wet", "very wet"]
## Weights as the usual one and this many times its spread to either side.
const WEIGHTS: Array[float] = [-1.0, 0.0, 1.0]
## Of the landings of each kind so many begin where the tower's approaches begin, the others close to the runway, because the way there is
## always the same.
const WHOLE_APPROACHES: int = 3
const FAR: float = 15000.0
const NEAR: float = 2500.0
## Where the first exits of the airport's runways lie that a 737 can take: 2228 to 2280 m past the threshold.
const EXIT: float = 2255.0
const LENGTH: float = 3300.0
const TAKEOFFS: int = 10
## Ticks after which something has gone wrong.
const TOO_LONG: int = 40000
const PARTS: String = "res://build/flight_tables/"

var _type: AircraftType
var _surfaces: Dictionary[String, Surface]
var _ground: GroundMap = GroundMap.new()


func _init() -> void:
	var options: Dictionary[String, String] = {"part": "0", "of": "1", "join": "0", "flights": "30", "type": "b738"}
	for argument: String in OS.get_cmdline_user_args():
		options[argument.get_slice("=", 0)] = argument.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(PARTS)
	if int(options["join"]) > 0:
		for kind: String in ["landings", "takeoffs"]:
			_join(options["type"], kind, int(options["join"]))
		quit()
		return
	var errors: PackedStringArray = []
	_type = AircraftType.load_type(options["type"], errors)
	_surfaces = Surface.load_all(errors)
	assert(errors.is_empty(), "\n".join(errors))
	var landings: PackedStringArray = []
	var takeoffs: PackedStringArray = []
	var number: int = 0
	for weight: float in WEIGHTS:
		for headwind: float in HEADWINDS:
			for surface: String in SURFACES:
				for crosswind: float in CROSSWINDS:
					if number % int(options["of"]) == int(options["part"]):
						landings.append("%d\t%s" % [number, _landings(weight, headwind, crosswind, surface, int(options["flights"]), number)])
					number += 1
				if number % int(options["of"]) == int(options["part"]):
					takeoffs.append("%d\t%s" % [number, _takeoffs(weight, headwind, surface, number)])
	_store("%s_landings_%s" % [options["type"], options["part"]], landings)
	_store("%s_takeoffs_%s" % [options["type"], options["part"]], takeoffs)
	quit()


func _landings(weight: float, headwind: float, crosswind: float, surface: String, count: int, seed_number: int) -> String:
	var mass: float = _type.mass_landing + weight * _type.mass_landing_spread
	var chance: RandomNumberGenerator = RandomNumberGenerator.new()
	chance.seed = seed_number + 1
	var approach: PackedFloat64Array = []
	var touch_time: PackedFloat64Array = []
	var touch_place: PackedFloat64Array = []
	var touch_speed: PackedFloat64Array = []
	var roll: PackedFloat64Array = []
	var end_speed: PackedFloat64Array = []
	var around: int = 0
	for index: int in count:
		var one: Aircraft = _aircraft(mass, headwind, crosswind if index % 2 == 0 else -crosswind, surface, chance.randi())
		var whole: bool = index < WHOLE_APPROACHES
		one.pilot.begin_approach(one.air, FAR if whole else NEAR)
		one.pilot.leave_at([[EXIT, OpsModule.EXIT_SPEED]])
		var over: float = -1.0
		var time: float = 0.0
		for _tick: int in TOO_LONG:
			one.tick(_ground)
			time += Aircraft.TICK
			if over < 0.0 and one.pilot.wheels_along() >= 0.0:
				over = time
				if whole:
					approach.append(time)
			if one.report.touched and touch_time.size() < roll.size() + 1:
				touch_time.append(time - over)
				touch_place.append(one.report.place)
				touch_speed.append(one.report.ground_speed)
			if one.pilot.phase == Pilot.Phase.GO_AROUND:
				around += 1
				touch_time.resize(roll.size())
				touch_place.resize(roll.size())
				touch_speed.resize(roll.size())
				break
			if one.pilot.phase == Pilot.Phase.ROLLOUT and one.pilot.wheels_along() >= one.pilot.exit_place:
				roll.append(time - over)
				end_speed.append(one.pilot.ground_speed())
				break
	return "\t".join(["%.0f" % mass, "%.1f" % headwind, "%.1f" % crosswind, surface, "%.1f" % _mean(approach), "%.2f" % _mean(touch_time),
		"%.0f" % _mean(touch_place), "%.1f" % _mean(touch_speed), "%.1f" % _mean(roll), "%.2f" % _spread(roll), "%.1f" % _mean(end_speed),
		"%.1f" % (100.0 * around / count)])


func _takeoffs(weight: float, headwind: float, surface: String, seed_number: int) -> String:
	var mass: float = _type.mass_takeoff + weight * _type.mass_takeoff_spread
	var chance: RandomNumberGenerator = RandomNumberGenerator.new()
	chance.seed = seed_number + 1000
	var airborne: PackedFloat64Array = []
	var place: PackedFloat64Array = []
	var speed: PackedFloat64Array = []
	var gone: PackedFloat64Array = []
	for _index: int in TAKEOFFS:
		var one: Aircraft = _aircraft(mass, headwind, 0.0, surface, chance.randi())
		one.pilot.begin_takeoff(one.air, FlightModule.FIRST_PLACE, _ground)
		var start: float = one.pilot.wheels_along()
		var time: float = 0.0
		var up: float = -1.0
		for _tick: int in TOO_LONG:
			one.tick(_ground)
			time += Aircraft.TICK
			if up < 0.0 and one.pilot.phase == Pilot.Phase.CLIMB:
				up = time
				airborne.append(time)
				place.append(one.pilot.wheels_along() - start)
				speed.append(one.pilot.ground_speed())
			if FlightModule.has_left(one):
				gone.append(time - up)
				break
	return "\t".join(["%.0f" % mass, "%.1f" % headwind, surface, "%.1f" % _mean(airborne), "%.2f" % _spread(airborne), "%.0f" % _mean(place),
		"%.1f" % _mean(speed), "%.1f" % _mean(gone)])


func _aircraft(mass: float, headwind: float, crosswind: float, surface: String, seed_number: int) -> Aircraft:
	var runway: RunwayFrame = RunwayFrame.straight(0.0, LENGTH)
	var weather: Weather = Weather.new()
	weather.wind_speed = sqrt(headwind * headwind + crosswind * crosswind)
	weather.wind_from = atan2(crosswind, headwind)
	weather.surface = surface
	var one: Aircraft = Aircraft.new(1, _type, mass, runway, weather, _surfaces[surface], seed_number)
	one.pilot.draw_habits()
	return one


static func _mean(values: PackedFloat64Array) -> float:
	var sum: float = 0.0
	for value: float in values:
		sum += value
	return sum / maxi(values.size(), 1)


static func _spread(values: PackedFloat64Array) -> float:
	var mean: float = _mean(values)
	var sum: float = 0.0
	for value: float in values:
		sum += (value - mean) ** 2
	return sqrt(sum / maxi(values.size() - 1, 1))


static func _store(name: String, lines: PackedStringArray) -> void:
	var file: FileAccess = FileAccess.open(PARTS + name + ".tsv", FileAccess.WRITE)
	file.store_string("\n".join(lines))


func _join(type_id: String, kind: String, parts: int) -> void:
	var rows: Dictionary[int, String] = {}
	for part: int in parts:
		for line: String in FileAccess.get_file_as_string("%s%s_%s_%d.tsv" % [PARTS, type_id, kind, part]).split("\n", false):
			rows[int(line.get_slice("\t", 0))] = line.substr(line.find("\t") + 1)
	var numbers: Array[int] = rows.keys()
	numbers.sort()
	var file: FileAccess = FileAccess.open(FlightTables.FOLDER + "%s_%s.tsv" % [type_id, kind], FileAccess.WRITE)
	file.store_line("# Made by tools/flight/make_tables.gd from the full flight physics; do not edit.")
	file.store_line("\t".join(FlightTables.headers(kind)))
	for number: int in numbers:
		file.store_line(rows[number])
	print("%s: %d rows" % [kind, numbers.size()])
