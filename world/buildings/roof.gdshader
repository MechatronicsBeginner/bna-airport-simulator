shader_type spatial;
// Roofs: the colour measured in the aerial photo, its patches where the photo knows the roof, and membrane seams.
// UV: east and north. UV2: share of the photo, building number. COLOR: roof colour.

#include "patterns.gdshaderinc"

uniform sampler2D photo : filter_linear_mipmap_anisotropic, repeat_disable;

void fragment() {
	vec2 place = UV;
	vec3 seen = texture(photo, vec2((place.x + 3040.0) / 6080.0, (2740.0 - place.y) / 6080.0)).rgb;
	seen = mix(seen, vec3(dot(seen, vec3(0.3, 0.6, 0.1))), 0.6);
	vec3 colour = mix(COLOR.rgb, seen, UV2.x * 0.6);
	float dx = max(fwidth(place.x), 0.001);
	float dy = max(fwidth(place.y), 0.001);
	float seam = max(stripes(place.x, 3.0, 0.0, 0.09, dx), stripes(place.y, 12.0, 0.0, 0.12, dy));
	float light = dot(colour, vec3(0.3, 0.6, 0.1));
	// seams show darker on pale membrane and paler on black
	colour += (light > 0.45 ? -0.07 : 0.05) * seam;
	float fine = clamp(1.6 - dx * 1.6, 0.0, 1.0);
	colour *= 1.0 + (soft_noise(place * 2.0) - 0.5) * 0.14 * fine;
	colour *= 0.90 + 0.2 * soft_noise(place * 0.09 + UV2.y);
	ALBEDO = linear_colour(clamp(colour * 0.93, 0.0, 1.0));
	ROUGHNESS = 0.88;
	SPECULAR = 0.25;
}
