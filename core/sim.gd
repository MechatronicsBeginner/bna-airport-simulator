class_name Sim
extends RefCounted
## The whole game without pictures: time, waiting events, random numbers and the modules.

const SAVE_VERSION: int = 2

var now: int = 0
var random: RandomStreams
var command_log: Array[Command] = []

var _queue := EventQueue.new()
var _modules: Array[SimModule] = []
var _event_owner: Dictionary[StringName, SimModule] = {}
var _command_owner: Dictionary[StringName, SimModule] = {}


func _init(master_seed: int = 1) -> void:
	random = RandomStreams.new(master_seed)


func add_module(module: SimModule) -> void:
	assert(module.id() != &"", "A module needs a name")
	_modules.append(module)
	for kind: StringName in module.event_kinds():
		assert(not _event_owner.has(kind), "Two modules claim the event %s" % kind)
		_event_owner[kind] = module
	for type: StringName in module.command_types():
		assert(not _command_owner.has(type), "Two modules claim the command %s" % type)
		_command_owner[type] = module


func module(id: StringName) -> SimModule:
	for candidate: SimModule in _modules:
		if candidate.id() == id:
			return candidate
	return null


## Begins a new game. A loaded game must not call this.
func start() -> void:
	for each: SimModule in _modules:
		each.start(self)


func schedule(time: int, kind: StringName, data: Dictionary = {}, priority: int = 8) -> int:
	assert(time >= now, "An event cannot be scheduled in the past")
	assert(_event_owner.has(kind), "No module handles the event %s" % kind)
	return _queue.add(time, kind, data, priority)


func cancel(event_id: int) -> void:
	_queue.cancel(event_id)


## Carries out a player action now. Returns "" or the reason it was refused.
func submit(type: StringName, data: Dictionary = {}) -> String:
	if not _command_owner.has(type):
		return "Unknown command: %s" % type
	var command := Command.new(type, now, data)
	var refusal: String = _command_owner[type].apply(self, command)
	if refusal == "":
		command_log.append(command)
	return refusal


## Handles every event up to and including the given time. Returns how many there were.
func run_until(time: int) -> int:
	assert(time >= now, "Time only runs forward")
	var handled: int = 0
	while true:
		var next: int = _queue.next_time()
		if next < 0 or next > time:
			break
		var event: SimEvent = _queue.pop()
		now = event.time
		_event_owner[event.kind].handle(self, event)
		handled += 1
	now = time
	return handled


func next_event_time() -> int:
	return _queue.next_time()


func snapshot() -> Snapshot:
	var result := Snapshot.new()
	result.time = now
	for each: SimModule in _modules:
		each.publish(self, result)
	return result


## A copy of everything. The game may go on without changing it.
func save_state() -> Dictionary:
	var parts: Dictionary = {}
	for each: SimModule in _modules:
		parts[String(each.id())] = each.save_state()
	return {
		"version": SAVE_VERSION,
		"now": now,
		"random": random.save_state(),
		"queue": _queue.save_state(),
		"modules": parts,
	}.duplicate(true)


## Fills this game from a saved one. Add the modules first, and do not call start().
func load_state(state: Dictionary) -> void:
	now = state["now"]
	random.load_state(state["random"])
	_queue.load_state(state["queue"])
	var parts: Dictionary = state["modules"]
	for each: SimModule in _modules:
		if parts.has(String(each.id())):
			each.load_state(parts[String(each.id())])
