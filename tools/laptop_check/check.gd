extends Node
## A one-time test on the player's laptop. It draws a full-size BNA with three sets of graphics settings and times
## them, times the processor, and records what the trackpad sends. Everything goes into laptop-check-result.txt,
## with one picture per view. The start script passes the folder for them as "--folder=<path>".
##
## For a machine without a graphics chip: add "-- --quick" to skip the waiting and draw only a few frames, and
## "--pictures" to stop after the pictures. "--trackpad" goes straight to the trackpad.

signal went_on

enum Quality { BEST, UPSCALED, LIGHT }

const TestWorld: GDScript = preload("res://tools/laptop_check/test_world.gd")
const QUALITY_NAMES: PackedStringArray = ["best", "best, upscaled from 67%", "light"]
const GESTURES: Dictionary[String, String] = {
	"up and down": "Slide two fingers up and down for a few seconds.",
	"left and right": "Slide two fingers left and right for a few seconds.",
	"in circles": "Slide two fingers in slow circles for a few seconds.",
	"pinch": "Pinch two fingers together and spread them apart, a few times.",
}
const WHEELS: Dictionary[int, String] = {
	MOUSE_BUTTON_WHEEL_UP: "wheel up", MOUSE_BUTTON_WHEEL_DOWN: "wheel down",
	MOUSE_BUTTON_WHEEL_LEFT: "wheel left", MOUSE_BUTTON_WHEEL_RIGHT: "wheel right",
}
const RESULT: String = "laptop-check-result.txt"
const RAW_EVENTS: int = 120

var _quick: bool = false
var _settle: float = 1.5
var _measure_time: float = 6.0
var _folder: String = ""
var _lines: PackedStringArray = []
var _world: Node3D
var _cover := ColorRect.new()
var _text := Label.new()
var _note := Label.new()
var _marker := ColorRect.new()
var _listening: bool = false
var _heard: Dictionary[String, PackedFloat64Array] = {}
var _raw: PackedStringArray = []
var _heard_since: int = 0
var _finished: bool = false


func _ready() -> void:
	_quick = "--quick" in OS.get_cmdline_user_args()
	if _quick:
		_settle = 0.0
		_measure_time = 0.0
	else:
		get_window().mode = Window.MODE_FULLSCREEN
	# The window takes a moment to reach its full size, and the text is sized to fit it.
	for i: int in 10:
		await get_tree().process_frame
	_build_screen()
	_folder = _find_folder()
	_describe_machine()
	await _ask("Laptop check for the BNA game\n\nPlug in the charger, then press Space.\n\n"
		+ "It takes about three minutes. The first two only measure, so leave the trackpad alone.\n"
		+ "After that you slide and pinch on it. Esc stops the check at any time.\n\n"
		+ "Graphics chip: %s" % RenderingServer.get_video_adapter_name())
	if "--trackpad" not in OS.get_cmdline_user_args():
		await _load_world()
		await _measure_everything()
		_measure_processor()
		_save()
		_world.visible = false
	await _test_trackpad()
	_finished = true
	_save()
	_say("Done, thank you.\n\nClaude reads the result from this folder:\n%s\n\nPress Esc to close." % _folder)
	if _quick:
		print("\n".join(_lines))
		get_tree().quit()


func _input(event: InputEvent) -> void:
	if _listening:
		_hear(event)
	var key: InputEventKey = event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	if key.keycode == KEY_ESCAPE:
		if not _finished:
			_lines.append("stopped early with Esc")
			_save()
		get_tree().quit()
	elif key.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]:
		went_on.emit()


func _build_screen() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	_cover.color = Color(0.07, 0.09, 0.12)
	_cover.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	layer.add_child(_cover)
	_marker.color = Color(0.95, 0.66, 0.2)
	_marker.visible = false
	layer.add_child(_marker)
	var unit: float = get_window().size.y / 1000.0
	for label: Label in [_text, _note]:
		label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.7))
		label.add_theme_constant_override("outline_size", int(6 * unit))
		layer.add_child(label)
	_text.add_theme_font_size_override("font_size", int(30 * unit))
	_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_text.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_note.add_theme_font_size_override("font_size", int(22 * unit))
	_note.position = Vector2(30, 24) * unit


func _say(text: String) -> void:
	_cover.visible = true
	_note.text = ""
	_text.text = text


func _ask(text: String) -> void:
	_say(text)
	if _quick:
		await get_tree().process_frame
	else:
		await went_on


## The folder named on the command line if it can be written to, else the game's own data folder.
func _find_folder() -> String:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--folder="):
			var folder: String = argument.trim_prefix("--folder=")
			var probe: FileAccess = FileAccess.open(folder.path_join(RESULT), FileAccess.WRITE)
			if probe != null:
				probe.store_line("The check has started but has not finished yet.")
				probe.close()
				return folder
	return OS.get_user_data_dir()


func _save() -> void:
	var file: FileAccess = FileAccess.open(_folder.path_join(RESULT), FileAccess.WRITE)
	if file != null:
		file.store_string("\n".join(_lines) + "\n")
		file.close()


func _describe_machine() -> void:
	var memory: Dictionary = OS.get_memory_info()
	var screen: Vector2i = DisplayServer.screen_get_size()
	_lines.append("laptop check, version %s, %s" % [ProjectSettings.get_setting("application/config/version"),
		Time.get_datetime_string_from_system(false, true)])
	_lines.append("graphics chip: %s (%s), type %d, %s" % [RenderingServer.get_video_adapter_name(),
		RenderingServer.get_video_adapter_vendor(), RenderingServer.get_video_adapter_type(),
		RenderingServer.get_video_adapter_api_version()])
	_lines.append("driver: %s" % ", ".join(OS.get_video_adapter_driver_info()))
	_lines.append("processor: %s, %d threads" % [OS.get_processor_name(), OS.get_processor_count()])
	_lines.append("memory: %.1f GB, %.1f GB available" % [memory["physical"] / 1e9, memory["available"] / 1e9])
	_lines.append("system: %s %s" % [OS.get_distribution_name(), OS.get_version()])
	_lines.append("screen: %d x %d at %.1f Hz, %d dpi, scale %.2f, window %d x %d" % [screen.x, screen.y,
		DisplayServer.screen_get_refresh_rate(), DisplayServer.screen_get_dpi(), DisplayServer.screen_get_scale(),
		get_window().size.x, get_window().size.y])


func _load_world() -> void:
	var begin: int = Time.get_ticks_msec()
	_world = TestWorld.new()
	add_child(_world)
	var steps: PackedStringArray = []
	var last: Array[int] = [begin]
	var report: Callable = func(step: String) -> void:
		var now: int = Time.get_ticks_msec()
		steps.append("%d ms, %s" % [now - last[0], step])
		last[0] = now
		_say("Building BNA: %s" % step)
	await _world.build(report)
	_lines.append("building the scene: %.1f s (time before each step: %s)" % [(Time.get_ticks_msec() - begin) / 1000.0, "; ".join(steps)])
	for problem: String in _world.problems:
		_lines.append("problem: " + problem)


func _set_quality(quality: Quality) -> void:
	var rich: bool = quality != Quality.LIGHT
	var viewport: Viewport = get_viewport()
	viewport.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR2 if quality == Quality.UPSCALED else Viewport.SCALING_3D_MODE_BILINEAR
	viewport.scaling_3d_scale = 0.67 if quality == Quality.UPSCALED else 1.0
	viewport.msaa_3d = [Viewport.MSAA_4X, Viewport.MSAA_DISABLED, Viewport.MSAA_2X][quality]
	var environment: Environment = _world.environment
	environment.ssao_enabled = rich
	environment.glow_enabled = rich
	environment.volumetric_fog_enabled = rich
	RenderingServer.directional_shadow_atlas_set_size(4096 if rich else 2048, true)
	RenderingServer.directional_soft_shadow_filter_set_quality(
		RenderingServer.SHADOW_QUALITY_SOFT_HIGH if rich else RenderingServer.SHADOW_QUALITY_SOFT_LOW)


func _measure_everything() -> void:
	_text.text = ""
	_cover.visible = false
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	var count: int = 0
	var qualities: Array = [Quality.BEST] if "--pictures" in OS.get_cmdline_user_args() else Quality.values()
	for quality: Quality in qualities:
		_set_quality(quality)
		for view: int in TestWorld.VIEW_NAMES.size():
			count += 1
			_note.text = "Measuring %d of %d" % [count, Quality.size() * TestWorld.VIEW_NAMES.size() + 1]
			await _measure("%s | %s" % [QUALITY_NAMES[quality], TestWorld.VIEW_NAMES[view]], view, quality == Quality.BEST)
		_save()
	if qualities.size() == 1:
		return
	# The same landing as a player would see it, in step with the screen.
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED)
	_set_quality(Quality.UPSCALED)
	_note.text = "Measuring %d of %d" % [count + 1, count + 1]
	await _measure("in step with the screen | landing on 2L", TestWorld.View.LANDING, false)


func _measure(label: String, view: int, picture: bool) -> void:
	var viewport: RID = get_viewport().get_viewport_rid()
	var begin: int = Time.get_ticks_usec()
	var frames: int = 0
	# Shaders and textures settle first, so the numbers describe normal play.
	while frames < 2 or Time.get_ticks_usec() - begin < _settle * 1e6:
		_world.show_view(view, _seconds_since(begin))
		await get_tree().process_frame
		frames += 1
	var times: PackedFloat64Array = []
	var chip: float = 0.0
	var processor: float = 0.0
	var from: int = Time.get_ticks_usec()
	var last: int = from
	while times.size() < 2 or last - from < _measure_time * 1e6:
		_world.show_view(view, _seconds_since(begin))
		await get_tree().process_frame
		var now: int = Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		last = now
		chip += RenderingServer.viewport_get_measured_render_time_gpu(viewport)
		processor += RenderingServer.viewport_get_measured_render_time_cpu(viewport) + RenderingServer.get_frame_setup_time_cpu()
	var total: float = 0.0
	for time: float in times:
		total += time
	var count: int = times.size()
	times.sort()
	_lines.append("%s: %.1f fps, slowest 1%% %.1f fps, worst frame %.1f ms, chip %.2f ms, processor %.2f ms, %.1f M triangles, %d draws" % [
		label, 1000.0 * count / total, 1000.0 / times[int(0.99 * (count - 1))], times[count - 1], chip / count, processor / count,
		Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME) / 1e6,
		Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)])
	if picture:
		_lines.append("    graphics memory %.2f GB, engine memory %.2f GB" % [
			Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e9, OS.get_static_memory_usage() / 1e9])
		_note.visible = false
		await RenderingServer.frame_post_draw
		await RenderingServer.frame_post_draw
		get_viewport().get_texture().get_image().save_jpg(_folder.path_join("laptop-check-view-%d.jpg" % (view + 1)), 0.88)
		_note.visible = true


## Without a graphics chip a frame takes seconds, and the aircraft would fly through the ground.
func _seconds_since(begin: int) -> float:
	return 5.0 if _quick else (Time.get_ticks_usec() - begin) / 1e6


## Times plain arithmetic like that of the flight model, to compare this processor with the machine that runs the tests.
func _measure_processor() -> void:
	var steps: int = 3000000
	var height: float = 100.0
	var speed: float = 0.0
	var begin: int = Time.get_ticks_usec()
	for i: int in steps:
		var push: float = maxf(0.0, 1.0 - height) * 900.0 - 9.81 - 0.02 * speed * absf(speed)
		speed += push * 0.004
		height += speed * 0.004
	_lines.append("arithmetic: %.1f ns per step (result %.3f)" % [(Time.get_ticks_usec() - begin) * 1000.0 / steps, height])


func _test_trackpad() -> void:
	var unit: float = get_window().size.y / 1000.0
	for gesture: String in GESTURES:
		_say("Trackpad: %s\n\nThe orange square should follow your fingers. If it does not, that is worth knowing too.\nThen press Space.\n\n\n\n\n\n\n\n\n\n\n" % GESTURES[gesture])
		_marker.size = Vector2.ONE * 130.0 * unit
		_marker.pivot_offset = _marker.size / 2.0
		_marker.position = Vector2(get_window().size) * Vector2(0.5, 0.65) - _marker.size / 2.0
		_marker.scale = Vector2.ONE
		_marker.visible = true
		_heard.clear()
		_raw.clear()
		_heard_since = Time.get_ticks_msec()
		_listening = true
		if _quick:
			await get_tree().process_frame
		else:
			await went_on
		_listening = false
		_marker.visible = false
		_write_heard(gesture)
		_save()


func _hear(event: InputEvent) -> void:
	var name: String = ""
	var value: float = 0.0
	var move := Vector2.ZERO
	var button: InputEventMouseButton = event as InputEventMouseButton
	var pan: InputEventPanGesture = event as InputEventPanGesture
	var magnify: InputEventMagnifyGesture = event as InputEventMagnifyGesture
	if button != null and WHEELS.has(button.button_index):
		if not button.pressed:
			return
		value = button.factor
		name = WHEELS[button.button_index] + (" with Ctrl" if button.ctrl_pressed else "") + (" with Shift" if button.shift_pressed else "")
		var ways: Dictionary[int, Vector2] = {MOUSE_BUTTON_WHEEL_UP: Vector2.DOWN, MOUSE_BUTTON_WHEEL_DOWN: Vector2.UP,
			MOUSE_BUTTON_WHEEL_LEFT: Vector2.RIGHT, MOUSE_BUTTON_WHEEL_RIGHT: Vector2.LEFT}
		move = ways[button.button_index] * maxf(value, 0.01) * 60.0
		if button.ctrl_pressed:
			_marker.scale *= 1.0 + 0.004 * move.y
			move = Vector2.ZERO
	elif pan != null:
		name = "pan gesture"
		value = pan.delta.length()
		move = -pan.delta * 20.0
	elif magnify != null:
		name = "pinch gesture"
		value = magnify.factor
		_marker.scale *= value
	else:
		return
	_marker.position = (_marker.position + move).clamp(Vector2.ZERO, Vector2(get_window().size) - _marker.size)
	_marker.scale = _marker.scale.clampf(0.2, 5.0)
	if not _heard.has(name):
		_heard[name] = PackedFloat64Array()
	_heard[name].append(value)
	if _raw.size() < RAW_EVENTS:
		_raw.append("%d ms %s %.4f" % [Time.get_ticks_msec() - _heard_since, name, value])


func _write_heard(gesture: String) -> void:
	_lines.append("trackpad, %s: %s" % [gesture, "nothing arrived" if _heard.is_empty() else ""])
	for name: String in _heard:
		var values: PackedFloat64Array = _heard[name]
		var total: float = 0.0
		for value: float in values:
			total += value
		values.sort()
		_lines.append("    %s: %d times, size %.4f to %.4f, average %.4f" % [name, values.size(), values[0], values[values.size() - 1],
			total / values.size()])
	if not _raw.is_empty():
		_lines.append("    first events: " + "; ".join(_raw))
