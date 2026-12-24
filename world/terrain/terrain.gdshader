shader_type spatial;
render_mode world_vertex_coords;
// Bends a flat grid to the measured heights and dresses it in the aerial photo. Used by TerrainView.

#include "ground_photo.gdshaderinc"

uniform sampler2D heights_near : filter_linear, repeat_disable;
uniform sampler2D heights_mid : filter_linear, repeat_disable;
uniform sampler2D heights_far : filter_linear, repeat_disable;
uniform sampler2D ground_map : filter_linear, repeat_disable; // red: distance to pavement, green: tree height, alpha: water below 0.5, yards above
uniform sampler2D road_map : filter_linear, repeat_disable; // distance to the road edge
uniform vec4 height_near_box; // west, north, metres a step, steps along a side
uniform vec4 height_mid_box;
uniform vec4 height_far_box;
uniform vec3 eye;
uniform float reach = 128.0; // cells from the eye to where a level ends
uniform sampler2D dry_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dry_grass_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D green_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

uniform vec4 mouth_place[2]; // tunnel mouths: east and north, and the way in
uniform vec4 mouth_size[2]; // half width, level of the road, level of the ground above, its slope to the right
uniform sampler2D rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

const float ROCK_SIZE = 5.75; // metres that the picture of the rock shows
const vec3 LIMESTONE = vec3(0.30, 0.285, 0.25);

varying vec2 place;
varying float ground_level;
varying flat float cell_size;

float read_height(sampler2D map, vec4 box, vec2 at) {
	vec2 cell = vec2(at.x - box.x, box.y - at.y) / box.z;
	return texture(map, (cell + 0.5) / box.w).r * 655.35 - 100.0;
}

float height(vec2 at) {
	float near = near_share(at);
	float mid = mid_share(at);
	float level = mid < 1.0 ? read_height(heights_far, height_far_box, at) : 0.0;
	level = near < 1.0 && mid > 0.0 ? mix(level, read_height(heights_mid, height_mid_box, at), mid) : level;
	return near > 0.0 ? mix(level, read_height(heights_near, height_near_box, at), near) : level;
}

void vertex() {
	float cell = length(MODEL_MATRIX[0].xyz);
	float away = distance(VERTEX.xz, eye.xz);
	float morph = clamp((away / (cell * reach) - 0.7) / 0.28, 0.0, 1.0);
	vec2 odd = fract(UV * 0.5) * 2.0;
	VERTEX.xz -= odd * cell * morph;
	place = vec2(VERTEX.x, -VERTEX.z);
	VERTEX.y = height(place);
	cell_size = cell;
	// pavement has its own mesh, so the ground sinks out of its way
	float inside = (texture(ground_map, box_uv(NEAR_BOX, place)).r * 255.0 - 128.0) * 0.1;
	float road = (texture(road_map, box_uv(NEAR_BOX, place)).r * 255.0 - 128.0) * 0.1;
	// roads are narrow, so the ground sinks closer to their edges than to those of the airfield
	VERTEX.y -= 0.5 * max(smoothstep(0.4, 2.0, inside), smoothstep(0.1, 1.2, road)) * near_share(place);
	ground_level = VERTEX.y;
	NORMAL = vec3(0.0, 1.0, 0.0);
}

// The height map cannot fold back over itself, so it climbs steeply where a road goes underground. That climb is left out.
bool in_mouth() {
	for (int i = 0; i < 2; i++) {
		vec2 away = place - mouth_place[i].xy;
		vec2 into = mouth_place[i].zw;
		float deep = dot(away, into);
		float right = dot(away, vec2(into.y, -into.x));
		if (abs(right) < mouth_size[i].x && deep > -3.5 - cell_size && deep < 4.0 && ground_level > mouth_size[i].y - 0.35
				&& (deep < 0.4 || ground_level < mouth_size[i].z + mouth_size[i].w * right - 0.25)) {
			return true;
		}
	}
	return false;
}

// Road cuts and quarries: beds of limestone, seen from the side.
vec3 rock_face(vec3 normal, vec2 flat_x, vec2 flat_y, vec2 rise) {
	bool facing_east = abs(normal.x) > abs(normal.z);
	vec2 spot = vec2(facing_east ? place.y : place.x, -ground_level) / ROCK_SIZE;
	vec2 across = vec2(facing_east ? flat_x.y : flat_x.x, -rise.x) / ROCK_SIZE;
	vec2 down = vec2(facing_east ? flat_y.y : flat_y.x, -rise.y) / ROCK_SIZE;
	vec3 even = vec3(0.333);
	float middle = dot(textureLod(rock, vec2(0.5), 20.0).rgb, even);
	vec3 close = textureGrad(rock, spot, across, down).rgb / middle;
	// beds run level for a long way
	vec2 beds = vec2(0.13, 0.6);
	float bed = dot(textureGrad(rock, spot * beds + 0.37, across * beds, down * beds).rgb, even) / middle;
	vec3 stone = mix(vec3(dot(close, even)), close, 0.35);
	return LIMESTONE * pow(stone, vec3(1.25)) * pow(bed, 1.5);
}

// Small waves on ponds, from the relief of the grass, which is as uneven as any.
vec3 ripples(float away) {
	vec2 first = texture(dry_grass_relief, place / 9.0 + TIME * vec2(0.021, 0.013)).rg;
	vec2 second = texture(dry_grass_relief, place / 23.0 - TIME * vec2(0.009, 0.016)).rg;
	vec2 slope = (first + second - 1.0) * 0.07 * exp(-away / 700.0);
	return normalize(vec3(slope.x, 1.0, -slope.y));
}

void fragment() {
	if (in_mouth()) {
		discard;
	}
	float away = length(VERTEX);
	float step_size = mix(mix(20.0, 4.0, mid_share(place)), 2.0, near_share(place));
	vec3 normal = normalize(vec3(height(place - vec2(step_size, 0.0)) - height(place + vec2(step_size, 0.0)), 2.0 * step_size, height(place + vec2(0.0, step_size)) - height(place - vec2(0.0, step_size))));
	vec2 flat_x = dFdx(place);
	vec2 flat_y = dFdy(place);
	vec3 photo = ground_photo_calm(place, flat_x, flat_y);
	float near_view = exp(-away / 900.0);
	ALBEDO = turf(dry_grass, green_grass, photo, place, away);
	// yards and car parks outside the fence, but not the banks beside them
	float cover = texture(ground_map, box_uv(NEAR_BOX, place)).a;
	float yard = smoothstep(0.675, 0.825, cover);
	// farther out no map tells where they are, but in the photo they are light and grey
	float light = dot(photo, vec3(0.2126, 0.7152, 0.0722));
	float grey = 1.0 - smoothstep(0.16, 0.34, (max(photo.r, photo.g) - photo.b) / max(light, 0.004));
	yard = mix(grey * smoothstep(0.07, 0.15, light), yard, near_share(place)) * smoothstep(0.93, 0.975, normal.y);
	ALBEDO = mix(ALBEDO, worn_asphalt(asphalt, photo, place, away), yard);
	float steep = 1.0 - smoothstep(0.58, 0.76, normal.y);
	vec2 rise = vec2(dFdx(ground_level), dFdy(ground_level));
	if (steep > 0.0) {
		ALBEDO = mix(ALBEDO, rock_face(normal, flat_x, flat_y, rise), steep);
	}
	vec3 bump = texture(dry_grass_relief, place / 2.6).rgb * 2.0 - 1.0;
	normal = normalize(normal + vec3(bump.x, 0.0, -bump.y) * 0.55 * near_view * (1.0 - yard));
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
	if (ground_wetness > 0.0) {
		// soil and dead grass get darker, and yards shine
		vec3 color = ALBEDO;
		float rough = ROUGHNESS;
		float shine = SPECULAR;
		make_wet(place, 0.62, puddles(place, 0.7) * yard, color, rough, shine);
		ALBEDO = mix(ALBEDO * mix(1.0, WET_TURF, ground_wetness), color, yard);
		ROUGHNESS = mix(mix(ROUGHNESS, 0.75, ground_wetness), rough, yard);
		SPECULAR = mix(SPECULAR, shine, yard);
	}
	float water = (1.0 - smoothstep(0.15, 0.35, cover)) * near_share(place);
	if (water > 0.0) {
		// the photo shows how muddy it is, the rest is the sky in it. Far away the ripples are too small to see and only blur it.
		ALBEDO = mix(ALBEDO, ground_photo(place) * 0.45, water);
		normal = normalize(mix(normal, ripples(away), water));
		ROUGHNESS = mix(ROUGHNESS, mix(0.24, 0.05, exp(-away / 700.0)), water);
		SPECULAR = mix(SPECULAR, 0.3, water);
	}
	NORMAL = normalize((VIEW_MATRIX * vec4(normal, 0.0)).xyz);
}
