class_name Game
extends Node3D
## The playable game: the simulation, the airport around it, the cameras and the player's panels.
##
## Arguments after -- help tests: from=N, wind="25 kt", surface=Wet, light=Afternoon, grass=0, scale=1.25, panel=flights, weather or help.
## The start script on the laptop adds report=PATH, see SpeedLog.
## Pictures without a player: see PictureRun.

## Hour of the first day at which a new game begins: the aircraft that stayed the night leave.
const FIRST_HOUR: float = 6.0
const TYPE: String = "b738"
## Drawings of aircraft that are built while the game loads: as many as the airport had at once in the tests.
const DRAWINGS: int = 31
## Seconds of game time that may pass until the first aircraft is on its approach.
const FIRST_WAIT: int = 30
## An aircraft that is this close to the threshold, in metres, has as good as landed: the next landing is somebody else's.
const TOO_LATE: float = 300.0
## Notes on so many landings are kept.
const NOTES_KEPT: int = 30
## Where crews aim, metres past the threshold. The first spot of the runway camera is beside it.
const AIM_POINT: float = 420.0
## Eyes of the tower camera in the cab of BNA's control tower: east, height above the ground and north. Place and height come from the
## laser scan of 2022.
const TOWER: Vector3 = Vector3(265.5, 48.8, -889.7)
## Seconds the list of controls stays open after the start.
const HELP_TIME: float = 25.0
## Real-time milliseconds granted to SkipAhead per frame.
const SKIP_SLICE_MS: int = 60
## Pictures drawn behind the loading screen, because the first ones take the graphics chip longest.
const WARM_UP: int = 12
## The loudspeakers never get more than this, in dB below full scale.
const LOUDEST: float = -1.0
## How much of the wind along the aircraft a camera hears. Cameras that stand on the ground hear none.
const RIDING: Dictionary[StringName, float] = {&"chase": 0.35, &"orbit": 0.35, &"gear": 1.0}
## Milliseconds of game time after which the vehicles on the ramp hear again which ways aircraft go.
const WAYS_EVERY: float = 250.0

var sim: Sim
var flights: FlightModule
var ops: OpsModule
var stage: Stage
var clock: PlayClock
var airport: AirportView
var aircraft: FlightsView
var puffs: PuffView
var sounds: FlightSounds
var rig: CameraRig
var controls: CameraControls
var weather: WeatherPanel
var tape: FlightRecorder = FlightRecorder.new()
var replay: Replay = Replay.new(tape)
var picture_test: PictureTest
## The aircraft that the player follows, 0 for one that only stands there, or for none.
var number: int = 0
## Milliseconds that the game's own part of the last picture took the processor, without the drawing orders. For the report.
var own_work: float = 0.0

# a Callable does not keep its object alive, so the map of roofs is held here
var _roofs: RoofMap
var _options: Dictionary[String, String] = {}
var _time_bar: TimeBar
var _strip: FlightStrip
var _card: LandingCard
var _replay_bar: ReplayBar
var _list: FlightList
var _chart: GateChart
var _crews: CrewPanel
var _saves: SavePanel
var _skip_overlay: SkipOverlay
var _skip: SkipAhead = null
var _last_autosave_day: int = 0
var _flights_button: Button
var _gates_button: Button
var _crews_button: Button
var _saves_button: Button
var _weather_button: Button
var _around_button: Button
var _sound_button: Button
var _help_button: Button
## The notes on the last landings by aircraft. The flight module forgets them when an aircraft leaves the runway.
var _notes: Dictionary[int, Dictionary] = {}
## The runway that the camera at its edge stands at.
var _edge: String = ""
## True while the player waits for the next aircraft to begin its approach.
var _waits_for_landing: bool = false
var _panels: Control
var _ready_to_play: bool = false
var _spent: int = 0
var _told_ways: float = -INF


func _ready() -> void:
	var began: int = Time.get_ticks_msec()
	get_tree().auto_accept_quit = false
	for argument: String in OS.get_cmdline_user_args():
		_options[argument.get_slice("=", 0)] = argument.substr(argument.find("=") + 1)
	controls = CameraControls.new()
	add_child(controls)
	var layer: CanvasLayer = CanvasLayer.new()
	layer.layer = 2
	add_child(layer)
	var loading: LoadingScreen = LoadingScreen.new(controls.ui_scale())
	loading.theme = UiStyle.theme(controls.ui_scale())
	layer.add_child(loading)
	for _i: int in 2:
		await get_tree().process_frame
	_start_simulation()
	await _build_world(loading)
	_build_panels(layer)
	_read_choices()
	_change_weather()
	_begin()
	if not _options.has("out"):
		show_now(0.0, 0.0)
		for _i: int in WARM_UP:
			await get_tree().process_frame
	_ready_to_play = true
	loading.queue_free()
	if _options.has("out"):
		add_child(PictureRun.new(self))
		return
	_help_button.button_pressed = true
	get_tree().create_timer(HELP_TIME).timeout.connect(func() -> void: _help_button.button_pressed = false)
	var guard: SpeedGuard = SpeedGuard.new(rig, airport)
	add_child(guard)
	if _options.has("report"):
		var report: SpeedLog = SpeedLog.new(_options["report"], self, (Time.get_ticks_msec() - began) / 1000.0)
		add_child(report)
		guard.changed.connect(report.note_picture)
		picture_test.switched.connect(report.note_test)


func _process(delta: float) -> void:
	if not _ready_to_play:
		return
	if _skip != null:
		_skip.work(SKIP_SLICE_MS)
		_skip_overlay.set_progress(_skip.share())
		if _skip.is_over():
			_finish_skip()
		return
	var began: int = Time.get_ticks_usec()
	if replay.active:
		show_now(0.0 if _replay_bar.held() else replay.advance(delta), delta)
	else:
		show_now(clock.advance(delta), delta)
		_check_autosave()
	_spent = Time.get_ticks_usec() - began


## The last thing before a picture is drawn, when the camera has its place.
func _follow_camera() -> void:
	var began: int = Time.get_ticks_usec()
	aircraft.look_from(rig.position, rig.fov)
	airport.follow(rig, seconds_on_screen())
	own_work = (_spent + Time.get_ticks_usec() - began) / 1000.0


## Draws the present moment. `passed` is the game time since the last picture, `delta` the real time.
func show_now(passed: float, delta: float) -> void:
	var moment: float = replay.moment if replay.active else clock.moment()
	var after: Snapshot = replay.after() if replay.active else clock.after
	var everybody: Array[AircraftState] = stage.everybody(replay.before() if replay.active else clock.before, after, moment)
	aircraft.show_all(everybody, passed)
	var works: Dictionary[String, GateWork] = stage.works(after, moment)
	airport.show_work(works, seconds_on_screen())
	aircraft.show_work(works, seconds_on_screen())
	if not replay.active and absf(moment - _told_ways) > WAYS_EVERY:
		_told_ways = moment
		airport.let_pass(stage.ways(after))
	_keep_following()
	if replay.active:
		_replay_bar.show_moment()
	else:
		_time_bar.show_clock(clock.paused, clock.speed, moment)
	puffs.show_time(moment, _flight(clock.after).weather)
	var speed: float = replay.speed if replay.active else float(clock.speed)
	sounds.play_moment(tape, everybody, moment, passed, speed, rig.position, RIDING.get(rig.view, 0.0))
	sounds.ring(airport.ringing(), passed, speed)
	_show_panels(after, works, moment, delta)


func _show_panels(after: Snapshot, works: Dictionary[String, GateWork], moment: float, delta: float) -> void:
	var picture: OpsPicture = after.parts[&"ops"] as OpsPicture
	var visit: Visit = picture.find(number)
	var state: AircraftState = aircraft.state_of(number)
	_notes.merge(_flight(after).landings, true)
	if _notes.size() > NOTES_KEPT:
		_notes.erase(_notes.keys()[0])
	_card.visible = visit != null and _notes.has(number) and visit.phase in [Visit.Phase.ROLLOUT, Visit.Phase.TAXI_IN]
	if _card.visible:
		_card.show_notes(_notes[number])
	if visit == null or state == null:
		_strip.show_scenery(_waits_for_landing, aircraft.gate_of(controls.followed()))
	else:
		var wheels: float = state.height - flights.ground.height_at(state.east, state.north) - flights.types[state.type_id].leg_hang(false)
		_strip.show_flight(visit, state, wheels, _to_go(state), moment, delta)
		_stand_at_edge(state.runway)
	if _list.visible:
		_list.show_flights(picture.visits, aircraft.state_of, _to_go, number, moment, delta)
	if _chart.visible:
		_chart.show_gates(picture.visits, works, moment, sim.now, delta, func(num: int) -> bool: return aircraft.view_of(num) != null)
	if _crews.visible:
		_crews.show_crews(delta)
	weather.show_runways(picture.ends)
	_around_button.disabled = replay.active or state == null or state.phase not in ["approach", "flare"]


## Metres from an aircraft to the threshold of its runway, less than 0 beyond it.
func _to_go(state: AircraftState) -> float:
	return -flights.runways[state.runway].along(state.east, state.north) if flights.runways.has(state.runway) else 0.0


## Puts the people beside the runway that an aircraft uses.
func _stand_at_edge(end: String) -> void:
	if end == _edge or not flights.runways.has(end):
		return
	_edge = end
	var runway: RunwayFrame = flights.runways[end]
	rig.set_touchdown(_on_ground(runway.east_at(AIM_POINT, 0.0), runway.north_at(AIM_POINT, 0.0)), runway.heading, runway.length - AIM_POINT)


## Whether everything is loaded and the player can begin.
func is_ready_to_play() -> bool:
	return _ready_to_play


## The game time on screen. The clock and the tape count milliseconds, everything that drives or walks counts seconds.
func seconds_on_screen() -> float:
	return (replay.moment if replay.active else clock.moment()) / SimTime.SECOND


## Follows an aircraft with the camera.
func follow(wanted: int) -> void:
	if _skip != null:
		return
	if aircraft.view_of(wanted) != null:
		controls.select(aircraft.view_of(wanted))


## Follows whoever lands next after the one that is followed now. If nobody is on approach, the camera waits until somebody is.
func follow_next_landing() -> void:
	if _skip != null:
		return
	stop_replay()
	var next: int = _next_to_land()
	if next != 0:
		_show_everybody()
		follow(next)
	else:
		controls.select(null)
		_waits_for_landing = true


## The aircraft on approach that lands after the followed one, the first again after the last, or 0 if there is none.
func _next_to_land() -> int:
	var coming: Array[AircraftState] = []
	for state: AircraftState in _flight(clock.after).aircraft:
		if state.phase == Pilot.PHASE_NAMES[Pilot.Phase.APPROACH] and _to_go(state) > TOO_LATE:
			coming.append(state)
	if coming.is_empty():
		return 0
	coming.sort_custom(func(one: AircraftState, other: AircraftState) -> bool: return _to_go(one) < _to_go(other))
	var numbers: Array = coming.map(func(state: AircraftState) -> int: return state.number)
	return numbers[(numbers.find(number) + 1) % numbers.size()]


## Keeps the camera at the aircraft of this number when another drawing shows it now, when it has left, or when somebody to wait for comes.
func _keep_following() -> void:
	if replay.active and number == 0:
		return
	if _waits_for_landing and not replay.active and _next_to_land() != 0:
		follow_next_landing()
	if number == 0:
		return
	var view: AircraftView = aircraft.view_of(number)
	if view != null and view != controls.followed():
		controls.select(view)
	elif view == null and not replay.active:
		follow_next_landing()


func _show_everybody() -> void:
	aircraft.show_all(stage.everybody(clock.before, clock.after, clock.moment()), 0.0)


## Lets the airport run until the first aircraft is on its approach, and follows it.
func _begin() -> void:
	var tries: int = 0
	while _flight(clock.after).aircraft.is_empty() and tries < FIRST_WAIT:
		clock.jump(1.0)
		tries += 1
	puffs.clear(clock.moment())
	_show_everybody()
	follow_next_landing()


## Makes the weather what the panel says.
func _change_weather() -> void:
	if _skip != null:
		return
	picture_test.stop()
	var refusal: String = sim.submit(FlightModule.WEATHER, weather.weather())
	assert(refusal == "", refusal)
	clock.refresh()
	_apply_weather()


func _apply_weather() -> void:
	var light: Array = weather.light()
	var now: Weather = _flight(clock.after).weather
	airport.set_wind(now.wind_from, now.wind_speed)
	airport.set_daylight(light[0] as String, light[1] as float, light[2] as float, now.surface != "dry")


func toggle_pause() -> void:
	if _skip != null:
		return
	if replay.active:
		replay.paused = not replay.paused
	else:
		clock.paused = not clock.paused


## Shows the landing of the followed aircraft again from shortly before the touchdown, or the last landing of all.
func start_replay() -> void:
	if _skip != null:
		return
	if tape.touchdown_of(number) < 0.0 and tape.last_landed() > 0:
		number = tape.last_landed()
	var touchdown: float = tape.touchdown_of(number)
	replay.start(touchdown)
	if not replay.active:
		return
	_set_live_screens_enabled(false)
	_replay_bar.begin(touchdown)
	_replay_bar.visible = true
	_time_bar.visible = false


func stop_replay() -> void:
	replay.stop()
	_set_live_screens_enabled(true)
	_replay_bar.visible = false
	_time_bar.visible = true


func _set_live_screens_enabled(enabled: bool) -> void:
	if not enabled:
		for button: Button in [_gates_button, _crews_button, _saves_button]:
			button.button_pressed = false
		_saves.release_inputs()
	_gates_button.disabled = not enabled
	_crews_button.disabled = not enabled
	_saves_button.disabled = not enabled
	_time_bar.set_skip_enabled(enabled)


func _start_skip(goal: SkipAhead.Goal) -> void:
	if _skip != null or replay.active:
		return
	_time_bar.close_skip_menu()
	for button: Button in [_flights_button, _gates_button, _crews_button, _saves_button, _weather_button, _help_button]:
		button.button_pressed = false
	_saves.release_inputs()
	_skip = SkipAhead.new(sim, ops, goal)
	# nobody sees the world behind the bar, and drawing it would take longer than the skipping
	get_viewport().disable_3d = true
	_skip_overlay.begin(goal)


func _finish_skip() -> void:
	var goal: SkipAhead.Goal = _skip.goal
	var found: bool = _skip.found
	_skip = null
	get_viewport().disable_3d = false
	_skip_overlay.visible = false
	_restart_view()
	_check_autosave()
	if goal == SkipAhead.Goal.PROBLEM:
		_gates_button.button_pressed = true
		if not found:
			_chart.show_notice("No problems this season")
		elif not ops.problems.is_empty():
			_chart.focus_problem(ops.problems[-1])
			follow(int(ops.problems[-1]["number"]))


func _on_game_loaded() -> void:
	_saves_button.button_pressed = false
	_saves.release_inputs()
	_restart_view()
	weather.show_weather(_flight(clock.after).weather)
	_apply_weather()
	_sync_autosave_day()


func _check_autosave() -> void:
	var day: int = SimTime.day_of(sim.now)
	var time_of_day: int = SimTime.time_of_day(sim.now)
	if day > _last_autosave_day and time_of_day >= SavePanel.AUTOSAVE_HOUR * SimTime.HOUR:
		_last_autosave_day = day
		_saves.write_autosave()


func _sync_autosave_day() -> void:
	var day: int = SimTime.day_of(sim.now)
	var time_of_day: int = SimTime.time_of_day(sim.now)
	_last_autosave_day = day if time_of_day >= SavePanel.AUTOSAVE_HOUR * SimTime.HOUR else day - 1


## Resets every view/cache that remembers the old moment after skipping time or loading a save.
func _restart_view() -> void:
	clock.restart()
	tape.clear()
	stop_replay()
	stage.clear()
	puffs.clear(clock.moment())
	if clock.ticked.is_connected(sounds.record):
		clock.ticked.disconnect(sounds.record)
	sounds.queue_free()
	sounds = FlightSounds.new()
	add_child(sounds)
	clock.ticked.connect(sounds.record)
	_notes.clear()
	_waits_for_landing = false
	_told_ways = -INF
	_edge = ""
	airport.begin_again()
	controls.select(null)
	number = 0
	_chart.look_again()
	_crews.look_again()
	_list.look_again()
	_show_everybody()
	follow_next_landing()
	show_now(0.0, 0.0)


func _unhandled_key_input(event: InputEvent) -> void:
	var key: InputEventKey = event as InputEventKey
	if not _ready_to_play or _skip != null or not key.pressed or key.echo:
		return
	match key.keycode:
		KEY_SPACE:
			toggle_pause()
		KEY_N:
			follow_next_landing()
		KEY_L:
			_flights_button.button_pressed = not _flights_button.button_pressed
		KEY_G:
			if not _gates_button.disabled:
				_gates_button.button_pressed = not _gates_button.button_pressed
		KEY_F11:
			var full: bool = get_window().mode == Window.MODE_FULLSCREEN
			get_window().mode = Window.MODE_MAXIMIZED if full else Window.MODE_FULLSCREEN
		KEY_H:
			_help_button.button_pressed = not _help_button.button_pressed
		KEY_M:
			_sound_button.button_pressed = not _sound_button.button_pressed
		KEY_T:
			picture_test.next()
		KEY_R:
			if replay.active:
				stop_replay()
			else:
				start_replay()
		_:
			return
	get_viewport().set_input_as_handled()


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST:
		# Godot 4.8 hangs for ever if it quits while shaders still compile in the background, so the program is ended from outside.
		get_window().hide()
		OS.kill(OS.get_process_id())


func _start_simulation() -> void:
	var errors: PackedStringArray = []
	sim = Sim.new(int(Time.get_unix_time_from_system()) if not _options.has("out") else 7)
	flights = FlightModule.at_airport(errors)
	sim.add_module(flights)
	ops = OpsModule.new(flights, errors)
	sim.add_module(ops)
	var pose: GroundPose = GroundPose.new(ops.net, flights.ground, flights.types)
	stage = Stage.new(pose, Turnaround.new(pose, errors))
	sim.run_until(int(FIRST_HOUR * SimTime.HOUR))
	sim.start()
	ops.warm_up()
	_sync_autosave_day()
	clock = PlayClock.new(sim)
	clock.ticked.connect(tape.add)
	for error: String in errors:
		push_error(error)


func _build_world(loading: LoadingScreen) -> void:
	airport = AirportView.new(flights.ground.height_at)
	add_child(airport)
	airport.progressed.connect(loading.show_progress)
	await airport.build(_options.get("grass", "1") == "1")
	RenderingServer.frame_pre_draw.connect(_follow_camera)
	aircraft = FlightsView.new(flights.ground.height_at)
	add_child(aircraft)
	aircraft.prepare(TYPE, DRAWINGS)
	aircraft.park()
	puffs = PuffView.new(flights.types, flights.ground.height_at)
	add_child(puffs)
	clock.ticked.connect(puffs.record)
	sounds = FlightSounds.new()
	add_child(sounds)
	clock.ticked.connect(sounds.record)
	var limiter: AudioEffectHardLimiter = AudioEffectHardLimiter.new()
	limiter.ceiling_db = LOUDEST
	AudioServer.add_bus_effect(0, limiter)
	_roofs = RoofMap.new()
	rig = CameraRig.new(flights.ground.height_at, _roofs.height_at, _roofs.screen_at)
	rig.others = aircraft.nodes
	rig.near = 1.0
	add_child(rig)
	rig.current = true
	rig.set_tower(_on_ground(TOWER.x, TOWER.z) + Vector3.UP * TOWER.y)
	# the controls move the camera after the aircraft have moved
	move_child(controls, -1)
	controls.take_over(rig, aircraft.nodes, flights.types[TYPE].length, not _options.has("out"))
	controls.selected.connect(_note_choice)


func _note_choice(node: Node3D) -> void:
	number = aircraft.number_of(node) if node != null else 0
	_waits_for_landing = false
	if _strip != null:
		_strip.start_over()
		_list.look_again()


func _build_panels(layer: CanvasLayer) -> void:
	var k: float = controls.ui_scale()
	_panels = Control.new()
	_panels.name = "Panels"
	_panels.set_anchors_preset(Control.PRESET_FULL_RECT)
	_panels.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panels.theme = UiStyle.theme(k)
	layer.add_child(_panels)
	layer.move_child(_panels, 0)
	var left: VBoxContainer = VBoxContainer.new()
	left.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panels.add_child(left)
	left.set_anchors_and_offsets_preset(Control.PRESET_TOP_LEFT, Control.PRESET_MODE_MINSIZE, roundi(UiStyle.EDGE * k))
	var tops: PanelContainer = PanelContainer.new()
	tops.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	left.add_child(tops)
	var row: HBoxContainer = HBoxContainer.new()
	tops.add_child(row)
	_flights_button = UiStyle.button("Flights", k, true)
	row.add_child(_flights_button)
	_gates_button = UiStyle.button("Gates", k, true)
	row.add_child(_gates_button)
	_crews_button = UiStyle.button("Crews", k, true)
	row.add_child(_crews_button)
	_saves_button = UiStyle.button("Saves", k, true)
	row.add_child(_saves_button)
	_weather_button = UiStyle.button("Weather", k, true)
	row.add_child(_weather_button)
	_around_button = UiStyle.button("Go around", k)
	_around_button.pressed.connect(func() -> void:
		if _skip == null:
			sim.submit(FlightModule.GO_AROUND, {"number": number}))
	row.add_child(_around_button)
	_sound_button = UiStyle.button("Sound", k, true)
	_sound_button.button_pressed = true
	_sound_button.toggled.connect(func(on: bool) -> void: AudioServer.set_bus_mute(0, not on))
	row.add_child(_sound_button)
	_help_button = UiStyle.button("Controls", k, true)
	row.add_child(_help_button)
	var help: ControlsHelp = ControlsHelp.new(k)
	help.visible = false
	help.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	left.add_child(help)
	_help_button.toggled.connect(func(on: bool) -> void: help.visible = on)
	_list = FlightList.new(k, ops.airlines)
	_list.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_list.visible = false
	_list.chosen.connect(follow)
	left.add_child(_list)
	_flights_button.toggled.connect(func(on: bool) -> void: _list.visible = on; _list.look_again())
	_chart = GateChart.new(k, ops)
	_chart.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_chart.visible = false
	_chart.chosen.connect(follow)
	left.add_child(_chart)
	_gates_button.toggled.connect(func(on: bool) -> void:
		_chart.visible = on
		_chart.show_notice("")
		_chart.look_again())
	_crews = CrewPanel.new(k, sim, ops)
	_crews.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_crews.visible = false
	_crews.changed.connect(func() -> void: clock.refresh(); _chart.look_again())
	left.add_child(_crews)
	_crews_button.toggled.connect(func(on: bool) -> void: _crews.visible = on; _crews.look_again())
	_saves = SavePanel.new(k, sim)
	_saves.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	_saves.visible = false
	_saves.loaded.connect(_on_game_loaded)
	left.add_child(_saves)
	_saves_button.toggled.connect(func(on: bool) -> void:
		_saves.visible = on
		if on:
			_saves.refresh()
		else:
			_saves.release_inputs())
	weather = WeatherPanel.new(k)
	weather.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	weather.visible = false
	weather.changed.connect(_change_weather)
	left.add_child(weather)
	_weather_button.toggled.connect(func(on: bool) -> void: weather.visible = on)
	# all open below the buttons, so only one at a time
	var one_of: ButtonGroup = ButtonGroup.new()
	one_of.allow_unpress = true
	for button: Button in [_flights_button, _gates_button, _crews_button, _saves_button, _weather_button, _help_button]:
		button.button_group = one_of
	_time_bar = TimeBar.new(k)
	_panels.add_child(_time_bar)
	_time_bar.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, roundi(UiStyle.EDGE * k))
	_time_bar.pause_asked.connect(toggle_pause)
	_time_bar.speed_asked.connect(func(speed: int) -> void:
		if _skip == null:
			clock.speed = speed
			clock.paused = false)
	_time_bar.next_asked.connect(follow_next_landing)
	_time_bar.skip_asked.connect(_start_skip)
	_strip = FlightStrip.new(k)
	_panels.add_child(_strip)
	_card = LandingCard.new(k)
	_card.visible = false
	_card.replay_asked.connect(start_replay)
	_panels.add_child(_card)
	_replay_bar = ReplayBar.new(replay, k)
	_replay_bar.visible = false
	_replay_bar.live_asked.connect(stop_replay)
	_panels.add_child(_replay_bar)
	picture_test = PictureTest.new(rig, k)
	_panels.add_child(picture_test)
	# last, so that it covers all the others
	_skip_overlay = SkipOverlay.new(k)
	_panels.add_child(_skip_overlay)
	for each: Control in [_panels, _strip, tops, _time_bar, _card, _replay_bar, picture_test]:
		each.resized.connect(_arrange.bind(tops))
	for each: Control in [_list, _chart, _crews, _saves, weather, help]:
		each.visibility_changed.connect(_arrange.bind(tops))
	_arrange(tops)


## The strip sits in the top edge between the buttons and the clock, as near to the middle as it can, or one row lower on a narrow screen.
func _arrange(tops: Control) -> void:
	var edge: float = UiStyle.EDGE * controls.ui_scale()
	var from: float = tops.size.x + 2.0 * edge
	var until: float = _panels.size.x - _time_bar.size.x - 2.0 * edge - _strip.size.x
	var middle: float = (_panels.size.x - _strip.size.x) / 2.0
	var row: float = 0.0 if from <= until else _time_bar.size.y + edge * 0.6
	_strip.position = Vector2(clampf(middle, from, until) if row == 0.0 else middle, edge + row).round()
	# in the lower row an open panel would lie under it
	var any_panel: bool = _flights_button.button_pressed or _gates_button.button_pressed \
			or _crews_button.button_pressed or _saves_button.button_pressed \
			or _weather_button.button_pressed or _help_button.button_pressed
	_strip.visible = row == 0.0 or not any_panel
	var below: float = _time_bar.size.y + edge * 1.6 + (0.0 if row == 0.0 else _strip.size.y + edge * 0.6)
	_card.position = Vector2(_panels.size.x - _card.size.x - edge, below).round()
	var bar_top: float = _panels.size.y - (CameraBar.BUTTON.y + 2.0 * CameraBar.PADDING + CameraBar.BOTTOM) * controls.ui_scale()
	# the size of a panel is not known before its first picture, what it needs is
	var sep: float = _list.get_parent().get_theme_constant("separation")
	var panel_room: float = bar_top - edge - tops.get_combined_minimum_size().y - sep - edge * 0.6
	_list.room = panel_room
	_chart.room = panel_room
	_saves.room = panel_room
	_replay_bar.position = Vector2((_panels.size.x - _replay_bar.size.x) / 2.0, bar_top - _replay_bar.size.y - edge * 0.6).round()
	picture_test.position = Vector2((_panels.size.x - picture_test.size.x) / 2.0, _replay_bar.position.y - picture_test.size.y - edge * 0.6).round()


func _read_choices() -> void:
	var rows: Dictionary[String, String] = {"from": "Wind from", "wind": "Wind", "surface": "Runway surface", "light": "Light"}
	for option: String in rows:
		if _options.has(option):
			weather.choose(rows[option], _options[option])
	var panels: Dictionary[String, Button] = {
		"flights": _flights_button, "gates": _gates_button, "crews": _crews_button, "saves": _saves_button,
		"weather": _weather_button, "help": _help_button,
	}
	for panel: String in panels:
		panels[panel].button_pressed = _options.get("panel", "") == panel


func _flight(snapshot: Snapshot) -> FlightPicture:
	return snapshot.parts[&"flight"] as FlightPicture


func _on_ground(east: float, north: float) -> Vector3:
	return Vector3(east, flights.ground.height_at(east, north), -north)
