shader_type spatial;
render_mode cull_disabled, world_vertex_coords;
// Blades of grass near the camera. GrassView places square patches; everything about a single blade is worked out here.

#include "res://world/terrain/ground_photo.gdshaderinc"

uniform sampler2D heights_near : filter_linear, repeat_disable;
uniform vec4 height_near_box; // west, north, metres a step, steps along a side
uniform sampler2D ground_map : filter_linear, repeat_disable;
uniform sampler2D road_map : filter_linear, repeat_disable; // distance to the road edge
uniform vec3 eye;
uniform float pixel = 0.0005; // width of one pixel at one metre from the eye
uniform float reach = 90.0; // metres from the eye to where the last blade ends
uniform float tallest = 0.17; // metres

varying vec3 tint;
varying float up_blade;

float scatter(vec2 cell) {
	vec3 p = fract(vec3(cell.xyx) * 0.1031);
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}

float soft_noise(vec2 at) {
	vec2 cell = floor(at);
	vec2 f = smoothstep(0.0, 1.0, at - cell);
	return mix(mix(scatter(cell), scatter(cell + vec2(1.0, 0.0)), f.x), mix(scatter(cell + vec2(0.0, 1.0)), scatter(cell + vec2(1.0, 1.0)), f.x), f.y);
}

void vertex() {
	// VERTEX is not used as a place: UV is (side, height along the blade), UV2 the root inside the patch, COLOR four random numbers
	vec3 corner = MODEL_MATRIX[3].xyz;
	float size = length(MODEL_MATRIX[0].xyz);
	float turn = floor(scatter(floor(corner.xz / size + 0.5)) * 4.0) * PI / 2.0;
	vec2 inside = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * (UV2 - 0.5) + 0.5;
	vec2 root = corner.xz + inside * size;
	vec2 place = vec2(root.x, -root.y);
	float away = distance(root, eye.xz);
	vec4 map = texture(ground_map, box_uv(NEAR_BOX, place));
	float edge = (map.r * 255.0 - 128.0) * 0.1;
	vec2 cell = vec2(place.x - height_near_box.x, height_near_box.y - place.y) / height_near_box.z;
	float ground = texture(heights_near, (cell + 0.5) / height_near_box.w).r * 655.35 - 100.0;
	float clump = soft_noise(root * 2.3) * 0.7 + soft_noise(root * 0.37 + 7.0) * 0.5;
	float tall = tallest * (0.30 + 0.70 * COLOR.r * COLOR.r) * (0.25 + 1.05 * clump);
	// a few stalks stand above the rest
	tall *= COLOR.b > 0.985 ? 1.7 : 1.0;
	tall *= 1.0 - smoothstep(0.75, 1.0, away / reach + 0.25 * COLOR.g);
	tall *= 1.0 - smoothstep(-0.35, -0.05, edge + 0.25 * (COLOR.g - 0.5));
	// none on roads, nor within 30 cm of them
	float road = (texture(road_map, box_uv(NEAR_BOX, place)).r * 255.0 - 128.0) * 0.1;
	tall *= 1.0 - smoothstep(-0.55, -0.3, road);
	// nor on yards or water
	tall *= smoothstep(0.35, 0.45, map.a) * (1.0 - smoothstep(0.55, 0.65, map.a));
	float heading = COLOR.b * TAU;
	vec2 lean = vec2(cos(heading), sin(heading));
	float t = UV.y;
	float bend = mix(0.25, 1.1, COLOR.a * COLOR.a);
	vec3 spine = vec3(root.x, ground - 0.01, root.y) + vec3(lean.x, 0.0, lean.y) * tall * bend * t * t + vec3(0.0, tall * t * (1.0 - 0.35 * bend * t), 0.0);
	// a blade never gets thinner than a pixel, far ones stand for several
	float thin = 0.0045 * (0.7 + 0.6 * COLOR.g);
	float many = max(pixel * distance(spine, eye) * 1.1 / thin, 1.0);
	float wide = thin * many * (1.0 - t * t * 0.85);
	vec3 towards = normalize(eye - spine);
	vec3 across = normalize(mix(vec3(-lean.y, 0.0, lean.x), normalize(cross(vec3(0.0, 1.0, 0.0), towards)), 0.6));
	VERTEX = spine + across * (UV.x - 0.5) * wide;
	if (tall < 0.012) {
		VERTEX = vec3(root.x, ground - 1.0, root.y);
	}
	NORMAL = normalize(vec3(lean.x * 0.35, 1.0, lean.y * 0.35) + towards * 0.25);
	vec3 photo = calm(ground_photo(place), ground_photo_soft(place, 3.0));
	float green = smoothstep(-0.01, 0.035, photo.g - photo.r);
	vec3 straw = vec3(1.30, 1.17, 0.92);
	vec3 fresh = vec3(0.78, 1.02, 0.55);
	vec3 own = mix(straw, fresh, smoothstep(0.35, 0.75, COLOR.g + 0.45 * green - 0.12)) * (0.62 + 0.75 * COLOR.r);
	// a blade that stands for several takes more of their common colour
	vec3 common = mix(straw, fresh, 0.35 + 0.35 * green) * 0.95;
	tint = photo * mix(common, own, 1.0 / sqrt(many)) * (0.72 + 0.45 * clump);
	up_blade = t;
}

void fragment() {
	ALBEDO = tint * mix(0.42, 1.22, up_blade) * mix(1.0, WET_TURF, ground_wetness);
	BACKLIGHT = tint * 0.35;
	if (!FRONT_FACING) {
		NORMAL = -NORMAL;
	}
	ROUGHNESS = mix(0.75, 0.55, ground_wetness);
	SPECULAR = 0.2;
	AO = mix(0.55, 1.0, up_blade);
}
