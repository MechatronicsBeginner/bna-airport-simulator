shader_type spatial;
render_mode world_vertex_coords;
// Cast concrete, road surface and steel of bridges, tunnels and blast deflectors.
// UV.x: how much daylight reaches this place, or the metres across the ribs. UV.y: 0 concrete, 1 asphalt, 2 white paint, 3 yellow paint, 4 worn road, 5 roofing felt,
// 6 lamp, 7 ribbed galvanised steel, 8 plain galvanised steel.

uniform sampler2D grain : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
global uniform float ground_wetness; // 0 dry, 1 after rain

const vec3 COLOURS[9] = vec3[9](vec3(0.40, 0.39, 0.36), vec3(0.085, 0.085, 0.088), vec3(0.70, 0.70, 0.68), vec3(0.62, 0.42, 0.06), vec3(0.24, 0.235, 0.22),
		vec3(0.045, 0.045, 0.047), vec3(0.8), vec3(0.27, 0.275, 0.28), vec3(0.24, 0.245, 0.25));
const float RIB = 0.33; // metres from rib to rib

varying vec3 spot;
varying vec3 facing;

void vertex() {
	spot = VERTEX;
	facing = NORMAL;
}

void fragment() {
	int kind = int(UV.y + 0.5);
	float light = kind == 7 ? 1.0 : UV.x;
	vec3 side = abs(normalize(facing));
	vec2 place = side.y > 0.7 ? spot.xz : (side.x > side.z ? spot.zy : spot.xy);
	vec3 middle = textureLod(grain, vec2(0.5), 20.0).rgb;
	float close = dot(texture(grain, place / 2.7).rgb / middle, vec3(0.333));
	float wide = dot(texture(grain, place / 19.0).rgb / middle, vec3(0.333));
	float streaks = side.y > 0.7 ? 1.0 : mix(0.72, 1.06, dot(texture(grain, vec2(place.x / 7.0, 0.35 + place.y / 90.0)).rgb / middle, vec3(0.333)));
	bool steel = kind >= 7;
	ALBEDO = COLOURS[kind] * mix(1.0, close, steel ? 0.25 : 0.8) * mix(1.0, wide, steel ? 0.35 : 0.6) * streaks * light;
	ROUGHNESS = steel ? 0.5 : 0.88;
	METALLIC = steel ? 0.35 : 0.0;
	SPECULAR = (steel ? 0.5 : 0.25) * min(light, 1.0);
	if (!steel && kind != 6) {
		// rain reaches what lies flat under the open sky and runs down the upper part of walls
		float soaked = ground_wetness * smoothstep(0.6, 0.95, light) * (side.y > 0.7 ? 1.0 : 0.45);
		ALBEDO *= mix(1.0, 0.55, soaked);
		ROUGHNESS = mix(ROUGHNESS, 0.36, soaked);
	}
	if (kind == 7) {
		vec2 along = normalize(vec2(-facing.z, facing.x) + vec2(1e-5, 0.0));
		float turn = UV.x / RIB * TAU;
		float sharp = 1.0 - smoothstep(0.25, 1.0, fwidth(turn) / PI);
		vec3 bent = normalize(facing + vec3(along.x, 0.0, along.y) * sin(turn) * 0.75 * sharp);
		NORMAL = normalize((VIEW_MATRIX * vec4(FRONT_FACING ? bent : -bent, 0.0)).xyz);
		ALBEDO *= mix(0.9, 0.82 + 0.26 * smoothstep(-0.6, 0.6, cos(turn)), sharp);
	}
	EMISSION = kind == 6 ? vec3(1.0, 0.86, 0.62) * 3.0 : vec3(0.0);
}
