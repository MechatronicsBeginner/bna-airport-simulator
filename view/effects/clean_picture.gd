class_name CleanPicture
extends CompositorEffect
## Repairs broken pixels before the glow makes a white ball of each, counts them, and notes what lay at some of them.
##
## A broken pixel is one that is not a number. Some graphics chips make a few of them in a wet picture and others none, so the counts and
## the notes go into the game's report: the machines that make them are far away.

## Where broken pixels are looked for: in the picture, in the reflections, and in the copy of the picture that the next reflections are
## made of.
enum Place {PICTURE, REFLECTIONS, COPY}
## The engine's own names for its textures, and what it writes into the copy in place of a broken pixel.
const REFLECTIONS: Array[StringName] = [&"rb_ssr", &"final"]
const COPY: Array[StringName] = [&"rb_sslf", &"last_frame"]
const SURFACES: Array[StringName] = [&"forward_clustered", &"normal_roughness"]
const COPY_MARK: float = 100.0
## Pixels along one side of the square that the shader works on at once.
const SQUARE: float = 8.0
## Pictures between two looks at the counts.
const EVERY: int = 60
## How many pixels are noted in all, and how many of them between two looks at most, so that not all come from one picture.
const NOTES: int = 40
const NOTES_AT_ONCE: int = 4
## Bytes of the counts, of one note, and of what the shader is told.
const HEAD: int = 16
const NOTE: int = 48
const TOLD: int = 104

## Broken pixels since the start, by place, and the pictures looked at.
var repaired: PackedInt32Array = [0, 0, 0]
var pictures: int = 0
## Twelve numbers for each noted pixel: its place in the world and its distance from the camera, where its surface faces from the camera
## and how rough that is, and the reflection on it with its share.
var notes: PackedFloat32Array = []

var _device: RenderingDevice = RenderingServer.get_rendering_device()
var _shader: RID
var _pipeline: RID
var _found: RID
var _sampler: RID


func _init() -> void:
	effect_callback_type = EFFECT_CALLBACK_TYPE_POST_TRANSPARENT
	access_resolved_color = true
	needs_normal_roughness = true
	_shader = _device.shader_create_from_spirv((preload("res://view/effects/clean_picture.glsl") as RDShaderFile).get_spirv())
	_pipeline = _device.compute_pipeline_create(_shader)
	_found = _device.storage_buffer_create(HEAD + NOTES * NOTE)
	_device.buffer_clear(_found, 0, HEAD + NOTES * NOTE)
	_sampler = _device.sampler_create(RDSamplerState.new())


## Whether this machine draws with a graphics chip that can do it.
static func is_possible() -> bool:
	return RenderingServer.get_rendering_device() != null


func _render_callback(_type: int, data: RenderData) -> void:
	var buffers: RenderSceneBuffersRD = data.get_render_scene_buffers() as RenderSceneBuffersRD
	var scene: RenderSceneData = data.get_render_scene_data()
	var eye: Transform3D = scene.get_cam_transform()
	var to_world: Projection = Projection(eye) * scene.get_cam_projection().inverse()
	var told: PackedByteArray = PackedByteArray()
	told.resize(TOLD)
	for column: int in 4:
		for row: int in 4:
			told.encode_float((column * 4 + row) * 4, to_world[column][row])
	for axis: int in 3:
		told.encode_float(64 + axis * 4, eye.origin[axis])
	var has_reflections: bool = buffers.has_texture(REFLECTIONS[0], REFLECTIONS[1])
	told.encode_s32(100, 1 if has_reflections else 0)
	# the picture comes first, because its notes hold the reflections as they were
	_repair(buffers, buffers.get_color_layer(0), Place.PICTURE, told)
	if has_reflections:
		_repair(buffers, buffers.get_texture_slice(REFLECTIONS[0], REFLECTIONS[1], 0, 0, 1, 1), Place.REFLECTIONS, told)
	if buffers.has_texture(COPY[0], COPY[1]):
		_repair(buffers, buffers.get_texture_slice(COPY[0], COPY[1], 0, 0, 1, 1), Place.COPY, told)
	pictures += 1
	if pictures % EVERY == 0:
		_device.buffer_get_data_async(_found, _read)


func _repair(buffers: RenderSceneBuffersRD, texture: RID, place: Place, told: PackedByteArray) -> void:
	var format: RDTextureFormat = _device.texture_get_format(texture)
	var picture: RDUniform = RDUniform.new()
	picture.uniform_type = RenderingDevice.UNIFORM_TYPE_IMAGE
	picture.add_id(texture)
	var found: RDUniform = RDUniform.new()
	found.uniform_type = RenderingDevice.UNIFORM_TYPE_STORAGE_BUFFER
	found.binding = 1
	found.add_id(_found)
	var surfaces: RID = buffers.get_texture_slice(SURFACES[0], SURFACES[1], 0, 0, 1, 1)
	var reflections: RID = surfaces
	if place == Place.PICTURE and buffers.has_texture(REFLECTIONS[0], REFLECTIONS[1]):
		reflections = buffers.get_texture_slice(REFLECTIONS[0], REFLECTIONS[1], 0, 0, 1, 1)
	var bound: Array[RDUniform] = [picture, found, _sampled(2, buffers.get_depth_layer(0)), _sampled(3, surfaces), _sampled(4, reflections)]
	told.encode_s32(80, format.width)
	told.encode_s32(84, format.height)
	told.encode_s32(88, place)
	told.encode_float(92, COPY_MARK if place == Place.COPY else 0.0)
	told.encode_u32(96, mini((pictures / EVERY + 1) * NOTES_AT_ONCE, NOTES) if place == Place.PICTURE else 0)
	var list: int = _device.compute_list_begin()
	_device.compute_list_bind_compute_pipeline(list, _pipeline)
	_device.compute_list_bind_uniform_set(list, UniformSetCacheRD.get_cache(_shader, 0, bound), 0)
	_device.compute_list_set_push_constant(list, told, told.size())
	_device.compute_list_dispatch(list, ceili(format.width / SQUARE), ceili(format.height / SQUARE), 1)
	_device.compute_list_end()


func _sampled(binding: int, texture: RID) -> RDUniform:
	var out: RDUniform = RDUniform.new()
	out.uniform_type = RenderingDevice.UNIFORM_TYPE_SAMPLER_WITH_TEXTURE
	out.binding = binding
	out.add_id(_sampler)
	out.add_id(texture)
	return out


func _read(bytes: PackedByteArray) -> void:
	repaired = bytes.slice(0, repaired.size() * 4).to_int32_array()
	notes = bytes.slice(HEAD, HEAD + mini(bytes.decode_s32(HEAD - 4), NOTES) * NOTE).to_float32_array()


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		for thing: RID in [_shader, _found, _sampler]:
			_device.free_rid(thing)
