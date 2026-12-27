shader_type spatial;
render_mode blend_add, unshaded, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;
// The light of a turning lamp around its glass: a flash whenever its beam comes past the eye. The beam leaves along -z of the node, which the view
// turns. The sheet always faces the camera and stands a little nearer to it, so that the lamp does not hide it.

uniform vec3 light : source_color = vec3(1.0, 0.5, 0.05);
uniform float strength = 7.0;
uniform float beam = 0.8; // cosine of the angle where the beam has half its strength
uniform float size = 0.2; // metres across the glass
uniform float pixel = 0.0005; // width of one pixel at one metre, so that far lamps stay visible
const float AROUND = 0.12; // the share of the light that is seen from all sides
const float HALO = 7.0; // width of the sheet, in widths of the glass

varying flat float seen;

void vertex() {
	vec3 middle = MODEL_MATRIX[3].xyz;
	vec3 to_eye = CAMERA_POSITION_WORLD - middle;
	float away = length(to_eye);
	to_eye /= away;
	float facing = dot(normalize(-MODEL_MATRIX[2].xz), normalize(to_eye.xz + vec2(1e-5)));
	seen = AROUND + pow(max(facing, 0.0), log(0.5) / log(beam));
	float half_size = max(size * HALO, 6.0 * pixel * away) * 0.5;
	vec3 right = normalize(cross(vec3(0.0, 1.0, 0.0), to_eye));
	vec3 up = cross(to_eye, right);
	vec3 place = middle + to_eye * min(0.25, away * 0.1) + (right * (UV.x - 0.5) + up * (0.5 - UV.y)) * 2.0 * half_size;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0));
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	float core = exp(-r * r * 60.0);
	float halo = 0.05 * exp(-r * 4.5) * (1.0 - smoothstep(0.6, 1.0, r));
	ALBEDO = mix(light, vec3(1.0), core * 0.35) * strength * seen * (core + halo);
}
