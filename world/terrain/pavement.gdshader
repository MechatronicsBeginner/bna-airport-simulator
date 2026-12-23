shader_type spatial;
// Runways, taxiways and aprons: the aerial photo gives stains, rubber and patches, the detail pictures give the grain.

#include "ground_photo.gdshaderinc"

uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;

varying vec3 spot;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 place = vec2(spot.x, -spot.z);
	vec3 photo = ground_photo(UV);
	float bare = smoothstep(0.012, 0.045, photo.r - photo.b); // concrete is warmer than asphalt
	vec3 grain = mix(detail(asphalt, place, 3.1), detail(concrete, place, 4.3), bare);
	// sealed shoulders mirrored the blue sky in the photo, their own colour is grey
	float grey = dot(photo, vec3(0.6, 0.35, 0.05));
	photo = mix(photo, grey * vec3(1.02, 1.0, 0.96), mix(0.15, 1.0, smoothstep(0.0, 0.03, photo.b - photo.r)));
	ALBEDO = photo * mix(vec3(1.0), grain, 0.8);
	vec3 bump = mix(texture(asphalt_relief, place / 3.1).rgb, texture(concrete_relief, place / 4.3).rgb, bare) * 2.0 - 1.0;
	vec3 lean = (VIEW_MATRIX * vec4(bump.x, 0.0, -bump.y, 0.0)).xyz;
	NORMAL = normalize(NORMAL + lean * 0.35 * (1.0 - 0.8 * ground_wetness) * exp(-length(VERTEX) / 60.0));
	float light = dot(photo, vec3(0.2126, 0.7152, 0.0722));
	// rubber is smoother than the bare surface
	float rough = mix(0.62, 0.88, smoothstep(0.03, 0.15, light));
	float shine = 0.35;
	vec3 color = ALBEDO;
	float wide = dot(textureLod(concrete, place / 61.0, 5.0).rgb / textureLod(concrete, vec2(0.5), 20.0).rgb, vec3(0.333));
	make_wet(smoothstep(1.02, 0.86, wide), color, rough, shine);
	ALBEDO = color;
	ROUGHNESS = rough;
	SPECULAR = shine;
}
