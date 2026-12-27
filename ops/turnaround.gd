class_name Turnaround
extends RefCounted
## The timetable of the work around an aircraft at its gate. It follows from the visit alone, so nothing has to be kept or saved.

const OFFERS: String = "res://data/ops/gate_offers.tsv"
## Seconds from the end of the push until the bar is off, and from then until nothing at the gate moves any more.
const UNHOOKS: float = 14.0
const CLEARED: float = 180.0

var _jobs: GateJobs
## Which vehicles have room to be drawn at each gate.
var _offers: Dictionary[String, PackedStringArray] = {}
var _pose: GroundPose


func _init(pose: GroundPose, errors: PackedStringArray) -> void:
	_pose = pose
	_jobs = GateJobs.load_jobs(errors)
	var columns: Array[Tables.Column] = [Tables.text("gate"), Tables.text("vehicles")]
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
	var all: Dictionary[String, Vector2] = _jobs.for_visit(visit)
	work.chains = _jobs.chains(all)
	var offers: PackedStringArray = _offers.get(visit.gate, PackedStringArray())
	for job: String in all:
		if _jobs.needs[job] == GateJobs.NONE or offers.has(_jobs.needs[job]):
			work.jobs[job] = all[job]
	if visit.phase != Visit.Phase.PARKED:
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
