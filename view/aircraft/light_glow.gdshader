shader_type spatial;
render_mode blend_add, unshaded, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
// A lamp seen from outside: bright inside its beam, a dim spot from the side. The sheet always faces the camera.

uniform vec3 light = vec3(1.0);
uniform float strength = 20.0;
uniform float beam = 0.9; // cosine of the angle where the beam has half its strength
uniform float size = 0.3; // metres across the lamp glass
uniform float pixel = 0.0005; // width of one pixel at one metre, so that far lamps stay visible

varying flat float seen;

void vertex() {
	vec3 middle = MODEL_MATRIX[3].xyz;
	vec3 to_eye = CAMERA_POSITION_WORLD - middle;
	float away = length(to_eye);
	to_eye /= away;
	float facing = dot(normalize(-MODEL_MATRIX[2].xyz), to_eye);
	float falloff = log(0.5) / log(max(beam, 0.05));
	seen = max(pow(max(facing, 0.0), falloff), 0.03 * step(-0.2, facing));
	float glare = 1.0 + 5.0 * sqrt(seen);
	float half_size = max(size * glare, 2.5 * pixel * away) * 0.5;
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), to_eye));
	vec3 up = cross(to_eye, right);
	vec3 place = middle + to_eye * min(0.35, away * 0.1) + (right * (UV.x - 0.5) + up * (0.5 - UV.y)) * 2.0 * half_size;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0));
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float core = exp(-r * r * 40.0);
	float halo = 0.06 * exp(-r * 5.0) * (1.0 - smoothstep(0.7, 1.0, r));
	ALBEDO = mix(light, vec3(1.0), core * 0.6) * strength * seen * (core + halo);
}
