class_name Aircraft
extends RefCounted
## One flying aircraft: its body, its crew, the air around it and the notes on its landing.

## One tick is one look by the crew and SUBSTEPS steps of the physics.
const TICK_MS: int = 16
const TICK: float = TICK_MS / 1000.0
## How far the spoilers of one wing rise with full aileron, and the aileron share at which they start.
const ROLL_SPOILER: float = 0.6
const ROLL_SPOILER_FROM: float = 0.1

var number: int
var callsign: String = ""
var paint: String = ""
var airframe: Airframe
var flex: Flex
var pilot: Pilot
var air: Air
var report := LandingReport.new()
## 2 gives 125 steps a second. Tests double it to check that the answer does not depend on it.
var substeps: int = 2


func _init(p_number: int, type: AircraftType, mass: float, runway: RunwayFrame, weather: Weather, surface: Surface, p_seed: int) -> void:
	number = p_number
	# Gusts and habits have their own random numbers, so changing one never changes the other.
	var gusts := RandomNumberGenerator.new()
	gusts.seed = p_seed
	var habits := RandomNumberGenerator.new()
	habits.seed = p_seed ^ 0x5DEECE66D
	airframe = Airframe.new(type, mass, surface)
	flex = Flex.new(airframe)
	air = Air.new(weather, gusts)
	pilot = Pilot.new(airframe, runway, habits)


## Standing still with the brakes on, so there is nothing left to work out.
func parked() -> bool:
	return pilot.phase == Pilot.Phase.STOPPED and pilot.time_in_phase > 5.0


func tick(ground: GroundMap) -> void:
	airframe.feel_ground(ground)
	air.pass_over(airframe.height, airframe.above_ground, airframe.airspeed, airframe.type.span, TICK)
	pilot.fly(air, TICK)
	airframe.move_controls(air, TICK)
	var dt: float = TICK / substeps
	for _i: int in substeps:
		airframe.step(air, dt)
		report.watch(airframe, pilot, dt)
	flex.move(air, TICK)


## A copy for the picture.
func state() -> AircraftState:
	var copy := AircraftState.new()
	copy.number = number
	copy.callsign = callsign
	copy.type_id = airframe.type.id
	copy.paint = paint
	copy.phase = Pilot.PHASE_NAMES[pilot.phase]
	copy.runway = pilot.runway.name
	copy.east = airframe.east
	copy.north = airframe.north
	copy.height = airframe.height
	copy.turn_w = airframe.qw
	copy.turn_x = airframe.qx
	copy.turn_y = airframe.qy
	copy.turn_z = airframe.qz
	copy.velocity_east = airframe.velocity_east
	copy.velocity_north = airframe.velocity_north
	copy.velocity_up = -airframe.velocity_down
	copy.airspeed = airframe.airspeed
	copy.indicated_speed = airframe.airspeed * sqrt(air.density / AircraftType.SEA_LEVEL_DENSITY)
	copy.load_factor = airframe.load_factor
	copy.flaps = airframe.flaps
	copy.gear = airframe.gear
	copy.elevator = airframe.elevator
	copy.stabilizer = airframe.stabilizer
	copy.rudder = airframe.rudder
	copy.aileron = airframe.aileron
	# The spoilers help the ailerons once these are more than a little out.
	copy.spoiler_left = clampf(airframe.spoiler + ROLL_SPOILER * maxf(-airframe.aileron - ROLL_SPOILER_FROM, 0.0), 0.0, 1.0)
	copy.spoiler_right = clampf(airframe.spoiler + ROLL_SPOILER * maxf(airframe.aileron - ROLL_SPOILER_FROM, 0.0), 0.0, 1.0)
	copy.reverser_left = airframe.reverser
	copy.reverser_right = airframe.reverser
	copy.fan_left = airframe.fan_left
	copy.fan_right = airframe.fan_right
	copy.apu = airframe.apu
	copy.steering = airframe.steering
	copy.wing_bend_left = flex.bend_left
	copy.wing_bend_right = flex.bend_right
	copy.engine_nod_left = flex.nod_left
	copy.engine_nod_right = flex.nod_right
	for i: int in airframe.legs.size():
		var leg: LandingLeg = airframe.legs[i]
		copy.leg_strut[i] = leg.strut
		copy.leg_tyre[i] = leg.tyre
		copy.leg_load[i] = leg.load
		copy.wheel_angle[i] = leg.wheel_angle
		copy.wheel_speed[i] = leg.wheel_speed
		copy.skid_power[i] = leg.skid_power
	return copy


## What somebody needs who moves the aircraft on from here without the full physics.
func handover() -> Dictionary:
	return {"east": airframe.east, "north": airframe.north, "heading": airframe.heading(), "speed": pilot.ground_speed(), "mass": airframe.mass,
		"flaps": airframe.flaps, "spoiler": airframe.spoiler, "fan": airframe.fan_left, "apu": airframe.apu,
		"wheels": airframe.legs[0].wheel_angle}


## Everything that a saved game must keep. The type, runway, weather and surface are saved by name.
func to_dictionary() -> Dictionary:
	var legs: Array[Dictionary] = []
	for leg: LandingLeg in airframe.legs:
		legs.append(SaveFields.read(leg, LandingLeg.STATE))
	return {
		"number": number, "callsign": callsign, "paint": paint,
		"type": airframe.type.id, "runway": pilot.runway.name,
		"airframe": SaveFields.read(airframe, Airframe.STATE), "legs": legs, "flex": SaveFields.read(flex, Flex.STATE),
		"pilot": SaveFields.read(pilot, Pilot.STATE), "habits": SaveFields.read(pilot, Pilot.HABITS),
		"hands": SaveFields.read(pilot.hands, Hands.STATE), "air": SaveFields.read(air, Air.STATE),
		"report": SaveFields.read(report, LandingReport.STATE),
		"gusts_seed": air.gusts.seed, "gusts_state": air.gusts.state,
		"chance_seed": pilot.chance.seed, "chance_state": pilot.chance.state,
	}


## Fills a new aircraft of the same type from what to_dictionary() wrote.
func restore(values: Dictionary) -> void:
	callsign = values["callsign"]
	paint = values["paint"]
	SaveFields.write(airframe, values["airframe"] as Dictionary)
	airframe.set_mass(airframe.mass)
	var legs: Array = values["legs"]
	for i: int in legs.size():
		SaveFields.write(airframe.legs[i], legs[i] as Dictionary)
	SaveFields.write(flex, values.get("flex", {}) as Dictionary)
	SaveFields.write(pilot, values["pilot"] as Dictionary)
	SaveFields.write(pilot, values["habits"] as Dictionary)
	SaveFields.write(pilot.hands, values["hands"] as Dictionary)
	SaveFields.write(air, values["air"] as Dictionary)
	SaveFields.write(report, values["report"] as Dictionary)
	air.gusts.seed = values["gusts_seed"]
	air.gusts.state = values["gusts_state"]
	pilot.chance.seed = values["chance_seed"]
	pilot.chance.state = values["chance_state"]
	airframe.update_matrix()
	airframe.refresh(air)
