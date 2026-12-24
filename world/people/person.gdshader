shader_type spatial;
// Skin, clothes and gear of a person.

#include "res://world/people/person.gdshaderinc"

varying flat int kind;

void vertex() {
	kind = int(COLOR.a * 255.0);
	move_corner(CUSTOM0, CUSTOM1, VERTEX, NORMAL);
}

void fragment() {
	vec4 picture = texture(sheet, UV);
	// the lowest alpha on the sheet means that a spot keeps its own colour
	picture.a = clamp((picture.a - LOWEST) / (1.0 - LOWEST), 0.0, 1.0);
	vec3 colour = picture.rgb;
	vec3 grey = picture.rgb / MIDDLE;
	float rough = 0.92;
	float shine = 0.25;
	if (kind == SKIN) {
		colour *= vec3(0.86, 0.80, 0.77);
		rough = 0.52;
		shine = 0.35;
	} else if (kind == TOP) {
		colour = mix(picture.rgb, top * grey, picture.a);
	} else if (kind == BOTTOM) {
		colour = mix(picture.rgb, bottom * grey, picture.a);
	} else if (kind == ACCENT) {
		colour = mix(picture.rgb, accent * grey, picture.a);
		rough = mix(0.45, 0.8, picture.a);
	} else if (kind == PLAIN) {
		rough = 0.6;
		shine = 0.4;
	} else if (kind == RED) {
		colour = vec3(0.52, 0.018, 0.012);
		rough = 0.4;
		shine = 0.5;
	} else if (kind == BLACK) {
		colour = vec3(0.016);
		rough = 0.62;
		shine = 0.4;
	} else if (kind == KNIT) {
		colour = extra * grey;
		rough = 1.0;
	} else if (kind == EYE) {
		rough = 0.08;
		shine = 0.5;
	} else if (kind == CASE) {
		colour = extra;
		rough = 0.45;
		shine = 0.5;
	} else if (kind == SCALP) {
		colour = hair * 0.45;
	}
	ALBEDO = min(colour, vec3(0.95));
	ROUGHNESS = rough;
	SPECULAR = shine;
	AO = clamp(COLOR.r, 0.0, 1.0); // see big.gdshader
	AO_LIGHT_AFFECT = 0.25;
}
