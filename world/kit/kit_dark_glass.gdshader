shader_type spatial;
// Car windows from so far away that nobody sees through them.

void fragment() {
	ALBEDO = vec3(0.014, 0.018, 0.020);
	ROUGHNESS = 0.08;
	SPECULAR = 0.6;
}
