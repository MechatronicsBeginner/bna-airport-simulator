class_name RunwayCamera
extends CameraView
## People on the grass beside the runway who turn to follow the aircraft. The first stands at the touchdown point, the others further
## on. The picture cuts from one to the next, because a real runway has humps that hide the wheels of a far aircraft.
## While the aircraft is at its gate, where nobody sees it from here, they watch for the next one to land.

## Metres from the middle of the runway, and the least and greatest height of the eyes over the grass.
const BESIDE: float = 75.0
const EYES: float = 2.5
const HIGHEST: float = 8.0
## Metres from one person to the next, and from the last one to the end of the runway.
const POSTS: float = 600.0
const END: float = 50.0
## The picture cuts to the next person when the aircraft is this far past, and back when it has come back this much, in metres.
const PAST: float = 200.0
const BACK: float = 150.0
## An aircraft that leaves the runway by this many metres towards the camera is filmed from the other side.
const TOO_CLOSE: float = 30.0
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
## How far the wheels hang below the middle of the aircraft, as a share of its length.
const WHEELS: float = 0.078
## The ground is felt at this many places between the eyes and the wheels. It must stay this many metres below the line of sight.
const FEELERS: int = 24
const SPARE: float = 0.05
## Seconds of easing when the eyes rise.
const RISE_TIME: float = 0.3
## Where to look while there is no aircraft: metres short of the touchdown point and above it, and with which lens.
const WAIT_SHORT: float = 400.0
const WAIT_HIGH: float = 20.0
const WAIT_LENS: float = 30.0
## An aircraft on the ground is followed up to this many metres beside the middle of the runway, and past its ends as seen from
## the touchdown point and from the far end. One whose middle is more than FLYING lengths over the ground always is.
const ASIDE: float = 260.0
const BEFORE: float = 800.0
const BEYOND: float = 300.0
const FLYING: float = 0.2

var _along: float = 0.0
var _share: float = FIRST_SHARE
var _post: int = 0
var _side: float = 1.0
## Height of the eyes over the grass.
var _eyes: float = EYES


func enter(context: CameraContext) -> void:
	_choose_post(context)
	_eyes = _least_height(context, _foot(context))


func reset() -> void:
	_along = 0.0
	_share = FIRST_SHARE


func update(context: CameraContext, wishes: CameraWishes) -> CameraPose:
	_along = clampf(_along + wishes.turn * WALK_PER_TURN - wishes.look.x * WALK_PER_PULL + wishes.move.x * WALK_SPEED, -REACH, REACH)
	_share = clampf(_share * exp(wishes.zoom), LEAST_SHARE, MOST_SHARE)
	var cut: bool = _choose_post(context)
	var pose: CameraPose = CameraPose.new()
	pose.position = _foot(context)
	var wanted: float = _least_height(context, pose.position)
	_eyes = wanted if cut else lerpf(_eyes, wanted, ease_share(context.delta, RISE_TIME))
	pose.position.y += _eyes
	pose.room = EYES
	pose.near = 0.5
	if _is_near(context):
		pose.aim = context.place.origin
		pose.fov = _lens(context, pose)
	else:
		pose.aim = context.touchdown - direction(context.runway_heading, 0.0) * WAIT_SHORT + Vector3.UP * WAIT_HIGH
		pose.fov = clampf(WAIT_LENS * FIRST_SHARE / _share, LONGEST, WIDEST)
	return pose


## Whether there is an aircraft that flies, or that stands or rolls near the runway.
func _is_near(context: CameraContext) -> bool:
	if not context.has_target:
		return false
	var place: Vector3 = context.place.origin
	if place.y - context.ground_at(place) > context.length * FLYING:
		return true
	var along: float = (place - context.touchdown).dot(direction(context.runway_heading, 0.0))
	var across: float = (place - context.touchdown).dot(direction(context.runway_heading + PI / 2.0, 0.0))
	return absf(across) < ASIDE and along > -BEFORE and along < context.runway_beyond + BEYOND


## Picks the person who has the best view. Returns true if the picture cuts.
func _choose_post(context: CameraContext) -> bool:
	var post: int = _post
	var side: float = _side
	if not _is_near(context):
		_post = 0
		_side = 1.0
		return post != _post or side != _side
	var away: Vector3 = context.place.origin - context.touchdown
	var along: float = away.dot(direction(context.runway_heading, 0.0))
	var last: int = floori(maxf(context.runway_beyond - END, 0.0) / POSTS)
	_post = mini(_post, last)
	while _post < last and along > _post * POSTS + PAST:
		_post += 1
	while _post > 0 and along < (_post - 1) * POSTS + PAST - BACK:
		_post -= 1
	if away.dot(direction(context.runway_heading + PI / 2.0, 0.0)) * _side > TOO_CLOSE:
		_side = -_side
	return post != _post or side != _side


## Where the person stands.
func _foot(context: CameraContext) -> Vector3:
	var ahead: Vector3 = direction(context.runway_heading, 0.0)
	var right: Vector3 = direction(context.runway_heading + PI / 2.0, 0.0)
	var foot: Vector3 = context.touchdown + ahead * (_post * POSTS + _along) + right * BESIDE * _side
	foot.y = context.ground_at(foot)
	return foot


## The height of the eyes from which the ground hides no wheel, within reason.
func _least_height(context: CameraContext, foot: Vector3) -> float:
	if not _is_near(context):
		return EYES
	var wheels: Vector3 = context.place.origin + Vector3.DOWN * context.length * WHEELS
	wheels.y = maxf(wheels.y, context.ground_at(wheels))
	var height: float = EYES
	for index: int in FEELERS:
		var share: float = (index + 1.0) / (FEELERS + 1.0)
		var over: Vector3 = foot.lerp(wheels, share)
		height = maxf(height, (context.ground_at(over) + SPARE - wheels.y * share) / (1.0 - share) - foot.y)
	return minf(height, HIGHEST)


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
