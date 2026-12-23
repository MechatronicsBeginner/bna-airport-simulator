// Stripes averaged over the size of a pixel, so thin lines fade with distance instead of flickering.

// How much of a pixel at p, w metres wide, lies between lo and hi.
float band(float p, float w, float lo, float hi) {
	return (clamp(p + 0.5 * w, lo, hi) - clamp(p - 0.5 * w, lo, hi)) / w;
}

// The same for stripes that repeat every "period" metres and are "wide" metres wide.
float stripes(float p, float w, float period, float wide) {
	vec2 end = vec2(p + 0.5 * w, p - 0.5 * w) / period;
	vec2 filled = floor(end) * wide + min(fract(end) * period, vec2(wide));
	return (filled.x - filled.y) / w;
}

float box(vec2 p, vec2 w, vec2 lo, vec2 hi) {
	return band(p.x, w.x, lo.x, hi.x) * band(p.y, w.y, lo.y, hi.y);
}
