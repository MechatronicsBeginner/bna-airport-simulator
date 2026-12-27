class_name GroundPlan
extends RefCounted
## Who may use which block when. Every entry covers a whole visit, the blocks around it included, so two aircraft whose entries do not
## overlap can never meet.

## Milliseconds. Later than any game lasts.
const FOREVER: int = 1 << 50

## For each block: from, until, number of the aircraft, and so on.
var _rows: Array[PackedInt64Array] = []
var _blocks_of: Dictionary[int, PackedInt32Array] = {}


func _init(blocks: int) -> void:
	for _block: int in blocks:
		_rows.append(PackedInt64Array())


## The entries of a block: three numbers each.
func of_block(block: int) -> PackedInt64Array:
	return _rows[block]


## Puts a trip into the plan in place of whatever this aircraft had. What it already stands on is taken from `now` on. `spare` milliseconds more
## before and after are kept for somebody of whom nobody knows to the second when the trip begins.
func take(number: int, trip: GroundTrip, now: int, spare: int = 0) -> void:
	give_back(number)
	var zone: PackedInt32Array = trip.path.zone
	var from: PackedFloat64Array = trip.path.zone_from
	var until: PackedFloat64Array = trip.path.zone_until
	for index: int in zone.size():
		_add(zone[index], trip.takes(from[index], now) - spare, trip.leaves(until[index]) + spare, number, now)
	_blocks_of[number] = zone


## Holds single blocks and those near them until further notice, as an aircraft does that is parked.
func park(number: int, net: TaxiNet, block: int, now: int) -> void:
	give_back(number)
	var blocks: PackedInt32Array = [block]
	blocks.append_array(net.near[block])
	for each: int in blocks:
		_add(each, now, FOREVER, number, now)
	_blocks_of[number] = blocks


func give_back(number: int) -> void:
	for block: int in _blocks_of.get(number, PackedInt32Array()) as PackedInt32Array:
		var row: PackedInt64Array = _rows[block]
		for at: int in range(row.size() - 3, -1, -3):
			if row[at + 2] == number:
				row.remove_at(at + 2)
				row.remove_at(at + 1)
				row.remove_at(at)
		_rows[block] = row
	_blocks_of.erase(number)


## Whether a trip comes closer than `apart` milliseconds to anybody else's entries.
func clashes(number: int, trip: GroundTrip, now: int, apart: int) -> bool:
	var own: PackedInt32Array = trip.path.own
	var own_from: PackedFloat64Array = trip.path.own_from
	var own_until: PackedFloat64Array = trip.path.own_until
	for index: int in own.size():
		var row: PackedInt64Array = _rows[own[index]]
		if row.is_empty() or row.size() == 3 and row[2] == number:
			continue
		var from: int = trip.takes(own_from[index], now)
		var until: int = trip.leaves(own_until[index])
		for at: int in range(0, row.size(), 3):
			if row[at + 2] != number and from < row[at + 1] + apart and until + apart > row[at]:
				return true
	return false


## Who comes first where this trip crosses the way of others after so many metres: the number of the first one that it would meet, 0 if none.
func who_is_ahead(number: int, trip: GroundTrip, metres: float, now: int, apart: int) -> int:
	var path: TaxiPath = trip.path
	var ahead: int = 0
	var nearest: float = INF
	for index: int in path.own.size():
		if path.own_from[index] < metres or path.own_from[index] >= nearest:
			continue
		var row: PackedInt64Array = _rows[path.own[index]]
		var from: int = trip.takes(path.own_from[index], now)
		var until: int = trip.leaves(path.own_until[index])
		for at: int in range(0, row.size(), 3):
			if row[at + 2] != number and from < row[at + 1] + apart and until + apart > row[at]:
				ahead = row[at + 2]
				nearest = path.own_from[index]
	return ahead


func save_state() -> Dictionary:
	var rows: Dictionary = {}
	for block: int in _rows.size():
		if not _rows[block].is_empty():
			rows[block] = _rows[block]
	return {"rows": rows, "blocks_of": _blocks_of}


func load_state(state: Dictionary) -> void:
	for block: int in _rows.size():
		_rows[block] = PackedInt64Array((state["rows"] as Dictionary).get(block, PackedInt64Array()))
	_blocks_of.clear()
	_blocks_of.assign(state["blocks_of"] as Dictionary)


func _add(block: int, from: int, until: int, number: int, now: int) -> void:
	var row: PackedInt64Array = _rows[block]
	for at: int in range(row.size() - 3, -1, -3):
		if row[at + 1] < now:
			row.remove_at(at + 2)
			row.remove_at(at + 1)
			row.remove_at(at)
	row.append(from)
	row.append(until)
	row.append(number)
	_rows[block] = row
