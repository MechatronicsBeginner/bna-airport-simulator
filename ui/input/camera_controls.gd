class_name CameraControls
extends Node
## The player's hands on a camera rig: the gestures, the camera bar, and picking an aircraft.
##
## Put it as a child into a scene and call take_over(), or give the scene's root the signal
## `built(rig: CameraRig, aircraft: Array[Node3D], length: float, playing: bool)` and emit it when both exist.
## It moves the camera after its parent has moved the aircraft. An argument scale=1.25 sets the display scaling.

## The player follows another aircraft now.
signal selected(aircraft: Node3D)

var _rig: CameraRig = null
var _gestures: Gestures = Gestures.new()
var _bar: CameraBar = CameraBar.new()
var _aircraft: Array[Node3D] = []
var _length: float = 0.0
var _playing: bool = false
var _selected: Node3D = null


func _ready() -> void:
	var scaling: float = 0.0
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("scale="):
			scaling = float(argument.substr(6))
	if scaling <= 0.0:
		# Windows reports 96 dots an inch at 100 percent
		scaling = clampf(DisplayServer.screen_get_dpi() / 96.0, 1.0, 2.0)
	_bar.ui_scale = scaling
	_gestures.ui_scale = scaling
	var layer: CanvasLayer = CanvasLayer.new()
	add_child(layer)
	layer.add_child(_bar)
	if get_parent().has_signal(&"built"):
		get_parent().connect(&"built", take_over)


## The display scaling in use, for other panels.
func ui_scale() -> float:
	return _bar.ui_scale


## The list of aircraft may change later; it is read again each time.
## `playing` is false when the scene moves the camera itself, for pictures: then only the bar is shown.
func take_over(rig: CameraRig, aircraft: Array[Node3D], length: float, playing: bool) -> void:
	_rig = rig
	_aircraft = aircraft
	_length = length
	_playing = playing
	_bar.chosen.connect(_rig.choose)
	_gestures.camera_asked.connect(_rig.choose)
	_gestures.tapped.connect(_tapped)
	_gestures.next_asked.connect(_select_next)


func _process(delta: float) -> void:
	if _rig == null:
		return
	_bar.current = _rig.view
	if not _playing:
		return
	_gestures.picture = get_viewport().get_visible_rect().size
	_rig.advance(delta, _gestures.step(delta))


func _unhandled_input(event: InputEvent) -> void:
	if _playing and _gestures.feed(event):
		get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_gestures.let_go()


func _tapped(at: Vector2) -> void:
	var index: int = Picking.pick(_rig, get_viewport().get_visible_rect().size, at, _bar.ui_scale, _aircraft, _length)
	if index >= 0:
		select(_aircraft[index])


## The aircraft the camera follows, or null.
func followed() -> Node3D:
	return _selected if is_instance_valid(_selected) else null


func select(aircraft: Node3D) -> void:
	_selected = aircraft
	_rig.follow(aircraft, _length)
	selected.emit(aircraft)


func _select_next() -> void:
	if not _aircraft.is_empty():
		# an aircraft that is gone is not found, which leads to the first one
		select(_aircraft[(_aircraft.find(_selected) + 1) % _aircraft.size()])
