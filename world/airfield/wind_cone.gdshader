shader_type spatial;
render_mode cull_disabled;
// The fabric of a wind cone. It lies along +x from its mouth; UV.x runs from 0 at the mouth to 1 at the tail.

uniform float speed = 4.0; // metres a second
uniform float full_speed = 7.72; // 15 knots holds it straight out
uniform float length_of_cone = 3.7;
uniform float swing_angle_light = 0.24; // radians, max side-to-side swing in light wind
uniform float swing_angle_strong = 0.06; // radians, max side-to-side swing in strong wind
uniform float swing_rate_light = 0.45; // radians a second, swing pace in light wind
uniform float swing_rate_strong = 1.4; // radians a second, swing pace in strong wind
uniform float swing_phase_step = 1.7; // radians, phase offset between cones
uniform float calm_fade_speed = 1.5; // metres a second, swing and flutter fade to zero below this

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
	float moving = clamp(speed / calm_fade_speed, 0.0, 1.0);
	float flutter = sin(TIME * (3.0 + speed * 0.5) - along * 5.0 + float(INSTANCE_ID)) * along * along * 0.16 * (0.3 + filled) * moving;
	vec3 bent = vec3(spine + up * VERTEX.y, VERTEX.z + flutter);
	vec3 bent_normal = vec3(up * NORMAL.y + vec2(cos(droop), -sin(droop)) * NORMAL.x, NORMAL.z);
	// pivot gently around the mast swivel: slower and wider in light wind, faster and tighter in strong wind
	float swing_rate = mix(swing_rate_light, swing_rate_strong, filled);
	float swing_angle = mix(swing_angle_light, swing_angle_strong, filled);
	float swing = sin(TIME * swing_rate + float(INSTANCE_ID) * swing_phase_step) * swing_angle * moving;
	float cs = cos(swing);
	float sn = sin(swing);
	VERTEX = vec3(bent.x * cs - bent.z * sn, bent.y, bent.x * sn + bent.z * cs);
	NORMAL = vec3(bent_normal.x * cs - bent_normal.z * sn, bent_normal.y, bent_normal.x * sn + bent_normal.z * cs);
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.8;
	BACKLIGHT = COLOR.rgb * 0.3;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
}
