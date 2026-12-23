class_name AircraftView
extends Node3D
## One aircraft on screen: its model, its paint and the parts that move.

const RIPPLE_TILES: Dictionary[String, Vector2] = {"body": Vector2(18.0, 6.0), "tail": Vector2(9.0, 9.0), "pod": Vector2(4.0, 5.0), "wing": Vector2(12.0, 12.0)}

var lights: AircraftLights

var _parts: Dictionary[StringName, Node3D] = {}
var _rest: Dictionary[StringName, Transform3D] = {}
var _joints: Dictionary = {}


## `folder` holds the model and its pictures, for example "res://assets/aircraft/b738".
static func create(folder: String) -> AircraftView:
	var view: AircraftView = AircraftView.new()
	var type: String = folder.get_file()
	var model: Node3D = (load(folder.path_join(type + ".glb")) as PackedScene).instantiate() as Node3D
	view.add_child(model)
	view._joints = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join(type + "_joints.json"))) as Dictionary
	var materials: Dictionary[String, Material] = AircraftMaterials.make(folder)
	for node: Node in model.find_children("*", "Node3D", true, false):
		view._parts[StringName(node.name)] = node as Node3D
		view._rest[StringName(node.name)] = (node as Node3D).transform
		var part: MeshInstance3D = node as MeshInstance3D
		if part != null:
			for surface: int in part.mesh.get_surface_count():
				var known: String = part.mesh.surface_get_material(surface).resource_name
				if materials.has(known):
					part.set_surface_override_material(surface, materials[known])
	view.lights = AircraftLights.new(type)
	view.add_child(view.lights)
	return view


## Moves one part. Slide and turn run from 0 (at rest) to 1 (fully out); some parts also turn the other way below 0.
func move(part: StringName, turn: float, slide: float = -1.0) -> void:
	var joint: Dictionary = _joints.get(String(part), {}) as Dictionary
	if joint.is_empty() or not _parts.has(part):
		return
	var a: Array = joint["axis"] as Array
	var d: Array = joint["slide"] as Array
	var axis: Vector3 = Vector3(float(a[0]), float(a[1]), float(a[2])).normalized()
	var offset: Vector3 = Vector3(float(d[0]), float(d[1]), float(d[2])) * (turn if slide < 0.0 else slide)
	var rest: Transform3D = _rest[part]
	_parts[part].transform = Transform3D(rest.basis * Basis(axis, deg_to_rad(float(joint["turn"]) * turn)), rest.origin + rest.basis * offset)


## Flaps in degrees on the lever, 0 to 40. The panels first travel back, then swing down.
func set_flaps(lever: float) -> void:
	var out: float = clampf(lever / 40.0, 0.0, 1.0)
	var back: float = 1.0 - pow(1.0 - out, 2.4)
	for side: String in ["l", "r"]:
		for name_end: String in ["in", "out"]:
			move(StringName("flap_%s_%s" % [side, name_end]), out, back)
			move(StringName("flap_%s_%s_aft" % [side, name_end]), smoothstep(0.1, 0.75, out), back)
		for number: int in [1, 2, 3]:
			move(StringName("track_%s%d" % [side, number]), out, back)
		var slats: float = clampf(lever / 5.0, 0.0, 1.0) * 0.6 + clampf((lever - 15.0) / 15.0, 0.0, 1.0) * 0.4
		for number: int in [1, 2, 3, 4]:
			move(StringName("slat_%s%d" % [side, number]), slats)
		for number: int in [1, 2]:
			move(StringName("krueger_%s%d" % [side, number]), clampf(lever, 0.0, 1.0))


func part(part_name: StringName) -> Node3D:
	return _parts.get(part_name)
