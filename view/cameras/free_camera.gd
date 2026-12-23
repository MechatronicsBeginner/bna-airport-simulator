class_name FreeCamera
extends CameraView
## Over the airport: it looks at a point on the ground, steeply from high up and flat from low down.

## Metres from the camera to the point it looks at.
const NEAREST: float = 19.0
const FARTHEST: float = 4800.0
const FIRST_RANGE: float = 900.0
## The first point looked at (east, height, -north) and compass direction of the look.
const FIRST_FOCUS: Vector3 = Vector3(520.0, 0.0, -900.0)
const FIRST_AZIMUTH: float = 1.2
## Downward look in radians at the nearest range, and from STEEP_RANGE metres on.
const FLAT: float = 0.105
const STEEP: float = 0.96
const STEEP_RANGE: float = 1500.0
## Highest above the ground, in metres.
const CEILING: float = 4000.0
## Lowest above the ground, in metres.
const ROOM: float = 2.0
## Travel with the keys in ranges a second, and the least range that counts for it.
const SPEED: float = 0.9
const SLOW_RANGE: float = 30.0
## Metres from the airport reference point that the looked-at point may go.
const EDGE: float = 3000.0
const LENS: float = 45.0
## A ray flatter than this (radians downwards) is taken as this steep, so a pull near the horizon stays calm.
const FLATTEST_PULL: float = 0.12
## A pointer that moves less than this, in picture heights, keeps hold of the same spot.
const SAME_SPOT: float = 0.002

var _focus: Vector3 = FIRST_FOCUS
var _range: float = FIRST_RANGE
var _azimuth: float = FIRST_AZIMUTH
var _anchor: Vector3 = Vector3.ZERO
var _anchor_pointer: Vector2 = Vector2.INF


func reset() -> void:
	_focus = FIRST_FOCUS
	_range = FIRST_RANGE
	_azimuth = FIRST_AZIMUTH
	_anchor_pointer = Vector2.INF


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_focus.y = context.ground_at(_focus)
	_azimuth = wrapf(_azimuth - wishes.turn, -PI, PI)
	_zoom(context, wishes)
	_pull(wishes)
	var ahead: Vector3 = direction(_azimuth, 0.0)
	var right: Vector3 = direction(_azimuth + PI / 2.0, 0.0)
	_focus += (right * wishes.move.x + ahead * wishes.move.y) * maxf(_range, SLOW_RANGE) * SPEED
	_focus.x = clampf(_focus.x, -EDGE, EDGE)
	_focus.z = clampf(_focus.z, -EDGE, EDGE)
	_focus.y = context.ground_at(_focus)
	var pose: CameraPose = CameraPose.new()
	pose.position = _focus - direction(_azimuth, -_tilt()) * _range
	var floor_height: float = context.ground_at(pose.position)
	pose.position.y = minf(pose.position.y, floor_height + CEILING)
	pose.aim = pose.position + direction(_azimuth, -_tilt())
	pose.fov = LENS
	pose.near = clampf((pose.position.y - floor_height) * 0.02, 0.3, 5.0)
	pose.room = ROOM
	return pose


## Comes closer to the spot under the pointer, which stays under the pointer while the look tilts.
func _zoom(context: CameraContext, wishes: CameraWishes) -> void:
	if is_zero_approx(wishes.zoom):
		_anchor_pointer = Vector2.INF
		return
	if _anchor_pointer.distance_to(wishes.pointer) > SAME_SPOT:
		_anchor_pointer = wishes.pointer
		var ray: Vector3 = _ray(wishes.pointer)
		# towards the sky there is nothing to hold, so the middle of the picture is held
		if ray.y > -FLATTEST_PULL:
			_anchor = _focus
		else:
			var eye: Vector3 = _focus - direction(_azimuth, -_tilt()) * _range
			_anchor = eye + ray * ((context.ground_at(_focus) - eye.y) / ray.y)
	var before: float = _range
	_range = clampf(_range * exp(-wishes.zoom), NEAREST, FARTHEST)
	if is_equal_approx(before, _range):
		return
	if _anchor == _focus:
		return
	var under: Vector3 = _on_plane(wishes.pointer, _anchor.y)
	_focus += Vector3(_anchor.x - under.x, 0.0, _anchor.z - under.z)


## Moves the ground with the finger: the spot it was on comes to where it is now.
func _pull(wishes: CameraWishes) -> void:
	if wishes.look.is_zero_approx():
		return
	var shift: Vector3 = _on_plane(wishes.pointer - wishes.look, _focus.y) - _on_plane(wishes.pointer, _focus.y)
	_focus += Vector3(shift.x, 0.0, shift.z)


func _tilt() -> float:
	return lerpf(FLAT, STEEP, smoothstep(log(NEAREST), log(STEEP_RANGE), log(_range)))


## The unit ray through a point of the picture, given in picture heights from the middle.
func _ray(point: Vector2) -> Vector3:
	var forward: Vector3 = direction(_azimuth, -_tilt())
	var right: Vector3 = direction(_azimuth + PI / 2.0, 0.0)
	var up: Vector3 = right.cross(forward)
	var span: float = 2.0 * tan(deg_to_rad(LENS) / 2.0)
	return (forward + right * point.x * span - up * point.y * span).normalized()


## Where the ray through a point of the picture meets the level plane at this height.
func _on_plane(point: Vector2, height: float) -> Vector3:
	var eye: Vector3 = _focus - direction(_azimuth, -_tilt()) * _range
	var ray: Vector3 = _ray(point)
	ray.y = minf(ray.y, -FLATTEST_PULL)
	return eye + ray * ((height - eye.y) / ray.y)
