class_name RoadView
extends Node3D
## The roads around the airport with their paint and bridges, one mesh for each 500 m tile and material.

const FOLDER: String = "res://assets/roads/"
const GROUND: String = "res://assets/ground/"
## Metres from the camera to where paint is left out.
const PAINT_REACH: float = 1800.0
const KINDS: Dictionary[String, int] = {"motorway": 0, "main": 1, "lot": 2, "skirt": 3, "structure": 4, "white": 5, "yellow": 6}


func _init() -> void:
	name = "Roads"
	var materials: Dictionary[String, ShaderMaterial] = {}
	for kind: String in KINDS:
		var material: ShaderMaterial = ShaderMaterial.new()
		material.shader = preload("res://world/roads/road.gdshader")
		material.set_shader_parameter("kind", KINDS[kind])
		material.set_shader_parameter("photo_near", load(GROUND + "photo_near.jpg"))
		material.set_shader_parameter("photo_far", load(GROUND + "photo_far.jpg"))
		material.set_shader_parameter("broad", load(FOLDER + "road_colour.jpg"))
		material.set_shader_parameter("asphalt", load(GROUND + "asphalt_04_color.jpg"))
		material.set_shader_parameter("concrete", load(GROUND + "asphalt_06_color.jpg"))
		material.set_shader_parameter("paint_reach", PAINT_REACH)
		materials[kind] = material
	var model: Node3D = (load(FOLDER + "roads.glb") as PackedScene).instantiate() as Node3D
	add_child(model)
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var part: MeshInstance3D = node as MeshInstance3D
		var shadows: bool = part.name.begins_with("bridge")
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for index: int in part.mesh.get_surface_count():
			var kind: String = part.mesh.surface_get_material(index).resource_name
			part.set_surface_override_material(index, materials[kind])
			if kind == "white" or kind == "yellow":
				# the distance counts to the middle of a 500 m tile
				part.visibility_range_end = PAINT_REACH + 360.0
