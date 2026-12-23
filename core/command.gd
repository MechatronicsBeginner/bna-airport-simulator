class_name Command
extends RefCounted
## One player action. Screens, automated players and tests all act by sending commands.

var type: StringName
var time: int
var data: Dictionary


func _init(p_type: StringName, p_time: int, p_data: Dictionary) -> void:
	type = p_type
	time = p_time
	data = p_data
