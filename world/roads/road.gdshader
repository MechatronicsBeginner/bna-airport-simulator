shader_type spatial;
render_mode cull_disabled;
// Roads, their paint and the concrete of their bridges. The photo gives only its broad colour, so its cars vanish.
// kind: 0 motorway concrete, 1 worn asphalt, 2 lots and small roads, 3 edge skirt, 4 bridge concrete, 5 white paint, 6 yellow paint

#include "res://world/terrain/ground_photo.gdshaderinc"

uniform int kind = 1;
uniform sampler2D broad : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float paint_reach = 1800.0; // metres

varying vec3 spot;
varying vec3 facing;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	facing = NORMAL;
	if (kind >= 5 && distance(spot, CAMERA_POSITION_WORLD) > paint_reach) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
	vec2 place = vec2(spot.x, -spot.z);
	vec3 own = without_air(texture(broad, box_uv(NEAR_BOX, place)).rgb) * ground_photo_gain;
	float light = dot(own, vec3(0.2126, 0.7152, 0.0722));
	// patches and stains of the real road, as a gentle change of lightness
	float patches = mix(1.0, clamp(light / 0.17, 0.6, 1.5), 0.3);
	vec3 up = vec3(0.0, 1.0, 0.0);
	if (kind == 0) {
		ALBEDO = vec3(0.175, 0.17, 0.158) * patches * mix(vec3(1.0), detail(concrete, place, 4.3), 0.7);
		ROUGHNESS = 0.85;
	} else if (kind == 1) {
		ALBEDO = vec3(0.105, 0.105, 0.104) * patches * mix(vec3(1.0), detail(asphalt, place, 3.1), 0.8);
		ROUGHNESS = 0.82;
	} else if (kind == 2) {
		ALBEDO = mix(own, vec3(light), 0.3) * mix(vec3(1.0), detail(asphalt, place, 3.1), 0.7);
		ROUGHNESS = 0.9;
	} else if (kind == 3) {
		// the shoulder: it looks like the ground beside the road, not like a wall
		ALBEDO = own * mix(vec3(1.0), detail(asphalt, place, 3.1), 0.7);
		ROUGHNESS = 0.95;
	} else if (kind == 4) {
		vec3 side = abs(facing);
		vec2 face = side.y > 0.7 ? spot.xz : (side.x > side.z ? spot.zy : spot.xy);
		ALBEDO = vec3(0.34, 0.33, 0.30) * mix(vec3(1.0), detail(concrete, face, 2.7), 0.7);
		ROUGHNESS = 0.88;
	} else {
		float wear = dot(detail(concrete, place, 2.3), vec3(0.333));
		ALBEDO = (kind == 5 ? vec3(0.62, 0.62, 0.59) : vec3(0.62, 0.40, 0.04)) * clamp(mix(1.0, wear, 0.5), 0.6, 1.1);
		ROUGHNESS = 0.7;
	}
	// the surfaces are nearly flat and lit as flat, whichever way a triangle was turned
	if (kind != 4) {
		NORMAL = normalize((VIEW_MATRIX * vec4(up, 0.0)).xyz);
	}
	SPECULAR = 0.3;
}
