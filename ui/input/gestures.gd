class_name Gestures
extends RefCounted
## Turns what the trackpad and the keyboard send into smooth camera wishes.
##
## Two fingers arrive on Windows as wheel buttons with fractional factors, a pinch as whole wheel steps
## with Ctrl held, one finger as the left button and motion. Windows adds its own gliding after the
## fingers lift, so nothing here adds more: every input is played out fully within 0.3 s.

## The player clicked without dragging, at this point of the picture in pixels.
signal tapped(at: Vector2)
## Tab: the next aircraft, please.
signal next_asked()
## A number key chose a camera.
signal camera_asked(view: StringName)

## Windows scrolls "naturally" unless the owner changed it: fingers up send wheel down, fingers left wheel right.
const FINGERS_UP: MouseButton = MOUSE_BUTTON_WHEEL_DOWN
const FINGERS_DOWN: MouseButton = MOUSE_BUTTON_WHEEL_UP
const FINGERS_LEFT: MouseButton = MOUSE_BUTTON_WHEEL_RIGHT
const FINGERS_RIGHT: MouseButton = MOUSE_BUTTON_WHEEL_LEFT
## Natural logarithm of magnification for one unit of two-finger scroll, and for one pinch step.
const ZOOM_PER_SCROLL: float = 0.06
const ZOOM_PER_PINCH: float = 0.09
## Radians for one unit of two-finger scroll.
const TURN_PER_SCROLL: float = 0.045
## Keys held down: zoom (natural logarithm a second), turn (radians a second), pull (picture heights a second).
const KEY_ZOOM_RATE: float = 1.4
const KEY_TURN_RATE: float = 1.4
const KEY_PULL_RATE: float = 0.45
## Pixels at 100 percent scaling that the finger may move and still have clicked.
const CLICK_SLACK: float = 6.0
## Seconds of each smoothing stage, and the number of stages. Pinch needs more to even out its steps.
const SCROLL_TIME: float = 0.035
const SCROLL_STAGES: int = 2
const PINCH_TIME: float = 0.038
const PINCH_STAGES: int = 3
const DRAG_TIME: float = 0.02
const DRAG_STAGES: int = 2
const KEY_MOVE_TIME: float = 0.05

const CAMERA_KEYS: Dictionary[Key, int] = {
	KEY_1: 0, KEY_2: 1, KEY_3: 2, KEY_4: 3, KEY_5: 4, KEY_6: 5,
	KEY_KP_1: 0, KEY_KP_2: 1, KEY_KP_3: 2, KEY_KP_4: 3, KEY_KP_5: 4, KEY_KP_6: 5,
}
## What each held key asks for: the kind and the direction.
const HELD_KEYS: Dictionary[Key, Array] = {
	KEY_EQUAL: [&"zoom", 1.0], KEY_PLUS: [&"zoom", 1.0], KEY_KP_ADD: [&"zoom", 1.0],
	KEY_MINUS: [&"zoom", -1.0], KEY_KP_SUBTRACT: [&"zoom", -1.0],
	KEY_Q: [&"turn", 1.0], KEY_E: [&"turn", -1.0],
	KEY_LEFT: [&"pull", Vector2(1.0, 0.0)], KEY_RIGHT: [&"pull", Vector2(-1.0, 0.0)],
	KEY_UP: [&"pull", Vector2(0.0, 1.0)], KEY_DOWN: [&"pull", Vector2(0.0, -1.0)],
	KEY_W: [&"move", Vector2(0.0, 1.0)], KEY_S: [&"move", Vector2(0.0, -1.0)],
	KEY_A: [&"move", Vector2(-1.0, 0.0)], KEY_D: [&"move", Vector2(1.0, 0.0)],
}

## The picture's size in pixels and the display scaling; keep both up to date.
var picture: Vector2 = Vector2(1600.0, 1000.0)
var ui_scale: float = 1.0

var _scroll_zoom: Smoother = Smoother.new(SCROLL_TIME, SCROLL_STAGES)
var _pinch: Smoother = Smoother.new(PINCH_TIME, PINCH_STAGES)
var _turn: Smoother = Smoother.new(SCROLL_TIME, SCROLL_STAGES)
var _pull_x: Smoother = Smoother.new(DRAG_TIME, DRAG_STAGES)
var _pull_y: Smoother = Smoother.new(DRAG_TIME, DRAG_STAGES)
var _move_x: Smoother = Smoother.new(KEY_MOVE_TIME, 1)
var _move_y: Smoother = Smoother.new(KEY_MOVE_TIME, 1)
var _held: Dictionary[Key, bool] = {}
var _pointer: Vector2 = Vector2.ZERO
var _pressed: bool = false
var _dragging: bool = false
var _pressed_at: Vector2 = Vector2.ZERO
var _waiting: Vector2 = Vector2.ZERO


## Takes one engine event. Returns true if it was meant for the camera.
func feed(event: InputEvent) -> bool:
	if event is InputEventMouseButton:
		return _button(event as InputEventMouseButton)
	if event is InputEventMouseMotion:
		return _motion(event as InputEventMouseMotion)
	if event is InputEventKey:
		return _key(event as InputEventKey)
	return false


## The smoothed wishes for a frame of this many seconds.
func step(delta: float) -> CameraWishes:
	for key: Key in _held:
		var kind: StringName = HELD_KEYS[key][0]
		var way: Variant = HELD_KEYS[key][1]
		if kind == &"zoom":
			_scroll_zoom.add(float(way) * KEY_ZOOM_RATE * delta)
		elif kind == &"turn":
			_turn.add(float(way) * KEY_TURN_RATE * delta)
		elif kind == &"pull":
			_pull_x.add((way as Vector2).x * KEY_PULL_RATE * delta)
			_pull_y.add((way as Vector2).y * KEY_PULL_RATE * delta)
		else:
			_move_x.add((way as Vector2).x * delta)
			_move_y.add((way as Vector2).y * delta)
	var wishes: CameraWishes = CameraWishes.new()
	wishes.zoom = _scroll_zoom.take(delta) + _pinch.take(delta)
	wishes.turn = _turn.take(delta)
	wishes.look = Vector2(_pull_x.take(delta), _pull_y.take(delta))
	wishes.move = Vector2(_move_x.take(delta), _move_y.take(delta))
	wishes.pointer = _pointer
	return wishes


## Forget held keys and the finger, for when the window loses the focus and the releases never come.
func let_go() -> void:
	_held.clear()
	_pressed = false
	_dragging = false


func _button(event: InputEventMouseButton) -> bool:
	if event.button_index == MOUSE_BUTTON_LEFT:
		_point_at(event.position)
		if event.pressed:
			_pressed = true
			_dragging = false
			_pressed_at = event.position
			_waiting = Vector2.ZERO
		elif _pressed:
			_pressed = false
			if not _dragging:
				tapped.emit(event.position)
		return true
	if event.button_index not in [FINGERS_UP, FINGERS_DOWN, FINGERS_LEFT, FINGERS_RIGHT]:
		return false
	if not event.pressed:
		return true
	_point_at(event.position)
	var amount: float = event.factor if event.factor > 0.0 else 1.0
	if event.ctrl_pressed:
		# a pinch is not scrolled "naturally": spreading the fingers always sends wheel up
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_pinch.add(amount * ZOOM_PER_PINCH)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_pinch.add(-amount * ZOOM_PER_PINCH)
	elif event.button_index == FINGERS_UP:
		_scroll_zoom.add(amount * ZOOM_PER_SCROLL)
	elif event.button_index == FINGERS_DOWN:
		_scroll_zoom.add(-amount * ZOOM_PER_SCROLL)
	elif event.button_index == FINGERS_LEFT:
		_turn.add(amount * TURN_PER_SCROLL)
	else:
		_turn.add(-amount * TURN_PER_SCROLL)
	return true


func _motion(event: InputEventMouseMotion) -> bool:
	_point_at(event.position)
	if not _pressed:
		return false
	if not event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		# the release went somewhere else
		_pressed = false
		return false
	_waiting += event.relative
	if not _dragging and event.position.distance_to(_pressed_at) <= CLICK_SLACK * ui_scale:
		return true
	_dragging = true
	_pull_x.add(_waiting.x / picture.y)
	_pull_y.add(_waiting.y / picture.y)
	_waiting = Vector2.ZERO
	return true


func _key(event: InputEventKey) -> bool:
	var key: Key = event.physical_keycode if event.physical_keycode != KEY_NONE else event.keycode
	# plus and minus sit on different keys from one keyboard layout to another, so their letters count
	if event.keycode in [KEY_EQUAL, KEY_PLUS, KEY_MINUS]:
		key = event.keycode
	if not event.pressed:
		return _held.erase(key)
	if event.ctrl_pressed or event.alt_pressed or event.meta_pressed:
		return false
	if HELD_KEYS.has(key):
		_held[key] = true
		return true
	if event.echo:
		return false
	if CAMERA_KEYS.has(key):
		camera_asked.emit(CameraRig.VIEWS[CAMERA_KEYS[key]])
		return true
	if key == KEY_TAB:
		next_asked.emit()
		return true
	return false


func _point_at(position: Vector2) -> void:
	_pointer = (position - picture / 2.0) / maxf(picture.y, 1.0)


## Plays an amount out smoothly. Nothing is lost on the way, so the end does not depend on the frame rate.
class Smoother:
	## Less than this is handed over at once, so the camera comes to a full rest.
	const CRUMB: float = 0.00002

	var _time: float
	var _stages: PackedFloat64Array = PackedFloat64Array()

	func _init(time: float, stages: int) -> void:
		_time = time
		_stages.resize(stages)

	func add(amount: float) -> void:
		_stages[0] += amount

	func take(delta: float) -> float:
		var share: float = 1.0 - exp(-delta / _time)
		var out: float = 0.0
		var left: float = 0.0
		for stage: int in _stages.size():
			var moved: float = _stages[stage] * share
			_stages[stage] -= moved
			left += absf(_stages[stage])
			if stage + 1 < _stages.size():
				_stages[stage + 1] += moved
			else:
				out = moved
		if left < CRUMB:
			for stage: int in _stages.size():
				out += _stages[stage]
				_stages[stage] = 0.0
		return out
