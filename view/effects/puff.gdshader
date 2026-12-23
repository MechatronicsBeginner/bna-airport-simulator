shader_type spatial;
render_mode skip_vertex_transform, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
// Tyre smoke and spray. A puff is written once, when it is born. From then on it moves, grows and fades here,
// as a function of its age alone. That is why a replay can run it slowly, stop it or go back.
//
// The instance's transform holds plain numbers, because custom data would be rounded too much:
//   column 0: first speed, m/s     column 1: born (s), life (s), first radius (m)
//   column 2: radius gained (m), cover (0 to 1), a random number, plus 1 for spray     column 3: place of birth

uniform sampler2D noise : filter_linear_mipmap, repeat_enable;
uniform sampler2D depth : hint_depth_texture, filter_nearest, repeat_disable;
uniform float now = 0.0; // seconds
uniform vec3 wind = vec3(0.0); // m/s
uniform vec3 tint : source_color = vec3(0.86, 0.88, 0.92);

// Seconds in which still air takes most of the speed away, and in which a puff reaches most of its size.
const float SLOWING = 0.28;
const float GROWING = 0.9;

varying flat float cover;
varying flat float chance;
varying flat float spray;
varying flat float radius;
varying flat float age;

void vertex() {
	vec3 speed = MODEL_MATRIX[0].xyz;
	vec3 times = MODEL_MATRIX[1].xyz;
	vec3 more = MODEL_MATRIX[2].xyz;
	age = now - times.x;
	chance = fract(more.z);
	spray = floor(more.z);
	float left = 1.0 - age / times.y;
	if (age < 0.0 || left <= 0.0) {
		// all four corners in one place: nothing gets drawn
		VERTEX = vec3(0.0, 0.0, 10.0);
		cover = 0.0;
	} else {
		float grown = 1.0 - exp(-age / GROWING);
		radius = times.z + more.x * (0.75 * grown + 0.25 * age / times.y);
		// spread over a wider circle, the same smoke covers less
		cover = more.y * pow(times.z / radius, 0.55) * smoothstep(0.0, 0.35, left) * smoothstep(0.0, 0.05, age);
		float carried = SLOWING * (1.0 - exp(-age / SLOWING));
		vec3 place = MODEL_MATRIX[3].xyz + speed * carried + wind * (age - carried);
		place += radius * 0.3 * vec3(sin(chance * 91.0 + age * 1.1), 0.0, cos(chance * 57.0 + age * 0.9));
		place.y += radius * 0.45;
		float turn = chance * 40.0 + (chance - 0.5) * age;
		vec2 corner = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * (UV * 2.0 - 1.0);
		VERTEX = (VIEW_MATRIX * vec4(place, 1.0)).xyz + vec3(corner * radius, 0.0);
		// the corner on the unit circle of the screen, for the light on a round puff
		NORMAL = vec3(corner, 0.0);
	}
}

void fragment() {
	vec2 out_from_middle = UV * 2.0 - 1.0;
	float edge = length(out_from_middle);
	vec2 shift = vec2(chance * 7.3, chance * 3.1);
	float cloud = texture(noise, UV * 0.33 + shift + age * 0.03).r * 0.65 + texture(noise, UV * 0.9 - shift.yx - age * 0.05).g * 0.35;
	// drops make a thin veil, smoke has billows
	float body = smoothstep(1.0, mix(0.1, -0.5, spray), edge + (cloud - 0.5) * mix(0.9, 0.5, spray)) * smoothstep(1.0, mix(0.8, 0.3, spray), edge);
	// where the puff meets the ground or the aircraft it thins out instead of being cut off
	vec4 behind = INV_PROJECTION_MATRIX * vec4(SCREEN_UV * 2.0 - 1.0, texture(depth, SCREEN_UV).r, 1.0);
	float room = smoothstep(0.0, radius * 0.6, VERTEX.z - behind.z / behind.w);
	float close = smoothstep(0.5, 2.5, -VERTEX.z);
	ALPHA = clamp(body * cover * room * close, 0.0, 1.0);
	ALBEDO = tint;
	vec2 lean = NORMAL.xy + (cloud - 0.5) * 0.8;
	NORMAL = normalize(vec3(lean, sqrt(max(1.0 - min(dot(lean, lean), 1.0), 0.05))));
	ROUGHNESS = 1.0;
	SPECULAR = 0.0;
}

void light() {
	// light goes through smoke, so the far side of a puff is not dark
	DIFFUSE_LIGHT += (0.55 + 0.45 * dot(NORMAL, LIGHT)) * ATTENUATION * LIGHT_COLOR / PI;
}
