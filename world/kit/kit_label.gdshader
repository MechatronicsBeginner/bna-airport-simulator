shader_type spatial;
render_mode depth_draw_opaque, cull_back;
// Printed labels lying on a finished model. UV2: place on the sheet. COLOR on a number label: how many versions the sheet holds,
// and how many points high each is there.

instance uniform vec4 look = vec4(0.8, 0.8, 0.8, 0.5);
uniform sampler2D sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable;

const float SHEET = 2048.0; // points along one side of the sheet

#include "lift.gdshaderinc"

varying vec2 place;
varying float age;

void vertex() {
	if (lifts) {
		lower_box(VERTEX, NORMAL);
	}
	float versions = round(COLOR.r * 255.0);
	place = UV2 + vec2(0.0, floor(fract(look.a * 7.31) * versions) * round(COLOR.g * 255.0) / SHEET);
	age = look.a;
}

void fragment() {
	vec4 print = texture(sheet, place);
	vec4 dirt = texture(grime, UV2 * 6.0);
	ALBEDO = mix(print.rgb, vec3(0.15, 0.13, 0.105), 0.10 + 0.30 * age * dirt.r);
	ROUGHNESS = 0.42 + 0.3 * dirt.r;
	// old print flakes off
	ALPHA = print.a * (1.0 - smoothstep(1.02 - 0.10 * age, 1.10 - 0.10 * age, dirt.g));
}
