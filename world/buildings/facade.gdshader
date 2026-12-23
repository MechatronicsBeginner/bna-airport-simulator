shader_type spatial;
// Walls of all buildings. Windows, joints, decks and streaks are computed from the wall coordinates.
// UV: metres along the wall and above the floor. UV2: wall length, building number * 16 + style. COLOR: paint.

#include "patterns.gdshaderinc"

varying flat float wall_length;
varying flat float code;

void vertex() {
	wall_length = UV2.x;
	code = UV2.y;
}

void fragment() {
	int number = int(code + 0.5);
	int style = number % 16;
	float building = float(number / 16);
	float u = UV.x;
	float v = UV.y;
	float du = max(fwidth(u), 0.001);
	float dv = max(fwidth(v), 0.001);
	vec3 paint = COLOR.rgb;
	float glass = 0.0;
	float frame = 0.0;
	float shade = 1.0;
	float rough = 0.8;
	float metal = 0.0;
	vec3 frame_colour = vec3(0.55, 0.57, 0.60);
	vec3 glass_tint = vec3(0.19, 0.29, 0.38);
	vec2 cell = vec2(0.0);
	float cell_size = 3.0;

	if (style == 0) { // concourse
		if (v < 4.5) {
			float bay = floor(u / 9.0);
			float kind = hash(vec2(bay, building + wall_length));
			paint = vec3(0.50, 0.50, 0.49);
			float recess = stripes(u, 9.0, 1.2, 6.6, du) * band(v, 0.0, 3.4, dv);
			float open_bay = step(kind, 0.55);
			paint = mix(paint, mix(vec3(0.29, 0.30, 0.32), vec3(0.17, 0.175, 0.185), open_bay), recess * step(kind, 0.8));
			// roller door slats and service doors
			paint *= 1.0 - 0.18 * stripes(v, 0.3, 0.0, 0.08, dv) * recess * (1.0 - open_bay);
			float door = stripes(u, 9.0, 3.6, 1.1, du) * band(v, 0.0, 2.3, dv) * step(0.8, kind);
			paint = mix(paint, vec3(0.22, 0.30, 0.38), door);
			float lamp = stripes(u, 9.0, 4.2, 0.6, du) * band(v, 3.55, 3.8, dv);
			paint = mix(paint, vec3(0.9, 0.88, 0.75), lamp);
			shade = mix(1.0, 0.72, smoothstep(2.0, 4.4, v));
		} else {
			float window = band(v, 5.55, 8.55, dv);
			glass = window;
			frame = max(stripes(u, 1.5, 0.0, 0.11, du) * window, band(v, 5.45, 5.6, dv) + band(v, 8.5, 8.68, dv));
			frame = max(frame, band(v, 7.75, 7.83, dv));
			frame_colour = vec3(0.56, 0.58, 0.61);
			float joint = max(stripes(u, 3.0, 0.0, 0.05, du), stripes(v, 1.0, 0.2, 0.04, dv));
			paint *= 1.0 - 0.28 * joint * (1.0 - window);
			// dark accent course under the windows
			paint = mix(paint, vec3(0.36, 0.42, 0.50), band(v, 5.05, 5.45, dv));
			cell = vec2(floor(u / 4.5), 1.0);
			cell_size = 4.5;
			metal = 0.25 * (1.0 - window);
			rough = 0.55;
		}
	} else if (style == 1) { // terminal curtain wall
		// bags and service vehicles use the doors at apron level
		float base = band(v, -2.0, 3.6, dv);
		glass = 1.0 - base;
		frame = max(stripes(u, 1.5, 0.0, 0.09, du), stripes(v, 4.5, 0.85, 0.45, dv));
		frame = max(frame, stripes(u, 9.0, 0.0, 0.35, du));
		frame = max(frame, stripes(v, 1.5, 0.3, 0.05, dv)) * glass;
		frame_colour = vec3(0.66, 0.68, 0.70);
		glass_tint = vec3(0.14, 0.24, 0.31);
		paint = vec3(0.64, 0.62, 0.58);
		float bay = hash(vec2(floor(u / 9.0), floor(wall_length)));
		float door = stripes(u, 9.0, 1.5, 6.0, du) * band(v, 0.0, 3.0, dv) * step(bay, 0.5);
		paint = mix(paint, vec3(0.24, 0.25, 0.27) * (1.0 - 0.25 * stripes(v, 0.3, 0.0, 0.08, dv)), door);
		paint *= 1.0 - 0.2 * stripes(u, 3.0, 0.0, 0.05, du) * base;
		cell = vec2(floor(u / 4.5), floor((v - 0.9) / 4.5));
		cell_size = 4.5;
	} else if (style == 2) { // parking garage with open decks
		float gap = stripes(v, 3.2, 1.25, 1.75, dv) * step(0.0, v);
		float column = stripes(u, 8.5, 0.0, 0.6, du);
		float opening = gap * (1.0 - column);
		// inside the decks: darkness, the beams above and the shapes of parked cars
		vec3 inside = vec3(0.085, 0.08, 0.075);
		float level = floor(v / 3.2);
		float car = stripes(u, 2.7, 0.3, 1.9, du) * band(mod(v, 3.2), 1.25, 2.05, dv) * step(0.45, hash(vec2(floor(u / 2.7), level)));
		inside = mix(inside, vec3(0.20, 0.21, 0.23), car);
		paint *= 1.0 - 0.2 * stripes(u, 2.83, 0.0, 0.05, du);
		paint = mix(paint, paint * 1.12, band(mod(v, 3.2), 0.95, 1.25, dv));
		paint = mix(paint, inside, opening);
		float rail = stripes(v, 3.2, 1.55, 0.09, dv) * (1.0 - column);
		paint = mix(paint, vec3(0.55, 0.56, 0.57), rail * step(0.0, v));
	} else if (style == 3) { // metal sheet
		float rib = stripes(u, 0.9, 0.0, 0.3, du);
		paint *= 1.06 - 0.22 * rib;
		paint *= 1.0 - 0.15 * stripes(u, 7.5, 0.0, 0.12, du);
		float base = band(v, -2.0, 1.0, dv);
		paint = mix(paint, vec3(0.52, 0.50, 0.47), base);
		float window = stripes(u, 5.0, 1.0, 1.8, du) * band(v, 1.7, 3.0, dv) * step(0.55, hash(vec2(building, floor(wall_length))));
		glass = window;
		float door = stripes(u, 17.0, 6.0, 3.4, du) * band(v, 0.0, 3.8, dv) * step(12.0, wall_length);
		paint = mix(paint, vec3(0.24, 0.26, 0.29) * (1.0 - 0.3 * stripes(v, 0.35, 0.0, 0.08, dv)), door);
		glass *= 1.0 - door;
		metal = 0.35;
		rough = 0.5;
		cell = vec2(floor(u / 5.0), 0.0);
		cell_size = 5.0;
	} else if (style == 4 || style == 5) { // brick or plaster, and houses
		bool house = style == 5;
		float pitch = house ? 3.4 : 3.0;
		float storey = house ? 2.9 : 3.4;
		float wide = house ? 1.2 : 1.6;
		float margin = max((wall_length - floor(wall_length / pitch) * pitch) * 0.5, 0.0);
		float x = u - margin;
		float inside = band(u, margin, wall_length - margin, du);
		float window = stripes(x, pitch, (pitch - wide) * 0.5, wide, du) * stripes(v, storey, 0.95, 1.45, dv) * inside * step(0.0, v);
		float surround = stripes(x, pitch, (pitch - wide) * 0.5 - 0.12, wide + 0.24, du)
				* stripes(v, storey, 0.82, 1.72, dv) * inside * step(0.0, v);
		glass = window;
		frame = max(surround - window, stripes(x, pitch, pitch * 0.5 - 0.035, 0.07, du) * window);
		frame_colour = vec3(0.82, 0.81, 0.77);
		float brick = stripes(v, 0.3, 0.0, 0.05, dv);
		if (house) {
			paint *= 1.0 - 0.14 * stripes(v, 0.22, 0.0, 0.04, dv);
		} else {
			float joint = stripes(u + 0.25 * mod(floor(v / 0.3), 2.0), 0.5, 0.0, 0.04, du);
			paint *= 1.0 - 0.16 * max(brick, joint);
			paint *= 0.93 + 0.14 * soft_noise(vec2(u, v) * 0.7);
			paint = mix(paint, paint * 1.25, stripes(v, storey, storey - 0.25, 0.2, dv));
		}
		cell = vec2(floor(x / pitch), floor(v / storey));
		cell_size = pitch;
	} else if (style == 6) { // plain panels: parapets, gables, stair towers
		float joint = max(stripes(u, 3.0, 0.0, 0.05, du), stripes(v, 1.2, 0.0, 0.04, dv));
		paint *= 1.0 - 0.2 * joint;
	} else { // office and hotel ribbon windows
		float window = stripes(v, 3.4, 1.0, 1.9, dv) * step(0.0, v) * band(u, 0.8, wall_length - 0.8, du);
		glass = window;
		frame = stripes(u, 1.8, 0.0, 0.1, du) * window;
		frame = max(frame, stripes(u, 7.2, 0.0, 0.7, du) * step(0.0, v));
		frame_colour = paint * 0.95;
		paint *= 1.0 - 0.15 * stripes(u, 1.8, 0.0, 0.04, du);
		cell = vec2(floor(u / 3.6), floor(v / 3.4));
		cell_size = 3.4;
	}

	// rain streaks below the top and dirt at the foot
	float near_enough = clamp(1.5 - du * 1.5, 0.0, 1.0);
	float streak = soft_noise(vec2(u * 2.3 + building, v * 0.12));
	paint *= 1.0 - 0.14 * smoothstep(0.55, 0.9, streak) * near_enough;
	paint *= mix(0.78, 1.0, smoothstep(-0.2, 1.8, v));
	paint *= 0.95 + 0.1 * soft_noise(vec2(u, v) * 0.11 + building);

	// panes differ a little; far away they all take the average
	float detail = clamp(2.0 - max(du, dv) * 4.0 / cell_size, 0.0, 1.0);
	float pane = hash(cell + vec2(building, floor(wall_length * 7.0)));
	float tone = mix(0.5, pane, detail);
	vec3 behind = glass_tint * (0.6 + 0.8 * tone);
	// single rooms with the light on, behind one or two panes
	float room = hash(floor(vec2(u / 1.5, v / 3.4)) + vec2(floor(wall_length), building));
	float lit = mix(0.04, step(0.96, room), detail);
	frame = clamp(frame, 0.0, 1.0);
	float pure_glass = glass * (1.0 - frame);

	vec3 colour = mix(paint * shade, behind, pure_glass);
	colour = mix(colour, frame_colour, frame);
	ALBEDO = linear_colour(colour);
	// panes are never quite flat, so the sky breaks up from one to the next
	vec2 tilt = (vec2(hash(cell + 3.1), hash(cell + 7.7)) - 0.5) * 0.05 * detail * pure_glass;
	NORMAL = normalize(NORMAL + vec3(tilt, 0.0));
	ROUGHNESS = mix(rough, 0.04, pure_glass);
	METALLIC = mix(mix(metal, 0.5, frame), 0.25, pure_glass);
	SPECULAR = mix(0.4, 0.9, pure_glass);
	EMISSION = vec3(1.0, 0.78, 0.50) * 0.07 * lit * pure_glass * (0.4 + 0.6 * band(mod(v, 3.4), 1.6, 2.6, dv));
}
