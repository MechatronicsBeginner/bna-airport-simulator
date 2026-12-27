extends SceneTree
## Runs tests/ops_days.gd for very many random days, several programs side by side, and adds up what they found.
##
##   G --headless --path . --script res://tools/ops/many_days.gd -- days=1000 seed=10001 side=8
##
## It may be stopped at any time. Started again with the same numbers it goes on after the last finished batch. Results lie in
## build/days, in a folder for each state of the tower's code and tables, so days from before and after a change never mix.

## Days that one program runs before its result counts. Small, so that little is lost when it is stopped.
const BATCH: int = 5
const LOOK_EVERY: int = 1000 # milliseconds
const SAY_EVERY: int = 60 # looks
## Of each kind of trouble that a day line counts, none may happen.
const TROUBLE: Array[String] = ["squeezed", "touches", "jumps"]

var _folder: String = ""
var _root: String = ProjectSettings.globalize_path("res://")


func _init() -> void:
	var options: Dictionary[String, String] = {"days": "1000", "seed": "10001", "side": "8"}
	for argument: String in OS.get_cmdline_user_args():
		options[argument.get_slice("=", 0)] = argument.get_slice("=", 1)
	_folder = "res://build/days/%s/" % _state()
	DirAccess.make_dir_recursive_absolute(_folder)
	var first: int = int(options["seed"])
	var last: int = first + int(options["days"])
	var waiting: Array[int] = []
	for seed_of_batch: int in range(first, last, BATCH):
		if not _finished(seed_of_batch):
			waiting.append(seed_of_batch)
	print("%d days, %d batches still to run, %d side by side. Results in %s" % [last - first, waiting.size(), int(options["side"]), _folder])
	var running: Array[int] = []
	var looks: int = 0
	while not waiting.is_empty() or not running.is_empty():
		while running.size() < int(options["side"]) and not waiting.is_empty():
			var batch: int = waiting.pop_front()
			running.append(_begin(batch, mini(BATCH, last - batch)))
		OS.delay_msec(LOOK_EVERY)
		running = running.filter(func(program: int) -> bool: return OS.is_process_running(program))
		looks += 1
		if looks % SAY_EVERY == 0:
			print("%d minutes: %d batches waiting, %d running" % [looks * LOOK_EVERY / 60000, waiting.size(), running.size()])
	quit(_add_up(first, last))


## Names the state of everything that decides how a day goes.
func _state() -> String:
	var name: String = ""
	for part: String in ["ops", "data", "core"]:
		var output: Array = []
		OS.execute("git", ["-C", _root, "rev-parse", "--short=7", "HEAD:" + part], output)
		name += ("-" if name != "" else "") + str(output[0]).strip_edges()
	return name


func _log(batch: int) -> String:
	return _folder + "%d.log" % batch


func _finished(batch: int) -> bool:
	return FileAccess.get_file_as_string(_log(batch)).contains(" days bad")


func _begin(batch: int, days: int) -> int:
	return OS.create_process(OS.get_executable_path(), ["--headless", "--path", _root, "--log-file", ProjectSettings.globalize_path(_log(batch)),
			"--script", "res://tests/ops_days.gd", "--", "days=%d" % days, "seed=%d" % batch])


## Prints the sum and returns how many days were bad or missing.
func _add_up(first: int, last: int) -> int:
	var good: int = 0
	var bad: PackedStringArray = []
	var landed: int = 0
	var longest_in: float = 0.0
	var longest_out: float = 0.0
	var day_line: RegEx = RegEx.create_from_string("^day (\\d+): (\\d+) in, .*longest way in (\\d+) s, out (\\d+) s")
	for batch: int in range(first, last, BATCH):
		for line: String in FileAccess.get_file_as_string(_log(batch)).split("\n"):
			var hit: RegExMatch = day_line.search(line)
			if hit == null:
				continue
			landed += int(hit.get_string(2))
			longest_in = maxf(longest_in, float(hit.get_string(3)))
			longest_out = maxf(longest_out, float(hit.get_string(4)))
			if TROUBLE.all(func(kind: String) -> bool: return line.contains(" 0 " + kind)):
				good += 1
			else:
				bad.append(line)
	var missing: int = last - first - good - bad.size()
	for line: String in bad:
		print("BAD   " + line)
	print("%d good days, %d bad, %d without a result. %d landings. Longest way in %.1f minutes, out %.1f minutes." % [good, bad.size(), missing,
			landed, longest_in / 60.0, longest_out / 60.0])
	return mini(bad.size() + missing, 100)
