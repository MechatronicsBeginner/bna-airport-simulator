class_name OpsRules
extends RefCounted
## The numbers that the airport runs by. Each variable below is one line in data/ops/rules.tsv, where its source stands.
## Here everything is in metres and seconds.

const FILE: String = "res://data/ops/rules.tsv"
const UNITS: Dictionary[String, float] = {"m": 1.0, "s": 1.0, "s/(m/s)": 1.0, "min": 60.0, "m/s": 1.0, "m/s2": 1.0, "kt": 1852.0 / 3600.0, "1": 1.0}

var taxi_speed: float = NAN
var lane_speed: float = NAN
## Sideways, in turns.
var turn_push: float = NAN
var turn_speed: float = NAN
var stand_speed: float = NAN
var stand_distance: float = NAN
var speed_up: float = NAN
var slow_down: float = NAN
var slow_down_most: float = NAN
var tug_speed: float = NAN
var tug_speed_up: float = NAN
var push_notice: float = NAN
var start_up_least: float = NAN
var start_up_most: float = NAN

## Seconds between two aircraft on the same block.
var apart: float = NAN
var hold_gap: float = NAN
var hold_every: float = NAN
var hold_at_least_every: float = NAN
var wait_most: float = NAN
var stop_cost: float = NAN

var approach_distance: float = NAN
var approach_time: float = NAN
var approach_wind: float = NAN
var first_distance: float = NAN
## Seconds between two arrivals at the threshold, without and with a takeoff in between.
var landing_gap: float = NAN
var landing_gap_mixed: float = NAN
var takeoff_gap: float = NAN
## Seconds that the next arrival must still be away when an aircraft enters the runway, and when it begins to roll.
var line_up_before: float = NAN
var takeoff_before: float = NAN
## Seconds from the beginning of the takeoff until the aircraft is in the air.
var takeoff_roll: float = NAN
var decision_time: float = NAN
var again_after: float = NAN
## Metres past the threshold.
var exit_from: float = NAN
var roll_time: float = NAN
var unsure: float = NAN
var gate_time_least: float = NAN
var gate_time_most: float = NAN
var arrivals_an_hour: float = NAN
var filled_at_start: float = NAN
var retry: float = NAN
var most_waiting: float = NAN
var tailwind_most: float = NAN


static func load_rules(errors: PackedStringArray) -> OpsRules:
	var rules: OpsRules = OpsRules.new()
	var columns: Array[Tables.Column] = [Tables.text("name"), Tables.number("value", "", -1.0e6, 1.0e6), Tables.text("unit"), Tables.text("source")]
	for row: Dictionary in Tables.load_table(FILE, columns, errors):
		var known: Variant = rules.get(str(row["name"]))
		if known is not float or not UNITS.has(row["unit"]):
			errors.append("%s: nobody uses %s in %s" % [FILE, row["name"], row["unit"]])
			continue
		rules.set(str(row["name"]), float(row["value"]) * UNITS[row["unit"]])
	for each: Dictionary in rules.get_property_list():
		if int(each["usage"]) & PROPERTY_USAGE_SCRIPT_VARIABLE and is_nan(float(rules.get(str(each["name"])))):
			errors.append("%s: %s is missing" % [FILE, each["name"]])
	return rules
