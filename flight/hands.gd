class_name Hands
extends RefCounted
## Moves the controls so that the aircraft holds a pitch, a bank and a heading.
##
## Every gain comes from the aircraft's own numbers: divide the wanted turning acceleration by what
## one radian of control gives at this speed. So each type flies well without tuning by hand.

const STATE: PackedStringArray = [
	"pitch_speed", "slip", "elevator", "_pitch_trim", "_bank_trim", "_last_pitch", "_pitch_change", "_quick_slip", "_angle", "_weight",
]
## How quickly each angle is brought back, radians per second, and how well the swing is damped.
const BANK_SPEED: float = 2.2
const HEADING_SPEED: float = 1.9
const DAMPING: float = 0.9
const FASTEST_PITCH: float = 0.05
## Below this speed controls lose their effect, so the gains stop growing. m/s
const SLOWEST: float = 40.0

var airframe: Airframe
## The same for pitch. Crews hold it more tightly close to the ground.
var pitch_speed: float = 1.8
## Air coming from the side, with the gusts smoothed out. Radians, positive from the right.
var slip: float = 0.0
## The elevator that would hold the nose still now. The hands start from here and add what turns it.
var elevator: float = 0.0
## Air pressure times wing area: newtons for a coefficient of one.
var push: float = 1.0

var _pitch_trim: float = 0.0
var _bank_trim: float = 0.0
var _last_pitch: float = 0.0
var _pitch_change: float = 0.0
var _quick_slip: float = 0.0
var _angle: float = 0.0
var _weight: float = 0.0
var _rate: float = 0.0


func _init(p_airframe: Airframe) -> void:
	airframe = p_airframe


## Reads the instruments. Call once per tick before anything else.
func feel(air: Air, dt: float) -> void:
	var speed: float = maxf(airframe.airspeed, SLOWEST)
	push = 0.5 * air.density * speed * speed * airframe.type.wing_area
	_rate = 0.25 * air.density * speed * airframe.type.wing_area
	slip += (airframe.slip_angle - slip) * minf(1.0, 2.0 * dt)
	_quick_slip += (airframe.slip_angle - _quick_slip) * minf(1.0, 6.0 * dt)
	_angle += (airframe.angle_of_attack - _angle) * minf(1.0, 4.0 * dt)
	# Weight on the main wheels, which stand behind the centre of gravity, pulls the nose down.
	_weight += (airframe.ground_nose_up - _weight) * minf(1.0, 6.0 * dt)
	elevator = airframe.elevator_to_hold(_angle, air.density, speed)
	elevator -= _weight / (push * airframe.type.chord * airframe.type.pitch_per_elevator)


func hold_pitch(wanted: float, dt: float) -> void:
	var type: AircraftType = airframe.type
	var power: float = push * type.chord * type.pitch_per_elevator / airframe.inertia_pitch
	var natural: float = -_rate * type.chord * type.chord * type.pitch_per_rate / airframe.inertia_pitch
	var error: float = wanted - airframe.pitch()
	if absf(airframe.want_elevator) < type.elevator_limit:
		_pitch_trim += pitch_speed * pitch_speed * 0.2 * error / power * dt
	# Follow a moving target at its own speed instead of trailing behind it.
	_pitch_change += (clampf((wanted - _last_pitch) / dt, -FASTEST_PITCH, FASTEST_PITCH) - _pitch_change) * minf(1.0, 5.0 * dt)
	_last_pitch = wanted
	var damping: float = maxf(2.0 * DAMPING * pitch_speed - natural, 0.0) * (airframe.pitch_rate - _pitch_change)
	airframe.want_elevator = elevator + _pitch_trim + (pitch_speed * pitch_speed * error - damping + natural * _pitch_change) / power


## Lets the stabilizer take over what the elevator holds, as crews do on approach but not in the flare.
func trim(dt: float) -> void:
	var type: AircraftType = airframe.type
	airframe.want_stabilizer = airframe.stabilizer + (elevator + _pitch_trim) * type.pitch_per_elevator / type.pitch_per_stabilizer


func hold_bank(wanted: float, dt: float) -> void:
	var type: AircraftType = airframe.type
	var power: float = push * type.span * type.roll_per_aileron / airframe.inertia_roll
	var natural: float = -_rate * type.span * type.span * type.roll_per_rate / airframe.inertia_roll
	var error: float = wanted - airframe.roll()
	_bank_trim = clampf(_bank_trim + 0.4 * error / power * dt, -0.4, 0.4)
	# A swept wing rolls away from a sideslip, so rudder and aileron always move together.
	var lift_share: float = airframe.mass * Airframe.GRAVITY / push
	var against_slip: float = -((type.roll_per_slip + type.roll_per_slip_lift * lift_share) * _quick_slip
			+ type.roll_per_rudder * airframe.rudder) / type.roll_per_aileron
	airframe.want_aileron = _bank_trim + against_slip + (BANK_SPEED * BANK_SPEED * error
			- maxf(2.0 * DAMPING * BANK_SPEED - natural, 0.0) * airframe.roll_rate) / power


## Turns the nose with the rudder, against the fin that wants to point into the wind. The turn is
## how fast the wanted heading itself moves, radians per second.
func hold_heading(wanted: float, turn: float = 0.0) -> void:
	var type: AircraftType = airframe.type
	var power: float = push * type.span * type.yaw_per_rudder / airframe.inertia_yaw
	var natural: float = -_rate * type.span * type.span * type.yaw_per_rate / airframe.inertia_yaw
	var error: float = angle_difference(airframe.heading(), wanted)
	var damping: float = maxf(2.0 * DAMPING * HEADING_SPEED - natural, 0.0) * (airframe.yaw_rate - turn)
	airframe.want_rudder = -type.yaw_per_slip * _quick_slip / type.yaw_per_rudder
	airframe.want_rudder += (HEADING_SPEED * HEADING_SPEED * error - damping + natural * turn) / power


## Flies with the nose into the wind and only calms the swinging, like the yaw damper.
func damp_yaw() -> void:
	var type: AircraftType = airframe.type
	var power: float = push * type.span * type.yaw_per_rudder / airframe.inertia_yaw
	var turning: float = Airframe.GRAVITY * tan(airframe.roll()) / maxf(airframe.airspeed, SLOWEST)
	airframe.want_rudder = -0.8 * (airframe.yaw_rate - turning) / power


## Forgets what came before, for an aircraft that has just been placed.
func settle() -> void:
	_pitch_trim = 0.0
	_last_pitch = airframe.pitch()
	_pitch_change = 0.0
	_angle = airframe.angle_of_attack
	_weight = airframe.ground_nose_up
	_bank_trim = 0.0
	slip = 0.0
	_quick_slip = 0.0
