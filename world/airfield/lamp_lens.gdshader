shader_type spatial;
// The glass of a PAPI or runway end lamp. UV2: angle and heading, see lamp_colour.gdshaderinc.

#include "res://world/airfield/lamp_colour.gdshaderinc"

uniform float strength = 4.0; // times the brightness of white paper in daylight

varying vec3 lamp;

void vertex() {
	lamp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec4 shown = lamp_colour(lamp, CAMERA_POSITION_WORLD, UV2.x, UV2.y);
	ALBEDO = vec3(0.04);
	ROUGHNESS = 0.1;
	EMISSION = shown.rgb * mix(0.04, strength, shown.a);
}
