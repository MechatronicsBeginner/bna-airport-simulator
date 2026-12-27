class_name Stage
extends RefCounted
## Everybody who can be seen at one moment between two snapshots: those that fly, mixed between the two, and those on the ground, worked out
## from their trips. Both come from the later snapshot, so nobody is missing while one part of the game hands an aircraft to the other.

const ON_THE_WAY: Array[Visit.Phase] = [Visit.Phase.TAXI_IN, Visit.Phase.TAXI_OUT, Visit.Phase.WAITING, Visit.Phase.LINE_UP]
## Metres between two places of a taxi path that vehicles on the ramp know.
const WAY_STEP: float = 4.0

var _pose: GroundPose
var _turnaround: Turnaround
## The work at each aircraft's gate by its number, and how often the visit had changed when it was worked out.
var _works: Dictionary[int, GateWork] = {}
var _known: Dictionary[int, int] = {}
## The way of each aircraft that is on the move, and the trip from which it was made.
var _ways: Dictionary[int, GiveWay.Way] = {}
var _trips: Dictionary[int, GroundTrip] = {}


func _init(pose: GroundPose, turnaround: Turnaround) -> void:
	_pose = pose
	_turnaround = turnaround


## Forgets cached gate work and taxi ways after skipping time or loading a save.
func clear() -> void:
	_works.clear()
	_known.clear()
	_ways.clear()
	_trips.clear()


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


## The ways of all aircraft that move over the ground, or will as soon as the tug begins.
func ways(after: Snapshot) -> Array[GiveWay.Way]:
	var out: Array[GiveWay.Way] = []
	var known: Dictionary[int, GiveWay.Way] = {}
	for visit: Visit in (after.parts[&"ops"] as OpsPicture).visits:
		if visit.phase in ON_THE_WAY:
			var way: GiveWay.Way = _ways.get(visit.number)
			if way == null or _trips[visit.number] != visit.trip:
				way = _way_of(visit)
				_trips[visit.number] = visit.trip
			known[visit.number] = way
			out.append(way)
	_ways = known
	return out


static func _way_of(visit: Visit) -> GiveWay.Way:
	var way: GiveWay.Way = GiveWay.Way.new()
	way.number = visit.number
	var path: TaxiPath = visit.trip.path
	var begin: float = visit.trip.begin / float(SimTime.SECOND)
	var count: int = ceili(path.length / WAY_STEP)
	for step: int in count + 1:
		var metres: float = minf(step * WAY_STEP, path.length)
		var place: Vector3 = path.place_at(metres)
		way.east.append(place.x)
		way.north.append(place.y)
		way.heading.append(place.z)
		way.comes.append(begin + visit.trip.seconds_at(metres))
		way.goes.append(begin + visit.trip.seconds_at(metres, true))
	way.goes[-1] = INF
	return way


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
