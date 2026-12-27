class_name ChaseCamera
extends CameraView
## Behind and a little above the aircraft. It follows the heading with a soft lag and never rolls.

## Metres behind and above for an aircraft of REFERENCE metres.
const BACK: float = 55.0
const ABOVE: float = 12.0
const REFERENCE: float = 40.0
## Share of the aircraft's length that the aim lies above its middle.
const AIM_UP: float = 0.05
## Seconds in which most of a change of heading is caught up.
const HEADING_LAG: float = 0.5
## Nearest and farthest, as shares of the starting distance.
const CLOSEST: float = 0.5
const FARTHEST: float = 6.0
## Radians of going round for a pull of one picture height.
const PULL_ROUND: float = PI
const PULL_UP: float = PI / 2.0
const LOWEST_ANGLE: float = -0.07
const HIGHEST_ANGLE: float = 1.3
const LENS: float = 45.0

var _around: float = 0.0
var _up: float = atan2(ABOVE, BACK)
var _scale: float = 1.0
var _heading: float = 0.0
var _sight: OpenSight = OpenSight.new()


func enter(context: CameraContext) -> void:
	_heading = context.heading
	_sight.start_over()


func reset() -> void:
	_around = 0.0
	_up = atan2(ABOVE, BACK)
	_scale = 1.0


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_heading = lerp_angle(_heading, context.heading, ease_share(context.delta, HEADING_LAG))
	_scale = clampf(_scale * exp(-wishes.zoom), CLOSEST, FARTHEST)
	_around = wrapf(_around - wishes.turn + wishes.look.x * PULL_ROUND, -PI, PI)
	if not is_zero_approx(wishes.look.y):
		_up = clampf(_up + _sight.take() + wishes.look.y * PULL_UP, LOWEST_ANGLE, HIGHEST_ANGLE)
	var distance: float = Vector2(BACK, ABOVE).length() * context.length / REFERENCE * _scale
	var pose: CameraPose = CameraPose.new()
	var up: float = _sight.raise(context, _heading + _around, _up, distance)
	pose.position = context.place.origin - direction(_heading + _around, -up) * distance
	pose.aim = context.place.origin + Vector3.UP * context.length * AIM_UP
	pose.fov = LENS
	return pose
