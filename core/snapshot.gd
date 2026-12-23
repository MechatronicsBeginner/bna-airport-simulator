class_name Snapshot
extends RefCounted
## A read-only copy of the simulation at one moment. The view draws from the last two of these
## and never touches the simulation itself.

var time: int = 0
## One dictionary or typed object per module, stored under the module's id.
var parts: Dictionary[StringName, Variant] = {}
