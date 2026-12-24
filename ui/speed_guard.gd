class_name SpeedGuard
extends Node
## Keeps the game fluent on a machine that is too slow for the full picture. When pictures come late for a while because of the graphics
## chip, the picture becomes one step simpler. It never goes back by itself, because a picture that changes to and fro is worse than a
## plain one. How long the chip works on a picture says little alone: with time to spare it slows down to stay cool.
## It also stops the game from drawing more pictures than the eye needs, which would only heat the machine.

## Tells what was given up, for the report.
signal simplified(what: String)

## Pictures a second that are enough.
const ENOUGH: float = 50.0
## Pictures are late when they come this much slower than they should, on average. The chip is to blame when it works for this share of
## the time between two pictures; otherwise a simpler picture would not help.
const LATE: float = 1.1
const BUSY: float = 0.75
## Seconds over which the average is taken, and seconds without a judgement after a change of camera or of the picture.
const WATCH: float = 3.0
const SETTLE: float = 2.0
## Points along one side of the shadow map in the first step.
const SHADOW_MAP: int = 4096
## Share of the full resolution in the last steps, and how little the filter that fills the gaps sharpens: 2 is the least. More of it makes
## the picture look engraved.
const SCALES: PackedFloat32Array = [0.8, 0.65]
const SOFTNESS: float = 2.0

var _rig: CameraRig
var _airport: AirportView
var _view: StringName = &""
var _step: int = 0
var _rest: float = SETTLE
var _watched: float = 0.0
## Seconds that the chip worked, and pictures, since the average began.
var _worked: float = 0.0
var _pictures: int = 0
## Pictures a second that should appear.
var _wanted: int = 60


func _init(rig: CameraRig, airport: AirportView) -> void:
	name = "SpeedGuard"
	_rig = rig
	_airport = airport


func _ready() -> void:
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	_wanted = pictures_a_second(DisplayServer.screen_get_refresh_rate())
	Engine.max_fps = _wanted


func _process(delta: float) -> void:
	if _step < 2 + SCALES.size() and too_slow(delta, RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()), _rig.view):
		_simplify()


## How many pictures to draw for a screen that shows `screen` a second: a half, a third or a quarter of them, so that each stays up equally
## long. A screen that does not say how fast it is counts as one with 60.
static func pictures_a_second(screen: float) -> int:
	var known: float = screen if screen > 0.0 else 60.0
	return roundi(known / maxf(floorf(known / ENOUGH), 1.0))


## Takes note of one picture from the camera `view`, `delta` seconds after the last one, on which the chip worked for `took` milliseconds.
## True when the last seconds were too slow.
func too_slow(delta: float, took: float, view: StringName) -> bool:
	if view != _view:
		_view = view
		_start_over()
	_rest -= delta
	if _rest > 0.0:
		return false
	_watched += delta
	_worked += took / 1000.0
	_pictures += 1
	if _watched < WATCH:
		return false
	var slow: bool = _watched / _pictures > LATE / _wanted and _worked > BUSY * _watched
	_start_over()
	_rest = SETTLE if slow else 0.0
	return slow


func _start_over() -> void:
	_rest = SETTLE
	_watched = 0.0
	_worked = 0.0
	_pictures = 0


func _simplify() -> void:
	_step += 1
	var picture: Viewport = get_viewport()
	match _step:
		1:
			_airport.far_shadows = false
			RenderingServer.directional_shadow_atlas_set_size(SHADOW_MAP, true)
			simplified.emit("coarser shadows, only near the camera")
		2:
			picture.msaa_3d = Viewport.MSAA_2X
			simplified.emit("rougher edges")
		_:
			picture.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR
			picture.scaling_3d_scale = SCALES[_step - 3]
			picture.fsr_sharpness = SOFTNESS
			simplified.emit("%d%% of the resolution" % roundi(SCALES[_step - 3] * 100.0))
