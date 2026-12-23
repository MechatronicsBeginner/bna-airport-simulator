class_name Replay
extends RefCounted
## Shows the recorded landing again. The simulation waits meanwhile.

const SPEEDS: Array[float] = [0.25, 0.5, 1.0]
## Seconds shown before the touchdown when the player asks for it.
const LEAD: float = 6.0

var active: bool = false
var paused: bool = false
var speed: float = 1.0
## The moment on screen, milliseconds of game time.
var moment: float = 0.0

var _tape: FlightRecorder


func _init(tape: FlightRecorder) -> void:
	_tape = tape


## `touchdown` is the time to begin near, or a negative number for the beginning of the tape.
func start(touchdown: float) -> void:
	if _tape.is_empty():
		return
	active = true
	paused = false
	speed = 1.0
	seek(touchdown - LEAD * 1000.0 if touchdown >= 0.0 else first())


func stop() -> void:
	active = false


func first() -> float:
	return _tape.times[0]


func last() -> float:
	return _tape.times[-1]


func seek(time: float) -> void:
	moment = clampf(time, first(), last())


## Goes on by this much real time. Returns the seconds of game time that went by.
func advance(real_seconds: float) -> float:
	if paused:
		return 0.0
	var from: float = moment
	seek(moment + minf(real_seconds, PlayClock.LONGEST_FRAME) * 1000.0 * speed)
	return (moment - from) / 1000.0


func before() -> FlightPicture:
	return _tape.pictures[_tape.index_at(moment)]


func after() -> FlightPicture:
	return _tape.pictures[_tape.index_at(moment) + 1]


func share() -> float:
	var index: int = _tape.index_at(moment)
	return clampf((moment - _tape.times[index]) / float(_tape.times[index + 1] - _tape.times[index]), 0.0, 1.0)
