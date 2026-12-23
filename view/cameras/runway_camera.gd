class_name RunwayCamera
extends CameraView
## A person on the grass beside the touchdown point who turns to follow the aircraft.

## Metres to the right of the landing direction, and the height of the eyes over the grass.
const BESIDE: float = 60.0
const EYES: float = 1.8
## Metres along the runway the person may walk either way.
const REACH: float = 1500.0
## Metres walked for one radian of turn, for a pull of one picture height, and in a second with the keys.
const WALK_PER_TURN: float = 150.0
const WALK_PER_PULL: float = 150.0
const WALK_SPEED: float = 60.0
## The share of the picture's width that the aircraft fills.
const FIRST_SHARE: float = 0.4
const LEAST_SHARE: float = 0.08
const MOST_SHARE: float = 0.85
## Vertical lens angle limits in degrees.
const LONGEST: float = 1.5
const WIDEST: float = 65.0
## Corners of an aircraft as shares of its length: nose, tail, wingtips, top of the fin, belly.
const OUTLINE: Array[Vector3] = [
	Vector3(0.0, 0.0, -0.5), Vector3(0.0, 0.0, 0.5), Vector3(-0.45, 0.0, 0.1), Vector3(0.45, 0.0, 0.1),
	Vector3(0.0, 0.25, 0.45), Vector3(0.0, -0.08, 0.0),
]
## Where to look while there is no aircraft: metres short of the touchdown point and above it.
const WAIT_SHORT: float = 400.0
const WAIT_HIGH: float = 20.0

var _along: float = 0.0
var _share: float = FIRST_SHARE


func reset() -> void:
	_along = 0.0
	_share = FIRST_SHARE


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_along = clampf(_along + wishes.turn * WALK_PER_TURN - wishes.look.x * WALK_PER_PULL + wishes.move.x * WALK_SPEED, -REACH, REACH)
	_share = clampf(_share * exp(wishes.zoom), LEAST_SHARE, MOST_SHARE)
	var ahead: Vector3 = direction(context.runway_heading, 0.0)
	var right: Vector3 = direction(context.runway_heading + PI / 2.0, 0.0)
	var pose: CameraPose = CameraPose.new()
	pose.position = context.touchdown + ahead * _along + right * BESIDE
	pose.position.y = context.ground_at(pose.position) + EYES
	pose.room = EYES
	pose.near = 0.5
	pose.aim = context.place.origin if context.has_target else context.touchdown - ahead * WAIT_SHORT + Vector3.UP * WAIT_HIGH
	pose.fov = _lens(context, pose)
	return pose


## The vertical lens angle at which the aircraft fills its share of the width, seen from here.
func _lens(context: CameraContext, pose: CameraPose) -> float:
	var towards: Vector3 = pose.aim - pose.position
	var sideways: Vector3 = towards.cross(Vector3.UP).normalized()
	var low: float = 0.0
	var high: float = 0.0
	for corner: Vector3 in OUTLINE:
		var offset: float = (context.place.basis * corner).dot(sideways) * context.length
		low = minf(low, offset)
		high = maxf(high, offset)
	var half_width: float = (high - low) / (2.0 * _share * maxf(towards.length(), 1.0))
	return clampf(rad_to_deg(2.0 * atan(half_width / context.aspect)), LONGEST, WIDEST)
