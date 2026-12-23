shader_type spatial;
// Concrete slabs with joints, stains and patches. Everything depends on the place in the world, so overlapping pieces match.

#include "filters.gdshaderinc"

uniform sampler2D noise : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 tint : source_color = vec3(0.67, 0.655, 0.62);
uniform float slab = 7.62;
uniform float turn = 0.311;
varying vec3 place;

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 p = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * place.xz;
	vec2 w = max(fwidth(p), vec2(0.0005));
	float joint = max(stripes(p.x, w.x, slab, 0.025), stripes(p.y, w.y, slab, 0.025));
	float slab_shade = fract(sin(dot(floor(p / slab), vec2(12.99, 78.23))) * 437.5);
	float far = clamp(max(w.x, w.y) / slab * 2.0, 0.0, 1.0);
	float stain = texture(noise, place.xz / 61.0).r * 0.6 + texture(noise, place.zx / 9.0).r * 0.4;
	float grain = texture(noise, place.xz / 1.1).r;
	vec3 color = tint * (0.78 + 0.22 * mix(slab_shade, 0.5, far)) * (0.72 + 0.4 * stain) * (0.9 + 0.2 * grain);
	ALBEDO = mix(color, vec3(0.03), 0.8 * joint);
	ROUGHNESS = 0.78 + 0.15 * stain;
	SPECULAR = 0.35;
}
