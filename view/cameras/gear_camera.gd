class_name GearCamera
extends CameraView
## Rides with the aircraft close to the left main wheel, to see the tyre and the runway rushing by.

## The wheel's place on an aircraft of REFERENCE metres: right, up, back.
const WHEEL: Vector3 = Vector3(-2.86, -2.5, 0.29)
const REFERENCE: float = 39.5
## Metres from the wheel.
const CLOSEST: float = 3.0
const FARTHEST: float = 20.0
const FIRST_DISTANCE: float = 5.0
## The first look: from behind and outside, forwards and inwards. Radians right of the nose.
const FIRST_AZIMUTH: float = 0.75
const FIRST_UP: float = 0.04
const PULL_ROUND: float = PI
const PULL_UP: float = PI / 2.0
const LOWEST_ANGLE: float = -0.1
const HIGHEST_ANGLE: float = 1.0
const LENS: float = 52.0
## Lowest the lens may come to the ground, in metres.
const ROOM: float = 0.3

## Radians right of the aircraft's nose that the camera looks.
var _around: float = FIRST_AZIMUTH
var _up: float = FIRST_UP
var _distance: float = FIRST_DISTANCE


func reset() -> void:
	_around = FIRST_AZIMUTH
	_up = FIRST_UP
	_distance = FIRST_DISTANCE


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_distance = clampf(_distance * exp(-wishes.zoom), CLOSEST, FARTHEST)
	_around = wrapf(_around - wishes.turn + wishes.look.x * PULL_ROUND, -PI, PI)
	_up = clampf(_up + wishes.look.y * PULL_UP, LOWEST_ANGLE, HIGHEST_ANGLE)
	var wheel: Vector3 = context.place * (WHEEL * context.length / REFERENCE)
	var pose: CameraPose = CameraPose.new()
	pose.position = wheel - direction(context.heading + _around, -_up) * _distance
	pose.aim = wheel
	pose.fov = LENS
	pose.near = 0.15
	pose.room = ROOM
	return pose
