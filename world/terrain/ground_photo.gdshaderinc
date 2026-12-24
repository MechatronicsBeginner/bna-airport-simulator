// The aerial photos and the close-up detail that every ground surface shares.
// `place` is east and north in metres from the airport reference point.

const vec3 NEAR_BOX = vec3(-3040.0, 2740.0, 6080.0); // west edge, north edge, size in metres
const vec3 MID_BOX = vec3(-6080.0, 5780.0, 12160.0);
const vec3 FAR_BOX = vec3(-11900.0, 11900.0, 23800.0);

global uniform float ground_photo_gain;
global uniform float ground_wetness; // 0 dry, 1 after rain

uniform sampler2D photo_near : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D photo_mid : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D photo_far : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
// tools/ground/build_puddles.py. Red: the share of the ground that lies lower than this spot. Blue: patches that dry sooner.
uniform sampler2D puddle_map : filter_linear_mipmap_anisotropic, repeat_enable;

vec2 box_uv(vec3 box, vec2 place) {
	return vec2(place.x - box.x, box.y - place.y) / box.z;
}

// 1 well inside a map, 0 at its edge and beyond
float share_of(vec3 box, vec2 place) {
	vec2 uv = box_uv(box, place);
	vec2 edge = min(uv, 1.0 - uv);
	return smoothstep(0.0, 0.02, min(edge.x, edge.y));
}

float near_share(vec2 place) {
	return share_of(NEAR_BOX, place);
}

float mid_share(vec2 place) {
	return share_of(MID_BOX, place);
}

// Air between the camera plane and the ground adds blue. Measured on tyre rubber and white roofs, which are neutral.
// In deep shadow hardly anything but that blue is left, and taking it away would turn the ground dark red. There only
// the brightness of the photo counts, with the colour of bare earth.
vec3 without_air(vec3 color) {
	vec3 clear = max((color - vec3(0.0, 0.035, 0.047)) * vec3(1.0, 1.05, 1.069), vec3(0.004));
	float light = dot(color, vec3(0.2126, 0.7152, 0.0722));
	vec3 shadow = max(light - 0.026, 0.004) * vec3(1.06, 1.0, 0.86);
	return mix(shadow, clear, smoothstep(0.02, 0.11, light));
}

vec3 ground_photo(vec2 place) {
	vec3 far_color = texture(photo_far, box_uv(FAR_BOX, place)).rgb;
	vec3 mid_color = texture(photo_mid, box_uv(MID_BOX, place)).rgb;
	vec3 near_color = texture(photo_near, box_uv(NEAR_BOX, place)).rgb;
	return without_air(mix(mix(far_color, mid_color, mid_share(place)), near_color, near_share(place))) * ground_photo_gain;
}

// the same without the finest detail, for shaders that need the colour of a wider spot; `blur` counts halvings of the near photo
vec3 ground_photo_soft(vec2 place, float blur) {
	vec3 far_color = textureLod(photo_far, box_uv(FAR_BOX, place), max(blur - 2.0, 0.0)).rgb;
	vec3 mid_color = textureLod(photo_mid, box_uv(MID_BOX, place), max(blur - 1.0, 0.0)).rgb;
	vec3 near_color = textureLod(photo_near, box_uv(NEAR_BOX, place), blur).rgb;
	return without_air(mix(mix(far_color, mid_color, mid_share(place)), near_color, near_share(place))) * ground_photo_gain;
}

// The photos were sharpened and compressed, which leaves spots of cyan, pink and bright yellow a few metres wide. Where that
// would show from close by, the colour comes from a wider spot and stays between olive, straw, clay and grey. The brightness
// is still that of the sharp picture.
const float TINT_SPOT = 5.0; // metres
const vec2 TINT = vec2(1.07, 0.72); // red and blue for each part of green, in the middle of those colours
const vec2 TINT_RANGE = vec2(0.19, 0.34);

vec3 calm(vec3 sharp, vec3 wide) {
	const vec3 light = vec3(0.2126, 0.7152, 0.0722);
	vec2 tint = TINT + TINT_RANGE * tanh((wide.rb / max(wide.g, 0.004) - TINT) / TINT_RANGE);
	vec3 colour = vec3(tint.x, 1.0, tint.y);
	return colour * dot(sharp, light) / dot(colour, light);
}

// `flat_x` and `flat_y` are how far `place` moves from one pixel to the next
vec3 ground_photo_calm(vec2 place, vec2 flat_x, vec2 flat_y) {
	const vec2 down = vec2(1.0, -1.0);
	flat_x *= down * max(TINT_SPOT / max(length(flat_x), 1.0e-4), 1.0);
	flat_y *= down * max(TINT_SPOT / max(length(flat_y), 1.0e-4), 1.0);
	vec3 far_color = textureGrad(photo_far, box_uv(FAR_BOX, place), flat_x / FAR_BOX.z, flat_y / FAR_BOX.z).rgb;
	vec3 mid_color = textureGrad(photo_mid, box_uv(MID_BOX, place), flat_x / MID_BOX.z, flat_y / MID_BOX.z).rgb;
	vec3 near_color = textureGrad(photo_near, box_uv(NEAR_BOX, place), flat_x / NEAR_BOX.z, flat_y / NEAR_BOX.z).rgb;
	vec3 wide = without_air(mix(mix(far_color, mid_color, mid_share(place)), near_color, near_share(place)));
	return calm(ground_photo(place), wide);
}

const float PUDDLE_TILE = 96.0; // metres that the picture of the hollows covers
const float WET_TURF = 0.74; // what rain leaves of the brightness of grass and soil
const float WATER_SHINE = 0.36; // water mirrors 2% of the light that falls straight on it

// The share of a spot that stands under water after rain. `standing` is 1 on level ground and less where it can run off.
// A second look at the same picture, turned and larger, fills some hollows more than others, so that the tiles do not show.
float puddles(vec2 place, float standing) {
	vec2 turned = vec2(place.x * 0.8 - place.y * 0.6, place.x * 0.6 + place.y * 0.8);
	vec2 at = place / PUDDLE_TILE;
	float broad = texture(puddle_map, turned / (PUDDLE_TILE * 4.7)).r;
	float level = standing * mix(0.30, 0.01, smoothstep(0.15, 0.85, broad));
	float lower = texture(puddle_map, at).r;
	float under = 1.0 - smoothstep(level - 0.006, level + 0.006, lower);
	// too far away for single puddles only their share of the ground is left
	return mix(under, level, smoothstep(1.5, 4.5, textureQueryLod(puddle_map, at).x)) * step(0.001, standing);
}

// Rain on a surface. Pores full of water let light in and less of it out again: `soaked` is what is left of the brightness.
// The film on top shines softly, and where water stands it mirrors.
void make_wet(vec2 place, float soaked, float water, inout vec3 color, inout float roughness, inout float specular) {
	float drying = smoothstep(0.55, 1.0, texture(puddle_map, place / (PUDDLE_TILE * 0.61) + 0.37).b) * (1.0 - water);
	float left = mix(soaked, mix(soaked, 1.0, 0.45), drying) * mix(1.0, 0.8, water);
	// what is darker by many small reflections inside is also stronger in colour
	color = mix(color, left * pow(max(color, vec3(1.0e-4)), vec3(1.0, 1.02, 1.06)), ground_wetness);
	roughness = mix(roughness, mix(mix(0.32, 0.55, drying), 0.05, water), ground_wetness);
	specular = mix(specular, WATER_SHINE, ground_wetness);
}

// a photographed surface as a multiplier around 1, mixed from two sizes so that the tiles do not show
vec3 detail(sampler2D picture, vec2 place, float size) {
	vec2 turned = vec2(place.x * 0.8 - place.y * 0.6, place.x * 0.6 + place.y * 0.8);
	vec3 middle = textureLod(picture, vec2(0.5), 20.0).rgb;
	vec3 close = texture(picture, place / size).rgb / middle;
	vec3 wide = texture(picture, turned / (size * 5.3)).rgb / middle;
	return close * mix(vec3(1.0), wide, 0.55);
}

// Clumps of a third of a metre to a few metres. Seen low across a field they break up the photo, whose pixels
// would smear into streaks there, and they stand in for the blades beyond the last drawn grass.
float clumps(sampler2D picture, vec2 place) {
	vec2 turned = vec2(place.x * 0.6 + place.y * 0.8, place.y * 0.6 - place.x * 0.8);
	vec3 even = vec3(0.333);
	float middle = dot(textureLod(picture, vec2(0.5), 20.0).rgb, even);
	float small = dot(texture(picture, place / 8.3).rgb, even) / middle;
	float large = dot(texture(picture, turned / 29.0).rgb, even) / middle;
	return pow(small, 1.6) * pow(large, 1.4);
}

// Grass and bare earth: the photo's colour with blades and clumps from close pictures. `away` is the distance from the eye.
vec3 turf(sampler2D dry, sampler2D green, vec3 photo, vec2 place, float away) {
	float fresh = smoothstep(-0.01, 0.035, photo.g - photo.r);
	float grass = smoothstep(0.015, 0.07, max(photo.r, photo.g) - photo.b);
	vec3 close = mix(detail(dry, place, 2.6), detail(green, place, 2.6), fresh);
	vec3 colour = photo * mix(vec3(1.0), close, 0.75 * exp(-away / 900.0) * mix(0.35, 1.0, grass));
	return colour * mix(1.0, clumps(dry, place), exp(-away / 2500.0) * mix(0.25, 1.0, grass));
}

// Worn asphalt of yards, car parks and small roads. The photo gives its broad colour, but shows it paler than the runways'
// asphalt beside it, because these places are full of light gravel and glitter. `away` is the distance from the eye.
vec3 worn_asphalt(sampler2D picture, vec3 photo, vec2 place, float away) {
	float light = dot(photo, vec3(0.2126, 0.7152, 0.0722));
	vec3 close = mix(vec3(1.0), detail(picture, place, 3.1), 0.75 * exp(-away / 140.0));
	vec3 wide = mix(vec3(1.0), detail(picture, place, 41.0), 0.2);
	return mix(photo, vec3(light), 0.35) * 0.74 * close * wide;
}
