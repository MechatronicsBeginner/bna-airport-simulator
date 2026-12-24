shader_type spatial;
render_mode cull_disabled;
// One lamp of the approach lights. INSTANCE_CUSTOM.x is the place of a flasher in the running order.

uniform vec3 colour : source_color = vec3(1.0);
uniform float brightness = 1.0;
uniform float flashes = 0.0; // a second, 0 burns steadily
uniform float strength = 26.0; // times the brightness of white paper in daylight

varying float glass;
varying float power;

void vertex() {
	glass = UV.x;
	power = 1.0;
	if (flashes > 0.0) {
		// the outermost lamp flashes first and the light runs towards the runway
		float turn = fract(TIME * flashes + INSTANCE_CUSTOM.x / 30.0);
		power = turn < 0.05 ? 5.0 : 0.0;
	}
}

void fragment() {
	float lens = clamp(glass, 0.0, 1.0); // see big.gdshader
	ALBEDO = mix(vec3(0.10), vec3(0.55), lens);
	ROUGHNESS = mix(0.6, 0.15, lens);
	// the beam is narrow, so a lamp looks dim from the side
	float ahead = clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	EMISSION = colour * lens * brightness * power * strength * pow(ahead, 6.0);
}
