shader_type spatial;
// Runways, taxiways and aprons: the aerial photo gives stains, rubber and patches, the detail pictures give the grain,
// and the joints between the slabs are drawn where UV2 says. It counts lanes across and slabs along.

#include "ground_photo.gdshaderinc"

uniform sampler2D asphalt : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D asphalt_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D concrete_relief : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D ground_map : filter_linear, repeat_disable; // red: distance to the edge of the pavement, blue: share of concrete
uniform sampler2D apron_wear : filter_linear_mipmap_anisotropic, repeat_enable; // 0.5: clean; darker and lighter spots on 4 by 5 slabs
uniform vec2 lane_ahead = vec2(0.0); // east and north along the lanes, for surfaces whose UV2 is empty
uniform float standing = 1.0; // how much rain stays: aprons are nearly level, runways are arched and grooved

const vec2 SLAB = vec2(7.62, 6.096); // metres across and along
// colours with a brightness of 1
const vec3 CONCRETE = vec3(1.088, 0.990, 0.850);
const vec3 ASPHALT = vec3(1.045, 0.996, 0.920);
const vec3 EARTH = vec3(0.20, 0.175, 0.12);
const vec3 LUMA = vec3(0.2126, 0.7152, 0.0722);

varying vec3 spot;

void vertex() {
	spot = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

// How much of a pixel a line covers. `away` is the distance to its middle, `wide` its width and `pixel` the size of a pixel in metres.
float covered(float away, float wide, float pixel) {
	float drawn = max(wide, pixel);
	return (1.0 - smoothstep(0.5 * (drawn - pixel), 0.5 * (drawn + pixel), away)) * wide / drawn;
}

float chance(vec2 cell) {
	return fract(sin(dot(cell, vec2(12.9898, 78.233))) * 43758.5453);
}

// What years of use left on the slabs. Every block of slabs shows the picture shifted and turned over by whole slabs, so it does not repeat.
float worn(vec2 slab) {
	const vec2 BLOCK = vec2(4.0, 5.0);
	vec2 block = floor(slab / BLOCK);
	vec2 mirror = 1.0 - 2.0 * step(0.5, vec2(chance(block + 3.0), chance(block + 11.0)));
	vec2 spot_ = (slab + floor(vec2(chance(block + 5.0), chance(block + 17.0)) * BLOCK)) * mirror / BLOCK;
	return textureGrad(apron_wear, spot_, dFdx(slab) * mirror / BLOCK, dFdy(slab) * mirror / BLOCK).r * 2.0;
}

void fragment() {
	vec2 place = vec2(spot.x, -spot.z);
	bool counted = lane_ahead == vec2(0.0);
	vec2 slab = counted ? UV2 : vec2(dot(place, vec2(lane_ahead.y, -lane_ahead.x)), dot(place, lane_ahead)) / SLAB;
	vec2 pixel = max(fwidth(slab) * SLAB, vec2(1e-4));
	vec3 photo = ground_photo(counted ? UV : place) / ground_photo_gain;
	vec4 map = texture(ground_map, box_uv(NEAR_BOX, place));
	float bare = smoothstep(0.35, 0.65, map.b);
	// seen from above, the blotches of the detail pictures would repeat all over the airfield
	vec3 grain = mix(vec3(1.0), mix(detail(asphalt, place, 3.1), detail(concrete, place, 4.3), bare), mix(0.25, 1.0, exp(-length(VERTEX) / 90.0)));

	// Haze between the plane and the ground made the photo flat and tinted it. Its brightness goes to that of real surfaces.
	float light = dot(photo, LUMA);
	float around = max(dot(ground_photo_soft(place, 5.0), LUMA) / ground_photo_gain, 0.05);
	light = around * pow(max(light, 0.01) / around, 1.35);
	float tone = mix(0.018 + 0.40 * light, 0.57 * light, bare);
	vec3 tint = mix(mix(ASPHALT, CONCRETE, bare), photo / max(light, 0.02), 0.12);

	// slabs were poured on different days, lanes of asphalt rolled one after the other
	float near_view = 1.0 - smoothstep(0.25, 0.9, max(pixel.x / SLAB.x, pixel.y / SLAB.y));
	vec2 cell = floor(slab);
	float lane = floor(slab.x * 2.0);
	float slab_tone = 1.0 + 0.11 * (chance(cell) - 0.5) + 0.05 * (chance(vec2(cell.x, 7.0)) - 0.5) - 0.10 * step(0.975, chance(cell + 31.0));
	float lane_tone = 1.0 + 0.07 * (chance(vec2(lane, 3.0)) - 0.5);
	tone *= mix(1.0, mix(lane_tone, slab_tone, bare), near_view);

	// joints: a black seal, and beside it the dirt that tyres and water leave
	float ragged = dot(texture(concrete, place / 1.7).rgb, vec3(0.333)) / dot(textureLod(concrete, vec2(0.5), 20.0).rgb, vec3(0.333));
	vec2 away = (0.5 - abs(fract(slab) - 0.5)) * SLAB;
	float seal = max(covered(away.x, 0.022, pixel.x), covered(away.y, 0.016, pixel.y));
	vec2 dirty = exp(-away / 0.13) * (1.0 - smoothstep(vec2(0.1), vec2(0.8), pixel));
	float smear = max(dirty.x, 0.8 * dirty.y);
	float seam = covered((0.5 - abs(fract(slab.x * 2.0) - 0.5)) * SLAB.x * 0.5, 0.05, pixel.x) * smoothstep(0.92, 1.06, ragged);
	tone *= mix(1.0 - 0.45 * seam, (1.0 - 0.72 * seal) * (1.0 - 0.22 * smear * clamp(1.9 - ragged, 0.3, 1.5)), bare);

	// dirt is browner than the concrete, repairs are greyer
	vec3 wear = pow(vec3(mix(1.0, worn(slab), bare)), vec3(0.94, 1.0, 1.10));

	ALBEDO = tone * tint * mix(vec3(1.0), grain, 0.8) * wear;
	// soil and dead grass creep over the edge
	float inside = (map.r * 255.0 - 128.0) * 0.1;
	float patchy = dot(texture(concrete, place / 11.0).rgb, vec3(0.333)) / dot(textureLod(concrete, vec2(0.5), 20.0).rgb, vec3(0.333));
	float soil = 1.0 - smoothstep(-0.1, 0.45, inside + 1.5 * (ragged - 1.0) + 4.0 * (patchy - 1.0));
	ALBEDO = mix(ALBEDO, EARTH * grain, 0.55 * soil * step(-1.5, inside) * mix(0.4, 1.0, exp(-length(VERTEX) / 200.0)));

	vec3 bump = mix(texture(asphalt_relief, place / 3.1).rgb, texture(concrete_relief, place / 4.3).rgb, bare) * 2.0 - 1.0;
	vec3 lean = (VIEW_MATRIX * vec4(bump.x, 0.0, -bump.y, 0.0)).xyz;
	float water = ground_wetness > 0.0 ? puddles(place, standing) : 0.0;
	NORMAL = normalize(NORMAL + lean * 0.35 * (1.0 - ground_wetness * mix(0.55, 1.0, water)) * exp(-length(VERTEX) / 60.0));
	// rubber is smoother than the bare surface
	float rough = mix(0.62, 0.88, smoothstep(0.04, 0.16, tone)) - 0.25 * clamp(0.8 - wear.g, 0.0, 0.5);
	float shine = 0.35;
	vec3 color = ALBEDO;
	if (ground_wetness > 0.0) {
		make_wet(place, mix(0.60, 0.50, bare), water, color, rough, shine);
	}
	ALBEDO = color;
	ROUGHNESS = rough;
	SPECULAR = shine;
}
