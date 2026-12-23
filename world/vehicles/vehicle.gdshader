shader_type spatial;
// One material for every vehicle. The alpha of a corner colour says what the surface is,
// and the copy's custom data holds the paint of this one.

varying vec3 paint;

void vertex() {
	paint = INSTANCE_CUSTOM.rgb;
}

void fragment() {
	vec3 colour = pow(COLOR.rgb, vec3(2.2));
	ROUGHNESS = 0.55;
	SPECULAR = 0.5;
	if (COLOR.a < 0.4) {
		EMISSION = colour * 0.25;
		ROUGHNESS = 0.15;
	} else if (COLOR.a < 0.6) {
		ROUGHNESS = 0.06;
		METALLIC = 0.35;
		colour = colour * 1.6;
	} else if (COLOR.a < 0.9) {
		vec3 own = pow(paint, vec3(2.2));
		colour *= own;
		// bright unsaturated paint is silver, which shines like metal
		float silver = step(0.5, paint.r) * step(paint.r, 0.75) * step(abs(paint.r - paint.b), 0.06);
		METALLIC = mix(0.15, 0.7, silver);
		ROUGHNESS = 0.28;
	}
	ALBEDO = colour;
}
