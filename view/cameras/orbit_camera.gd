class_name OrbitCamera
extends CameraView
## Circles the aircraft with angles fixed to the world, so a turning aircraft turns in the picture.

## Distances as shares of the aircraft's length.
const DISTANCE: float = 1.6
const CLOSEST: float = 0.7
const FARTHEST: float = 10.0
## The first look: from ahead and to the left of the nose.
const FIRST_AZIMUTH: float = 2.36
const FIRST_UP: float = 0.2
const PULL_ROUND: float = PI
const PULL_UP: float = PI / 2.0
const LOWEST_ANGLE: float = -0.15
const HIGHEST_ANGLE: float = 1.45
const LENS: float = 40.0
## Where else to look from if roofs hide the aircraft on the first side, as at a gate: right of the nose, then from behind.
const OTHER_SIDES: Array[float] = [2.36, -2.36, 0.7, -0.7]
## Radians that the camera may have to rise before another side is better.
const HIDDEN: float = 0.05

var _azimuth: float = 0.0
var _up: float = FIRST_UP
var _distance: float = DISTANCE
var _started: bool = false
var _sight: OpenSight = OpenSight.new()


func enter(context: CameraContext) -> void:
	_sight.start_over()
	if not context.has_target:
		return
	if not _started:
		_azimuth = context.heading + FIRST_AZIMUTH
		_started = true
	_choose_side(context)


func reset() -> void:
	_started = false
	_up = FIRST_UP
	_distance = DISTANCE


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_distance = clampf(_distance * exp(-wishes.zoom), CLOSEST, FARTHEST)
	_azimuth = wrapf(_azimuth - wishes.turn + wishes.look.x * PULL_ROUND, -PI, PI)
	if not is_zero_approx(wishes.look.y):
		_up = clampf(_up + _sight.take() + wishes.look.y * PULL_UP, LOWEST_ANGLE, HIGHEST_ANGLE)
	var distance: float = _distance * context.length
	var pose: CameraPose = CameraPose.new()
	pose.position = context.place.origin - direction(_azimuth, -_sight.raise(context, _azimuth, _up, distance)) * distance
	pose.aim = context.place.origin
	pose.fov = LENS
	return pose


## Stays on the side it looks from while that is open, and otherwise takes the first open one, or the one that is open from lowest down.
func _choose_side(context: CameraContext) -> void:
	var best: float = _azimuth
	var lowest: float = OpenSight.needed(context, _azimuth, _up, _distance * context.length)
	for side: float in OTHER_SIDES:
		if lowest <= _up + HIDDEN:
			break
		var angle: float = OpenSight.needed(context, context.heading + side, _up, _distance * context.length)
		if angle < lowest - HIDDEN:
			lowest = angle
			best = context.heading + side
	_azimuth = wrapf(best, -PI, PI)
