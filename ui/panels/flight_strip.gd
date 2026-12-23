class_name FlightStrip
extends PanelContainer
## What the followed aircraft does right now: name, speed, height, climb and the way to its runway.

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
	row.add_theme_constant_override("separation", roundi(20.0 * k))
	add_child(row)
	var who: VBoxContainer = VBoxContainer.new()
	who.add_theme_constant_override("separation", 0)
	who.custom_minimum_size.x = 140.0 * k
	row.add_child(who)
	_name = UiStyle.label("", k, 16)
	_about = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	who.add_child(_name)
	who.add_child(_about)
	for _i: int in 4:
		var cell: VBoxContainer = VBoxContainer.new()
		cell.add_theme_constant_override("separation", 0)
		cell.custom_minimum_size.x = 112.0 * k
		row.add_child(cell)
		var value: Label = UiStyle.label("", k, 18)
		var title: Label = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
		cell.add_child(value)
		cell.add_child(title)
		_values.append(value)
		_names.append(title)


## `wheels` is the height of the main wheels above the ground, and `to_go` the way to the threshold, in metres.
func show_flight(state: AircraftState, type_name: String, wheels: float, to_go: float, delta: float) -> void:
	_wait -= delta
	if _wait > 0.0:
		return
	_wait = 1.0 / READABLE
	_name.text = state.callsign
	_about.text = "%s, runway %s" % [type_name, state.runway]
	var ground_speed: float = sqrt(state.velocity_east * state.velocity_east + state.velocity_north * state.velocity_north)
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


func show_parked() -> void:
	_name.text = "737-800"
	_about.text = "parked at its gate"
	for index: int in 4:
		_fill(index, "", "")


func _fill(index: int, value: String, title: String) -> void:
	_values[index].text = value
	_names[index].text = title
	(_values[index].get_parent() as Control).visible = value != ""
