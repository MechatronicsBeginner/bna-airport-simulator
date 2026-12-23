shader_type spatial;
// Painted metal, small glazing and rubber on jet bridges, masts and roof plant.
// UV: metres along and across. UV2: rib period (0 is smooth), finish (0 paint, 1 glass, 2 rubber). COLOR: paint.

#include "patterns.gdshaderinc"

void fragment() {
	vec3 colour = COLOR.rgb;
	float du = max(fwidth(UV.x), 0.001);
	if (UV2.x > 0.01) {
		colour *= 1.05 - 0.25 * stripes(UV.x, UV2.x, 0.0, UV2.x * 0.3, du);
	}
	bool glazed = UV2.y > 0.5 && UV2.y < 1.5;
	bool rubber = UV2.y > 1.5;
	ALBEDO = linear_colour(colour);
	ROUGHNESS = glazed ? 0.08 : (rubber ? 0.95 : 0.5);
	METALLIC = glazed ? 0.35 : (rubber ? 0.0 : 0.2);
	SPECULAR = glazed ? 0.9 : 0.4;
}
