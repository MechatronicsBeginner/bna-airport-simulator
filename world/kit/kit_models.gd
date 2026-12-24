class_name KitModels
extends RefCounted
## The finished models from tools/workshop with their materials. Every model has its own wear map; patterns, dirt and labels are shared.

const FOLDER: String = "res://assets/kit/"

var _detail: TextureLayered = load(FOLDER + "detail.png")
var _grime: Texture2D = load(FOLDER + "grime.png")
var _label: ShaderMaterial = ShaderMaterial.new()
var _glass: ShaderMaterial = ShaderMaterial.new()
var _meshes: Dictionary[String, Mesh] = {}


func _init() -> void:
	_label.shader = preload("res://world/kit/kit_label.gdshader")
	_label.set_shader_parameter("sheet", load(FOLDER + "labels.png"))
	_label.set_shader_parameter("grime", _grime)
	_glass.shader = preload("res://world/kit/kit_glass.gdshader")
	_glass.set_shader_parameter("grime", _grime)


## Whether there is a finished model of that name.
static func has(model: String) -> bool:
	return ResourceLoader.exists(FOLDER + model + ".glb")


## The mesh of a model, ready to draw. Copies need custom data: paint in red, green and blue, age from 0 to 1 in alpha.
func mesh(model: String) -> Mesh:
	if _meshes.has(model):
		return _meshes[model]
	var scene: Node = (load(FOLDER + model + ".glb") as PackedScene).instantiate()
	var found: Mesh = (scene.find_children("*", "MeshInstance3D", true, false)[0] as MeshInstance3D).mesh
	scene.free()
	var body: ShaderMaterial = ShaderMaterial.new()
	body.shader = preload("res://world/kit/kit.gdshader")
	body.set_shader_parameter("wear_map", load(FOLDER + model + "_wear.png"))
	body.set_shader_parameter("detail", _detail)
	body.set_shader_parameter("grime", _grime)
	for surface: int in found.get_surface_count():
		var material: Material = body
		match found.surface_get_material(surface).resource_name:
			"label":
				material = _label
			"glass":
				material = _glass
		found.surface_set_material(surface, material)
	_meshes[model] = found
	return found
