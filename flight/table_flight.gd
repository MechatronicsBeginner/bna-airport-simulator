class_name TableFlight
extends RefCounted
## A landing or takeoff that follows the tables instead of the physics, because nobody watches it. It knows from its beginning when it will
## be where, and tells its state at every moment, so that it can be drawn or handed to the physics in between.

const STATE: PackedStringArray = ["number", "type_id", "runway", "callsign", "paint", "mass", "leaves", "goes_around", "exits", "exit_index",
	"distance", "begins", "over", "touches", "ends", "along", "height", "speed", "place", "end_speed", "round"]
const GLIDE: float = Pilot.GLIDE
## From here on the last speed is flown, metres before the threshold, and how much faster that is than the touchdown, m/s.
const STEADY_FROM: float = 7500.0
const FASTER: float = 4.0
## Nose up on approach and while it climbs, radians, and metres a second that it climbs.
const APPROACH_PITCH: float = 2.5 * PI / 180.0
const CLIMB_PITCH: float = 12.0 * PI / 180.0
const CLIMB_RATE: float = 11.0
## Seconds in which the nose comes down after the touchdown, and in which it goes up in the last part of the takeoff roll.
const NOSE_TIME: float = 4.0
const LANDING_FLAPS: float = 30.0
const TAKEOFF_FLAPS: float = 1.0
const APPROACH_FAN: float = 0.5
const TAKEOFF_FAN: float = 0.92

var number: int
var type_id: String
var runway: String
var callsign: String = ""
var paint: String = ""
var mass: float = 0.0
## Whether it takes off or has broken off its landing: it goes away from here.
var leaves: bool = false
var goes_around: bool = false
## As in Pilot.leave_at(): [metres of the nose wheel past the threshold, speed].
var exits: Array = []
var exit_index: int = 0
## Metres before the threshold where its approach began.
var distance: float = 0.0
## Milliseconds. Landing: at the threshold, the touchdown, and the exit. Takeoff: `touches` is when it leaves the ground, `ends` when it is
## gone.
var begins: int = 0
var over: int = 0
var touches: int = 0
var ends: int = 0
## Metres of the main wheels past the threshold at the touchdown, or where the takeoff roll or the climb begins, the height there above the
## runway, and the speed over the ground at the touchdown, or when it leaves the ground.
var along: float = 0.0
var height: float = 0.0
var speed: float = 0.0
## Metres past the threshold and speed at the end of the roll.
var place: float = 0.0
var end_speed: float = 0.0
## Goes up when its plan changes, so that news of the old plan are not believed any more.
var round: int = 0


## Seconds that an approach takes from so many metres before the threshold on.
static func approach_time(table: FlightTables.Landing, metres: float) -> float:
	var steady: float = table.touchdown_speed + FASTER
	if metres <= STEADY_FROM:
		return metres / steady
	var share: float = (metres - STEADY_FROM) / (FlightTables.FAR - STEADY_FROM)
	return lerpf(STEADY_FROM / steady, table.approach, share)


## Metres before the threshold at a moment of the approach, and the speed there.
func on_approach(time: float) -> PackedFloat64Array:
	var left: float = (over - time) / 1000.0
	var steady: float = speed + FASTER
	if left <= STEADY_FROM / steady or distance <= STEADY_FROM:
		return [left * steady, steady]
	var faster: float = (distance - STEADY_FROM) / maxf((over - begins) / 1000.0 - STEADY_FROM / steady, 1.0)
	return [STEADY_FROM + (left - STEADY_FROM / steady) * faster, faster]


## Metres past the threshold and the speed at a moment between two others, for something that slows down or speeds up evenly between them.
## The way between is given, so the times and both speeds need not fit exactly.
static func _roll(time: float, from_time: float, to_time: float, from_place: float, to_place: float, from_speed: float,
		to_speed: float) -> PackedFloat64Array:
	var whole: float = maxf((to_time - from_time) / 1000.0, 0.1)
	var share: float = clampf((time - from_time) / 1000.0 / whole, 0.0, 1.0)
	var square: float = share * share
	var cube: float = square * share
	var metres: float = (2.0 * cube - 3.0 * square + 1.0) * from_place + (cube - 2.0 * square + share) * whole * from_speed \
			+ (3.0 * square - 2.0 * cube) * to_place + (cube - square) * whole * to_speed
	var rate: float = (6.0 * square - 6.0 * share) * (from_place - to_place) / whole + (3.0 * square - 4.0 * share + 1.0) * from_speed \
			+ (3.0 * square - 2.0 * share) * to_speed
	return [metres, maxf(rate, 0.0)]


## The aircraft at a moment, in milliseconds. Everything that only the physics knows, such as the play of the controls, stays at rest.
func state_at(time: float, type: AircraftType, frame: RunwayFrame, ground: GroundMap) -> AircraftState:
	var state: AircraftState = AircraftState.new()
	var now: PackedFloat64Array
	var above: float = 0.0
	var climbs: float = 0.0
	var pitch: float = type.parked_pitch
	var on_ground: bool = false
	state.flaps = LANDING_FLAPS
	state.gear = 1.0
	state.fan_left = type.fan_idle_ground
	if not leaves and time < over:
		now = on_approach(time)
		now[0] = -now[0]
		above = Pilot.CROSSING_HEIGHT - now[0] * tan(GLIDE)
		climbs = -now[1] * tan(GLIDE)
		pitch = APPROACH_PITCH
		state.fan_left = APPROACH_FAN
		state.phase = Pilot.PHASE_NAMES[Pilot.Phase.APPROACH]
	elif not leaves and time < touches:
		now = _roll(time, over, touches, 0.0, along, speed + FASTER, speed)
		var left: float = float(touches - time) / maxi(touches - over, 1)
		above = Pilot.CROSSING_HEIGHT * left * left
		climbs = -2.0 * Pilot.CROSSING_HEIGHT * left / maxf((touches - over) / 1000.0, 0.1)
		pitch = lerpf(2.0 * APPROACH_PITCH, APPROACH_PITCH, left)
		state.phase = Pilot.PHASE_NAMES[Pilot.Phase.FLARE]
	elif not leaves:
		now = _roll(time, touches, ends, along, place, speed, end_speed)
		on_ground = true
		pitch = lerpf(2.0 * APPROACH_PITCH, type.parked_pitch, clampf((time - touches) / 1000.0 / NOSE_TIME, 0.0, 1.0))
		state.spoiler_left = 1.0
		state.phase = Pilot.PHASE_NAMES[Pilot.Phase.ROLLOUT]
	elif time < touches:
		# the engines take a few seconds until it begins to roll, which the even curve swallows
		now = _roll(time, begins, touches, along, place, 0.0, speed)
		on_ground = true
		pitch = lerpf(CLIMB_PITCH / 2.0, type.parked_pitch, clampf((touches - time) / 1000.0 / NOSE_TIME, 0.0, 1.0))
		state.flaps = TAKEOFF_FLAPS
		state.fan_left = TAKEOFF_FAN
		state.phase = Pilot.PHASE_NAMES[Pilot.Phase.TAKEOFF_ROLL]
	else:
		var since: float = (time - touches) / 1000.0
		now = [place + since * speed, speed]
		climbs = CLIMB_RATE * clampf(since / NOSE_TIME, 0.0, 1.0)
		above = height + CLIMB_RATE * (since - NOSE_TIME / 2.0 if since > NOSE_TIME else since * since / NOSE_TIME / 2.0)
		pitch = lerpf(CLIMB_PITCH / 2.0, CLIMB_PITCH, clampf(since / NOSE_TIME, 0.0, 1.0))
		state.flaps = TAKEOFF_FLAPS
		state.gear = clampf(1.0 - (since - NOSE_TIME) / NOSE_TIME, 0.0, 1.0)
		state.fan_left = TAKEOFF_FAN
		state.phase = Pilot.PHASE_NAMES[Pilot.Phase.GO_AROUND if goes_around else Pilot.Phase.CLIMB]
	state.number = number
	state.callsign = callsign
	state.type_id = type_id
	state.paint = paint
	state.runway = runway
	state.fan_right = state.fan_left
	state.spoiler_right = state.spoiler_left
	state.load_factor = 1.0
	state.velocity_east = now[1] * sin(frame.heading)
	state.velocity_north = now[1] * cos(frame.heading)
	state.velocity_up = climbs
	state.airspeed = now[1]
	state.indicated_speed = now[1]
	var middle: float = now[0] + type.main_back()
	state.east = frame.east_at(middle, 0.0)
	state.north = frame.north_at(middle, 0.0)
	var floor_height: float = frame.threshold_height if now[0] < 0.0 else ground.height_at(state.east, state.north)
	state.height = floor_height + above + type.cg_height
	state.face(frame.heading, pitch)
	for leg: int in 3:
		var pressed: PackedFloat64Array = type.parked_leg(leg == 2) if on_ground else PackedFloat64Array([0.0, 0.0])
		state.leg_strut[leg] = pressed[0]
		state.leg_tyre[leg] = pressed[1]
		if on_ground:
			state.wheel_speed[leg] = now[1] / (type.nose_tyre_radius if leg == 2 else type.main_tyre_radius)
			state.leg_load[leg] = mass * AircraftType.GRAVITY * (type.nose_share if leg == 2 else (1.0 - type.nose_share) / 2.0)
	var lift: float = 0.0 if on_ground else mass * AircraftType.GRAVITY
	state.wing_bend_left = type.wing_bend(lift)
	state.wing_bend_right = state.wing_bend_left
	return state


func to_dictionary() -> Dictionary:
	return SaveFields.read(self, STATE)


static func from_dictionary(values: Dictionary) -> TableFlight:
	var out: TableFlight = TableFlight.new()
	SaveFields.write(out, values)
	return out
