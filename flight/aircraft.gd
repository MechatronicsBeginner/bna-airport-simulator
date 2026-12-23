class_name Aircraft
extends RefCounted
## One flying aircraft: its body, its crew, the air around it and the notes on its landing.

## One tick is one look by the crew and SUBSTEPS steps of the physics.
const TICK_MS: int = 16
const TICK: float = TICK_MS / 1000.0

var number: int
var callsign: String = ""
var paint: String = ""
var airframe: Airframe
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
	air = Air.new(weather, gusts)
	pilot = Pilot.new(airframe, runway, habits)


func tick(ground: GroundMap) -> void:
	airframe.feel_ground(ground)
	air.pass_over(airframe.height, airframe.above_ground, airframe.airspeed, airframe.type.span, TICK)
	pilot.fly(air, TICK)
	airframe.move_controls(air, TICK)
	var dt: float = TICK / substeps
	for _i: int in substeps:
		airframe.step(air, dt)
		report.watch(airframe, pilot, dt)
