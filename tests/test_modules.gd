extends TestCase
## Keeps the parts of the game apart. See section 2 of docs/blueprint.md.

const MAY_USE: Dictionary[String, Array] = {
	"core": [],
	"data": ["core"],
	"flight": ["core", "data"],
	"ops": ["core", "data", "flight"],
	"biz": ["core", "data", "ops"],
	"world": ["core", "data"],
	"view": ["core", "data", "world"],
	"ui": ["core", "data", "world", "view", "flight", "ops", "biz"],
	"tools": ["core", "data", "flight", "ops", "biz", "world", "view"],
}
## The simulation must run with no window, so it may not touch anything that draws.
const NO_GRAPHICS: PackedStringArray = ["core", "data", "flight", "ops", "biz"]
const DRAWING: PackedStringArray = ["Node3D", "Node2D", "Control", "Camera3D", "RenderingServer", "DisplayServer", "Input", "SceneTree", "Engine"]


func _scripts(folder: String) -> PackedStringArray:
	var found: PackedStringArray = []
	for file: String in DirAccess.get_files_at(folder):
		if file.ends_with(".gd"):
			found.append(folder.path_join(file))
	for inner: String in DirAccess.get_directories_at(folder):
		found.append_array(_scripts(folder.path_join(inner)))
	return found


func _code(path: String) -> String:
	var lines: PackedStringArray = []
	for line: String in FileAccess.get_file_as_string(path).split("\n"):
		lines.append(line.get_slice("#", 0))
	return "\n".join(lines)


func test_no_part_uses_what_it_may_not() -> void:
	var owner: Dictionary[String, String] = {}
	var class_line := RegEx.create_from_string("(?m)^class_name\\s+(\\w+)")
	for part: String in MAY_USE:
		for path: String in _scripts("res://" + part):
			var found: RegExMatch = class_line.search(_code(path))
			if found != null:
				owner[found.get_string(1)] = part
	check(owner.size() >= 10, "only %d named classes found" % owner.size())
	var word := RegEx.create_from_string("\\b[A-Z]\\w+\\b")
	var resource := RegEx.create_from_string("res://(\\w+)/")
	for part: String in MAY_USE:
		for path: String in _scripts("res://" + part):
			var code: String = _code(path)
			var used: Dictionary[String, String] = {}
			for hit: RegExMatch in word.search_all(code):
				var name: String = hit.get_string()
				if owner.has(name):
					used[owner[name]] = name
				if part in NO_GRAPHICS and name in DRAWING:
					check(false, "%s uses %s, but the simulation must run without graphics" % [path, name])
			for hit: RegExMatch in resource.search_all(code):
				if MAY_USE.has(hit.get_string(1)):
					used[hit.get_string(1)] = hit.get_string()
			for other: String in used:
				check(other == part or other in MAY_USE[part], "%s uses %s from %s" % [path, used[other], other])


func test_every_part_has_its_folder() -> void:
	for part: String in MAY_USE:
		check(DirAccess.dir_exists_absolute("res://" + part), "the folder %s is missing" % part)
