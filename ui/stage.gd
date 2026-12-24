class_name Stage
extends RefCounted
## Everybody who can be seen at one moment between two snapshots: those that fly, mixed between the two, and those on the ground, worked out
## from their trips. Both come from the later snapshot, so nobody is missing while one part of the game hands an aircraft to the other.

var _pose: GroundPose
var _turnaround: Turnaround
## The work at each aircraft's gate by its number, and how often the visit had changed when it was worked out.
var _works: Dictionary[int, GateWork] = {}
var _known: Dictionary[int, int] = {}


func _init(pose: GroundPose, turnaround: Turnaround) -> void:
	_pose = pose
	_turnaround = turnaround


## `moment` is in milliseconds of game time.
func everybody(before: Snapshot, after: Snapshot, moment: float) -> Array[AircraftState]:
	var out: Array[AircraftState] = []
	var share: float = 1.0
	if after.time > before.time:
		share = clampf((moment - before.time) / (after.time - before.time), 0.0, 1.0)
	var earlier: FlightPicture = before.parts[&"flight"] as FlightPicture
	for state: AircraftState in (after.parts[&"flight"] as FlightPicture).aircraft:
		var last: AircraftState = earlier.find(state.number)
		out.append(state if last == null else AircraftState.between(last, state, share))
	for visit: Visit in (after.parts[&"ops"] as OpsPicture).visits:
		if visit.is_on_ground():
			out.append(_pose.of(visit, moment))
	return out


## The work at every gate where an aircraft stands or has just been pushed back, by the gate's name.
func works(after: Snapshot, moment: float) -> Dictionary[String, GateWork]:
	var out: Dictionary[String, GateWork] = {}
	for visit: Visit in (after.parts[&"ops"] as OpsPicture).visits:
		if not _turnaround.is_on(visit, moment):
			_works.erase(visit.number)
			continue
		if not _works.has(visit.number) or _known[visit.number] != visit.changes:
			_works[visit.number] = _turnaround.work_for(visit)
			_known[visit.number] = visit.changes
		var work: GateWork = _works[visit.number]
		var time: float = moment / SimTime.SECOND
		if work.nose == Vector3.ZERO or time >= work.pushed and time < work.let_go:
			work.nose = _turnaround.nose_at(visit, moment)
		out[visit.gate] = work
	return out
