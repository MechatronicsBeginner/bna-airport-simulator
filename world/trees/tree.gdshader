shader_type spatial;
render_mode cull_disabled, world_vertex_coords;
// One card a tree: it turns to the camera around the vertical and is lit by the direction stored in the relief picture.
// The instance transform holds the foot and the size; INSTANCE_CUSTOM the atlas cell, the tint, a chance for mirroring, and how many
// trees stand side by side on the card.

#include "res://world/terrain/ground_photo.gdshaderinc"

const vec2 CELLS = vec2(4.0, 3.0); // columns and rows of the atlas
const float CELL = 512.0; // pixels along one side

uniform sampler2D colour_atlas : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief_atlas : filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 mean_colour[12];
uniform float shadow_reach = 400.0; // metres from the camera
uniform float photo_pull = 0.5;
// 0 always there, 1 a single tree under an approach, 2 a card for a whole group there. The one turns into the other tree by tree.
instance uniform float layer = 0.0;
uniform vec2 regrouped = vec2(2200.0, 2700.0); // metres from the camera

varying vec2 on_card; // in trees from the left, and from the top
varying flat float several;
varying flat float seed;
varying flat vec2 cell;
varying flat vec3 card_right;
varying flat vec3 card_front;
varying flat vec3 pull;

void vertex() {
	vec3 foot = MODEL_MATRIX[3].xyz;
	float wide = length(MODEL_MATRIX[0].xyz);
	float tall = length(MODEL_MATRIX[1].xyz);
	float kind = INSTANCE_CUSTOM.x;
	float tint = INSTANCE_CUSTOM.y;
	vec2 towards = CAMERA_POSITION_WORLD.xz - foot.xz;
	vec3 push = vec3(0.0);
	if (IN_SHADOW_PASS) {
		// the shadow card faces the sun, and stands a little behind so that a tree does not black itself out
		towards = INV_VIEW_MATRIX[2].xz;
		push = -vec3(towards.x, 0.0, towards.y) / max(length(towards), 0.001) * wide * 0.35;
		if (distance(foot.xz, MAIN_CAM_INV_VIEW_MATRIX[3].xz) > shadow_reach) {
			tall = 0.0;
			wide = 0.0;
		}
	}
	if (layer > 0.5) {
		float grouped = smoothstep(regrouped.x, regrouped.y, distance(foot.xz, MAIN_CAM_INV_VIEW_MATRIX[3].xz));
		bool in_group = fract(tint * 5.13 + INSTANCE_CUSTOM.z * 3.7) < grouped;
		if (in_group != (layer > 1.5)) {
			tall = 0.0;
			wide = 0.0;
		}
	}
	towards /= max(length(towards), 0.001);
	card_front = vec3(towards.x, 0.0, towards.y);
	card_right = vec3(towards.y, 0.0, -towards.x);
	seed = INSTANCE_CUSTOM.z;
	several = max(INSTANCE_CUSTOM.w, 1.0);
	VERTEX = foot + push + card_right * (UV.x - 0.5) * wide + vec3(0.0, (1.0 - UV.y) * tall, 0.0);
	NORMAL = card_front;
	on_card = vec2(UV.x * several, UV.y);
	cell = vec2(mod(kind, CELLS.x), floor(kind / CELLS.x + 0.01));

	// the colour of the ground about ten metres around the foot
	vec2 place = vec2(foot.x, -foot.z);
	vec3 ground = ground_photo_soft(place, 4.0);
	// pulled by the ratio to the kind's mean, so that bark and twigs keep their contrast
	pull = mix(vec3(1.0), clamp(ground / max(mean_colour[int(kind + 0.5)], vec3(0.01)), vec3(0.3), vec3(2.0)), photo_pull);
	// no two trees quite alike
	pull *= mix(0.8, 1.2, fract(tint * 7.31)) * mix(vec3(0.94, 1.0, 1.04), vec3(1.07, 1.0, 0.92), fract(tint * 3.17));
}

float scatter(vec2 at) {
	vec3 p = fract(vec3(at.xyx) * 0.1031);
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}

void fragment() {
	// each tree on a shared card has its own size and may be mirrored
	float number = min(floor(on_card.x), several - 1.0);
	float chance = scatter(vec2(seed * 91.7 + number * 3.1, number * 5.3 + 1.7));
	float mirrored = fract(chance * 7.13) < 0.5 ? -1.0 : 1.0;
	vec2 grown = several > 1.5 ? vec2(mix(0.78, 1.0, fract(chance * 3.7)), mix(0.68, 1.0, chance)) : vec2(1.0);
	vec2 in_cell = vec2((on_card.x - number - 0.5) * mirrored / grown.x + 0.5, 1.0 - (1.0 - on_card.y) / grown.y);
	if (in_cell.x < 0.0 || in_cell.x > 1.0 || in_cell.y < 0.0) {
		discard;
	}
	// from the card, as the trees on it end abruptly
	vec2 texels = on_card * CELL;
	float mip = max(0.0, 0.5 * log2(max(dot(dFdx(texels), dFdx(texels)), dot(dFdy(texels), dFdy(texels)))));
	// a smaller picture of fine twigs is thin grey: lift it so that the crown keeps its cover
	vec2 inset = vec2(min(0.5 * exp2(mip), 24.0) / CELL);
	vec2 uv = (cell + clamp(in_cell, inset * vec2(1.0, 0.25), 1.0 - inset * vec2(1.0, 0.25))) / CELLS;
	vec2 dx = dFdx(on_card) / CELLS;
	vec2 dy = dFdy(on_card) / CELLS;
	vec4 colour = textureGrad(colour_atlas, uv, dx, dy);
	vec4 relief = textureGrad(relief_atlas, uv, dx, dy);
	float cover = colour.a * (1.0 + min(mip, 5.0) * 0.05);
	// close up a clean edge; further away a fine grain, so that half cover stays half cover
	float grain = scatter(floor(texels / max(exp2(floor(mip)), 1.0)) + cell * 37.0);
	ALPHA = cover;
	ALPHA_SCISSOR_THRESHOLD = mix(0.35, mix(0.2, 0.75, grain), clamp(mip - 0.3, 0.0, 1.0));

	float up = 1.0 - in_cell.y;
	// bushes are foot all over, so they keep more light
	float bush = step(abs(cell.x - 1.0) + abs(cell.y - 2.0), 0.1);
	float foot_shade = mix(mix(0.55, 0.8, bush), 1.0, smoothstep(0.0, 0.35, up));
	vec3 lit = colour.rgb * pull;
	// winter light: nothing in a December wood is strongly coloured
	lit = mix(vec3(dot(lit, vec3(0.3, 0.55, 0.15))), lit, 0.82);
	ALBEDO = lit * foot_shade * mix(0.55, 1.0, relief.a) * mix(1.0, WET_TURF, ground_wetness);
	vec3 n = relief.rgb * 2.0 - 1.0;
	vec3 world = normalize(card_right * n.x * mirrored + vec3(0.0, n.y + 0.15, 0.0) + card_front * n.z);
	NORMAL = normalize((VIEW_MATRIX * vec4(world, 0.0)).xyz);
	BACKLIGHT = ALBEDO * 0.4;
	ROUGHNESS = 1.0;
	SPECULAR = 0.05;
	AO = mix(0.4, 1.0, relief.a) * foot_shade;
	AO_LIGHT_AFFECT = 0.25;
}
