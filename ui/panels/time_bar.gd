class_name TimeBar
extends PanelContainer
## Pause, the speed of the game, and the next landing.

signal pause_asked()
signal speed_asked(speed: int)
signal next_asked()

var _pause: Button
var _speeds: Dictionary[int, Button] = {}


func _init(k: float) -> void:
	name = "TimeBar"
	var row: HBoxContainer = HBoxContainer.new()
	add_child(row)
	_pause = UiStyle.button("Pause", k, true)
	_pause.custom_minimum_size.x = 70.0 * k
	_pause.pressed.connect(pause_asked.emit)
	row.add_child(_pause)
	var group: ButtonGroup = ButtonGroup.new()
	for speed: int in PlayClock.SPEEDS:
		var button: Button = UiStyle.button("%d×" % speed, k, true)
		button.button_group = group
		button.pressed.connect(speed_asked.emit.bind(speed))
		row.add_child(button)
		_speeds[speed] = button
	var next: Button = UiStyle.button("Next landing", k)
	next.pressed.connect(next_asked.emit)
	row.add_child(next)


func show_clock(paused: bool, speed: int) -> void:
	_pause.set_pressed_no_signal(paused)
	_pause.text = "Resume" if paused else "Pause"
	_speeds[speed].set_pressed_no_signal(true)
