class_name PavementView
extends Node3D
## Runways, taxiways and aprons with their paint, with the bridges and tunnels that take roads under them, and the jet blast deflectors.

const FOLDER: String = "res://assets/ground/"
const LANE_HEADING: float = 17.6515 # degrees; the lanes of the concrete on bridges, where the mesh does not count them
## Runways are arched and grooved, so of the rain that stands on an apron they keep this share.
const ON_RUNWAYS: float = 0.25
const PAINTS: Dictionary[String, Color] = {"white": Color(0.93, 0.93, 0.90), "yellow": Color(0.92, 0.72, 0.14), "red": Color(0.60, 0.07, 0.06),
	"black": Color(0.09, 0.09, 0.09), "green": Color(0.05, 0.40, 0.26)}


func _init() -> void:
	name = "Pavement"
	var surface: ShaderMaterial = ShaderMaterial.new()
	surface.shader = preload("res://world/terrain/pavement.gdshader")
	GroundPhoto.dress(surface)
	surface.set_shader_parameter("ground_map", load(FOLDER + "ground.png"))
	surface.set_shader_parameter("apron_wear", load(FOLDER + "apron_wear.png"))
	for kind: Array in [["asphalt", "asphalt_04"], ["concrete", "asphalt_06"]]:
		surface.set_shader_parameter(str(kind[0]), load(FOLDER + "%s_color.jpg" % kind[1]))
		surface.set_shader_parameter("%s_relief" % kind[0], load(FOLDER + "%s_relief.jpg" % kind[1]))
	var runway: ShaderMaterial = surface.duplicate() as ShaderMaterial
	runway.set_shader_parameter("standing", ON_RUNWAYS)
	_add("pavement.glb", {"pavement": surface, "runway": runway})
	var deck: ShaderMaterial = surface.duplicate() as ShaderMaterial
	deck.set_shader_parameter("lane_ahead", Vector2(sin(deg_to_rad(LANE_HEADING)), cos(deg_to_rad(LANE_HEADING))))
	var concrete: ShaderMaterial = ShaderMaterial.new()
	concrete.shader = preload("res://world/terrain/concrete.gdshader")
	concrete.set_shader_parameter("grain", load(FOLDER + "asphalt_06_color.jpg"))
	var wire: ShaderMaterial = ShaderMaterial.new()
	wire.shader = preload("res://world/terrain/fence.gdshader")
	for file: String in ["bridges", "tunnel", "deflectors"]:
		_add(file + ".glb", {"deck": deck, "concrete": concrete, "fence": wire}, true)
	var paints: Dictionary[String, Material] = {}
	var order: int = 0
	for paint: String in ["green", "black", "yellow", "red", "white"]:
		var material: ShaderMaterial = ShaderMaterial.new()
		material.shader = preload("res://world/terrain/marking.gdshader")
		GroundPhoto.dress(material)
		material.set_shader_parameter("paint", PAINTS[paint])
		# nearly all white paint lies on runways
		material.set_shader_parameter("standing", ON_RUNWAYS if paint == "white" else 1.0)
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
		part.layers |= GroundShade.GROUND_LAYER
		part.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_DOUBLE_SIDED if shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for index: int in part.mesh.get_surface_count():
			part.set_surface_override_material(index, materials[part.mesh.surface_get_material(index).resource_name])
