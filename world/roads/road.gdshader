shader_type spatial;
render_mode cull_disabled;
// Roads, their paint and the concrete of their bridges. The photo gives only its broad colour, so its cars vanish.
// kind: 0 motorway concrete, 1 worn asphalt, 2 lots and small roads, 3 edge skirt, 4 bridge concrete, 5 white paint, 6 yellow paint,
// 7 lines between parking stalls

#include "res://world/terrain/ground_photo.gdshaderinc"

uniform int kind = 1;
uniform sampler2D broad : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float paint_reach = 1800.0; // metres

varying vec3 spot;
varying vec3 facing;
varying float cover;

void vertex() {
	cover = 1.0;
	if (kind == 7) {
		// a line thinner than a pixel is drawn one pixel wide and as much paler
		float away = distance((MODEL_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz, CAMERA_POSITION_WORLD);
		float pixel = away * 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
		cover = min(1.0, 0.1 / pixel);
		VERTEX.x /= cover;
		cover *= 1.0 - smoothstep(paint_reach * 0.6, paint_reach, away);
	}
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	facing = NORMAL;
	// The ground is a grid that gets coarser with distance, and between two of its points it may rise over a narrow road.
	// So a road moves towards the eye by as much as if it lay a little higher, which leaves it at its spot in the picture.
	vec3 ray = CAMERA_POSITION_WORLD - spot;
	float away = length(ray);
	if (ray.y > 0.0) {
		float lift = min(away * 0.0007, 0.5);
		VERTEX += (inverse(MODEL_MATRIX) * vec4(ray * min(lift / ray.y, 0.05), 0.0)).xyz;
	}
	// Paint too far away to be seen sinks one metre, below the road. Never move such corners to one common point: a line that lies
	// half inside the limit then turns into a beam that is hundreds of metres long.
	if (kind >= 5) {
		VERTEX.y -= smoothstep(paint_reach * 0.98, paint_reach, away);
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
	} else if (kind == 2 || kind == 7) {
		ALBEDO = worn_asphalt(asphalt, own, place, length(VERTEX));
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
	if (kind == 7) {
		float wear = dot(detail(concrete, place, 2.3), vec3(0.333));
		ALBEDO = mix(ALBEDO, vec3(0.60, 0.60, 0.57) * clamp(mix(1.0, wear, 0.7), 0.5, 1.1), clamp(cover, 0.0, 1.0) * 0.9);
	}
	// the surfaces are nearly flat and lit as flat, whichever way a triangle was turned
	if (kind != 4) {
		NORMAL = normalize((VIEW_MATRIX * vec4(up, 0.0)).xyz);
	}
	SPECULAR = 0.3;
	if (ground_wetness > 0.0 && kind != 4) {
		// roads are arched, so little stays on them; car parks have hollows
		float water = kind == 3 ? 0.0 : puddles(place, kind == 2 || kind == 7 ? 0.6 : 0.2);
		vec3 color = ALBEDO;
		float rough = ROUGHNESS;
		float shine = SPECULAR;
		make_wet(place, kind == 0 ? 0.52 : (kind == 5 || kind == 6 ? 0.8 : 0.62), water, color, rough, shine);
		ALBEDO = color;
		ROUGHNESS = rough;
		SPECULAR = shine;
	}
}
