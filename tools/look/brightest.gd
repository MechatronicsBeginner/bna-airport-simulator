class_name Brightest
extends CompositorEffect
## Finds the brightest pixel of a picture before tone mapping. Reflections in screen space keep a brightness L as L / (1 + L) in 16-bit
## numbers. Above about 4,000 some graphics chips round that to 1, the way back divides by 0, and the glow turns the broken pixel into a
## white ball. So whatever is drawn while such reflections are on must stay well below.

const CODE: String = """#version 450
layout(local_size_x = 8, local_size_y = 8, local_size_z = 1) in;
layout(rgba16f, set = 0, binding = 0) uniform restrict readonly image2D picture;
layout(set = 0, binding = 1, std430) restrict buffer Found { uint broken; uint brightest; } found;
layout(push_constant, std430) uniform Params { ivec2 size; ivec2 unused; } params;
void main() {
	ivec2 at = ivec2(gl_GlobalInvocationID.xy);
	if (any(greaterThanEqual(at, params.size))) {
		return;
	}
	vec3 colour = imageLoad(picture, at).rgb;
	if (any(equal(floatBitsToUint(colour) & uvec3(0x7F800000u), uvec3(0x7F800000u)))) {
		atomicAdd(found.broken, 1u);
		return;
	}
	atomicMax(found.brightest, uint(max(colour.r, max(colour.g, colour.b)) * 100.0));
}
"""

var _device: RenderingDevice = RenderingServer.get_rendering_device()
var _shader: RID
var _pipeline: RID
var _found: RID


func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT
	access_resolved_color = true
	var source: RDShaderSource = RDShaderSource.new()
	source.language = RenderingDevice.SHADER_LANGUAGE_GLSL
	source.source_compute = CODE
	_shader = _device.shader_create_from_spirv(_device.shader_compile_spirv_from_source(source))
	_pipeline = _device.compute_pipeline_create(_shader)
	_found = _device.storage_buffer_create(8)


func _render_callback(_type: int, data: RenderData) -> void:
	var buffers: RenderSceneBuffersRD = data.get_render_scene_buffers() as RenderSceneBuffersRD
	var size: Vector2i = buffers.get_internal_size()
	_device.buffer_clear(_found, 0, 8)
	var picture: RDUniform = RDUniform.new()
	picture.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE
	picture.binding = 0
	picture.add_id(buffers.get_color_layer(0))
	var found: RDUniform = RDUniform.new()
	found.uniform_type = RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
	found.binding = 1
	found.add_id(_found)
	var push: PackedByteArray = PackedInt32Array([size.x, size.y, 0, 0]).to_byte_array()
	var list: int = _device.compute_list_begin()
	_device.compute_list_bind_compute_pipeline(list, _pipeline)
	_device.compute_list_bind_uniform_set(list, UniformSetCacheRD.get_cache(_shader, 0, [picture, found]), 0)
	_device.compute_list_set_push_constant(list, push, push.size())
	_device.compute_list_dispatch(list, ceili(size.x / 8.0), ceili(size.y / 8.0), 1)
	_device.compute_list_end()


## The brightest pixel of the last picture, where 1 is white paper in dim daylight, and how many pixels are broken.
func report() -> String:
	var values: PackedInt32Array = _device.buffer_get_data(_found).to_int32_array()
	return "brightest pixel %.0f, broken pixels %d" % [values[1] / 100.0, values[0]]
