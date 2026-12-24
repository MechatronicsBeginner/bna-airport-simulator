class_name HeatHaze
extends MeshInstance3D
## The shimmer behind one hot exhaust: an engine's core or the APU in the tail.

const EDDIES: int = 256
## Metres from the camera beyond which nobody can see it.
const REACH: float = 900.0
## How wide the space is that the plume may fill, as a share of its length.
const WIDTH: float = 0.16

## Off only for a test, see PictureTest.
static var shown: bool = true

static var _eddies: NoiseTexture2D

var _material: ShaderMaterial = ShaderMaterial.new()
var _flow: float = 0.0


## `nozzle` is the radius of the exhaust, `length` how far the shimmer reaches, both in metres. It lies along +z of this node.
func _init(nozzle: float, length: float) -> void:
	name = "Haze"
	var room: Vector3 = Vector3(nozzle * 2.0 + WIDTH * length, nozzle * 2.0 + WIDTH * length, length)
	var box: BoxMesh = BoxMesh.new()
	box.size = Vector3(room.x * 2.0, room.y * 2.0, room.z)
	# the box's middle is its own origin, and the plume starts at that of this node
	var shape: ArrayMesh = ArrayMesh.new()
	var tool: SurfaceTool = SurfaceTool.new()
	tool.append_from(box, 0, Transform3D(Basis.IDENTITY, Vector3(0.0, 0.0, length / 2.0)))
	tool.commit(shape)
	mesh = shape
	_material.shader = preload("res://view/effects/heat_haze.gdshader")
	# before lamps and smoke, which the picture behind the shimmer does not hold
	_material.render_priority = -10
	_material.set_shader_parameter("room", room)
	_material.set_shader_parameter("nozzle", nozzle)
	_material.set_shader_parameter("eddies", _shared_eddies())
	material_override = _material
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visibility_range_end = REACH
	visible = false


## `heat` is how much hotter than the air the gas is at the nozzle, in kelvin, and `speed` how fast its eddies travel, m/s.
## `drift` is where the wind blows it, in the axes of this node: metres for each square metre along the plume.
func burn(heat: float, speed: float, drift: Vector3, delta: float) -> void:
	visible = heat > 20.0 and shown
	if not visible:
		return
	_flow = fposmod(_flow + speed * delta, 1159.0) # both sizes of eddies fit into this many metres
	_material.set_shader_parameter("heat", heat)
	_material.set_shader_parameter("flow", _flow)
	_material.set_shader_parameter("drift", drift)


static func _shared_eddies() -> NoiseTexture2D:
	if _eddies == null:
		var noise: FastNoiseLite = FastNoiseLite.new()
		noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
		noise.frequency = 0.02
		noise.fractal_octaves = 4
		_eddies = NoiseTexture2D.new()
		_eddies.noise = noise
		_eddies.seamless = true
		_eddies.as_normal_map = true
		_eddies.bump_strength = 8.0
		_eddies.generate_mipmaps = true
		_eddies.width = EDDIES
		_eddies.height = EDDIES
	return _eddies
