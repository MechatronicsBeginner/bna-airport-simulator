extends Node3D
## Records what the player would hear of one landing, much faster than real time and without loudspeakers.
##
## Run: tools/sound/listen.sh out.wav at=runway runway=20R from=-15 to=20
## at: runway, tower, chase or gear. from and to: seconds before and after the touchdown. surface: dry or wet. speed: 0.25 to 1.
## seed: another crew with other habits, for example one that opens up the reversers.

const APPROACH: float = 4000.0
## Milliseconds of flight to record.
const LENGTH: int = 130 * SimTime.SECOND

var _options: Dictionary[String, String] = {"at": "runway", "runway": "20R", "from": "-15", "to": "20", "surface": "dry", "speed": "1", "seed": "7"}
var _tape: FlightRecorder = FlightRecorder.new()
var _sounds: FlightSounds = FlightSounds.new()
var _camera: Camera3D = Camera3D.new()
var _runway: RunwayFrame
var _moment: float
var _touchdown: float
var _spent: int = 0


func _ready() -> void:
	for argument: String in OS.get_cmdline_user_args():
		_options[argument.get_slice("=", 0)] = argument.get_slice("=", 1)
	add_child(_camera)
	add_child(_sounds)
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(int(_options["seed"]))
	var flights: FlightModule = FlightModule.at_airport(errors)
	sim.add_module(flights)
	sim.start()
	_runway = flights.runways[_options["runway"]]
	sim.submit(FlightModule.WEATHER, {"wind_from": _runway.heading, "wind_speed": 5.0, "surface": _options["surface"]})
	sim.submit(FlightModule.LAND, {"type": "b738", "runway": _runway.name, "distance": APPROACH})
	for tick: int in LENGTH / Aircraft.TICK_MS:
		sim.run_until(tick * Aircraft.TICK_MS)
		var snapshot: Snapshot = sim.snapshot()
		_tape.add(snapshot)
		_sounds.record(snapshot)
	_touchdown = _tape.touchdown_of(1)
	var notes: Dictionary = _tape.flight(-1).landings[1]
	_moment = _touchdown + float(_options["from"]) * 1000.0
	print("touchdown %.1f s into the tape, sink %.2f m/s, %.0f m past the threshold" % [_touchdown / 1000.0, notes["sink"], notes["place"]])


func _process(delta: float) -> void:
	var speed: float = float(_options["speed"])
	_moment += delta * 1000.0 * speed
	if _moment > _touchdown + float(_options["to"]) * 1000.0:
		print("%.0f microseconds a frame" % (float(_spent) / Engine.get_process_frames()))
		get_tree().quit()
		return
	var index: int = _tape.index_at(_moment)
	var share: float = (_moment - _tape.times[index]) / Aircraft.TICK_MS
	var state: AircraftState = AircraftState.between(_tape.flight(index).aircraft[0], _tape.flight(index + 1).aircraft[0], share)
	var place: Vector3 = Vector3(state.east, state.height, -state.north)
	var ahead: Vector3 = Vector3(sin(_runway.heading), 0.0, -cos(_runway.heading))
	var side: Vector3 = Vector3(-ahead.z, 0.0, ahead.x)
	match _options["at"]:
		"runway":
			_camera.position = Vector3(_runway.east_at(420.0, 70.0), _tape.flight(-1).aircraft[0].height, -_runway.north_at(420.0, 70.0))
		"tower":
			_camera.position = Vector3(925.0, 75.0, -750.0)
		"chase":
			_camera.position = place - ahead * 62.0 + Vector3.UP * 14.0
		"gear":
			_camera.position = place - ahead * 9.0 + side * 6.0 - Vector3.UP * 1.0
	_camera.look_at(place)
	var began: int = Time.get_ticks_usec()
	_sounds.play_moment(_tape, [state], _moment, delta * speed, speed, _camera.position, 1.0 if _options["at"] == "gear" else (0.35 if _options["at"] == "chase" else 0.0))
	_spent += Time.get_ticks_usec() - began
