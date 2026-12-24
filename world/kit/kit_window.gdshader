shader_type spatial;
// Tinted panes of a concourse with the gate lounge behind them. The lounge is not built: every point of a pane works out where its line of
// sight meets the floor, the ceiling, a row of columns, the seats and the far wall. All lengths are metres in the axes of the wall piece.
// The people in it are flat pictures of the people of the airport (tools/people/crowd.gd). COLOR: three random numbers of the pane.

instance uniform vec4 look = vec4(0.8, 0.8, 0.8, 0.5);
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D crowd : source_color, filter_linear_mipmap, repeat_disable;
uniform float now = 0.0; // seconds

varying vec3 spot;
varying vec3 eye;
varying flat vec3 pane;
varying flat float place;
varying flat vec2 along; // metres along the wall at the middle of the piece, and how much the piece is stretched

const float BAY = 9.144;
const float PANE = 1.391;
const float FLOOR = 4.10;
const float CEILING = 7.25;
const float FAR = 10.5; // from the glass to the wall across the walkway
const float COLUMNS = 5.2;
const vec3 TINT = vec3(0.34, 0.39, 0.38); // what the glass lets through
const float INSIDE = 0.16; // the light in the lounge against daylight
const vec2 PICTURE = vec2(4.0 / 3.0, 2.0); // metres that one picture of a person covers
const vec2 SHEET = vec2(16.0, 4.0); // pictures: standing, sitting and with a case, then walking in eight steps each
const float STEPS = 8.0;
const float PACE = 1.2; // metres a second
const float CYCLE = 1.13; // seconds for two steps

void vertex() {
	spot = VERTEX;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	pane = COLOR.rgb;
	place = floor(MODEL_MATRIX[3].x) * 0.37 + floor(MODEL_MATRIX[3].z) * 0.73;
	along = vec2(dot(MODEL_MATRIX[3].xyz, normalize(MODEL_MATRIX[0].xyz)), length(MODEL_MATRIX[0].xyz));
}

float chance(vec2 cell) {
	return fract(sin(dot(cell, vec2(12.9898, 78.233)) + place) * 43758.5453);
}

// the same for all pieces of a wall, so that nobody is cut where two pieces meet
float draw(float cell, float what) {
	return fract(sin(cell * 12.9898 + what * 78.233) * 43758.5453);
}

// Somebody from the sheet: metres from the middle of the picture, metres above the floor, and the size of a dot of the screen in metres.
vec4 figure(vec2 at, float number, float size) {
	vec2 part = vec2(at.x / PICTURE.x + 0.5, 1.0 - at.y / PICTURE.y);
	if (part.x < 0.01 || part.x > 0.99 || part.y < 0.01 || part.y > 0.99) {
		return vec4(0.0);
	}
	vec2 cell = vec2(mod(number, SHEET.x), floor(number / SHEET.x));
	vec2 dots = vec2(size) / (PICTURE * SHEET);
	return textureGrad(crowd, (cell + part) / SHEET, vec2(dots.x, 0.0), vec2(0.0, dots.y));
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
	float size = (length(dFdx(way)) + length(dFdy(way))) * 0.5;
	float before = length(spot - eye);
	// people walk both ways behind the seats
	for (int lane = 1; lane >= 0; lane--) {
		float away = 7.5 + 1.2 * float(lane);
		vec3 there = spot + way * (away / into);
		float side = lane == 0 ? 1.0 : -1.0;
		float x = (along.x + there.x * along.y) * side - PACE * now;
		float cell = floor(x / 4.4);
		float who = draw(cell, 5.0 + float(lane));
		if (away / into < reach && who < 0.62) {
			float number = 32.0 + STEPS * floor(draw(cell, 9.0) * 4.0) + floor(fract(now / CYCLE + who * 7.0) * STEPS);
			vec4 person = figure(vec2(x - (cell + 0.3 + 0.4 * draw(cell, 11.0)) * 4.4, there.y - FLOOR), number, size * (before + away / into));
			room = mix(room, person.rgb * 0.75, person.a);
		}
	}
	vec3 at_column = spot + way * (COLUMNS / into);
	float post = between(mod(at_column.x, BAY), 0.0, 0.55, soft) * step(FLOOR, at_column.y) * step(at_column.y, CEILING);
	room = mix(room, vec3(0.60, 0.58, 0.54) * 0.7, post * step(COLUMNS / into, reach));
	// from far to near: people who stand, a row of seats that faces the window, one that faces away from it, people at the window
	for (int row = 3; row >= 0; row--) {
		float away = row == 3 ? 4.3 : row == 2 ? 3.05 : row == 1 ? 1.35 : 0.55;
		if (away / into > reach) {
			continue;
		}
		vec3 there = spot + way * (away / into);
		float y = there.y - FLOOR;
		float x = along.x + there.x * along.y;
		float daylight_here = 0.45 + 1.5 * exp(-away * 0.42);
		bool seats = row == 1 || row == 2;
		float wide = seats ? 1.22 : 1.5;
		float cell = floor(x / wide);
		float who = draw(cell, 20.0 + float(row));
		float aside = x - (cell + 0.5) * wide - (seats ? 0.0 : (draw(cell, 24.0) - 0.5) * 0.6);
		float bank = seats ? between(mod(x, 9.76), 1.22, 8.54, soft) : 1.0;
		float seat = 0.0;
		if (seats) {
			seat = between(mod(x + 0.305, 0.61), 0.05, 0.56, soft) * between(y, 0.42, 0.88, soft) + between(y, 0.30, 0.44, soft);
			seat = clamp(seat * bank, 0.0, 1.0);
		}
		vec3 leather = vec3(0.030, 0.032, 0.040) * (1.0 + 4.0 * exp(-away));
		if (row == 2) {
			room = mix(room, leather, seat);
		}
		if (who < (row == 0 ? 0.13 : seats ? 0.42 : 0.30) * bank) {
			float picked = floor(draw(cell, 28.0) * 4.0);
			float number = row == 2 ? 16.0 + picked + 2.0 * step(1.5, picked) : row == 1 ? 18.0 + picked + 2.0 * step(1.5, picked)
				: floor(draw(cell, 29.0) * 24.0);
			number += seats ? 0.0 : 8.0 * step(15.5, number);
			vec4 person = figure(vec2(aside, y), number, size * (before + away / into));
			room = mix(room, person.rgb * daylight_here * 1.3, person.a);
		}
		if (row == 1) {
			room = mix(room, leather, seat);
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
