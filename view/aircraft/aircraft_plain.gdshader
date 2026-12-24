shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
// One even surface on a wing: bare metal, primer, panels. The same look as the plain materials of the body, but it bends.

#include "bend.gdshaderinc"

uniform vec3 colour : source_color = vec3(0.8);
uniform float roughness : hint_range(0.0, 1.0) = 0.3;
uniform float metal : hint_range(0.0, 1.0) = 0.0;

void vertex() {
	bend_wing(MODEL_MATRIX, VERTEX, NORMAL, TANGENT, BINORMAL);
}

void fragment() {
	ALBEDO = colour;
	ROUGHNESS = roughness;
	METALLIC = metal;
}
