class_name WeatherPanel
extends PanelContainer
## Wind, runway surface and light. A choice works at once, and the tower picks the runways that suit the wind.

signal changed()

const FROM: Array[String] = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
## Words, knots, and knots in gusts.
const WINDS: Array[Array] = [["Calm", 0.0, 0.0], ["10 kt", 10.0, 0.0], ["15 kt", 15.0, 0.0], ["25 kt", 25.0, 0.0], ["25 kt, gusts 35", 25.0, 35.0]]
const SURFACES: Array[String] = ["Dry", "Wet"]
## Words, the sky's name, where the sun stands in degrees from north, the strength of the photograph, and that of the rain sky at that time.
const LIGHTS: Array[Array] = [["Noon", "clouds_noon", 228.0, 0.8, 0.52], ["Afternoon", "clear_afternoon", 245.0, 0.8, 0.42]]
## The sky above a wet runway. A low sun on wet concrete hides everything behind its glare.
const RAIN_SKY: String = "overcast"

var _groups: Dictionary[String, ButtonGroup] = {}
var _runways: Label
var _k: float


func _init(k: float) -> void:
	name = "WeatherPanel"
	_k = k
	var rows: VBoxContainer = VBoxContainer.new()
	add_child(rows)
	_row(rows, "Wind from", FROM, 4, "S")
	_row(rows, "Wind", WINDS.map(func(wind: Array) -> String: return wind[0]), 3, "10 kt")
	_row(rows, "Runway surface", SURFACES, 3, "Dry")
	_row(rows, "Light", LIGHTS.map(func(light: Array) -> String: return light[0]), 3, "Noon")
	_runways = UiStyle.label("", _k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	rows.add_child(_runways)


## The weather command for these choices.
func weather() -> Dictionary:
	for wind: Array in WINDS:
		if wind[0] == _chosen("Wind"):
			return {
				"wind_from": TAU / FROM.size() * FROM.find(_chosen("Wind from")), "wind_speed": float(wind[1]) * Units.KNOT,
				"wind_gust": float(wind[2]) * Units.KNOT, "surface": _chosen("Runway surface").to_lower(),
			}
	return {}


## Name of the sky, heading of the sun in radians, and strength.
func light() -> Array:
	for each: Array in LIGHTS:
		if each[0] == _chosen("Light"):
			var rain: bool = _chosen("Runway surface") == "Wet"
			return [RAIN_SKY if rain else each[1], deg_to_rad(float(each[2])), each[4] if rain else each[3]]
	return []


## The runway ends in use, for the last line.
func show_runways(ends: PackedStringArray) -> void:
	_runways.text = "The tower uses runways %s" % " and ".join(ends)


## Picks a choice by its words, for scripted runs.
func choose(row: String, words: String) -> void:
	for button: BaseButton in _groups[row].get_buttons():
		if (button as Button).text == words:
			button.set_pressed_no_signal(true)


## Matches the buttons to a loaded game's weather without emitting changed.
func show_weather(current: Weather) -> void:
	if current == null:
		return
	var step: float = TAU / FROM.size()
	var from_index: int = posmod(roundi(current.wind_from / step), FROM.size())
	choose("Wind from", FROM[from_index])
	var speed_kt: float = current.wind_speed / Units.KNOT
	var gust_kt: float = current.wind_gust / Units.KNOT
	var best_wind: String = WINDS[0][0] as String
	var best_gap: float = INF
	for wind: Array in WINDS:
		var gap: float = absf(float(wind[1]) - speed_kt) + absf(float(wind[2]) - gust_kt)
		if gap < best_gap:
			best_gap = gap
			best_wind = wind[0] as String
	choose("Wind", best_wind)
	choose("Runway surface", "Wet" if current.surface != "dry" else "Dry")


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
		button.pressed.connect(changed.emit)
		grid.add_child(button)
