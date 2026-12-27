class_name AircraftType
extends RefCounted
## The numbers that make one type of aircraft fly the way it does.
##
## Each variable below is one line in data/aircraft/<id>.tsv, where its source stands. Angles
## arrive here in radians. Force and moment numbers are the usual coefficients: multiply by air
## pressure and wing area, and for moments by span or chord.

const FOLDER: String = "res://data/aircraft/"
const GRAVITY: float = 9.80665
const SEA_LEVEL_DENSITY: float = 1.225
const UNITS: Dictionary[String, float] = {
	"m": 1.0, "m2": 1.0, "kg": 1.0, "kg m2": 1.0, "s": 1.0, "1/s": 1.0, "s/m": 1.0, "N": 1.0, "N/m": 1.0,
	"N s/m": 1.0, "N s2/m2": 1.0, "1": 1.0, "1/rad": 1.0, "deg": PI / 180.0, "kg m": 1.0, "1/m": 1.0,
}


class FlapSetting:
	## The number on the lever, which is also the flap angle in degrees.
	var setting: float
	var lift_zero: float
	var lift_max: float
	var drag: float


var id: String
var flap_settings: Array[FlapSetting] = []

var length: float
var span: float
var wing_area: float
var chord: float
var wheelbase: float
var track: float
var nose_share: float
var cg_height: float
## Which way the nose points when parked. Negative looks down.
var parked_pitch: float
var wing_height: float
var engine_side: float
var engine_drop: float
var tail_back: float
var tail_height: float

var mass_empty: float
var mass_max_landing: float
var mass_max_takeoff: float
var mass_landing: float
var mass_landing_spread: float
var mass_takeoff: float
var mass_takeoff_spread: float
var gyration_roll: float
var gyration_pitch: float
var gyration_yaw: float

var lift_slope: float
var lift_per_elevator: float
var ground_lift: float
var drag_per_lift2: float
var drag_gear: float
var drag_spoiler: float
var lift_loss_spoiler: float

var pitch_per_angle: float
var pitch_per_rate: float
var pitch_per_elevator: float
var pitch_per_stabilizer: float
var pitch_ground: float
var pitch_spoiler: float

var side_per_slip: float
var side_per_rudder: float
var roll_per_slip: float
var roll_per_slip_lift: float
var roll_per_rate: float
var roll_per_yaw_lift: float
var roll_per_aileron: float
var roll_per_rudder: float
var yaw_per_slip: float
var yaw_per_rate: float
var yaw_per_roll_lift: float
var yaw_per_rudder: float
var yaw_per_aileron: float
var elevator_limit: float
var rudder_limit: float
var stabilizer_limit: float

var thrust_max: float
var thrust_exponent: float
var thrust_loss_mach: float
var thrust_loss_mach2: float
var fan_idle_air: float
## Turns a second at full speed.
var fan_turns: float
var fan_idle_ground: float
var fan_takeoff: float
var fan_up_base: float
var fan_up_gain: float
var fan_down: float
var reverse_base: float
var reverse_per_speed: float
var reverse_fan: float
var reverse_time: float

var main_stroke: float
var main_air_length: float
var main_preload: float
var main_damping: float
var main_damping_in: float
var main_damping_out: float
var main_tyre_stiffness: float
var main_tyre_radius: float
var main_wheel_inertia: float
var nose_stroke: float
var nose_air_length: float
var nose_preload: float
var nose_damping: float
var nose_damping_in: float
var nose_damping_out: float
var nose_tyre_stiffness: float
var nose_tyre_radius: float
var nose_wheel_inertia: float
var air_exponent: float
var metering: float
var tyre_cornering: float
var brake_force_max: float
var steer_pedal: float
var steer_tiller: float
var approach_margin: float

## The slowest swing of one wing, as if all of it happened at the tip, and the nodding of an engine on its pylon.
var wing_bend_stiffness: float
var wing_bend_mass: float
var wing_bend_weight: float
var wing_bend_lift: float
var wing_bend_roll: float
var wing_bend_aileron: float
var wing_bend_air: float
var wing_bend_damping: float
var engine_mass: float
var engine_mount_ahead: float
var engine_mount_above: float
var engine_mount_turning: float
var engine_nod_rate: float
var engine_nod_damping: float


## Every type that has a table, in alphabetical order.
static func all_ids() -> PackedStringArray:
	var ids: PackedStringArray = []
	for file: String in DirAccess.get_files_at(FOLDER):
		if file.ends_with(".tsv") and not file.ends_with("_flaps.tsv"):
			ids.append(file.get_basename())
	ids.sort()
	return ids



static func load_type(p_id: String, errors: PackedStringArray) -> AircraftType:
	var type := AircraftType.new()
	type.id = p_id
	type._load_numbers(errors)
	type._load_flaps(errors)
	return type


func lift_zero(setting: float) -> float:
	var i: int = _flap_index(setting)
	return lerpf(flap_settings[i].lift_zero, flap_settings[i + 1].lift_zero, _flap_share(i, setting))


func lift_max(setting: float) -> float:
	var i: int = _flap_index(setting)
	return lerpf(flap_settings[i].lift_max, flap_settings[i + 1].lift_max, _flap_share(i, setting))


func flap_drag(setting: float) -> float:
	var i: int = _flap_index(setting)
	return lerpf(flap_settings[i].drag, flap_settings[i + 1].drag, _flap_share(i, setting))


## Slowest speed at which the wing can still carry the aircraft, as the airspeed indicator shows it.
func stall_speed(mass: float, setting: float) -> float:
	return sqrt(2.0 * mass * GRAVITY / (SEA_LEVEL_DENSITY * wing_area * lift_max(setting)))


## Vref, the speed over the threshold that the manuals give for a landing.
func reference_speed(mass: float, setting: float) -> float:
	return approach_margin * stall_speed(mass, setting)


## Distance from the centre of gravity back to the main wheels.
func main_back() -> float:
	return nose_share * wheelbase


## How far a leg is pressed in under a steady load.
func strut_under(load: float, breakaway: float, air_length: float) -> float:
	if load <= breakaway:
		return 0.0
	return air_length * (1.0 - pow(breakaway / load, 1.0 / air_exponent))


## How far a leg and its tyres are pressed in, in this order, when the aircraft stands still at its landing weight.
func parked_leg(nose: bool) -> PackedFloat64Array:
	var load: float = mass_landing * GRAVITY * (nose_share if nose else (1.0 - nose_share) / 2.0)
	var strut: float = strut_under(load, nose_preload if nose else main_preload, nose_air_length if nose else main_air_length)
	return [strut, load / (nose_tyre_stiffness if nose else main_tyre_stiffness)]


## From the centre of gravity down to the bottom of a tyre while the leg hangs free. Parked, the legs are pressed
## in just enough to put the centre of gravity at its height.
func leg_hang(nose: bool) -> float:
	var pressed: PackedFloat64Array = parked_leg(nose)
	return cg_height + (wheelbase - main_back() if nose else -main_back()) * tan(parked_pitch) + pressed[0] + pressed[1]


## Puts an aircraft on its three legs, on ground that is neither level nor flat. `east` and `north` are the place of its nose wheel, `ground`
## gives the height of the ground for east and north. The nose leg gives way by `dip` metres more than at rest.
func stand(state: AircraftState, east: float, north: float, heading: float, ground: Callable, dip: float = 0.0) -> void:
	var ahead_east: float = sin(heading)
	var ahead_north: float = cos(heading)
	var to_nose: float = wheelbase - main_back()
	state.east = east - ahead_east * to_nose
	state.north = north - ahead_north * to_nose
	var nose: float = float(ground.call(east, north)) - dip
	var main: float = float(ground.call(east - ahead_east * wheelbase, north - ahead_north * wheelbase))
	state.face(heading, parked_pitch + atan((nose - main) / wheelbase))
	state.height = lerpf(main, nose, main_back() / wheelbase) + cg_height
	state.wing_bend_left = wing_bend(0.0)
	state.wing_bend_right = state.wing_bend_left
	for leg: int in 3:
		var pressed: PackedFloat64Array = parked_leg(leg == 2)
		state.leg_strut[leg] = pressed[0] + (dip if leg == 2 else 0.0)
		state.leg_tyre[leg] = pressed[1]


## How far a wing tip stands above the shape the wing has without any load, in a steady state. Lift in newtons, for both wings.
func wing_bend(lift: float) -> float:
	return (wing_bend_lift * lift / 2.0 - wing_bend_weight * GRAVITY) / wing_bend_stiffness


func _flap_index(setting: float) -> int:
	for i: int in range(flap_settings.size() - 2, 0, -1):
		if setting >= flap_settings[i].setting:
			return i
	return 0


func _flap_share(i: int, setting: float) -> float:
	var low: float = flap_settings[i].setting
	return clampf((setting - low) / (flap_settings[i + 1].setting - low), 0.0, 1.0)


func _load_numbers(errors: PackedStringArray) -> void:
	var path: String = FOLDER + id + ".tsv"
	var columns: Array[Tables.Column] = [
		Tables.text("name"), Tables.number("value", "", -INF, INF), Tables.text("unit"),
		Tables.number("low", "", -INF, INF), Tables.number("high", "", -INF, INF), Tables.text("source"),
	]
	var waiting: Dictionary[String, bool] = {}
	for property: Dictionary in (get_script() as Script).get_script_property_list():
		if property["type"] == TYPE_FLOAT:
			waiting[property["name"]] = true
	for row: Dictionary in Tables.load_table(path, columns, errors):
		var name: String = row["name"]
		var value: float = row["value"]
		var unit: String = row["unit"]
		if not waiting.erase(name):
			errors.append("%s: %s is unknown or appears twice" % [path, name])
			continue
		if value < row["low"] or value > row["high"]:
			errors.append("%s: %s is %s, outside %s to %s" % [path, name, value, row["low"], row["high"]])
		if row["source"] == "":
			errors.append("%s: %s has no source" % [path, name])
		if not UNITS.has(unit):
			errors.append("%s: %s has the unknown unit \"%s\"" % [path, name, unit])
			continue
		set(name, value * UNITS[unit])
	for name: String in waiting:
		errors.append("%s: %s is missing" % [path, name])


func _load_flaps(errors: PackedStringArray) -> void:
	var path: String = FOLDER + id + "_flaps.tsv"
	var columns: Array[Tables.Column] = [
		Tables.number("setting", "deg", 0.0, 60.0), Tables.number("lift_zero", "1", -0.5, 2.0),
		Tables.number("lift_max", "1", 1.0, 4.0), Tables.number("drag", "1", 0.0, 0.3),
	]
	for row: Dictionary in Tables.load_table(path, columns, errors):
		var flap := FlapSetting.new()
		flap.setting = row["setting"]
		flap.lift_zero = row["lift_zero"]
		flap.lift_max = row["lift_max"]
		flap.drag = row["drag"]
		if not flap_settings.is_empty() and flap.setting <= flap_settings[-1].setting:
			errors.append("%s: settings must grow from line to line" % path)
		flap_settings.append(flap)
	if flap_settings.size() < 2:
		errors.append("%s needs at least two settings" % path)
