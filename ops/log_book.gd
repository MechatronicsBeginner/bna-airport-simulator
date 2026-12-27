class_name LogBook
extends RefCounted
## What the airport did in every hour since the first midnight: for the player's reports, and to compare one way of running time with another.

const STATE: PackedStringArray = ["landings", "takeoffs", "pushes", "late", "waited", "causes", "today", "day"]
## An aircraft counts as late when it leaves the gate this long after its time, in milliseconds. The airlines' own rule is 15 minutes.
const LATE_FROM: int = 15 * SimTime.MINUTE

var landings: PackedInt32Array = []
var takeoffs: PackedInt32Array = []
var pushes: PackedInt32Array = []
## How many of those that were pushed back were late, and the seconds that all of them together left after their time.
var late: PackedInt32Array = []
var waited: PackedInt32Array = []
## By cause of a delay, see Services.cause(): how many flights it made late the most, and the seconds that those left after their time.
var causes: Dictionary = {}
## The same for one day alone: the day of the last flight that left late.
var today: Dictionary = {}
var day: int = 0


func note_landing(time: int) -> void:
	landings[_hour(time)] += 1


func note_takeoff(time: int) -> void:
	takeoffs[_hour(time)] += 1


func note_push(time: int, due: int, cause: String = "") -> void:
	var hour: int = _hour(time)
	pushes[hour] += 1
	waited[hour] += maxi(time - due, 0) / SimTime.SECOND
	if cause != "":
		if day != SimTime.day_of(time):
			day = SimTime.day_of(time)
			today = {}
		for sums: Dictionary in [causes, today]:
			var sum: Array = sums.get_or_add(cause, [0, 0])
			sum[0] += 1
			sum[1] += (time - due) / SimTime.SECOND
	if time - due >= LATE_FROM:
		late[hour] += 1


## The causes of one day. Only the last day with a delay is known.
func causes_on(wanted: int) -> Dictionary:
	return today if day == wanted else {}


## The sum of one of the lists from one hour to before another one.
static func total(list: PackedInt32Array, from_hour: int = 0, to_hour: int = 1 << 30) -> int:
	var sum: int = 0
	for hour: int in range(from_hour, mini(to_hour, list.size())):
		sum += list[hour]
	return sum


## Average seconds after its time that an aircraft left its gate.
func average_delay(from_hour: int = 0, to_hour: int = 1 << 30) -> float:
	return float(total(waited, from_hour, to_hour)) / maxi(total(pushes, from_hour, to_hour), 1)


func _hour(time: int) -> int:
	var hour: int = time / SimTime.HOUR
	while landings.size() <= hour:
		landings.append(0)
		takeoffs.append(0)
		pushes.append(0)
		late.append(0)
		waited.append(0)
	return hour
