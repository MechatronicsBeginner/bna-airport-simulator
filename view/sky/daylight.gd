class_name Daylight
extends Node3D
## Sky, sun and haze. The sky is a photograph, the sun a lamp with the strength and colour measured in that photograph.

const TABLE: String = "res://data/skies.tsv"
const FOLDER: String = "res://assets/sky/"
## The share of the light that the airfield throws back up: the mean of its concrete and its winter grass, as the ground is drawn.
const GROUND: Vector3 = Vector3(0.205, 0.20, 0.17)
## Metres from the camera to where each of the four shadow maps ends, for a camera on the ground and for one HIGH above it, which sees
## much more ground at once.
const SHADOWS_LOW: Vector4 = Vector4(26.0, 52.0, 130.0, 260.0)
const SHADOWS_HIGH: Vector4 = Vector4(110.0, 320.0, 900.0, 2400.0)
const LOW: float = 12.0
const HIGH: float = 300.0
## Shadows that change their size in every picture flicker, so the reach grows in this many steps.
const SHADOW_STEPS: float = 30.0

## The settings that the camera's picture depends on, open for scenes that need something else.
var environment: Environment = Environment.new()
var sun: DirectionalLight3D = DirectionalLight3D.new()


## `heading` is where the sun stands, in radians from north. `strength` is the exposure of the photograph.
## `mirrored` shows the photograph the other way round, which gives a second set of clouds for the same sun.
func _init(sky_name: String, heading: float, strength: float, mirrored: bool = false) -> void:
	name = "Daylight"
	var row: Dictionary = _find(sky_name)
	var column: float = float(row["sun_column"])
	var height: float = deg_to_rad(float(row["sun_height"]))
	var light: Vector3 = Vector3(float(row["sun_red"]), float(row["sun_green"]), float(row["sun_blue"]))
	var haze: Vector3 = Vector3(float(row["haze_red"]), float(row["haze_green"]), float(row["haze_blue"])) * strength
	var material: ShaderMaterial = ShaderMaterial.new()
	material.shader = preload("res://view/sky/photo_sky.gdshader")
	material.set_shader_parameter("photo", load(FOLDER + str(row["file"])))
	material.set_shader_parameter("sun_column", column / 360.0)
	material.set_shader_parameter("sun_heading", heading / TAU)
	material.set_shader_parameter("side", -1.0 if mirrored else 1.0)
	material.set_shader_parameter("strength", strength)
	material.set_shader_parameter("haze", haze)
	material.set_shader_parameter("lit_share", float(row["sky_share"]))
	var above: Vector3 = Vector3(float(row["sky_red"]), float(row["sky_green"]), float(row["sky_blue"]))
	material.set_shader_parameter("ground", GROUND * float(row["ground_tone"]) * (light / PI * sin(height) + above) * strength)
	var sky: Sky = Sky.new()
	sky.sky_material = material
	sky.radiance_size = Sky.RADIANCE_SIZE_512
	environment.background_mode = Environment.BG_SKY
	environment.sky = sky
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	environment.tonemap_exposure = 1.5
	environment.tonemap_agx_contrast = 1.45
	environment.tonemap_agx_white = 8.0
	environment.ssao_enabled = true
	environment.ssao_radius = 1.6
	environment.ssao_intensity = 2.2
	environment.glow_enabled = true
	environment.glow_intensity = 0.35
	environment.adjustment_enabled = true
	environment.adjustment_saturation = 1.1
	environment.fog_enabled = true
	environment.fog_mode = Environment.FOG_MODE_EXPONENTIAL
	environment.fog_light_color = Color(haze.x, haze.y, haze.z).linear_to_srgb()
	environment.fog_light_energy = 1.0
	environment.fog_sun_scatter = 0.05
	# contrast falls to 2% at 78 km in the clear air behind a cold front
	environment.fog_density = -log(0.02) / (float(row["sight"]) * 1000.0)
	environment.fog_sky_affect = 0.0
	var world: WorldEnvironment = WorldEnvironment.new()
	world.environment = environment
	add_child(world)
	var peak: float = maxf(light.x, maxf(light.y, light.z))
	sun.light_color = Color(light.x / peak, light.y / peak, light.z / peak).linear_to_srgb()
	sun.light_energy = peak / PI * strength
	# the sun is half a degree wide, which softens shadows with distance
	sun.light_angular_distance = float(row["lamp_size"])
	sun.light_specular = float(row["lamp_glint"])
	sun.shadow_enabled = true
	sun.directional_shadow_blend_splits = true
	follow(0.0)
	add_child(sun)
	var towards: Vector3 = Vector3(sin(heading) * cos(height), sin(height), -cos(heading) * cos(height))
	sun.look_at_from_position(towards * 100.0, Vector3.ZERO)


## Lets the shadows reach as far as a camera `height` metres above the ground needs them.
func follow(height: float) -> void:
	var share: float = roundf(clampf(inverse_lerp(LOW, HIGH, height), 0.0, 1.0) * SHADOW_STEPS) / SHADOW_STEPS
	var ends: Vector4 = SHADOWS_LOW.lerp(SHADOWS_HIGH, share)
	if is_equal_approx(sun.directional_shadow_max_distance, ends.w):
		return
	sun.directional_shadow_max_distance = ends.w
	sun.directional_shadow_split_1 = ends.x / ends.w
	sun.directional_shadow_split_2 = ends.y / ends.w
	sun.directional_shadow_split_3 = ends.z / ends.w


static func _find(sky_name: String) -> Dictionary:
	var columns: Array[Tables.Column] = [Tables.text("name"), Tables.text("file"), Tables.number("sun_column", "deg", 0.0, 360.0), Tables.number("sun_height", "deg", -5.0, 90.0)]
	columns.append_array([Tables.number("lamp_size", "deg", 0.0, 20.0), Tables.number("sight", "km", 0.1, 200.0)])
	for column: String in ["sun_red", "sun_green", "sun_blue", "haze_red", "haze_green", "haze_blue", "sky_red", "sky_green", "sky_blue", "lamp_glint", "sky_share", "ground_tone"]:
		columns.append(Tables.number(column, "", 0.0, 100.0))
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		if row["name"] == sky_name:
			return row
	push_error("No sky called %s. %s" % [sky_name, " ".join(errors)])
	return {}
