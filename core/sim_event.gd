class_name SimEvent
extends RefCounted
## One thing that happens at a moment. Data holds plain values only, so events can be saved.

var id: int
var time: int
var priority: int
var kind: StringName
var data: Dictionary


func _init(p_id: int, p_time: int, p_priority: int, p_kind: StringName, p_data: Dictionary) -> void:
	id = p_id
	time = p_time
	priority = p_priority
	kind = p_kind
	data = p_data
