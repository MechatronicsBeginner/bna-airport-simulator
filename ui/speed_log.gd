class_name SpeedLog
extends Node
## Writes how fast the game draws into a text file, so that a slow spot can be found from afar.
##
## Only runs when the start script names a file: report=PATH. It holds no personal data: the graphics chip, the screen,
## the time each picture took, for each camera, and how the flights went.

## Seconds between two versions of the file.
const EVERY: float = 15.0
## Pictures right after a change of camera are left out, because loading makes them slow only once.
const SETTLE: int = 20

var _path: String
var _game: Game
var _loading_seconds: float
## Microseconds: when the last picture began, and when the file was written last.
var _last: int = Time.get_ticks_usec()
var _written: int = Time.get_ticks_usec()
var _view: StringName = &""
var _new_view: int = 0
## Milliseconds of every picture, by camera, and the sums of what the graphics chip needed for it, the game's own work and the drawing orders.
var _pictures: Dictionary[StringName, PackedFloat32Array] = {}
var _chip: Dictionary[StringName, float] = {}
var _work: Dictionary[StringName, float] = {}
var _orders: Dictionary[StringName, float] = {}
## The longest that the game's own work on one picture took, in milliseconds, by camera.
var _longest_work: Dictionary[StringName, float] = {}
var _most_triangles: int = 0
var _notes: PackedStringArray = PackedStringArray()


func _init(path: String, game: Game, loading_seconds: float) -> void:
	name = "SpeedLog"
	_path = path
	_game = game
	_loading_seconds = loading_seconds


func _ready() -> void:
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)


func _process(_delta: float) -> void:
	# the engine never reports more than an eighth of a second, so the time is taken here
	var now: int = Time.get_ticks_usec()
	var took: float = (now - _last) / 1000.0
	_last = now
	if _game.rig.view != _view:
		_view = _game.rig.view
		_new_view = SETTLE
	_new_view -= 1
	if _new_view < 0 and get_window().has_focus():
		if not _pictures.has(_view):
			_pictures[_view] = PackedFloat32Array()
			_chip[_view] = 0.0
			_work[_view] = 0.0
			_orders[_view] = 0.0
			_longest_work[_view] = 0.0
		_pictures[_view].append(took)
		var picture: RID = get_viewport().get_viewport_rid()
		_chip[_view] += RenderingServer.viewport_get_measured_render_time_gpu(picture)
		_work[_view] += _game.own_work
		_longest_work[_view] = maxf(_longest_work[_view], _game.own_work)
		_orders[_view] += RenderingServer.viewport_get_measured_render_time_cpu(picture) + RenderingServer.get_frame_setup_time_cpu()
		_most_triangles = maxi(_most_triangles, roundi(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))
	if now - _written > EVERY * 1e6:
		_written = now
		_write()


## Adds a line about a picture that had to become simpler, or got something back.
func note_picture(what: String) -> void:
	_note(what)


## Adds a line about a part of the picture that the player switched off to find a fault, with the broken pixels until then.
func note_test(what: String) -> void:
	var broken: int = _game.rig.clean.repaired[CleanPicture.Place.PICTURE] if _game.rig.clean != null else 0
	_note("test, %s switched off, %d broken pixels so far" % [what, broken])


func _note(what: String) -> void:
	_notes.append("After %.0f s in the %s view: %s" % [Time.get_ticks_msec() / 1000.0, _game.rig.view, what])


func _write() -> void:
	var lines: PackedStringArray = [
		"BNA Airport Simulator, version %s" % ProjectSettings.get_setting("application/config/version", "?"),
		"Graphics: %s, %s" % [RenderingServer.get_video_adapter_name(), " ".join(OS.get_video_adapter_driver_info())],
		"Window %s, scaling %.2f, screen %.0f Hz, at most %d pictures a second" % [
			get_window().size, _game.controls.ui_scale(), DisplayServer.screen_get_refresh_rate(), Engine.max_fps],
		"Loading took %.1f s" % _loading_seconds,
		"Graphics memory %.0f MB, memory %.0f MB, up to %.1f million triangles" % [
			Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED) / 1e6, Performance.get_monitor(Performance.MEMORY_STATIC) / 1e6, _most_triangles / 1e6],
		"", "camera\tpictures\taverage ms\tslowest 1 in 100 ms\tslowest ms\tgraphics chip ms\tgame's own work ms\tdrawing orders ms\tlongest own work ms",
	]
	for view: StringName in _pictures:
		var sorted: PackedFloat32Array = _pictures[view].duplicate()
		sorted.sort()
		var total: float = 0.0
		for one: float in sorted:
			total += one
		lines.append("%s\t%d\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f\t%.2f" % [view, sorted.size(), total / sorted.size(), sorted[floori(sorted.size() * 0.99)],
				sorted[-1], _chip[view] / sorted.size(), _work[view] / sorted.size(), _orders[view] / sorted.size(), _longest_work[view]])
	lines.append_array(_flights())
	lines.append_array(_notes)
	lines.append_array(_broken())
	lines.append_array(_errors())
	var file: FileAccess = FileAccess.open(_path, FileAccess.WRITE)
	if file != null:
		file.store_string("\n".join(lines) + "\n")


func _flights() -> PackedStringArray:
	var ops: OpsModule = _game.ops
	return ["", "Flights in %.0f minutes of game time: %d in, %d out, %d went around, %d turns of the airport, %d squeezed, %d here now" % [
			_game.sim.now / 60000.0, ops.arrived, ops.departed, ops.gone_around, ops.turned_around, ops.squeezed, ops.visits.size()]]


## Broken pixels in the picture, and what lay at some of them.
func _broken() -> PackedStringArray:
	var clean: CleanPicture = _game.rig.clean
	if clean == null:
		return []
	var out: PackedStringArray = ["", "Broken pixels repaired in %d pictures: %d in the picture, %d in the reflections, %d in the copy for the next reflections" % [
			clean.pictures, clean.repaired[CleanPicture.Place.PICTURE], clean.repaired[CleanPicture.Place.REFLECTIONS], clean.repaired[CleanPicture.Place.COPY]]]
	for at: int in range(0, clean.notes.size(), 12):
		var n: PackedFloat32Array = clean.notes.slice(at, at + 12)
		out.append("  east %.1f, north %.1f, height %.1f, %.0f m away; faces %.2f %.2f %.2f, roughness %.2f; reflection %.3f %.3f %.3f, share %.3f" % [
				n[0], -n[2], n[1], n[3], n[4], n[5], n[6], n[7], n[8], n[9], n[10], n[11]])
	return out


## Errors that the engine noted since the start.
func _errors() -> PackedStringArray:
	var out: PackedStringArray = ["", "Errors:"]
	for line: String in FileAccess.get_file_as_string("user://logs/godot.log").split("\n"):
		if line.contains("ERROR") and out.size() < 42:
			out.append(line.left(300))
	return out
