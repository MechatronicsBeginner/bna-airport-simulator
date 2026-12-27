class_name RunwayUse
extends RefCounted
## One runway in one direction: who comes in, who waits to leave, and who is on it.

const STATE: PackedStringArray = ["arrivals", "queue", "busy", "last_landing", "last_airborne"]
## Milliseconds.
const LONG_AGO: int = -86400000

var name: String
## Numbers of the aircraft on approach, the nearest first, and of those that leave here, in their order.
var arrivals: PackedInt32Array = []
var queue: PackedInt32Array = []
## Who is on the runway or about to enter it, and until when, in milliseconds. FOREVER while nobody knows. Without types of its own, because a
## saved game gives back a plain dictionary.
var busy: Dictionary = {}
var last_landing: int = LONG_AGO
var last_airborne: int = LONG_AGO


func _init(p_name: String) -> void:
	name = p_name


## Whether nobody but `number` is on the runway at a moment, as far as anybody knows now.
func is_clear(time: int, number: int = 0) -> bool:
	for other: int in busy:
		if other != number and busy[other] > time:
			return false
	return true


## Puts off the moment when somebody is expected to have left the runway, if they are late.
func still_there(number: int, time: int) -> void:
	if busy.has(number):
		busy[number] = maxi(busy[number], time)


## Drops everybody who has left the runway by now.
func tidy(now: int) -> void:
	for number: int in busy.keys():
		if busy[number] < now:
			busy.erase(number)


func forget(number: int) -> void:
	busy.erase(number)
	for row: PackedInt32Array in [arrivals, queue]:
		if row.has(number):
			row.remove_at(row.find(number))


func is_empty() -> bool:
	return arrivals.is_empty() and queue.is_empty() and busy.is_empty()
