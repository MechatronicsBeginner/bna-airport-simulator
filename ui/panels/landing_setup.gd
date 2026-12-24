class_name LandingSetup
extends PanelContainer
## The choices for the next landing: runway, wind, weight, runway surface and light.

signal start_asked()

const RUNWAYS: Array[String] = ["2L", "2C", "2R", "13", "20R", "20C", "20L", "31"]
## Words, where the wind comes from in degrees right of the landing direction, knots, and knots in gusts.
const WINDS: Array[Array] = [
	["Calm", 0.0, 0.0, 0.0], ["10 kt ahead", 20.0, 10.0, 0.0], ["15 kt across", -80.0, 15.0, 0.0],
	["25 kt across", 90.0, 25.0, 0.0], ["25 kt, gusts 35", 60.0, 25.0, 35.0],
]
const WEIGHTS: Array[String] = ["Light", "Usual", "Heavy"]
const SURFACES: Array[String] = ["Dry", "Wet"]
## Words, the sky's name, where the sun stands in degrees from north, the strength of the photograph, and that of the rain sky at that time.
const LIGHTS: Array[Array] = [["Noon", "clouds_noon", 228.0, 0.8, 0.52], ["Afternoon", "clear_afternoon", 245.0, 0.8, 0.42]]
## The sky above a wet runway. A low sun on wet concrete hides everything behind its glare.
const RAIN_SKY: String = "overcast"

var _groups: Dictionary[String, ButtonGroup] = {}
var _k: float


func _init(k: float) -> void:
	name = "LandingSetup"
	_k = k
	var rows: VBoxContainer = VBoxContainer.new()
	add_child(rows)
	_row(rows, "Runway", RUNWAYS, 4, "20R")
	_row(rows, "Wind", WINDS.map(func(wind: Array) -> String: return wind[0]), 3, "10 kt ahead")
	_row(rows, "Weight", WEIGHTS, 3, "Usual")
	_row(rows, "Runway surface", SURFACES, 3, "Dry")
	_row(rows, "Light", LIGHTS.map(func(light: Array) -> String: return light[0]), 3, "Noon")
	var start: Button = UiStyle.button("Start this landing", k)
	start.add_theme_stylebox_override("normal", _strong(UiStyle.ACCENT))
	start.add_theme_stylebox_override("hover", _strong(UiStyle.ACCENT.lightened(0.15)))
	start.add_theme_stylebox_override("pressed", _strong(UiStyle.ACCENT.darkened(0.15)))
	for state: String in ["font_color", "font_hover_color", "font_pressed_color"]:
		start.add_theme_color_override(state, Color(0.08, 0.09, 0.11))
	start.pressed.connect(start_asked.emit)
	rows.add_child(start)


func runway() -> String:
	return _chosen("Runway")


## The weather command for these choices. `heading` is the landing direction in radians.
func weather(heading: float) -> Dictionary:
	for wind: Array in WINDS:
		if wind[0] == _chosen("Wind"):
			return {
				"wind_from": fposmod(heading + deg_to_rad(float(wind[1])), TAU), "wind_speed": float(wind[2]) * Units.KNOT,
				"wind_gust": float(wind[3]) * Units.KNOT, "surface": _chosen("Runway surface").to_lower(),
			}
	return {}


## Kilograms, or 0 for whatever the day brings.
func mass(type: AircraftType) -> float:
	match _chosen("Weight"):
		"Light":
			return type.mass_landing - 2.5 * type.mass_landing_spread
		"Heavy":
			return type.mass_max_landing
	return 0.0


## Name of the sky, heading of the sun in radians, and strength.
func light() -> Array:
	for each: Array in LIGHTS:
		if each[0] == _chosen("Light"):
			var rain: bool = _chosen("Runway surface") == "Wet"
			return [RAIN_SKY if rain else each[1], deg_to_rad(float(each[2])), each[4] if rain else each[3]]
	return []


## Picks a choice by its words, for scripted runs.
func choose(row: String, words: String) -> void:
	for button: BaseButton in _groups[row].get_buttons():
		if (button as Button).text == words:
			button.button_pressed = true


func _chosen(row: String) -> String:
	return (_groups[row].get_pressed_button() as Button).text


func _row(rows: VBoxContainer, title: String, words: Array, columns: int, usual: String) -> void:
	rows.add_child(UiStyle.label(title, _k, UiStyle.SMALL_SIZE, UiStyle.QUIET))
	var grid: GridContainer = GridContainer.new()
	grid.columns = columns
	rows.add_child(grid)
	var group: ButtonGroup = ButtonGroup.new()
	_groups[title] = group
	for each: String in words:
		var button: Button = UiStyle.button(each, _k, true)
		button.button_group = group
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.set_pressed_no_signal(each == usual)
		grid.add_child(button)


func _strong(colour: Color) -> StyleBoxFlat:
	return UiStyle.box(colour, 7.0 * _k, 8.0 * _k)
