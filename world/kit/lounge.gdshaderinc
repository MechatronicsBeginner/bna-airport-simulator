// A gate lounge behind glass. It is not built: every point of a pane works out where its line of sight meets the floor, the ceiling, a row
// of columns, the seats, the people and the far wall. The people are flat pictures of the people of the airport (tools/people/crowd.gd).
// To be included after the uniforms `crowd`, their sheet, and `now`, the time in seconds.

const float BAY = 9.144;
const float COLUMNS = 5.2;
const vec2 PICTURE = vec2(4.0 / 3.0, 2.0); // metres that one picture of a person covers
const vec2 SHEET = vec2(16.0, 4.0); // pictures: standing, sitting and with a case, then walking in eight steps each
const float STEPS = 8.0;
const float PACE = 1.2; // metres a second
const float CYCLE = 1.13; // seconds for two steps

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

// The colour behind a point of the glass. at: metres along the whole wall and above the lounge's floor. way: the line of sight along the wall,
// up and into the lounge. before: metres from the eye to the glass. size: how much the line of sight turns from one dot to the next.
vec3 lounge(vec2 at, vec3 way, float ceiling, float far, float before, float size, float blur) {
	float into = max(way.z, 0.02);
	float to_far = far / into;
	float to_level = way.y > 0.0 ? (ceiling - at.y) / max(way.y, 1e-4) : -at.y / min(way.y, -1e-4);
	float reach = min(to_far, to_level);
	vec2 hit = at + way.xy * reach;
	float deep = way.z * reach;
	float soft = clamp(blur * 1.5, 0.004, 0.6) * (1.0 + deep * 0.12);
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
		float kind = draw(cell, 3.0);
		float x = mod(hit.x, 4.572);
		float y = hit.y;
		float open = between(x, 0.35, 4.2, soft) * between(y, 0.0, 2.55, soft);
		vec3 shop = mix(vec3(1.9, 1.5, 1.0), vec3(1.0, 1.25, 1.5), draw(cell, 8.0)) * (0.5 + 0.5 * draw(floor(x / 0.42) + cell * 11.0, floor(y / 0.5)));
		vec3 across = vec3(1.3, 1.5, 1.75) * between(y, 0.5, 2.5, soft);
		room = vec3(0.34, 0.31, 0.26);
		room = mix(room, kind < 0.40 ? shop * 0.6 : across, open * step(kind, 0.52));
		room = mix(room, vec3(0.9, 1.0, 1.25), between(y, 2.68, 2.98, soft) * step(kind, 0.40) * 0.5);
	}
	// what stands in the lounge, nearest last: people walk both ways behind the seats
	for (int lane = 1; lane >= 0; lane--) {
		float away = 7.5 + 1.2 * float(lane);
		vec2 there = at + way.xy * (away / into);
		float side = lane == 0 ? 1.0 : -1.0;
		float x = there.x * side - PACE * now;
		float cell = floor(x / 4.4);
		float who = draw(cell, 5.0 + float(lane));
		if (away / into < reach && who < 0.62) {
			float number = 32.0 + STEPS * floor(draw(cell, 9.0) * 4.0) + floor(fract(now / CYCLE + who * 7.0) * STEPS);
			vec4 person = figure(vec2(x - (cell + 0.3 + 0.4 * draw(cell, 11.0)) * 4.4, there.y), number, size * (before + away / into));
			room = mix(room, person.rgb * 0.75, person.a);
		}
	}
	vec2 at_column = at + way.xy * (COLUMNS / into);
	float post = between(mod(at_column.x, BAY), 0.0, 0.55, soft) * step(0.0, at_column.y) * step(at_column.y, ceiling);
	room = mix(room, vec3(0.60, 0.58, 0.54) * 0.7, post * step(COLUMNS / into, reach));
	// from far to near: people who stand, a row of seats that faces the window, one that faces away from it, people at the window
	for (int row = 3; row >= 0; row--) {
		float away = row == 3 ? 4.3 : row == 2 ? 3.05 : row == 1 ? 1.35 : 0.55;
		if (away / into > reach) {
			continue;
		}
		vec2 there = at + way.xy * (away / into);
		float y = there.y;
		float x = there.x;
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
	return room;
}
