class_name FlightStrip
extends PanelContainer
## What the followed aircraft does right now: name, speed, height, climb and the way to its runway or gate.

## Numbers that change faster than this many times a second cannot be read.
const READABLE: float = 6.0

var _name: Label
var _about: Label
var _values: Array[Label] = []
var _names: Array[Label] = []
var _wait: float = 0.0


func _init(k: float) -> void:
	name = "FlightStrip"
	var row: HBoxContainer = HBoxContainer.new()
	row.add_theme_constant_override("separation", roundi(14.0 * k))
	add_child(row)
	var who: VBoxContainer = VBoxContainer.new()
	who.add_theme_constant_override("separation", 0)
	who.custom_minimum_size.x = 230.0 * k
	row.add_child(who)
	_name = UiStyle.label("", k, 16)
	_about = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	who.add_child(_name)
	who.add_child(_about)
	for _i: int in 4:
		var cell: VBoxContainer = VBoxContainer.new()
		cell.add_theme_constant_override("separation", 0)
		cell.custom_minimum_size.x = 106.0 * k
		row.add_child(cell)
		var value: Label = UiStyle.label("", k, 18)
		var title: Label = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
		cell.add_child(value)
		cell.add_child(title)
		_values.append(value)
		_names.append(title)


## `wheels` is the height of the main wheels above the ground, and `to_go` the way to the threshold, in metres. `time` is in milliseconds of
## game time.
func show_flight(visit: Visit, state: AircraftState, wheels: float, to_go: float, time: float, delta: float) -> void:
	_wait -= delta
	if _wait > 0.0:
		return
	_wait = 1.0 / READABLE
	_name.text = visit.callsign
	_about.text = _where(visit, state, time)
	var ground_speed: float = sqrt(state.velocity_east * state.velocity_east + state.velocity_north * state.velocity_north)
	if visit.is_on_ground():
		var until: String = FlightWords.until(visit, state, to_go, time)
		_fill(0, "%d kt" % Units.knots(ground_speed) if visit.phase != Visit.Phase.PARKED else "", "over the ground")
		_fill(1, until.get_slice(" in ", 1) if until.contains(" in ") else "", "to the gate" if visit.phase == Visit.Phase.TAXI_IN else "until it leaves")
		_fill(2, "", "")
		_fill(3, "", "")
		return
	var grounded: bool = state.leg_load[0] + state.leg_load[1] > 0.0
	if grounded:
		_fill(0, "%d kt" % Units.knots(ground_speed), "over the ground")
		_fill(1, "0 ft", "above the ground")
		_fill(2, "", "")
		_fill(3, "%s ft" % Units.grouped(Units.feet(-to_go)), "past the threshold")
		return
	_fill(0, "%d kt" % Units.knots(state.indicated_speed), "airspeed")
	var height: int = Units.feet(maxf(wheels, 0.0))
	_fill(1, "%s ft" % Units.grouped(height if height < 100 else roundi(height / 10.0) * 10), "above the ground")
	_fill(2, "%s ft/min" % Units.grouped(roundi(Units.feet_per_minute(state.velocity_up) / 10.0) * 10), "climb" if state.velocity_up > 0.0 else "sink")
	if to_go > 0.0:
		_fill(3, "%.1f nm" % (to_go / Units.NAUTICAL_MILE), "to the runway")
	else:
		_fill(3, "%s ft" % Units.grouped(Units.feet(-to_go)), "past the threshold")


## A new aircraft must show at once.
func start_over() -> void:
	_wait = 0.0


## For an aircraft without a flight, which stays at this gate all day, or while nobody is there to look at.
func show_scenery(waits: bool, gate: String) -> void:
	_name.text = "Next landing" if waits else "737-800"
	_about.text = "nobody is on approach yet" if waits else "parked at gate %s for the day, no flight" % gate
	for index: int in 4:
		_fill(index, "", "")


static func _where(visit: Visit, state: AircraftState, time: float) -> String:
	var words: String = FlightWords.doing(visit, state, time)
	match visit.phase:
		Visit.Phase.APPROACH, Visit.Phase.ROLLOUT:
			return "%s, gate %s" % [words, visit.gate]
		Visit.Phase.TAXI_IN:
			return "%s, gate %s" % [words, visit.gate] if words.begins_with("gives way") else "%s to gate %s" % [words, visit.gate]
		Visit.Phase.PARKED:
			return "at gate %s" % visit.gate
	return words


func _fill(index: int, value: String, title: String) -> void:
	_values[index].text = value
	_names[index].text = title
	(_values[index].get_parent() as Control).visible = value != ""
