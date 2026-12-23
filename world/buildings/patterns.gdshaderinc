// Repeating patterns, averaged over one pixel: sharp up close, and they turn into their average far away without flicker.

float band(float x, float from, float to, float blur) {
	return clamp((min(x + blur * 0.5, to) - max(x - blur * 0.5, from)) / blur, 0.0, 1.0);
}

float area_below(float x, float period, float width) {
	return floor(x / period) * width + min(x - floor(x / period) * period, width);
}

// share of the pixel covered by stripes [start, start + width) repeating every period
float stripes(float x, float period, float start, float width, float blur) {
	x -= start;
	return clamp((area_below(x + blur * 0.5, period, width) - area_below(x - blur * 0.5, period, width)) / blur, 0.0, 1.0);
}

float hash(vec2 p) {
	vec3 q = fract(vec3(p.xyx) * 0.1031);
	q += dot(q, q.yzx + 33.33);
	return fract((q.x + q.y) * q.z);
}

float soft_noise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1.0, 0.0)), f.x), mix(hash(i + vec2(0.0, 1.0)), hash(i + vec2(1.0, 1.0)), f.x), f.y);
}

vec3 linear_colour(vec3 c) {
	return pow(c, vec3(2.2));
}
