class_name GroundPose
extends RefCounted
## Turns a visit into the picture of an aircraft on the ground: where it stands, how it leans, what its engines and flaps do.
## Everything follows from the trip and the time alone, so nothing has to be kept or saved.

## Seconds. In this time a small difference between the place where the flight module left an aircraft and its path goes away.
const SETTLES: float = 8.0
## Flaps move this many degrees a second.
const FLAP_RATE: float = 1.5
const SPOILERS_DOWN: float = 1.5
## Seconds after stopping at the gate when the crew cuts the fuel, and how fast the fans run down then.
const COOLED: float = 45.0
const RUN_DOWN: float = 9.0
## Seconds after stopping when nothing at an aircraft moves any more.
const STILL: float = 75.0
## Seconds after the tug began to push when the crew starts the right and the left engine, and what a start takes.
const RIGHT_STARTS: float = 20.0
const LEFT_STARTS: float = 62.0
const START_TAKES: float = 32.0
## Seconds after that when the small engine in the tail is switched off, and how long it runs down.
const APU_OFF: float = 25.0
const APU_RUNS_DOWN: float = 8.0
const APU_STARTS: float = 25.0
## Fan speed on top of idle for each m/s2 that the aircraft gains.
const PUSH_FAN: float = 0.32
## How far the nose leg gives way when the aircraft slows down, metres for each m/s2.
const NOSE_DIP: float = 0.055
## Wing tips and engines move a little over the joints of the concrete: metres at taxi speed, and swings a second.
const SHAKE: float = 0.035
const SHAKE_RATE: float = 1.7
const SHAKE_SPEED: float = 10.0
const TAKEOFF_FLAPS: float = 1.0
## Seconds before the push when the red beacon goes on, and metres before the gate where the crew switches off the lamps that would blind
## the marshaller.
const BEACON_BEFORE: float = 20.0
const DARK_BEFORE: float = 45.0

var _net: TaxiNet
var _ground: GroundMap
var _types: Dictionary[String, AircraftType]
## Aircraft at whose gate nothing moves any more keep one state, by number.
var _still: Dictionary[int, AircraftState] = {}


func _init(net: TaxiNet, ground: GroundMap, types: Dictionary[String, AircraftType]) -> void:
	_net = net
	_ground = ground
	_types = types


## How the aircraft stands at its gate or on the way at a moment of game time, in milliseconds.
func of(visit: Visit, time: float) -> AircraftState:
	var is_still: bool = visit.phase == Visit.Phase.PARKED and (visit.handed_over.is_empty() or time - visit.since > STILL * 1000.0)
	if is_still and _still.has(visit.number):
		return _still[visit.number]
	var state: AircraftState = _work_out(visit, time)
	if is_still:
		_still[visit.number] = state
	elif visit.phase != Visit.Phase.PARKED:
		_still.erase(visit.number)
	return state


func _work_out(visit: Visit, time: float) -> AircraftState:
	var type: AircraftType = _types[visit.type_id]
	var state: AircraftState = AircraftState.new()
	state.number = visit.number
	state.callsign = visit.callsign
	state.type_id = visit.type_id
	state.paint = visit.paint
	state.phase = Visit.NAMES[visit.phase]
	state.runway = visit.runway
	state.gear = 1.0
	state.load_factor = 1.0
	var weight: float = float(visit.handed_over.get("mass", type.mass_landing)) * AircraftType.GRAVITY
	for leg: int in 3:
		state.leg_load[leg] = weight * (type.nose_share if leg == 2 else (1.0 - type.nose_share) / 2.0)
	if visit.phase == Visit.Phase.PARKED:
		var stand: TaxiNet.Stand = _net.stands[visit.gate]
		_stand(state, type, _net.node_east[stand.node], _net.node_north[stand.node], stand.heading, 0.0)
		_run_at_gate(state, type, visit, (time - visit.since) / 1000.0)
	else:
		_follow(state, type, visit, time)
	return state


func _follow(state: AircraftState, type: AircraftType, visit: Visit, time: float) -> void:
	var path: TaxiPath = visit.trip.path
	var now: PackedFloat64Array = visit.trip.moment(time)
	var index: int = int(now[0])
	var share: float = now[1]
	var speed: float = now[2]
	var is_pushed: bool = index < path.pushed
	var gaining: float = -now[3] if is_pushed else now[3]
	var heading: float = path.heading[index] + angle_difference(path.heading[index], path.heading[index + 1]) * share
	var east: float = lerpf(path.east[index], path.east[index + 1], share)
	var north: float = lerpf(path.north[index], path.north[index + 1], share)
	var course: float = _course(path, index)
	if visit.phase == Visit.Phase.TAXI_IN:
		var left: float = 1.0 - smoothstep(0.0, SETTLES, (time - visit.trip.begin) / 1000.0)
		if left > 0.0:
			east += float(visit.handed_over["off_east"]) * left
			north += float(visit.handed_over["off_north"]) * left
			heading += float(visit.handed_over["off_heading"]) * left
	_stand(state, type, east, north, heading, gaining)
	state.velocity_east = sin(course) * speed
	state.velocity_north = cos(course) * speed
	state.airspeed = speed
	state.indicated_speed = speed
	var metres: float = lerpf(path.at[index], path.at[index + 1], share)
	var rolled: float = metres - 2.0 * minf(metres, path.at[path.pushed])
	for leg: int in 3:
		var radius: float = type.nose_tyre_radius if leg == 2 else type.main_tyre_radius
		state.wheel_angle[leg] = rolled / radius
		state.wheel_speed[leg] = (-speed if is_pushed else speed) / radius
	state.steering = clampf(angle_difference(heading, course + (PI if is_pushed else 0.0)), -type.steer_tiller, type.steer_tiller)
	if visit.phase == Visit.Phase.TAXI_IN:
		_run_in(state, type, visit, (time - visit.trip.begin) / 1000.0, gaining)
		state.lamps = AircraftState.Lamps.POSITION | AircraftState.Lamps.BEACON
		if path.length - metres > DARK_BEFORE:
			state.lamps |= AircraftState.Lamps.TAXI
	else:
		_run_out(state, type, (time - visit.pushed_at) / 1000.0, gaining)
		state.lamps = AircraftState.Lamps.POSITION
		if time > visit.pushed_at - BEACON_BEFORE * 1000.0:
			state.lamps |= AircraftState.Lamps.BEACON
		if visit.phase == Visit.Phase.LINE_UP:
			state.lamps |= AircraftState.Lamps.STROBE | AircraftState.Lamps.TAXI
		elif metres > path.at[path.pushed] and speed > 0.0:
			state.lamps |= AircraftState.Lamps.TAXI
	var swing: float = SHAKE * minf(speed / SHAKE_SPEED, 1.0)
	var beat: float = time / 1000.0 * TAU * SHAKE_RATE
	state.wing_bend_left += swing * (sin(beat) + 0.6 * sin(beat * 0.61 + visit.number))
	state.wing_bend_right += swing * (sin(beat * 0.93 + 1.0) + 0.6 * sin(beat * 0.61 + visit.number))


## The nose wheel at a moment: east, north and the heading in which it would roll forward.
func nose_wheel(visit: Visit, time: float) -> Vector3:
	if visit.phase == Visit.Phase.PARKED:
		var stand: TaxiNet.Stand = _net.stands[visit.gate]
		return Vector3(_net.node_east[stand.node], _net.node_north[stand.node], stand.heading)
	var path: TaxiPath = visit.trip.path
	var now: PackedFloat64Array = visit.trip.moment(time)
	var index: int = int(now[0])
	var course: float = _course(path, index)
	if index + 2 < path.at.size() and index + 1 != path.pushed:
		# softly from one short straight piece to the next
		course += angle_difference(course, _course(path, index + 1)) * now[1]
	return Vector3(lerpf(path.east[index], path.east[index + 1], now[1]), lerpf(path.north[index], path.north[index + 1], now[1]),
			course + (PI if index < path.pushed else 0.0))


## The direction in which the nose wheel moves on a piece of its path.
static func _course(path: TaxiPath, index: int) -> float:
	return atan2(path.east[index + 1] - path.east[index], path.north[index + 1] - path.north[index])


## Puts all three legs on the ground, which is neither level nor flat.
func _stand(state: AircraftState, type: AircraftType, nose_east: float, nose_north: float, heading: float, gaining: float) -> void:
	var ahead_east: float = sin(heading)
	var ahead_north: float = cos(heading)
	var to_nose: float = type.wheelbase - type.main_back()
	state.east = nose_east - ahead_east * to_nose
	state.north = nose_north - ahead_north * to_nose
	var main_east: float = nose_east - ahead_east * type.wheelbase
	var main_north: float = nose_north - ahead_north * type.wheelbase
	var dip: float = maxf(-gaining, 0.0) * NOSE_DIP
	var nose: float = _ground.height_at(nose_east, nose_north) - dip
	var main: float = _ground.height_at(main_east, main_north)
	state.face(heading, type.parked_pitch + atan((nose - main) / type.wheelbase))
	state.height = lerpf(main, nose, type.main_back() / type.wheelbase) + type.cg_height
	state.wing_bend_left = type.wing_bend(0.0)
	state.wing_bend_right = state.wing_bend_left
	for leg: int in 3:
		var pressed: PackedFloat64Array = type.parked_leg(leg == 2)
		state.leg_strut[leg] = pressed[0] + (dip if leg == 2 else 0.0)
		state.leg_tyre[leg] = pressed[1]


## Engines, flaps and the small engine in the tail on the way to the gate, this many seconds after the runway.
func _run_in(state: AircraftState, type: AircraftType, visit: Visit, since: float, gaining: float) -> void:
	state.fan_left = type.fan_idle_ground + maxf(gaining, 0.0) * PUSH_FAN
	state.fan_right = state.fan_left
	state.flaps = maxf(float(visit.handed_over["flaps"]) - since * FLAP_RATE, 0.0)
	state.spoiler_left = maxf(float(visit.handed_over["spoiler"]) - since / SPOILERS_DOWN, 0.0)
	state.spoiler_right = state.spoiler_left
	state.apu = clampf(float(visit.handed_over["apu"]) + since / APU_STARTS, 0.0, 1.0)


## The same at the gate, this many seconds after it stopped there.
func _run_at_gate(state: AircraftState, type: AircraftType, visit: Visit, stood: float) -> void:
	state.apu = 1.0
	state.lamps = AircraftState.Lamps.POSITION
	if visit.handed_over.is_empty():
		return
	state.fan_left = type.fan_idle_ground * exp(-maxf(stood - COOLED, 0.0) / RUN_DOWN)
	if state.fan_left < 0.01:
		state.fan_left = 0.0
	else:
		state.lamps |= AircraftState.Lamps.BEACON
	state.fan_right = state.fan_left


## The same from the moment when the tug begins to push.
func _run_out(state: AircraftState, type: AircraftType, since: float, gaining: float) -> void:
	var both_run: float = LEFT_STARTS + START_TAKES
	var fan: float = type.fan_idle_ground + (maxf(gaining, 0.0) * PUSH_FAN if since > both_run else 0.0)
	state.fan_right = fan * smoothstep(RIGHT_STARTS, RIGHT_STARTS + START_TAKES, since)
	state.fan_left = fan * smoothstep(LEFT_STARTS, both_run, since)
	state.apu = clampf(1.0 - (since - both_run - APU_OFF) / APU_RUNS_DOWN, 0.0, 1.0)
	state.flaps = clampf((since - both_run) * FLAP_RATE, 0.0, TAKEOFF_FLAPS)
