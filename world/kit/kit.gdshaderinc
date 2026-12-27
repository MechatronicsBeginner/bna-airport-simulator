// One material for every finished model from tools/workshop: ramp vehicles, jet bridges and what stands around them.
// UV: place in the model's wear map. UV2: metres along the part. COLOR: paint, and in its alpha what the surface is made of,
// in the order of KINDS in tools/workshop/bench.py. Every copy has its own `look`: its paint, and how old it is (0 new, 1 worn out).
// With MANY it stands in the custom data of a MultiMesh.

#ifdef MANY
#define LOOK INSTANCE_CUSTOM
#else
instance uniform vec4 look = vec4(0.8, 0.8, 0.8, 0.5);
#define LOOK look
#endif
#ifndef MANY
// where the mirror behind yellow lamps looks, in radians clockwise from north, while they burn. -1 while they are off
instance uniform float beacon : instance_index(5) = -1.0;
#endif
// 1 for the smooth, clean paint of road cars, 0 for machines that work on a ramp
uniform float polish = 0.0;
#ifdef ROLLING
// metres the wheels have rolled, and how far the front ones are turned to the left, in radians
instance uniform vec2 rolling = vec2(0.0);
#include "lift.gdshaderinc"
#endif

// red daylight, green rubbed edges, blue dirt in corners, alpha closeness to the upper edge of a wall
uniform sampler2D wear_map : filter_linear_mipmap_anisotropic, repeat_disable, hint_default_white;
// red and green slope, blue roughness, alpha shade; one layer for each pattern
uniform sampler2DArray detail : filter_linear_mipmap_anisotropic, repeat_enable;
// red patches, green chips, blue streaks, alpha scratches
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable;

const float DETAIL_SIZE = 0.5; // metres that one picture of the pattern covers
const float GRIME_SIZE = 2.0;

const int PAINT = 0;
const int COAT = 1;
const int LAMP = 7;
const int RED = 8;
const int AMBER = 9;
const int HAZARD = 12;
const int SCREEN = 14;
const int BURNER = 18;
const int PRECAST = 19;
const int KINDS = 20;
// paint, coat, plastic, rubber, steel, zinc, chrome, lamp, red, amber, vinyl, tread, hazard, concrete, screen, cloth, alloy, dark, light, precast
const int PATTERN[KINDS] = {0, 0, 4, 3, 1, 2, 0, 0, 0, 0, 4, 5, 0, 7, 0, 6, 1, 0, 0, 7};
const float RELIEF[KINDS] = {0.6, 0.6, 0.7, 1.0, 1.0, 0.8, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.6, 1.0, 0.0, 1.0, 0.5, 0.0, 0.0, 0.5};
const float ROUGH[KINDS] = {0.34, 0.46, 0.55, 0.88, 0.52, 0.50, 0.10, 0.20, 0.14, 0.14, 0.50, 0.46, 0.46, 0.92, 0.25, 0.92, 0.36, 1.0, 0.30, 0.86};
const float METAL[KINDS] = {0.0, 0.0, 0.0, 0.0, 0.85, 0.80, 1.0, 0.85, 0.0, 0.0, 0.0, 0.80, 0.0, 0.0, 0.0, 0.0, 0.90, 0.0, 0.0, 0.0};
// how far edges rub through to the metal, and how readily dirt stays
const float RUBS[KINDS] = {1.0, 1.0, 0.25, 0.0, 0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.3, 1.0, 0.0, 0.0, 0.0, 0.2, 0.0, 0.0, 0.0};
const float SOILS[KINDS] = {1.0, 1.0, 1.0, 1.0, 0.8, 0.6, 0.2, 0.25, 0.3, 0.3, 0.7, 1.0, 1.0, 1.0, 0.2, 1.0, 0.5, 0.0, 0.0, 0.7};

const float BURNING = 1.6;
// a turning lamp: how much its glass glows all round and where the beam leaves it, and how narrow the beam is
const float GLOWS = 0.5;
const float BEAMS = 9.0;
const float BEAM = 10.0;
const vec3 DUST = vec3(0.150, 0.130, 0.105);
const vec3 GREASE = vec3(0.022, 0.019, 0.016);
const vec3 BARE = vec3(0.30, 0.29, 0.28);
const vec3 RUST = vec3(0.155, 0.062, 0.026);

varying flat int kind;
varying vec3 paint;
varying float age;
varying vec3 out_way;

void vertex() {
	kind = int(COLOR.a * 255.0 + 0.5);
	// corner colours arrive as numbers from 0 to 1 as they were written: linear light is worked out here, once
	paint = COLOR.rgb * (kind == PAINT || kind == PRECAST ? LOOK.rgb : vec3(1.0));
	paint = pow(paint, vec3(2.2));
	age = LOOK.a;
#ifdef ROLLING
	// CUSTOM0: the middle of the corner's wheel and its radius, negative when it steers
	if (CUSTOM0.w != 0.0) {
		float turned = rolling.x / abs(CUSTOM0.w);
		mat3 roll = mat3(vec3(1.0, 0.0, 0.0), vec3(0.0, cos(turned), -sin(turned)), vec3(0.0, sin(turned), cos(turned)));
		float left = CUSTOM0.w < 0.0 ? rolling.y : 0.0;
		mat3 steer = mat3(vec3(cos(left), 0.0, -sin(left)), vec3(0.0, 1.0, 0.0), vec3(sin(left), 0.0, cos(left)));
		VERTEX = CUSTOM0.xyz + steer * roll * (VERTEX - CUSTOM0.xyz);
		NORMAL = steer * roll * NORMAL;
	} else if (lifts) {
		lower_box(VERTEX, NORMAL);
	}
#endif
	out_way = NORMAL;
}

void fragment() {
	vec4 wear = texture(wear_map, UV);
	vec4 fine = texture(detail, vec3(UV2 / DETAIL_SIZE, float(PATTERN[kind])));
	vec4 dirt = texture(grime, UV2 / GRIME_SIZE);
	float broad = texture(grime, UV2 / (GRIME_SIZE * 3.7) + 0.31).r;
	vec3 colour = clamp(paint, vec3(0.0), vec3(1.0)); // see big.gdshader
	float rough = ROUGH[kind] * (0.6 + 0.8 * fine.b);
	float metal = METAL[kind];

	if (kind == PAINT) {
		rough = mix(rough, 0.13, polish);
		// grey paints of road cars have metal flakes in them
		float tone = max(paint.r, max(paint.g, paint.b));
		float grey = 1.0 - smoothstep(0.03, 0.12, (tone - min(paint.r, min(paint.g, paint.b))) / (tone + 0.01));
		metal = 0.55 * polish * grey * smoothstep(0.03, 0.08, tone) * (1.0 - smoothstep(0.45, 0.60, tone));
	}
	if (kind == HAZARD) {
		float band = fract((UV2.x + UV2.y) / 0.20);
		float soft = fwidth((UV2.x + UV2.y) / 0.20) + 0.004;
		colour = mix(vec3(0.80, 0.42, 0.012), vec3(0.012), smoothstep(0.5 - soft, 0.5 + soft, band) - smoothstep(1.0 - soft, 1.0, band));
	}
	if (kind == LAMP) {
		// a lamp is a mirror behind ribbed glass
		vec2 rib = abs(fract(UV2 / vec2(0.014, 0.022)) - 0.5);
		colour *= 0.50 + 0.9 * rib.x * (0.6 + 0.8 * rib.y);
	}
	// cast concrete panels are far more even than concrete on the ground
	colour *= kind == PRECAST ? mix(1.0, fine.a, 0.35) : fine.a;
	// paint fades and chalks where the sun reaches it
	float sky = clamp(out_way.y, 0.0, 1.0);
	if (kind <= COAT) {
		float faded = (0.25 + 0.75 * sky) * (0.4 + 0.6 * broad) * age * 0.35;
		colour = mix(colour, vec3(dot(colour, vec3(0.3, 0.5, 0.2)) * 0.6 + 0.12), faded * 0.45);
		rough += faded * 0.35;
	}

	// edges rub down to the metal, in chips where the noise allows it
	float chips = wear.g * (0.75 + 0.6 * age) + dirt.g * 0.62 - 0.98 + wear.b * 0.10;
	float bare = clamp(chips * 9.0, 0.0, 1.0) * RUBS[kind];
	bare = max(bare, smoothstep(0.55, 0.9, dirt.a) * RUBS[kind] * 0.22 * age) * (1.0 - polish);
	vec3 metal_colour = mix(BARE, RUST, clamp(dirt.r * 1.7 - 0.55 - wear.g * 0.4, 0.0, 1.0));
	colour = mix(colour, metal_colour, bare);
	rough = mix(rough, 0.55, bare);
	metal = mix(metal, 0.55, bare);

	// rain washes dirt down from the upper edges, dust settles in corners and on top, grease creeps out of joints
	float streaks = smoothstep(0.50, 0.95, dirt.b) * wear.a * (0.35 + 0.65 * wear.a);
	float settled = wear.b * (0.45 + 0.75 * dirt.r) + sky * 0.28 * smoothstep(0.25, 0.9, broad) + 0.10 * broad;
	float soil = clamp((settled * (0.55 + 0.75 * age) + streaks * (0.25 + 0.5 * age)) * SOILS[kind], 0.0, 0.92);
	soil *= 1.0 - 0.7 * polish;
	float greasy = clamp(wear.b * 1.6 - 0.75 + (dirt.r - 0.5) * 0.7, 0.0, 1.0) * SOILS[kind] * 0.8;
	colour = mix(colour, mix(DUST, GREASE, 0.45 - 0.35 * sky), soil * 0.62);
	colour = mix(colour, GREASE, greasy * 0.75);
	rough = mix(rough, 0.92, soil * 0.75);
	metal *= 1.0 - soil * 0.8;

	// the pattern's slope, laid along the part with the screen's own differences, so that models need no tangents
	vec2 slope = (fine.rg * 2.0 - 1.0) * RELIEF[kind] * (kind == PAINT ? 1.0 - polish : 1.0);
	vec3 step_x = dFdx(VERTEX);
	vec3 step_y = dFdy(VERTEX);
	vec2 along_x = dFdx(UV2);
	vec2 along_y = dFdy(UV2);
	vec3 across_y = cross(step_y, NORMAL);
	vec3 across_x = cross(NORMAL, step_x);
	vec3 first = across_y * along_x.x + across_x * along_y.x;
	vec3 second = across_y * along_x.y + across_x * along_y.y;
	float size = inversesqrt(max(max(dot(first, first), dot(second, second)), 1e-20));
	NORMAL = normalize(NORMAL + (first * slope.x + second * slope.y) * size);

	ALBEDO = colour;
	METALLIC = metal;
	ROUGHNESS = clamp(rough, 0.05, 1.0);
	SPECULAR = 0.5;
	AO = wear.r;
	AO_LIGHT_AFFECT = 0.15;
	if (kind == LAMP || kind == RED || kind == AMBER || kind == SCREEN) {
		// the reflector behind the lens sends back some of what falls in
		EMISSION = colour * (kind == LAMP ? 0.03 : 0.05);
	}
#ifndef MANY
	if (kind == AMBER && beacon >= 0.0) {
		vec3 way = (INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz;
		EMISSION = colour * (GLOWS + BEAMS * pow(max(dot(way.xz, vec2(sin(beacon), -cos(beacon))), 0.0), BEAM));
	}
#endif
	if (kind == BURNER) {
		// a lamp that burns by day, as under a roof
		EMISSION = colour * BURNING;
	}
}
