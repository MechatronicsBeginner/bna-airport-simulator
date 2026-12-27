class_name TimeBar
extends VBoxContainer
## Pause, game clock, speed buttons, follow next landing, and the skip menu.

signal pause_asked()
signal speed_asked(speed: int)
signal next_asked()
signal skip_asked(goal: SkipAhead.Goal)

const SKIP_ITEMS: Array[Array] = [
	[SkipAhead.Goal.LANDING, "Next landing"],
	[SkipAhead.Goal.MORNING, "Next morning"],
	[SkipAhead.Goal.PROBLEM, "Next problem"],
	[SkipAhead.Goal.SEASON, "Skip season"],
]

var _clock_label: Label
var _pause: Button
var _speeds: Dictionary[int, Button] = {}
var _skip_toggle: Button
var _skip_menu: PanelContainer
var _skip_buttons: Dictionary[SkipAhead.Goal, Button] = {}


func _init(k: float) -> void:
	name = "TimeBar"
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_constant_override("separation", roundi(6.0 * k))

	var top: PanelContainer = PanelContainer.new()
	top.size_flags_horizontal = Control.SIZE_SHRINK_END
	add_child(top)
	var row: HBoxContainer = HBoxContainer.new()
	top.add_child(row)

	_clock_label = UiStyle.label("", k, UiStyle.TEXT_SIZE, UiStyle.QUIET)
	_clock_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_clock_label.custom_minimum_size.x = 100.0 * k
	row.add_child(_clock_label)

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

	var next: Button = UiStyle.button("Follow next", k)
	next.pressed.connect(next_asked.emit)
	row.add_child(next)

	_skip_toggle = UiStyle.button("Skip", k, true)
	_skip_toggle.toggled.connect(func(on: bool) -> void: _skip_menu.visible = on)
	row.add_child(_skip_toggle)

	_skip_menu = PanelContainer.new()
	_skip_menu.name = "SkipMenu"
	_skip_menu.visible = false
	_skip_menu.size_flags_horizontal = Control.SIZE_SHRINK_END
	add_child(_skip_menu)
	var menu_row: HBoxContainer = HBoxContainer.new()
	_skip_menu.add_child(menu_row)
	for item: Array in SKIP_ITEMS:
		var goal: SkipAhead.Goal = item[0] as SkipAhead.Goal
		var button: Button = UiStyle.button(item[1] as String, k)
		button.pressed.connect(func() -> void:
			close_skip_menu()
			skip_asked.emit(goal))
		menu_row.add_child(button)
		_skip_buttons[goal] = button


func show_clock(paused: bool, speed: int, time_ms: float = -1.0) -> void:
	_pause.set_pressed_no_signal(paused)
	_pause.text = "Resume" if paused else "Pause"
	_speeds[speed].set_pressed_no_signal(true)
	if time_ms >= 0.0:
		_clock_label.text = FlightWords.day_clock(time_ms)


## Enables or disables the skip menu (disabled during a replay).
func set_skip_enabled(enabled: bool) -> void:
	_skip_toggle.disabled = not enabled
	for button: Button in _skip_buttons.values():
		button.disabled = not enabled
	if not enabled:
		close_skip_menu()


## Closes the skip menu dropdown.
func close_skip_menu() -> void:
	_skip_toggle.set_pressed_no_signal(false)
	_skip_menu.visible = false


## Returns the Skip toggle button, for tests.
func skip_toggle() -> Button:
	return _skip_toggle


## Returns one of the four skip buttons, for tests.
func skip_button(goal: SkipAhead.Goal) -> Button:
	return _skip_buttons.get(goal)
