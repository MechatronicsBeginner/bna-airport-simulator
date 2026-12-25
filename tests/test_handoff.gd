extends TestCase
## Finds the damage that two AIs do to one Godot project: lost .uid files, two files with one id, halves of a merge, scenes that point nowhere.
## It runs with the quick tests, so GitHub checks it after every push, whoever pushed. See docs/handoff/README.md.

const TEXT: PackedStringArray = ["gd", "gdshader", "gdshaderinc", "tscn", "tres", "tsv", "json", "import", "uid", "godot", "cfg", "md", "py", "sh"]
const NEEDS_UID: PackedStringArray = ["gd", "gdshader", "gdshaderinc"]
## Large tables from the map tools. Reading them all would take longer than every other check here.
const LARGEST_TEXT: int = 1_000_000
const FOLDERS: PackedStringArray = ["biz", "core", "data", "docs", "flight", "ops", "tests", "tools", "ui", "view", "world", "assets"]
## Our physics are in flight/. These would bring in Godot's own, which gives other results on every computer.
const ENGINE_PHYSICS: PackedStringArray = ["RigidBody3D", "CharacterBody3D", "VehicleBody3D", "move_and_slide", "_physics_process", "PhysicsServer3D"]


func _files(folder: String) -> PackedStringArray:
	var found: PackedStringArray = []
	for file: String in DirAccess.get_files_at(folder):
		found.append(folder.path_join(file))
	for inner: String in DirAccess.get_directories_at(folder):
		if not inner.begins_with(".") and not inner in ["out", "__pycache__"]:
			found.append_array(_files(folder.path_join(inner)))
	return found


func _all() -> PackedStringArray:
	var found: PackedStringArray = []
	for folder: String in FOLDERS:
		found.append_array(_files("res://" + folder))
	return found


func test_every_script_has_its_own_id() -> void:
	var owner: Dictionary[String, String] = {}
	var files: PackedStringArray = _all()
	for path: String in files:
		if path.get_extension() in NEEDS_UID:
			check(FileAccess.file_exists(path + ".uid"), "%s has no .uid file. Run --import and commit the one that Godot makes" % path)
		elif path.get_extension() == "uid":
			check(FileAccess.file_exists(path.trim_suffix(".uid")), "%s is left over from a file that is gone" % path)
			var id: String = FileAccess.get_file_as_string(path).strip_edges()
			check(not owner.has(id), "%s and %s have the same id" % [path, owner.get(id, "")])
			owner[id] = path
	check(owner.size() >= 100, "only %d ids found" % owner.size())


## The engine reports a broken script only when something uses it, so a new one could be handed over without anybody noticing.
func test_every_script_compiles() -> void:
	for path: String in _all():
		if path.get_extension() == "gd":
			var script: GDScript = load(path)
			check(script != null and (script.can_instantiate() or script.is_abstract()), "%s does not compile" % path)


func test_nothing_is_left_from_a_merge() -> void:
	var files: PackedStringArray = _all()
	files.append_array(["res://project.godot", "res://export_presets.cfg", "res://AGENTS.md", "res://CLAUDE.md"])
	var mark: RegEx = RegEx.create_from_string("(?m)^(<{7}|>{7}|\\|{7}) ")
	for path: String in files:
		if not path.get_extension() in TEXT:
			continue
		var file: FileAccess = FileAccess.open(path, FileAccess.READ)
		if file != null and file.get_length() < LARGEST_TEXT:
			check(mark.search(file.get_as_text()) == null, "%s still has the marks of a merge conflict" % path)


func test_scenes_and_scripts_point_at_files_that_exist() -> void:
	var link: RegEx = RegEx.create_from_string("(?:load\\(|path=)\"(res://[^\"%]+\\.\\w+)\"")
	for path: String in _all():
		if not path.get_extension() in ["gd", "tscn", "tres"]:
			continue
		for hit: RegExMatch in link.search_all(FileAccess.get_file_as_string(path)):
			check(ResourceLoader.exists(hit.get_string(1)) or FileAccess.file_exists(hit.get_string(1)), "%s points at %s, which is missing" % [path, hit.get_string(1)])


func test_physics_are_our_own() -> void:
	for path: String in _all():
		if path.get_extension() != "gd" or path == "res://tests/test_handoff.gd":
			continue
		var text: String = FileAccess.get_file_as_string(path)
		for word: String in ENGINE_PHYSICS:
			check(not text.contains(word), "%s uses %s, but the physics are our own (AGENTS.md, rule 9)" % [path, word])


func test_everybody_uses_the_same_engine() -> void:
	var version: Dictionary = Engine.get_version_info()
	equal("%d.%d.%d" % [version["major"], version["minor"], version["patch"]], "4.8.0", "engine version")
	var features: PackedStringArray = ProjectSettings.get_setting("application/config/features")
	check("4.8" in features, "project.godot was saved by another engine version: %s" % ", ".join(features))
	check(not "C#" in features, "project.godot was saved by the .NET version of the engine")


func test_every_folder_has_a_zone() -> void:
	var zones: PackedStringArray = []
	for line: String in FileAccess.get_file_as_string("res://tools/handoff/zones.tsv").split("\n", false):
		if line.begins_with("#") or line.begins_with("path\t"):
			continue
		var cells: PackedStringArray = line.split("\t")
		equal(cells.size(), 4, "columns for " + cells[0])
		check(cells[1] in ["open", "careful", "claude", "made"], "%s has the unknown kind %s" % [cells[0], cells[1]])
		zones.append(cells[0])
	for folder: String in FOLDERS:
		check(folder + "/" in zones, "%s/ has no zone" % folder)
