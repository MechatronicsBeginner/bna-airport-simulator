shader_type spatial;
render_mode unshaded, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
// Keeps a lamp visible from kilometres away: a round spot around it, at most `pixels` wide on screen.

#include "res://world/airfield/lamp_colour.gdshaderinc"

uniform float pixels = 4.0;
uniform float strength = 2.2;

varying vec4 shown;

void vertex() {
	vec3 lamp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	shown = lamp_colour(lamp, CAMERA_POSITION_WORLD, UV2.x, UV2.y);
	vec4 seen = VIEW_MATRIX * vec4(lamp, 1.0);
	float pixel = max(-seen.z, 0.0) * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	seen.xy += UV * 0.5 * pixels * pixel;
	// towards the eye, so that the lamp's own housing does not hide it
	seen.xyz *= 1.0 - min(0.5 / max(length(seen.xyz), 1.0), 0.05);
	POSITION = PROJECTION_MATRIX * seen;
}

void fragment() {
	float round_spot = 1.0 - smoothstep(0.7, 1.05, length(UV));
	ALBEDO = shown.rgb * strength;
	ALPHA = round_spot * shown.a;
}
