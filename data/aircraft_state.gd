class_name AircraftState
extends RefCounted
## One aircraft at one moment, as the snapshot shows it. Plain copies, so nothing here can change the flight.
##
## The position is the centre of gravity: metres east and north of the airport reference point and
## metres above the field elevation. The quaternion turns body axes (x forward, y right, z down)
## into world axes (north, east, down). Controls are positive for nose up, right wing down and nose right.

## The lamps that are switched together.
enum Lamps {LANDING = 1, TAXI = 2, POSITION = 4, STROBE = 8, BEACON = 16}

var number: int
var callsign: String
var type_id: String
var paint: String
## What the crew is doing: a name from Pilot.PHASE_NAMES.
var phase: String
## The runway end it lands on or takes off from.
var runway: String

var east: float
var north: float
var height: float
var turn_w: float
var turn_x: float
var turn_y: float
var turn_z: float
var velocity_east: float
var velocity_north: float
var velocity_up: float
## Speed through the air, and what the airspeed indicator makes of it in thinner or thicker air, m/s.
var airspeed: float
var indicated_speed: float
## Lift and leg forces as a multiple of the weight. What a passenger feels.
var load_factor: float

## Flap lever number, moving between settings.
var flaps: float
## 1 when down and locked, 0 when up.
var gear: float
## Radians.
var elevator: float
var stabilizer: float
var rudder: float
## -1 to 1.
var aileron: float
## 0 to 1. Ground spoilers rise together, and roll adds some on one side.
var spoiler_left: float
var spoiler_right: float
var reverser_left: float
var reverser_right: float
## Fan speed as a share of full speed.
var fan_left: float
var fan_right: float
## The small engine in the tail: 0 off, 1 running.
var apu: float

## How far the wing tips stand above the shape of a wing without load, in metres, and how far each engine has nodded up, in radians.
var wing_bend_left: float
var wing_bend_right: float
var engine_nod_left: float
var engine_nod_right: float

## Left main, right main, nose. How far each leg is pressed in, in metres, tyre not included.
var leg_strut: PackedFloat64Array = [0.0, 0.0, 0.0]
var leg_tyre: PackedFloat64Array = [0.0, 0.0, 0.0]
var leg_load: PackedFloat64Array = [0.0, 0.0, 0.0]
## Radians a wheel has turned since it left the ground last, and radians per second.
var wheel_angle: PackedFloat64Array = [0.0, 0.0, 0.0]
var wheel_speed: PackedFloat64Array = [0.0, 0.0, 0.0]
## Watts lost where the tyre slides over the ground. Smoke and noise follow from it.
var skid_power: PackedFloat64Array = [0.0, 0.0, 0.0]
## Radians the nose wheels are turned.
var steering: float
## The Lamps that are on, added up. Whoever flies has them all on.
var lamps: int = Lamps.LANDING | Lamps.TAXI | Lamps.POSITION | Lamps.STROBE | Lamps.BEACON


## Turns it to a compass heading with its nose this far up and its wings level. Radians.
func face(heading: float, pitch: float) -> void:
	turn_w = cos(heading / 2.0) * cos(pitch / 2.0)
	turn_x = -sin(heading / 2.0) * sin(pitch / 2.0)
	turn_y = cos(heading / 2.0) * sin(pitch / 2.0)
	turn_z = sin(heading / 2.0) * cos(pitch / 2.0)


## The moment between two states of one aircraft, for pictures that are drawn between two ticks.
## The share runs from 0 (the earlier state) to 1 (the later one).
static func between(earlier: AircraftState, later: AircraftState, share: float) -> AircraftState:
	var out := AircraftState.new()
	for name: StringName in _names(TYPE_FLOAT):
		out.set(name, lerpf(earlier.get(name), later.get(name), share))
	for name: StringName in _names(TYPE_PACKED_FLOAT64_ARRAY):
		var from: PackedFloat64Array = earlier.get(name)
		var to: PackedFloat64Array = later.get(name)
		var mixed: PackedFloat64Array = []
		for i: int in from.size():
			mixed.append(lerpf(from[i], to[i], share))
		out.set(name, mixed)
	out.number = later.number
	out.callsign = later.callsign
	out.type_id = later.type_id
	out.paint = later.paint
	out.phase = later.phase
	out.runway = later.runway
	out.lamps = later.lamps
	# Two ticks are so close together that a straight line between the two attitudes is exact enough. One attitude
	# has two spellings with opposite signs, and the line must join those that are near each other.
	var side: float = signf(earlier.turn_w * later.turn_w + earlier.turn_x * later.turn_x + earlier.turn_y * later.turn_y
			+ earlier.turn_z * later.turn_z)
	out.turn_w = lerpf(earlier.turn_w * side, later.turn_w, share)
	out.turn_x = lerpf(earlier.turn_x * side, later.turn_x, share)
	out.turn_y = lerpf(earlier.turn_y * side, later.turn_y, share)
	out.turn_z = lerpf(earlier.turn_z * side, later.turn_z, share)
	var size: float = sqrt(out.turn_w * out.turn_w + out.turn_x * out.turn_x + out.turn_y * out.turn_y + out.turn_z * out.turn_z)
	out.turn_w /= size
	out.turn_x /= size
	out.turn_y /= size
	out.turn_z /= size
	return out


static var _by_type: Dictionary[int, Array] = {}


## The variables of one kind, so that a new one is never forgotten.
static func _names(kind: int) -> Array:
	if _by_type.is_empty():
		for property: Dictionary in (AircraftState as Script).get_script_property_list():
			if property["usage"] & PROPERTY_USAGE_SCRIPT_VARIABLE:
				_by_type.get_or_add(int(property["type"]), []).append(StringName(property["name"]))
	return _by_type.get(kind, [])
