shader_type spatial;
// Winter grass near the airport, woods and fields beyond it.

uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
varying vec3 place;

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	float broad = texture(noise, place.xz / 1400.0).r;
	float middle = texture(noise, place.zx / 173.0).r;
	float small = texture(noise, place.xz / 19.0).r;
	float blades = texture(noise, place.zx / 2.3).r;
	vec3 green = vec3(0.095, 0.125, 0.045);
	vec3 straw = vec3(0.235, 0.205, 0.115);
	vec3 soil = vec3(0.15, 0.115, 0.08);
	vec3 color = mix(green, straw, smoothstep(0.32, 0.68, 0.5 * broad + 0.35 * middle + 0.15 * small));
	color = mix(color, soil, 0.35 * smoothstep(0.62, 0.8, middle));
	ALBEDO = color * (0.55 + 0.5 * small + 0.4 * blades);
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
}
