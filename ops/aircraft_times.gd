class_name AircraftTimes
extends RefCounted
## How long one type of aircraft takes for what the airport has to plan ahead. Each variable is a column of data/ops/aircraft_times.tsv, where its
## source stands. Seconds and metres.

const FILE: String = "res://data/ops/aircraft_times.tsv"
const MINUTE: float = 60.0

## From the beginning of the approach to the threshold in calm air, and how much longer for each m/s of headwind.
var approach_time: float
var approach_wind: float
## From the threshold to the exit.
var roll_time: float
## Past the threshold.
var exit_from: float
## From the clearance until it is in the air.
var takeoff_roll: float
var gate_time_least: float
var gate_time_most: float


## The times of every type that can fly here.
static func load_all(types: Array[String], errors: PackedStringArray) -> Dictionary[String, AircraftTimes]:
	var all: Dictionary[String, AircraftTimes] = {}
	var columns: Array[Tables.Column] = [Tables.text("type"), Tables.number("approach_time", "s", 30.0, 1200.0),
		Tables.number("approach_wind", "s/(m/s)", 0.0, 60.0), Tables.number("roll_time", "s", 10.0, 300.0), Tables.number("exit_from", "m", 300.0, 4000.0),
		Tables.number("takeoff_roll", "s", 10.0, 300.0), Tables.number("gate_time_least", "min", 10.0, 600.0),
		Tables.number("gate_time_most", "min", 10.0, 600.0)]
	for row: Dictionary in Tables.load_table(FILE, columns, errors):
		var one: AircraftTimes = AircraftTimes.new()
		one.approach_time = row["approach_time"]
		one.approach_wind = row["approach_wind"]
		one.roll_time = row["roll_time"]
		one.exit_from = row["exit_from"]
		one.takeoff_roll = row["takeoff_roll"]
		one.gate_time_least = float(row["gate_time_least"]) * MINUTE
		one.gate_time_most = float(row["gate_time_most"]) * MINUTE
		if one.gate_time_least > one.gate_time_most:
			errors.append("%s: the shortest time at the gate is longer than the longest for %s" % [FILE, row["type"]])
		all[str(row["type"])] = one
	for type_id: String in types:
		if not all.has(type_id):
			errors.append("%s: %s is missing" % [FILE, type_id])
	return all
