shader_type spatial;
render_mode cull_disabled;
// Every building of the ring. Windows, seams, ribs and shingle courses come from the wall and roof coordinates
// and fade to their average once they are smaller than two pixels.
// UV: metres along and above the floor. UV2: wall length, a number of the building. CUSTOM0: paint, style * 20.

#include "patterns.gdshaderinc"

global uniform float ground_photo_gain;
global uniform float ground_wetness;

varying flat vec3 paint_of;
varying flat int style;
varying flat vec2 about;

void vertex() {
	paint_of = CUSTOM0.rgb;
	style = int(CUSTOM0.a * 255.0 / 20.0 + 0.5);
	about = UV2;
}

void fragment() {
	float u = UV.x;
	float v = UV.y;
	float du = max(fwidth(u), 0.001);
	float dv = max(fwidth(v), 0.001);
	vec3 paint = paint_of;
	float wall_length = about.x;
	float seed = about.y;
	float glass = 0.0;
	float rough = 0.85;
	float metal = 0.0;
	vec3 behind = vec3(0.16, 0.21, 0.27);

	if (style == 1) { // house: siding or brick, windows and a door
		float margin = max((wall_length - floor(wall_length / 3.2) * 3.2) * 0.5, 0.0);
		float x = u - margin;
		float inside = band(u, margin, wall_length - margin, du);
		float window = stripes(x, 3.2, 1.0, 1.15, du) * stripes(v, 2.7, 0.9, 1.3, dv) * inside * band(v, 0.0, 5.4, dv);
		float surround = stripes(x, 3.2, 0.87, 1.41, du) * stripes(v, 2.7, 0.78, 1.54, dv) * inside * band(v, 0.0, 5.4, dv);
		float door = band(u, wall_length * 0.5 - 0.5, wall_length * 0.5 + 0.5, du) * band(v, 0.0, 2.15, dv) * step(0.5, hash(vec2(wall_length, seed * 91.0)));
		paint *= 1.0 - 0.12 * stripes(v, 0.22, 0.0, 0.05, dv);
		paint = mix(paint, vec3(0.86, 0.85, 0.81), surround * (1.0 - window));
		paint = mix(paint, vec3(0.30, 0.20, 0.18), door);
		paint = mix(paint, vec3(0.45, 0.43, 0.40), band(v, -3.0, 0.35, dv));
		glass = window * (1.0 - door);
	} else if (style == 2) { // shingled slope
		paint *= 1.0 - 0.09 * stripes(v, 0.55, 0.0, 0.12, dv);
		paint *= 0.9 + 0.2 * mix(0.5, soft_noise(vec2(u * 1.3, v * 2.0) + seed * 40.0), clamp(1.5 - du, 0.0, 1.0));
		rough = 0.92;
	} else if (style == 3) { // flat roof: membrane seams and stains
		float seam = max(stripes(u, 3.0, 0.0, 0.1, du), stripes(v, 11.0, 0.0, 0.14, dv));
		paint += (dot(paint, vec3(0.3, 0.6, 0.1)) > 0.45 ? -0.07 : 0.05) * seam;
		paint *= 0.88 + 0.22 * soft_noise(vec2(u, v) * 0.13 + seed * 50.0);
	} else if (style == 4) { // ribbed metal with loading doors
		paint *= 1.05 - 0.2 * stripes(u, 0.9, 0.0, 0.3, du);
		paint = mix(paint, vec3(0.50, 0.49, 0.46), band(v, -3.0, 1.1, dv));
		float door = stripes(u, 7.5, 2.0, 3.2, du) * band(v, 0.0, 4.0, dv) * step(14.0, wall_length) * step(0.45, hash(vec2(wall_length, seed)));
		paint = mix(paint, vec3(0.25, 0.27, 0.31) * (1.0 - 0.3 * stripes(v, 0.4, 0.0, 0.1, dv)), door);
		paint *= 1.0 - 0.2 * band(v, 5.5, 6.0, dv);
		metal = 0.3;
		rough = 0.5;
	} else if (style == 5) { // shop front with a sign band
		float front = band(v, 0.2, 3.0, dv) * band(u, 0.6, wall_length - 0.6, du) * step(9.0, wall_length);
		glass = front * (1.0 - stripes(u, 2.2, 0.0, 0.14, du));
		paint = mix(paint, vec3(0.20, 0.20, 0.21), front);
		float sign_hue = hash(vec2(seed, 3.0));
		vec3 sign_colour = sign_hue < 0.33 ? vec3(0.52, 0.16, 0.13) : (sign_hue < 0.66 ? vec3(0.14, 0.26, 0.42) : vec3(0.82, 0.78, 0.68));
		paint = mix(paint, sign_colour, band(v, 3.2, 4.1, dv) * band(u, wall_length * 0.12, wall_length * 0.88, du) * step(9.0, wall_length));
		paint = mix(paint, paint * 1.2, band(v, 4.3, 4.55, dv));
	} else if (style == 6) { // office and flats: rows of windows
		float window = stripes(v, 3.2, 1.0, 1.6, dv) * stripes(u, 2.4, 0.5, 1.4, du) * band(u, 0.6, wall_length - 0.6, du) * step(0.0, v);
		glass = window;
		paint *= 1.0 - 0.14 * stripes(v, 3.2, 0.0, 0.2, dv);
	} else if (style == 7) { // concrete panels with a few openings
		paint *= 1.0 - 0.22 * max(stripes(u, 6.0, 0.0, 0.08, du), stripes(v, 3.5, 0.0, 0.06, dv));
		glass = stripes(u, 6.0, 2.2, 1.6, du) * band(v, 1.0, 2.6, dv) * step(0.4, hash(vec2(seed, wall_length)));
		paint = mix(paint, paint * 0.7, band(v, -3.0, 0.5, dv));
	}
	if (style != 0 && style != 2 && style != 3) {
		paint *= mix(0.8, 1.0, smoothstep(-0.2, 1.6, v));
	}

	vec3 colour = mix(paint, behind * (0.7 + 0.6 * mix(0.5, hash(floor(vec2(u / 2.4, v / 2.7)) + seed * 17.0), clamp(2.0 - du, 0.0, 1.0))), glass);
	vec3 linear = linear_colour(clamp(colour, 0.0, 1.0));
	// roofs take their colour from the photo, so they follow the ground's brightness
	if (style == 2 || style == 3) {
		linear *= ground_photo_gain;
	}
	ALBEDO = linear * mix(1.0, 0.65, ground_wetness);
	ROUGHNESS = mix(mix(rough, 0.3, ground_wetness), 0.06, glass);
	METALLIC = mix(metal, 0.3, glass);
	SPECULAR = mix(0.3, 0.8, glass);
}
