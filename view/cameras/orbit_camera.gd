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

var _azimuth: float = 0.0
var _up: float = FIRST_UP
var _distance: float = DISTANCE
var _started: bool = false


func enter(context: CameraContext) -> void:
	if not _started and context.has_target:
		_azimuth = context.heading + FIRST_AZIMUTH
		_started = true


func reset() -> void:
	_started = false
	_up = FIRST_UP
	_distance = DISTANCE


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_distance = clampf(_distance * exp(-wishes.zoom), CLOSEST, FARTHEST)
	_azimuth = wrapf(_azimuth - wishes.turn + wishes.look.x * PULL_ROUND, -PI, PI)
	_up = clampf(_up + wishes.look.y * PULL_UP, LOWEST_ANGLE, HIGHEST_ANGLE)
	var pose: CameraPose = CameraPose.new()
	pose.position = context.place.origin - direction(_azimuth, -_up) * _distance * context.length
	pose.aim = context.place.origin
	pose.fov = LENS
	return pose
