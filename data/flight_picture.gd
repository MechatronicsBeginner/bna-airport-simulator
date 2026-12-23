class_name FlightPicture
extends RefCounted
## Every flying aircraft and the weather at one moment: the flight part of a snapshot.

var aircraft: Array[AircraftState] = []
var weather: Weather
## The notes on each landing, by aircraft number. Names and units as in flight/landing_report.gd.
var landings: Dictionary[int, Dictionary] = {}


func find(number: int) -> AircraftState:
	for each: AircraftState in aircraft:
		if each.number == number:
			return each
	return null
