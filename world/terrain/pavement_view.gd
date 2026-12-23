class_name PavementView
extends Node3D
## Runways, taxiways and aprons with their paint, and the bridges that carry them over a road.

const FOLDER: String = "res://assets/ground/"
const PAINTS: Dictionary[String, Color] = {"white": Color(0.93, 0.93, 0.90), "yellow": Color(0.92, 0.72, 0.14), "black": Color(0.09, 0.09, 0.09)}


func _init() -> void:
	name = "Pavement"
	var surface: ShaderMaterial = ShaderMaterial.new()
	surface.shader = preload("res://world/terrain/pavement.gdshader")
	surface.set_shader_parameter("photo_near", load(FOLDER + "photo_near.jpg"))
	surface.set_shader_parameter("photo_far", load(FOLDER + "photo_far.jpg"))
	for kind: Array in [["asphalt", "asphalt_04"], ["concrete", "asphalt_06"]]:
		surface.set_shader_parameter(str(kind[0]), load(FOLDER + "%s_color.jpg" % kind[1]))
		surface.set_shader_parameter("%s_relief" % kind[0], load(FOLDER + "%s_relief.jpg" % kind[1]))
	_add("pavement.glb", {"pavement": surface, "runway": surface})
	var concrete: ShaderMaterial = ShaderMaterial.new()
	concrete.shader = preload("res://world/terrain/concrete.gdshader")
	concrete.set_shader_parameter("grain", load(FOLDER + "asphalt_06_color.jpg"))
	_add("bridges.glb", {"deck": surface, "concrete": concrete}, true)
	var paints: Dictionary[String, Material] = {}
	var order: int = 0
	for paint: String in ["black", "yellow", "white"]:
		var material: ShaderMaterial = ShaderMaterial.new()
		material.shader = preload("res://world/terrain/marking.gdshader")
		material.set_shader_parameter("photo_near", load(FOLDER + "photo_near.jpg"))
		material.set_shader_parameter("photo_far", load(FOLDER + "photo_far.jpg"))
		material.set_shader_parameter("paint", PAINTS[paint])
		material.set_shader_parameter("wear", load(FOLDER + "concrete_floor_color.jpg"))
		material.render_priority = order
		order += 1
		paints[paint] = material
	_add("markings.glb", paints)


func _add(file: String, materials: Dictionary[String, Material], shadows: bool = false) -> void:
	var model: Node3D = (load(FOLDER + file) as PackedScene).instantiate() as Node3D
	add_child(model)
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var part: MeshInstance3D = node as MeshInstance3D
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for index: int in part.mesh.get_surface_count():
			part.set_surface_override_material(index, materials[part.mesh.surface_get_material(index).resource_name])
