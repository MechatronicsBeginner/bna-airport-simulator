class_name FlightSounds
extends Node3D
## What a microphone at the camera hears: engines, air, tyres and wind, and the bells of jet bridges that drive.
##
## Sound needs time to arrive. So the aircraft is not heard as it is now, but as it was when the sound left it: from
## the place it had then and with the engines it had then. Pitch rises and falls with the speed towards the microphone.
## Everything follows from the recorded flight, so a replay sounds like the landing did.

const SPEED_OF_SOUND: float = 340.0
const TABLE: String = "res://data/sounds.tsv"
const FOLDER: String = "res://assets/sound/"
const LOOPS: Array[String] = ["whine", "buzz", "fan_air", "jet", "airframe", "reverse", "rolling", "skid"]
## The files are this loud.
const FILE_LEVEL: float = -20.0
## Metres for which the table gives the levels.
const NEAR: float = 100.0
## Sound gets 6 dB quieter with each doubling of the distance. Loudspeakers cannot be as loud as an airport, so
## differences are made smaller by this share.
const SPREADING: float = 0.6
## Above this level a sound grows only by the share, so that the microphone at the landing gear is not deafened.
const LOUD: float = -22.0
const LOUD_SHARE: float = 0.25
const SILENT: float = -62.0
## Working points: the fan speeds, air speed, rolling speed and skidding power for which the table gives the levels.
const APPROACH_FAN: float = 0.55
const BUZZ_FAN: float = 0.9
const FULL_FAN: float = 0.95
const REVERSE_FAN: float = 0.75
const APPROACH_SPEED: float = 75.0
const ROLLING_SPEED: float = 50.0
const SKID_POWER: float = 2.0e6
## Two of the three legs rolling, the wing carrying nothing.
const PARKED_LOAD: float = 600000.0
## A touchdown at this sink rate is as loud as the table says, m/s.
const FIRM: float = 1.5
## Seconds a wheel must be off the ground before it counts as touching down again.
const AIRBORNE: float = 0.4
## The wind at the microphone, for 5 m/s outdoors and for 75 m/s on the aircraft.
const BREEZE_LEVEL: float = -45.0
const SLIPSTREAM_LEVEL: float = -26.0
## Seconds in which pitch and the speed of the microphone follow. Hides the jump when the player changes cameras.
const PITCH_LAG: float = 0.06
const SPEED_LAG: float = 0.15
## A camera that moves faster than this has been put somewhere else, m/s.
const CUT: float = 400.0
## So many aircraft at most are heard at once, the nearest ones, and those on the ground only up to this far, in metres.
const MOST_VOICES: int = 7
const GROUND_REACH: float = 2500.0
## So many bells at most, the nearest ones. They start at different places of their loop, seconds, so that two never beat as one.
const MOST_BELLS: int = 3
const BELL: String = "bell"
const BELL_APART: float = 0.77
## Fan speed below which an engine does not run.
const RUNNING: float = 0.05


class Voice:
	extends RefCounted
	## The loops of one aircraft.
	var players: Dictionary[String, AudioStreamPlayer3D] = {}
	var pitch: float = 1.0
	## When the sound that arrives now left the aircraft, milliseconds.
	var left_at: float = -1.0


class Touch:
	extends RefCounted
	## A wheel met the ground.
	var time: float
	var number: int
	var sink: float
	var nose: bool


var _table: Dictionary[String, Dictionary] = {}
var _voices: Dictionary[int, Voice] = {}
var _touches: Array[Touch] = []
## Time each leg was last on the ground, by aircraft number.
var _last_contact: Dictionary[int, PackedFloat64Array] = {}
var _breeze: AudioStreamPlayer = AudioStreamPlayer.new()
var _slipstream: AudioStreamPlayer = AudioStreamPlayer.new()
var _thumps: Array[AudioStreamPlayer3D] = []
var _bells: Array[AudioStreamPlayer3D] = []
var _ear: Vector3 = Vector3.INF
var _ear_speed: Vector3 = Vector3.ZERO


func _init() -> void:
	name = "Sounds"
	var columns: Array[Tables.Column] = [Tables.text("sound")]
	for column: Array in [["level", "dB"], ["lost", "dB/km"], ["ahead", "dB"], ["behind", "dB"]]:
		columns.append(Tables.number(column[0] as String, column[1] as String, -60.0, 60.0))
	var errors: PackedStringArray = []
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		_table[row["sound"]] = row
	for error: String in errors:
		push_error(error)
	for pair: Array in [[_breeze, "breeze"], [_slipstream, "slipstream"]]:
		var player: AudioStreamPlayer = pair[0]
		player.stream = load(FOLDER + str(pair[1]) + ".wav")
		player.volume_db = -80.0
		player.autoplay = true
		add_child(player)
	for _i: int in 3:
		_thumps.append(_player("thump"))
	for _i: int in MOST_BELLS:
		_bells.append(_player(BELL))


## Notes the touchdowns of one tick of the simulation.
func record(snapshot: Snapshot) -> void:
	var picture: FlightPicture = snapshot.parts[&"flight"]
	for number: int in _last_contact.keys():
		if picture.find(number) == null:
			_last_contact.erase(number)
	if not _touches.is_empty() and snapshot.time - _touches[0].time > FlightRecorder.LONGEST:
		_touches.pop_front()
	for state: AircraftState in picture.aircraft:
		if not _last_contact.has(state.number):
			_last_contact[state.number] = PackedFloat64Array([snapshot.time, snapshot.time, snapshot.time])
		for leg: int in 3:
			if state.leg_load[leg] <= 0.0:
				continue
			if snapshot.time - _last_contact[state.number][leg] > AIRBORNE * 1000.0:
				var touch: Touch = Touch.new()
				touch.time = snapshot.time
				touch.number = state.number
				touch.sink = maxf(-state.velocity_up, 0.3)
				touch.nose = leg == 2
				_touches.append(touch)
			_last_contact[state.number][leg] = snapshot.time


## Plays what arrives at `ear` at this moment of the tape, in milliseconds. `everybody` holds all aircraft as they are on screen, `passed` is
## the game time since the last call and `speed` how fast the game runs. `riding` is 1 for a microphone fixed to an aircraft and 0 for one
## on the ground.
func play_moment(tape: FlightRecorder, everybody: Array[AircraftState], moment: float, passed: float, speed: float, ear: Vector3,
		riding: float) -> void:
	if passed <= 0.0 or tape.is_empty():
		_hush()
		return
	if _ear != Vector3.INF:
		var moved: Vector3 = (ear - _ear) / passed
		if moved.length() < CUT:
			_ear_speed = moved.lerp(_ear_speed, exp(-passed / SPEED_LAG))
	_ear = ear
	var picture: FlightPicture = tape.flight(tape.index_at(moment))
	# in slow motion everything sounds deeper, and in a hurry not higher
	var slowness: float = sqrt(minf(speed, 1.0))
	var heard: Array[AircraftState] = _heard(everybody, picture)
	_share_voices(heard)
	for state: AircraftState in heard:
		_play_aircraft(_voices[state.number], state, tape, moment, passed, slowness, speed)
	_play_wind(picture.weather, riding, slowness)


## Rings the nearest of the bells at these places. To be called right after play_moment, which knows where the ear is.
func ring(places: PackedVector3Array, passed: float, speed: float) -> void:
	var near: Array[Vector3] = Array(Array(places), TYPE_VECTOR3, &"", null)
	near.sort_custom(func(one: Vector3, other: Vector3) -> bool: return one.distance_squared_to(_ear) < other.distance_squared_to(_ear))
	for index: int in MOST_BELLS:
		var bell: AudioStreamPlayer3D = _bells[index]
		if passed <= 0.0 or index >= near.size():
			bell.volume_db = -80.0
			continue
		if not bell.playing:
			bell.play(index * BELL_APART)
		bell.position = near[index]
		bell.pitch_scale = sqrt(minf(speed, 1.0))
		_set_level(bell, _at_the_ear(BELL, maxf(near[index].distance_to(_ear), 1.0), 0.0))


## The aircraft that make noise near the ear, nearest first. Those that fly come before those on the ground.
func _heard(everybody: Array[AircraftState], picture: FlightPicture) -> Array[AircraftState]:
	var far: Dictionary[int, float] = {}
	var out: Array[AircraftState] = []
	for state: AircraftState in everybody:
		var distance: float = Vector3(state.east, state.height, -state.north).distance_to(_ear)
		if picture.find(state.number) != null:
			far[state.number] = distance - GROUND_REACH
		elif distance < GROUND_REACH and maxf(state.fan_left, state.fan_right) > RUNNING:
			far[state.number] = distance
		else:
			continue
		out.append(state)
	out.sort_custom(func(one: AircraftState, other: AircraftState) -> bool: return far[one.number] < far[other.number])
	return out.slice(0, MOST_VOICES)


## Gives everybody who is heard a voice. Those of aircraft that are not heard any more go to others.
func _share_voices(heard: Array[AircraftState]) -> void:
	var idle: Array[int] = []
	for number: int in _voices:
		if not heard.any(func(state: AircraftState) -> bool: return state.number == number):
			idle.append(number)
	for state: AircraftState in heard:
		if _voices.has(state.number):
			continue
		var voice: Voice = _new_voice() if idle.is_empty() else _voices[idle[-1]]
		if not idle.is_empty():
			_voices.erase(idle.pop_back())
			voice.left_at = -1.0
			voice.pitch = 1.0
		_voices[state.number] = voice
	for number: int in idle:
		for player: AudioStreamPlayer3D in _voices[number].players.values():
			_set_level(player, -80.0)


func _play_aircraft(voice: Voice, present: AircraftState, tape: FlightRecorder, moment: float, passed: float, slowness: float, speed: float) -> void:
	var number: int = present.number
	# When did the sound leave that arrives now? The distance depends on the answer, so try a few times.
	var left_at: float = moment
	var place: Vector3 = Vector3.ZERO
	var state: AircraftState = null
	for _i: int in 4:
		if left_at < tape.times[0]:
			break
		var index: int = tape.index_at(left_at)
		state = tape.flight(index).find(number)
		if state == null:
			break
		var since: float = (left_at - tape.times[index]) / 1000.0
		place = Vector3(state.east + state.velocity_east * since, state.height + state.velocity_up * since, -state.north - state.velocity_north * since)
		left_at = moment - place.distance_to(_ear) / SPEED_OF_SOUND * 1000.0
	if state == null or left_at < tape.times[0]:
		# whoever is or was on the ground then moves so slowly that it may be heard as it is now
		state = present
		place = Vector3(state.east, state.height, -state.north)
		left_at = moment - place.distance_to(_ear) / SPEED_OF_SOUND * 1000.0
	var distance: float = maxf(place.distance_to(_ear), 1.0)
	var towards: Vector3 = (_ear - place) / distance
	var velocity: Vector3 = Vector3(state.velocity_east, state.velocity_up, -state.velocity_north)
	var shift: float = (1.0 - clampf(_ear_speed.dot(towards) / SPEED_OF_SOUND, -0.8, 0.8)) / (1.0 - clampf(velocity.dot(towards) / SPEED_OF_SOUND, -0.8, 0.8))
	voice.pitch = lerpf(shift, voice.pitch, exp(-passed / speed / PITCH_LAG))
	var ahead: float = velocity.normalized().dot(towards)
	var levels: Dictionary[String, Vector2] = _working_levels(state)
	for sound: String in LOOPS:
		var player: AudioStreamPlayer3D = voice.players[sound]
		player.position = place
		player.pitch_scale = clampf(levels[sound].y * voice.pitch * slowness, 0.05, 4.0)
		_set_level(player, _at_the_ear(sound, distance, ahead) + levels[sound].x)
	if voice.left_at >= 0.0 and left_at > voice.left_at and left_at - voice.left_at < 1000.0:
		for touch: Touch in _touches:
			if touch.number == number and touch.time > voice.left_at and touch.time <= left_at:
				_thump(touch, place, distance, slowness)
	voice.left_at = left_at


## How much louder than in the table each sound is, in dB, and its pitch, for the way the aircraft flies or rolls.
func _working_levels(state: AircraftState) -> Dictionary[String, Vector2]:
	var fan: float = maxf((state.fan_left + state.fan_right) / 2.0, 0.05)
	var reverser: float = (state.reverser_left + state.reverser_right) / 2.0
	var ground_speed: float = Vector2(state.velocity_east, state.velocity_north).length()
	var load: float = state.leg_load[0] + state.leg_load[1] + state.leg_load[2]
	var skid: float = state.skid_power[0] + state.skid_power[1] + state.skid_power[2]
	return {
		"whine": Vector2(_power(fan / APPROACH_FAN, 4.5), fan / APPROACH_FAN),
		"buzz": Vector2(_power(smoothstep(0.78, 0.92, fan), 2.0), fan / BUZZ_FAN),
		"fan_air": Vector2(_power(fan / APPROACH_FAN, 5.0), clampf(fan / APPROACH_FAN, 0.6, 1.5)),
		# noise of a jet grows with the seventh or eighth power of its speed, which falls with the speed of the aircraft
		"jet": Vector2(_power(fan / FULL_FAN, 7.0), 0.75 + 0.25 * fan / FULL_FAN),
		"airframe": Vector2(_power(state.airspeed / APPROACH_SPEED, 5.5) - (0.0 if state.gear > 0.5 else 5.0), clampf(state.airspeed / APPROACH_SPEED, 0.5, 1.4)),
		"reverse": Vector2(_power(fan / REVERSE_FAN, 5.0) + _power(reverser, 2.0), 0.7 + 0.3 * fan / REVERSE_FAN),
		"rolling": Vector2(_power(ground_speed / ROLLING_SPEED, 3.5) + _power(load / PARKED_LOAD, 1.0), clampf(ground_speed / ROLLING_SPEED, 0.1, 2.0)),
		"skid": Vector2(_power(skid / SKID_POWER, 1.0), 0.8 + 0.3 * clampf(skid / SKID_POWER, 0.0, 1.5)),
	}


## Level at the ear for the working point of the table. `ahead` is 1 in front of the nose and -1 behind the tail.
func _at_the_ear(sound: String, distance: float, ahead: float) -> float:
	var row: Dictionary = _table[sound]
	var turned: float = lerpf(float(row["behind"]), float(row["ahead"]), smoothstep(-0.8, 0.6, ahead))
	return float(row["level"]) + turned - 20.0 * SPREADING * log(distance / NEAR) / log(10.0) - float(row["lost"]) * distance / 1000.0


func _play_wind(weather: Weather, riding: float, slowness: float) -> void:
	_breeze.volume_db = BREEZE_LEVEL - FILE_LEVEL + _power(maxf(weather.wind_speed, 1.0) / 5.0, 2.0)
	var speed: float = _ear_speed.length()
	_slipstream.volume_db = maxf(SLIPSTREAM_LEVEL - FILE_LEVEL + _power(speed / APPROACH_SPEED, 5.0) + _power(riding, 2.0), -80.0)
	_slipstream.pitch_scale = clampf(0.4 + 0.6 * speed / APPROACH_SPEED, 0.2, 1.6) * slowness


func _thump(touch: Touch, place: Vector3, distance: float, slowness: float) -> void:
	for player: AudioStreamPlayer3D in _thumps:
		if player.playing:
			continue
		player.position = place
		player.pitch_scale = (1.35 if touch.nose else 1.0) * slowness
		# the file is not a loop, its highest wave fills the scale
		_set_level(player, _at_the_ear("thump", distance, 0.0) + _power(touch.sink / FIRM, 2.0) - (8.0 if touch.nose else 0.0))
		player.play()
		return


## The game stands still.
func _hush() -> void:
	for voice: Voice in _voices.values():
		for player: AudioStreamPlayer3D in voice.players.values():
			player.volume_db = -80.0
	_slipstream.volume_db = -80.0


func _set_level(player: AudioStreamPlayer3D, level: float) -> void:
	if level > LOUD:
		level = LOUD + (level - LOUD) * LOUD_SHARE
	player.volume_db = level - FILE_LEVEL if level > SILENT else -80.0


func _new_voice() -> Voice:
	var voice: Voice = Voice.new()
	for sound: String in LOOPS:
		var player: AudioStreamPlayer3D = _player(sound)
		voice.players[sound] = player
		player.play()
	return voice


func _player(sound: String) -> AudioStreamPlayer3D:
	var player: AudioStreamPlayer3D = AudioStreamPlayer3D.new()
	player.stream = load(FOLDER + sound + ".wav")
	# level and pitch are worked out here, so Godot only has to place the sound left or right
	player.attenuation_model = AudioStreamPlayer3D.ATTENUATION_DISABLED
	player.attenuation_filter_db = 0.0
	player.max_db = 24.0
	player.volume_db = -80.0
	player.panning_strength = 0.8
	add_child(player)
	return player


## Decibels for a ratio of speeds to this power.
static func _power(ratio: float, exponent: float) -> float:
	return 10.0 * exponent * log(maxf(ratio, 1e-6)) / log(10.0)
