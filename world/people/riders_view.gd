class_name RidersView
extends Node3D
## The passengers of the bus to the satellite. They come over the walkway, wait behind the doors, get in, ride along and walk away again.
## Scenery only: nothing in the simulation knows of them. tools/people/place_riders.py worked out where each of them is at every second of
## the bus's round, so all of it follows from the time alone.

const FOLDER: String = "res://assets/people/"
## Metres up to which they are drawn, and up to which they get their new place in every picture. Farther ones get it in every eighth.
const REACH: float = 450.0
const NEAR: float = 500.0
const FAR_PICTURES: int = 8
## Seconds before and after a new stretch in which somebody turns.
const TURNING: float = 0.35


## From this second of the round on somebody is on the way from here to the next place. Aboard, places and directions are the bus's own.
class Place:
	extends RefCounted
	var begins: float
	var aboard: bool
	var spot: Vector3
	var facing: float
	var move: String
	## How long before and after its beginning the person turns, in seconds.
	var turns: float = 0.0


class Rider:
	extends RefCounted
	var drawing: MeshInstance3D
	var person: String
	var bus: int
	var size: float
	var pace: float
	var places: Array[Place] = []
	var doing: int = -1


var _people: PeopleModels
var _buses: Array[RampTrafficView.Mover] = []
var _riders: Array[Rider] = []
var _now: float = -INF
var _picture: int = 0


func _init(people: PeopleModels, traffic: RampTrafficView) -> void:
	name = "Riders"
	_people = people
	for mover: RampTrafficView.Mover in traffic.movers():
		if not mover.leaves.is_empty():
			_buses.append(mover)
	var errors: PackedStringArray = []
	var by_name: Dictionary[String, Rider] = {}
	var columns: Array[Tables.Column] = [
		Tables.text("who"), Tables.whole("bus", "", 0, _buses.size() - 1), Tables.text("person"), Tables.text("top"), Tables.text("bottom"),
		Tables.text("accent"), Tables.text("hair"), Tables.text("extra"), Tables.number("size", "", 0.8, 1.2), Tables.number("pace", "", 0.5, 1.5),
	]
	for row: Dictionary in Tables.load_table(FOLDER + "riders.tsv", columns, errors):
		by_name[str(row["who"])] = _add(row)
	columns = [
		Tables.text("who"), Tables.number("at", "s", -2000.0, 5000.0), Tables.whole("aboard", "", 0, 1),
		Tables.number("east or right", "m", -5000.0, 5000.0), Tables.number("north or ahead", "m", -5000.0, 5000.0),
		Tables.number("height or up", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.text("move"),
	]
	for row: Dictionary in Tables.load_table(FOLDER + "rides.tsv", columns, errors):
		var place: Place = Place.new()
		place.begins = float(row["at"])
		place.aboard = int(row["aboard"]) == 1
		place.spot = Vector3(float(row["east or right"]), float(row["height or up"]), -float(row["north or ahead"]))
		place.facing = deg_to_rad(float(row["heading"]))
		place.move = str(row["move"])
		by_name[str(row["who"])].places.append(place)
	for error: String in errors:
		push_error(error)
	for rider: Rider in _riders:
		_time_turns(rider)


## Everybody as they are `now` seconds after the start, after the buses got their places for the same moment.
func show_at(now: float, eye: Vector3) -> void:
	# after a jump nobody runs from one movement into the next
	var jumped: bool = now < _now or now > _now + 1.0
	_now = now
	_picture += 1
	for index: int in _riders.size():
		var rider: Rider = _riders[index]
		var at: float = second_of(rider, now)
		if at >= rider.places[-1].begins:
			rider.drawing.visible = false
			rider.doing = -1
			continue
		if jumped:
			rider.doing = -1
		var far: bool = rider.doing >= 0 and rider.drawing.position.distance_squared_to(eye) > NEAR * NEAR
		if not far or (_picture + index) % FAR_PICTURES == 0:
			_move(rider, now, at)


func riders() -> Array[Rider]:
	return _riders


## The second of the bus's round, counted so that a ride never breaks off in the middle. From the last place's second on, nobody is there.
func second_of(rider: Rider, now: float) -> float:
	var bus: RampTrafficView.Mover = _buses[rider.bus]
	var first: float = rider.places[0].begins
	return first + fposmod(now + bus.start - first, bus.round.time)


## Where the bus of a passenger is at a moment.
func bus_at(rider: Rider, now: float) -> Transform3D:
	var bus: RampTrafficView.Mover = _buses[rider.bus]
	return bus.tracks[0].place_at(bus.round.come_at(now + bus.start))


## Where a passenger stands at a second of the round, looking to -z, while the bus is at `bus`.
func place_at(rider: Rider, at: float, bus: Transform3D) -> Transform3D:
	var index: int = _index_at(rider, at)
	var place: Place = rider.places[index]
	var next: Place = rider.places[index + 1]
	var facing: float = _facing(place, bus)
	if index > 0 and at - place.begins < place.turns:
		facing = lerp_angle(_facing(rider.places[index - 1], bus), facing, smoothstep(-place.turns, place.turns, at - place.begins))
	elif index + 2 < rider.places.size() and next.begins - at < next.turns:
		facing = lerp_angle(facing, _facing(next, bus), smoothstep(-next.turns, next.turns, at - next.begins))
	var share: float = (at - place.begins) / maxf(next.begins - place.begins, 0.001)
	return Transform3D(Basis(Vector3.UP, -facing), _spot(place, bus).lerp(_spot(next, bus), share))


func _index_at(rider: Rider, at: float) -> int:
	var index: int = rider.doing if rider.doing >= 0 and at >= rider.places[rider.doing].begins else 0
	while index + 2 < rider.places.size() and rider.places[index + 1].begins <= at:
		index += 1
	return index


func _move(rider: Rider, now: float, at: float) -> void:
	var fresh: bool = rider.doing < 0
	var index: int = _index_at(rider, at)
	# the bus as it is drawn, so that nobody slides about in it
	var bus: Transform3D = _buses[rider.bus].drawings[0].transform
	rider.drawing.transform = _people.standing(rider.person, place_at(rider, at, bus), rider.size)
	rider.drawing.visible = true
	if index == rider.doing:
		return
	var move: String = rider.places[index].move
	# somebody who only turns a corner goes on in step
	if fresh or move != rider.places[rider.doing].move:
		_people.play(rider.drawing, move, at - rider.places[index].begins - now, rider.pace, -INF if fresh else now)
	rider.doing = index


static func _spot(place: Place, bus: Transform3D) -> Vector3:
	return bus * place.spot if place.aboard else place.spot


## Clockwise from north, in radians.
static func _facing(place: Place, bus: Transform3D) -> float:
	return place.facing + (atan2(-bus.basis.z.x, bus.basis.z.z) if place.aboard else 0.0)


func _add(row: Dictionary) -> Rider:
	var rider: Rider = Rider.new()
	rider.person = str(row["person"])
	rider.bus = int(row["bus"])
	rider.size = float(row["size"])
	rider.pace = float(row["pace"])
	var look: PeopleModels.Look = PeopleModels.Look.new()
	look.top = Color(str(row["top"]))
	look.bottom = Color(str(row["bottom"]))
	look.accent = Color(str(row["accent"]))
	look.hair = Color(str(row["hair"]))
	look.extra = Color(str(row["extra"]))
	look.size = rider.size
	look.pace = rider.pace
	rider.drawing = _people.copy(rider.person, Transform3D.IDENTITY, "stand", 0.0, look)
	rider.drawing.visibility_range_end = REACH
	rider.drawing.visible = false
	add_child(rider.drawing)
	_riders.append(rider)
	return rider


## Never longer than half of the shorter neighbouring stretch, so that two turns do not meet.
static func _time_turns(rider: Rider) -> void:
	for index: int in range(1, rider.places.size() - 1):
		var place: Place = rider.places[index]
		var before: float = place.begins - rider.places[index - 1].begins
		var after: float = rider.places[index + 1].begins - place.begins
		place.turns = minf(TURNING, 0.5 * minf(before, after))
