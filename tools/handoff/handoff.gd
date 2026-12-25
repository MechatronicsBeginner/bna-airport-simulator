extends SceneTree
## Hands work from one AI to another. The idea behind it is in docs/handoff/README.md.
##
##   G --headless --path . --script res://tools/handoff/handoff.gd -- start            who holds what, and is this copy ready to work in
##   G --headless --path . --script res://tools/handoff/handoff.gd -- take JOB AI      take a job over: own branch, name in the job file, pushed
##   G --headless --path . --script res://tools/handoff/handoff.gd -- check            everything that must hold before a handover
##   G --headless --path . --script res://tools/handoff/handoff.gd -- give             check, then give the job back
##   G --headless --path . --script res://tools/handoff/handoff.gd -- give unfinished  give it back although the check fails
##
## Written in GDScript and without our own classes, because the engine and git are the only two things that every computer here has, and
## because it must run in a fresh copy before the first import.

const ENGINE: String = "4.8-stable"
const JOBS: String = "docs/handoff/jobs/"
const ZONES: String = "res://tools/handoff/zones.tsv"
## Every AI and what its branches begin with.
const BRANCH: Dictionary[String, String] = {"claude": "job/", "gemini": "gemini/", "copilot": "copilot/"}
## Remembers for which commit this copy's cache was made. It lies in .godot, so it goes when the cache goes.
const IMPORTED: String = "res://.godot/handoff_imported"

var _root: String = ProjectSettings.globalize_path("res://")
var _problems: PackedStringArray = []


func _init() -> void:
	var words: PackedStringArray = OS.get_cmdline_user_args()
	var order: String = words[0] if words.size() > 0 else ""
	if order == "start":
		_start()
	elif order == "take" and words.size() == 3:
		_take(words[1], words[2])
	elif order == "check":
		_check()
	elif order == "give":
		_give(words.size() > 1 and words[1] == "unfinished")
	else:
		_problem("Say one of: start | take JOB gemini | check | give | give unfinished")
	for problem: String in _problems:
		print("STOP  " + problem)
	print("handoff: %d problems" % _problems.size())
	quit(0 if _problems.is_empty() else 1)


func _start() -> void:
	_check_engine()
	if not _fetch():
		return
	var dirty: String = _git(["status", "--porcelain"])
	if dirty != "":
		print("\nChanges in this copy that are not committed. If you did not make them, ask Peter before you touch them:\n" + dirty)
	var own: String = _branch()
	print("\nYou are on %s, last commit: %s" % [own, _git(["log", "-1", "--format=%h, %ar, %s"])])
	print("\nJobs that are not in main yet:")
	var jobs: Dictionary[String, PackedStringArray] = _open_jobs()
	for job: String in jobs:
		print("  " + job)
		for branch: String in jobs[job]:
			var file: String = _git(["show", "origin/%s:%s%s.md" % [branch, JOBS, job]])
			var holder: String = _field(file, "Holder") if file != "" else "no job file"
			var state: String = "holder %s" % holder if _is_newest(branch, jobs[job]) else "older, or gone separate ways"
			print("    %s: %s. Last commit %s" % [branch, state, _git(["log", "-1", "--format=%h, %ar, %s", "origin/" + branch])])
	if jobs.is_empty():
		print("  none")
	_check_others()
	_import()
	var job_file: String = JOBS + _job(own) + ".md"
	if FileAccess.file_exists("res://" + job_file):
		print("\nRead %s now, then docs/handoff/knowledge.md where the job needs it." % job_file)
	else:
		print("\nThis branch has no job file. To go on with a job above: handoff.gd -- take JOB AI. For a new one copy %sTEMPLATE.md." % JOBS)


func _take(job: String, who: String) -> void:
	if not BRANCH.has(who):
		_problem("Unknown AI \"%s\". Known: %s" % [who, ", ".join(BRANCH.keys())])
		return
	_check_engine()
	if _git(["status", "--porcelain"]) != "":
		_problem("This copy has changes that are not committed. Commit them on their own branch first, or ask Peter whose they are.")
	if not _problems.is_empty() or not _fetch():
		return
	var newest: String = _newest(job)
	if newest == "":
		return
	var own: String = BRANCH[who] + job
	# work on an old local branch that was never pushed must not vanish under the new one
	if _git(["rev-parse", "-q", "--verify", "refs/heads/" + own]) != "" and not _contains("origin/" + newest, own):
		_problem("The local branch %s has commits that are not in origin/%s. Merge or rescue them first." % [own, newest])
		return
	_git_or_stop(["checkout", "-q", "-B", own, "origin/" + newest])
	var path: String = JOBS + job + ".md"
	if _problems.is_empty() and not FileAccess.file_exists("res://" + path):
		_problem("%s has no %s. Write it from TEMPLATE.md and the last commits, then commit and push." % [newest, path])
	if _problems.is_empty() and _set_field(path, "Holder", who):
		_git_or_stop(["commit", "-q", "-m", "%s takes over %s [skip ci]" % [who.capitalize(), job], "--", path])
	if _problems.is_empty():
		_git_or_stop(["push", "-q", "-u", "origin", own])
	if _problems.is_empty():
		print("%s now holds %s on %s, starting from %s." % [who.capitalize(), job, own, newest])
		_import()
		print("Read %s now." % path)


func _check() -> void:
	_check_engine()
	if not _fetch():
		return
	_check_others()
	var own: String = _branch()
	var who: String = _who(own)
	var changed: PackedStringArray = _changed(own)
	print("%d files changed on this branch." % changed.size())
	var long_tests: PackedStringArray = []
	for file: String in changed:
		var zone: Dictionary[String, String] = _zone(file)
		if zone.is_empty():
			_problem("%s lies in no zone. Put it into a folder that zones.tsv knows." % file)
		elif who != "claude" and zone["who"] in ["claude", "made"]:
			_problem("%s is not yours to change: %s. Take the change back and write under \"Needed from others\" what you need." % [file, zone["why"]])
		elif zone["long_tests"] != "" and not zone["long_tests"] in long_tests:
			long_tests.append(zone["long_tests"])
	var job_file: String = JOBS + _job(own) + ".md"
	if not FileAccess.file_exists("res://" + job_file):
		_problem("%s is missing. The next AI would not know where to go on." % job_file)
	elif not _committed(own, _git(["log", "-1", "--format=%H", "--", job_file])).is_empty():
		_problem("%s is older than the last commit. Bring \"Right now\" and \"Next steps\" up to date." % job_file)
	_import(true)
	for line: String in _git(["status", "--porcelain"]).split("\n", false):
		_problem("Not committed: %s. The next AI would not get it." % line.strip_edges())
	_test([])
	for kind: String in long_tests:
		print("Files of the kind \"%s\" changed, so its long tests run too." % kind)
		_test(["--milestone", kind])


func _give(unfinished: bool) -> void:
	var own: String = _branch()
	_check()
	if not _problems.is_empty() and not unfinished:
		print("Not given back. Repair it, or say in the job file what is broken and use: give unfinished")
		return
	var known: PackedStringArray = _problems.duplicate()
	_problems.clear()
	if _git(["status", "--porcelain"]) != "":
		_problem("Commit your changes first. Importing may have made .uid and .import files that belong to them.")
		return
	var path: String = JOBS + _job(own) + ".md"
	if _set_field(path, "Holder", "nobody"):
		var state: String = "ready" if known.is_empty() else "unfinished"
		_git_or_stop(["commit", "-q", "-m", "%s gives back %s, %s" % [_who(own).capitalize(), _job(own), state], "--", path])
	if _problems.is_empty():
		_git_or_stop(["push", "-q", "-u", "origin", own])
	if _problems.is_empty():
		print("Given back on %s%s." % [own, "" if known.is_empty() else ", with %d known problems" % known.size()])


func _check_engine() -> void:
	var info: Dictionary = Engine.get_version_info()
	var text: String = "%d.%d%s-%s" % [info["major"], info["minor"], "" if info["patch"] == 0 else ".%d" % info["patch"], info["status"]]
	if text != ENGINE or OS.has_feature("dotnet"):
		_problem("This is Godot %s. Everybody uses %s without .NET, or shared files get rewritten." % [text, ENGINE])


## Another AI's commits on the same job that are not in this copy.
func _check_others() -> void:
	var own: String = _branch()
	var jobs: Dictionary[String, PackedStringArray] = _open_jobs()
	for branch: String in jobs.get(_job(own), PackedStringArray()):
		if not _contains("HEAD", "origin/" + branch):
			_problem("origin/%s has commits that you do not have. Do not go on before they are in: see docs/handoff/README.md." % branch)


## The branch of this job that contains all others. None when two AIs worked on it at the same time.
func _newest(job: String) -> String:
	var branches: PackedStringArray = _open_jobs().get(job, PackedStringArray())
	for branch: String in branches:
		if _is_newest(branch, branches):
			return branch
	if branches.is_empty():
		_problem("There is no open job \"%s\". See: handoff.gd -- start" % job)
	else:
		_problem("%s went separate ways. Claude has to merge them first." % " and ".join(branches))
	return ""


func _is_newest(branch: String, branches: PackedStringArray) -> bool:
	for other: String in branches:
		if not _contains("origin/" + branch, "origin/" + other):
			return false
	return true


func _open_jobs() -> Dictionary[String, PackedStringArray]:
	var jobs: Dictionary[String, PackedStringArray] = {}
	for line: String in _git(["for-each-ref", "--format=%(refname:lstrip=3)", "--no-merged=origin/main", "refs/remotes/origin"]).split("\n", false):
		for start: String in BRANCH.values():
			if line.begins_with(start):
				var branches: PackedStringArray = jobs.get(_job(line), PackedStringArray())
				branches.append(line)
				jobs[_job(line)] = branches
	return jobs


## The newest state of everybody else who has worked on this job, and of main.
func _others(own: String) -> PackedStringArray:
	var others: PackedStringArray = ["origin/main"]
	for start: String in BRANCH.values():
		var other: String = "origin/" + start + _job(own)
		if start + _job(own) != own and _git(["rev-parse", "-q", "--verify", other]) != "":
			others.append(other)
	return others


## Files in commits that only this branch has, from a commit on or from the beginning. What a merge brought in belongs to others.
func _committed(own: String, since: String = "") -> PackedStringArray:
	var arguments: PackedStringArray = ["-c", "core.quotepath=false", "log", "--no-merges", "--no-renames", "--name-only", "--format=", "HEAD", "--not"]
	arguments.append_array(_others(own))
	if since != "":
		arguments.append(since)
	return _git(arguments).split("\n", false)


## Files that this AI has changed and that differ from what the others have, so a change that was taken back does not count.
func _changed(own: String) -> PackedStringArray:
	var touched: PackedStringArray = _committed(own)
	touched.append_array(_git(["-c", "core.quotepath=false", "diff", "--name-only", "--no-renames", "HEAD"]).split("\n", false))
	touched.append_array(_git(["-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard"]).split("\n", false))
	var files: PackedStringArray = []
	for file: String in touched:
		var own_change: bool = not file in files
		for other: String in _others(own):
			own_change = own_change and OS.execute("git", ["-C", _root, "diff", "--quiet", other, "--", file]) != 0
		if own_change:
			files.append(file)
	return files


func _zone(file: String) -> Dictionary[String, String]:
	var best: Dictionary[String, String] = {}
	var names: PackedStringArray = []
	for line: String in FileAccess.get_file_as_string(ZONES).split("\n", false):
		if line.begins_with("#"):
			continue
		var cells: PackedStringArray = line.trim_suffix("\r").split("\t")
		if names.is_empty():
			names = cells
			continue
		var fits: bool = file == cells[0] or (cells[0].ends_with("/") and file.begins_with(cells[0]))
		if fits and (best.is_empty() or cells[0].length() > best["path"].length()):
			for i: int in names.size():
				best[names[i]] = cells[i] if i < cells.size() else ""
	return best


func _import(always: bool = false) -> void:
	var head: String = _git(["rev-parse", "HEAD"])
	if not always and FileAccess.get_file_as_string(IMPORTED) == head:
		return
	print("\nBringing the engine's cache up to date. The first time in a new copy this takes several minutes.")
	var output: Array = []
	var code: int = OS.execute(OS.get_executable_path(), ["--headless", "--path", _root, "--import"], output, true)
	var lines: String = str(output[0]) if not output.is_empty() else ""
	for line: String in lines.split("\n"):
		if line.contains("SCRIPT ERROR") or line.contains("Parse Error") or line.contains("Failed to load script"):
			_problem("Import: " + line.strip_edges())
	if code != 0:
		_problem("The import ended with code %d." % code)
		return
	var stamp: FileAccess = FileAccess.open(IMPORTED, FileAccess.WRITE)
	if stamp != null:
		stamp.store_string(head)


func _test(filters: PackedStringArray) -> void:
	print("\nTests: %s" % ("all quick ones" if filters.is_empty() else " ".join(filters)))
	var arguments: PackedStringArray = ["--headless", "--path", _root, "--script", "res://tests/run.gd", "--"]
	arguments.append_array(filters)
	var output: Array = []
	OS.execute(OS.get_executable_path(), arguments, output, true)
	var summary: String = ""
	var in_failure: bool = false
	for line: String in (str(output[0]) if not output.is_empty() else "").split("\n"):
		in_failure = line.begins_with("FAIL") or (in_failure and line.begins_with("        "))
		if in_failure:
			print(line)
		if line.contains(" tests, "):
			summary = line.strip_edges()
	print(summary)
	if not summary.ends_with(" 0 failed"):
		_problem("Tests: " + (summary if summary != "" else "they did not run to the end"))


func _set_field(path: String, field: String, value: String) -> bool:
	var text: String = FileAccess.get_file_as_string("res://" + path)
	if _field(text, field) == value:
		return false
	var line: RegEx = RegEx.create_from_string("(?m)^%s:.*$" % field)
	if line.search(text) == null:
		_problem("%s has no line \"%s:\"." % [path, field])
		return false
	var file: FileAccess = FileAccess.open("res://" + path, FileAccess.WRITE)
	file.store_string(line.sub(text, "%s: %s" % [field, value]))
	file.close()
	return true


func _field(text: String, field: String) -> String:
	var hit: RegExMatch = RegEx.create_from_string("(?m)^%s:[ \\t]*(.*?)\\s*$" % field).search(text)
	return hit.get_string(1) if hit != null else "unknown"


func _fetch() -> bool:
	return _git_or_stop(["fetch", "-q", "--prune", "origin", "+refs/heads/*:refs/remotes/origin/*"])


func _branch() -> String:
	return _git(["branch", "--show-current"])


func _job(branch: String) -> String:
	return branch.get_slice("/", branch.get_slice_count("/") - 1)


func _who(branch: String) -> String:
	for who: String in BRANCH:
		if branch.begins_with(BRANCH[who]):
			return who
	return "claude"


func _contains(newer: String, older: String) -> bool:
	return OS.execute("git", ["-C", _root, "merge-base", "--is-ancestor", older, newer]) == 0


func _git(arguments: PackedStringArray) -> String:
	var output: Array = []
	var all: PackedStringArray = ["-C", _root]
	all.append_array(arguments)
	var code: int = OS.execute("git", all, output)
	return str(output[0]).strip_edges(false, true) if code == 0 and not output.is_empty() else ""


func _git_or_stop(arguments: PackedStringArray) -> bool:
	var output: Array = []
	var all: PackedStringArray = ["-C", _root]
	all.append_array(arguments)
	if OS.execute("git", all, output, true) == 0:
		return true
	_problem("git %s: %s" % [" ".join(arguments), str(output[0]).strip_edges() if not output.is_empty() else "git is not installed"])
	return false


func _problem(text: String) -> void:
	_problems.append(text)
