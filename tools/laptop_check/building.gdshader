shader_type spatial;
// Walls with rows of windows, and plain roofs. UV is in metres. COLOR.a sets how much of the wall is glass.

#include "filters.gdshaderinc"

uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
varying float is_roof;

void vertex() {
	is_roof = step(0.5, NORMAL.y);
}

void fragment() {
	vec2 w = max(fwidth(UV), vec2(0.0005));
	float curtain = step(0.6, COLOR.a);
	// Ordinary walls have separate windows. Terminals have tall panes between thin posts.
	float windows = stripes(UV.x - 0.8, w.x, 3.2, 3.2 * COLOR.a) * stripes(UV.y - 1.0, w.y, 3.6, 1.6);
	float panes = stripes(UV.x, w.x, 1.8, 1.7) * stripes(UV.y - 0.6, w.y, 5.2, 3.9);
	float glass = mix(windows, panes, curtain);
	glass *= 1.0 - is_roof;
	float dirt = texture(noise, UV / 23.0).r;
	vec3 wall = COLOR.rgb * (0.8 + 0.35 * dirt);
	vec3 roof = mix(vec3(0.34, 0.335, 0.32), COLOR.rgb, 0.25) * (0.6 + 0.6 * dirt);
	ALBEDO = mix(mix(wall, roof, is_roof), vec3(0.03, 0.045, 0.055), glass);
	ROUGHNESS = mix(0.85, 0.07, glass);
	SPECULAR = mix(0.3, 0.7, glass);
}
