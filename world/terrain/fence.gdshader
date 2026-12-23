shader_type spatial;
render_mode cull_disabled, shadows_disabled;
// Chain-link wire between posts. UV: metres along and up.

const float MESH = 0.06; // metres from wire to wire
const float WIRE = 0.10; // share of the area that wire covers
const float DUST = 1.8; // seen flat, the wires cover each other

void fragment() {
	vec2 turned = vec2(UV.x + UV.y, UV.x - UV.y) / (MESH * 1.414);
	vec2 width = fwidth(turned);
	vec2 line = abs(fract(turned) - 0.5) * 2.0;
	vec2 wire = 1.0 - smoothstep(vec2(WIRE), vec2(WIRE) + width * 2.0, 1.0 - line);
	float fine = max(wire.x, wire.y);
	float far = clamp(WIRE * DUST / max(abs(dot(normalize(NORMAL), normalize(VIEW))), 0.25), 0.0, 0.75);
	ALBEDO = vec3(0.36, 0.37, 0.38);
	METALLIC = 0.3;
	ROUGHNESS = 0.55;
	ALPHA = mix(fine, far, smoothstep(0.35, 0.9, max(width.x, width.y)));
}
