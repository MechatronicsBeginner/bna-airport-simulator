class_name Weather
extends RefCounted
## The weather at the airport, as a pilot hears it before landing.

## Radians clockwise from true north. The wind comes from here.
var wind_from: float = 0.0
## Average at 10 m above the ground, m/s.
var wind_speed: float = 0.0
## Highest speed in the gusts, m/s. Zero when no gusts are reported.
var wind_gust: float = 0.0
## Kelvin, at the field.
var temperature: float = 288.15
## Pascal, reduced to sea level. This is what an altimeter is set to.
var pressure: float = 101325.0
## A name from data/surfaces.tsv.
var surface: String = "dry"


func to_dictionary() -> Dictionary:
	return {
		"wind_from": wind_from, "wind_speed": wind_speed, "wind_gust": wind_gust,
		"temperature": temperature, "pressure": pressure, "surface": surface,
	}


static func from_dictionary(values: Dictionary) -> Weather:
	var weather := Weather.new()
	weather.change(values)
	return weather


## Takes over the values that are named and keeps the others.
func change(values: Dictionary) -> void:
	for name: String in to_dictionary():
		if values.has(name):
			set(name, values[name])


## Part of the wind that blows against an aircraft with this heading, m/s.
func headwind(heading: float) -> float:
	return wind_speed * cos(wind_from - heading)


## Part of the wind that comes from the right of an aircraft with this heading, m/s.
func crosswind(heading: float) -> float:
	return wind_speed * sin(wind_from - heading)
