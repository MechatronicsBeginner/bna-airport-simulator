shader_type sky;
// A photographed sky, turned so that its sun stands where the simulation wants it.
// Below the horizon it shows an average ground colour, so bellies and wings pick up light and reflections from the grass.

uniform sampler2D photo : filter_linear, repeat_enable, hint_default_black;
uniform float turn = 0.0;
uniform float strength = 1.0;
uniform vec3 ground = vec3(0.10, 0.12, 0.06);
uniform vec3 haze = vec3(0.6, 0.7, 0.85);
uniform float haze_height = 0.06;

void sky() {
	vec2 uv = vec2(atan(EYEDIR.x, -EYEDIR.z) / TAU + 0.5 + turn, acos(clamp(EYEDIR.y, 0.002, 1.0)) / PI);
	vec3 above = textureLod(photo, uv, 0.0).rgb * strength;
	above = mix(above, haze, 0.55 * exp(-max(EYEDIR.y, 0.0) / haze_height));
	// seen directly, the far edge of the ground map must fade into haze; only reflections and ambient light see the grass
	vec3 below = AT_CUBEMAP_PASS ? ground : above;
	COLOR = mix(below, above, smoothstep(-0.012, 0.0, EYEDIR.y));
}
