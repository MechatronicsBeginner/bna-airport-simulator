class_name RandomStreams
extends RefCounted
## Named random number streams, all grown from one seed.
##
## Each user of chance has its own stream, so a new feature never changes the numbers that an
## older one gets, and a saved game repeats exactly.

var master_seed: int
var _streams: Dictionary[StringName, RandomNumberGenerator] = {}


func _init(p_master_seed: int) -> void:
	master_seed = p_master_seed


func stream(name: StringName) -> RandomNumberGenerator:
	if not _streams.has(name):
		var generator := RandomNumberGenerator.new()
		generator.seed = _seed_for(name)
		_streams[name] = generator
	return _streams[name]


func save_state() -> Dictionary:
	var states: Dictionary = {}
	for name: StringName in _streams:
		states[String(name)] = [_streams[name].seed, _streams[name].state]
	return {"master_seed": master_seed, "streams": states}


func load_state(state: Dictionary) -> void:
	master_seed = state["master_seed"]
	_streams.clear()
	var states: Dictionary = state["streams"]
	for name: String in states:
		var generator := RandomNumberGenerator.new()
		generator.seed = states[name][0]
		generator.state = states[name][1]
		_streams[StringName(name)] = generator


## FNV-1a over the name. The engine's own hash may change between versions, which would change
## every saved game.
func _seed_for(name: StringName) -> int:
	var h: int = -3750763034362895579 ^ master_seed
	for byte: int in String(name).to_utf8_buffer():
		h = (h ^ byte) * 1099511628211
	return h
