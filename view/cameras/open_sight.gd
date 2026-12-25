class_name OpenSight
extends RefCounted
## Raises a camera that circles an aircraft until it sees the aircraft over the roofs and jet bridges between them.

## Seconds in which most of a change is made.
const EASE: float = 0.4
## Metres that the view passes over a roof.
const ROOM: float = 1.0
## The view is checked every STEP metres, and at no more than MOST places on its way from each end of the aircraft.
const STEP: float = 2.0
const MOST: int = 40
## The aircraft's own bridge always hides some of it, so bridges count from this share of its length from its middle on.
const OWN_BRIDGE: float = 0.6
## Nose, middle and tail as shares of the length ahead of the middle.
const SEEN: Array[float] = [0.5, 0.0, -0.5]
const STEEPEST: float = 1.4
## Rounds that the angle for a slope takes to settle to well under a degree.
const ROUNDS: int = 12
## A camera that rises also comes closer and looks along other lines, which are checked again this often.
const LOOKS: int = 3

var _lift: float = 0.0
var _fresh: bool = true


## The next change is made at once, for a picture that cuts.
func start_over() -> void:
	_fresh = true


## The upward angle to use where the player asked for `up`.
func raise(context: CameraContext, azimuth: float, up: float, distance: float) -> float:
	var missing: float = maxf(needed(context, azimuth, up, distance) - up, 0.0)
	_lift = missing if _fresh else lerpf(_lift, missing, CameraView.ease_share(context.delta, EASE))
	_fresh = false
	return up + _lift


## Hands over what was added, so that a pull starts from the angle that the player sees.
func take() -> float:
	var taken: float = _lift
	_lift = 0.0
	return taken


## The least upward angle, no lower than `up`, from which a camera that looks along `azimuth` sees the whole length of the aircraft.
static func needed(context: CameraContext, azimuth: float, up: float, distance: float) -> float:
	if not context.has_target:
		return up
	var middle: Vector3 = context.place.origin
	var ahead: Vector3 = CameraView.direction(context.heading, 0.0) * context.length
	var back: Vector3 = -CameraView.direction(azimuth, 0.0)
	var least: float = up
	for _i: int in LOOKS:
		var before: float = least
		for share: float in SEEN:
			var from: Vector3 = ahead * share
			# an end that touches a wall would only be seen from right above
			if float(context.roof.call(middle.x + from.x, -middle.z - from.z)) > 0.0:
				continue
			var slope: float = _slope(context, middle, from, back * distance * cos(before) - from)
			if slope > 0.0:
				least = maxf(least, _angle_for(slope, from, back, distance, before))
		if least <= before:
			break
	return minf(least, maxf(up, STEEPEST))


## How steeply the view from one point of the aircraft has to rise to clear everything on its way, as height by distance.
static func _slope(context: CameraContext, middle: Vector3, from: Vector3, way: Vector3) -> float:
	var length: float = way.length()
	var count: int = clampi(ceili(length / STEP), 1, MOST)
	var steepest: float = 0.0
	for index: int in range(1, count + 1):
		var away: float = length * index / count
		var off: Vector3 = from + way * (float(index) / count)
		var point: Vector3 = middle + off
		var is_far: bool = off.length() > context.length * OWN_BRIDGE
		var over: float = float((context.screen if is_far else context.roof).call(point.x, -point.z))
		if over > 0.0:
			steepest = maxf(steepest, (context.ground_at(point) + over + ROOM - middle.y) / away)
	return steepest


## The upward angle at which a camera `distance` away from the middle stands on a line of this slope from a point beside the middle.
static func _angle_for(slope: float, from: Vector3, back: Vector3, distance: float, up: float) -> float:
	var low: float = up
	var high: float = PI / 2.0
	for _i: int in ROUNDS:
		var angle: float = (low + high) / 2.0
		if sin(angle) * distance < slope * (back * distance * cos(angle) - from).length():
			low = angle
		else:
			high = angle
	return high
