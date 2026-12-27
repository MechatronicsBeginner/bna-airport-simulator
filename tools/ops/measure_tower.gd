extends SceneTree
## Lets the tower run ordinary days and measures how long others hold somebody up at each step, for data/ops/tower_waits.tsv. Days that are
## skipped draw from that table. Run it again after every change of the taxi network, the tower's rules or the demand.
##
##   for p in 0 1 2 3; do G --headless --path . --script res://tools/ops/measure_tower.gd -- part=$p days=3 & done; wait
##   G --headless --path . --script res://tools/ops/measure_tower.gd -- join=4

const PARTS: String = "res://build/tower_waits/"
const STEP: int = 1000
## Aircraft on the move from which on a new row begins. A row needs so many measurements, or it becomes one with the row before.
const ROWS: Array[int] = [0, 2, 4, 6, 8, 10, 12]
const ENOUGH: int = 60

var _lines: PackedStringArray = []


func _init() -> void:
	var options: Dictionary[String, String] = {"part": "0", "days": "3", "join": "0"}
	for argument: String in OS.get_cmdline_user_args():
		options[argument.get_slice("=", 0)] = argument.get_slice("=", 1)
	DirAccess.make_dir_recursive_absolute(PARTS)
	if int(options["join"]) > 0:
		_join(int(options["join"]))
	else:
		for day: int in int(options["days"]):
			_run_day(1000 + int(options["part"]) * 100 + day)
		var file: FileAccess = FileAccess.open(PARTS + options["part"] + ".tsv", FileAccess.WRITE)
		file.store_string("\n".join(_lines))
	quit()


func _run_day(seed_number: int) -> void:
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(seed_number)
	var flights: FlightModule = FlightModule.at_airport(errors)
	var ops: OpsModule = OpsModule.new(flights, errors)
	print("\n".join(errors))
	sim.add_module(flights)
	sim.add_module(ops)
	var chance: RandomNumberGenerator = sim.random.stream(&"test")
	flights.weather.change({"wind_from": chance.randf_range(0.0, TAU), "wind_speed": chance.randf_range(0.0, 9.0)})
	sim.run_until(5 * SimTime.HOUR)
	sim.start()
	sim.submit(OpsModule.PACE, {"pace": OpsModule.BY_TABLES})
	var movers: int = 0
	var looks: int = 0
	var phases: Dictionary[int, Visit.Phase] = {}
	var wanted: Dictionary[int, int] = {}
	var landed: Dictionary[int, int] = {}
	# how many were on the move when each visit's present step began
	var crowd: Dictionary[int, int] = {}
	while sim.now < 29 * SimTime.HOUR:
		sim.run_until(sim.now + STEP)
		movers += QuickTower.moving(ops)
		looks += 1
		for visit: Visit in ops.visits:
			var before: int = phases.get(visit.number, -1)
			if visit.phase == before:
				if visit.phase == Visit.Phase.PARKED and visit.ready_at <= sim.now and not crowd.has(visit.number):
					crowd[visit.number] = QuickTower.moving(ops)
				continue
			phases[visit.number] = visit.phase
			var takes: AircraftTimes = ops.times[visit.type_id]
			# whoever has just set off does not count for its own step
			var moving: int = crowd.get(visit.number, QuickTower.moving(ops) - 1)
			crowd.erase(visit.number)
			match visit.phase:
				Visit.Phase.EXPECTED, Visit.Phase.APPROACH:
					if visit.phase == Visit.Phase.EXPECTED:
						crowd[visit.number] = moving + 1
					if before < 0:
						var time: int = GroundPlan.FOREVER
						for end: String in ops.ends_in_use():
							var use: RunwayUse = ops.runways[end]
							var gap: float = ops.rules.landing_gap if use.queue.is_empty() else ops.rules.landing_gap_mixed
							time = mini(time, maxi(visit.since + ops.approach_takes(visit), ops.last_arrival(use, sim.now) + int(gap * 1000.0)))
						wanted[visit.number] = time
					if visit.phase == Visit.Phase.APPROACH and wanted.has(visit.number):
						_note(TowerWaits.APPROACH, moving, visit.since + ops.approach_takes(visit) - wanted[visit.number])
				Visit.Phase.ROLLOUT:
					landed[visit.number] = visit.since - QuickTower.FLARE
					crowd[visit.number] = moving + 1
				Visit.Phase.PARKED:
					if landed.has(visit.number):
						var base: float = takes.roll_time + ops.seconds_of(ops.ways_in(visit.runway, visit.gate)[0], visit.gate, 0)
						_note(TowerWaits.TAXI_IN, moving, visit.since - landed[visit.number] - int(base * 1000.0))
				Visit.Phase.TAXI_OUT:
					_note(TowerWaits.PUSH, moving, visit.pushed_at - maxi(visit.ready_at, 5 * SimTime.HOUR) - int(ops.rules.push_notice * 1000.0))
					var way: float = visit.pause + ops.seconds_of(ops.ways_out(visit.gate, visit.runway, visit.place)[0], visit.gate, visit.place)
					_note(TowerWaits.TAXI_OUT, moving, visit.trip.end() - visit.pushed_at - int(way * 1000.0))
				Visit.Phase.LINE_UP:
					_note("line up", moving, visit.trip.end() - visit.since)
	print("%.2f on the move on average" % (float(movers) / looks))
	print("day %d: %d in, %d out, %.0f s late" % [seed_number, ops.arrived, ops.departed, ops.book.average_delay()])


func _note(step: String, moving: int, waited: int) -> void:
	_lines.append("%s\t%d\t%.1f" % [step, moving, waited / 1000.0])


func _join(parts: int) -> void:
	var all: Dictionary[String, Array] = {}
	for part: int in parts:
		for line: String in FileAccess.get_file_as_string("%s%d.tsv" % [PARTS, part]).split("\n", false):
			all.get_or_add(line.get_slice("\t", 0), []).append(Vector2(float(line.get_slice("\t", 1)), float(line.get_slice("\t", 2))))
	var file: FileAccess = FileAccess.open(TowerWaits.FILE, FileAccess.WRITE)
	file.store_line("# How many seconds others hold somebody up, by the number of aircraft on the move. Made by tools/ops/measure_tower.gd; do not edit.")
	file.store_line("# Averages of twenty equal parts of all who were measured: w0 the luckiest, w19 the unluckiest.")
	var headers: PackedStringArray = []
	for column: Tables.Column in TowerWaits.columns():
		headers.append(column.header())
	file.store_line("\t".join(headers))
	for step: String in TowerWaits.STEPS:
		var rows: Array[Array] = []
		for index: int in ROWS.size():
			var next: int = ROWS[index + 1] if index + 1 < ROWS.size() else 1000
			var waits: Array = all[step].filter(func(one: Vector2) -> bool: return one.x >= ROWS[index] and one.x < next).map(
					func(one: Vector2) -> float: return one.y)
			if not rows.is_empty() and (waits.size() < ENOUGH or rows[-1][1].size() < ENOUGH):
				rows[-1][1].append_array(waits)
			else:
				rows.append([ROWS[index], waits])
		for row: Array in rows:
			var waits: Array = row[1]
			waits.sort()
			var cells: PackedStringArray = [step, str(row[0])]
			for share: int in TowerWaits.SHARES:
				var part: Array = waits.slice(share * waits.size() / TowerWaits.SHARES, (share + 1) * waits.size() / TowerWaits.SHARES)
				cells.append("%.1f" % (part.reduce(func(sum: float, one: float) -> float: return sum + one, 0.0) / part.size()))
			file.store_line("\t".join(cells))
	var line_up: Array = all["line up"].map(func(one: Vector2) -> float: return one.y)
	line_up.sort()
	print("lining up takes %.1f s in the middle, a tenth %.1f and less, a tenth %.1f and more" % [line_up[line_up.size() / 2],
			line_up[line_up.size() / 10], line_up[line_up.size() * 9 / 10]])
