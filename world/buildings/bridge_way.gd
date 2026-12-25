class_name BridgeWay
extends RefCounted
## The way of a jet bridge between the place where it waits and the aircraft's door, and what its driven wheels do on it.
##
## The cab looks at the aircraft all the time, moves over beside the door and comes in straight at the end, so that the hood never sweeps along
## the body. tools/ground/bridge_way.py knows the same curve and keeps everything else off it. All places are metres in the drawing's axes, counted
## from the floor of the round joint.

## The last metres to the door, which are straight.
const STRAIGHT: float = 1.5
## From the middle of the cab back along the tunnels to the axle, and from the middle of the axle to each wheel.
const AXLE_BACK: float = 3.3
const TRACK: float = 0.83
## The way is worked out at so many places.
const PLACES: int = 72
## The driver speeds up and slows down over so many metres, and creeps up to the door with this share of the speed over the last ones.
const GAINS: float = 0.5
const CREEPS: float = 0.35
const CREEPING: Vector2 = Vector2(0.4, 1.6)
const SLOWEST: float = 0.15

## How everything stands at one moment.
class Spot:
	extends RefCounted
	## The middle on which the cab turns, at its floor.
	var cab: Vector3
	## The ground below the cab.
	var ground: float
	## The middle of the axle, at the height of the cab's floor, and the heading in which it rolls forward, in radians, clockwise from north.
	var axle: Vector3
	var heading: float
	## Metres that the left and the right wheel have rolled forward.
	var left: float
	var right: float


## Where it waits and where it stands at the aircraft.
var rest: Vector3
var door: Vector3
## The way the cab looks all the time, level.
var look: Vector3
var _grounds: Vector2
var _cabs: PackedVector3Array = []
var _axles: PackedVector3Array = []
var _headings: PackedFloat64Array = []
var _left: PackedFloat64Array = []
var _right: PackedFloat64Array = []
## When it is at each place, as a share of the time of the drive.
var _times: PackedFloat64Array = []


func _init(p_rest: Vector3, p_door: Vector3, cab_heading: float, grounds: Vector2) -> void:
	rest = p_rest
	door = p_door
	look = Vector3(sin(cab_heading), 0.0, -cos(cab_heading))
	_grounds = grounds
	for index: int in PLACES:
		var cab: Vector3 = _cab_at(float(index) / (PLACES - 1))
		_cabs.append(cab)
		_axles.append(cab - Vector3(cab.x, 0.0, cab.z).normalized() * AXLE_BACK)
	if not moves():
		return
	_roll()
	_time()


func moves() -> bool:
	return not rest.is_equal_approx(door)


## Where everything is at this share of the time of the drive: 0 where it waits, 1 at the aircraft.
func at(share: float) -> Spot:
	var spot: Spot = Spot.new()
	if not moves():
		spot.cab = door
		spot.ground = _grounds.y
		spot.axle = _axles[0]
		spot.heading = atan2(look.x, -look.z)
		return spot
	var next: int = clampi(_times.bsearch(clampf(share, 0.0, 1.0)), 1, PLACES - 1)
	var part: float = clampf((share - _times[next - 1]) / maxf(_times[next] - _times[next - 1], 1e-9), 0.0, 1.0)
	spot.cab = _cabs[next - 1].lerp(_cabs[next], part)
	spot.ground = lerpf(_grounds.x, _grounds.y, (next - 1 + part) / (PLACES - 1))
	spot.axle = _axles[next - 1].lerp(_axles[next], part)
	spot.heading = lerpf(_headings[next - 1], _headings[next], part)
	spot.left = lerpf(_left[next - 1], _left[next], part)
	spot.right = lerpf(_right[next - 1], _right[next], part)
	return spot


## The cab's middle where this share of the way to the door is gone.
func _cab_at(share: float) -> Vector3:
	var aside: Vector3 = look.cross(Vector3.UP)
	var far: float = (door - rest).dot(look)
	var over: float = (rest - door).dot(aside)
	var left: float = far * (1.0 - share)
	var t: float = smoothstep(0.0, 1.0, (left - STRAIGHT) / maxf(far - STRAIGHT, 1e-6))
	var cab: Vector3 = door - look * left + aside * over * t
	cab.y = lerpf(rest.y, door.y, smoothstep(0.0, 1.0, share))
	return cab


## The axle points along its way, and its wheels roll as far as they are moved over the ground.
func _roll() -> void:
	for index: int in PLACES:
		var way: Vector3 = _axles[mini(index + 1, PLACES - 1)] - _axles[maxi(index - 1, 0)]
		var heading: float = atan2(way.x, -way.z)
		_headings.append(heading if index == 0 else _headings[index - 1] + angle_difference(_headings[index - 1], heading))
	_left.append(0.0)
	_right.append(0.0)
	for index: int in range(1, PLACES):
		var gone: Vector3 = _axles[index] - _axles[index - 1]
		var far: float = Vector2(gone.x, gone.z).length()
		var turn: float = _headings[index] - _headings[index - 1]
		_left.append(_left[index - 1] + far + turn * TRACK)
		_right.append(_right[index - 1] + far - turn * TRACK)


func _time() -> void:
	var gone: PackedFloat64Array = [0.0]
	for index: int in range(1, PLACES):
		gone.append(gone[index - 1] + _cabs[index].distance_to(_cabs[index - 1]))
	var whole: float = gone[PLACES - 1]
	_times.append(0.0)
	for index: int in range(1, PLACES):
		var middle: float = (gone[index] + gone[index - 1]) / 2.0
		var left: float = whole - middle
		var speed: float = minf(minf(sqrt(middle / GAINS), sqrt(left / GAINS)), 1.0) * lerpf(CREEPS, 1.0, smoothstep(CREEPING.x, CREEPING.y, left))
		_times.append(_times[index - 1] + (gone[index] - gone[index - 1]) / maxf(speed, SLOWEST))
	var last: float = _times[PLACES - 1]
	for index: int in PLACES:
		_times[index] /= last
