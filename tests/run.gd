extends SceneTree
## Runs the tests without a window.
##
##   godot --headless --path . --script res://tests/run.gd                 quick tests
##   godot --headless --path . --script res://tests/run.gd -- flight       only files whose name contains "flight"
##   godot --headless --path . --script res://tests/run.gd -- --milestone  also the long tests
##
## Quick tests live in tests/test_*.gd and must finish within 5 minutes together. Long tests live
## in tests/milestone_*.gd.


func _init() -> void:
	var filters: PackedStringArray = []
	var long_tests: bool = false
	for argument: String in OS.get_cmdline_user_args():
		if argument == "--milestone":
			long_tests = true
		else:
			filters.append(argument)
	var total: int = 0
	var failed: int = 0
	for file: String in DirAccess.get_files_at("res://tests"):
		var wanted: bool = file.begins_with("test_") or (long_tests and file.begins_with("milestone_"))
		if not wanted or not file.ends_with(".gd") or file == "test_case.gd" or not _matches(file, filters):
			continue
		var script: GDScript = load("res://tests/" + file)
		if script == null or not script.can_instantiate():
			print("FAIL  %s does not compile" % file)
			total += 1
			failed += 1
			continue
		for method: Dictionary in script.get_script_method_list():
			var name: String = method["name"]
			if not name.begins_with("test_"):
				continue
			var case: TestCase = script.new()
			var begin: int = Time.get_ticks_msec()
			case.call(name)
			total += 1
			var label: String = "%s  %s (%.1f s)" % [file.get_basename(), name.trim_prefix("test_").replace("_", " "), (Time.get_ticks_msec() - begin) / 1000.0]
			if case.failures.is_empty():
				print("ok    " + label)
			else:
				failed += 1
				print("FAIL  " + label)
				for failure: String in case.failures.slice(0, 10):
					print("        " + failure)
				if case.failures.size() > 10:
					print("        and %d more" % (case.failures.size() - 10))
	print("%d tests, %d failed" % [total, failed])
	quit(1 if failed > 0 or total == 0 else 0)


func _matches(file: String, filters: PackedStringArray) -> bool:
	if filters.is_empty():
		return true
	for filter: String in filters:
		if file.contains(filter):
			return true
	return false
