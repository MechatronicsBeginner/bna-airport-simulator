extends SceneTree
## Compares days that somebody watches, with the full physics, with the same days skipped. The pass mark of the blueprint: all together agree
## within 5 percent. A watched day takes about ten minutes, so this is not part of the quick tests:
##
##   for p in 0 1 2 3; do G --headless --path . --script res://tests/skip_days.gd -- part=$p of=4 days=12 & done; wait
##   G --headless --path . --script res://tests/skip_days.gd -- join=4
##
## Also: watched=tables compares with the tower and flights by tables, which takes half a minute a day. season=1 skips a whole season.

const FOLDER: String = "res://build/skip_days/"
const NAMES: PackedStringArray = ["landings", "takeoffs", "pushes", "delay seconds", "late", "movements in busy hours"]
const PASS_MARK: float = 0.05
## Every day begins at this hour and lasts until the same hour of the next one.
const FROM_HOUR: int = 6
const BUSY_FROM: int = 9
const BUSY_TO: int = 21


func _init() -> void:
	var options: Dictionary[String, String] = {"part": "0", "of": "1", "days": "12", "seed": "501", "join": "0", "watched": "physics", "season": "0"}
	for argument: String in OS.get_cmdline_user_args():
		options[argument.get_slice("=", 0)] = argument.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(FOLDER)
	if options["season"] == "1":
		_skip_season(int(options["seed"]))
		quit()
		return
	if int(options["join"]) > 0:
		quit(_join(int(options["join"])))
		return
	var lines: PackedStringArray = []
	for day: int in int(options["days"]):
		if day % int(options["of"]) != int(options["part"]):
			continue
		var seed_number: int = int(options["seed"]) + day
		for how: String in ["watched", "skipped"]:
			var pace: String = OpsModule.QUICKLY
			if how == "watched":
				pace = OpsModule.WATCHED if options["watched"] == "physics" else OpsModule.BY_TABLES
			var line: String = "%d\t%s\t%s" % [seed_number, how, "\t".join(_run_day(seed_number, pace))]
			print(line)
			lines.append(line)
	var file: FileAccess = FileAccess.open(FOLDER + options["part"] + ".tsv", FileAccess.WRITE)
	file.store_string("\n".join(lines))
	quit()


static func _airport(seed_number: int) -> Sim:
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(seed_number)
	var flights: FlightModule = FlightModule.at_airport(errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, errors))
	var chance: RandomNumberGenerator = sim.random.stream(&"test")
	flights.weather.change({"wind_from": chance.randf_range(0.0, TAU), "wind_speed": chance.randf_range(0.0, 9.0)})
	assert(errors.is_empty(), "\n".join(errors))
	sim.run_until(FROM_HOUR * SimTime.HOUR)
	sim.start()
	return sim


func _run_day(seed_number: int, pace: String) -> PackedStringArray:
	var sim: Sim = _airport(seed_number)
	sim.submit(OpsModule.PACE, {"pace": pace})
	sim.run_until((FROM_HOUR + 24) * SimTime.HOUR)
	var book: LogBook = (sim.module(&"ops") as OpsModule).book
	var busy: int = LogBook.total(book.landings, BUSY_FROM, BUSY_TO) + LogBook.total(book.takeoffs, BUSY_FROM, BUSY_TO)
	return PackedStringArray([str(LogBook.total(book.landings)), str(LogBook.total(book.takeoffs)), str(LogBook.total(book.pushes)),
		str(LogBook.total(book.waited)), str(LogBook.total(book.late)), str(busy)])


func _join(parts: int) -> int:
	var sums: Dictionary[String, PackedFloat64Array] = {"watched": [], "skipped": []}
	var days: int = 0
	for part: int in parts:
		for line: String in FileAccess.get_file_as_string("%s%d.tsv" % [FOLDER, part]).split("\n", false):
			var cells: PackedStringArray = line.split("\t")
			var sum: PackedFloat64Array = sums[cells[1]]
			sum.resize(NAMES.size())
			for index: int in NAMES.size():
				sum[index] += float(cells[index + 2])
			sums[cells[1]] = sum
			days += 1
	var bad: int = 0
	var watched: PackedFloat64Array = sums["watched"]
	var skipped: PackedFloat64Array = sums["skipped"]
	var rows: Array[Array] = []
	for index: int in [0, 1, 2]:
		rows.append([NAMES[index] + " a day", watched[index] * 2.0 / days, skipped[index] * 2.0 / days])
	rows.append(["average delay in seconds", watched[3] / watched[2], skipped[3] / skipped[2]])
	rows.append(["movements an hour from %d to %d" % [BUSY_FROM, BUSY_TO], watched[5] * 2.0 / days / (BUSY_TO - BUSY_FROM),
			skipped[5] * 2.0 / days / (BUSY_TO - BUSY_FROM)])
	for row: Array in rows:
		var off: float = float(row[2]) / float(row[1]) - 1.0
		bad += 1 if absf(off) > PASS_MARK else 0
		print("%-40s watched %7.1f   skipped %7.1f   %+.1f %%%s" % [row[0], row[1], row[2], off * 100.0, "   TOO FAR" if absf(off) > PASS_MARK else ""])
	print("%d days, %d numbers too far apart; late flights %d watched, %d skipped" % [days / 2, bad, watched[4], skipped[4]])
	return bad


func _skip_season(seed_number: int) -> void:
	var sim: Sim = _airport(seed_number)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var before: int = Time.get_ticks_msec()
	SkipAhead.new(sim, ops, SkipAhead.Goal.SEASON).finish()
	print("a season skipped in %.1f s: %s, %d in, %d out, %.0f s late on average, %d turned away" % [(Time.get_ticks_msec() - before) / 1000.0,
			SimTime.text(sim.now), ops.arrived, ops.departed, ops.book.average_delay(), ops.turned_away])
