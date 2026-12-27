shader_type spatial;
render_mode blend_mix, depth_draw_never, cull_back;
// Windows of finished models: a dark tint with the sky in it, and dust that the wipers leave.

instance uniform vec4 look = vec4(0.8, 0.8, 0.8, 0.5);
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float tint = 0.24; // the share of light that the pane swallows

#include "lift.gdshaderinc"

varying float age;

void vertex() {
	if (lifts) {
		lower_box(VERTEX, NORMAL);
	}
	age = look.a;
}

void fragment() {
	vec4 dirt = texture(grime, UV2 / 1.3);
	float film = 0.02 + 0.10 * dirt.r * (0.3 + age);
	ALBEDO = mix(vec3(0.012, 0.018, 0.017), vec3(0.30, 0.28, 0.25), film * 0.6);
	ROUGHNESS = 0.05 + 0.10 * dirt.r;
	SPECULAR = 0.6;
	float grazing = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);
	ALPHA = clamp(tint + film + 0.6 * grazing, 0.0, 1.0);
}
