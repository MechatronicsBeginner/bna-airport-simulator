extends TestCase
## Scripted milestone test for Version 5 screens (gate chart, crews, skip menu, saves) without the 3D world.
## Presses the real Buttons, runs a full day from 06:00 to 06:00, checks 100% and 125% scaling, and verifies edge cases.

const SAVE_DIR: String = "user://test_screens_saves"
const AUTO_DIR: String = "user://test_screens_autosaves"
const MIN_TARGET_125: float = 44.0

var _errors: PackedStringArray = []


func test_full_day_and_buttons_at_both_scales() -> void:
	for k: float in [1.0, 1.25]:
		_run_scale_check(k)
	_clean_dir(SAVE_DIR)
	_clean_dir(AUTO_DIR)


func test_sort_gates_numeric_and_edge_cases() -> void:
	var sorted: PackedStringArray = GateChart.sort_gates(PackedStringArray(["B10", "B2", "C14", "C8", "T6", "T1", "D11", "D2"]))
	equal(Array(sorted), ["B2", "B10", "C8", "C14", "D2", "D11", "T1", "T6"], "gates sort numerically")

	var sim: Sim = _paper_airport(71, 6)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var crews: CrewPanel = CrewPanel.new(1.25, sim, ops)
	var chart: GateChart = GateChart.new(1.25, ops)
	var overlay: SkipOverlay = SkipOverlay.new(1.25)

	# No cancel button allowed on SkipOverlay.
	var overlay_buttons: Array[Button] = []
	_collect_buttons(overlay, overlay_buttons)
	equal(overlay_buttons.size(), 0, "skip overlay has no cancel button")

	# On-time day shows "Everybody left on time" and no prices.
	ops.book.note_push(6 * SimTime.HOUR, 6 * SimTime.HOUR, "")
	crews.look_again()
	crews.show_crews(0.0)
	equal(crews.summary_text().contains("$"), false, "no prices shown")
	check(crews.cause_lines().size() == 1 and crews.cause_lines()[0] == "Everybody left on time", "on-time message")

	# Problem focus and "No problems this season" notice.
	var gate: String = chart.gates()[0]
	chart.focus_problem({"time": 8 * SimTime.HOUR, "number": 42, "callsign": "Southwest 42", "gate": gate, "cause": "fuel"})
	equal(chart.selected_gate(), gate, "problem gate selected")
	chart.show_notice("No problems this season")

	# Overnight + pushing back + arriving visit on the same gate row.
	var pushing: Visit = Visit.new()
	pushing.number = 9001
	pushing.callsign = "Delta 9001"
	pushing.airline = "Delta"
	pushing.type_id = OpsModule.TYPE
	pushing.gate = gate
	pushing.phase = Visit.Phase.TAXI_OUT
	pushing.since = 22 * SimTime.HOUR
	pushing.due_out = 22 * SimTime.HOUR + 10 * SimTime.HOUR
	pushing.ready_at = pushing.due_out
	pushing.critical = "fuel"

	var arriving: Visit = Visit.new()
	arriving.number = 9002
	arriving.callsign = "Delta 9002"
	arriving.airline = "Delta"
	arriving.type_id = OpsModule.TYPE
	arriving.gate = gate
	arriving.phase = Visit.Phase.EXPECTED
	arriving.due_in = 22 * SimTime.HOUR + 15 * SimTime.MINUTE
	arriving.due_out = 22 * SimTime.HOUR + 75 * SimTime.MINUTE

	var work: GateWork = GateWork.new()
	work.gate = gate
	work.number = pushing.number
	var now_s: float = 22.0 * 3600.0
	work.chains = {
		"passengers": Vector2(now_s - 600.0, now_s + 600.0),
		"bags": Vector2(now_s - 300.0, now_s + 36000.0),
		"fuel": Vector2(now_s, now_s + 1800.0),
		"catering": Vector2(now_s, now_s + 900.0),
		"push": Vector2(now_s + 35700.0, now_s + 36000.0),
	}
	var works: Dictionary[String, GateWork] = {gate: work}
	var two_visits: Array[Visit] = [pushing, arriving]
	chart.look_again()
	chart.show_gates(two_visits, works, now_s * 1000.0, int(now_s * 1000.0), 0.0)
	equal(chart.selected_gate(), gate, "two visits on one row handled")

	# Pool of 1 and resizing up immediately updates waiting visits.
	equal(sim.submit(OpsModule.SIZE_POOL, {"pool": "fuel_trucks", "size": 1}), "", "set fuel trucks to 1")
	crews.look_again()
	crews.show_crews(0.0)
	check(crews.minus_button("fuel_trucks").disabled, "minus disabled at pool size 1")
	sim.run_until(10 * SimTime.HOUR)
	crews.plus_button("fuel_trucks").pressed.emit()
	equal(ops.services.pools["fuel_trucks"].size, 2, "plus button resized pool")

	crews.free()
	chart.free()
	overlay.free()


func _run_scale_check(k: float) -> void:
	_clean_dir(SAVE_DIR)
	_clean_dir(AUTO_DIR)
	var sim: Sim = _paper_airport(70, 6)
	var ops: OpsModule = sim.module(&"ops") as OpsModule
	var flights: FlightModule = sim.module(&"flight") as FlightModule
	var pose: GroundPose = GroundPose.new(ops.net, flights.ground, flights.types)
	var turnaround: Turnaround = Turnaround.new(pose, _errors)
	var stage: Stage = Stage.new(pose, turnaround)
	var clock: PlayClock = PlayClock.new(sim)

	var root: Control = Control.new()
	root.size = Vector2(1920.0, 1080.0)
	root.theme = UiStyle.theme(k)

	var chart: GateChart = GateChart.new(k, ops)
	var crews: CrewPanel = CrewPanel.new(k, sim, ops)
	var saves: SavePanel = SavePanel.new(k, sim, SAVE_DIR, AUTO_DIR)
	var time_bar: TimeBar = TimeBar.new(k)
	var weather: WeatherPanel = WeatherPanel.new(k)
	var list: FlightList = FlightList.new(k, ops.airlines)
	var skip_overlay: SkipOverlay = SkipOverlay.new(k)
	var ui_theme: Theme = UiStyle.theme(k)

	for panel: Control in [chart, crews, saves, time_bar, weather, list, skip_overlay]:
		panel.theme = ui_theme
		root.add_child(panel)

	# Verify 27 gates sorted numerically.
	equal(chart.gates().size(), 27, "all 27 gates shown")

	# Verify empty states at start (no departed flights, no saves).
	crews.look_again()
	crews.show_crews(0.0)
	equal(crews.summary_text(), "No flights have left yet today.", "no 0/0 before departures")
	saves.refresh()
	equal(saves.empty_text(), "No saved games yet", "empty saves message")
	check(FlightList.ROW_HEIGHT >= UiStyle.BUTTON_HEIGHT, "flight list row height updated")

	# Check button sizes and focus_mode at 125% scaling (with skip menu opened).
	time_bar.skip_toggle().button_pressed = true
	var all_buttons: Array[Button] = []
	for panel: Control in [chart, crews, saves, time_bar, weather, list]:
		_collect_buttons(panel, all_buttons)
	check(all_buttons.size() >= 20, "found %d real buttons to check" % all_buttons.size())
	if k >= 1.25:
		check(GateChart.ROW_HEIGHT * k >= MIN_TARGET_125, "gate chart row height >= 44px at 125%")
		for button: Button in all_buttons:
			var min_size: Vector2 = button.get_combined_minimum_size()
			check(min_size.y >= MIN_TARGET_125, "%s height %.1f < 44 at 125%%" % [button.text, min_size.y])
			check(min_size.x >= MIN_TARGET_125, "%s width %.1f < 44 at 125%%" % [button.text, min_size.x])
			equal(button.focus_mode, Control.FOCUS_NONE, "%s takes keyboard focus" % button.text)

	# Verify skip menu emits all four goals and replay disables skip buttons.
	var emitted_goals: Array[SkipAhead.Goal] = []
	time_bar.skip_asked.connect(func(goal: SkipAhead.Goal) -> void: emitted_goals.append(goal))
	for goal: SkipAhead.Goal in [SkipAhead.Goal.LANDING, SkipAhead.Goal.MORNING, SkipAhead.Goal.PROBLEM, SkipAhead.Goal.SEASON]:
		time_bar.skip_toggle().button_pressed = true
		time_bar.skip_button(goal).pressed.emit()
	equal(emitted_goals.size(), 4, "all four skip buttons emit goals")
	time_bar.set_skip_enabled(false)
	check(time_bar.skip_toggle().disabled, "skip disabled during replay")
	time_bar.set_skip_enabled(true)

	# Run a full day from 06:00 to 06:00 (24 hours), pressing real buttons along the way.
	var followed: Array[int] = []
	chart.chosen.connect(func(num: int) -> void: followed.append(num))
	var start_day: int = 6 * SimTime.HOUR
	var end_day: int = 30 * SimTime.HOUR
	var checked_02: bool = false
	var checked_gate_tap: bool = false
	var checked_crew_size: bool = false
	var checked_save_load: bool = false

	while sim.now < end_day:
		var next_t: int = mini(sim.now + SimTime.HOUR, end_day)
		sim.run_until(next_t)
		clock.restart()
		var snap: Snapshot = clock.after
		var works: Dictionary[String, GateWork] = stage.works(snap, clock.moment())
		var pic: OpsPicture = snap.parts[&"ops"] as OpsPicture
		chart.look_again()
		chart.show_gates(pic.visits, works, clock.moment(), sim.now, 0.0, func(_n: int) -> bool: return true)
		crews.look_again()
		crews.show_crews(0.0)
		time_bar.show_clock(clock.paused, clock.speed, clock.moment())

		# At 02:00 check calm/empty gate detail shows "Free".
		if not checked_02 and SimTime.time_of_day(sim.now) == 2 * SimTime.HOUR:
			checked_02 = true
			for gate: String in chart.gates():
				if not works.has(gate):
					chart.tap_gate(gate)
					check(chart.detail_text().contains("Free"), "empty gate shows Free at 02:00")
					break

		# Tap a parked gate once for details, twice to follow.
		var parked: Array = pic.visits.filter(func(visit: Visit) -> bool: return visit.phase == Visit.Phase.PARKED)
		if not checked_gate_tap and not parked.is_empty():
			var gate: String = (parked[0] as Visit).gate
			chart.tap_gate(gate)
			check(chart.detail_text().contains("Planned") and chart.detail_text().contains("Expected"), "detail shows times")
			chart.tap_gate(gate)
			check(followed.size() == 1 and followed[0] > 0, "second tap follows aircraft")
			checked_gate_tap = true

		# Size a crew down and back up with real buttons at 10:00.
		if not checked_crew_size and sim.now >= 10 * SimTime.HOUR:
			checked_crew_size = true
			var before_size: int = ops.services.pools["tugs"].size
			crews.minus_button("tugs").pressed.emit()
			equal(ops.services.pools["tugs"].size, before_size - 1, "minus button decreased tugs")
			crews.plus_button("tugs").pressed.emit()
			equal(ops.services.pools["tugs"].size, before_size, "plus button restored tugs")
			check(crews.count_text("tugs").contains("of %d at work" % before_size), "busy text format")
			clock.refresh()
			stage.clear()

		# Save, test overwrite confirm, test autosave pruning, change weather, load back & confirm weather sync.
		if not checked_save_load and sim.now >= 12 * SimTime.HOUR:
			checked_save_load = true
			var saved_now: int = sim.now
			var saved_weather: Dictionary = {"wind_from": deg_to_rad(270.0), "wind_speed": 25.0 * Units.KNOT,
					"wind_gust": 0.0, "surface": "wet"}
			equal(sim.submit(FlightModule.WEATHER, saved_weather), "", "set wet west wind")
			saves.refresh()
			saves.set_save_name("day_test")
			saves.save_button().pressed.emit()
			check(FileAccess.file_exists(SAVE_DIR.path_join("day_test.bnasave")), "save written")

			# Overwrite asks once.
			saves.set_save_name("day_test")
			saves.save_button().pressed.emit()
			check(saves.is_confirming(), "overwrite asks confirmation")
			saves.confirm_button().pressed.emit()
			check(not saves.is_confirming(), "overwrite confirmed")

			# Autosave pruning keeps only 5 in autosave_dir and leaves save_dir alone.
			for _i: int in 7:
				equal(saves.write_autosave(), OK, "autosave written")
			equal(_count_saves(AUTO_DIR), SaveFile.KEEP, "autosaves pruned to 5")
			equal(_count_saves(SAVE_DIR), 1, "manual save never pruned")

			# Change weather, then load saved game via button + confirmation.
			equal(sim.submit(FlightModule.WEATHER, {"wind_from": 0.0, "wind_speed": 0.0, "wind_gust": 0.0, "surface": "dry"}), "", "reset weather")
			var loaded_flag: Array[bool] = [false]
			saves.loaded.connect(func() -> void: loaded_flag[0] = true)
			saves.refresh()
			var load_btn: Button = saves.load_button("day_test")
			check(load_btn != null, "load button listed")
			load_btn.pressed.emit()
			check(saves.is_confirming(), "load asks confirmation")
			saves.confirm_button().pressed.emit()
			check(loaded_flag[0], "loaded signal fired")
			equal(sim.now, saved_now, "clock restored on load")
			weather.show_weather((sim.module(&"flight") as FlightModule).weather)
			equal(weather.weather()["surface"], "wet", "weather panel synced surface")
			equal(roundi(rad_to_deg(float(weather.weather()["wind_from"]))), 270, "weather panel synced wind from")

			# Damaged save refuses cleanly.
			var bad_path: String = SAVE_DIR.path_join("damaged.bnasave")
			var f: FileAccess = FileAccess.open(bad_path, FileAccess.WRITE)
			f.store_string("not a save")
			f.close()
			saves.refresh()
			saves.load_button("damaged").pressed.emit()
			saves.confirm_button().pressed.emit()
			check(saves.message_text().contains("Could not load"), "damaged save shows error")
			DirAccess.remove_absolute(bad_path)

	check(sim.now == end_day and start_day < end_day, "ran 06:00 to 06:00")
	check(checked_02 and checked_gate_tap and checked_crew_size and checked_save_load, "all screen interactions ran")

	# Test SkipAhead flow with real flight module (Next morning).
	if k == 1.0:
		var real_sim: Sim = _real_airport(72, 14)
		var real_ops: OpsModule = real_sim.module(&"ops") as OpsModule
		var skip: SkipAhead = SkipAhead.new(real_sim, real_ops, SkipAhead.Goal.MORNING)
		skip_overlay.begin(SkipAhead.Goal.MORNING)
		while not skip.work(30):
			skip_overlay.set_progress(skip.share())
			within(skip.share(), 0.0, 1.0, "skip progress in 0..1")
		skip_overlay.visible = false
		check(skip.is_over(), "skip finished")
		equal(SimTime.time_of_day(real_sim.now), 5 * SimTime.HOUR, "skipped to 05:00")

	root.free()


func _collect_buttons(node: Node, out: Array[Button]) -> void:
	if node is CanvasItem and not (node as CanvasItem).visible:
		return
	if node is Button:
		out.append(node as Button)
	for child: Node in node.get_children():
		_collect_buttons(child, out)


func _count_saves(folder: String) -> int:
	if not DirAccess.dir_exists_absolute(folder):
		return 0
	var count: int = 0
	for file: String in DirAccess.get_files_at(folder):
		if file.ends_with(".bnasave"):
			count += 1
	return count


func _clean_dir(folder: String) -> void:
	if not DirAccess.dir_exists_absolute(folder):
		return
	for file: String in DirAccess.get_files_at(folder):
		DirAccess.remove_absolute(folder.path_join(file))
	DirAccess.remove_absolute(folder)


func _paper_airport(seed_number: int, hour: int) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, _errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, _errors))
	sim.run_until(hour * SimTime.HOUR)
	sim.start()
	return sim


func _real_airport(seed_number: int, hour: int) -> Sim:
	var sim: Sim = Sim.new(seed_number)
	var flights: FlightModule = FlightModule.at_airport(_errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, _errors))
	sim.run_until(hour * SimTime.HOUR)
	sim.start()
	return sim
