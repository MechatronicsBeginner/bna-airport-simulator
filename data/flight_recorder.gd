class_name FlightRecorder
extends RefCounted
## Keeps every tick of the last minutes, so that they can be watched again, and so that sound can arrive late.
##
## Snapshots are copies that nobody changes, so keeping them is enough.

## Milliseconds that are kept at least.
const LONGEST: int = 3 * SimTime.MINUTE
## Old snapshots that are let go with every new one. Thousands at once would stop the picture for a moment every three minutes.
const AT_ONCE: int = 3

var times: PackedInt64Array = []
var snapshots: Array[Snapshot] = []

## Those that are off the tape and still have to be let go.
var _old: Array[Snapshot] = []


func clear() -> void:
	times.clear()
	snapshots.clear()
	_old.clear()


func add(snapshot: Snapshot) -> void:
	_old.resize(maxi(_old.size() - AT_ONCE, 0))
	times.append(snapshot.time)
	snapshots.append(snapshot)
	if times[-1] - times[0] > 2 * LONGEST:
		# cut half at once, because every cut moves the whole list
		var keep: int = times.bsearch(times[-1] - LONGEST)
		times = times.slice(keep)
		_old = snapshots.slice(0, keep)
		snapshots = snapshots.slice(keep)


func is_empty() -> bool:
	return times.size() < 2


## Everybody who flew at this tick.
func flight(index: int) -> FlightPicture:
	return snapshots[index].parts[&"flight"] as FlightPicture


## Index of the last picture at or before this time, never the very last one.
func index_at(time: float) -> int:
	return clampi(times.bsearch(floori(time), false) - 1, 0, maxi(times.size() - 2, 0))


## Milliseconds of game time at which this aircraft touched down last, or -1 if that is not on the tape.
func touchdown_of(number: int) -> float:
	# there are notes on a landing from the touchdown until the aircraft leaves the runway
	var last: int = snapshots.size() - 1
	while last >= 0 and not flight(last).landings.has(number):
		last -= 1
	if last < 0:
		return -1.0
	var first: int = last
	while first > 0 and flight(first - 1).landings.has(number):
		first -= 1
	return times[first] - float(flight(first).landings[number]["seconds"]) * 1000.0


## The aircraft that touched down last, or 0 if nobody did on this tape.
func last_landed() -> int:
	for index: int in range(snapshots.size() - 1, -1, -1):
		var landings: Dictionary[int, Dictionary] = flight(index).landings
		if not landings.is_empty():
			return landings.keys().max()
	return 0
