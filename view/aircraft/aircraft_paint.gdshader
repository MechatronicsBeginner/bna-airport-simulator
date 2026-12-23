shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
// Painted and bare metal skin. The relief picture carries joints and windows; `ripple` adds the faint waves of real sheet metal,
// which show only in reflections.

uniform sampler2D color_map : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D surface_map : filter_linear_mipmap_anisotropic;
uniform sampler2D relief_map : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D ripple_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 ripple_tiles = vec2(12.0, 4.0);
uniform float ripple : hint_range(0.0, 1.0) = 0.10;
uniform float gloss : hint_range(0.2, 1.5) = 0.75;

void fragment() {
	vec4 paint = texture(color_map, UV);
	vec3 surface = texture(surface_map, UV).rgb;
	vec2 detail = texture(relief_map, UV).rg * 2.0 - 1.0;
	vec2 wave = (texture(ripple_map, UV * ripple_tiles).rg * 2.0 - 1.0) * ripple;
	float glass = 1.0 - smoothstep(0.05, 0.12, surface.g);
	vec2 slope = detail + wave * (1.0 - glass);
	NORMAL_MAP = vec3(slope * 0.5 + 0.5, 1.0);
	ALBEDO = paint.rgb;
	AO = surface.r;
	AO_LIGHT_AFFECT = 0.4;
	ROUGHNESS = clamp(surface.g * gloss, 0.03, 1.0);
	METALLIC = surface.b;
	SPECULAR = mix(0.5, 0.6, glass);
}
