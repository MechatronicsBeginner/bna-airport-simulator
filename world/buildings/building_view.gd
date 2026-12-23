class_name BuildingView
extends Node3D
## Everything with a roof near the airport, with its jet bridges and apron light masts.

const MODEL: String = "res://assets/buildings/buildings.glb"
const PHOTO: String = "res://assets/ground/photo_near.jpg"


func _init() -> void:
	name = "Buildings"
	var materials: Dictionary[String, ShaderMaterial] = {
		"wall": _material(preload("res://world/buildings/facade.gdshader")),
		"roof": _material(preload("res://world/buildings/roof.gdshader")),
		"metal": _material(preload("res://world/buildings/metal.gdshader")),
	}
	materials["roof"].set_shader_parameter("photo", load(PHOTO))
	var model: Node3D = (load(MODEL) as PackedScene).instantiate() as Node3D
	add_child(model)
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		var part: MeshInstance3D = node as MeshInstance3D
		# roofs and canopies are single sheets, so their shadows need both sides
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED
		for index: int in part.mesh.get_surface_count():
			part.set_surface_override_material(index, materials[part.mesh.surface_get_material(index).resource_name])


func _material(shader: Shader) -> ShaderMaterial:
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = shader
	return material
