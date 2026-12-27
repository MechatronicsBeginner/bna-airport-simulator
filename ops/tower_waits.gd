class_name TowerWaits
extends RefCounted
## How long others held somebody up when the real tower planned the ways, measured by tools/ops/measure_tower.gd. For days that are skipped.

const FILE: String = "res://data/ops/tower_waits.tsv"
## The steps of a visit: on the way to a time on the runway, to the gate, at the gate, and to the line.
const APPROACH: String = "approach"
const TAXI_IN: String = "taxi in"
const PUSH: String = "push"
const TAXI_OUT: String = "taxi out"
const STEPS: Array[String] = [APPROACH, TAXI_IN, PUSH, TAXI_OUT]
## Each row holds the averages of so many equal parts, from those who waited least to the unluckiest. So a draw has the right average, too.
const SHARES: int = 20

## By step: how many aircraft must be on the move for a row to count, and the rows one after another.
var _from: Dictionary[String, PackedInt32Array] = {}
var _rows: Dictionary[String, PackedFloat64Array] = {}


static func columns() -> Array[Tables.Column]:
	var out: Array[Tables.Column] = [Tables.text("step"), Tables.whole("moving", "", 0, 100)]
	for share: int in SHARES:
		out.append(Tables.number("w%d" % share, "s", -300.0, 3600.0))
	return out


static func load_waits(errors: PackedStringArray) -> TowerWaits:
	var waits: TowerWaits = TowerWaits.new()
	for step: String in STEPS:
		waits._from[step] = PackedInt32Array()
		waits._rows[step] = PackedFloat64Array()
	for row: Dictionary in Tables.load_table(FILE, columns(), errors):
		var step: String = row["step"]
		if not waits._from.has(step) or (waits._from[step].is_empty() and int(row["moving"]) != 0):
			errors.append("%s: %s from %d is out of place" % [FILE, step, row["moving"]])
			continue
		waits._from[step].append(int(row["moving"]))
		for share: int in SHARES:
			waits._rows[step].append(float(row["w%d" % share]))
	for step: String in STEPS:
		if waits._from[step].is_empty():
			errors.append("%s: nothing about %s" % [FILE, step])
	return waits


## Seconds that somebody loses with so many aircraft on the move.
func draw(step: String, moving: int, chance: RandomNumberGenerator) -> float:
	var from: PackedInt32Array = _from[step]
	var row: int = from.bsearch(moving, false) - 1
	return _rows[step][row * SHARES + chance.randi_range(0, SHARES - 1)]
