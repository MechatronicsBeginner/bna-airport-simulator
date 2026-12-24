shader_type spatial;
render_mode cull_disabled;
// Hair and eyebrows: strands on thin sheets, cut out by the alpha of the picture.

#include "res://world/people/person.gdshaderinc"

void vertex() {
	move_corner(CUSTOM0, CUSTOM1, VERTEX, NORMAL);
}

void fragment() {
	vec4 picture = texture(sheet, UV);
	ALBEDO = min(hair * picture.rgb / MIDDLE, vec3(0.9));
	ALPHA = picture.a;
	ALPHA_SCISSOR_THRESHOLD = 0.35;
	ALPHA_ANTIALIASING_EDGE = 0.25;
	ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(sheet, 0));
	ROUGHNESS = 0.55;
	SPECULAR = 0.35;
	NORMAL = FRONT_FACING ? NORMAL : -NORMAL;
	AO = clamp(COLOR.r, 0.0, 1.0); // see big.gdshader
	AO_LIGHT_AFFECT = 0.4;
}
