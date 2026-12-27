class_name SpeedGuard
extends Node
## Keeps the game fluent on a machine that is too slow for the full picture. When pictures come late again and again because of the graphics
## chip, the picture of that camera becomes one step simpler. Every camera has its own steps, because a look over all gates costs far more
## than one from the tower. A camera gets a step back only when the player returns to it: a picture that changes to and fro is worse than a
## plain one. How long the chip works on a picture says little alone: with time to spare it slows down to stay cool.
## It also stops the game from drawing more pictures than the eye needs, which would only heat the machine.

## Tells what was given up or taken back, and why, for the report.
signal changed(what: String)

## Pictures a second that are enough.
const ENOUGH: float = 50.0
## Pictures are late when they come this much slower than they should, on average, and far too late when they come even this much slower.
## The chip is to blame when it works for this share of the time between two pictures; otherwise a simpler picture would not help.
const LATE: float = 1.1
const FAR_TOO_LATE: float = 1.5
const BUSY: float = 0.75
## Seconds over which the average is taken, and seconds without a judgement after a change of camera or of the picture.
const WATCH: float = 3.0
const SETTLE: float = 2.0
## One slow moment is no reason to give something up: until version 4.1 three such moments in 40 minutes cost a fifth of the resolution for
## good. So many late averages it takes among the last ones; one that was far too late counts twice.
const REMEMBERED: int = 10
const REASONS: int = 4
## Seconds after which a camera gets its last step back when the player returns to it.
const FORGIVEN: float = 120.0
## Points along one side of the shadow map from the first step on.
const SHADOW_MAP: int = 4096
## Share of the full resolution in the last steps, and how little the filter that fills the gaps sharpens: 2 is the least. More of it makes
## the picture look engraved.
const SCALES: PackedFloat32Array = [0.8, 0.65]
const SOFTNESS: float = 2.0
const STEPS: Array[String] = ["the full picture", "coarser shadows, only near the camera", "rougher edges", "80% of the resolution",
	"65% of the resolution"]

var _rig: CameraRig
var _airport: AirportView
var _view: StringName = &""
## For each camera how many steps its picture is simpler, and at which second it took the last one.
var _steps: Dictionary[StringName, int] = {}
var _since: Dictionary[StringName, float] = {}
## Steps of the picture on the screen.
var _shown: int = 0
var _seconds: float = 0.0
var _rest: float = SETTLE
var _watched: float = 0.0
## Seconds that the chip worked, and pictures, since the average began.
var _worked: float = 0.0
var _pictures: int = 0
## How late the last averages were: 0, 1, or 2 for far too late.
var _late: Array[int] = []
## Pictures a second that should appear.
var _wanted: int = 60
var _full_shadow_map: int
var _full_edges: Viewport.MSAA
var _full_mode: Viewport.Scaling3DMode


func _init(rig: CameraRig, airport: AirportView) -> void:
	name = "SpeedGuard"
	_rig = rig
	_airport = airport


func _ready() -> void:
	var picture: Viewport = get_viewport()
	RenderingServer.viewport_set_measure_render_time(picture.get_viewport_rid(), true)
	_full_shadow_map = ProjectSettings.get_setting("rendering/lights_and_shadows/directional_shadow/size")
	_full_edges = picture.msaa_3d
	_full_mode = picture.scaling_3d_mode
	_wanted = pictures_a_second(DisplayServer.screen_get_refresh_rate())
	Engine.max_fps = _wanted


func _process(delta: float) -> void:
	_show(steps_after(delta, RenderingServer.viewport_get_measured_render_time_gpu(get_viewport().get_viewport_rid()), _rig.view))


## How many pictures to draw for a screen that shows `screen` a second: a half, a third or a quarter of them, so that each stays up equally
## long. A screen that does not say how fast it is counts as one with 60.
static func pictures_a_second(screen: float) -> int:
	var known: float = screen if screen > 0.0 else 60.0
	return roundi(known / maxf(floorf(known / ENOUGH), 1.0))


## Takes note of one picture from the camera `view`, `delta` seconds after the last one, on which the chip worked for `took` milliseconds.
## Returns how many steps simpler than the full one the next picture should be.
func steps_after(delta: float, took: float, view: StringName) -> int:
	_seconds += delta
	if view != _view:
		_view = view
		_late.clear()
		_start_over(SETTLE)
		if _steps.get(view, 0) > 0 and _seconds - _since[view] > FORGIVEN:
			_take_steps(-1)
			changed.emit("better again, %s" % STEPS[_steps[view]])
	_rest -= delta
	if _rest <= 0.0:
		_watched += delta
		_worked += took / 1000.0
		_pictures += 1
		if _watched >= WATCH:
			_judge()
	return _steps.get(view, 0)


func _judge() -> void:
	var times: float = _watched / _pictures * _wanted
	var blamed: bool = _worked > BUSY * _watched
	_late.append((2 if times > FAR_TOO_LATE else 1 if times > LATE else 0) if blamed else 0)
	if _late.size() > REMEMBERED:
		_late.remove_at(0)
	var reasons: int = 0
	for each: int in _late:
		reasons += each
	if reasons < REASONS or _steps.get(_view, 0) == STEPS.size() - 1:
		_start_over(0.0)
		return
	_take_steps(1)
	changed.emit("made simpler, %s. Pictures came every %.1f ms, and the graphics chip worked %.1f ms on each"
			% [STEPS[_steps[_view]], _watched / _pictures * 1000.0, _worked / _pictures * 1000.0])
	_late.clear()
	_start_over(SETTLE)


func _take_steps(count: int) -> void:
	_steps[_view] = _steps.get(_view, 0) + count
	_since[_view] = _seconds


func _start_over(rest: float) -> void:
	_rest = rest
	_watched = 0.0
	_worked = 0.0
	_pictures = 0


func _show(steps: int) -> void:
	if steps == _shown:
		return
	_shown = steps
	var picture: Viewport = get_viewport()
	_airport.far_shadows = steps < 1
	RenderingServer.directional_shadow_atlas_set_size(_full_shadow_map if steps < 1 else SHADOW_MAP, true)
	picture.msaa_3d = _full_edges if steps < 2 else Viewport.MSAA_2X
	picture.scaling_3d_mode = _full_mode if steps < 3 else Viewport.SCALING_3D_MODE_FSR
	picture.scaling_3d_scale = 1.0 if steps < 3 else SCALES[steps - 3]
	picture.fsr_sharpness = SOFTNESS
