class_name Turnaround
extends RefCounted
## The timetable of the work around an aircraft at its gate. It follows from the visit alone, so nothing has to be kept or saved.

const FILE: String = "res://data/ops/gate_jobs.tsv"
const OFFERS: String = "res://data/ops/gate_offers.tsv"
## Crews are up to this share slower or faster than the table.
const VARIES: float = 0.1
## The golden section spreads flight numbers that follow each other evenly.
const SPREAD: float = 0.618034
## Seconds from the end of the push until the bar is off, and from then until nothing at the gate moves any more.
const UNHOOKS: float = 14.0
const CLEARED: float = 180.0

var _jobs: Dictionary[String, Vector2] = {}
## Which vehicle a job needs, and which of them have room at each gate.
var _needs: Dictionary[String, String] = {}
var _offers: Dictionary[String, PackedStringArray] = {}
var _pose: GroundPose


func _init(pose: GroundPose, errors: PackedStringArray) -> void:
	_pose = pose
	var columns: Array[Tables.Column] = [
		Tables.text("job"), Tables.number("begins", "s", -3600.0, 3600.0), Tables.number("ends", "s", -3600.0, 3600.0), Tables.text("needs"),
		Tables.text("what"),
	]
	for row: Dictionary in Tables.load_table(FILE, columns, errors):
		_jobs[str(row["job"])] = Vector2(float(row["begins"]), float(row["ends"]))
		_needs[str(row["job"])] = str(row["needs"])
	columns = [Tables.text("gate"), Tables.text("vehicles")]
	for row: Dictionary in Tables.load_table(OFFERS, columns, errors):
		_offers[str(row["gate"])] = str(row["vehicles"]).split(" ")


## Whether anybody works at the gate of this visit at a moment in milliseconds.
func is_on(visit: Visit, moment: float) -> bool:
	if visit.phase == Visit.Phase.PARKED:
		return true
	return visit.phase >= Visit.Phase.TAXI_OUT and visit.trip.path.from_stand != "" and moment < _let_go(visit) + CLEARED * SimTime.SECOND


func work_for(visit: Visit) -> GateWork:
	var work: GateWork = GateWork.new()
	work.gate = visit.gate
	work.number = visit.number
	work.ground = _pose.ground
	var pace: float = 1.0 + VARIES * (2.0 * fposmod(visit.number * SPREAD, 1.0) - 1.0)
	var is_parked: bool = visit.phase == Visit.Phase.PARKED
	# once it is pushed, nobody knows any more when it stopped here, and everything that counted from then is over
	var docked: float = visit.since / SimTime.SECOND if is_parked else -INF
	var ready: float = visit.ready_at / SimTime.SECOND
	var offers: PackedStringArray = _offers.get(visit.gate, PackedStringArray())
	for job: String in _jobs:
		if _needs[job] != "-" and not offers.has(_needs[job]):
			continue
		var time: Vector2 = _jobs[job] * pace
		work.jobs[job] = Vector2(time.x + (docked if time.x >= 0.0 else ready), time.y + (docked if time.y > 0.0 else ready))
	if not is_parked:
		work.pushed = visit.trip.begin / SimTime.SECOND
		work.let_go = _let_go(visit) / SimTime.SECOND
		work.nose_at_start = _pose.nose_wheel(visit, visit.trip.begin)
		work.nose_at_end = _pose.nose_wheel(visit, _let_go(visit))
	return work


## The nose wheel at a moment in milliseconds, for the tug that is hooked on.
func nose_at(visit: Visit, moment: float) -> Vector3:
	return _pose.nose_wheel(visit, moment)


static func _let_go(visit: Visit) -> float:
	return visit.trip.time_at(visit.trip.path.at[visit.trip.path.pushed]) + UNHOOKS * SimTime.SECOND
