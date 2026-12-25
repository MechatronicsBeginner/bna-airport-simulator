class_name RampTrafficView
extends Node3D
## Buses, bag trains and trucks that drive their rounds on the ramp. Scenery only: nothing in the simulation knows of them.
## Where each one is follows from the time and from how late it is (give_way.gd). The front axle keeps to the round, and everything behind it
## is pulled along.

const ROUNDS: String = "res://assets/vehicles/rounds.json"
const MOVERS: String = "res://assets/vehicles/movers.tsv"
const UNITS: String = "res://data/airport/ramp_units.tsv"
## Metres up to which they are drawn, and up to which their door leaves and drivers are.
const REACH: float = 3000.0
const NEAR: float = 700.0
## Metres between two steps when something is pulled along the round, and how far before its beginning the pulling starts.
const PULL_STEP: float = 0.5
const RUN_UP: float = 80.0
## The bus's door leaves: metres from its middle to the side, up, and ahead of its middle, one pair for each door, and half a leaf's width.
const LEAF_SIDE: float = 1.322
const LEAF_UP: float = 0.33
const LEAVES: PackedFloat64Array = [0.165, 0.835, -4.855, -4.185]
const LEAF_HALF: float = 0.333
## How far the leaves turn into the bus, each round its outer edge, in radians. Seconds from standing still to the first movement and from
## closed to open.
const LEAF_TURN: float = 1.54
const DOOR_WAITS: float = 1.2
const DOOR_TAKES: float = 2.0
const BUS: String = "cobus"


## A closed way that takes a fixed time.
class Round:
	extends RefCounted
	var time: float
	var long: float
	## Metres between two places, and seconds between two values of how far it has come.
	var gap: float
	var tick: float
	var places: PackedVector3Array = []
	var come: PackedFloat32Array = []
	## When it stands: from, to in seconds of the round, and what for.
	var halts: Array[Vector2] = []
	var stops: PackedStringArray = []

	## How many metres of the round lie behind the front axle.
	func come_at(moment: float) -> float:
		var at: float = fposmod(moment, time) / tick
		var index: int = mini(int(at), come.size() - 1)
		var here: float = come[index]
		var next: float = _come(index + 1)
		# close to a halt the smooth curve would swing past it
		if next - here < 0.05:
			return lerpf(here, next, at - index)
		return cubic_interpolate(here, next, _come(index - 1), _come(index + 2), at - index)

	func _come(index: int) -> float:
		if index < 0:
			return come[index + come.size()] - long
		return come[index] if index < come.size() else come[index - come.size()] + long

	## The second of the round when the front axle first has so many metres behind it.
	func second_at(metres: float) -> float:
		var far: float = fposmod(metres, long)
		var after: int = come.bsearch(far)
		var here: float = _come(after - 1)
		return (after - 1 + (far - here) / maxf(_come(after) - here, 1.0e-3)) * tick

	func spot(metres: float) -> Vector3:
		return smooth(places, fposmod(metres, long) / gap)

	## A closed row of points, bent smoothly between them.
	static func smooth(points: PackedVector3Array, at: float) -> Vector3:
		var count: int = points.size()
		var index: int = int(at)
		return points[index % count].cubic_interpolate(points[(index + 1) % count], points[posmod(index - 1, count)], points[(index + 2) % count], at - index)


## Where one vehicle of a train is, for every place of the train's front axle.
class Track:
	extends RefCounted
	var round: Round
	var zeros: PackedVector3Array = []
	## One metre long, from the back to the front of the vehicle.
	var aheads: PackedVector3Array = []
	## Where the next one is hooked on.
	var hooks: PackedVector3Array = []

	func place_at(metres: float) -> Transform3D:
		var at: float = fposmod(metres, round.long) / round.gap
		return Transform3D(Basis.looking_at(Round.smooth(aheads, at)), Round.smooth(zeros, at))


class Mover:
	extends RefCounted
	var round: Round
	var start: float
	## Seconds behind the timetable, because it had to wait for an aircraft.
	var late: float = 0.0
	var tracks: Array[Track] = []
	var drawings: Array[MeshInstance3D] = []
	## Metres from the front of each vehicle to its back.
	var lengths: PackedFloat64Array = []
	var leaves: Array[MeshInstance3D] = []
	var opened: float = -1.0

	## The second of its round, counted on and on.
	func clock(now: float) -> float:
		return now + start - late


var _kit: KitModels
var _people: PeopleModels
var _rounds: Dictionary[String, Round] = {}
var _units: Dictionary[String, Dictionary] = {}
var _tracks: Dictionary[String, Track] = {}
var _movers: Array[Mover] = []
var _drivers: GiveWay


func _init(kit: KitModels, people: PeopleModels) -> void:
	name = "RampTraffic"
	_kit = kit
	_people = people
	_read_rounds()
	var errors: PackedStringArray = []
	var columns: Array[Tables.Column] = [
		Tables.text("unit"), Tables.number("front axle", "m", -10.0, 10.0), Tables.number("rear axle", "m", -10.0, 10.0),
		Tables.text("eye [m]"), Tables.text("hook [m]"), Tables.text("driver right [m]"), Tables.text("driver ahead [m]"), Tables.text("driver up [m]"),
	]
	for row: Dictionary in Tables.load_table(UNITS, columns, errors):
		_units[str(row["unit"])] = row
	columns = [
		Tables.text("round"), Tables.number("start", "s", 0.0, 10000.0), Tables.text("units"), Tables.text("paints"),
		Tables.number("age", "", 0.0, 1.0), Tables.text("driver"),
	]
	for row: Dictionary in Tables.load_table(MOVERS, columns, errors):
		_add(row)
	for error: String in errors:
		push_error(error)
	_drivers = GiveWay.new(_movers)
	show_at(0.0)


## Lets everybody wait for aircraft that go these ways, and for other vehicles, see give_way.gd.
func let_pass(ways: Array[GiveWay.Way], others: PackedVector3Array) -> void:
	_drivers.see(ways, others)


## Everything as it is `now` seconds after the start. Far vehicles move in every picture too: the eye sees a bag train jerk from a mile away.
func show_at(now: float) -> void:
	_drivers.go_to(now)
	for mover: Mover in _movers:
		var metres: float = mover.round.come_at(mover.clock(now))
		for part: int in mover.drawings.size():
			var place: Transform3D = mover.tracks[part].place_at(metres)
			mover.drawings[part].transform = place
			var steers: float = _steer(mover.round, metres, place) if part == 0 else 0.0
			mover.drawings[part].set_instance_shader_parameter("rolling", Vector2(metres, steers))
		if not mover.leaves.is_empty():
			_set_doors(mover, open_at(mover, now))


func movers() -> Array[Mover]:
	return _movers


## How far the front wheels are turned to the left, in radians.
static func _steer(round: Round, metres: float, place: Transform3D) -> float:
	var way: Vector3 = place.basis.inverse() * (round.spot(metres + 0.5) - round.spot(metres - 0.5))
	return atan2(-way.x, -way.z)


## How far the doors are open, from 0 to 1.
func open_at(mover: Mover, now: float) -> float:
	var at: float = fposmod(mover.clock(now), mover.round.time)
	for halt: Vector2 in mover.round.halts:
		if at > halt.x and at < halt.y:
			return clampf(minf(at - halt.x - DOOR_WAITS, halt.y - at - DOOR_WAITS) / DOOR_TAKES, 0.0, 1.0)
	return 0.0


## How far the doors are open at every stop where a bus stands now, from 0 to 1.
func open_stops(now: float) -> Dictionary[String, float]:
	var found: Dictionary[String, float] = {}
	for mover: Mover in _movers:
		if mover.leaves.is_empty():
			continue
		var at: float = fposmod(mover.clock(now), mover.round.time)
		for index: int in mover.round.halts.size():
			if at > mover.round.halts[index].x and at < mover.round.halts[index].y:
				found[mover.round.stops[index]] = open_at(mover, now)
	return found


func _set_doors(mover: Mover, open: float) -> void:
	if is_equal_approx(open, mover.opened):
		return
	mover.opened = open
	var turn: float = LEAF_TURN * smoothstep(0.0, 1.0, open)
	for index: int in LEAVES.size():
		# every second leaf belongs to the front half of its door and turns round its front edge
		var way: float = 1.0 if index % 2 == 1 else -1.0
		var ahead: float = LEAVES[index] + way * LEAF_HALF * (1.0 - cos(turn))
		var place: Vector3 = Vector3(-LEAF_SIDE + LEAF_HALF * sin(turn), LEAF_UP, -ahead)
		mover.leaves[index].transform = Transform3D(Basis(Vector3.UP, PI + way * turn), place)


func _add(row: Dictionary) -> void:
	var mover: Mover = Mover.new()
	mover.round = _rounds[str(row["round"])]
	mover.start = float(row["start"])
	var paints: PackedStringArray = str(row["paints"]).split(",")
	var key: String = str(row["round"])
	var before: Track = null
	for unit: String in str(row["units"]).split(","):
		var look: Color = VehicleModels.PAINTS[int(paints[mover.drawings.size()])]
		look.a = float(row["age"])
		key += ":" + unit.trim_suffix("_empty")
		if not _tracks.has(key):
			_tracks[key] = _track(mover.round, _units[unit], before)
		before = _tracks[key]
		var drawing: MeshInstance3D = _kit.driving(unit, Transform3D.IDENTITY, look)
		drawing.visibility_range_end = REACH
		add_child(drawing)
		mover.tracks.append(before)
		mover.drawings.append(drawing)
		mover.lengths.append(drawing.mesh.get_aabb().size.z)
		if unit == BUS:
			mover.leaves = hang_doors(_kit, drawing, look)
	_add_driver(mover, _units[str(row["units"]).get_slice(",", 0)], str(row["driver"]))
	_movers.append(mover)


## Hangs the door leaves into a bus and returns those on its left, the side on which buildings are.
static func hang_doors(kit: KitModels, bus: MeshInstance3D, look: Color) -> Array[MeshInstance3D]:
	var left: Array[MeshInstance3D] = []
	for side: float in [-1.0, 1.0]:
		for ahead: float in LEAVES:
			var place: Transform3D = Transform3D(Basis(Vector3.UP, 0.0 if side > 0.0 else PI), Vector3(side * LEAF_SIDE, LEAF_UP, -ahead))
			var leaf: MeshInstance3D = kit.copy("cobus_door", place, look, false)
			leaf.visibility_range_end = NEAR
			bus.add_child(leaf)
			if side < 0.0:
				left.append(leaf)
	return left


func _add_driver(mover: Mover, unit: Dictionary, person: String) -> void:
	var seat: Vector3 = Vector3(float(unit["driver right [m]"]), float(unit["driver up [m]"]), -float(unit["driver ahead [m]"]))
	var driver: MeshInstance3D = _people.copy(person, Transform3D(Basis.IDENTITY, seat), "drive", mover.start, PeopleModels.Look.new())
	driver.visibility_range_end = NEAR
	mover.drawings[0].add_child(driver)


## Pulls a vehicle along the round: one that drives by its front axle, a cart by its eye on the hook of the one before.
func _track(round: Round, unit: Dictionary, before: Track) -> Track:
	var track: Track = Track.new()
	track.round = round
	var line: PackedVector3Array = round.places if before == null else before.hooks
	var rear: float = float(unit["rear axle"]) if before == null else 0.0
	var reach: float = (float(unit["front axle"]) if before == null else float(unit["eye [m]"])) - rear
	var hook: float = float(unit["hook [m]"]) if not str(unit["hook [m]"]).is_empty() else 0.0
	var count: int = line.size()
	var first: int = count - int(RUN_UP / round.gap)
	var behind: Vector3 = line[first] - (line[first + 1] - line[first]).normalized() * reach
	var steps: int = maxi(roundi(round.gap / PULL_STEP), 1)
	for index: int in range(first, count * 2):
		var from: Vector3 = line[(index - 1) % count]
		var to: Vector3 = line[index % count]
		for step: int in range(1, steps + 1):
			var front: Vector3 = from.lerp(to, float(step) / steps)
			var pull: Vector3 = front - behind
			pull.y = 0.0
			behind = front - pull * (reach / pull.length())
			# what is pulled stands on the ground where the one before came along
			behind.y = line[posmod(index - roundi(reach / round.gap), count)].y
		if index >= count:
			var ahead: Vector3 = (to - behind).normalized()
			track.zeros.append(behind - ahead * rear)
			track.aheads.append(ahead)
			var hooked: Vector3 = behind + ahead * (hook - rear)
			track.hooks.append(Vector3(hooked.x, behind.y, hooked.z))
	return track


func _read_rounds() -> void:
	var file: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(ROUNDS))
	var all: Dictionary = file["rounds"]
	for key: String in all:
		var about: Dictionary = all[key]
		var round: Round = Round.new()
		round.time = about["time"]
		round.long = about["long"]
		round.tick = file["tick"]
		var numbers: Array = about["places"]
		for index: int in range(0, numbers.size(), 3):
			round.places.append(Vector3(numbers[index], numbers[index + 2], -float(numbers[index + 1])))
		round.gap = round.long / round.places.size()
		for metres: float in about["come"]:
			round.come.append(metres)
		for halt: Dictionary in about["halts"]:
			round.halts.append(Vector2(halt["from"], halt["to"]))
			round.stops.append(halt["what"])
		_rounds[key] = round
