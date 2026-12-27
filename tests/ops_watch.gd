class_name OpsWatch
extends RefCounted
## Watches the ground from above and notes every moment in which two aircraft touch, or somebody stands still for too long.

## Half of the outline of a 737-800: metres behind the nose, and to the side.
const OUTLINE: PackedVector2Array = [Vector2(0, 0.3), Vector2(1.5, 1.3), Vector2(4, 1.9), Vector2(13.4, 1.9), Vector2(18.6, 17.2),
	Vector2(20.6, 17.9), Vector2(21.2, 17.9), Vector2(20.6, 6), Vector2(21.5, 1.9), Vector2(32, 1.6), Vector2(36.3, 7), Vector2(38.6, 7.2),
	Vector2(39, 1), Vector2(39.5, 0.3)]
const LENGTH: float = 39.5
## From the nose back to the centre of gravity, metres.
const TO_NOSE: float = 18.7

var touches: PackedStringArray = []
## The longest time that anybody took from the runway to the gate, and from being ready to the takeoff, in seconds.
var longest_in: float = 0.0
var longest_out: float = 0.0
var most_on_ground: int = 0
var most_in_line: int = 0

var _pose: GroundPose
var _ready: Dictionary[int, int] = {}
var _landed: Dictionary[int, int] = {}
var _before: Dictionary[int, Vector3] = {}
var jumps: PackedStringArray = []


func _init(ops: OpsModule, flights: FlightModule) -> void:
	_pose = GroundPose.new(ops.net, flights.ground, flights.types)


func look(ops: OpsModule, now: int, seconds: float) -> void:
	var aircraft: Array[AircraftState] = []
	for visit: Visit in ops.visits:
		if visit.is_on_ground():
			aircraft.append(_pose.of(visit, now))
	most_on_ground = maxi(most_on_ground, aircraft.size())
	for end: String in ops.runways:
		most_in_line = maxi(most_in_line, ops.runways[end].queue.size())
	for visit: Visit in ops.visits:
		if visit.phase == Visit.Phase.ROLLOUT:
			_landed[visit.number] = now
		elif visit.phase == Visit.Phase.PARKED:
			if _landed.has(visit.number):
				longest_in = maxf(longest_in, (now - _landed[visit.number]) / 1000.0)
				_landed.erase(visit.number)
			_ready[visit.number] = visit.ready_at
		elif visit.phase == Visit.Phase.TAKEOFF and _ready.has(visit.number):
			longest_out = maxf(longest_out, (now - _ready[visit.number]) / 1000.0)
			_ready.erase(visit.number)
	var moving: Array[AircraftState] = []
	var here: Dictionary[int, Vector3] = {}
	for state: AircraftState in aircraft:
		if state.phase != Visit.NAMES[Visit.Phase.PARKED]:
			moving.append(state)
		here[state.number] = Vector3(state.east, state.airspeed, state.north)
		if _before.has(state.number):
			var last: Vector3 = _before[state.number]
			var way: float = Vector2(state.east - last.x, state.north - last.z).length()
			if way > maxf(state.airspeed, last.y) * seconds + 1.5 * seconds:
				jumps.append("%.0f s: %s %s jumped %.1f m" % [now / 1000.0, state.callsign, state.phase, way])
	_before = here
	for one: AircraftState in moving:
		for other: AircraftState in aircraft:
			if other == one or absf(one.east - other.east) > LENGTH or absf(one.north - other.north) > LENGTH:
				continue
			if not Geometry2D.intersect_polygons(_shape(one, one), _shape(other, one)).is_empty():
				touches.append("%.0f s: %s (%s) touches %s (%s) at %.0f, %.0f" % [now / 1000.0, one.callsign, one.phase, other.callsign, other.phase, one.east, one.north])


static func _shape(state: AircraftState, from: AircraftState) -> PackedVector2Array:
	var heading: float = 2.0 * atan2(state.turn_z, state.turn_w)
	var ahead: Vector2 = Vector2(sin(heading), cos(heading))
	var right: Vector2 = Vector2(ahead.y, -ahead.x)
	var nose: Vector2 = Vector2(state.east - from.east, state.north - from.north) + ahead * TO_NOSE
	var out: PackedVector2Array = []
	for point: Vector2 in OUTLINE:
		out.append(nose - ahead * point.x + right * point.y)
	for index: int in range(OUTLINE.size() - 1, -1, -1):
		out.append(nose - ahead * OUTLINE[index].x - right * OUTLINE[index].y)
	return out
