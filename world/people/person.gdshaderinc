// What all surfaces of a person share: the bones, which move by a table that the corners read, and the colours of each copy.
// CUSTOM0: numbers of up to four bones. CUSTOM1: how much the corner follows each. COLOR: red daylight, alpha the kind of surface,
// in the order of KINDS in tools/people/make.py. The table has one row for each picture of a movement and two texels for each bone:
// its turn, then its place and size.

uniform sampler2D moves : filter_nearest, repeat_disable;
uniform sampler2D sheet : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float now = 0.0; // seconds

// first row of the movement, its rows, how many seconds this copy is ahead, rows a second
instance uniform vec4 motion = vec4(0.0, 2.0, 0.0, 15.0);
// the movement before this one, and when (in seconds of `now`) this one took over
instance uniform vec4 before = vec4(0.0, 2.0, 0.0, 15.0);
instance uniform float changed = -1000.0;
instance uniform vec3 top : source_color = vec3(0.05, 0.06, 0.10);
instance uniform vec3 bottom : source_color = vec3(0.03, 0.03, 0.04);
instance uniform vec3 accent : source_color = vec3(0.70, 0.90, 0.05);
instance uniform vec3 hair : source_color = vec3(0.05, 0.035, 0.025);
instance uniform vec3 extra : source_color = vec3(0.04, 0.04, 0.05);

const float CHANGE = 0.35; // seconds from one movement into the next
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

// The two rows of the table around this moment of a movement, and how far it is from the first to the second.
void picture_at(vec4 movement, out ivec2 rows, out float share) {
	float at = fract((now + movement.z) * movement.w / movement.y) * movement.y;
	int first = int(at);
	rows = int(movement.x) + ivec2(first, (first + 1) % int(movement.y));
	share = fract(at);
}

void bone_at(int bone, ivec2 rows, float share, out vec4 turn, out vec4 spot) {
	turn = texelFetch(moves, ivec2(bone, rows.x), 0);
	vec4 next = texelFetch(moves, ivec2(bone, rows.y), 0);
	turn = normalize(mix(turn, dot(turn, next) < 0.0 ? -next : next, share));
	spot = mix(texelFetch(moves, ivec2(bone + 1, rows.x), 0), texelFetch(moves, ivec2(bone + 1, rows.y), 0), share);
}

void move_corner(vec4 bones, vec4 shares, inout vec3 place, inout vec3 normal) {
	ivec2 rows;
	ivec2 old_rows;
	float share;
	float old_share;
	picture_at(motion, rows, share);
	picture_at(before, old_rows, old_share);
	float fresh = smoothstep(0.0, CHANGE, now - changed);
	vec3 new_place = vec3(0.0);
	vec3 new_normal = vec3(0.0);
	for (int k = 0; k < 4; k++) {
		if (shares[k] < 0.002) {
			break;
		}
		int bone = int(bones[k] * 255.0 + 0.5) * 2;
		vec4 turn;
		vec4 spot;
		bone_at(bone, rows, share, turn, spot);
		vec3 there = turned(turn, place) * spot.w + spot.xyz;
		vec3 faces = turned(turn, normal);
		if (fresh < 1.0) {
			vec4 old_turn;
			vec4 old_spot;
			bone_at(bone, old_rows, old_share, old_turn, old_spot);
			there = mix(turned(old_turn, place) * old_spot.w + old_spot.xyz, there, fresh);
			faces = mix(turned(old_turn, normal), faces, fresh);
		}
		new_place += shares[k] * there;
		new_normal += shares[k] * faces;
	}
	place = new_place;
	normal = normalize(new_normal);
}
