shader_type spatial;
// Large shapes from tools/terminal: roofs, halls, decks, garages. UV: metres along and across the surface. UV2: joint width * 1000 + joint
// height * 10 in metres, and the kind of surface in the order of KINDS in tools/terminal/big.py. COLOR: paint, and in alpha the square root of
// the light that reaches the corner (tools/terminal/light.py), which takes the place of the engine's guess that all shade is alike.

#include "patterns.gdshaderinc"

// red and green slope, blue roughness, alpha shade; one layer for each pattern
uniform sampler2DArray detail : filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
// red patches, green chips, blue streaks, alpha scratches
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;
uniform sampler2D crowd : source_color, filter_linear_mipmap, repeat_disable;
uniform float now = 0.0; // seconds
global uniform float ground_wetness; // 0 dry, 1 after rain
uniform sampler2D rock : source_color, filter_linear_mipmap_anisotropic, repeat_enable, hint_default_white;

#include "../kit/lounge.gdshaderinc"

const int PAINT = 0;
const int PANEL = 1;
const int SEAM = 2;
const int MEMBRANE = 3;
const int CONCRETE = 4;
const int ASPHALT = 5;
const int SLATS = 6;
const int STEEL = 7;
const int LAMP = 8;
const int SKYLIGHT = 9;
const int GLAZING = 10;
const int FINS = 11;
const int PAVERS = 12;
const int PLANTS = 13;
const int DARK = 14;
const int BRICK = 15;
const int GATES = 16; // panes of a gate lounge, UV.y counts from its floor
const int TALL = 17; // the same where the hall is higher
const int SOIL = 18;
const int ROCK = 19; // UV.x along the wall, UV.y the height
const int LOW = 20; // panes of the satellite's lounge with its low ceiling and pale bars
const int KINDS = 21;
const int PATTERN[KINDS] = {0, 0, 0, 4, 7, 3, 0, 1, 0, 0, 0, 0, 7, 6, 0, 7, 0, 0, 7, 7, 0};
const float RELIEF[KINDS] = {0.4, 0.3, 0.3, 0.8, 1.0, 1.0, 0.3, 0.6, 0.0, 0.0, 0.0, 0.3, 1.0, 1.0, 0.0, 0.8, 0.0, 0.0, 1.6, 1.8, 0.0};
const float ROUGH[KINDS] = {0.42, 0.40, 0.40, 0.78, 0.90, 0.95, 0.55, 0.32, 0.4, 0.05, 0.05, 0.45, 0.88, 1.0, 1.0, 0.85, 0.05, 0.05, 1.0, 0.95, 0.05};
const float METAL[KINDS] = {0.0, 0.25, 0.30, 0.0, 0.0, 0.0, 0.0, 0.9, 0.0, 0.0, 0.0, 0.30, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
// how readily dirt stays
const float SOILS[KINDS] = {0.6, 0.5, 0.45, 1.0, 1.0, 0.6, 0.3, 0.3, 0.0, 0.2, 0.0, 0.5, 1.0, 0.0, 0.0, 0.7, 0.0, 0.0, 0.0, 0.0, 0.0};
const vec3 DUST = vec3(0.150, 0.135, 0.110);
const vec3 SOOT = vec3(0.035, 0.032, 0.028);
const float STOREY = 4.6; // from floor to floor behind the glass of a hall, metres
const float DEEP = 9.0; // from the glass to the wall behind it
const float INSIDE = 0.16; // the light in a hall against daylight
const float LOUNGE = 8.2; // from the floor of a new concourse to its ceiling, in its high hall, and from the glass to the far side of its walkway
const float HIGH_LOUNGE = 11.7;
const float LOW_LOUNGE = 4.5;
const float ACROSS = 14.5;
const float BURNING = 2.4;
const float ROCK_SIZE = 5.75; // metres that the picture of the rock shows
// Where little of the sky shows, most light comes back from sunlit walls and paving. This is their colour against that of the sky.
const vec3 BOUNCED = vec3(1.09, 0.99, 0.78);

varying flat int kind;
varying flat vec2 joint;
varying vec3 paint;
varying float light;
varying vec3 out_way;

void vertex() {
	kind = int(UV2.y + 0.5);
	joint = vec2(floor(UV2.x / 100.0 + 0.001), mod(UV2.x + 0.01, 100.0)) * 0.1;
	paint = linear_colour(COLOR.rgb);
	light = COLOR.a;
	out_way = NORMAL;
}

// the share of a pixel on a joint, and the number of the piece between the joints
float jointed(vec2 at, vec2 blur, float wide, out vec2 piece) {
	piece = vec2(0.0);
	float line = 0.0;
	if (joint.x > 0.05) {
		line = stripes(at.x, joint.x, -wide * 0.5, wide, blur.x);
		piece.x = floor(at.x / joint.x);
	}
	if (joint.y > 0.05) {
		line = max(line, stripes(at.y, joint.y, -wide * 0.5, wide, blur.y));
		piece.y = floor(at.y / joint.y);
	}
	return line;
}

// what a line of sight meets in a hall behind the glass: x along the wall, y up, z into the hall
vec3 hall(vec2 spot, vec3 way, vec2 blur) {
	float into = max(way.z, 0.03);
	float level = mod(spot.y, STOREY);
	float to_far = DEEP / into;
	float to_level = way.y > 0.0 ? (STOREY - 0.7 - level) / max(way.y, 1e-4) : level / max(-way.y, 1e-4);
	float reach = clamp(min(to_far, to_level), 0.0, 60.0);
	vec3 hit = vec3(spot, 0.0) + way * reach;
	float daylight = exp(-hit.z * 0.35);
	float soft = max(blur.x, blur.y) * (1.0 + hit.z * 0.2) + 0.01;
	if (level > STOREY - 0.7) {
		return vec3(0.10); // the edge of the floor above
	}
	if (to_level < to_far && way.y > 0.0) {
		float lamp = stripes(hit.x, 3.0, 0.6, 1.8, soft) * stripes(hit.z, 2.4, 1.0, 0.25, soft);
		return mix(vec3(0.55, 0.54, 0.50) * (0.4 + daylight), vec3(6.0, 5.6, 4.8), lamp);
	}
	if (to_level < to_far) {
		return vec3(0.40, 0.37, 0.33) * (0.5 + 2.6 * daylight);
	}
	float cell = hash(vec2(floor(hit.x / 6.0), floor(spot.y / STOREY)));
	vec3 back = mix(vec3(0.42, 0.30, 0.20), vec3(0.50, 0.50, 0.48), step(0.5, cell));
	back = mix(back, vec3(1.6, 1.7, 1.9), stripes(hit.x, 6.0, 1.0, 3.4, soft) * band(mod(hit.y, STOREY), 1.2, 2.6, soft) * step(0.62, cell));
	return back * 0.9;
}

void fragment() {
	vec2 blur = max(fwidth(UV), vec2(0.0005));
	vec4 fine = texture(detail, vec3(UV / 0.5, float(PATTERN[kind])));
	vec4 dirt = texture(grime, UV / 2.0);
	vec4 broad = texture(grime, UV / 9.7 + 0.31);
	float upward = clamp(out_way.y, 0.0, 1.0);
	float upright = 1.0 - abs(out_way.y);
	// at the edge of a triangle that is thinner than a pixel, a value between its corners can run far out of their range
	float lit = clamp(light, 0.0, 1.0);
	vec3 colour = clamp(paint, vec3(0.0), vec3(1.0)) * mix(1.0, fine.a, 0.6);
	float rough = ROUGH[kind] * (0.75 + 0.5 * fine.b);
	float metal = METAL[kind];
	float specular = 0.5;
	vec3 glow = vec3(0.0);
	vec2 slope = (fine.rg * 2.0 - 1.0) * RELIEF[kind];
	vec2 piece = vec2(0.0);
	float shade = 1.0;

	if (kind == PANEL || kind == BRICK) {
		float line = jointed(UV, blur, kind == BRICK ? 0.012 : 0.018, piece);
		float own = hash(piece + floor(paint.rg * 97.0));
		colour *= 0.95 + 0.10 * own;
		slope += (vec2(own, hash(piece + 5.3)) - 0.5) * 0.02;
		shade = 1.0 - 0.75 * line;
	} else if (kind == SEAM) {
		float line = stripes(UV.x, joint.x, -0.02, 0.04, blur.x);
		float side = stripes(UV.x, joint.x, 0.02, 0.03, blur.x);
		slope.x += (line - side) * 0.5 * clamp(1.4 - blur.x * 6.0, 0.0, 1.0);
		shade = 1.0 - 0.22 * side;
		colour *= 0.96 + 0.08 * hash(vec2(floor(UV.x / joint.x), floor(UV.y / 9.0)));
	} else if (kind == MEMBRANE) {
		float line = jointed(UV, blur, 0.10, piece);
		colour *= (0.96 + 0.07 * hash(piece)) * (1.0 - 0.10 * line);
		// water that stood on the roof leaves dust. It shows much less on a dark roof, or the roof looks like camouflage from the air
		float pond = smoothstep(0.45, 0.80, broad.r);
		colour = mix(colour, DUST * 1.6, pond * mix(0.05, 0.24, smoothstep(0.04, 0.45, colour.g)) * upward);
	} else if (kind == CONCRETE || kind == PAVERS) {
		float line = jointed(UV, blur, kind == PAVERS ? 0.008 : 0.015, piece);
		colour *= 0.94 + 0.12 * hash(piece + 2.7);
		shade = 1.0 - 0.6 * line;
	} else if (kind == ASPHALT) {
		colour *= 0.85 + 0.3 * broad.r;
	} else if (kind == SLATS) {
		// narrow boards of metal printed like wood, with a dark gap between them
		float board = 0.13;
		float gap = stripes(UV.y, board, 0.0, 0.018, blur.y);
		vec2 plank = vec2(floor(UV.y / board), floor(UV.x / 3.6 + hash(vec2(floor(UV.y / board), 1.0))));
		float near = clamp(1.6 - blur.y * 12.0, 0.0, 1.0);
		colour *= mix(1.0, 0.82 + 0.36 * hash(plank), near);
		colour *= mix(1.0, 0.86 + 0.28 * soft_noise(vec2(UV.x * 1.3, UV.y * 55.0)), near);
		shade = 1.0 - 0.85 * gap;
	} else if (kind == STEEL) {
		float line = jointed(UV, blur, 0.01, piece);
		shade = 1.0 - 0.6 * line;
	} else if (kind == LAMP) {
		glow = colour * BURNING;
	} else if (kind == FINS) {
		float place = fract(UV.x / joint.x);
		float wave = clamp(1.5 - blur.x / joint.x * 3.0, 0.0, 1.0);
		slope.x += (place < 0.5 ? 0.55 : -0.55) * wave;
		shade = mix(0.72, 0.45 + 0.75 * smoothstep(0.0, 0.5, abs(place - 0.5) * 2.0), wave);
	} else if (kind == PLANTS) {
		float leaf = soft_noise(UV * 3.1) * 0.6 + soft_noise(UV * 13.0) * 0.4;
		colour *= 0.45 + 1.1 * leaf;
	} else if (kind == SOIL) {
		// damp hollows, dry humps and the tracks of heavy machines
		float damp = soft_noise(UV * 0.09) * 0.55 + soft_noise(UV * 0.41) * 0.45;
		float ruts = smoothstep(0.62, 0.72, soft_noise(vec2(UV.x * 0.11 + UV.y * 0.05, UV.y * 1.3 - UV.x * 0.5))) * smoothstep(0.35, 0.6, damp);
		colour *= mix(1.22, 0.62, smoothstep(0.30, 0.72, damp)) * (0.86 + 0.28 * soft_noise(UV * 5.0));
		colour = mix(colour, colour * vec3(0.62, 0.60, 0.60), ruts * 0.8);
	} else if (kind == ROCK) {
		vec3 even = vec3(0.333);
		float middle = dot(textureLod(rock, vec2(0.5), 20.0).rgb, even);
		vec3 stone = texture(rock, UV / ROCK_SIZE).rgb / middle;
		colour *= pow(mix(vec3(dot(stone, even)), stone, 0.3), vec3(0.9));
		// water runs down from the edge and leaves dark streaks and pale lime
		float run = soft_noise(vec2(UV.x * 0.8, UV.y * 0.07)) * 0.6 + soft_noise(vec2(UV.x * 3.1, UV.y * 0.16)) * 0.4;
		colour *= mix(1.0, 0.58, smoothstep(0.52, 0.80, run) * upright);
		colour = mix(colour, vec3(0.42, 0.41, 0.37), (1.0 - smoothstep(0.20, 0.42, run)) * 0.30 * upright);
	} else if (kind == SKYLIGHT || kind == GLAZING || kind == GATES || kind == TALL || kind == LOW) {
		float bars = jointed(UV, blur, kind == SKYLIGHT ? 0.09 : 0.075, piece);
		vec3 behind = kind == SKYLIGHT ? colour : vec3(0.0);
		if (kind != SKYLIGHT) {
			vec3 up = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
			vec3 along = normalize(cross(up, NORMAL));
			vec3 way = vec3(dot(-VIEW, along), dot(-VIEW, up), dot(VIEW, NORMAL));
			if (kind == GLAZING) {
				behind = hall(UV, way, blur) * INSIDE * colour * 1.8;
			} else {
				float turn = (length(dFdx(way)) + length(dFdy(way))) * 0.5;
				float ceiling = kind == TALL ? HIGH_LOUNGE : kind == LOW ? LOW_LOUNGE : LOUNGE;
				behind = lounge(UV, way, ceiling, ACROSS, length(VERTEX), turn, blur.x + blur.y) * INSIDE * colour;
			}
		}
		float pane = hash(piece + 9.1);
		slope = (vec2(pane, hash(piece + 4.4)) - 0.5) * 0.012 * (1.0 - bars);
		vec3 bar_colour = kind == SKYLIGHT ? vec3(0.55, 0.56, 0.56) : kind == LOW ? vec3(0.46, 0.47, 0.47) : vec3(0.030, 0.032, 0.035);
		colour = mix(kind == SKYLIGHT ? behind : vec3(0.006, 0.010, 0.010), bar_colour, bars);
		glow = kind == SKYLIGHT ? vec3(0.0) : behind * (1.0 - bars);
		rough = mix(0.04, 0.45, bars);
		specular = mix(0.75, 0.5, bars);
		metal = 0.0;
	}

	// rain washes dust down walls, and dust settles on what lies flat
	float streaks = smoothstep(0.45, 0.95, texture(grime, UV / vec2(2.6, 7.0)).b) * upright;
	float settled = 0.30 * smoothstep(0.35, 0.85, broad.r) * (0.4 + 0.6 * upward) + 0.12 * dirt.r;
	float soil = clamp((settled + streaks * 0.30) * SOILS[kind], 0.0, 0.8);
	colour = mix(colour, mix(DUST, SOOT, 0.5 * upright), soil * 0.55);
	rough = mix(rough, 0.92, soil * 0.6);
	metal *= 1.0 - soil * 0.7;

	// the pattern's slope, laid along the surface with the screen's own differences
	vec3 step_x = dFdx(VERTEX);
	vec3 step_y = dFdy(VERTEX);
	vec2 along_x = dFdx(UV);
	vec2 along_y = dFdy(UV);
	vec3 across_y = cross(step_y, NORMAL);
	vec3 across_x = cross(NORMAL, step_x);
	vec3 first = across_y * along_x.x + across_x * along_y.x;
	vec3 second = across_y * along_x.y + across_x * along_y.y;
	float size = inversesqrt(max(max(dot(first, first), dot(second, second)), 1e-20));
	NORMAL = normalize(NORMAL + (first * slope.x + second * slope.y) * size);

	// rain reaches what lies flat under the open sky
	float soaked = ground_wetness * smoothstep(0.7, 0.95, out_way.y) * smoothstep(0.75, 0.95, lit) * (1.0 - metal);
	colour *= mix(1.0, 0.6, soaked);
	rough = mix(rough, 0.34, soaked * (1.0 - 0.5 * broad.r));

	ALBEDO = colour * shade * mix(vec3(1.0), BOUNCED, 0.7 * (1.0 - lit * lit) * (0.5 + 0.5 * out_way.y));
	METALLIC = metal;
	ROUGHNESS = clamp(rough, 0.04, 1.0);
	SPECULAR = specular;
	EMISSION = glow;
	AO = lit * lit;
	AO_LIGHT_AFFECT = 0.0;
}
