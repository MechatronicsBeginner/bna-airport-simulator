class_name FlightRecorder
extends RefCounted
## Keeps every tick of the present landing, so that it can be watched again, and so that sound can arrive late.
##
## Snapshots are copies that nobody changes, so keeping them is enough.

## Milliseconds. A landing takes two minutes; anything longer drops its beginning.
const LONGEST: int = 6 * SimTime.MINUTE

var times: PackedInt64Array = []
var pictures: Array[FlightPicture] = []


func clear() -> void:
	times.clear()
	pictures.clear()


func add(snapshot: Snapshot) -> void:
	times.append(snapshot.time)
	pictures.append(snapshot.parts[&"flight"] as FlightPicture)
	if times[-1] - times[0] > 2 * LONGEST:
		# cut half at once, because every cut moves the whole list
		var keep: int = times.bsearch(times[-1] - LONGEST)
		times = times.slice(keep)
		pictures = pictures.slice(keep)


func is_empty() -> bool:
	return times.size() < 2


## Index of the last picture at or before this time, never the very last one.
func index_at(time: float) -> int:
	return clampi(times.bsearch(floori(time), false) - 1, 0, maxi(times.size() - 2, 0))


## Milliseconds of game time at which this aircraft touched down, or -1.
func touchdown_of(number: int) -> float:
	# the notes begin with the touchdown and stay, so the first picture that has them lies between those without and those with
	var before: int = -1
	var after: int = pictures.size()
	while after - before > 1:
		var middle: int = (before + after) / 2
		if pictures[middle].landings.has(number):
			after = middle
		else:
			before = middle
	if after == pictures.size():
		return -1.0
	return times[after] - float(pictures[after].landings[number]["seconds"]) * 1000.0
