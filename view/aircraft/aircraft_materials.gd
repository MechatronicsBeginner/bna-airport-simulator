class_name AircraftMaterials
extends RefCounted
## The surfaces every aircraft shares, by the names used in the model files.

const PAINT: Shader = preload("res://view/aircraft/aircraft_paint.gdshader")
const PLAIN_WING: Shader = preload("res://view/aircraft/aircraft_plain.gdshader")
const TYRE: Shader = preload("res://view/aircraft/tyre.gdshader")
const REST: Shader = preload("res://view/aircraft/aircraft_rest.gdshader")
const PAINTED: Array[String] = ["body", "tail", "pod", "wing"]
## Those whose picture an airline changes, and the plain ones that change with them.
const WORN: Array[String] = ["body", "tail", "pod"]
const WORN_PLAIN: Array[String] = ["belly", "body_plain"]
## The surfaces of the simple shape for far away, made by tools/hangar/far.gd. All that has neither a picture nor a colour of its airline is "rest".
const FAR: Array[String] = ["body", "tail", "pod", "wing", "belly", "rest"]
## The livery that the pictures beside the model show.
const OWN: String = "delta"
const LIVERIES: String = "res://data/liveries/%s.tsv"
## name: colour, roughness, metal
const PLAIN: Dictionary[String, Array] = {
	"body_plain": [Color(0.79, 0.80, 0.81), 0.25, 0.0],
	"belly": [Color("0c1b42"), 0.25, 0.0],
	"white": [Color(0.80, 0.81, 0.82), 0.30, 0.0],
	"bare": [Color(0.76, 0.77, 0.78), 0.30, 0.95],
	"lip": [Color(0.88, 0.88, 0.89), 0.13, 1.0],
	"primer": [Color(0.27, 0.29, 0.27), 0.65, 0.0],
	"panel": [Color(0.60, 0.61, 0.62), 0.45, 0.0],
	"recess": [Color(0.40, 0.41, 0.42), 0.55, 0.0],
	"well": [Color(0.40, 0.42, 0.38), 0.70, 0.0],
	"strut": [Color(0.74, 0.75, 0.76), 0.32, 0.0],
	"chrome": [Color(0.90, 0.90, 0.91), 0.06, 1.0],
	"steel": [Color(0.42, 0.40, 0.38), 0.38, 0.9],
	"soot": [Color(0.035, 0.034, 0.033), 0.75, 0.0],
	"rubber": [Color(0.045, 0.045, 0.047), 0.80, 0.0],
	"hub": [Color(0.72, 0.73, 0.74), 0.36, 0.5],
	"blade": [Color(0.34, 0.34, 0.36), 0.28, 0.95],
	"liner": [Color(0.52, 0.53, 0.55), 0.50, 0.5],
	"lamp": [Color(0.90, 0.92, 0.95), 0.08, 0.3],
}


## `well` holds the outline of the wheel wells from the joints file, empty for an aircraft without them.
static func make(folder: String, well: Dictionary) -> Dictionary[String, Material]:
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
	for name: String in PAINTED:
		var paint: ShaderMaterial = ShaderMaterial.new()
		paint.shader = PAINT
		for map: String in ["color", "surface", "relief"]:
			paint.set_shader_parameter(map + "_map", load("%s/%s_%s.png" % [folder, name, map]))
		paint.set_shader_parameter("ripple_map", ripple)
		paint.set_shader_parameter("ripple_tiles", AircraftView.RIPPLE_TILES[name])
		if not well.is_empty():
			for shape: String in ["pit", "slot"]:
				var three: Array = well[shape] as Array
				paint.set_shader_parameter(shape, Vector3(float(three[0]), float(three[1]), float(three[2])))
			for line: String in ["slot_wide", "whole_above"]:
				# inside the wing the body's own skin may be cut higher up than the skin of the wing
				var own: String = "%s_%s" % [name, line]
				var two: Array = well[own if well.has(own) else line] as Array
				paint.set_shader_parameter(line, Vector2(float(two[0]), float(two[1])))
		out[name] = paint
	var tyre: ShaderMaterial = ShaderMaterial.new()
	tyre.shader = TYRE
	out["tyre"] = tyre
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


## Every livery of a type with the colours of its plain parts: {livery: {part: colour}}.
static func liveries(type: String) -> Dictionary[String, Dictionary]:
	var out: Dictionary[String, Dictionary] = {}
	var errors: PackedStringArray = []
	var columns: Array[Tables.Column] = [Tables.text("livery")]
	for part: String in WORN_PLAIN:
		columns.append(Tables.text(part))
	for row: Dictionary in Tables.load_table(LIVERIES % type, columns, errors):
		out[str(row["livery"])] = {}
		for part: String in WORN_PLAIN:
			out[str(row["livery"])][part] = Color(str(row[part]))
	for error: String in errors:
		push_error(error)
	return out


## The pictures of one livery by part. Whoever keeps them saves the time of loading them again.
static func coat(folder: String, livery: String) -> Dictionary[String, Texture2D]:
	var out: Dictionary[String, Texture2D] = {}
	var from: String = folder if livery == OWN else folder.path_join("liveries").path_join(livery)
	for part: String in WORN:
		out[part] = load("%s/%s_color.png" % [from, part])
	return out


## What the simple shape for far away wears in one livery, in the order of FAR. All aircraft in these colours share it, so that the engine draws
## them together.
static func far(folder: String, pictures: Dictionary[String, Texture2D], colours: Dictionary) -> Array[Material]:
	var out: Array[Material] = []
	for name: String in FAR:
		if name in PAINTED:
			var paint: ShaderMaterial = ShaderMaterial.new()
			paint.shader = PAINT
			for map: String in ["color", "surface", "relief"]:
				paint.set_shader_parameter(map + "_map", load("%s/%s_%s.png" % [folder, name, map]))
			if pictures.has(name):
				paint.set_shader_parameter("color_map", pictures[name])
			paint.set_shader_parameter("ripple", 0.0)
			paint.set_shader_parameter("below", AircraftView.LIGHT_BELOW)
			out.append(paint)
		elif PLAIN.has(name):
			var plain: StandardMaterial3D = StandardMaterial3D.new()
			plain.albedo_color = colours.get(name, PLAIN[name][0])
			plain.roughness = float(PLAIN[name][1])
			plain.metallic = float(PLAIN[name][2])
			out.append(plain)
		else:
			var rest: ShaderMaterial = ShaderMaterial.new()
			rest.shader = REST
			out.append(rest)
	return out


## The colour of an unpainted surface, with its share of bare metal as alpha. Tyres and turning fans are dark.
static func plain_colour(name: String) -> Color:
	var row: Array = PLAIN[name if PLAIN.has(name) else "rubber"]
	return Color(row[0] as Color, float(row[2]))


## The materials of `all` that wings are made of, in copies that bend.
static func for_wings(all: Dictionary[String, Material], shape: WingShape) -> Dictionary[String, Material]:
	var out: Dictionary[String, Material] = {}
	for name: String in all:
		var bent: ShaderMaterial = null
		if name in PAINTED:
			bent = all[name].duplicate() as ShaderMaterial
		elif PLAIN.has(name):
			bent = ShaderMaterial.new()
			bent.shader = PLAIN_WING
			bent.set_shader_parameter("colour", PLAIN[name][0])
			bent.set_shader_parameter("roughness", float(PLAIN[name][1]))
			bent.set_shader_parameter("metal", float(PLAIN[name][2]))
		if bent != null:
			shape.dress(bent)
			out[name] = bent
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
