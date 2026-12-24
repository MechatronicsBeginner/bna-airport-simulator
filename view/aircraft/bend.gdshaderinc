// Bends a wing with its load. Flaps, slats and spoilers keep their own joints; this moves every corner by where it stands on
// the aircraft, so that parts of a wing stay together. The numbers come from WingShape.

uniform mat4 craft = mat4(1.0); // from the world to the aircraft's own axes: right, up, back
uniform vec2 bend = vec2(0.0); // metres that the left and the right tip stand above the wing without load
uniform vec4 wing_root = vec4(0.0); // where the bending starts: to the side, up and back, and the rise of the wing for each metre to the side
uniform vec3 wing_way = vec3(1.0, 0.0, 1.0); // from there to the tip: to the side, back, and the length in metres
uniform vec3 wing_curve = vec3(1.0, 0.0, 0.0); // the shape: share of the way to the power of 2, 3 and 4

vec3 lean(vec3 what, vec3 way, float tilt) {
	return what + tilt * (vec3(0.0, dot(what, way), 0.0) - way * what.y);
}

void bend_wing(mat4 model, inout vec3 corner, inout vec3 normal, inout vec3 tangent, inout vec3 binormal) {
	vec3 place = (craft * model * vec4(corner, 1.0)).xyz;
	float load = place.x < 0.0 ? bend.x : bend.y;
	float aside = abs(place.x) - wing_root.x;
	float share = dot(vec2(aside, place.z - wing_root.z), wing_way.xy) / wing_way.z;
	if (share <= 0.0 || load == 0.0) {
		return;
	}
	float inner = min(share, 1.0);
	float slope = inner * (2.0 * wing_curve.x + inner * (3.0 * wing_curve.y + inner * 4.0 * wing_curve.z));
	float up = inner * inner * (wing_curve.x + inner * (wing_curve.y + inner * wing_curve.z)) + slope * (share - inner);
	float tilt = load * slope / wing_way.z;
	vec3 way = vec3(place.x < 0.0 ? -wing_way.x : wing_way.x, 0.0, wing_way.y);
	float above = place.y - wing_root.y - wing_root.w * aside;
	mat3 turn = mat3(craft) * mat3(model);
	corner += (vec3(0.0, load * up, 0.0) - way * tilt * above) * turn;
	normal = lean(turn * normal, way, tilt) * turn;
	tangent = lean(turn * tangent, way, tilt) * turn;
	binormal = lean(turn * binormal, way, tilt) * turn;
}
