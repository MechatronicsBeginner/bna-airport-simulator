shader_type spatial;
render_mode world_vertex_coords;
// Cast concrete and road surface of bridges and tunnels.
// UV.x: how much daylight reaches this place. UV.y: 0 concrete, 1 asphalt, 2 white paint, 3 yellow paint, 4 worn road.

uniform sampler2D grain : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

const vec3 COLOURS[5] = vec3[5](vec3(0.40, 0.39, 0.36), vec3(0.085, 0.085, 0.088), vec3(0.70, 0.70, 0.68), vec3(0.62, 0.42, 0.06), vec3(0.24, 0.235, 0.22));

varying vec3 spot;
varying vec3 facing;

void vertex() {
	spot = VERTEX;
	facing = NORMAL;
}

void fragment() {
	int kind = int(UV.y + 0.5);
	vec3 side = abs(normalize(facing));
	vec2 place = side.y > 0.7 ? spot.xz : (side.x > side.z ? spot.zy : spot.xy);
	vec3 middle = textureLod(grain, vec2(0.5), 20.0).rgb;
	float close = dot(texture(grain, place / 2.7).rgb / middle, vec3(0.333));
	float wide = dot(texture(grain, place / 19.0).rgb / middle, vec3(0.333));
	float streaks = side.y > 0.7 ? 1.0 : mix(0.72, 1.06, dot(texture(grain, vec2(place.x / 7.0, 0.35 + place.y / 90.0)).rgb / middle, vec3(0.333)));
	ALBEDO = COLOURS[kind] * mix(1.0, close, 0.8) * mix(1.0, wide, 0.6) * streaks * UV.x;
	ROUGHNESS = 0.88;
	SPECULAR = 0.25 * UV.x;
}
