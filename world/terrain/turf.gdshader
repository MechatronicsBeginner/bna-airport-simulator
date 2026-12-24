shader_type spatial;
// Turf on shapes that the height map cannot hold, like the benches above a rock wall. It wears the photo and the grass of the ground around
// it (terrain.gdshader). COLOR.a: the square root of the light that reaches the corner, as in big.gdshader.

#include "ground_photo.gdshaderinc"

uniform sampler2D dry_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dry_grass_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D green_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

varying vec2 place;
varying vec3 out_way;
varying float light;

void vertex() {
	vec3 world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	place = vec2(world.x, -world.z);
	out_way = NORMAL;
	light = COLOR.a;
}

void fragment() {
	float away = length(VERTEX);
	ALBEDO = turf(dry_grass, green_grass, ground_photo_calm(place, dFdx(place), dFdy(place)), place, away);
	vec3 bump = texture(dry_grass_relief, place / 2.6).rgb * 2.0 - 1.0;
	vec3 normal = normalize(out_way + vec3(bump.x, 0.0, -bump.y) * 0.55 * exp(-away / 900.0));
	NORMAL = normalize((VIEW_MATRIX * vec4(normal, 0.0)).xyz);
	ALBEDO *= mix(1.0, WET_TURF, ground_wetness);
	ROUGHNESS = mix(0.95, 0.75, ground_wetness);
	SPECULAR = 0.15;
	// at the edge of a triangle that is thinner than a pixel, the value between its corners can run far out of their range
	float lit = clamp(light, 0.0, 1.0);
	AO = lit * lit;
	AO_LIGHT_AFFECT = 0.0;
}
