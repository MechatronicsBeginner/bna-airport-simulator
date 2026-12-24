shader_type spatial;
// Tinted panes of a concourse with the gate lounge behind them (lounge.gdshaderinc). All lengths are metres in the axes of the wall piece.
// COLOR: three random numbers of the pane.

instance uniform vec4 look = vec4(0.8, 0.8, 0.8, 0.5);
uniform sampler2D grime : filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D crowd : source_color, filter_linear_mipmap, repeat_disable;
uniform float now = 0.0; // seconds

#include "lounge.gdshaderinc"

varying vec3 spot;
varying vec3 eye;
varying flat vec3 pane;
varying flat vec2 along; // metres along the wall at the middle of the piece, and how much the piece is stretched

const float FLOOR = 4.10;
const float CEILING = 7.25;
const float FAR = 10.5; // from the glass to the wall across the walkway
const vec3 TINT = vec3(0.34, 0.39, 0.38); // what the glass lets through
const float INSIDE = 0.16; // the light in the lounge against daylight

void vertex() {
	spot = VERTEX;
	eye = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	pane = COLOR.rgb;
	along = vec2(dot(MODEL_MATRIX[3].xyz, normalize(MODEL_MATRIX[0].xyz)), length(MODEL_MATRIX[0].xyz));
}

void fragment() {
	// the front of a piece looks along -z, so the lounge lies at +z
	vec3 way = normalize(spot - eye);
	float size = (length(dFdx(way)) + length(dFdy(way))) * 0.5;
	vec3 room = lounge(vec2(along.x + spot.x * along.y, spot.y - FLOOR), vec3(way.x * along.y, way.yz), CEILING - FLOOR, FAR,
			length(spot - eye), size, fwidth(spot.x) + fwidth(spot.y));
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
