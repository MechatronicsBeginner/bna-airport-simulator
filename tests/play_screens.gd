extends SceneTree
## Plays the real game without a window and presses its buttons: crews, skips, a save and its way back. tests/milestone_screens.gd tries the
## panels alone, this tries what the game does around them. Saves of the player are left alone.
##
##   godot --headless --path . --script res://tests/play_screens.gd -- scale=1.25

const SAVES: String = "user://play_screens/"
const SCREEN: Vector2 = Vector2(2560.0, 1600.0)
const LONGEST: float = 120.0

var _failed: int = 0
var _game: Game


func _init() -> void:
	_play()


func _play() -> void:
	_game = (load("res://ui/main.tscn") as PackedScene).instantiate() as Game
	root.add_child(_game)
	while not _game.is_ready_to_play():
		await process_frame
	_game._saves.save_dir = SAVES + "saves"
	_game._saves.autosave_dir = SAVES + "autosaves"
	# without a window the panels have no screen to fill: this is the one of Peter's laptop
	_game._panels.set_anchors_preset(Control.PRESET_TOP_LEFT)
	_game._panels.size = SCREEN
	_game.clock.speed = 8
	await _pictures(20)
	for button: Button in [_game._flights_button, _game._gates_button, _game._crews_button, _game._saves_button, _game._weather_button]:
		button.button_pressed = true
		await _pictures(3)
		var panels: Array[Node] = _game._chart.get_parent().get_children().slice(1).filter(func(one: Control) -> bool: return one.visible)
		_check(panels.size() == 1, "%s opens one panel" % button.text)
		var frame: Rect2 = (panels[0] as Control).get_global_rect()
		_check(frame.end.y < SCREEN.y and frame.end.x < _game._time_bar.get_global_rect().position.x, "%s fits, %s" % [button.text, frame])
	print("      flight strip %s, buttons %s, time %s" % [_game._strip.get_global_rect(), _game._weather_button.get_global_rect(),
			_game._time_bar.get_global_rect()])
	_check(_game._strip.visible and _game._strip.position.y < 30.0, "the flight strip stays beside an open panel")
	_game._crews.minus_button("fuel_trucks").pressed.emit()
	_check(_game.ops.services.pools["fuel_trucks"].size == 11, "the crew panel sizes a crew")
	_game._saves_button.button_pressed = true
	_game._saves.set_save_name("early")
	_game._saves.save_button().pressed.emit()
	var saved: int = _game.sim.now
	await _skip(SkipAhead.Goal.LANDING)
	_check(_game.number != 0, "the camera follows whoever lands next")
	await _skip(SkipAhead.Goal.MORNING)
	_check(SimTime.time_of_day(_game.sim.now) / SimTime.HOUR == 5, "it is five in the morning")
	_check(DirAccess.get_files_at(SAVES + "autosaves").size() == 1, "the morning is saved")
	for _i: int in 7:
		_game._crews.minus_button("fuel_trucks").pressed.emit()
	await _skip(SkipAhead.Goal.PROBLEM)
	_check(_game.number == int(_game.ops.problems[-1]["number"]), "the camera shows the flight that is late")
	await _pictures(120)
	var away: float = _game.rig.position.distance_to(_game.aircraft.view_of(_game.number).position)
	_check(away < 150.0, "the camera is %.0f m from it" % away)
	_check(_game._chart._scroll.scroll_vertical + _game._chart._scroll.size.y >= (_game._chart._selected_row + 1) * GateChart.ROW_HEIGHT * 1.25, "its row is in sight")
	_check(_game._chart.visible, "the chart is open after a problem")
	print("      %s / %s" % [_game._chart._notice.text, _game._chart.detail_text()])
	await _skip(SkipAhead.Goal.SEASON)
	_check(_game.clock.after.time == _game.sim.now, "the clock is where the game is")
	_game._crews_button.button_pressed = true
	await _pictures(3)
	print("      %s" % _game._crews.summary_text())
	_game._saves_button.button_pressed = true
	_game._saves.load_button("early").pressed.emit()
	_game._saves.confirm_button().pressed.emit()
	_check(_game.sim.now == saved, "the saved moment is back")
	await _pictures(60)
	_check(_game.sim.now > saved, "the loaded game goes on")
	var drivers: GiveWay = _game.airport._ramp._drivers
	_check(absf(drivers._latest - _game.seconds_on_screen()) < 1.0, "the drivers on the ramp look again")
	_check(_game.aircraft.nodes.size() >= _game.ops.visits.size() / 2, "aircraft are drawn")
	for folder: String in ["saves", "autosaves"]:
		for file: String in DirAccess.get_files_at(SAVES + folder):
			DirAccess.remove_absolute(SAVES + folder + "/" + file)
		DirAccess.remove_absolute(SAVES + folder)
	DirAccess.remove_absolute(SAVES)
	print("screens: %d failed" % _failed)
	# Godot 4.8 can hang when it quits
	await create_timer(0.2).timeout
	OS.kill(OS.get_process_id())


func _skip(goal: SkipAhead.Goal) -> void:
	var began: int = Time.get_ticks_msec()
	_game._time_bar.skip_button(goal).pressed.emit()
	_check(_game._skip_overlay.visible, "the bar covers the world")
	while _game._skip != null and Time.get_ticks_msec() - began < LONGEST * 1000.0:
		await process_frame
	_check(_game._skip == null and not _game._skip_overlay.visible and not root.disable_3d, "%s ends" % SkipAhead.Goal.keys()[goal])
	print("      %.1f s, now %s" % [(Time.get_ticks_msec() - began) / 1000.0, SimTime.text(_game.sim.now)])
	await _pictures(5)


func _pictures(count: int) -> void:
	for _i: int in count:
		await process_frame
		# without a window nothing is drawn, so nobody else says that a picture is about to be
		RenderingServer.frame_pre_draw.emit()


func _check(good: bool, what: String) -> void:
	print("%s  %s" % ["ok  " if good else "FAIL", what])
	_failed += int(not good)
