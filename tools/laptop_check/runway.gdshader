shader_type spatial;
// One runway as a single strip. UV.x runs across from the centreline and UV.y along from the first end, both in metres.
// Painted marks follow the usual layout for a 150 ft precision runway.

#include "filters.gdshaderinc"

uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
uniform float runway_length = 2438.0;
uniform float width = 45.72;
uniform vec2 displaced = vec2(0.0);

const float FT = 0.3048;

float end_marks(vec2 p, vec2 w) {
	float across = abs(p.x);
	float paint = 0.0;
	// Twelve threshold stripes, 150 ft long, with a double gap in the middle.
	float in_stripes = band(across, w.x, 5.75 * FT, 5.75 * FT + 6.0 * 11.5 * FT);
	paint += in_stripes * stripes(across - 5.75 * FT, w.x, 11.5 * FT, 5.75 * FT) * band(p.y, w.y, 20.0 * FT, 170.0 * FT);
	// Aiming point at 1,020 ft, then the touchdown zone bars every 500 ft.
	paint += box(vec2(across, p.y), w, vec2(36.0, 1020.0) * FT, vec2(66.0, 1170.0) * FT);
	for (int i = 0; i < 5; i++) {
		float start = float[](500.0, 1500.0, 2000.0, 2500.0, 3000.0)[i];
		int bars = int[](3, 2, 2, 1, 1)[i];
		for (int b = 0; b < bars; b++) {
			float side = 36.0 + 11.0 * float(b);
			paint += box(vec2(across, p.y), w, vec2(side, start) * FT, vec2(side + 6.0, start + 75.0) * FT);
		}
	}
	return paint;
}

float rubber(vec2 p) {
	float along = smoothstep(120.0, 330.0, p.y) * (1.0 - smoothstep(560.0, 1050.0, p.y));
	float across = exp(-pow((abs(p.x) - 3.4) / 3.2, 2.0));
	float streaks = texture(noise, vec2(p.x / 6.0, p.y / 420.0)).r;
	return along * across * smoothstep(0.2, 0.75, streaks + 0.25);
}

void fragment() {
	vec2 p = UV;
	vec2 w = max(fwidth(p), vec2(0.0005));
	vec2 from_a = vec2(p.x, p.y - displaced.x);
	vec2 from_b = vec2(p.x, runway_length - displaced.y - p.y);
	float grain = texture(noise, UV / 1.3).r;
	float stain = texture(noise, UV / 47.0).r;
	float joint = max(stripes(p.x + 0.0125, w.x, 7.62, 0.025), stripes(p.y, w.y, 7.62, 0.025));
	vec3 color = vec3(0.30, 0.295, 0.275) * (0.72 + 0.35 * stain) * (0.9 + 0.2 * grain);
	color = mix(color, vec3(0.06), 0.6 * joint);
	float used = exp(-pow(p.x / 7.0, 2.0));
	color *= 1.0 - 0.22 * used;
	float between = band(p.y, w.y, displaced.x + 230.0 * FT, runway_length - displaced.y - 230.0 * FT);
	float paint = band(abs(p.x), w.x, 0.0, 1.5 * FT) * stripes(from_a.y - 230.0 * FT, w.y, 200.0 * FT, 120.0 * FT) * between;
	paint += band(abs(p.x), w.x, 0.5 * width - 3.0 * FT, 0.5 * width);
	paint += end_marks(from_a, w) + end_marks(from_b, w);
	paint = clamp(paint, 0.0, 1.0) * (0.8 + 0.2 * grain);
	color = mix(color, vec3(0.78), paint);
	color = mix(color, vec3(0.035), 0.8 * max(rubber(from_a), rubber(from_b)));
	ALBEDO = color;
	ROUGHNESS = 0.82 - 0.1 * paint;
	SPECULAR = 0.35;
}
