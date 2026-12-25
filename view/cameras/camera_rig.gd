class_name CameraRig
extends Camera3D
## The one camera of the game. It hands the wishes to the chosen CameraView, keeps the lens out of the
## ground, buildings and the aircraft, and glides from one camera to the next.

const VIEWS: Array[StringName] = [&"chase", &"orbit", &"gear", &"runway", &"tower", &"free"]
## Seconds for a glide, and the distance in metres from which the picture cuts instead.
const GLIDE: float = 0.35
const GLIDE_REACH: float = 400.0
## Metres kept over a roof.
const ROOF_ROOM: float = 1.5
## Roofs are felt this far around, in steps, so the camera climbs towards one instead of jumping.
const FEEL_STEPS: int = 6
const FEEL_STEP: float = 2.0
## Seconds of easing for the climb over roofs.
const CLIMB_TIME: float = 0.05
## Aircraft whose middle is within this share of their length are looked at for being in the way.
const NEAR_BY: float = 0.6
const FAR: float = 30000.0

var view: StringName = &"chase"
## What repairs broken pixels in the camera's picture. There is none where nothing is drawn, as in the tests.
var clean: CleanPicture = CleanPicture.new() if CleanPicture.is_possible() else null
## All aircraft of the followed one's length, which the camera stays out of. The list may change at any time.
var others: Array[Node3D] = []

var _views: Dictionary[StringName, CameraView] = {
	&"chase": ChaseCamera.new(), &"orbit": OrbitCamera.new(), &"gear": GearCamera.new(),
	&"runway": RunwayCamera.new(), &"tower": TowerCamera.new(), &"free": FreeCamera.new(),
}
var _context: CameraContext = CameraContext.new()
var _target: Node3D = null
var _entering: bool = true
var _glide_left: float = 0.0
var _change: bool = false
var _was_indoors: bool = false
var _started: bool = false
var _from_offset: Vector3 = Vector3.ZERO
var _from_turn: Quaternion = Quaternion.IDENTITY
var _from_fov: float = 45.0
var _climb: float = 0.0


## `ground` gives the height of the ground, `roof` the height of roofs above it, both from east and north.
## `screen` is `roof` with whatever else can hide an aircraft, but lets a camera pass below; without it only roofs count.
## Whoever makes the rig keeps the objects behind these alive, for example the RoofMap.
func _init(ground: Callable, roof: Callable, screen: Callable = roof) -> void:
	name = "CameraRig"
	_context.ground = ground
	_context.roof = roof
	_context.screen = screen
	far = FAR
	if clean != null:
		compositor = Compositor.new()
		compositor.compositor_effects = [clean]


## Changes the camera. Choosing the current one again puts it back to its starting framing.
func choose(wanted: StringName) -> void:
	if not _views.has(wanted):
		return
	if wanted == view:
		_views[view].reset()
	view = wanted
	_entering = true
	_change = true


func follow(target: Node3D, length: float) -> void:
	_target = target
	_context.length = length
	_entering = true
	_change = true


## The runway in use: where crews aim, its heading, and how many metres of it lie beyond that point.
func set_touchdown(place: Vector3, heading: float, beyond: float) -> void:
	_context.touchdown = place
	_context.runway_heading = heading
	_context.runway_beyond = beyond


func set_tower(place: Vector3) -> void:
	_context.tower = place


## Moves the camera. Call it once a frame, after the aircraft has moved.
func advance(delta: float, wishes: CameraWishes) -> void:
	_read_target()
	_context.delta = delta
	if is_inside_tree():
		var picture: Vector2 = get_viewport().get_visible_rect().size
		_context.aspect = picture.x / maxf(picture.y, 1.0)
	var chosen: CameraView = _views[view]
	if _entering:
		chosen.enter(_context)
		_entering = false
	var pose: CameraPose = chosen.update(_context, wishes)
	if _change:
		_begin_glide(pose)
		_change = false
	var share: float = 1.0
	if _glide_left > 0.0:
		_glide_left = maxf(_glide_left - delta, 0.0)
		share = smoothstep(0.0, 1.0, 1.0 - _glide_left / GLIDE)
	var place: Vector3 = pose.position + _from_offset * (1.0 - share)
	if not pose.indoors:
		place = _keep_clear(place, pose.room, delta)
	var facing: Basis = Basis.looking_at(pose.aim - (pose.position if share < 1.0 else place), Vector3.UP)
	if share < 1.0:
		facing = Basis(_from_turn.slerp(facing.get_rotation_quaternion(), share))
	transform = Transform3D(facing, place)
	fov = lerpf(_from_fov, pose.fov, share)
	near = pose.near
	_was_indoors = pose.indoors
	_started = true


func _read_target() -> void:
	_context.has_target = _target != null and is_instance_valid(_target)
	if not _context.has_target:
		return
	_context.place = _target.global_transform if _target.is_inside_tree() else _target.transform
	var nose: Vector3 = -_context.place.basis.z
	_context.heading = CameraView.azimuth_of(nose)


func _begin_glide(pose: CameraPose) -> void:
	var offset: Vector3 = position - pose.position
	var near_enough: bool = _started and not pose.indoors and not _was_indoors and offset.length() < GLIDE_REACH
	_glide_left = GLIDE if near_enough else 0.0
	_from_offset = offset if near_enough else Vector3.ZERO
	_from_turn = transform.basis.get_rotation_quaternion()
	_from_fov = fov
	if not near_enough:
		_climb = 0.0


## Over the ground and the roofs, and out of the aircraft without going down again.
func _keep_clear(place: Vector3, room: float, delta: float) -> Vector3:
	place = _leave_aircraft(place)
	var lowest: float = _context.ground_at(place) + room
	var must: float = maxf(lowest, _roof_top(place.x, -place.z))
	var soft: float = must
	for ring: int in range(1, FEEL_STEPS + 1):
		var radius: float = ring * FEEL_STEP
		for way: int in 8:
			var angle: float = TAU * way / 8.0
			soft = maxf(soft, _roof_top(place.x + radius * sin(angle), -place.z + radius * cos(angle)) - radius)
	var wanted: float = maxf(soft - maxf(place.y, must), 0.0)
	_climb = lerpf(_climb, wanted, CameraView.ease_share(delta, CLIMB_TIME))
	if _climb < 0.001:
		_climb = 0.0
	place.y = maxf(place.y, must) + _climb
	# climbing can lead into the aircraft from below
	return _leave_aircraft(place)


func _leave_aircraft(place: Vector3) -> Vector3:
	if not _context.has_target:
		return place
	for other: Node3D in others:
		if other != _target and other.position.distance_to(place) < _context.length * NEAR_BY:
			place = _leave_one(place, other.transform)
	return _leave_one(place, _context.place)


func _leave_one(place: Vector3, aircraft: Transform3D) -> Vector3:
	var own: Vector3 = aircraft.affine_inverse() * place
	var out: Vector3 = AircraftShape.outside(own, _context.length)
	return place if out.is_equal_approx(own) else aircraft * out


## The least height of the lens over a roof at east and north; far below ground in the open.
func _roof_top(east: float, north: float) -> float:
	var roof: float = float(_context.roof.call(east, north))
	if roof <= 0.0:
		return -INF
	return float(_context.ground.call(east, north)) + roof + ROOF_ROOM
