class_name CameraBar
extends Control
## The six camera buttons at the bottom of the screen. It lays itself out and draws itself.

signal chosen(view: StringName)

const NAMES: Array[String] = ["Chase", "Orbit", "Gear", "Runway edge", "Tower", "Free"]
const PANEL: Color = Color(0.0627, 0.0824, 0.1098, 0.72)
const TEXT: Color = Color(0.9098, 0.9294, 0.949)
const ACCENT: Color = Color(1.0, 0.69, 0.0)
const DIM: float = 0.6
## All sizes in pixels at 100 percent scaling.
const BUTTON: Vector2 = Vector2(100.0, 58.0)
const GAP: float = 4.0
const PADDING: float = 6.0
const BOTTOM: float = 14.0
const CORNER: float = 10.0
const FONT_SIZE: int = 14
const KEY_SIZE: int = 11
const LINE: float = 1.6
## The finger is up, or it went down on the panel between two buttons.
const NOTHING: int = -1
const BETWEEN: int = -2
## Line drawings in a box of 32 by 22: each list of numbers is one connected line, x then y.
const ICONS: Array[Array] = [
	# chase: an aircraft from behind with the two edges of the picture running towards it
	[[6, 11, 26, 11], [16, 5, 16, 14], [13, 14, 19, 14], [2, 21, 10, 15], [30, 21, 22, 15]],
	# orbit: a ring round a small aircraft
	[[30, 11, 26, 16, 16, 18, 6, 16, 2, 11, 6, 6, 16, 4, 26, 6, 30, 11], [16, 7, 16, 15], [11, 11, 21, 11], [23, 3, 26, 6, 22, 8]],
	# gear: a strut, a wheel and the runway
	[[16, 1, 16, 9], [12, 3, 16, 7], [16, 9, 20, 11, 21, 15, 19, 18, 16, 19, 13, 18, 11, 15, 12, 11, 16, 9], [2, 21, 30, 21], [2, 16, 7, 16]],
	# runway edge: a person beside a runway
	[[8, 4, 10, 2, 12, 4, 10, 6, 8, 4], [10, 6, 10, 14], [6, 10, 14, 8], [6, 21, 10, 14, 14, 21], [20, 21, 24, 2], [31, 21, 28, 2]],
	# tower: the cab on its shaft
	[[8, 2, 24, 2, 21, 9, 11, 9, 8, 2], [13, 9, 13, 21], [19, 9, 19, 21], [7, 21, 25, 21], [16, 2, 16, 9]],
	# free: four arrows
	[[16, 2, 16, 20], [6, 11, 26, 11], [13, 5, 16, 2, 19, 5], [13, 17, 16, 20, 19, 17], [9, 8, 6, 11, 9, 14], [23, 8, 26, 11, 23, 14]],
]

var ui_scale: float = 1.0:
	set(value):
		ui_scale = value
		queue_redraw()
var current: StringName = &"chase":
	set(value):
		if current != value:
			current = value
			queue_redraw()

## The button under the finger since it went down, or one of the two above.
var _pressed: int = NOTHING


func _init() -> void:
	name = "CameraBar"
	mouse_filter = Control.MOUSE_FILTER_PASS
	focus_mode = Control.FOCUS_NONE
	resized.connect(queue_redraw)


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


## The scaling that fits: the display's, but never wider than the screen.
func fitted_scale() -> float:
	var wide: float = NAMES.size() * BUTTON.x + (NAMES.size() - 1) * GAP + 2.0 * PADDING
	return minf(maxf(ui_scale, 1.0), maxf(size.x / wide, 1.0))


func panel_rect() -> Rect2:
	var k: float = fitted_scale()
	var box: Vector2 = Vector2(NAMES.size() * BUTTON.x + (NAMES.size() - 1) * GAP + 2.0 * PADDING, BUTTON.y + 2.0 * PADDING) * k
	return Rect2(Vector2((size.x - box.x) / 2.0, size.y - box.y - BOTTOM * k).round(), box)


func button_rect(index: int) -> Rect2:
	var k: float = fitted_scale()
	var corner: Vector2 = panel_rect().position + Vector2(PADDING + index * (BUTTON.x + GAP), PADDING) * k
	return Rect2(corner, BUTTON * k)


## Takes one engine event in the bar's own pixels. Returns true if the bar used it.
func feed(event: InputEvent) -> bool:
	var click: InputEventMouseButton = event as InputEventMouseButton
	if click == null or click.button_index != MOUSE_BUTTON_LEFT:
		return false
	var over: int = NOTHING
	for index: int in NAMES.size():
		if button_rect(index).has_point(click.position):
			over = index
	if click.pressed:
		var on_panel: bool = panel_rect().has_point(click.position)
		_pressed = over if over >= 0 or not on_panel else BETWEEN
		queue_redraw()
		return on_panel
	var was: int = _pressed
	_pressed = NOTHING
	queue_redraw()
	if was >= 0 and was == over:
		current = CameraRig.VIEWS[was]
		chosen.emit(current)
	# a drag that began outside and ends over the bar still belongs to the camera
	return was != NOTHING


func _has_point(point: Vector2) -> bool:
	return panel_rect().has_point(point)


func _gui_input(event: InputEvent) -> void:
	if feed(event):
		accept_event()


func _draw() -> void:
	var k: float = fitted_scale()
	var box: StyleBoxFlat = StyleBoxFlat.new()
	box.bg_color = PANEL
	box.set_corner_radius_all(int(CORNER * k))
	box.anti_aliasing = true
	draw_style_box(box, panel_rect())
	var font: Font = ThemeDB.fallback_font
	for index: int in NAMES.size():
		var area: Rect2 = button_rect(index)
		var on: bool = CameraRig.VIEWS[index] == current
		if on or index == _pressed:
			var mark: StyleBoxFlat = StyleBoxFlat.new()
			mark.bg_color = Color(ACCENT, 0.16 if on else 0.08)
			mark.border_color = Color(ACCENT, 1.0 if on else 0.4)
			mark.set_border_width_all(maxi(int(1.5 * k), 1))
			mark.set_corner_radius_all(int((CORNER - 3.0) * k))
			draw_style_box(mark, area)
		var ink: Color = ACCENT if on else TEXT
		var origin: Vector2 = area.position + Vector2((area.size.x - 32.0 * k) / 2.0, 8.0 * k)
		for stroke: Array in ICONS[index]:
			var points: PackedVector2Array = PackedVector2Array()
			for at: int in range(0, stroke.size(), 2):
				points.append(origin + Vector2(float(stroke[at]), float(stroke[at + 1])) * k)
			draw_polyline(points, ink, LINE * k, true)
		var words: int = int(round(FONT_SIZE * k))
		draw_string(font, area.position + Vector2(0.0, area.size.y - 9.0 * k), NAMES[index], HORIZONTAL_ALIGNMENT_CENTER, area.size.x, words, ink)
		draw_string(font, area.position + Vector2(7.0, 15.0) * k, str(index + 1), HORIZONTAL_ALIGNMENT_LEFT, -1.0, int(round(KEY_SIZE * k)),
				Color(ink, DIM))
