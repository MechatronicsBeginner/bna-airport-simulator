class_name OpsPicture
extends RefCounted
## What goes on at the airport: every visit as it stood when something changed last. The same picture is published until something changes
## again. What moves in between follows from the trips, and GroundPose works it out for any moment.

## Copies that nobody changes any more.
var visits: Array[Visit] = []
## The runway ends in use.
var ends: PackedStringArray = []
var arrived: int = 0
var departed: int = 0


func find(number: int) -> Visit:
	for visit: Visit in visits:
		if visit.number == number:
			return visit
	return null
