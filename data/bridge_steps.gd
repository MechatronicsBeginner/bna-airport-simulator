class_name BridgeSteps
extends RefCounted
## How far a jet bridge is with each step of its work at a gate. The bridge, the aircraft's door and the bell all ask here, so that they fit together.

const TABLE: String = "res://data/bridge_steps.tsv"
const JOB: String = "bridge"
const WARNS: String = "warns"
const DRIVE: String = "drive"
const HOOD: String = "hood"
const DOOR: String = "door"

## Seconds from the first step to the last.
var takes: float = 0.0
var _steps: Dictionary[String, Vector2] = {}


func _init(errors: PackedStringArray) -> void:
	var columns: Array[Tables.Column] = [Tables.text("step"), Tables.number("begins", "s", 0.0, 600.0), Tables.number("ends", "s", 0.0, 600.0)]
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		_steps[str(row["step"])] = Vector2(float(row["begins"]), float(row["ends"]))
		takes = maxf(takes, float(row["ends"]))


## Seconds of work that are done at this moment: 0 while the bridge waits, `takes` while people walk through it.
func clock(work: GateWork, now: float) -> float:
	return work.share(JOB, now, takes) * takes if work != null else 0.0


## How far a step is at this clock, 0 to 1.
func share(step: String, at: float) -> float:
	var time: Vector2 = _steps[step]
	return clampf((at - time.x) / (time.y - time.x), 0.0, 1.0)


## Whether it is about to drive or drives, so that it warns everybody.
func warns(at: float) -> bool:
	return at > _steps[WARNS].x and at < _steps[WARNS].y
