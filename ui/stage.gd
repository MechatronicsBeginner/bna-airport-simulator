class_name Stage
extends RefCounted
## Everybody who can be seen at one moment between two snapshots: those that fly, mixed between the two, and those on the ground, worked out
## from their trips. Both come from the later snapshot, so nobody is missing while one part of the game hands an aircraft to the other.

var _pose: GroundPose


func _init(pose: GroundPose) -> void:
	_pose = pose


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
