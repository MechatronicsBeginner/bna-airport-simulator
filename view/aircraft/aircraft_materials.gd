class_name AircraftMaterials
extends RefCounted
## The surfaces every aircraft shares, by the names used in the model files.

const PAINT: Shader = preload("res://view/aircraft/aircraft_paint.gdshader")
## name: colour, roughness, metal
const PLAIN: Dictionary[String, Array] = {
	"body_plain": [Color(0.79, 0.80, 0.81), 0.25, 0.0],
	"belly": [Color("0c1b42"), 0.25, 0.0],
	"white": [Color(0.80, 0.81, 0.82), 0.30, 0.0],
	"bare": [Color(0.76, 0.77, 0.78), 0.30, 0.95],
	"lip": [Color(0.88, 0.88, 0.89), 0.13, 1.0],
	"primer": [Color(0.27, 0.29, 0.27), 0.65, 0.0],
	"strut": [Color(0.70, 0.71, 0.72), 0.34, 0.1],
	"chrome": [Color(0.90, 0.90, 0.91), 0.06, 1.0],
	"steel": [Color(0.42, 0.40, 0.38), 0.38, 0.9],
	"soot": [Color(0.035, 0.034, 0.033), 0.75, 0.0],
	"tyre": [Color(0.045, 0.045, 0.047), 0.80, 0.0],
	"hub": [Color(0.72, 0.73, 0.74), 0.36, 0.5],
	"blade": [Color(0.34, 0.34, 0.36), 0.28, 0.95],
	"liner": [Color(0.52, 0.53, 0.55), 0.50, 0.5],
	"lamp": [Color(0.90, 0.92, 0.95), 0.08, 0.3],
}


static func make(folder: String) -> Dictionary[String, Material]:
	var out: Dictionary[String, Material] = {}
	var ripple: NoiseTexture2D = NoiseTexture2D.new()
	var noise: FastNoiseLite = FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = 0.012
	noise.fractal_octaves = 2
	ripple.noise = noise
	ripple.seamless = true
	ripple.as_normal_map = true
	ripple.bump_strength = 6.0
	ripple.generate_mipmaps = true
	ripple.width = 512
	ripple.height = 512
	for name: String in ["body", "tail", "pod", "wing"]:
		var paint: ShaderMaterial = ShaderMaterial.new()
		paint.shader = PAINT
		for map: String in ["color", "surface", "relief"]:
			paint.set_shader_parameter(map + "_map", load("%s/%s_%s.png" % [folder, name, map]))
		paint.set_shader_parameter("ripple_map", ripple)
		paint.set_shader_parameter("ripple_tiles", AircraftView.RIPPLE_TILES[name])
		out[name] = paint
	for name: String in PLAIN:
		var plain: StandardMaterial3D = StandardMaterial3D.new()
		plain.albedo_color = PLAIN[name][0]
		plain.roughness = float(PLAIN[name][1])
		plain.metallic = float(PLAIN[name][2])
		out[name] = plain
	var spinner: StandardMaterial3D = StandardMaterial3D.new()
	spinner.albedo_texture = load(folder + "/spinner_color.png")
	spinner.roughness = 0.35
	out["spinner"] = spinner
	out["blur"] = _blurred([0.30, 0.45, 0.80, 0.97, 1.0], [Color(0.10, 0.10, 0.11, 0.97), Color(0.15, 0.15, 0.16, 0.95),
			Color(0.19, 0.19, 0.20, 0.92), Color(0.16, 0.16, 0.17, 0.90), Color(0.05, 0.05, 0.05, 0.80)], 0.45, 0.6)
	# the white swirl smears into a grey ring
	out["spinner_blur"] = _blurred([0.0, 0.15, 0.45, 0.80, 1.0], [Color(0.06, 0.06, 0.065), Color(0.16, 0.16, 0.17),
			Color(0.30, 0.30, 0.31), Color(0.20, 0.20, 0.21), Color(0.08, 0.08, 0.085)], 0.4, 0.0)
	return out


## Colours by the distance from the hub, as a turning fan shows them.
static func _blurred(places: Array[float], colours: Array[Color], roughness: float, metal: float) -> StandardMaterial3D:
	var gradient: Gradient = Gradient.new()
	gradient.offsets = PackedFloat32Array(places)
	gradient.colors = PackedColorArray(colours)
	var picture: GradientTexture1D = GradientTexture1D.new()
	picture.gradient = gradient
	var out: StandardMaterial3D = StandardMaterial3D.new()
	out.albedo_texture = picture
	out.roughness = roughness
	out.metallic = metal
	if colours[0].a < 1.0:
		out.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	return out
