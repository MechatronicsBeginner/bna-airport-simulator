// What all surfaces of a person share: the bones, which move by a table that the corners read, and the colours of each copy.
// CUSTOM0: numbers of up to four bones. CUSTOM1: how much the corner follows each. COLOR: red daylight, alpha the kind of surface,
// in the order of KINDS in tools/people/make.py. The table has one row for each picture of a movement and two texels for each bone:
// its turn, then its place and size.

uniform sampler2D moves : filter_nearest, repeat_disable;
uniform sampler2D sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float now = 0.0; // seconds

// first row of the movement, its rows, how many seconds this copy is ahead, rows a second
instance uniform vec4 motion = vec4(0.0, 2.0, 0.0, 15.0);
instance uniform vec3 top : source_color = vec3(0.05, 0.06, 0.10);
instance uniform vec3 bottom : source_color = vec3(0.03, 0.03, 0.04);
instance uniform vec3 accent : source_color = vec3(0.70, 0.90, 0.05);
instance uniform vec3 hair : source_color = vec3(0.05, 0.035, 0.025);
instance uniform vec3 extra : source_color = vec3(0.04, 0.04, 0.05);

const float MIDDLE = 0.216; // average brightness of cloth on the sheet
const float LOWEST = 10.0 / 255.0;

const int SKIN = 0;
const int TOP = 1;
const int BOTTOM = 2;
const int ACCENT = 3;
const int HAIR = 4;
const int PLAIN = 5;
const int RED = 6;
const int BLACK = 7;
const int KNIT = 8;
const int EYE = 9;
const int CASE = 10;
const int SCALP = 11;

vec3 turned(vec4 q, vec3 v) {
	return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v);
}

void move_corner(vec4 bones, vec4 shares, inout vec3 place, inout vec3 normal) {
	float at = fract((now + motion.z) * motion.w / motion.y) * motion.y;
	int first = int(at);
	int row = int(motion.x);
	ivec2 rows = ivec2(row + first, row + (first + 1) % int(motion.y));
	float share = fract(at);
	vec3 new_place = vec3(0.0);
	vec3 new_normal = vec3(0.0);
	for (int k = 0; k < 4; k++) {
		if (shares[k] < 0.002) {
			break;
		}
		int bone = int(bones[k] * 255.0 + 0.5) * 2;
		vec4 turn = texelFetch(moves, ivec2(bone, rows.x), 0);
		vec4 next = texelFetch(moves, ivec2(bone, rows.y), 0);
		turn = normalize(mix(turn, dot(turn, next) < 0.0 ? -next : next, share));
		vec4 spot = mix(texelFetch(moves, ivec2(bone + 1, rows.x), 0), texelFetch(moves, ivec2(bone + 1, rows.y), 0), share);
		new_place += shares[k] * (turned(turn, place) * spot.w + spot.xyz);
		new_normal += shares[k] * turned(turn, normal);
	}
	place = new_place;
	normal = normalize(new_normal);
}
