class_name Game
extends Node3D
## The playable game: the simulation, the airport around it, the cameras and the player's panels.
##
## Arguments after -- help tests: runway=20R, wind="25 kt across", weight=Heavy, surface=Wet, light=Afternoon, grass=0, scale=1.25,
## choices=1 or help=1 to open a panel.
## The start script on the laptop adds report=PATH, see SpeedLog.
## Pictures without a player: see PictureRun.

const TYPE: String = "b738"
const TYPE_NAME: String = "737-800"
## Metres from the threshold at which a landing begins, about three nautical miles.
const START_DISTANCE: float = 5500.0
## Where crews aim, metres past the threshold. The first spot of the runway camera is beside it.
const AIM_POINT: float = 420.0
## Eyes of the tower camera in the cab of BNA's control tower: east, height above the ground and north. Place and height come from the
## laser scan of 2022.
const TOWER: Vector3 = Vector3(265.5, 48.8, -889.7)
## Seconds the list of controls stays open after the start.
const HELP_TIME: float = 25.0
## Pictures drawn behind the loading screen, because the first ones take the graphics chip longest.
const WARM_UP: int = 12
## The loudspeakers never get more than this, in dB below full scale.
const LOUDEST: float = -1.0
## How much of the wind along the aircraft a camera hears. Cameras that stand on the ground hear none.
const RIDING: Dictionary[StringName, float] = {&"chase": 0.35, &"orbit": 0.35, &"gear": 1.0}

var sim: Sim
var flights: FlightModule
var clock: PlayClock
var airport: AirportView
var aircraft: FlightsView
var puffs: PuffView
var sounds: FlightSounds
var rig: CameraRig
var controls: CameraControls
var setup: LandingSetup
var tape: FlightRecorder = FlightRecorder.new()
var replay: Replay = Replay.new(tape)
var picture_test: PictureTest
## The aircraft of the present landing.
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
var _setup_button: Button
var _around_button: Button
var _sound_button: Button
var _help_button: Button
var _panels: Control
var _ready_to_play: bool = false
var _spent: int = 0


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
	start_landing()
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
		guard.simplified.connect(report.note_simpler)
		picture_test.switched.connect(report.note_test)


func _process(delta: float) -> void:
	if not _ready_to_play:
		return
	var began: int = Time.get_ticks_usec()
	if replay.active:
		show_now(0.0 if _replay_bar.held() else replay.advance(delta), delta)
	else:
		show_now(clock.advance(delta), delta)
	_spent = Time.get_ticks_usec() - began


## The last thing before a picture is drawn, when the camera has its place.
func _follow_camera() -> void:
	var began: int = Time.get_ticks_usec()
	airport.follow(rig, seconds_on_screen())
	own_work = (_spent + Time.get_ticks_usec() - began) / 1000.0


## Draws the present moment. `passed` is the game time since the last picture, `delta` the real time.
func show_now(passed: float, delta: float) -> void:
	if replay.active:
		aircraft.show_moment(replay.before(), replay.after(), replay.share(), passed)
		_replay_bar.show_moment()
	else:
		aircraft.show_moment(_picture(clock.before), _picture(clock.after), clock.share(), passed)
		_time_bar.show_clock(clock.paused, clock.speed)
	var moment: float = replay.moment if replay.active else clock.moment()
	puffs.show_time(moment, _picture(clock.after).weather)
	sounds.play_moment(tape, moment, passed, replay.speed if replay.active else float(clock.speed), rig.position, RIDING.get(rig.view, 0.0))
	var notes: Dictionary = _picture(clock.after).landings.get(number, {})
	_card.visible = not notes.is_empty()
	if _card.visible:
		_card.show_notes(notes)
	var state: AircraftState = aircraft.state_of(aircraft.number_of(controls.followed()))
	if state == null:
		_strip.show_parked()
	else:
		var runway: RunwayFrame = flights.runways[state.runway]
		var wheels: float = state.height - flights.ground.height_at(state.east, state.north) - flights.types[state.type_id].leg_hang(false)
		_strip.show_flight(state, TYPE_NAME, wheels, -runway.along(state.east, state.north), delta)
	_around_button.disabled = replay.active or state == null or state.phase not in ["approach", "flare"]


## Whether everything is loaded and the player can begin.
func is_ready_to_play() -> bool:
	return _ready_to_play


## The game time on screen. The clock and the tape count milliseconds, everything that drives or walks counts seconds.
func seconds_on_screen() -> float:
	return (replay.moment if replay.active else clock.moment()) / SimTime.SECOND


## Clears the runway and begins an approach with the choices on the panel.
func start_landing() -> void:
	stop_replay()
	picture_test.stop()
	clock.paused = false
	tape.clear()
	for one: AircraftState in _picture(clock.after).aircraft:
		sim.submit(FlightModule.REMOVE, {"number": one.number})
	var runway: RunwayFrame = flights.runways[setup.runway()]
	sim.submit(FlightModule.WEATHER, setup.weather(runway.heading))
	var order: Dictionary = {
		"type": TYPE, "runway": runway.name, "distance": START_DISTANCE, "callsign": "Delta %d" % (1000 + sim.now / PlayClock.TICK % 1900),
	}
	var mass: float = setup.mass(flights.types[TYPE])
	if mass > 0.0:
		order["mass"] = mass
	var refusal: String = sim.submit(FlightModule.LAND, order)
	assert(refusal == "", refusal)
	clock.refresh()
	puffs.clear(clock.moment())
	sounds.clear()
	clock.jump(0.0)
	number = _picture(clock.after).aircraft[-1].number
	var light: Array = setup.light()
	var weather: Weather = _picture(clock.after).weather
	airport.set_wind(weather.wind_from, weather.wind_speed)
	airport.set_daylight(light[0] as String, light[1] as float, light[2] as float, weather.surface != "dry")
	aircraft.show_moment(_picture(clock.before), _picture(clock.after), 1.0, 0.0)
	rig.set_touchdown(_on_ground(runway.east_at(AIM_POINT, 0.0), runway.north_at(AIM_POINT, 0.0)), runway.heading, runway.length - AIM_POINT)
	controls.select(aircraft.view_of(number))
	_strip.start_over()


func toggle_pause() -> void:
	if replay.active:
		replay.paused = not replay.paused
	else:
		clock.paused = not clock.paused


## Shows the last landing again from shortly before the touchdown.
func start_replay() -> void:
	var touchdown: float = tape.touchdown_of(number)
	replay.start(touchdown)
	if not replay.active:
		return
	_replay_bar.begin(touchdown)
	_replay_bar.visible = true
	_time_bar.visible = false
	if aircraft.view_of(number) != null:
		controls.select(aircraft.view_of(number))


func stop_replay() -> void:
	replay.stop()
	_replay_bar.visible = false
	_time_bar.visible = true


func _unhandled_key_input(event: InputEvent) -> void:
	var key: InputEventKey = event as InputEventKey
	if not _ready_to_play or not key.pressed or key.echo:
		return
	match key.keycode:
		KEY_SPACE:
			toggle_pause()
		KEY_N:
			start_landing()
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
	sim.start()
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
	rig = CameraRig.new(flights.ground.height_at, _roofs.height_at)
	rig.near = 1.0
	add_child(rig)
	rig.current = true
	rig.set_tower(_on_ground(TOWER.x, TOWER.z) + Vector3.UP * TOWER.y)
	# the controls move the camera after the aircraft have moved
	move_child(controls, -1)
	controls.take_over(rig, aircraft.nodes, flights.types[TYPE].length, not _options.has("out"))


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
	_setup_button = UiStyle.button("Choose landing", k, true)
	row.add_child(_setup_button)
	_around_button = UiStyle.button("Go around", k)
	_around_button.pressed.connect(func() -> void: sim.submit(FlightModule.GO_AROUND, {"number": number}))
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
	# both open below the buttons, so only one at a time
	var one_of: ButtonGroup = ButtonGroup.new()
	one_of.allow_unpress = true
	_setup_button.button_group = one_of
	_help_button.button_group = one_of
	setup = LandingSetup.new(k)
	setup.visible = false
	left.add_child(setup)
	_setup_button.toggled.connect(func(on: bool) -> void: setup.visible = on)
	setup.start_asked.connect(func() -> void: _setup_button.button_pressed = false; start_landing())
	_time_bar = TimeBar.new(k)
	_panels.add_child(_time_bar)
	_time_bar.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT, Control.PRESET_MODE_MINSIZE, roundi(UiStyle.EDGE * k))
	_time_bar.pause_asked.connect(toggle_pause)
	_time_bar.speed_asked.connect(func(speed: int) -> void: clock.speed = speed; clock.paused = false)
	_time_bar.next_asked.connect(start_landing)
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
	for each: Control in [_panels, _strip, tops, _time_bar, _card, _replay_bar, picture_test]:
		each.resized.connect(_arrange.bind(tops))
	setup.visibility_changed.connect(_arrange.bind(tops))
	help.visibility_changed.connect(_arrange.bind(tops))
	_arrange(tops)


## The strip sits in the middle of the top edge, or one row lower on a narrow screen.
func _arrange(tops: Control) -> void:
	var edge: float = UiStyle.EDGE * controls.ui_scale()
	var room: float = _panels.size.x - 2.0 * maxf(tops.size.x, _time_bar.size.x) - 4.0 * edge
	var row: float = 0.0 if _strip.size.x < room else _time_bar.size.y + edge * 0.6
	_strip.position = Vector2((_panels.size.x - _strip.size.x) / 2.0, edge + row).round()
	# in the lower row the choices would lie under it
	_strip.visible = row == 0.0 or not (setup.visible or _help_button.button_pressed)
	var below: float = _time_bar.size.y + edge * 1.6 + (0.0 if row == 0.0 else _strip.size.y + edge * 0.6)
	_card.position = Vector2(_panels.size.x - _card.size.x - edge, below).round()
	var bar_top: float = _panels.size.y - (CameraBar.BUTTON.y + 2.0 * CameraBar.PADDING + CameraBar.BOTTOM) * controls.ui_scale()
	_replay_bar.position = Vector2((_panels.size.x - _replay_bar.size.x) / 2.0, bar_top - _replay_bar.size.y - edge * 0.6).round()
	picture_test.position = Vector2((_panels.size.x - picture_test.size.x) / 2.0, _replay_bar.position.y - picture_test.size.y - edge * 0.6).round()


func _read_choices() -> void:
	var rows: Dictionary[String, String] = {"runway": "Runway", "wind": "Wind", "weight": "Weight", "surface": "Runway surface", "light": "Light"}
	for option: String in rows:
		if _options.has(option):
			setup.choose(rows[option], _options[option])
	_setup_button.button_pressed = _options.get("choices", "0") == "1"
	_help_button.button_pressed = _options.get("help", "0") == "1"


func _picture(snapshot: Snapshot) -> FlightPicture:
	return snapshot.parts[&"flight"] as FlightPicture


func _on_ground(east: float, north: float) -> Vector3:
	return Vector3(east, flights.ground.height_at(east, north), -north)
