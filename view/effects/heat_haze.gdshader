shader_type spatial;
render_mode unshaded, cull_front, depth_draw_never, depth_test_disabled, shadows_disabled, fog_disabled;
// Hot gas behind an engine or the APU. It is thinner than the air around it, so it bends light, and its eddies make everything
// behind it shimmer. The bend is a small angle: what stands close behind the gas hardly moves, what is far behind moves most.
//
// The plume lies along +z of its own node, in metres, and starts at the nozzle.

uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear;
uniform sampler2D depth : hint_depth_texture, repeat_disable, filter_nearest;
uniform sampler2D eddies : hint_normal, repeat_enable, filter_linear_mipmap;
uniform vec3 room = vec3(4.0, 4.0, 40.0); // half width, half height and length of the space it fills
uniform float nozzle = 0.36; // radius
uniform float heat = 400.0; // kelvin above the air around, at the nozzle
uniform float flow = 0.0; // metres that the eddies have travelled
uniform vec3 drift = vec3(0.0); // how wind and lift bend the plume away: metres for each square metre along it

uniform float strength = 170.0; // edges in the eddies are sharper than a smooth cloud; gives about 1.5 mrad across the nozzle

// a ray moves at most by this share of the picture's height. Seen along the plume, all the small bends add up and would tear edges apart.
uniform float farthest = 0.0022;
uniform float softness = 18.0; // eddies finer than this many pixels are averaged away: a bend that changes from pixel to pixel cuts edges into teeth

const float AIR = 290.0; // kelvin
const float BENDING = 2.9e-4; // how much more slowly light travels in cold air than in none
const float SPREAD = 0.10; // the plume widens by this for each metre
const float CORE = 10.0; // nozzle radii in which the middle stays hot
const float COOLING = 1.3; // how fast it cools after that: cold air from the fan and from around mixes in
const int STEPS = 12;
const vec2 SMALL = vec2(1.9, 1.3); // metres that the picture of the eddies covers along and across the plume
const vec2 LARGE = vec2(6.1, 4.3);

varying vec3 eye;
varying vec3 there;

void vertex() {
	there = VERTEX;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

float distance_at(vec2 uv, mat4 unproject) {
	vec4 place = unproject * vec4(uv * 2.0 - 1.0, textureLod(depth, uv, 0.0).r, 1.0);
	return place.w <= 0.0 ? 1.0e6 : length(place.xyz / place.w);
}

void fragment() {
	vec3 ray = normalize(there - eye);
	vec3 low = (vec3(-room.xy, 0.0) - eye) / ray;
	vec3 high = (room - eye) / ray;
	vec3 near_sides = min(low, high);
	float from = max(max(near_sides.x, near_sides.y), max(near_sides.z, 0.0));
	float solid = distance_at(SCREEN_UV, INV_PROJECTION_MATRIX);
	float to = min(length(there - eye), solid);
	if (to <= from) {
		discard;
	}
	float part = (to - from) / float(STEPS);
	vec2 angle = vec2(0.0);
	float all = 0.0;
	float middle = 0.0;
	// how many spots of the picture of the eddies, if that were one metre wide, `softness` pixels cover at a distance of one metre
	float finest = softness * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y) * float(textureSize(eddies, 0).x);
	for (int i = 0; i < STEPS; i++) {
		float far = from + part * (float(i) + 0.5);
		vec3 place = eye + ray * far;
		vec2 off = place.xy - drift.xy * place.z * place.z;
		float wide = nozzle * 0.9 + SPREAD * place.z;
		float hot = heat / pow(max(place.z / (CORE * nozzle), 1.0), COOLING) * exp(-dot(off, off) / (wide * wide));
		// the plume ends softly where the space for it ends
		hot *= smoothstep(room.z, room.z * 0.6, place.z);
		float thin = BENDING * hot / (AIR + hot);
		float along = place.z - flow;
		vec2 fine = vec2(along, off.x + 0.6 * off.y) / SMALL + vec2(0.0, 0.17 * float(i));
		vec2 broad = vec2(along, off.x - 0.5 * off.y) / LARGE + vec2(0.31, 0.11 * float(i));
		vec2 small = textureLod(eddies, fine, log2(max(finest * far / SMALL.y, 1.0))).rg * 2.0 - 1.0;
		vec2 large = textureLod(eddies, broad, log2(max(finest * far / LARGE.y, 1.0))).rg * 2.0 - 1.0;
		float weight = thin * part / wide;
		angle += mix(small, large, smoothstep(2.0, 25.0, place.z)) * weight;
		all += weight;
		middle += weight * far;
	}
	middle /= max(all, 1.0e-9);
	vec2 shift = angle * strength * vec2(abs(PROJECTION_MATRIX[0][0]), abs(PROJECTION_MATRIX[1][1])) * 0.5;
	float moved = length(shift * vec2(VIEWPORT_SIZE.x / VIEWPORT_SIZE.y, 1.0));
	shift *= farthest * tanh(moved / farthest) / max(moved, 1.0e-9);
	// what stands close behind the gas, like the tail that it comes from, hardly moves, however long the way through the gas is
	shift *= clamp((solid - middle) / solid, 0.0, 1.0);
	// three rays that bend a little differently, because the air also blurs
	vec3 seen = vec3(0.0);
	for (int i = 0; i < 3; i++) {
		vec2 uv = SCREEN_UV + shift * (0.6 + 0.4 * float(i));
		// never drag the aircraft in front into the shimmer, nor the blurred pixels along its edges
		if (min(distance_at(uv, INV_PROJECTION_MATRIX), distance_at(uv + shift, INV_PROJECTION_MATRIX)) < middle) {
			uv = SCREEN_UV;
		}
		seen += textureLod(screen, uv, 0.0).rgb / 3.0;
	}
	ALBEDO = seen;
	ALPHA = smoothstep(0.3e-6, 2.0e-6, all);
}
