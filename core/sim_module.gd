class_name SimModule
extends RefCounted
## Base for the parts of the simulation (flight, runways, gates, airlines and so on).
##
## A module changes only its own state. It reaches the others by scheduling events. The Sim is
## passed into every call instead of stored, so no two objects keep each other alive.


## A short, fixed name. Saved games use it, so never rename one without a save upgrade.
func id() -> StringName:
	return &""


func event_kinds() -> Array[StringName]:
	return []


func command_types() -> Array[StringName]:
	return []


## Runs once for a new game, never for a loaded one.
func start(_sim: Sim) -> void:
	pass


func handle(_sim: Sim, _event: SimEvent) -> void:
	pass


## Returns "" when the command was carried out, or a sentence the player can read.
func apply(_sim: Sim, _command: Command) -> String:
	return ""


func save_state() -> Dictionary:
	return {}


func load_state(_state: Dictionary) -> void:
	pass


## Adds this module's part of the picture. Only plain values and copies may go in.
func publish(_sim: Sim, _snapshot: Snapshot) -> void:
	pass
