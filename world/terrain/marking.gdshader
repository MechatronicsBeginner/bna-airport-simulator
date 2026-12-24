shader_type spatial;
// Paint on pavement. Tyres leave rubber on it and weather breaks it up.

#include "ground_photo.gdshaderinc"

uniform vec3 paint : source_color = vec3(0.9);
uniform sampler2D wear : filter_linear_mipmap_anisotropic, repeat_enable;
uniform float rubber_cover = 0.6;
uniform float standing = 1.0; // as on the pavement below

varying vec3 spot;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 place = vec2(spot.x, -spot.z);
	vec3 photo = ground_photo(place);
	float light = dot(photo, vec3(0.2126, 0.7152, 0.0722));
	float rubber = 1.0 - smoothstep(0.05, 0.17, light);
	float grain = texture(wear, place / 2.3).r;
	float wide = texture(wear, place / 17.0).r;
	ALBEDO = paint * mix(0.82, 1.0, wide);
	ALPHA = mix(0.93, 1.0 - rubber_cover, rubber) * smoothstep(0.02, 0.30, grain + 0.25 * wide);
	float rough = 0.7;
	float shine = 0.4;
	vec3 color = ALBEDO;
	if (ground_wetness > 0.0) {
		// paint does not soak up water, so it stays brighter than the pavement
		make_wet(place, 0.8, puddles(place, standing), color, rough, shine);
	}
	ALBEDO = color;
	ROUGHNESS = rough;
	SPECULAR = shine;
}
