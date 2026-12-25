shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;
// Painted and bare metal skin. The relief picture carries joints and windows; `ripple` adds the faint waves of real sheet metal,
// which show only in reflections.

#include "bend.gdshaderinc"

uniform sampler2D color_map : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D surface_map : filter_linear_mipmap_anisotropic;
uniform sampler2D relief_map : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D ripple_map : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec2 ripple_tiles = vec2(12.0, 4.0);
uniform float ripple : hint_range(0.0, 1.0) = 0.10;
uniform float gloss : hint_range(0.2, 1.5) = 0.75;
// The holes in the lower skin that the main wheels fold into, in metres in the model's own axes: middle of the round pit
// (towards the tail, to the side) and its radius; front edge, rear edge and outer end of the leg's slot; front edge and inner end
// of its wide outer part; and the height above which the skin stays whole (at the middle line, and its rise to the side).
uniform vec3 pit = vec3(0.0);
uniform vec3 slot = vec3(0.0);
uniform vec2 slot_wide = vec2(0.0);
uniform vec2 whole_above = vec2(0.0);
// Doors that stand open: front, lower, rear and upper edge in metres in the model's own axes, the radius of the corners, and the side: 1 for right,
// -1 for left.
uniform vec4 opening[4];
uniform float opening_corner[4];
uniform float opening_side[4];
uniform int openings = 0;
// 1 for the outside of an open door itself: the same skin, but only what is missing in the body.
instance uniform float leaf = 0.0;
// The share of the light from below that gets under the aircraft. Standing on the ground it shades that light itself.
uniform float below : hint_range(0.0, 1.0) = 1.0;

varying vec3 own;

bool in_well(vec3 place) {
	float aside = abs(place.x);
	if (pit.z == 0.0 || place.y > whole_above.x + whole_above.y * aside) {
		return false;
	}
	bool behind = place.z < slot.y && aside > pit.y && aside < slot.z;
	return distance(vec2(place.z, aside), pit.xy) < pit.z || (behind && (place.z > slot.x || (place.z > slot_wide.x && aside > slot_wide.y)));
}

bool in_opening(vec3 place) {
	for (int i = 0; i < openings; i++) {
		vec2 inside = (opening[i].zw - opening[i].xy) * 0.5 - opening_corner[i];
		vec2 aside = max(abs(place.zy - (opening[i].xy + opening[i].zw) * 0.5) - inside, 0.0);
		if (place.x * opening_side[i] > 0.0 && dot(aside, aside) < opening_corner[i] * opening_corner[i]) {
			return true;
		}
	}
	return false;
}

void vertex() {
	own = VERTEX;
	bend_wing(MODEL_MATRIX, VERTEX, NORMAL, TANGENT, BINORMAL);
}

void fragment() {
	if (leaf > 0.5 ? !in_opening(own) : in_well(own) || in_opening(own)) {
		discard;
	}
	vec4 paint = texture(color_map, UV);
	vec3 surface = texture(surface_map, UV).rgb;
	vec2 detail = texture(relief_map, UV).rg * 2.0 - 1.0;
	vec2 wave = (texture(ripple_map, UV * ripple_tiles).rg * 2.0 - 1.0) * ripple;
	float glass = 1.0 - smoothstep(0.05, 0.12, surface.g);
	vec2 slope = detail + wave * (1.0 - glass);
	NORMAL_MAP = vec3(slope * 0.5 + 0.5, 1.0);
	ALBEDO = paint.rgb;
	float down = max(-(INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).y, 0.0);
	AO = surface.r * mix(1.0, below, down);
	AO_LIGHT_AFFECT = 0.4;
	ROUGHNESS = clamp(surface.g * gloss, 0.03, 1.0);
	METALLIC = surface.b;
	SPECULAR = mix(0.5, 0.6, glass);
}
