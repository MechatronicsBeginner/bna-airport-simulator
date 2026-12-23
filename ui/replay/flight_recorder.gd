class_name FlightRecorder
extends RefCounted
## Keeps every tick of the present landing, so that it can be watched again from any side and at any speed.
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
