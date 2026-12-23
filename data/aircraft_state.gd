class_name AircraftState
extends RefCounted
## One aircraft at one moment, as the snapshot shows it. Plain copies, so nothing here can change the flight.
##
## The position is the centre of gravity: metres east and north of the airport reference point and
## metres above the field elevation. The quaternion turns body axes (x forward, y right, z down)
## into world axes (north, east, down). Controls are positive for nose up, right wing down and nose right.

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
## Speed through the air, m/s.
var airspeed: float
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
