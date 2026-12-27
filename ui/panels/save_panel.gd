class_name SavePanel
extends PanelContainer
## Save, load, and autosave management. Saves live in user://saves/, daily 05:00 autosaves in user://autosaves/ (pruned to 5).

signal loaded()

const DEFAULT_SAVE_DIR: String = "user://saves"
const DEFAULT_AUTOSAVE_DIR: String = "user://autosaves"
const EXTENSION: String = ".bnasave"
const AUTOSAVE_HOUR: int = 5
const MIN_WIDTH: float = 480.0
const LIST_HEIGHT: float = 280.0
const NAME_WIDTH: float = 220.0
const INFO_WIDTH: float = 260.0
const INVALID_CHARS: String = "/\\:*?\"<>|"


class Entry:
	extends RefCounted
	var path: String
	var name: String
	var is_auto: bool
	var modified: int
	var game_now: int


var save_dir: String = DEFAULT_SAVE_DIR
var autosave_dir: String = DEFAULT_AUTOSAVE_DIR
var room: float = 600.0:
	set(value):
		if value != room:
			room = value
			fit()

var _k: float
var _sim: Sim
var _name_input: LineEdit
var _save_button: Button
var _message: Label
var _confirm_box: PanelContainer
var _confirm_label: Label
var _confirm_yes: Button
var _confirm_no: Button
var _pending_action: String = ""
var _pending_path: String = ""
var _scroll: ScrollContainer
var _list_box: VBoxContainer
var _empty_label: Label
var _meta_cache: Dictionary[String, Array] = {}
var _entries: Array[Entry] = []


func _init(k: float, sim: Sim, p_save_dir: String = DEFAULT_SAVE_DIR, p_autosave_dir: String = DEFAULT_AUTOSAVE_DIR) -> void:
	name = "SavePanel"
	_k = k
	_sim = sim
	save_dir = p_save_dir
	autosave_dir = p_autosave_dir
	custom_minimum_size.x = MIN_WIDTH * k

	var root: VBoxContainer = VBoxContainer.new()
	root.add_theme_constant_override("separation", roundi(8.0 * k))
	add_child(root)

	root.add_child(UiStyle.label("Save current game", k, UiStyle.SMALL_SIZE, UiStyle.QUIET))
	var save_row: HBoxContainer = HBoxContainer.new()
	root.add_child(save_row)

	_name_input = LineEdit.new()
	_name_input.name = "SaveName"
	_name_input.placeholder_text = "Save name"
	_name_input.custom_minimum_size = Vector2(NAME_WIDTH * k, UiStyle.BUTTON_HEIGHT * k)
	_name_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name_input.text_submitted.connect(func(_text: String) -> void:
		release_inputs()
		_request_save(_name_input.text))
	save_row.add_child(_name_input)

	_save_button = UiStyle.button("Save", k)
	_save_button.name = "SaveButton"
	_save_button.pressed.connect(func() -> void:
		release_inputs()
		_request_save(_name_input.text))
	save_row.add_child(_save_button)

	_message = UiStyle.label("", k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
	_message.visible = false
	root.add_child(_message)

	_confirm_box = PanelContainer.new()
	_confirm_box.name = "ConfirmBox"
	_confirm_box.visible = false
	_confirm_box.add_theme_stylebox_override("panel", UiStyle.box(Color(UiStyle.ACCENT, 0.14), 7.0 * k, 8.0 * k))
	root.add_child(_confirm_box)
	var confirm_row: HBoxContainer = HBoxContainer.new()
	_confirm_box.add_child(confirm_row)
	_confirm_label = UiStyle.label("", k, UiStyle.TEXT_SIZE, UiStyle.INK)
	_confirm_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_confirm_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	confirm_row.add_child(_confirm_label)
	_confirm_yes = UiStyle.button("Confirm", k)
	_confirm_yes.name = "ConfirmYes"
	_confirm_yes.pressed.connect(_run_pending)
	confirm_row.add_child(_confirm_yes)
	_confirm_no = UiStyle.button("Cancel", k)
	_confirm_no.name = "ConfirmNo"
	_confirm_no.pressed.connect(_clear_confirm)
	confirm_row.add_child(_confirm_no)

	root.add_child(UiStyle.label("Saved games", k, UiStyle.SMALL_SIZE, UiStyle.QUIET))
	_empty_label = UiStyle.label("No saved games yet", k, UiStyle.TEXT_SIZE, UiStyle.QUIET)
	root.add_child(_empty_label)

	_scroll = ScrollContainer.new()
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.custom_minimum_size.y = LIST_HEIGHT * k
	root.add_child(_scroll)
	_list_box = VBoxContainer.new()
	_list_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list_box.add_theme_constant_override("separation", roundi(4.0 * k))
	_scroll.add_child(_list_box)


## Re-reads both save folders and fills the default save name for the current game clock.
func refresh() -> void:
	_name_input.text = _default_name(_sim.now)
	_clear_confirm()
	_rebuild_list()


## Drops keyboard focus from the name box so game shortcuts keep working when closed.
func release_inputs() -> void:
	if _name_input.is_inside_tree():
		_name_input.release_focus()


## Writes a daily 05:00 autosave with a strictly growing numeric prefix and prunes only autosave_dir.
func write_autosave() -> Error:
	var err: Error = DirAccess.make_dir_recursive_absolute(autosave_dir)
	if err != OK:
		return err
	var next_number: int = _next_autosave_number()
	var day: int = SimTime.day_of(_sim.now)
	var file_name: String = "%06d_day_%d_0500%s" % [next_number, day, EXTENSION]
	var path: String = autosave_dir.path_join(file_name)
	err = SaveFile.write(path, _sim.save_state())
	if err == OK:
		SaveFile.prune(autosave_dir)
		_meta_cache.erase(path)
	return err


## Fits the scroll area inside `room`.
func fit() -> void:
	if not is_node_ready():
		return
	var frame: float = get_theme_stylebox("panel").get_minimum_size().y
	var used: float = frame + 160.0 * _k
	_scroll.custom_minimum_size.y = clampf(room - used, UiStyle.BUTTON_HEIGHT * _k, LIST_HEIGHT * _k)


## Sets the save name input text, for tests.
func set_save_name(text: String) -> void:
	_name_input.text = text


## Returns the Save button, for tests.
func save_button() -> Button:
	return _save_button


## Returns the confirmation button (Overwrite / Load), for tests.
func confirm_button() -> Button:
	return _confirm_yes


## Returns the cancel button for confirmation, for tests.
func cancel_button() -> Button:
	return _confirm_no


## Returns whether a confirmation prompt is currently visible.
func is_confirming() -> bool:
	return _confirm_box.visible


## Returns the Load button for the listed entry matching `target_name`, or null.
func load_button(target_name: String) -> Button:
	for child: Node in _list_box.get_children():
		var button: Button = child as Button
		if button != null and button.has_meta(&"save_name") and str(button.get_meta(&"save_name")) == target_name:
			return button
	return null


## Returns the visible status/error message text.
func message_text() -> String:
	return _message.text


## Returns the empty-state text if visible, or "".
func empty_text() -> String:
	return _empty_label.text if _empty_label.visible else ""


## Returns the display entries in newest-first order.
func entries() -> Array[Entry]:
	return _entries


func _request_save(raw_name: String) -> void:
	var clean: String = sanitize_name(raw_name)
	if clean == "":
		clean = _default_name(_sim.now)
	_name_input.text = clean
	var path: String = save_dir.path_join(clean + EXTENSION)
	if FileAccess.file_exists(path):
		_ask_confirm("overwrite", path, "Overwrite %s?" % clean)
		return
	_write_save(path)


func _request_load(entry: Entry) -> void:
	_ask_confirm("load", entry.path, "Load %s?" % entry.name)


func _ask_confirm(action: String, path: String, text: String) -> void:
	_pending_action = action
	_pending_path = path
	_confirm_label.text = text
	_confirm_box.visible = true


func _clear_confirm() -> void:
	_pending_action = ""
	_pending_path = ""
	_confirm_box.visible = false


func _run_pending() -> void:
	var action: String = _pending_action
	var path: String = _pending_path
	_clear_confirm()
	if action == "overwrite":
		_write_save(path)
	elif action == "load":
		_load_save(path)


func _write_save(path: String) -> void:
	var err: Error = DirAccess.make_dir_recursive_absolute(save_dir)
	if err == OK:
		err = SaveFile.write(path, _sim.save_state())
	if err != OK:
		_show_message("Could not save game (error %d)." % err, UiStyle.BAD)
		return
	_meta_cache.erase(path)
	_show_message("Saved %s." % path.get_file().trim_suffix(EXTENSION), UiStyle.GOOD)
	_rebuild_list()


func _load_save(path: String) -> void:
	var state: Dictionary = SaveFile.read(path)
	if state.is_empty():
		_show_message("Could not load save: missing, damaged, or from a newer version.", UiStyle.BAD)
		return
	_sim.load_state(state)
	_show_message("Loaded %s." % path.get_file().trim_suffix(EXTENSION), UiStyle.GOOD)
	loaded.emit()


func _show_message(text: String, colour: Color) -> void:
	_message.text = text
	_message.add_theme_color_override("font_color", colour)
	_message.visible = text != ""


func _rebuild_list() -> void:
	for child: Node in _list_box.get_children():
		_list_box.remove_child(child)
		child.queue_free()
	_entries = _scan_entries()
	_empty_label.visible = _entries.is_empty()
	_scroll.visible = not _entries.is_empty()
	for entry: Entry in _entries:
		var button: Button = UiStyle.button("", _k)
		button.set_meta(&"save_name", entry.name)
		button.custom_minimum_size = Vector2((INFO_WIDTH + NAME_WIDTH) * _k, (UiStyle.BUTTON_HEIGHT + 6.0) * _k)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.pressed.connect(_request_load.bind(entry))
		_list_box.add_child(button)

		var row: HBoxContainer = HBoxContainer.new()
		row.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		row.offset_left = 10.0 * _k
		row.offset_right = -10.0 * _k
		button.add_child(row)

		var prefix: String = "[Auto] " if entry.is_auto else ""
		var name_label: Label = UiStyle.label(prefix + entry.name, _k, UiStyle.TEXT_SIZE, UiStyle.INK)
		name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		name_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		name_label.clip_text = true
		name_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_child(name_label)

		var game_part: String = FlightWords.day_clock(entry.game_now) if entry.game_now >= 0 else "Unreadable"
		var date_dict: Dictionary = Time.get_date_dict_from_unix_time(entry.modified)
		var date_part: String = "%04d-%02d-%02d" % [int(date_dict["year"]), int(date_dict["month"]), int(date_dict["day"])]
		var info_label: Label = UiStyle.label("%s · %s" % [game_part, date_part], _k, UiStyle.SMALL_SIZE, UiStyle.QUIET)
		info_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		info_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_child(info_label)


func _scan_entries() -> Array[Entry]:
	var found: Array[Entry] = []
	_collect(save_dir, false, found)
	_collect(autosave_dir, true, found)
	found.sort_custom(func(one: Entry, other: Entry) -> bool:
		if one.modified != other.modified:
			return one.modified > other.modified
		if one.game_now != other.game_now:
			return one.game_now > other.game_now
		return one.name > other.name)
	return found


func _collect(folder: String, is_auto: bool, out: Array[Entry]) -> void:
	if not DirAccess.dir_exists_absolute(folder):
		return
	for file: String in DirAccess.get_files_at(folder):
		if not file.ends_with(EXTENSION):
			continue
		var path: String = folder.path_join(file)
		var mtime: int = FileAccess.get_modified_time(path)
		var entry: Entry = Entry.new()
		entry.path = path
		entry.name = file.trim_suffix(EXTENSION)
		entry.is_auto = is_auto
		entry.modified = mtime
		entry.game_now = _cached_game_now(path, mtime)
		out.append(entry)


func _cached_game_now(path: String, mtime: int) -> int:
	if _meta_cache.has(path) and int(_meta_cache[path][0]) == mtime:
		return int(_meta_cache[path][1])
	var state: Dictionary = SaveFile.read(path)
	var game_now: int = int(state["now"]) if state.has("now") else -1
	_meta_cache[path] = [mtime, game_now]
	return game_now


func _next_autosave_number() -> int:
	var highest: int = 0
	if DirAccess.dir_exists_absolute(autosave_dir):
		for file: String in DirAccess.get_files_at(autosave_dir):
			if file.ends_with(EXTENSION):
				var prefix: String = file.get_slice("_", 0)
				if prefix.is_valid_int():
					highest = maxi(highest, prefix.to_int())
	return highest + 1


static func _default_name(now_ms: int) -> String:
	var day: int = SimTime.day_of(now_ms)
	var minutes: int = SimTime.time_of_day(now_ms) / SimTime.MINUTE
	return "day_%d_%02d%02d" % [day, minutes / 60, minutes % 60]


## Removes characters that are invalid in Windows file names.
static func sanitize_name(raw: String) -> String:
	var out: String = raw.strip_edges()
	for i: int in INVALID_CHARS.length():
		out = out.replace(INVALID_CHARS.substr(i, 1), "_")
	return out.trim_suffix(EXTENSION)
