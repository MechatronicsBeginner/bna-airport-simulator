class_name VehicleModels
extends RefCounted
## The meshes, material and paints that standing and moving vehicles share.

const MODEL: String = "res://assets/vehicles/vehicles.glb"
## Numbers of the colour column in assets/vehicles/places.tsv.
const PAINTS: Array[Color] = [
	Color(0.86, 0.87, 0.87), Color(0.05, 0.05, 0.06), Color(0.30, 0.32, 0.34), Color(0.62, 0.64, 0.66), Color(0.50, 0.05, 0.05),
	Color(0.07, 0.16, 0.38), Color(0.27, 0.17, 0.11), Color(0.93, 0.70, 0.06), Color(0.10, 0.28, 0.55), Color(0.78, 0.86, 0.10),
	Color(0.12, 0.32, 0.20),
]

var material: ShaderMaterial = ShaderMaterial.new()
var _meshes: Dictionary[String, Mesh] = {}


func _init() -> void:
	material.shader = preload("res://world/vehicles/vehicle.gdshader")
	var model: Node = (load(MODEL) as PackedScene).instantiate()
	for node: Node in model.find_children("*", "MeshInstance3D", true, false):
		_meshes[String(node.name)] = (node as MeshInstance3D).mesh
	model.free()


## The plain mesh for far away is asked for with `far`.
func mesh(vehicle: String, far: bool) -> Mesh:
	return _meshes.get(vehicle + ("_far" if far else ""))
