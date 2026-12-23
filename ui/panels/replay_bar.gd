class_name ReplayBar
extends PanelContainer
## The controls of a replay: back to the game, pause, slow motion, and a slider over the whole landing.

signal live_asked()

const SPEED_NAMES: Array[String] = ["¼×", "½×", "1×"]
const WIDTH: float = 700.0

var _replay: Replay
var _pause: Button
var _speeds: Array[Button] = []
var _slider: HSlider
var _time: Label
## Milliseconds of the touchdown, or negative.
var _touchdown: float = -1.0
var _dragging: bool = false


func _init(replay: Replay, k: float) -> void:
	name = "ReplayBar"
	_replay = replay
	custom_minimum_size.x = WIDTH * k
	var rows: VBoxContainer = VBoxContainer.new()
	add_child(rows)
	var row: HBoxContainer = HBoxContainer.new()
	rows.add_child(row)
	row.add_child(UiStyle.label("Replay", k, 16, UiStyle.ACCENT))
	_time = UiStyle.label("", k, UiStyle.TEXT_SIZE, UiStyle.QUIET)
	_time.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(_time)
	var touchdown: Button = UiStyle.button("Touchdown", k)
	touchdown.pressed.connect(func() -> void: _replay.start(_touchdown); _show_speed())
	row.add_child(touchdown)
	_pause = UiStyle.button("Pause", k, true)
	_pause.custom_minimum_size.x = 70.0 * k
	_pause.pressed.connect(func() -> void: _replay.paused = not _replay.paused)
	row.add_child(_pause)
	var group: ButtonGroup = ButtonGroup.new()
	for index: int in Replay.SPEEDS.size():
		var button: Button = UiStyle.button(SPEED_NAMES[index], k, true)
		button.button_group = group
		button.pressed.connect(func() -> void: _replay.speed = Replay.SPEEDS[index]; _replay.paused = false)
		row.add_child(button)
		_speeds.append(button)
	var live: Button = UiStyle.button("Close replay", k)
	live.pressed.connect(live_asked.emit)
	row.add_child(live)
	_slider = HSlider.new()
	_slider.focus_mode = Control.FOCUS_NONE
	_slider.scrollable = false
	_slider.step = 0.0
	_slider.custom_minimum_size.y = 26.0 * k
	_slider.add_theme_stylebox_override("slider", _line(Color(UiStyle.INK, 0.18), k))
	_slider.add_theme_stylebox_override("grabber_area", _line(UiStyle.ACCENT, k))
	_slider.add_theme_stylebox_override("grabber_area_highlight", _line(UiStyle.ACCENT, k))
	for part: String in ["grabber", "grabber_highlight"]:
		_slider.add_theme_icon_override(part, _knob(roundi(18.0 * k)))
	_slider.drag_started.connect(func() -> void: _dragging = true)
	_slider.drag_ended.connect(func(_changed: bool) -> void: _dragging = false)
	_slider.value_changed.connect(func(value: float) -> void: _replay.seek(value))
	rows.add_child(_slider)


## `touchdown` is the time of the touchdown in milliseconds, or negative.
func begin(touchdown: float) -> void:
	_touchdown = touchdown
	# new limits move the slider, which must not move the replay
	_slider.set_block_signals(true)
	_slider.max_value = _replay.last()
	_slider.min_value = _replay.first()
	_slider.set_block_signals(false)
	_show_speed()


## True while the player holds the slider, when the replay must not run on by itself.
func held() -> bool:
	return _dragging


func show_moment() -> void:
	_slider.set_value_no_signal(_replay.moment)
	_pause.set_pressed_no_signal(_replay.paused)
	_pause.text = "Resume" if _replay.paused else "Pause"
	if _touchdown < 0.0:
		_time.text = ""
		return
	var seconds: float = (_replay.moment - _touchdown) / 1000.0
	_time.text = "%.1f s %s touchdown" % [absf(seconds), "before" if seconds < 0.0 else "after"]


func _show_speed() -> void:
	_speeds[Replay.SPEEDS.find(_replay.speed)].set_pressed_no_signal(true)


static func _line(colour: Color, k: float) -> StyleBoxFlat:
	var out: StyleBoxFlat = UiStyle.box(colour, 3.0 * k, 0.0)
	out.content_margin_top = 3.0 * k
	out.content_margin_bottom = 3.0 * k
	return out


static func _knob(size: int) -> ImageTexture:
	var picture: Image = Image.create_empty(size, size, false, Image.FORMAT_RGBA8)
	var middle: float = (size - 1) / 2.0
	for y: int in size:
		for x: int in size:
			var inside: float = clampf(middle + 0.5 - Vector2(x - middle, y - middle).length(), 0.0, 1.0)
			picture.set_pixel(x, y, Color(UiStyle.INK, inside))
	return ImageTexture.create_from_image(picture)
