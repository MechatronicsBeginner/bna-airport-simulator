class_name KitModels
extends RefCounted
## The finished models from tools/workshop with their materials. Every model has its own wear map; patterns, dirt and labels are shared.

const FOLDER: String = "res://assets/kit/"
## Vehicles of the public roads: polished paint and darker windows.
const ROAD: PackedStringArray = ["saloon", "suv", "pickup", "van", "shuttle"]
const ROAD_TINT: float = 0.58

var _detail: TextureLayered = load(FOLDER + "detail.png")
var _grime: Texture2D = load(FOLDER + "grime.png")
var _label: ShaderMaterial = ShaderMaterial.new()
var _glass: ShaderMaterial = ShaderMaterial.new()
var _tinted: ShaderMaterial = ShaderMaterial.new()
var _window: ShaderMaterial = ShaderMaterial.new()
var _meshes: Dictionary[String, Mesh] = {}
var _rolling: Dictionary[String, ShaderMaterial] = {}
var _lifting: Dictionary[String, ShaderMaterial] = {}
var _shade: GroundShade = GroundShade.common()


func _init() -> void:
	_label.shader = preload("res://world/kit/kit_label.gdshader")
	_label.set_shader_parameter("sheet", load(FOLDER + "labels.png"))
	_label.set_shader_parameter("grime", _grime)
	_glass.shader = preload("res://world/kit/kit_glass.gdshader")
	_glass.set_shader_parameter("grime", _grime)
	_tinted.shader = _glass.shader
	_tinted.set_shader_parameter("grime", _grime)
	_tinted.set_shader_parameter("tint", ROAD_TINT)
	_window.shader = preload("res://world/kit/kit_window.gdshader")
	_window.set_shader_parameter("grime", _grime)
	_window.set_shader_parameter("crowd", preload("res://assets/people/crowd.png"))


## The clock of the people who walk about behind the windows, in seconds.
func set_now(now: float) -> void:
	_window.set_shader_parameter("now", now)


## Whether there is a finished model of that name.
static func has(model: String) -> bool:
	return ResourceLoader.exists(FOLDER + model + ".res")


## One copy of a model. `look` is its paint in red, green and blue, and in alpha its age from 0 to 1.
## Every copy is a node of its own, so that each gets the detail its own distance needs. Godot still draws equal ones together.
## One that `stands` on its zero point also shades the ground.
func copy(model: String, place: Transform3D, look: Color, stands: bool = true) -> MeshInstance3D:
	var drawing: MeshInstance3D = MeshInstance3D.new()
	drawing.mesh = mesh(model)
	drawing.transform = place
	drawing.set_instance_shader_parameter("look", look)
	if stands and _shade.has(model):
		drawing.add_child(_shade.under(model))
	return drawing


## One copy of a vehicle that drives. The instance parameter `rolling` turns its wheels: the metres they have rolled, and how far
## the front ones are turned to the left in radians. Vehicles that stand do without, because a mesh that changes costs more shadow time.
func driving(model: String, place: Transform3D, look: Color) -> MeshInstance3D:
	var drawing: MeshInstance3D = copy(model, place, look)
	roll(drawing, model, true)
	return drawing


## Lets the wheels of a copy turn from now on, or not any more.
func roll(drawing: MeshInstance3D, model: String, turns: bool) -> void:
	for surface: int in drawing.mesh.get_surface_count():
		if (drawing.mesh as ArrayMesh).surface_get_name(surface) == "body":
			drawing.set_surface_override_material(surface, _rolling_body(model) if turns else null)


## One copy of a catering truck that drives and raises its box: `rolling` as above, and `lifted` from 0 to 1.
func lifting(model: String, place: Transform3D, look: Color) -> MeshInstance3D:
	var drawing: MeshInstance3D = copy(model, place, look)
	if _lifting.is_empty():
		_lifting = {"body": _body(model, preload("res://world/kit/kit_rolling.gdshader")), "label": _label.duplicate(), "glass": _glass.duplicate()}
		for part: String in _lifting:
			_lifting[part].set_shader_parameter("lifts", true)
	for surface: int in drawing.mesh.get_surface_count():
		drawing.set_surface_override_material(surface, _lifting[(drawing.mesh as ArrayMesh).surface_get_name(surface)])
	return drawing


## Many copies of a small model that stand close together and look the same.
func cluster(model: String, places: Array[Transform3D], look: Color) -> MultiMeshInstance3D:
	var many: MultiMesh = MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_3D
	many.mesh = mesh(model)
	many.instance_count = places.size()
	for index: int in places.size():
		many.set_instance_transform(index, places[index])
	var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
	drawing.multimesh = many
	drawing.set_instance_shader_parameter("look", look)
	return drawing


## The mesh of a model, ready to draw.
func mesh(model: String) -> Mesh:
	if _meshes.has(model):
		return _meshes[model]
	var found: ArrayMesh = load(FOLDER + model + ".res") as ArrayMesh
	var body: ShaderMaterial = _body(model, preload("res://world/kit/kit.gdshader"))
	for surface: int in found.get_surface_count():
		var material: Material = body
		match found.surface_get_name(surface):
			"label":
				material = _label
			"glass":
				material = _tinted if ROAD.has(model) else _glass
			"window":
				material = _window
		found.surface_set_material(surface, material)
	_meshes[model] = found
	return found


## The mesh of a model for a MultiMesh far away, where the custom data holds the look of every copy. It has no labels, and its windows
## are dark. Its simpler versions follow the distance to the nearest copy.
func distant(model: String) -> Mesh:
	var found: ArrayMesh = ResourceLoader.load(FOLDER + model + ".res", "", ResourceLoader.CACHE_MODE_IGNORE) as ArrayMesh
	var windows: ShaderMaterial = ShaderMaterial.new()
	windows.shader = preload("res://world/kit/kit_dark_glass.gdshader")
	for surface: int in range(found.get_surface_count() - 1, -1, -1):
		match found.surface_get_name(surface):
			"label":
				found.surface_remove(surface)
			"glass":
				found.surface_set_material(surface, windows)
			_:
				found.surface_set_material(surface, _body(model, preload("res://world/kit/kit_many.gdshader")))
	return found


func _body(model: String, shader: Shader) -> ShaderMaterial:
	var body: ShaderMaterial = ShaderMaterial.new()
	body.shader = shader
	body.set_shader_parameter("wear_map", load(FOLDER + model + "_wear.png"))
	body.set_shader_parameter("detail", _detail)
	body.set_shader_parameter("grime", _grime)
	body.set_shader_parameter("polish", 1.0 if ROAD.has(model) else 0.0)
	return body


func _rolling_body(model: String) -> ShaderMaterial:
	if not _rolling.has(model):
		_rolling[model] = _body(model, preload("res://world/kit/kit_rolling.gdshader"))
	return _rolling[model]
