class_name Pilot
extends RefCounted
## Flies an approach and landing, a takeoff or a go-around the way an airline crew does.
##
## The crew decides on a path, a speed and a braking plan. Hands turns that into control movements.
## Each crew has its own habits, drawn once, so no two landings are the same.

enum Phase { APPROACH, FLARE, ROLLOUT, STOPPED, LINED_UP, TAKEOFF_ROLL, CLIMB, GO_AROUND }

## Ground speed below which the crew thinks of the gate, m/s.
const APU_BELOW: float = 20.0
const PHASE_NAMES: PackedStringArray = ["approach", "flare", "rollout", "stopped", "lined up", "takeoff roll", "climb", "go-around"]
const STATE: PackedStringArray = [
	"phase", "landing_flaps", "takeoff_flaps", "target_speed", "time_in_phase", "exit_place", "exit_speed",
	"_speed", "_drag", "_path_trim", "_across_trim", "_speed_trim", "_pitch_wanted", "_flare_time", "_flare_fan", "_wobble",
	"_time_to_wobble", "_slowest", "_autobrake", "_nose_down", "_airborne", "_heading_wanted", "_unstable", "went_around",
	"exits", "exit_speeds", "exit_index", "leaves_at_exit",
]
const HABITS: PackedStringArray = [
	"speed_error", "height_error", "across_aim", "flare_height", "sink_aim", "idle_height", "straighten_height", "crab_kept", "pace",
	"comfortable_braking", "full_reverse", "takeoff_fan", "rotation_rate",
]

const GRAVITY: float = 9.80665
const KNOT: float = 1852.0 / 3600.0
const FEET: float = 0.3048
const GLIDE: float = 3.0 * PI / 180.0
## Height of the main wheels over the threshold on a normal approach, 34 ft.
const CROSSING_HEIGHT: float = 34.0 * FEET
## Deceleration of the automatic brake settings 1, 2, 3 and MAX, m/s².
const AUTOBRAKES: PackedFloat64Array = [1.22, 1.52, 2.19, 4.27]
## Below this the crew leaves the automatic brake and plays the pedals to reach the exit.
const PEDALS_BELOW: float = 65.0 * KNOT
const REVERSE_UNTIL: float = 60.0 * KNOT
const STOW_BELOW: float = 30.0 * KNOT
## With an exit still far away the crew lets the aircraft roll and brakes late, to leave the runway soon: no brakes while less than the first
## number would do, all that is needed from the second on, m/s².
const LATE_BRAKING: Vector2 = Vector2(0.5, 0.8)
## Below this speed a little power keeps it rolling to such an exit, and the most power that takes.
const ROLL_LEAST: float = 30.0 * KNOT
const ROLL_FAN: float = 0.5
## Below this the approach must be steady, or the crew goes around. Airlines use 500 ft in clear weather.
const STEADY_BELOW: float = 500.0 * FEET
## The ground proximity warning calls "sink rate" below this height for the rate: 572 ft less than 0.6035 ft
## for each foot a minute. That allows 5.1 m/s at the threshold and 7.4 m/s at 300 ft.
const WARNING_OFFSET: float = 572.0 * FEET
const WARNING_SLOPE: float = 0.6035 * 60.0
## Seconds the crew needs to see that something is wrong and act.
const PATIENCE: float = 0.7
## Close to the ground the crew stops chasing the glide path and holds the attitude.
const LOW: float = 200.0 * FEET
const STRAIGHTEN_RATE: float = 4.5 * PI / 180.0
const CLIMB_PITCH: float = 15.0 * PI / 180.0

var airframe: Airframe
var hands: Hands
var runway: RunwayFrame
var chance: RandomNumberGenerator

var phase: int = Phase.APPROACH
var landing_flaps: float = 30.0
var takeoff_flaps: float = 1.0
## True airspeed to hold, m/s.
var target_speed: float = 0.0
var time_in_phase: float = 0.0
## Where the aircraft plans to leave the runway, metres past the threshold, and how fast it may be there.
var exit_place: float = 0.0
var exit_speed: float = 15.0 * KNOT
## Exits that lead to the gate: metres of the main wheels past the threshold, and how fast one may turn off there. Without them the crew
## takes any exit of the runway.
var exits: PackedFloat64Array = []
var exit_speeds: PackedFloat64Array = []
var exit_index: int = -1
## Whether somebody else takes the aircraft over at the exit. Otherwise it stops there.
var leaves_at_exit: bool = false
## Why the crew broke off the landing by itself, or "".
var went_around: String = ""

var speed_error: float = 0.0
var height_error: float = 0.0
var across_aim: float = 0.0
var flare_height: float = 12.0
var sink_aim: float = 0.8
## The engines reach idle here. By the book that is the touchdown itself.
var idle_height: float = 1.5
var straighten_height: float = 5.0
var crab_kept: float = 0.2
## Above 1 for a slow crew, below 1 for a quick one.
var pace: float = 1.0
var comfortable_braking: float = 1.5
var full_reverse: float = 1.0
var takeoff_fan: float = 0.92
var rotation_rate: float = 2.5 * PI / 180.0

## True airspeed below which the crew gives the approach up. What is added for wind and gusts is there to be used.
var _slowest: float = 0.0
var _speed: float = 0.0
var _drag: float = 0.0
var _path_trim: float = 0.0
var _across_trim: float = 0.0
var _speed_trim: float = 0.0
var _pitch_wanted: float = 0.0
var _flare_time: float = 3.0
var _flare_fan: float = 0.5
var _wobble: float = 0.0
var _time_to_wobble: float = 0.0
var _autobrake: float = 0.0
var _nose_down: float = 0.0
var _airborne: float = 0.0
var _heading_wanted: float = 0.0
var _unstable: float = 0.0


func _init(p_airframe: Airframe, p_runway: RunwayFrame, p_chance: RandomNumberGenerator) -> void:
	airframe = p_airframe
	hands = Hands.new(airframe)
	runway = p_runway
	chance = p_chance


## Gives this crew its own habits. Without it they fly by the book.
func draw_habits() -> void:
	# Crews are seldom slower than planned and often faster (DOT/FAA/AR-07/7, section 4.3). How much is an estimate.
	speed_error = chance.randfn(1.8, 1.3)
	height_error = chance.randfn(0.0, 1.0)
	across_aim = clampf(chance.randfn(0.0, 0.9), -2.5, 2.5)
	flare_height = clampf(chance.randfn(12.0, 1.8), 7.0, 17.0)
	sink_aim = clampf(chance.randfn(0.8, 0.25), 0.3, 1.5)
	idle_height = clampf(chance.randfn(1.5, 1.2), 0.0, 5.0)
	straighten_height = clampf(chance.randfn(5.0, 0.8), 3.0, 7.0)
	crab_kept = clampf(chance.randfn(0.2, 0.12), 0.0, 0.5)
	pace = clampf(chance.randfn(1.0, 0.2), 0.6, 1.6)
	comfortable_braking = clampf(chance.randfn(1.5, 0.2), 1.0, 2.1)
	full_reverse = 1.0 if chance.randf() < 0.6 else 0.0
	takeoff_fan = clampf(chance.randfn(0.92, 0.02), 0.86, 0.98)
	rotation_rate = deg_to_rad(clampf(chance.randfn(2.5, 0.3), 1.8, 3.3))


## Puts the aircraft on a steady approach, this far before the threshold, trimmed and configured.
func begin_approach(air: Air, before_threshold: float) -> void:
	var type: AircraftType = airframe.type
	phase = Phase.APPROACH
	time_in_phase = 0.0
	_configure(before_threshold)
	airframe.flaps = airframe.want_flaps
	airframe.gear = airframe.want_gear
	var wheels: float = CROSSING_HEIGHT + height_error + before_threshold * tan(GLIDE)
	var above: float = wheels + type.cg_height
	air.pass_over(runway.threshold_height + above, above, 75.0, type.span, 0.0)
	var speed: float = _approach_speed(air, before_threshold)
	var steady: float = air.steady_wind(above)
	var head: float = steady * cos(air.weather.wind_from - runway.heading)
	var side: float = steady * sin(air.weather.wind_from - runway.heading)
	var crab: float = asin(clampf(side / speed, -0.5, 0.5))
	var ground_speed: float = speed * cos(crab) - head
	var sink: float = ground_speed * tan(GLIDE)
	airframe.above_ground = above
	airframe.elevator = 0.0
	airframe.spoiler = 0.0
	airframe.refresh(air)
	var lift: float = airframe.mass * GRAVITY * cos(sink / speed)
	var angle: float = airframe.angle_for_lift(lift, air.density, speed, 0.0)
	airframe.set_attitude(0.0, angle - asin(sink / speed), runway.heading + crab)
	airframe.velocity_north = ground_speed * cos(runway.heading)
	airframe.velocity_east = ground_speed * sin(runway.heading)
	airframe.velocity_down = sink
	airframe.airspeed = speed
	# The centre of gravity sits ahead of and above the wheels, so step back from where they should be.
	var free: LandingLeg = airframe.legs[0]
	var pitch: float = airframe.pitch()
	airframe.height = runway.threshold_height + wheels - sin(pitch) * free.x + cos(pitch) * free.z
	airframe.above_ground = airframe.height - runway.threshold_height
	airframe.east = runway.east_at(-before_threshold - free.x, across_aim)
	airframe.north = runway.north_at(-before_threshold - free.x, across_aim)
	var thrust: float = airframe.drag_at(lift, air.density, speed) - airframe.mass * GRAVITY * sink / speed
	airframe.fan_left = airframe.fan_for_thrust(thrust, air, speed)
	airframe.fan_right = airframe.fan_left
	airframe.want_fan = airframe.fan_left
	# Let the stabilizer carry what is left, so the elevator starts in the middle.
	var push: float = 0.5 * air.density * speed * speed * type.wing_area
	var share: float = lift / push
	var nose_down: float = type.pitch_per_angle * angle + type.pitch_ground * share * (1.0 - airframe.away_from_ground())
	nose_down += thrust * type.engine_drop / (push * type.chord)
	airframe.stabilizer = -nose_down / type.pitch_per_stabilizer
	airframe.want_stabilizer = airframe.stabilizer
	airframe.want_brake = 0.0
	airframe.angle_of_attack = angle
	airframe.thrust = thrust
	hands.settle()
	_speed = speed
	_drag = airframe.drag_at(lift, air.density, speed)
	_path_trim = 0.0
	_across_trim = 0.0
	_speed_trim = 0.0
	_unstable = 0.0
	went_around = ""


## Which exits may be taken: [metres of the nose wheel past the threshold, speed] for each, the nearest first.
func leave_at(places: Array) -> void:
	leaves_at_exit = true
	for place: Array in places:
		exits.append(float(place[0]) - airframe.type.wheelbase)
		exit_speeds.append(float(place[1]))


## Seconds until it is at its exit, if it slows down evenly.
func seconds_to_exit() -> float:
	return 2.0 * maxf(exit_place - wheels_along(), 0.0) / maxf(ground_speed() + exit_speed, 1.0)


## Puts the aircraft at rest on the runway, ready to go. `along` is where its centre of gravity stands, metres past the landing threshold.
func begin_takeoff(air: Air, along: float, ground: GroundMap) -> void:
	phase = Phase.LINED_UP
	time_in_phase = 0.0
	var type: AircraftType = airframe.type
	airframe.set_attitude(0.0, type.parked_pitch, runway.heading)
	airframe.east = runway.east_at(along, 0.0)
	airframe.north = runway.north_at(along, 0.0)
	airframe.velocity_north = 0.0
	airframe.velocity_east = 0.0
	airframe.velocity_down = 0.0
	airframe.height = ground.height_at(airframe.east, airframe.north) + type.cg_height
	airframe.above_ground = type.cg_height
	airframe.flaps = takeoff_flaps
	airframe.want_flaps = takeoff_flaps
	airframe.gear = 1.0
	airframe.want_gear = 1.0
	airframe.fan_left = type.fan_idle_ground
	airframe.fan_right = type.fan_idle_ground
	airframe.want_fan = type.fan_idle_ground
	airframe.want_brake = type.brake_force_max
	airframe.brake = type.brake_force_max
	air.pass_over(airframe.height, airframe.above_ground, 0.0, type.span, 0.0)
	var plan: TakeoffPlan = TakeoffPlan.new(type, air, takeoff_flaps, air.weather.headwind(runway.heading), runway.length - wheels_along())
	airframe.set_mass(plan.heaviest(airframe.mass))
	takeoff_fan = plan.fan_for(airframe.mass, takeoff_fan)
	airframe.refresh(air)
	# Set close to the climb speed, so the aircraft holds it nearly hands off.
	var angle: float = airframe.angle_for_lift(airframe.mass * GRAVITY, AircraftType.SEA_LEVEL_DENSITY, climb_speed(), 0.0)
	airframe.stabilizer = -type.pitch_per_angle * angle / type.pitch_per_stabilizer * 0.7
	airframe.want_stabilizer = airframe.stabilizer
	hands.settle()
	for index: int in airframe.legs.size():
		airframe.legs[index].strut = type.parked_leg(index == 2)[0]


func rotation_speed() -> float:
	return TakeoffPlan.rotation_speed(airframe.type, airframe.mass, takeoff_flaps)


func climb_speed() -> float:
	return 1.13 * airframe.type.stall_speed(airframe.mass, takeoff_flaps) + 15.0 * KNOT


## Breaks off a landing. Returns a refusal the player can read, or "".
func go_around() -> String:
	if phase == Phase.APPROACH or phase == Phase.FLARE:
		_enter(Phase.GO_AROUND)
		return ""
	return "This aircraft is not on approach."


## One look at the instruments and one movement of the controls. Runs once per tick.
func fly(air: Air, dt: float) -> void:
	time_in_phase += dt
	hands.feel(air, dt)
	# Close to the ground the crew feels every change of speed. Higher up they let gusts pass.
	_speed += (airframe.airspeed - _speed) * minf(1.0, (2.5 if airframe.above_ground < LOW else 0.8) * dt)
	_drag += (airframe.drag - _drag) * minf(1.0, 0.5 * dt)
	_shake(dt)
	match phase:
		Phase.APPROACH:
			_fly_approach(air, dt)
		Phase.FLARE:
			_fly_flare(air, dt)
		Phase.ROLLOUT, Phase.STOPPED:
			_roll_out(dt)
		Phase.LINED_UP, Phase.TAKEOFF_ROLL:
			_take_off(dt)
		Phase.CLIMB, Phase.GO_AROUND:
			_climb(air, dt)


## Metres of the main wheels past the threshold.
func wheels_along() -> float:
	return runway.along(airframe.east, airframe.north) + airframe.legs[0].x


## Eyes judge height by the runway, not by the slopes and ditches short of it.
func _above_runway() -> float:
	var wheels: float = airframe.main_wheel_height()
	if wheels_along() < 0.0:
		wheels += airframe.height - airframe.above_ground - runway.threshold_height
	return wheels


## Metres per second at which the runway comes up to meet the aircraft because it slopes.
func _runway_rise() -> float:
	return runway.slope_at(wheels_along()) * ground_speed()


func _across() -> float:
	return runway.across(airframe.east, airframe.north)


func _across_speed() -> float:
	return airframe.velocity_east * cos(runway.heading) - airframe.velocity_north * sin(runway.heading)


## Along the runway, m/s.
func ground_speed() -> float:
	return airframe.velocity_north * cos(runway.heading) + airframe.velocity_east * sin(runway.heading)


func _enter(p_phase: int) -> void:
	phase = p_phase
	time_in_phase = 0.0


## Hands are never perfectly still: a slow, small error in pitch.
func _shake(dt: float) -> void:
	_time_to_wobble -= dt
	if _time_to_wobble <= 0.0:
		_time_to_wobble += 0.25
		_wobble = _wobble * 0.88 + chance.randfn(0.0, deg_to_rad(0.10))


## Gear and flaps by distance to the runway, as crews do it on a normal arrival.
func _configure(before_threshold: float) -> void:
	airframe.want_gear = 1.0 if before_threshold < 11500.0 else 0.0
	if before_threshold > 13500.0:
		airframe.want_flaps = 5.0
	elif before_threshold > 9000.0:
		airframe.want_flaps = 15.0
	else:
		airframe.want_flaps = landing_flaps


## Reference speed plus the usual additions for wind, as true airspeed.
func _approach_speed(air: Air, before_threshold: float) -> float:
	var weather: Weather = air.weather
	var for_wind: float = 0.5 * maxf(weather.headwind(runway.heading), 0.0) + maxf(weather.wind_gust - weather.wind_speed, 0.0)
	var reference: float = airframe.type.reference_speed(airframe.mass, landing_flaps)
	_slowest = (reference - 5.0 * KNOT) * sqrt(AircraftType.SEA_LEVEL_DENSITY / air.density)
	var indicated: float = reference + clampf(for_wind, 5.0 * KNOT, 15.0 * KNOT)
	if before_threshold > 7500.0:
		# Still slowing down: faster with fewer flaps, down to the final speed four miles out.
		indicated += clampf((before_threshold - 7500.0) / 250.0, 0.0, 30.0) * KNOT
	return (indicated + speed_error) * sqrt(AircraftType.SEA_LEVEL_DENSITY / air.density)


func _fly_approach(air: Air, dt: float) -> void:
	var along: float = wheels_along()
	var wheels: float = _above_runway()
	_configure(-along)
	target_speed = _approach_speed(air, -along)
	var above_threshold: float = airframe.height - airframe.above_ground + airframe.main_wheel_height() - runway.threshold_height
	var glide_path: float = CROSSING_HEIGHT + height_error - along * tan(GLIDE)
	var climb: float = -ground_speed() * tan(GLIDE)
	if wheels > LOW:
		climb += clampf(0.22 * (glide_path - above_threshold), -2.5, 2.5)
		_hold_climb(air, climb, 0.0, 0.7, dt)
	else:
		climb += clampf(0.12 * (glide_path - above_threshold), -0.7, 1.5)
		_hold_climb(air, climb, 0.0, 0.9, dt)
	_hold_speed(air, climb, dt)
	if wheels > 100.0:
		_hold_centreline(0.12, 0.5, deg_to_rad(25.0), dt)
	else:
		_hold_centreline(0.18, 0.75, deg_to_rad(10.0), dt)
	hands.damp_yaw()
	if wheels > 40.0:
		hands.trim(dt)
	if wheels < flare_height and along > -500.0:
		var sink: float = maxf(airframe.velocity_down + _runway_rise(), sink_aim + 0.8)
		_flare_time = clampf(wheels / (sink - sink_aim), 1.5, 5.0)
		_flare_fan = airframe.want_fan
		hands.pitch_speed = 2.6
		_enter(Phase.FLARE)
	elif wheels < STEADY_BELOW:
		_watch(wheels, above_threshold - glide_path, dt)


## Is this still a steady approach? If not, a good crew does not try to save it.
func _watch(wheels: float, too_high: float, dt: float) -> void:
	var problem: String = ""
	# this warning listens to the radio altimeter, which sees the ground below
	if airframe.velocity_down > (airframe.main_wheel_height() + WARNING_OFFSET) / WARNING_SLOPE:
		problem = "sinking too fast"
	elif airframe.airspeed < _slowest:
		problem = "too slow"
	elif wheels < LOW and airframe.airspeed > target_speed + 20.0 * KNOT:
		problem = "too fast"
	elif wheels < LOW and too_high > 9.0:
		problem = "too high"
	elif wheels < LOW and absf(_across() - across_aim) > 12.0:
		problem = "off the centreline"
	_unstable = _unstable + dt if problem != "" else maxf(_unstable - dt, 0.0)
	if _unstable > PATIENCE:
		went_around = problem
		go_around()


## The sink rate fades with the height that is left, so the aircraft meets the runway gently.
func _fly_flare(air: Air, dt: float) -> void:
	var wheels: float = maxf(_above_runway(), 0.0)
	var rise: float = _runway_rise()
	# A crew that floats too long lets the aircraft settle.
	var aim: float = sink_aim + 0.25 * maxf(time_in_phase - 6.5, 0.0)
	var climb: float = rise - (wheels / _flare_time + aim)
	var pull: float = clampf(airframe.velocity_down + rise, 0.0, 5.0) / _flare_time
	_hold_climb(air, climb, pull * smoothstep(0.0, 1.0, time_in_phase), 0.5, dt)
	var power: float = clampf((wheels - idle_height) / maxf(flare_height - idle_height, 1.0), 0.0, 1.0)
	airframe.want_fan = minf(airframe.want_fan, lerpf(airframe.type.fan_idle_air, _flare_fan, power))
	_hold_centreline(0.2, 0.8, deg_to_rad(8.0), dt)
	if wheels < straighten_height:
		var from_side: float = air.steady_wind(airframe.above_ground) * sin(air.weather.wind_from - runway.heading)
		var into_wind: float = asin(clampf(from_side / _speed, -0.4, 0.4))
		var goal: float = angle_difference(_heading_wanted, runway.heading + into_wind * crab_kept)
		var turn: float = clampf(goal * 1.5, -STRAIGHTEN_RATE, STRAIGHTEN_RATE)
		_heading_wanted += turn * dt
		hands.hold_heading(_heading_wanted, turn)
	else:
		hands.damp_yaw()
		_heading_wanted = airframe.heading()
	if airframe.on_ground:
		_pitch_wanted = airframe.pitch()
		_nose_down = 0.0
		_airborne = 0.0
		_across_trim = 0.0
		_plan_braking()
		_enter(Phase.ROLLOUT)


## Picks the first exit the aircraft can reach with comfortable braking, and the brake setting for it.
func _plan_braking() -> void:
	var here: float = wheels_along()
	var speed: float = ground_speed()
	exit_place = runway.length - 120.0
	exit_index = -1
	for place: float in runway.exits if exits.is_empty() else exits:
		exit_index += 1
		if not exits.is_empty():
			# one of these it must take, if need be the last
			exit_place = place
			exit_speed = exit_speeds[exit_index]
		if _braking_to(place, here, speed) <= comfortable_braking:
			exit_place = place
			break
	var needed: float = _braking_to(exit_place, here, speed)
	_autobrake = AUTOBRAKES[-1]
	for setting: float in AUTOBRAKES:
		if setting >= needed:
			_autobrake = setting
			break


func _braking_to(place: float, here: float, speed: float) -> float:
	# About two seconds pass before the brakes bite.
	var room: float = place - here - 2.0 * speed
	return INF if room < 50.0 else (speed * speed - exit_speed * exit_speed) / (2.0 * room)


func _roll_out(dt: float) -> void:
	var type: AircraftType = airframe.type
	var speed: float = ground_speed()
	var along: float = wheels_along()
	var nose_leg: LandingLeg = airframe.legs[2]
	_airborne = 0.0 if airframe.on_ground else _airborne + dt
	airframe.want_spoiler = 1.0 if time_in_phase > 0.25 and speed > 10.0 else 0.0

	# Fly the nose down, do not drop it.
	if nose_leg.load > 0.0:
		_nose_down += dt
	if _nose_down < 0.3:
		if time_in_phase > 0.8 * pace and _airborne < 0.2:
			_pitch_wanted -= deg_to_rad(1.4) / pace * dt
		hands.hold_pitch(_pitch_wanted, dt)
	else:
		airframe.want_elevator = move_toward(airframe.want_elevator, deg_to_rad(-1.0), 0.15 * dt)

	# Reverse thrust: doors first, then engine speed, back to idle at 60 kt.
	if time_in_phase > 1.2 * pace and speed > STOW_BELOW and _airborne < 0.2:
		airframe.want_reverser = 1.0
	elif speed < STOW_BELOW:
		airframe.want_reverser = 0.0
	if speed < REVERSE_UNTIL and _braking_now(along, speed) < LATE_BRAKING.x:
		airframe.want_reverser = 0.0
	var reversing: bool = full_reverse > 0.5 and airframe.reverser > 0.95 and speed > REVERSE_UNTIL
	airframe.want_fan = type.reverse_fan if reversing else (type.fan_idle_air if time_in_phase < 4.0 else type.fan_idle_ground)

	# The crew starts the APU on the way to the gate, where it takes over from the engines.
	if speed < APU_BELOW:
		airframe.want_apu = 1.0

	# Brakes make up what drag and reverse thrust do not give.
	var slowing: float = 0.0
	if time_in_phase > 1.0 * pace:
		slowing = _autobrake
		if speed < PEDALS_BELOW:
			slowing = clampf(_braking_now(along, speed), 0.0, 3.0)
			slowing *= smoothstep(LATE_BRAKING.x, LATE_BRAKING.y, slowing)
	if phase == Phase.STOPPED:
		slowing = 1.5
	var held_back: float = airframe.drag + 0.015 * airframe.mass * GRAVITY
	var free: float = held_back - _thrust_now(speed)
	airframe.want_brake = clampf(airframe.mass * slowing - free, 0.0, type.brake_force_max) if slowing > 0.0 else 0.0
	if phase == Phase.ROLLOUT and speed < ROLL_LEAST and slowing <= 0.0 and airframe.reverser < 0.05:
		var share: float = held_back / (2.0 * type.thrust_max * 0.85)
		airframe.want_fan = clampf(pow(share, 1.0 / type.thrust_exponent), type.fan_idle_ground, ROLL_FAN)
	if speed < 0.5 and phase == Phase.ROLLOUT:
		_enter(Phase.STOPPED)

	hands.hold_bank(0.0, dt)
	_steer(speed, dt)


## Steady braking from here that arrives at the exit with the right speed.
func _braking_now(along: float, speed: float) -> float:
	var room: float = exit_place - along
	if room < 5.0:
		return 1.5
	return (speed * speed - exit_speed * exit_speed) / (2.0 * room)


## Forward thrust as the crew expects it from the engine numbers, negative in reverse. Newtons.
func _thrust_now(speed: float) -> float:
	var type: AircraftType = airframe.type
	var full: float = 2.0 * type.thrust_max * pow(airframe.fan_left, type.thrust_exponent)
	return full * ((1.0 - airframe.reverser) * 0.85 - airframe.reverser * (type.reverse_base + type.reverse_per_speed * speed))


## Rudder and nose wheel keep the aircraft on the centreline.
func _steer(speed: float, dt: float) -> void:
	var type: AircraftType = airframe.type
	var across: float = _across()
	# Drift toward the centreline, and lean on the heading until the aircraft really drifts that way.
	var back: float = clampf(-0.35 * across, -3.0, 3.0)
	var missing: float = back - _across_speed()
	_across_trim = clampf(_across_trim + 0.5 * missing * dt, -3.0, 3.0)
	var wanted: float = runway.heading + clampf((back + 0.8 * missing + _across_trim) / maxf(speed, 5.0), -0.35, 0.35)
	hands.hold_heading(wanted)
	var error: float = angle_difference(airframe.heading(), wanted)
	var most: float = type.steer_pedal if speed > 15.0 else type.steer_tiller * 0.5
	airframe.want_steering = clampf(type.wheelbase * (1.4 * error - 0.4 * airframe.yaw_rate) / maxf(speed, 4.0), -most, most)


func _take_off(dt: float) -> void:
	var type: AircraftType = airframe.type
	var speed: float = ground_speed()
	if phase == Phase.LINED_UP:
		# Both engines settle at a low setting first, so they speed up evenly.
		airframe.want_fan = 0.4
		if time_in_phase > 1.0:
			airframe.want_brake = 0.0
		if time_in_phase > 4.0 * pace:
			_enter(Phase.TAKEOFF_ROLL)
			_pitch_wanted = 0.0
		_steer(speed, dt)
		return
	airframe.want_fan = takeoff_fan
	airframe.want_brake = 0.0
	hands.hold_bank(0.0, dt)
	_steer(speed, dt)
	var indicated: float = _speed * 0.99
	if indicated < rotation_speed():
		airframe.want_elevator = move_toward(airframe.want_elevator, 0.0, 0.2 * dt)
		_pitch_wanted = airframe.pitch()
		hands.settle()
	else:
		_pitch_wanted = minf(_pitch_wanted + rotation_rate * dt, CLIMB_PITCH)
		hands.hold_pitch(_pitch_wanted, dt)
	if not airframe.on_ground and airframe.velocity_down < -1.0:
		_enter(Phase.CLIMB)


func _climb(air: Air, dt: float) -> void:
	var type: AircraftType = airframe.type
	var wheels: float = airframe.main_wheel_height()
	if phase == Phase.GO_AROUND:
		airframe.want_fan = type.fan_takeoff
		airframe.want_flaps = 15.0
	else:
		airframe.want_fan = takeoff_fan
	if airframe.velocity_down < -1.5 and wheels > 10.0 and time_in_phase > 2.0:
		airframe.want_gear = 0.0
	# Pitch holds the speed: nose up when fast, down when slow.
	var speed: float = climb_speed() if phase == Phase.CLIMB else type.reference_speed(airframe.mass, 15.0) + 5.0 * KNOT
	var steer: float = CLIMB_PITCH + 0.012 * (_speed - speed * sqrt(AircraftType.SEA_LEVEL_DENSITY / air.density))
	_pitch_wanted = move_toward(_pitch_wanted if time_in_phase > dt * 1.5 else airframe.pitch(), clampf(steer, 0.05, 0.33), 0.05 * dt)
	hands.hold_pitch(_pitch_wanted, dt)
	_hold_centreline(0.05, 0.3, deg_to_rad(15.0), dt)
	hands.damp_yaw()
	if wheels > 60.0:
		hands.trim(dt)


## Pitch for a wanted rate of climb. The change is how fast that rate itself is meant to change.
func _hold_climb(air: Air, climb: float, change: float, quickness: float, dt: float) -> void:
	var speed: float = maxf(_speed, 40.0)
	var now: float = -airframe.velocity_down
	var pull: float = quickness * (climb - now)
	_path_trim = clampf(_path_trim + 0.12 * (climb - now) * dt, -1.5, 1.5)
	var lift: float = airframe.mass * (GRAVITY + change + pull + _path_trim) / maxf(cos(airframe.roll()), 0.8)
	var angle: float = airframe.angle_for_lift(lift, air.density, speed, hands.elevator)
	_pitch_wanted = clampf(angle + asin(clampf(now / speed, -0.3, 0.3)), deg_to_rad(-4.0), deg_to_rad(9.5))
	hands.hold_pitch(_pitch_wanted + _wobble, dt)


## Fan speed for a wanted airspeed.
func _hold_speed(air: Air, climb: float, dt: float) -> void:
	var type: AircraftType = airframe.type
	var error: float = target_speed - _speed
	_speed_trim = clampf(_speed_trim + 0.02 * error * dt, -0.3, 0.3)
	var thrust: float = _drag + airframe.mass * (GRAVITY * climb / maxf(_speed, 40.0) + clampf(0.16 * error, -0.6, 0.6) + _speed_trim)
	var fan: float = clampf(airframe.fan_for_thrust(maxf(thrust, 0.0), air, _speed), type.fan_idle_air, type.fan_takeoff)
	airframe.want_fan = move_toward(airframe.want_fan, fan, 0.15 * dt)


## Bank toward the centreline. In a sideslip some bank into the wind is needed just to go straight.
func _hold_centreline(place_gain: float, speed_gain: float, most: float, dt: float) -> void:
	var off: float = _across() - across_aim
	var wanted: float = clampf(-place_gain * off, -5.0, 5.0)
	var sideways: float = speed_gain * (wanted - _across_speed())
	_across_trim = clampf(_across_trim + 0.05 * (wanted - _across_speed()) * dt, -0.6, 0.6)
	var type: AircraftType = airframe.type
	var against_slip: float = -hands.push * (type.side_per_slip * hands.slip + type.side_per_rudder * airframe.rudder) / airframe.mass
	hands.hold_bank(clampf(atan((sideways + _across_trim + against_slip) / GRAVITY), -most, most), dt)
