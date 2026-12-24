#[compute]
#version 450
// A pixel that is not a number takes the mean of the sound ones around it, before the glow makes a white ball of it.

layout(local_size_x = 8, local_size_y = 8, local_size_z = 1) in;

layout(rgba16f, set = 0, binding = 0) uniform restrict image2D picture;

struct Note {
	vec4 place; // in the world, and metres from the camera
	vec4 surface; // which way it faces from the camera, and how rough it is
	vec4 reflection;
};

layout(set = 0, binding = 1, std430) restrict buffer Found {
	uint broken[3];
	uint kept;
	Note notes[];
}
found;

layout(set = 0, binding = 2) uniform sampler2D depths;
layout(set = 0, binding = 3) uniform sampler2D surfaces;
layout(set = 0, binding = 4) uniform sampler2D reflections;

layout(push_constant, std430) uniform Params {
	mat4 to_world; // from a place in the picture
	vec4 eye;
	ivec2 size;
	int place; // which of the counts belongs to this picture
	float mark; // what the engine writes in place of a broken pixel, 0 where it leaves them as they are
	uint most; // notes that may exist by now, 0 for none from this picture
	int has_reflections;
}
params;

const int FARTHEST = 4;

// The language's own tests for such numbers may be optimised away. The bits cannot.
bool is_broken(vec3 colour) {
	return any(equal(floatBitsToUint(colour) & uvec3(0x7F800000u), uvec3(0x7F800000u))) || (params.mark > 0.0 && colour == vec3(params.mark));
}

void take_note(ivec2 at) {
	uint number = atomicAdd(found.kept, 1u);
	if (number >= params.most) {
		atomicAdd(found.kept, uint(-1));
		return;
	}
	vec2 spot = (vec2(at) + 0.5) / vec2(params.size);
	vec4 there = params.to_world * vec4(spot * 2.0 - 1.0, texelFetch(depths, at, 0).x, 1.0);
	there.xyz /= there.w;
	vec4 surface = texelFetch(surfaces, at, 0);
	float rough = surface.w > 0.5 ? 1.0 - surface.w : surface.w; // the engine marks what moves in this way
	found.notes[number] = Note(vec4(there.xyz, distance(there.xyz, params.eye.xyz)), vec4(surface.xyz * 2.0 - 1.0, rough * 255.0 / 127.0), params.has_reflections == 1 ? texelFetch(reflections, at, 0) : vec4(0.0));
}

void main() {
	ivec2 at = ivec2(gl_GlobalInvocationID.xy);
	if (any(greaterThanEqual(at, params.size)) || !is_broken(imageLoad(picture, at).rgb)) {
		return;
	}
	atomicAdd(found.broken[params.place], 1u);
	if (params.most > 0u) {
		take_note(at);
	}
	vec3 sum = vec3(0.0);
	float sound = 0.0;
	for (int reach = 1; reach <= FARTHEST && sound == 0.0; reach++) {
		for (int down = -reach; down <= reach; down++) {
			for (int right = -reach; right <= reach; right++) {
				vec3 other = imageLoad(picture, clamp(at + ivec2(right, down), ivec2(0), params.size - 1)).rgb;
				if (!is_broken(other)) {
					sum += other;
					sound += 1.0;
				}
			}
		}
	}
	imageStore(picture, at, vec4(sum / max(sound, 1.0), 1.0));
}
