shader_type spatial;
// Tinted panes of a concourse with the gate lounge behind them. The lounge is not built: every point of a pane works out where its line of
// sight meets the floor, the ceiling, a row of columns, the seats and the far wall. All lengths are metres in the axes of the wall piece.
// COLOR: three random numbers of the pane.

instance uniform vec4 look = vec4(0.8, 0.8, 0.8, 0.5);
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable;

varying vec3 spot;
varying vec3 eye;
varying flat vec3 pane;
varying flat float place;

const float BAY = 9.144;
const float PANE = 1.391;
const float FLOOR = 4.10;
const float CEILING = 7.25;
const float FAR = 10.5; // from the glass to the wall across the walkway
const float COLUMNS = 5.2;
const vec3 TINT = vec3(0.34, 0.39, 0.38); // what the glass lets through
const float INSIDE = 0.16; // the light in the lounge against daylight

void vertex() {
	spot = VERTEX;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	pane = COLOR.rgb;
	place = floor(MODEL_MATRIX[3].x) * 0.37 + floor(MODEL_MATRIX[3].z) * 0.73;
}

float chance(vec2 cell) {
	return fract(sin(dot(cell, vec2(12.9898, 78.233)) + place) * 43758.5453);
}

// 1 between two edges, with a border as wide as a picture point
float between(float value, float low, float high, float soft) {
	return smoothstep(low - soft, low + soft, value) * (1.0 - smoothstep(high - soft, high + soft, value));
}

void fragment() {
	// the front of a piece looks along -z, so the lounge lies at +z
	vec3 way = normalize(spot - eye);
	float into = max(way.z, 0.02);
	float to_far = FAR / into;
	float to_level = way.y > 0.0 ? (CEILING - spot.y) / max(way.y, 1e-4) : (FLOOR - spot.y) / min(way.y, -1e-4);
	float reach = min(to_far, to_level);
	vec3 hit = spot + way * reach;
	float deep = hit.z - spot.z;
	float soft = clamp(fwidth(spot.x) * 1.5 + fwidth(spot.y) * 1.5, 0.004, 0.6) * (1.0 + deep * 0.12);
	float daylight = exp(-deep * 0.42); // what falls in through the windows
	vec3 room;
	if (to_level < to_far && way.y > 0.0) {
		// white tiles with long lamps between them
		vec2 grid = vec2(mod(hit.x + BAY * 0.5, 3.048), mod(deep, 2.4));
		float lamp = between(grid.x, 0.9, 2.15, soft) * between(grid.y, 1.05, 1.35, soft);
		room = mix(vec3(0.52, 0.51, 0.48) * (0.45 + 0.9 * daylight), vec3(5.2, 5.1, 4.7), lamp);
	} else if (to_level < to_far) {
		// carpet, then the hard floor of the walkway
		float walk = smoothstep(7.0 - soft, 7.0 + soft, deep);
		room = mix(vec3(0.11, 0.12, 0.15), vec3(0.42, 0.39, 0.34), walk) * (0.6 + 3.2 * daylight);
	} else {
		// across the walkway: shop fronts, blank wall, and views through to the windows on the other side
		float cell = floor(hit.x / 4.572);
		float kind = chance(vec2(cell, 3.0));
		float x = mod(hit.x, 4.572);
		float y = hit.y - FLOOR;
		float open = between(x, 0.35, 4.2, soft) * between(y, 0.0, 2.55, soft);
		vec3 shop = mix(vec3(1.9, 1.5, 1.0), vec3(1.0, 1.25, 1.5), chance(vec2(cell, 8.0))) * (0.5 + 0.5 * chance(vec2(floor(x / 0.42), floor(y / 0.5) + cell)));
		vec3 across = vec3(1.3, 1.5, 1.75) * between(y, 0.5, 2.5, soft);
		room = vec3(0.34, 0.31, 0.26);
		room = mix(room, kind < 0.40 ? shop * 0.6 : across, open * step(kind, 0.52));
		room = mix(room, vec3(0.9, 1.0, 1.25), between(y, 2.68, 2.98, soft) * step(kind, 0.40) * 0.5);
	}
	// what stands in the lounge, nearest last
	float shade = 0.25 + 1.6 * daylight;
	vec3 at_column = spot + way * (COLUMNS / into);
	float post = between(mod(at_column.x, BAY), 0.0, 0.55, soft) * step(FLOOR, at_column.y) * step(at_column.y, CEILING);
	room = mix(room, vec3(0.60, 0.58, 0.54) * 0.7, post * step(COLUMNS / into, reach));
	for (int row = 1; row >= 0; row--) {
		float away = 1.15 + 1.9 * float(row);
		vec3 at_seat = spot + way * (away / into);
		float y = at_seat.y - FLOOR;
		if (away / into < reach) {
			float x = mod(at_seat.x, BAY);
			float seat = between(mod(x, 0.61), 0.05, 0.56, soft) * between(y, 0.42, 0.88, soft) + between(y, 0.30, 0.44, soft);
			seat *= between(x, 1.2, 7.6, soft);
			room = mix(room, vec3(0.030, 0.032, 0.040) * (1.0 + 4.0 * exp(-away)), clamp(seat, 0.0, 1.0));
			// people: one here and there, sitting or standing
			float cell = floor(at_seat.x / 0.61);
			float who = chance(vec2(cell, float(row) + 20.0));
			float middle = (cell + 0.5) * 0.61;
			float x_off = abs(at_seat.x - middle);
			float tall = who < 0.05 ? 1.72 + 1.2 * who : 1.22 + 0.8 * who;
			float head = smoothstep(0.115 + soft, 0.105 - soft * 0.5, length(vec2(x_off, (y - tall + 0.12) * 0.86)));
			float body = smoothstep(0.23 + soft, 0.22 - soft * 0.5, x_off + max(y - tall + 0.42, 0.0) * 0.9) * step(y, tall - 0.24);
			vec3 clothes = 0.25 * vec3(chance(vec2(cell, 31.0)), chance(vec2(cell, 32.0)), chance(vec2(cell, 33.0))) + 0.03;
			vec3 person = mix(clothes, vec3(0.30, 0.20, 0.15), head) * shade * 1.5;
			room = mix(room, person, max(head, body) * step(who, 0.16) * step(0.0, y));
		}
	}
	// a blind hangs down in a few panes
	float drawn = pane.r > 0.86 ? 0.35 + 0.5 * pane.g : 0.0;
	float blind = drawn > 0.0 ? smoothstep(0.0, 0.01, UV.y - (1.0 - drawn)) : 0.0;

	vec4 dirt = texture(grime, spot.xy / 2.6 + pane.rg);
	float film = 0.05 * dirt.r + 0.16 * smoothstep(0.55, 0.95, dirt.b) * smoothstep(0.75, 1.0, UV.y) + 0.10 * smoothstep(0.10, 0.0, UV.y) * dirt.r;
	// panes hang a little out of line and bulge, so each shows its own piece of the sky
	vec2 tilt = (pane.gb - 0.5) * 0.010 + (UV - 0.5) * vec2(0.006, 0.010);
	vec3 up_way = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	vec3 side_way = normalize(cross(up_way, NORMAL));
	NORMAL = normalize(NORMAL + side_way * tilt.x + up_way * tilt.y);

	ALBEDO = mix(vec3(0.010, 0.012, 0.012), vec3(0.30, 0.29, 0.26), clamp(film + blind * 0.32, 0.0, 1.0));
	EMISSION = room * TINT * INSIDE * (1.0 - blind) * (1.0 - film);
	ROUGHNESS = 0.03 + 0.35 * film;
	SPECULAR = 1.0;
	METALLIC = 0.0;
}
