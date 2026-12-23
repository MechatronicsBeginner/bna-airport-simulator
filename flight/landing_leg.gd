class_name LandingLeg
extends RefCounted
## One landing gear leg: an air spring with an oil damper, and its tyres in series below it.
##
## The leg is solved backwards in time (the force is found for the end of the step), because an
## oil damper is far too stiff to step forward at 125 steps a second.

const STATE: PackedStringArray = ["strut", "tyre", "load", "wheel_speed", "wheel_angle", "skid_power", "steering", "ground"]
## Below this sliding speed the wheel counts as rolling, m/s.
const ROLLING: float = 0.5
## Brakes and rolling resistance fade in over this speed, so a stopped aircraft does not shake. m/s
const CREEP: float = 0.05
## A free leg drops out this fast, m/s.
const DROP_SPEED: float = 0.8
## Seconds in which a free wheel loses most of its speed.
const COAST_TIME: float = 20.0

## Bottom of the tyre with the leg hanging free, from the centre of gravity: forward, right, down.
var x: float
var y: float
var z: float
var stroke: float
var air_length: float
## The force that starts to press the air spring in.
var breakaway: float
var damping: float
var damping_in: float
var damping_out: float
## How many times stronger the damper gets, fully pressed in, because a tapered pin closes its opening.
var metering: float
var tyre_stiffness: float
var tyre_radius: float
var wheel_inertia: float
var air_exponent: float
var cornering: float

## Metres the leg and the tyre are pressed in.
var strut: float = 0.0
var tyre: float = 0.0
## Newtons, straight up from the ground.
var load: float = 0.0
var wheel_speed: float = 0.0
var wheel_angle: float = 0.0
var skid_power: float = 0.0
## Radians, positive to the right.
var steering: float = 0.0
## Height of the ground under this tyre.
var ground: float = 0.0

## Ground forces of the last step, along and across the aircraft's heading.
var force_along: float = 0.0
var force_across: float = 0.0


## Presses the leg against the ground. The deflection is how far leg and tyre must give way together.
func press(deflection: float, dt: float) -> float:
	if deflection <= 0.0:
		strut = maxf(0.0, strut - DROP_SPEED * dt)
		tyre = 0.0
		load = 0.0
		return 0.0
	var per_dt: float = 1.0 / dt
	var s: float = strut
	var pin: float = 1.0 + metering * (s / stroke) * (s / stroke)
	for _i: int in 4:
		var speed: float = (s - strut) * per_dt
		var square: float = pin * (damping_in if speed > 0.0 else damping_out) * absf(speed)
		var room: float = 1.0 - s / air_length
		var air: float = breakaway * pow(room, -air_exponent)
		var error: float = air + (pin * damping + square) * speed - tyre_stiffness * (deflection - s)
		var change: float = error / (air * air_exponent / (air_length * room) + (pin * damping + 2.0 * square) * per_dt + tyre_stiffness)
		s = clampf(s - change, 0.0, stroke)
		if absf(change) < 1e-6:
			break
	strut = s
	tyre = maxf(0.0, deflection - s)
	load = tyre_stiffness * tyre
	return load


## Friction where the tyre meets the ground. Speeds are those of the ground contact along and across
## the aircraft's heading. The brake force is what the discs ask for, before the grip limits it.
func rub(along: float, across: float, brake: float, grip: Surface, dt: float) -> void:
	var c: float = 1.0
	var s: float = 0.0
	if steering != 0.0:
		c = cos(steering)
		s = sin(steering)
	var forward: float = along * c + across * s
	var side: float = across * c - along * s
	var push: float
	var hold: float
	var slide: float = forward - wheel_speed * tyre_radius
	if absf(slide) > ROLLING:
		# Friction points against the sliding, and spins the wheel up until it rolls.
		var sliding: float = sqrt(slide * slide + side * side)
		var friction: float = grip.sliding * load
		var spin: float = friction * absf(slide) / sliding * tyre_radius / wheel_inertia * dt
		var missing: float = absf(slide) / tyre_radius
		var share: float = minf(1.0, missing / spin) if spin > 0.0 else 1.0
		push = -friction * slide / sliding * share
		hold = -friction * side / sliding
		wheel_speed += signf(slide) * minf(spin, missing)
		skid_power = friction * sliding * share
	else:
		wheel_speed = forward / tyre_radius
		var most: float = grip.braking * load
		push = -(minf(brake, most) + grip.rolling * load) * clampf(forward / CREEP, -1.0, 1.0)
		# Braking uses up part of the grip that is left for holding the aircraft sideways.
		var side_most: float = sqrt(maxf(grip.side * grip.side * load * load - push * push, 0.04 * most * most)) + 1.0
		var bend: float = cornering * load * side / maxf(absf(forward), 2.0) / side_most
		hold = -side_most * bend / sqrt(1.0 + bend * bend)
		skid_power = absf(hold * side)
	wheel_angle += wheel_speed * dt
	force_along = push * c - hold * s
	force_across = push * s + hold * c


## The wheel is off the ground.
func coast(dt: float) -> void:
	wheel_speed -= wheel_speed * dt / COAST_TIME
	wheel_angle += wheel_speed * dt
	skid_power = 0.0
	force_along = 0.0
	force_across = 0.0
