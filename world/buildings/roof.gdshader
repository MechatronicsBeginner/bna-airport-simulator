shader_type spatial;
// Roofs: the colour measured in the aerial photo, its patches where the photo knows the roof, and membrane seams.
// UV: east and north. UV2: share of the photo, building number. COLOR: roof colour.

#include "patterns.gdshaderinc"

uniform sampler2D photo : filter_linear_mipmap_anisotropic, repeat_disable;

void fragment() {
	vec2 place = UV;
	vec3 seen = texture(photo, vec2((place.x + 3040.0) / 6080.0, (2740.0 - place.y) / 6080.0)).rgb;
	seen = mix(seen, vec3(dot(seen, vec3(0.3, 0.6, 0.1))), 0.6);
	vec3 colour = mix(COLOR.rgb, seen, max(UV2.x, 0.0) * 0.6);
	float dx = max(fwidth(place.x), 0.001);
	float dy = max(fwidth(place.y), 0.001);
	float seam = max(stripes(place.x, 3.0, 0.0, 0.09, dx), stripes(place.y, 12.0, 0.0, 0.12, dy));
	// a share below zero marks the top deck of a garage: rows of painted stalls with drive lanes between them
	if (UV2.x < -0.5) {
		float row = mod(place.y, 16.0);
		float stall = stripes(place.x, 2.7, 0.0, 0.12, dx) * step(row, 10.6) + stripes(row, 16.0, 5.3, 0.12, dy);
		colour = COLOR.rgb;
		seam = 0.0;
		colour = mix(colour, vec3(0.86, 0.86, 0.83), clamp(stall, 0.0, 1.0));
		colour *= 1.0 - 0.12 * band(row, 11.8, 14.8, dy);
	}
	float light = dot(colour, vec3(0.3, 0.6, 0.1));
	// seams show darker on pale membrane and paler on black
	colour += (light > 0.45 ? -0.07 : 0.05) * seam;
	float fine = clamp(1.6 - dx * 1.6, 0.0, 1.0);
	colour *= 1.0 + (soft_noise(place * 2.0) - 0.5) * 0.05 * fine;
	colour *= 0.94 + 0.12 * soft_noise(place * 0.09 + UV2.y);
	ALBEDO = linear_colour(clamp(colour * 0.93, 0.0, 1.0));
	ROUGHNESS = 0.88;
	SPECULAR = 0.25;
}
