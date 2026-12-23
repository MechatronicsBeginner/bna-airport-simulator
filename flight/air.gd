class_name Air
extends RefCounted
## The air around one aircraft: how dense it is, how the wind grows with height, and the gusts.
##
## Gusts follow the low-altitude Dryden model of MIL-F-8785C, simplified to one memory length per
## direction. They are drawn at a fixed rate from the aircraft's own random numbers, so they do not
## change with the physics step or with other traffic.

const STATE: PackedStringArray = [
	"_time", "_old_north", "_old_east", "_old_down", "_old_roll", "_new_north", "_new_east", "_new_down", "_new_roll",
]
const GAS_CONSTANT: float = 287.053
const SEA_LEVEL_PRESSURE: float = 101325.0
const LAPSE_RATE: float = 0.0065
## Seconds between two draws. The gusts in between lie on a straight line.
const GUST_TIME: float = 0.032
## Height of the bumps in the ground that slow the wind, for an open airfield.
const ROUGHNESS: float = 0.045
const WIND_HEIGHT: float = 10.0
## Above this the wind stays the same.
const WIND_TOP: float = 300.0
const FEET: float = 0.3048

var weather: Weather
var gusts: RandomNumberGenerator
## 0 switches the gusts off, for tests.
var gust_strength: float = 1.0

## What the aircraft feels now. The wind is the air's own speed, gusts included.
var density: float = 1.225
var pressure_ratio: float = 1.0
var speed_of_sound: float = 340.3
var wind_north: float = 0.0
var wind_east: float = 0.0
var wind_down: float = 0.0
## Turning air: one wing in rising air, the other in sinking air. Radians per second.
var wind_roll: float = 0.0

var _time: float = 0.0
var _old_north: float = 0.0
var _old_east: float = 0.0
var _old_down: float = 0.0
var _old_roll: float = 0.0
var _new_north: float = 0.0
var _new_east: float = 0.0
var _new_down: float = 0.0
var _new_roll: float = 0.0


func _init(p_weather: Weather, p_gusts: RandomNumberGenerator) -> void:
	weather = p_weather
	gusts = p_gusts


## How much stronger the wind is at this height than at 10 m.
static func wind_growth(above_ground: float) -> float:
	return log(clampf(above_ground, 0.0, WIND_TOP) / ROUGHNESS + 1.0) / log(WIND_HEIGHT / ROUGHNESS + 1.0)


## Average wind across the runway or along it at a height, without gusts.
func steady_wind(above_ground: float) -> float:
	return weather.wind_speed * wind_growth(above_ground)


## Moves on by one tick for an aircraft at this height, at this airspeed.
func pass_over(height: float, above_ground: float, airspeed: float, span: float, dt: float) -> void:
	var above_sea: float = height + GroundMap.FIELD_ELEVATION
	var kelvin: float = weather.temperature - LAPSE_RATE * height
	var at_sea_level: float = weather.temperature + LAPSE_RATE * GroundMap.FIELD_ELEVATION
	var pressure: float = weather.pressure * pow(1.0 - LAPSE_RATE * above_sea / at_sea_level, 9.80665 / (GAS_CONSTANT * LAPSE_RATE))
	density = pressure / (GAS_CONSTANT * kelvin)
	pressure_ratio = pressure / SEA_LEVEL_PRESSURE
	speed_of_sound = sqrt(1.4 * GAS_CONSTANT * kelvin)
	_time += dt
	if _time >= GUST_TIME - 1e-6:
		_time -= GUST_TIME
		_draw_gust(maxf(above_ground, 1.0), maxf(airspeed, 10.0), span)
	var share: float = _time / GUST_TIME
	var steady: float = steady_wind(above_ground)
	wind_north = -steady * cos(weather.wind_from) + lerpf(_old_north, _new_north, share)
	wind_east = -steady * sin(weather.wind_from) + lerpf(_old_east, _new_east, share)
	wind_down = lerpf(_old_down, _new_down, share)
	wind_roll = lerpf(_old_roll, _new_roll, share)


func _draw_gust(above_ground: float, airspeed: float, span: float) -> void:
	_old_north = _new_north
	_old_east = _new_east
	_old_down = _new_down
	_old_roll = _new_roll
	if gust_strength <= 0.0:
		return
	var feet: float = clampf(above_ground / FEET, 10.0, 1000.0)
	var shape: float = 0.177 + 0.000823 * feet
	var up_down: float = 0.1 * steady_wind(20.0 * FEET) * gust_strength
	var level: float = up_down / pow(shape, 0.4)
	if weather.wind_gust > weather.wind_speed:
		# A reported gust is the highest of many, about three times the usual spread.
		level = maxf(level, (weather.wind_gust - weather.wind_speed) / 3.0 * gust_strength)
	var level_length: float = feet * FEET / pow(shape, 1.2)
	var down_length: float = maxf(above_ground, WIND_HEIGHT)
	# The ground stops the air from going up or down, so this part fades out just above it.
	var down_level: float = up_down * clampf(above_ground / 20.0, 0.1, 1.0)
	var reach: float = sqrt(down_length * span)
	_new_north = _next(_new_north, level, level_length, airspeed)
	_new_east = _next(_new_east, level, level_length, airspeed)
	_new_down = _next(_new_down, down_level, down_length, airspeed)
	_new_roll = _next(_new_roll, 1.9 * down_level / reach, reach / 2.6, airspeed)


## A random value that forgets its past over one memory length of travel.
func _next(value: float, spread: float, memory: float, airspeed: float) -> float:
	var keep: float = exp(-airspeed * GUST_TIME / memory)
	return value * keep + spread * sqrt(1.0 - keep * keep) * gusts.randfn()
