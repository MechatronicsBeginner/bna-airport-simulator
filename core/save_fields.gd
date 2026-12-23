class_name SaveFields
extends RefCounted
## Copies named variables out of an object and back, for saved games.
##
## A class lists the variables that make up its state in a constant called STATE. Everything else
## can be worked out again.


static func read(from: Object, names: PackedStringArray) -> Dictionary:
	var values: Dictionary = {}
	for name: String in names:
		values[name] = from.get(name)
	return values


static func write(to: Object, values: Dictionary) -> void:
	for name: String in values:
		to.set(name, values[name])
