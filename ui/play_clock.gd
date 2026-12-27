class_name PlayClock
extends RefCounted
## Runs the simulation along with real time, and says which moment to show.
##
## The simulation is always up to one tick ahead of the picture. The picture lies between the last two
## snapshots, so motion is smooth at any frame rate.

## A new snapshot, for every tick of the game.
signal ticked(snapshot: Snapshot)

const TICK: int = Aircraft.TICK_MS
const SPEEDS: Array[int] = [1, 2, 4, 8]
## After a longer pause between two pictures, in seconds, the game goes on where it was instead of rushing to catch up.
const LONGEST_FRAME: float = 0.1

var speed: int = 1
var paused: bool = false
var before: Snapshot
var after: Snapshot

var _sim: Sim
## The moment on screen, in milliseconds of game time.
var _shown: float


func _init(sim: Sim) -> void:
	_sim = sim
	after = sim.snapshot()
	before = after
	_shown = sim.now


## Goes on by this much real time. Returns the seconds of game time that went by.
func advance(real_seconds: float) -> float:
	if paused:
		return 0.0
	var seconds: float = minf(real_seconds, LONGEST_FRAME) * speed
	jump(seconds)
	return seconds


## Goes on by this many seconds of game time at once.
func jump(seconds: float) -> void:
	_shown += seconds * 1000.0
	while after.time < _shown:
		_sim.run_until(after.time + TICK)
		before = after
		after = _sim.snapshot()
		ticked.emit(after)


## Call this after a command, so that its effect shows even while the game is paused.
func refresh() -> void:
	after = _sim.snapshot()


## Resets the clock to the simulation's current moment after skipping time or loading a save.
func restart() -> void:
	after = _sim.snapshot()
	before = after
	_shown = _sim.now


## The moment on screen, milliseconds of game time.
func moment() -> float:
	return clampf(_shown, before.time, after.time)


## Where the moment on screen lies between the two snapshots, 0 to 1.
func share() -> float:
	if after.time <= before.time:
		return 1.0
	return clampf((_shown - before.time) / (after.time - before.time), 0.0, 1.0)
