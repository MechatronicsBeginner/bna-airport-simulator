shader_type sky;
// A photographed sky, turned so that its sun stands where the simulation wants it.
// Below the horizon it shows the light that the ground throws back, so bellies and wings are lit from below.

uniform sampler2D photo : filter_linear, repeat_enable, hint_default_black;
uniform float sun_column = 0.5; // where the sun stands in the photo, 0 to 1 from its left edge
uniform float sun_heading = 0.5; // where the simulation wants it, 0 to 1 from north through east
uniform float side = 1.0; // -1 shows the photo mirrored
uniform float strength = 1.0;
uniform vec3 ground = vec3(0.2);
uniform vec3 haze = vec3(0.6, 0.7, 0.85);
uniform float haze_height = 0.025;
// Eyes and cameras take the blue of the skylight for grey. What lights the scene keeps this share of the photo's colour.
uniform float colour_of_light = 0.6;
// the part of the sky's light that the lamp does not stand for
uniform float lit_share = 1.0;
// a sun-lit cloud must look brighter than concrete; the lamp and the reflections keep the measured strength
uniform vec3 seen_directly = vec3(1.35, 1.38, 1.31);

void sky() {
	vec2 uv = vec2((atan(EYEDIR.x, -EYEDIR.z) / TAU - sun_heading) * side + sun_column, acos(clamp(EYEDIR.y, 0.002, 1.0)) / PI);
	vec3 above = textureLod(photo, uv, 0.0).rgb * strength;
	above = mix(above, haze, 0.6 * exp(-max(EYEDIR.y, 0.0) / haze_height));
	// seen directly, the far edge of the ground map must fade into haze; only reflections and ambient light see the ground
	vec3 below = AT_CUBEMAP_PASS ? ground : above;
	if (AT_CUBEMAP_PASS) {
		above = mix(vec3(dot(above, vec3(0.2126, 0.7152, 0.0722))), above, colour_of_light) * lit_share;
	}
	COLOR = mix(below, above, smoothstep(-0.012, 0.0, EYEDIR.y)) * (AT_CUBEMAP_PASS ? vec3(1.0) : seen_directly);
}
