class_name TakeoffPlan
extends RefCounted
## What a crew works out before a takeoff: how much runway the aircraft needs, and how little power is enough for that.

## The share of the runway ahead that may be used until the wheels leave the ground. The rules for airliners (14 CFR 25.113) ask for 15% in hand
## over the way to a height of 35 ft, and that adds about as much again.
const RUNWAY_SHARE: float = 0.76
## Seconds from raising the nose until the wheels leave the ground.
const ROTATION: float = 3.2
## Metres that the aircraft rolls while the engines still speed up.
const BEGINNING: float = 60.0
const ROLLING: float = 0.015
const STEPS: int = 20
const MASS_STEP: float = 250.0
const FAN_STEP: float = 0.005

var _type: AircraftType
var _air: Air
var _flaps: float
var _wind: float
var _most: float


## `room` is the runway ahead of the main wheels, in metres.
func _init(type: AircraftType, air: Air, flaps: float, headwind: float, room: float) -> void:
	_type = type
	_air = air
	_flaps = flaps
	_wind = headwind
	_most = room * RUNWAY_SHARE


## Rotation speed on the airspeed indicator.
static func rotation_speed(type: AircraftType, mass: float, flaps: float) -> float:
	return 1.13 * type.stall_speed(mass, flaps) - 4.0 * Pilot.KNOT


## Metres from standing until the wheels leave the ground.
func roll(mass: float, fan: float) -> float:
	var weight: float = mass * Pilot.GRAVITY
	var last: float = rotation_speed(_type, mass, _flaps) * sqrt(AircraftType.SEA_LEVEL_DENSITY / _air.density)
	var static_thrust: float = 2.0 * _type.thrust_max * _air.pressure_ratio * pow(fan, _type.thrust_exponent)
	var lift_share: float = _type.lift_zero(_flaps) + _type.lift_slope * _type.parked_pitch
	var drag_share: float = _type.flap_drag(_flaps) + _type.drag_gear
	var way: float = BEGINNING
	var step: float = (last - _wind) / STEPS
	for index: int in STEPS:
		var speed: float = _wind + (index + 0.5) * step
		var mach: float = speed / _air.speed_of_sound
		var pressure: float = 0.5 * _air.density * speed * speed * _type.wing_area
		var push: float = static_thrust * (1.0 - _type.thrust_loss_mach * mach + _type.thrust_loss_mach2 * mach * mach)
		var gain: float = (push - pressure * drag_share - ROLLING * (weight - pressure * lift_share)) / mass
		way += (speed - _wind) * step / maxf(gain, 0.1)
	return way + (last - _wind) * ROTATION


## The least power from `fan` up that leaves enough runway, at most full power.
func fan_for(mass: float, fan: float) -> float:
	while fan < _type.fan_takeoff and roll(mass, fan) > _most:
		fan += FAN_STEP
	return minf(fan, _type.fan_takeoff)


## The heaviest that this runway allows. Whoever wants more has to leave something behind.
func heaviest(mass: float) -> float:
	while mass > _type.mass_empty and roll(mass, _type.fan_takeoff) > _most:
		mass -= MASS_STEP
	return mass
