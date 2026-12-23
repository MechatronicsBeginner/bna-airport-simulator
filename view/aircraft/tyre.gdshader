shader_type spatial;
// Rubber that gives way: where the tyre meets the ground it goes flat, and its sides bulge out.

uniform vec3 tread : source_color = vec3(0.262, 0.257, 0.250);
uniform vec3 side : source_color = vec3(0.175, 0.173, 0.175);
instance uniform float pressed = 0.0; // metres
instance uniform float radius = 0.565;
instance uniform float middle = 0.43; // metres from the middle of the axle to that of each tyre
instance uniform float half_width = 0.21;

varying float out_share;

void vertex() {
	out_share = length(VERTEX.yz) / radius;
	vec3 place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 hub = MODEL_MATRIX[3].xyz;
	float ground = hub.y - radius + pressed;
	float off = VERTEX.x - sign(VERTEX.x) * middle;
	// strongest at the bottom, gone a sixth of a turn away from it
	float near = smoothstep(0.55, 1.0, (hub.y - place.y) / radius) * smoothstep(0.55, 0.85, out_share);
	float share = off / half_width;
	place += normalize(MODEL_MATRIX[0].xyz) * sign(share) * share * share * near * pressed * 0.5;
	// the rubber leaves the ground in a soft curve
	float bend = max(pressed * 1.3, 0.001);
	float room = max(bend - abs(place.y - ground), 0.0);
	place.y = max(place.y, ground) + room * room / (4.0 * bend) - pressed * 0.017;
	POSITION = PROJECTION_MATRIX * (VIEW_MATRIX * vec4(place, 1.0));
	VERTEX = (inverse(MODEL_MATRIX) * vec4(place, 1.0)).xyz;
}

void fragment() {
	float worn = smoothstep(0.955, 0.985, out_share);
	ALBEDO = mix(side, tread, worn);
	ROUGHNESS = mix(0.62, 0.92, worn);
	SPECULAR = 0.35;
}
