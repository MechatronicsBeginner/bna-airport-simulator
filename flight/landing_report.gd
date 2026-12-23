class_name LandingReport
extends RefCounted
## Watches one landing and keeps the numbers a crew would talk about afterwards.

const STATE: PackedStringArray = [
	"threshold_height", "threshold_speed", "touched", "place", "off_centre", "sink", "ground_speed", "airspeed", "pitch", "bank",
	"crab", "hardest", "bounces", "highest_bounce", "nose_time", "most_off_centre", "braking", "distance", "end_speed",
	"seconds", "tail_strike", "pod_strike", "_off_ground", "_low",
]
## Braking is judged down to this speed, 30 kt, because crews then roll on to their exit.
const JUDGED_DOWN_TO: float = 30.0 * 1852.0 / 3600.0

## Main wheels above the runway and airspeed when crossing the threshold.
var threshold_height: float = 0.0
var threshold_speed: float = 0.0

var touched: bool = false
## Metres past the threshold, and metres right of the centreline.
var place: float = 0.0
var off_centre: float = 0.0
## Metres per second, positive down.
var sink: float = 0.0
var ground_speed: float = 0.0
var airspeed: float = 0.0
var pitch: float = 0.0
var bank: float = 0.0
## Heading minus the direction of the runway.
var crab: float = 0.0
## Highest load factor in the first three seconds.
var hardest: float = 1.0
var bounces: int = 0
var highest_bounce: float = 0.0
## Seconds from the main wheels to the nose wheel. Below zero until it happens.
var nose_time: float = -1.0
var most_off_centre: float = 0.0
## Average deceleration from touchdown to 30 kt, and the distance it took.
var braking: float = 0.0
var distance: float = 0.0
var end_speed: float = 0.0
## Seconds since touchdown.
var seconds: float = 0.0
var tail_strike: bool = false
var pod_strike: bool = false

var _off_ground: float = 0.0
var _low: float = 0.0


## Call after every physics step.
func watch(airframe: Airframe, pilot: Pilot, dt: float) -> void:
	var runway: RunwayFrame = pilot.runway
	if not touched:
		if airframe.above_ground > 60.0:
			return
		if threshold_speed == 0.0 and pilot.wheels_along() >= 0.0:
			threshold_height = airframe.main_wheel_height()
			threshold_speed = airframe.airspeed
		if not airframe.on_ground:
			# The step that touches already slows the sinking, so remember the speed before it.
			# What counts for the gear is how fast wheels and runway come together, so its slope is part of it.
			var speed_along: float = airframe.velocity_north * cos(runway.heading) + airframe.velocity_east * sin(runway.heading)
			sink = airframe.velocity_down + runway.slope_at(pilot.wheels_along()) * speed_along
			return
		_touch(airframe, pilot)
		return
	seconds += dt
	var speed: float = airframe.velocity_north * cos(runway.heading) + airframe.velocity_east * sin(runway.heading)
	if seconds < 3.0:
		hardest = maxf(hardest, airframe.load_factor)
	if airframe.legs[0].load <= 0.0 and airframe.legs[1].load <= 0.0:
		_off_ground += dt
		_low = maxf(_low, airframe.main_wheel_height())
	else:
		# Less than a tenth of a second or a hand's width is the tyres springing back, not a bounce.
		if _off_ground > 0.1 and _low > 0.05:
			bounces += 1
			highest_bounce = maxf(highest_bounce, _low)
		_off_ground = 0.0
		_low = 0.0
	if nose_time < 0.0 and airframe.legs[2].load > 0.0:
		nose_time = seconds
	var across: float = runway.across(airframe.east + airframe.r21 * airframe.legs[0].x, airframe.north + airframe.r11 * airframe.legs[0].x)
	if absf(across) > absf(most_off_centre):
		most_off_centre = across
	if end_speed == 0.0 or end_speed > JUDGED_DOWN_TO:
		end_speed = speed
		distance = pilot.wheels_along() - place
		if distance > 1.0:
			braking = (ground_speed * ground_speed - speed * speed) / (2.0 * distance)
	_check_strikes(airframe)


func _touch(airframe: Airframe, pilot: Pilot) -> void:
	var runway: RunwayFrame = pilot.runway
	touched = true
	place = pilot.wheels_along()
	off_centre = runway.across(airframe.east + airframe.r21 * airframe.legs[0].x, airframe.north + airframe.r11 * airframe.legs[0].x)
	most_off_centre = off_centre
	ground_speed = airframe.velocity_north * cos(runway.heading) + airframe.velocity_east * sin(runway.heading)
	airspeed = airframe.airspeed
	pitch = airframe.pitch()
	bank = airframe.roll()
	crab = angle_difference(runway.heading, airframe.heading())


func _check_strikes(airframe: Airframe) -> void:
	var type: AircraftType = airframe.type
	# How far these parts hang below the centre of gravity, level, and how far back or out they are.
	var tail_below: float = airframe.r33 * (type.cg_height - type.tail_height) - airframe.r31 * (type.main_back() + type.tail_back)
	var tail: float = airframe.above_ground - tail_below
	if tail < 0.0:
		tail_strike = true
	var pod_low: float = type.engine_drop + 1.0
	var pod: float = airframe.above_ground - (absf(airframe.r32) * type.engine_side + airframe.r33 * pod_low + airframe.r31 * 3.0)
	if pod < 0.0:
		pod_strike = true
