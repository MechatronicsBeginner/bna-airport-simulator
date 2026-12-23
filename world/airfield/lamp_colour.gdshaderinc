// What a lamp shows to the camera. angle: a PAPI lamp's setting in degrees, or -1 for a runway end light.
// heading: compass, radians: for PAPI where the unit looks to, for end lights the landing direction.

vec4 lamp_colour(vec3 lamp, vec3 camera, float angle, float heading) {
	vec3 to_camera = camera - lamp;
	vec2 flat_way = normalize(to_camera.xz);
	float ahead = dot(flat_way, vec2(sin(heading), -cos(heading)));
	if (angle < 0.0) {
		// red for those on the runway, green for those on the approach
		return ahead > 0.0 ? vec4(1.0, 0.04, 0.02, 1.0) : vec4(0.04, 1.0, 0.35, 1.0);
	}
	float above = degrees(atan(to_camera.y, length(to_camera.xz)));
	float white = smoothstep(-0.03, 0.03, above - angle);
	// the beam is some twenty degrees wide
	float seen = smoothstep(0.80, 0.94, ahead);
	return vec4(mix(vec3(1.0, 0.02, 0.01), vec3(1.0, 0.95, 0.82), white), seen);
}
