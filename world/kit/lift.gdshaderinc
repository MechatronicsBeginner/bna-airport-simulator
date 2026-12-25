// The box of a catering truck on its scissor arms. The model is made with the box up (tools/workshop/models/catering_truck.py). This brings
// it down, folds the platform up against its front wall and draws in the feet, so that the truck can drive.

uniform bool lifts = false;
// how far the box is up, from 0 as it drives to 1
// the number is given because body, writing and glass have different uniforms, and all three must find it at the same place
instance uniform float lifted : instance_index(4) = 1.0;

// metres above the ground, and ahead of the model's middle
const float LIFT_FOOT = 0.95; // the frame on which the arms stand
const float LIFT_TOP = 2.51; // where they end below the raised box
const float LIFT_FLOOR = 2.75;
const float LIFT_WAY = 1.5;
const float LIFT_WALL = 1.76; // the front wall of the box
const vec2 LIFT_LEGS = vec2(1.45, -3.45); // the feet that carry the truck while the box is up
const float LIFT_LEG_WAY = 0.30;

void lower_box(inout vec3 place, inout vec3 normal) {
	float down = LIFT_WAY * (1.0 - smoothstep(0.08, 0.80, lifted));
	float ahead = -place.z;
	if (ahead > LIFT_WALL + 0.001 && place.y > LIFT_TOP + 0.09) {
		// the rails lie down, then the platform swings up
		float folded = 1.0 - smoothstep(0.80, 1.0, lifted);
		float turn = 1.52 * folded;
		float above = (place.y - LIFT_FLOOR) * mix(1.0, 0.07, smoothstep(0.0, 0.4, folded));
		float out_there = ahead - LIFT_WALL;
		place.z = -(LIFT_WALL + out_there * cos(turn) - above * sin(turn) + 0.12 * folded);
		place.y = LIFT_FLOOR + out_there * sin(turn) + above * cos(turn) - down;
		normal = vec3(normal.x, normal.y * cos(turn) - normal.z * sin(turn), normal.y * sin(turn) + normal.z * cos(turn));
	} else if (ahead <= LIFT_WALL + 0.001 && place.y > LIFT_TOP) {
		place.y -= down;
	} else if (ahead <= LIFT_WALL + 0.001 && place.y > LIFT_FOOT) {
		place.y = mix(LIFT_FOOT, LIFT_TOP - down, (place.y - LIFT_FOOT) / (LIFT_TOP - LIFT_FOOT));
	} else if (place.y < 0.42 && min(abs(ahead - LIFT_LEGS.x), abs(ahead - LIFT_LEGS.y)) < 0.17) {
		place.y += LIFT_LEG_WAY * (1.0 - smoothstep(0.0, 0.08, lifted));
	}
}
