shader_type spatial;
render_mode cull_disabled;
// The fabric of a wind cone. It lies along +x from its mouth; UV.x runs from 0 at the mouth to 1 at the tail.

uniform float speed = 4.0; // metres a second
uniform float full_speed = 7.72; // 15 knots holds it straight out
uniform float length_of_cone = 3.7;

void vertex() {
	float filled = clamp(speed / full_speed, 0.0, 1.0);
	float along = UV.x;
	// in calm air it hangs from the hoop; a little wind lifts the mouth end first
	float droop = (1.0 - filled) * 1.45 * clamp(0.35 + along * 1.6, 0.0, 1.0);
	float x = VERTEX.x;
	float steps = 8.0;
	vec2 spine = vec2(0.0);
	for (float i = 0.0; i < steps; i += 1.0) {
		float s = (i + 0.5) / steps * along;
		float bend = (1.0 - filled) * 1.45 * clamp(0.35 + s * 1.6, 0.0, 1.0);
		spine += vec2(cos(bend), -sin(bend)) * x / steps;
	}
	vec2 up = vec2(sin(droop), cos(droop));
	float flutter = sin(TIME * (3.0 + speed * 0.5) - along * 5.0 + float(INSTANCE_ID)) * along * along * 0.16 * (0.3 + filled);
	VERTEX = vec3(spine + up * VERTEX.y, VERTEX.z + flutter);
	NORMAL = vec3(up * NORMAL.y + vec2(cos(droop), -sin(droop)) * NORMAL.x, NORMAL.z);
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.8;
	BACKLIGHT = COLOR.rgb * 0.3;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
