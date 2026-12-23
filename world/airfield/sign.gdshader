shader_type spatial;
// The face of an airfield sign, lit a little from inside at any time of day.

uniform sampler2D atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float glow = 0.22; // times the brightness of white paper in daylight

void fragment() {
	vec3 face = texture(atlas, UV).rgb;
	ALBEDO = face;
	ROUGHNESS = 0.45;
	SPECULAR = 0.25;
	EMISSION = face * glow;
}
