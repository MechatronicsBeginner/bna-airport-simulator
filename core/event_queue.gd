class_name EventQueue
extends RefCounted
## Events in time order. Events at the same moment run by priority (0 first), then by id.
##
## The next event sits at the end of the arrays, so taking it is cheap, and the engine's own
## sorted search finds the place for a new one. That beats a heap written in GDScript.

const PRIORITIES: int = 16

var _keys: PackedInt64Array = []
var _events: Array[SimEvent] = []
var _cancelled: Dictionary[int, bool] = {}
var _next_id: int = 1


func size() -> int:
	return _events.size() - _cancelled.size()


func add(time: int, kind: StringName, data: Dictionary = {}, priority: int = 8) -> int:
	assert(priority >= 0 and priority < PRIORITIES)
	var event := SimEvent.new(_next_id, time, priority, kind, data)
	_next_id += 1
	_insert(event)
	return event.id


## Cancelling an event that already ran, or never existed, is a mistake in the caller.
func cancel(id: int) -> void:
	for event: SimEvent in _events:
		if event.id == id and not _cancelled.has(id):
			_cancelled[id] = true
			return
	push_error("Event %d is not waiting, so it cannot be cancelled" % id)


## Time of the next event, or -1 when nothing is waiting.
func next_time() -> int:
	_drop_cancelled()
	return -1 if _events.is_empty() else _events[-1].time


func pop() -> SimEvent:
	_drop_cancelled()
	if _events.is_empty():
		return null
	_keys.remove_at(_keys.size() - 1)
	return _events.pop_back()


func save_state() -> Dictionary:
	var rows: Array[Array] = []
	for event: SimEvent in _events:
		if not _cancelled.has(event.id):
			rows.append([event.id, event.time, event.priority, String(event.kind), event.data.duplicate(true)])
	return {"next_id": _next_id, "events": rows}


func load_state(state: Dictionary) -> void:
	_keys.clear()
	_events.clear()
	_cancelled.clear()
	_next_id = state["next_id"]
	for row: Array in state["events"]:
		var event := SimEvent.new(row[0], row[1], row[2], StringName(row[3] as String), (row[4] as Dictionary).duplicate(true))
		_keys.append(_key(event))
		_events.append(event)


func _insert(event: SimEvent) -> void:
	var key: int = _key(event)
	# "before" puts a later id further from the end, so it runs after equal events added earlier.
	var place: int = _keys.bsearch(key, true)
	_keys.insert(place, key)
	_events.insert(place, event)


func _key(event: SimEvent) -> int:
	return -(event.time * PRIORITIES + event.priority)


func _drop_cancelled() -> void:
	while not _events.is_empty() and _cancelled.has(_events[-1].id):
		_cancelled.erase(_events[-1].id)
		_events.pop_back()
		_keys.remove_at(_keys.size() - 1)
