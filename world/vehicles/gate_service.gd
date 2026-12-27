class_name GateService
extends RefCounted
## Where the vehicles are that come to each aircraft at its gate and leave again. The ways were laid out by tools/vehicles/flight_gates.py,
## the times come from the timetable (data/gate_work.gd). Nothing is remembered: the same moment always gives the same places, so pause,
## replay and a loaded game need nothing extra.

const FILE: String = "res://assets/vehicles/service.json"
## Metres a second. Belt loaders and the catering truck creep up to the aircraft, and everybody drives backwards slowly.
const SLOW: PackedStringArray = ["front_loader", "rear_loader", "catering", "tug"]
const SLOW_SPEED: float = 2.0
const SPEED: float = 4.5
const BACK_SPEED: float = 1.6
## Metres a second squared: gaining speed and braking, and to the side in a bend.
const GAINS: float = 0.8
const SIDEWAYS: float = 1.1
## Seconds between stopping and driving the other way.
const SHIFTS: float = 1.4
const TUG: String = "tug"
const CATERING: String = "catering"
## Seconds in which the catering truck raises its box or brings it down, and those that it stands still before and after.
const LIFTS: float = 20.0
const WAITS: float = 4.0
## The middle of the push tug and of its bar ahead of the nose wheel, in metres.
const TUG_AHEAD: float = 7.7
const BAR_AHEAD: float = 2.75
## Metres on the way home in which the tug gets from where it really let go to the way that was laid out.
const SETTLES: float = 5.0


## One vehicle of a way: where its middle is at every step, and where it looks.
class Unit:
	extends RefCounted
	var model: String
	var colour: int
	var age: float
	var spots: PackedVector3Array = []
	var aheads: PackedVector3Array = []


## A stretch between two stops, with the time at which each step of it is reached. Bends are taken slowly.
class Leg:
	extends RefCounted
	var from: float
	var to: float
	var step: float
	var speeds: PackedFloat64Array = []
	var times: PackedFloat64Array = []

	func _init(way: Way, p_from: float, p_to: float, top: float) -> void:
		from = p_from
		to = p_to
		var count: int = maxi(roundi(absf(to - from) / way.step), 4)
		step = absf(to - from) / count
		for index: int in count + 1:
			var bend: float = absf(way.bend(0, lerpf(from, to, float(index) / count)))
			speeds.append(minf(top, sqrt(SIDEWAYS / maxf(bend, 0.001))) if index % count > 0 else 0.0)
		for index: int in range(1, count):
			speeds[index] = minf(speeds[index], sqrt(speeds[index - 1] ** 2 + 2.0 * GAINS * step))
		for index: int in range(count - 1, 0, -1):
			speeds[index] = minf(speeds[index], sqrt(speeds[index + 1] ** 2 + 2.0 * GAINS * step))
		times.append(0.0)
		for index: int in count:
			times.append(times[index] + 2.0 * step / (speeds[index] + speeds[index + 1]))

	func takes() -> float:
		return times[times.size() - 1]

	func metres_at(time: float) -> float:
		var index: int = clampi(times.bsearch(time, false) - 1, 0, speeds.size() - 2)
		var since: float = clampf(time - times[index], 0.0, times[index + 1] - times[index])
		var gains: float = (speeds[index + 1] - speeds[index]) / (times[index + 1] - times[index])
		return move_toward(from, to, index * step + speeds[index] * since + 0.5 * gains * since * since)


## What one job brings to the aircraft: one vehicle, or a tug with carts behind it.
class Way:
	extends RefCounted
	var job: String
	var units: Array[Unit] = []
	var step: float
	## The metre at which it stands at the aircraft. A closed way leads on from there to its beginning, others go back as they came.
	var there: float
	var closed: bool
	## The stretches driven backwards: from metre, to metre.
	var backs: Array[Vector2] = []
	var length: float
	var comes: Array[Leg] = []
	var goes: Array[Leg] = []

	func plan() -> void:
		length = step * (units[0].spots.size() - 1)
		var top: float = SLOW_SPEED if SLOW.has(job) else SPEED
		if there > 0.0:
			comes = [Leg.new(self, 0.0, there, top)]
		if not closed:
			goes = [Leg.new(self, there, 0.0, BACK_SPEED)]
			return
		var at: float = there
		for back: Vector2 in backs:
			if back.x > at:
				goes.append(Leg.new(self, at, back.x, top))
			goes.append(Leg.new(self, back.x, back.y, BACK_SPEED))
			at = back.y
		if at < length:
			goes.append(Leg.new(self, at, length, top))

	func place(unit: int, metres: float) -> Transform3D:
		var row: Unit = units[unit]
		var at: float = clampf(metres / step, 0.0, row.spots.size() - 1.0)
		var index: int = mini(int(at), row.spots.size() - 2)
		var ahead: Vector3 = row.aheads[index].lerp(row.aheads[index + 1], at - index)
		return Transform3D(Basis.looking_at(ahead), row.spots[index].lerp(row.spots[index + 1], at - index))

	## How far the wheels have rolled, forwards less backwards.
	func rolled(metres: float) -> float:
		var out: float = metres
		for back: Vector2 in backs:
			out -= 2.0 * clampf(metres - back.x, 0.0, back.y - back.x)
		return out

	## How much it turns to the left for each metre that it drives forwards, in radians.
	func bend(unit: int, metres: float) -> float:
		var before: float = maxf(metres - step, 0.0)
		var after: float = minf(metres + step, step * (units[unit].spots.size() - 1))
		for back: Vector2 in backs:
			# not across a change of direction
			if metres > back.x and metres < back.y:
				before = maxf(before, back.x)
				after = minf(after, back.y)
			elif metres <= back.x:
				after = minf(after, maxf(back.x, metres))
			else:
				before = maxf(before, minf(back.y, metres))
		if after - before < 0.01:
			return 0.0
		var turn: float = place(unit, before).basis.z.signed_angle_to(place(unit, after).basis.z, Vector3.UP)
		return turn / (after - before) * (-1.0 if is_back(metres) else 1.0)

	func is_back(metres: float) -> bool:
		for back: Vector2 in backs:
			if metres >= back.x and metres <= back.y:
				return true
		return false


## What always belongs to one gate.
class Gate:
	extends RefCounted
	var name: String
	var ways: Array[Way] = []
	## How the push tug comes home from each place where it lets go of an aircraft.
	var homes: Array[Way] = []
	## Chocks, cones and the cable: [job, model, place].
	var things: Array[Array] = []


## Where the vehicles of a way are: at which metre of which way. Without a way the push tug is hooked on an aircraft.
class Spot:
	extends RefCounted
	var way: Way
	var metres: float = 0.0
	var moves: bool = false
	## Whether it has not arrived yet, also while it stands for a moment to change direction.
	var is_on_way: bool = false


var gates: Dictionary[String, Gate] = {}


func _init() -> void:
	var file: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	var all: Dictionary = file["gates"]
	for key: String in all:
		var about: Dictionary = all[key]
		var gate: Gate = Gate.new()
		gate.name = key
		for row: Dictionary in about["ways"]:
			gate.ways.append(_way(row, file["step"]))
		for row: Dictionary in about["homes"]:
			gate.homes.append(_way(row, file["step"]))
		for row: Dictionary in about["things"]:
			var numbers: Array = row["place"]
			var spot: Vector3 = Vector3(numbers[0], numbers[2], -float(numbers[1]))
			gate.things.append([row["job"], row["model"], Transform3D(Basis(Vector3.UP, -deg_to_rad(float(numbers[3]))), spot)])
		gates[key] = gate


## Where the vehicles of one way are. `work` is null while no aircraft is at the gate.
func spot_of(gate: Gate, way: Way, work: GateWork, now: float) -> Spot:
	var spot: Spot = Spot.new()
	spot.way = way
	if work == null or not work.jobs.has(way.job):
		return spot
	var time: Vector2 = work.jobs[way.job]
	if way.job == TUG:
		return _tug(gate, spot, work, now)
	if now >= time.y:
		_follow(spot, way.goes, now - time.y)
	elif now >= time.x:
		_follow(spot, way.comes, now - time.x)
	return spot


## Where the tug is while it holds an aircraft, or with BAR_AHEAD its bar: straight ahead of the nose wheel, looking at it.
static func hooked(work: GateWork, ahead: float) -> Transform3D:
	return _beside_nose(work, work.nose, ahead)


## Where the tug or its bar are `metres` along a way home. It begins where the aircraft really was let go.
static func going_home(work: GateWork, way: Way, unit: int, metres: float) -> Transform3D:
	var place: Transform3D = way.place(unit, metres)
	if metres >= SETTLES:
		return place
	var off: Transform3D = way.place(unit, 0.0).affine_inverse() * _beside_nose(work, work.nose_at_end, TUG_AHEAD if unit == 0 else BAR_AHEAD)
	return place * off.interpolate_with(Transform3D.IDENTITY, smoothstep(0.0, SETTLES, metres))


## How far the box of the catering truck is up, from 0 as it drives to 1 at the aircraft's door.
static func lifted(way: Way, work: GateWork, now: float) -> float:
	if work == null or not work.jobs.has(way.job):
		return 0.0
	var time: Vector2 = work.jobs[way.job]
	return clampf(minf(now - time.x - takes(way.comes) - WAITS, time.y - WAITS - now) / LIFTS, 0.0, 1.0)


## Seconds until everything on a way has come to the aircraft, or is back at its place.
static func takes(legs: Array[Leg]) -> float:
	var out: float = SHIFTS * maxi(legs.size() - 1, 0)
	for leg: Leg in legs:
		out += leg.takes()
	return out


static func _beside_nose(work: GateWork, nose: Vector3, ahead: float) -> Transform3D:
	var way: Vector2 = Vector2(sin(nose.z), cos(nose.z))
	var spot: Vector2 = Vector2(nose.x, nose.y) + way * ahead
	var front: Vector2 = spot - way
	var rear: Vector2 = spot + way
	var climb: float = (work.ground.height_at(front.x, front.y) - work.ground.height_at(rear.x, rear.y)) / 2.0
	return Transform3D(Basis.looking_at(Vector3(-way.x, climb, way.y)), Vector3(spot.x, work.ground.height_at(spot.x, spot.y), -spot.y))


func _tug(gate: Gate, spot: Spot, work: GateWork, now: float) -> Spot:
	if now < work.pushed:
		if now >= work.jobs[TUG].x:
			_follow(spot, spot.way.comes, now - work.jobs[TUG].x)
		return spot
	if now < work.let_go:
		spot.way = null
		spot.moves = true
		spot.is_on_way = true
		return spot
	var end: Vector3 = Vector3(work.nose_at_end.x, 0.0, -work.nose_at_end.y)
	var best: float = INF
	for home: Way in gate.homes:
		var away: float = ((home.units[1].spots[0] - end) * Vector3(1.0, 0.0, 1.0)).length()
		if away < best:
			best = away
			spot.way = home
	_follow(spot, spot.way.goes, now - work.let_go)
	return spot


static func _follow(spot: Spot, legs: Array[Leg], since: float) -> void:
	for leg: Leg in legs:
		spot.metres = leg.metres_at(since)
		if since < leg.takes():
			spot.moves = since > 0.0
			spot.is_on_way = true
			return
		since -= leg.takes() + SHIFTS


static func _way(row: Dictionary, step: float) -> Way:
	var way: Way = Way.new()
	way.job = row["job"]
	way.step = step
	way.there = row["there"]
	way.closed = row["closed"]
	for back: Array in row["backs"]:
		way.backs.append(Vector2(back[0], back[1]))
	for each: Dictionary in row["units"]:
		var unit: Unit = Unit.new()
		unit.model = each["model"]
		unit.colour = int(each["colour"])
		unit.age = each["age"]
		var numbers: Array = each["poses"]
		for index: int in range(0, numbers.size(), 5):
			var turn: float = deg_to_rad(numbers[index + 3])
			unit.spots.append(Vector3(numbers[index], numbers[index + 2], -float(numbers[index + 1])))
			unit.aheads.append(Vector3(sin(turn), numbers[index + 4], -cos(turn)))
		way.units.append(unit)
	way.plan()
	return way
