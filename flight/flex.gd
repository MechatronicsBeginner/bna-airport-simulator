class_name Flex
extends RefCounted
## How the wings bend and how the engines nod on their mounts.
##
## Each wing swings in its slowest own shape, like a ruler held at one end, so one number a side is enough: how far the tip
## stands above the shape without load. Lift pushes it up, and the weight of wing, fuel and engine pulls it down. The flight
## does not feel any of this: its lift and its legs were fitted to measured landings of real aircraft, whose wings did bend.

const STATE: PackedStringArray = [
	"bend_left", "bend_right", "bend_left_rate", "bend_right_rate", "nod_left", "nod_right", "nod_left_rate", "nod_right_rate", "settled",
]

## Metres at the tip, and metres a second.
var bend_left: float = 0.0
var bend_right: float = 0.0
var bend_left_rate: float = 0.0
var bend_right_rate: float = 0.0
## Radians the inlet has moved up from where it is on the ground with the engine idle.
var nod_left: float = 0.0
var nod_right: float = 0.0
var nod_left_rate: float = 0.0
var nod_right_rate: float = 0.0
## False until the first move, which starts from a wing at rest under its load instead of a flat one.
var settled: bool = false

var _airframe: Airframe


func _init(airframe: Airframe) -> void:
	_airframe = airframe


## Once per tick, after the airframe has moved.
func move(air: Air, dt: float) -> void:
	var type: AircraftType = _airframe.type
	var gravity: float = _airframe.load_factor * Airframe.GRAVITY
	var up: float = type.wing_bend_lift * _airframe.lift / 2.0 - type.wing_bend_weight * gravity
	# Air that rolls the aircraft to the right presses the right wing down. The tips lag behind the roll that follows.
	var roll: float = type.wing_bend_roll * _airframe.roll_gain - type.wing_bend_aileron * _airframe.rolling_air
	var nod: float = (Airframe.GRAVITY - gravity) * type.engine_mount_ahead
	var turning: float = type.engine_mount_turning * type.engine_mount_turning
	var arm: float = type.engine_mount_above / type.engine_mass
	var push_left: float = (nod + _airframe.thrust_left * arm) / turning
	var push_right: float = (nod + _airframe.thrust_right * arm) / turning
	var rate: float = TAU * type.engine_nod_rate
	if not settled:
		settled = true
		bend_left = (up - roll) / type.wing_bend_stiffness
		bend_right = (up + roll) / type.wing_bend_stiffness
		nod_left = push_left / (rate * rate)
		nod_right = push_right / (rate * rate)
	var hold: float = 2.0 * type.wing_bend_damping * sqrt(type.wing_bend_stiffness * type.wing_bend_mass)
	hold += 0.5 * air.density * _airframe.airspeed * type.wing_bend_air
	bend_left_rate += (up - roll - type.wing_bend_stiffness * bend_left - hold * bend_left_rate) / type.wing_bend_mass * dt
	bend_right_rate += (up + roll - type.wing_bend_stiffness * bend_right - hold * bend_right_rate) / type.wing_bend_mass * dt
	nod_left_rate += _nodding(nod_left, nod_left_rate, push_left, rate) * dt
	nod_right_rate += _nodding(nod_right, nod_right_rate, push_right, rate) * dt
	# places follow the new speeds, which keeps a swing from growing by itself
	bend_left += bend_left_rate * dt
	bend_right += bend_right_rate * dt
	nod_left += nod_left_rate * dt
	nod_right += nod_right_rate * dt


func _nodding(place: float, speed: float, push: float, rate: float) -> float:
	return push - rate * rate * place - 2.0 * _airframe.type.engine_nod_damping * rate * speed
