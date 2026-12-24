class_name OpsPicture
extends RefCounted
## What goes on at the airport at one moment: the ground part of a snapshot, and the list of all flights.


## One line of the flight list.
class Line:
	extends RefCounted
	var number: int
	var callsign: String
	var airline: String
	var paint: String
	var type_id: String
	var gate: String
	var runway: String
	## What the crew is doing, in words, and whether the aircraft can be seen.
	var doing: String
	var is_here: bool
	## Game time in milliseconds when this began, and when it should leave its gate. 0 when nobody knows.
	var since: int
	var leaves: int


## Aircraft on taxiways and at gates, drawn like those that fly.
var aircraft: Array[AircraftState] = []
var lines: Array[Line] = []
## The runway ends in use.
var ends: PackedStringArray = []
var arrived: int = 0
var departed: int = 0


func find(number: int) -> AircraftState:
	for each: AircraftState in aircraft:
		if each.number == number:
			return each
	return null


func line_of(number: int) -> Line:
	for each: Line in lines:
		if each.number == number:
			return each
	return null
