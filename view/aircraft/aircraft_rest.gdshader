shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
// All unpainted parts of an aircraft that is far away, in one surface. Each corner has the colour of its part, and as alpha its share of bare metal.

const float DULL = 0.5;
const float BRIGHT = 0.3;

void fragment() {
	// kept as a screen colour, because eight bits are too few for dark rubber in linear light
	ALBEDO = pow(COLOR.rgb, vec3(2.2));
	METALLIC = COLOR.a;
	ROUGHNESS = mix(DULL, BRIGHT, COLOR.a);
}
