class_name WindConeView
extends Node3D
## The wind cones: an orange sock on a 5 m mast that turns, hangs and flutters with the wind.

const CLOTH: Color = Color(0.95, 0.30, 0.02)
const MAST: float = 5.0
const LONG: float = 3.7
const MOUTH: float = 0.45 # radius at the hoop
const TAIL: float = 0.22
const SIDES: int = 16
const PIECES: int = 12

var _cones: MultiMesh
var _places: Array[Vector3] = []
var _transforms: Array[Transform3D] = []
var _cloth: ShaderMaterial


## `heights` gives the ground at east and north.
func _init(heights: Callable) -> void:
	name = "WindCones"
	var masts: SurfaceTool = AidView.start()
	for row: Dictionary in AidView.load_aids():
		if str(row["kind"]) != "windcone":
			continue
		var frame: Transform3D = Transform3D(Basis.IDENTITY, AidView.ground_place(row, heights))
		AidView.box(masts, frame, Vector3(0.0, 0.02, 0.0), Vector3(1.4, 0.14, 1.4), AidView.CONCRETE)
		AidView.rod(masts, frame, Vector3.ZERO, Vector3(0.0, 1.0, 0.0), 0.09, AidView.YELLOW)
		AidView.rod(masts, frame, Vector3(0.0, 1.0, 0.0), Vector3(0.0, MAST - MOUTH, 0.0), 0.06, AidView.ORANGE)
		AidView.rod(masts, frame, Vector3(0.0, MAST - MOUTH, 0.0), Vector3(0.0, MAST + MOUTH + 0.3, 0.0), 0.025, AidView.STEEL)
		AidView.box(masts, frame, Vector3(0.0, MAST + MOUTH + 0.38, 0.0), Vector3(0.14, 0.14, 0.14), Color(0.65, 0.05, 0.03))
		_places.append(frame.origin + Vector3.UP * MAST)
	add_child(AidView.drawing(masts, AidView.paint()))
	_cones = MultiMesh.new()
	_cones.transform_format = MultiMesh.TRANSFORM_3D
	_cones.mesh = _sock()
	_cones.instance_count = _places.size()
	_cloth = AidView.lamp_material("res://world/airfield/wind_cone.gdshader")
	var shown: MultiMeshInstance3D = MultiMeshInstance3D.new()
	shown.multimesh = _cones
	shown.material_override = _cloth
	add_child(shown)
	set_wind(deg_to_rad(200.0), 4.0)


## `from_heading` is where the wind comes from, compass, in radians; `speed` in metres a second.
func set_wind(from_heading: float, speed: float) -> void:
	# the tail points downwind
	var yaw: float = atan2(-cos(from_heading), -sin(from_heading))
	_transforms.resize(_places.size())
	for index: int in _places.size():
		var placement: Transform3D = Transform3D(Basis(Vector3.UP, yaw), _places[index])
		_transforms[index] = placement
		_cones.set_instance_transform(index, placement)
	_cloth.set_shader_parameter("speed", speed)


## The placement handed to the sock MultiMesh for cone `index`, readable without a graphics device.
func cone_transform(index: int) -> Transform3D:
	return _transforms[index]


static func _sock() -> ArrayMesh:
	var tool: SurfaceTool = AidView.start()
	for piece: int in PIECES:
		for side: int in SIDES:
			for corner: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(1, 1), Vector2i(0, 0), Vector2i(1, 1), Vector2i(0, 1)]:
				var share: float = float(piece + corner.x) / PIECES
				var angle: float = TAU * float(side + corner.y) / SIDES
				var round_way: Vector3 = Vector3(0.0, cos(angle), sin(angle))
				tool.set_color(CLOTH)
				tool.set_uv(Vector2(share, 0.0))
				tool.set_normal(round_way)
				tool.add_vertex(Vector3(share * LONG, 0.0, 0.0) + round_way * lerpf(MOUTH, TAIL, share))
	return tool.commit()
