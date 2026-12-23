shader_type spatial;
render_mode world_vertex_coords;
// Bends a flat grid to the measured heights and dresses it in the aerial photo. Used by TerrainView.

#include "ground_photo.gdshaderinc"

uniform sampler2D heights_near : filter_linear, repeat_disable;
uniform sampler2D heights_mid : filter_linear, repeat_disable;
uniform sampler2D heights_far : filter_linear, repeat_disable;
uniform sampler2D ground_map : filter_linear, repeat_disable; // red: distance to pavement, green: tree height
uniform sampler2D road_map : filter_linear, repeat_disable; // distance to the road edge
uniform vec4 height_near_box; // west, north, metres a step, steps along a side
uniform vec4 height_mid_box;
uniform vec4 height_far_box;
uniform vec3 eye;
uniform float reach = 128.0; // cells from the eye to where a level ends
uniform sampler2D dry_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D dry_grass_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D green_grass : source_color, filter_linear_mipmap_anisotropic, repeat_enable;

varying vec2 place;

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
	// pavement has its own mesh, so the ground sinks out of its way
	float inside = (texture(ground_map, box_uv(NEAR_BOX, place)).r * 255.0 - 128.0) * 0.1;
	float road = (texture(road_map, box_uv(NEAR_BOX, place)).r * 255.0 - 128.0) * 0.1;
	// roads are narrow, so the ground sinks closer to their edges than to those of the airfield
	VERTEX.y -= 0.5 * max(smoothstep(0.4, 2.0, inside), smoothstep(0.1, 1.2, road)) * near_share(place);
	NORMAL = vec3(0.0, 1.0, 0.0);
}

void fragment() {
	float away = length(VERTEX);
	float step_size = mix(mix(20.0, 4.0, mid_share(place)), 2.0, near_share(place));
	vec3 normal = normalize(vec3(height(place - vec2(step_size, 0.0)) - height(place + vec2(step_size, 0.0)), 2.0 * step_size, height(place + vec2(0.0, step_size)) - height(place - vec2(0.0, step_size))));
	vec3 photo = ground_photo(place);
	float green = smoothstep(-0.01, 0.035, photo.g - photo.r);
	float grass = smoothstep(0.015, 0.07, max(photo.r, photo.g) - photo.b);
	vec3 close = mix(detail(dry_grass, place, 2.6), detail(green_grass, place, 2.6), green);
	float near_view = exp(-away / 900.0);
	ALBEDO = photo * mix(vec3(1.0), close, 0.75 * near_view * mix(0.35, 1.0, grass));
	ALBEDO *= mix(1.0, clumps(dry_grass, place), exp(-away / 2500.0) * mix(0.25, 1.0, grass));
	vec3 bump = texture(dry_grass_relief, place / 2.6).rgb * 2.0 - 1.0;
	normal = normalize(normal + vec3(bump.x, 0.0, -bump.y) * 0.55 * near_view);
	NORMAL = normalize((VIEW_MATRIX * vec4(normal, 0.0)).xyz);
	ROUGHNESS = 0.95;
	SPECULAR = 0.15;
}
