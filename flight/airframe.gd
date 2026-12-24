class_name Airframe
extends RefCounted
## One aircraft as a rigid body: the forces of air, engines and ground, and the motion they cause.
##
## Axes follow the textbooks. World: north, east, down. Body: x forward, y right, z down, with the
## origin at the centre of gravity. Controls are positive when they turn the aircraft the positive
## way: elevator nose up, aileron right wing down, rudder nose right.
##
## step() runs 125 times a second for every aircraft that is near the airport, so it is written out
## in plain numbers instead of small functions.

const STATE: PackedStringArray = [
	"mass", "north", "east", "height", "velocity_north", "velocity_east", "velocity_down",
	"qw", "qx", "qy", "qz", "roll_rate", "pitch_rate", "yaw_rate",
	"elevator", "aileron", "rudder", "stabilizer", "spoiler", "flaps", "gear", "reverser", "fan_left", "fan_right",
	"brake", "steering", "on_ground", "want_elevator", "want_aileron", "want_rudder", "want_stabilizer", "want_spoiler", "want_flaps",
	"want_gear", "want_reverser", "want_fan", "want_brake", "want_steering", "apu", "want_apu",
	"airspeed", "angle_of_attack", "slip_angle", "load_factor", "drag", "thrust", "ground_nose_up", "above_ground",
]
const GRAVITY: float = 9.80665
## Above this height no leg can touch, so the ground is left out of the sums. Metres for the centre of gravity.
const LEGS_NEAR: float = 9.0
## How fast the controls move: share of the remaining way per second, and the most per second.
const SURFACE_LAG: float = 12.0
const SURFACE_RATE: float = 0.9
const AILERON_RATE: float = 2.5
const STABILIZER_RATE: float = 0.007
const SPOILER_UP: float = 1.3
const SPOILER_DOWN: float = 0.7
const FLAP_RATE: float = 1.4
const GEAR_TIME: float = 9.0
const BRAKE_LAG: float = 4.0
## Seconds from the start of the small engine in the tail until it gives power.
const APU_TIME: float = 50.0
const STEER_RATE: float = 0.35
## Parts that can touch the ground besides wheels push back like stiff springs: per kilogram of the aircraft,
## for each metre pressed in and each metre a second. They slide on metal.
const SCRAPE_STIFFNESS: float = 100.0
const SCRAPE_DAMPING: float = 7.0
const SCRAPE_GRIP: float = 0.4
## Below this pitch and bank, as sines, only wheels reach the ground.
const SCRAPE_FROM: float = 0.12

var type: AircraftType
var surface: Surface
var legs: Array[LandingLeg] = []
## True while the ground under each tyre is known. step() must not ask above_ground instead, because that
## changes between two readings, and a leg would then press against a height read long ago.
var near_ground: bool = false
## Tail, engine pods, wing tips and belly, from the centre of gravity: x forward, y right, z down in turn.
var scrapes: PackedFloat64Array = []

var mass: float
var inertia_roll: float
var inertia_pitch: float
var inertia_yaw: float

## Centre of gravity. The height is above the field elevation.
var north: float = 0.0
var east: float = 0.0
var height: float = 0.0
var velocity_north: float = 0.0
var velocity_east: float = 0.0
var velocity_down: float = 0.0
## Turns body axes into world axes.
var qw: float = 1.0
var qx: float = 0.0
var qy: float = 0.0
var qz: float = 0.0
var roll_rate: float = 0.0
var pitch_rate: float = 0.0
var yaw_rate: float = 0.0

## Where the controls are now.
var elevator: float = 0.0
var aileron: float = 0.0
var rudder: float = 0.0
var stabilizer: float = 0.0
var spoiler: float = 0.0
var flaps: float = 0.0
var gear: float = 1.0
var reverser: float = 0.0
var fan_left: float = 0.3
var fan_right: float = 0.3
## Newtons the brake discs hold back with, both sides together.
var brake: float = 0.0
var steering: float = 0.0
## The small engine in the tail that gives power on the ground: 0 off, 1 running.
var apu: float = 0.0

## Where the pilot wants them.
var want_apu: float = 0.0
var want_elevator: float = 0.0
var want_aileron: float = 0.0
var want_rudder: float = 0.0
var want_stabilizer: float = 0.0
var want_spoiler: float = 0.0
var want_flaps: float = 0.0
var want_gear: float = 1.0
var want_reverser: float = 0.0
var want_fan: float = 0.3
var want_brake: float = 0.0
var want_steering: float = 0.0

## What instruments show, from the last step.
var airspeed: float = 0.0
var angle_of_attack: float = 0.0
var slip_angle: float = 0.0
var load_factor: float = 1.0
var drag: float = 0.0
## Both engines together, newtons, negative in reverse.
var thrust: float = 0.0
## What bends the wings and the engine mounts, from the last step: newtons, newton metres of air that roll the aircraft,
## radians per second squared.
var lift: float = 0.0
var thrust_left: float = 0.0
var thrust_right: float = 0.0
var rolling_air: float = 0.0
var roll_gain: float = 0.0
## How hard the wheels turn the nose up, newton metres. Negative while the main wheels carry the weight.
var ground_nose_up: float = 0.0
## Centre of gravity above the ground below it.
var above_ground: float = 1000.0
var on_ground: bool = false

## The attitude as a turning matrix, body to world.
var r11: float = 1.0
var r12: float = 0.0
var r13: float = 0.0
var r21: float = 0.0
var r22: float = 1.0
var r23: float = 0.0
var r31: float = 0.0
var r32: float = 0.0
var r33: float = 1.0

## Looked up once per tick, because flaps and fans move slowly.
var _lift_zero: float = 0.0
var _lift_max: float = 1.0
var _drag_zero: float = 0.0
var _static_left: float = 0.0
var _static_right: float = 0.0


func _init(p_type: AircraftType, p_mass: float, p_surface: Surface) -> void:
	type = p_type
	surface = p_surface
	_add_legs()
	_add_scrapes()
	set_mass(p_mass)


func set_mass(p_mass: float) -> void:
	mass = p_mass
	inertia_roll = mass * pow(type.gyration_roll * type.span / 2.0, 2.0)
	inertia_pitch = mass * pow(type.gyration_pitch * type.length / 2.0, 2.0)
	inertia_yaw = mass * pow(type.gyration_yaw * (type.span + type.length) / 4.0, 2.0)


func roll() -> float:
	return atan2(r32, r33)


func pitch() -> float:
	return -asin(clampf(r31, -1.0, 1.0))


## Radians clockwise from true north.
func heading() -> float:
	return atan2(r21, r11)


func set_attitude(p_roll: float, p_pitch: float, p_heading: float) -> void:
	var cr: float = cos(p_roll / 2.0)
	var sr: float = sin(p_roll / 2.0)
	var cp: float = cos(p_pitch / 2.0)
	var sp: float = sin(p_pitch / 2.0)
	var ch: float = cos(p_heading / 2.0)
	var sh: float = sin(p_heading / 2.0)
	qw = cr * cp * ch + sr * sp * sh
	qx = sr * cp * ch - cr * sp * sh
	qy = cr * sp * ch + sr * cp * sh
	qz = cr * cp * sh - sr * sp * ch
	update_matrix()


func update_matrix() -> void:
	r11 = 1.0 - 2.0 * (qy * qy + qz * qz)
	r12 = 2.0 * (qx * qy - qw * qz)
	r13 = 2.0 * (qx * qz + qw * qy)
	r21 = 2.0 * (qx * qy + qw * qz)
	r22 = 1.0 - 2.0 * (qx * qx + qz * qz)
	r23 = 2.0 * (qy * qz - qw * qx)
	r31 = 2.0 * (qx * qz - qw * qy)
	r32 = 2.0 * (qy * qz + qw * qx)
	r33 = 1.0 - 2.0 * (qx * qx + qy * qy)


## Height of the main tyres above the ground, taking the middle between left and right. Below zero when pressed in.
func main_wheel_height() -> float:
	return above_ground - (r31 * legs[0].x + r33 * legs[0].z)


## Share of ground effect: 1 far from the ground, falling as the wing comes down. This is the usual
## formula for how the ground cuts the drag that comes with lift.
func away_from_ground() -> float:
	var ratio: float = 16.0 * maxf(above_ground - type.cg_height + type.wing_height, 0.5) / type.span
	return ratio * ratio / (1.0 + ratio * ratio)


## The angle of attack that gives this much lift with the flaps and spoilers as they are. Lift in newtons.
func angle_for_lift(lift: float, density: float, speed: float, at_elevator: float) -> float:
	var pressure: float = 0.5 * density * speed * speed * type.wing_area
	var wanted: float = lift / pressure / (1.0 - type.lift_loss_spoiler * spoiler)
	wanted /= 1.0 + type.ground_lift * (1.0 - away_from_ground())
	return (wanted - _lift_zero + type.lift_per_elevator * at_elevator) / type.lift_slope


## The elevator that keeps the nose where it is at this angle of attack, with everything else as it is.
func elevator_to_hold(angle: float, density: float, speed: float) -> float:
	var pressure: float = 0.5 * density * speed * speed * type.wing_area
	var lift_share: float = (_lift_zero + type.lift_slope * angle) * (1.0 - type.lift_loss_spoiler * spoiler)
	var nose_up: float = type.pitch_per_angle * angle + type.pitch_per_stabilizer * stabilizer + type.pitch_spoiler * spoiler
	nose_up += type.pitch_ground * lift_share * (1.0 - away_from_ground()) + thrust * type.engine_drop / (pressure * type.chord)
	return -nose_up / type.pitch_per_elevator


## Drag in newtons for flying at this speed with this much lift.
func drag_at(lift: float, density: float, speed: float) -> float:
	var pressure: float = 0.5 * density * speed * speed * type.wing_area
	var share: float = lift / pressure
	var zero: float = _drag_zero + type.drag_gear * gear + type.drag_spoiler * spoiler
	return pressure * (zero + type.drag_per_lift2 * away_from_ground() * share * share)


## Fan speed that gives this much forward thrust, both engines together. Newtons.
func fan_for_thrust(thrust: float, air: Air, speed: float) -> float:
	var mach: float = speed / air.speed_of_sound
	var full: float = 2.0 * type.thrust_max * air.pressure_ratio
	full *= 1.0 - type.thrust_loss_mach * mach + type.thrust_loss_mach2 * mach * mach
	return pow(clampf(thrust / full, 0.0, 1.0), 1.0 / type.thrust_exponent)


## Moves every control toward what the pilot wants. Runs once per tick.
func move_controls(air: Air, dt: float) -> void:
	elevator = _surface(elevator, clampf(want_elevator, -type.elevator_limit, type.elevator_limit), SURFACE_RATE, dt)
	rudder = _surface(rudder, clampf(want_rudder, -type.rudder_limit, type.rudder_limit), SURFACE_RATE, dt)
	aileron = _surface(aileron, clampf(want_aileron, -1.0, 1.0), AILERON_RATE, dt)
	stabilizer = move_toward(stabilizer, clampf(want_stabilizer, -type.stabilizer_limit, type.stabilizer_limit), STABILIZER_RATE * dt)
	spoiler = move_toward(spoiler, want_spoiler, (SPOILER_UP if want_spoiler > spoiler else SPOILER_DOWN) * dt)
	flaps = move_toward(flaps, want_flaps, FLAP_RATE * dt)
	gear = move_toward(gear, want_gear, dt / GEAR_TIME)
	reverser = move_toward(reverser, want_reverser, dt / type.reverse_time)
	brake += (want_brake - brake) * minf(1.0, BRAKE_LAG * dt)
	steering = move_toward(steering, want_steering, STEER_RATE * dt)
	apu = move_toward(apu, want_apu, dt / APU_TIME)
	fan_left = _spool(fan_left, want_fan, dt)
	fan_right = _spool(fan_right, want_fan, dt)
	refresh(air)


## Looks up everything that depends on flaps, fans and air density.
func refresh(air: Air) -> void:
	_lift_zero = type.lift_zero(flaps)
	_lift_max = type.lift_max(flaps)
	_drag_zero = type.flap_drag(flaps)
	var full: float = type.thrust_max * air.pressure_ratio
	_static_left = full * pow(fan_left, type.thrust_exponent)
	_static_right = full * pow(fan_right, type.thrust_exponent)
	legs[2].steering = steering


func step(air: Air, dt: float) -> void:
	# The air as the aircraft meets it, in body axes.
	var an: float = velocity_north - air.wind_north
	var ae: float = velocity_east - air.wind_east
	var ad: float = velocity_down - air.wind_down
	var u: float = r11 * an + r21 * ae + r31 * ad
	var v: float = r12 * an + r22 * ae + r32 * ad
	var w: float = r13 * an + r23 * ae + r33 * ad
	var speed: float = sqrt(u * u + v * v + w * w)
	airspeed = speed
	var ahead: float = maxf(sqrt(u * u + w * w), 0.1)
	# Below walking speed the angle means nothing, and the forces are too small to matter.
	var alpha: float = atan2(w, maxf(u, 3.0))
	angle_of_attack = alpha
	var slip: float = v / maxf(speed, 3.0)
	slip_angle = slip
	var area: float = type.wing_area
	var push: float = 0.5 * air.density * speed * speed * area
	# Turns a turning rate into a force per metre of arm: the same as push * arm / (2 * speed).
	var rate: float = 0.25 * air.density * speed * area

	var far: float = away_from_ground()
	var near: float = 1.0 - far
	var lift_share: float = (_lift_zero + type.lift_slope * alpha - type.lift_per_elevator * elevator) * (1.0 + type.ground_lift * near)
	if lift_share > _lift_max:
		# Past the stall the wing loses lift instead of gaining it.
		lift_share = maxf(_lift_max - 0.5 * (lift_share - _lift_max), 0.6 * _lift_max)
	lift_share *= 1.0 - type.lift_loss_spoiler * spoiler
	var drag_share: float = _drag_zero + type.drag_gear * gear + type.drag_spoiler * spoiler
	drag_share += type.drag_per_lift2 * far * lift_share * lift_share
	lift = push * lift_share
	drag = push * drag_share

	var span: float = type.span
	var chord: float = type.chord
	var p: float = roll_rate
	var q: float = pitch_rate
	var r: float = yaw_rate
	var fx: float = (lift * w - drag * u) / ahead
	var fy: float = push * (type.side_per_slip * slip + type.side_per_rudder * rudder) - drag * slip
	var fz: float = -(lift * u + drag * w) / ahead
	var mx: float = push * span * ((type.roll_per_slip + type.roll_per_slip_lift * lift_share) * slip
			+ type.roll_per_aileron * aileron + type.roll_per_rudder * rudder)
	mx += rate * span * span * (type.roll_per_rate * (p - air.wind_roll) + type.roll_per_yaw_lift * lift_share * r)
	rolling_air = mx
	var my: float = push * chord * (type.pitch_per_angle * alpha + type.pitch_per_elevator * elevator
			+ type.pitch_per_stabilizer * stabilizer + type.pitch_ground * lift_share * near + type.pitch_spoiler * spoiler)
	my += rate * chord * chord * type.pitch_per_rate * q
	var mz: float = push * span * (type.yaw_per_slip * slip + type.yaw_per_rudder * rudder + type.yaw_per_aileron * aileron)
	mz += rate * span * span * (type.yaw_per_rate * r + type.yaw_per_roll_lift * lift_share * p)

	# Engines. They sit below the centre of gravity, so thrust pushes the nose up.
	var mach: float = u / air.speed_of_sound
	var forward: float = (1.0 - reverser) * (1.0 - type.thrust_loss_mach * mach + type.thrust_loss_mach2 * mach * mach)
	forward -= reverser * (type.reverse_base + type.reverse_per_speed * u)
	var left: float = _static_left * forward
	var right: float = _static_right * forward
	thrust_left = left
	thrust_right = right
	thrust = left + right
	fx += thrust
	my += thrust * type.engine_drop
	mz += (left - right) * type.engine_side

	on_ground = false
	ground_nose_up = 0.0
	if near_ground and gear > 0.95 and r33 > 0.3:
		# Directions along the heading and to the right of it, level with the ground, in body axes.
		var level: float = sqrt(r11 * r11 + r21 * r21)
		var along_y: float = -r31 * r32 / level
		var along_z: float = -r31 * r33 / level
		var across_y: float = r33 / level
		var across_z: float = -r32 / level
		var gx: float = r11 * velocity_north + r21 * velocity_east + r31 * velocity_down
		var gy: float = r12 * velocity_north + r22 * velocity_east + r32 * velocity_down
		var gz: float = r13 * velocity_north + r23 * velocity_east + r33 * velocity_down
		for leg: LandingLeg in legs:
			var deflection: float = (leg.ground - height + r31 * leg.x + r32 * leg.y + r33 * leg.z) / r33
			var up: float = leg.press(deflection, dt)
			if up <= 0.0:
				leg.coast(dt)
				continue
			on_ground = true
			var z: float = leg.z - deflection
			var px: float = gx + q * z - r * leg.y
			var py: float = gy + r * leg.x - p * z
			var pz: float = gz + p * leg.y - q * leg.x
			var discs: float = 0.5 * brake if leg.y != 0.0 else 0.0
			leg.rub(px * level + py * along_y + pz * along_z, py * across_y + pz * across_z, discs, surface, dt)
			var lx: float = leg.force_along * level - up * r31
			var ly: float = leg.force_along * along_y + leg.force_across * across_y - up * r32
			var lz: float = leg.force_along * along_z + leg.force_across * across_z - up * r33
			fx += lx
			fy += ly
			fz += lz
			mx += leg.y * lz - z * ly
			ground_nose_up += z * lx - leg.x * lz
			mz += leg.x * ly - leg.y * lx

	my += ground_nose_up
	if near_ground and (absf(r31) > SCRAPE_FROM or absf(r32) > SCRAPE_FROM or r33 < 0.9):
		var ground_speed: float = maxf(sqrt(velocity_north * velocity_north + velocity_east * velocity_east), 1.0)
		for i: int in range(0, scrapes.size(), 3):
			var sx: float = scrapes[i]
			var sy: float = scrapes[i + 1]
			var sz: float = scrapes[i + 2]
			var depth: float = r31 * sx + r32 * sy + r33 * sz - above_ground
			if depth <= 0.0:
				continue
			var pressing: float = velocity_down + r31 * (q * sz - r * sy) + r32 * (r * sx - p * sz) + r33 * (p * sy - q * sx)
			var lifting: float = maxf(mass * (SCRAPE_STIFFNESS * depth + SCRAPE_DAMPING * pressing), 0.0)
			var to_north: float = -SCRAPE_GRIP * lifting * velocity_north / ground_speed
			var to_east: float = -SCRAPE_GRIP * lifting * velocity_east / ground_speed
			var tx: float = r11 * to_north + r21 * to_east - r31 * lifting
			var ty: float = r12 * to_north + r22 * to_east - r32 * lifting
			var tz: float = r13 * to_north + r23 * to_east - r33 * lifting
			fx += tx
			fy += ty
			fz += tz
			mx += sy * tz - sz * ty
			my += sz * tx - sx * tz
			mz += sx * ty - sy * tx
	load_factor = -fz / (mass * GRAVITY)
	var per_mass: float = dt / mass
	velocity_north += (r11 * fx + r12 * fy + r13 * fz) * per_mass
	velocity_east += (r21 * fx + r22 * fy + r23 * fz) * per_mass
	velocity_down += (r31 * fx + r32 * fy + r33 * fz) * per_mass + GRAVITY * dt
	north += velocity_north * dt
	east += velocity_east * dt
	height -= velocity_down * dt
	above_ground -= velocity_down * dt
	roll_gain = (mx - (inertia_yaw - inertia_pitch) * q * r) / inertia_roll
	p += roll_gain * dt
	q += (my - (inertia_roll - inertia_yaw) * p * r) / inertia_pitch * dt
	r += (mz - (inertia_pitch - inertia_roll) * p * q) / inertia_yaw * dt
	roll_rate = p
	pitch_rate = q
	yaw_rate = r
	var half: float = 0.5 * dt
	var w0: float = qw
	var x0: float = qx
	var y0: float = qy
	var z0: float = qz
	w0 -= half * (qx * p + qy * q + qz * r)
	x0 += half * (qw * p + qy * r - qz * q)
	y0 += half * (qw * q - qx * r + qz * p)
	z0 += half * (qw * r + qx * q - qy * p)
	# Keeps the quaternion one long. This is the first term of 1 / sqrt, which is exact enough here.
	var fit: float = 1.5 - 0.5 * (w0 * w0 + x0 * x0 + y0 * y0 + z0 * z0)
	qw = w0 * fit
	qx = x0 * fit
	qy = y0 * fit
	qz = z0 * fit
	update_matrix()


## Reads the ground under the aircraft and under each tyre. Runs once per tick.
func feel_ground(ground: GroundMap) -> void:
	above_ground = height - ground.height_at(east, north)
	near_ground = above_ground < LEGS_NEAR
	if not near_ground:
		return
	for leg: LandingLeg in legs:
		leg.ground = ground.height_at(east + r21 * leg.x + r22 * leg.y + r23 * leg.z, north + r11 * leg.x + r12 * leg.y + r13 * leg.z)


func _surface(now: float, wanted: float, rate: float, dt: float) -> float:
	return now + clampf((wanted - now) * minf(1.0, SURFACE_LAG * dt), -rate * dt, rate * dt)


## Fans answer slowly from idle and quickly at high speed, as real ones do.
func _spool(now: float, wanted: float, dt: float) -> float:
	var up: float = type.fan_up_base + type.fan_up_gain * pow(now, 1.5)
	return now + clampf((wanted - now) * minf(1.0, 2.0 * dt), -type.fan_down * dt, up * dt)


func _add_scrapes() -> void:
	var low: float = type.cg_height - type.wing_height
	scrapes.append_array([-type.main_back() - type.tail_back, 0.0, type.cg_height - type.tail_height])
	for side: float in [-1.0, 1.0]:
		scrapes.append_array([3.0, side * type.engine_side, type.engine_drop + 1.0])
		# the wing rises six degrees towards its tip
		scrapes.append_array([-type.main_back() - 2.0, side * type.span * 0.5, low - 0.105 * type.span * 0.5])
	for place: float in [0.6, -0.5]:
		scrapes.append_array([place * type.wheelbase, 0.0, low + 0.8])


func _add_legs() -> void:
	for i: int in 3:
		var leg := LandingLeg.new()
		var nose: bool = i == 2
		leg.stroke = type.nose_stroke if nose else type.main_stroke
		leg.air_length = type.nose_air_length if nose else type.main_air_length
		leg.breakaway = type.nose_preload if nose else type.main_preload
		leg.damping = type.nose_damping if nose else type.main_damping
		leg.damping_in = type.nose_damping_in if nose else type.main_damping_in
		leg.damping_out = type.nose_damping_out if nose else type.main_damping_out
		leg.tyre_stiffness = type.nose_tyre_stiffness if nose else type.main_tyre_stiffness
		leg.tyre_radius = type.nose_tyre_radius if nose else type.main_tyre_radius
		leg.wheel_inertia = type.nose_wheel_inertia if nose else type.main_wheel_inertia
		leg.air_exponent = type.air_exponent
		leg.metering = type.metering
		leg.cornering = type.tyre_cornering
		leg.x = type.wheelbase - type.main_back() if nose else -type.main_back()
		leg.y = 0.0 if nose else (-0.5 if i == 0 else 0.5) * type.track
		leg.z = type.leg_hang(nose)
		legs.append(leg)
