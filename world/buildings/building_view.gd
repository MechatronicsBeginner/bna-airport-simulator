class_name BuildingView
extends Node3D
## Everything with a roof near the airport, with its jet bridges and apron light masts, and the terminal with its curbs, hotel and garages.

const MODEL: String = "res://assets/buildings/buildings.glb"
const TERMINAL: String = "res://assets/buildings/terminal.glb"
const PHOTO: String = "res://assets/ground/photo_near.jpg"
const KIT: String = "res://assets/kit/"
const GROUND: String = "res://assets/ground/"

var _big: ShaderMaterial = _material(preload("res://world/buildings/big.gdshader"))


func _init() -> void:
	name = "Buildings"
	var roofs: ShaderMaterial = _material(preload("res://world/buildings/roof.gdshader"))
	roofs.set_shader_parameter("photo", load(PHOTO))
	_show(MODEL, {
		"wall": _material(preload("res://world/buildings/facade.gdshader")),
		"roof": roofs,
		"metal": _material(preload("res://world/buildings/metal.gdshader")),
	})
	_big.set_shader_parameter("detail", load(KIT + "detail.png"))
	_big.set_shader_parameter("crowd", preload("res://assets/people/crowd.png"))
	_big.set_shader_parameter("rock", load(GROUND + "marble_cliff_03_color.jpg"))
	var glass: ShaderMaterial = _material(preload("res://world/kit/kit_glass.gdshader"))
	var label: ShaderMaterial = _material(preload("res://world/kit/kit_label.gdshader"))
	label.set_shader_parameter("sheet", preload("res://assets/buildings/signs.png"))
	for material: ShaderMaterial in [_big, glass, label]:
		material.set_shader_parameter("grime", load(KIT + "grime.png"))
	_show(TERMINAL, {"big": _big, "glass": glass, "label": label, "turf": _turf()})


## The clock of the people behind the glass of the new concourse, in seconds.
func set_now(now: float) -> void:
	_big.set_shader_parameter("now", now)


func _turf() -> ShaderMaterial:
	var turf: ShaderMaterial = _material(preload("res://world/terrain/turf.gdshader"))
	GroundPhoto.dress(turf)
	turf.set_shader_parameter("dry_grass", load(GROUND + "withered_grass_color.jpg"))
	turf.set_shader_parameter("dry_grass_relief", load(GROUND + "withered_grass_relief.jpg"))
	turf.set_shader_parameter("green_grass", load(GROUND + "grass_ground_color.jpg"))
	return turf


func _show(path: String, materials: Dictionary[String, ShaderMaterial]) -> void:
	var model: Node3D = (load(path) as PackedScene).instantiate() as Node3D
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
