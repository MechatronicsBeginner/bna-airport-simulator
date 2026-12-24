class_name CrewView
extends Node3D
## The people who work around the parked aircraft. Scenery only: nothing in the simulation knows of them.
## Each walks a round that tools/people/place_people.py laid out. Where everybody is follows from the time alone, so pause, replay and
## slow motion need nothing extra. Loaders put bags on a belt, and the belt carries them up into the hold.

const FOLDER: String = "res://assets/people/"
## Metres up to which people are drawn, and up to which they and their bags get their new place in every picture.
const REACH: float = 450.0
const NEAR: float = 320.0
const BAG_NEAR: float = 200.0
## Seconds before and after a new stretch in which somebody turns.
const TURNING: float = 0.5
## Metres from the hands to the middle of the bag, half its thickness, and metres a second of the belt.
const BAG_AHEAD: float = 0.20
const BAG_HALF: float = 0.13
const BELT_SPEED: float = 0.40
## Metres that a bag still goes behind the end of the belt, in the dark of the hold, and seconds until it lies on the belt.
const BELT_BEYOND: float = 0.35
const BAG_SETTLES: float = 0.3
const BAGS: PackedStringArray = ["bag_black", "bag_navy", "bag_grey", "bag_wine", "bag_teal", "bag_duffel"]
const BAG_LOOK: Color = Color(1.0, 1.0, 1.0, 0.35)


## One stretch of a round: standing somewhere, or on the way to the next place.
class Stretch:
	extends RefCounted
	var begins: float
	var from: Vector3
	var to: Vector3
	var facing: float
	var move: String
	## True for a movement that has a beginning and an end, like taking a bag.
	var once: bool = false
	## How long before and after its beginning the person turns, in seconds.
	var turns: float = 0.0


class Round:
	extends RefCounted
	var drawing: MeshInstance3D
	var person: String
	var size: float
	var pace: float
	var ahead: float
	var long: float = 0.0
	var stretches: Array[Stretch] = []
	var doing: int = -1
	## Only for loaders: the belt's two ends, when a bag is taken, when it is let go, when it is gone, and the bags themselves.
	var low: Vector3
	var high: Vector3
	var takes: float
	var gives: float
	var gone: float
	var bags: Array[MeshInstance3D] = []


var _people: PeopleModels
var _kit: KitModels
var _rounds: Array[Round] = []
## Sex and movement to its keys: seconds, metres up, metres ahead.
var _hands: Dictionary[String, PackedVector3Array] = {}
var _now: float = -INF


func _init(people: PeopleModels, kit: KitModels) -> void:
	name = "Crews"
	_people = people
	_kit = kit
	var errors: PackedStringArray = []
	_read_hands(errors)
	var places: Dictionary[String, Array] = _read_places(errors)
	var by_name: Dictionary[String, Round] = {}
	var columns: Array[Tables.Column] = [
		Tables.number("size", "", 0.8, 1.2), Tables.number("pace", "", 0.5, 1.5), Tables.number("ahead", "s", 0.0, 1000.0),
	]
	for text: String in ["who", "person", "top", "bottom", "accent", "hair", "extra"]:
		columns.append(Tables.text(text))
	for row: Dictionary in Tables.load_table(FOLDER + "crew.tsv", columns, errors):
		by_name[str(row["who"])] = _add(row, places[str(row["who"])])
	columns = [Tables.text("who")]
	for number: String in ["east", "north", "height", "to east", "to north", "to height"]:
		columns.append(Tables.number(number, "m", -5000.0, 5000.0))
	for row: Dictionary in Tables.load_table(FOLDER + "belts.tsv", columns, errors):
		var low: Vector3 = Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))
		var high: Vector3 = Vector3(float(row["to east"]), float(row["to height"]), -float(row["to north"]))
		_add_belt(by_name[str(row["who"])], low, high)
	for error: String in errors:
		push_error(error)


## Everybody as they are `now` seconds after the start. Only those near `eye` get a new place.
func show_at(now: float, eye: Vector3) -> void:
	# after a jump nobody runs from one movement into the next
	var jumped: bool = now < _now or now > _now + 1.0
	_now = now
	_people.set_now(now)
	for round: Round in _rounds:
		var away: float = round.stretches[0].from.distance_to(eye)
		if jumped:
			round.doing = -1
		if away < NEAR or jumped:
			_move(round, now)
		if not round.bags.is_empty():
			_move_bags(round, now, away < BAG_NEAR)


func rounds() -> Array[Round]:
	return _rounds


## Where somebody stands at a moment, looking to -z.
func place_at(round: Round, now: float) -> Transform3D:
	var at: float = fposmod(now + round.ahead, round.long)
	var index: int = _stretch_at(round, at)
	var stretch: Stretch = round.stretches[index]
	var count: int = round.stretches.size()
	var ends: float = round.stretches[index + 1].begins if index + 1 < count else round.long
	var facing: float = stretch.facing
	var next: Stretch = round.stretches[(index + 1) % count]
	if at - stretch.begins < stretch.turns:
		var before: float = round.stretches[posmod(index - 1, count)].facing
		facing = lerp_angle(before, facing, smoothstep(-stretch.turns, stretch.turns, at - stretch.begins))
	elif ends - at < next.turns:
		facing = lerp_angle(facing, next.facing, smoothstep(-next.turns, next.turns, at - ends))
	var share: float = (at - stretch.begins) / maxf(ends - stretch.begins, 0.001)
	return Transform3D(Basis(Vector3.UP, -facing), stretch.from.lerp(stretch.to, share))


## Where a bag of a loader is, `at` seconds after its round began. Only valid while the bag is there.
func bag_at(round: Round, at: float, now: float) -> Transform3D:
	var let_go: float = now - maxf(at - round.gives, 0.0)
	var hands: Vector2 = _hands_at(round, minf(at, round.gives))
	var place: Transform3D = place_at(round, let_go)
	var held: Vector3 = place * (Vector3(0.0, hands.x, -hands.y - BAG_AHEAD) * round.size)
	if at <= round.gives:
		return Transform3D(place.basis, held)
	var way: Vector3 = (round.high - round.low).normalized()
	var along: float = maxf((held - round.low).dot(way), BAG_AHEAD) + BELT_SPEED * (at - round.gives)
	var lying: Transform3D = Transform3D(Basis.looking_at(way), round.low + way * along)
	lying = lying.translated_local(Vector3.UP * BAG_HALF)
	return Transform3D(place.basis, held + way * BELT_SPEED * (at - round.gives)).interpolate_with(lying, smoothstep(0.0, BAG_SETTLES, at - round.gives))


func _stretch_at(round: Round, at: float) -> int:
	for index: int in range(round.stretches.size() - 1, 0, -1):
		if at >= round.stretches[index].begins:
			return index
	return 0


func _move(round: Round, now: float) -> void:
	var fresh: bool = round.doing < 0
	if round.stretches.size() == 1 and not fresh:
		return
	var at: float = fposmod(now + round.ahead, round.long)
	var index: int = _stretch_at(round, at)
	round.drawing.transform = _people.standing(round.person, place_at(round, now), round.size)
	if index == round.doing:
		return
	var stretch: Stretch = round.stretches[index]
	var began: float = now - (at - stretch.begins)
	round.doing = index
	# what is done once follows the clock exactly, the rest a little faster or slower for everybody
	_people.play(round.drawing, stretch.move, -began, 1.0 if stretch.once else round.pace, -INF if fresh else now)


func _move_bags(round: Round, now: float, near: bool) -> void:
	var turn: int = floori((now + round.ahead) / round.long)
	for back: int in round.bags.size():
		var bag: MeshInstance3D = round.bags[posmod(turn - back, round.bags.size())]
		var at: float = now + round.ahead - (turn - back) * round.long
		bag.visible = near and at > round.takes and at < round.gone
		if bag.visible:
			bag.transform = bag_at(round, at, now)


func _hands_at(round: Round, at: float) -> Vector2:
	var what: String = "carry"
	var since: float = 0.0
	for stretch: Stretch in round.stretches:
		if stretch.once and at >= stretch.begins and at <= stretch.begins + _people.length(stretch.move):
			what = stretch.move
			since = at - stretch.begins
	var keys: PackedVector3Array = _hands[_people.sex(round.person) + what]
	var index: int = 0
	while index + 1 < keys.size() and keys[index + 1].x <= since:
		index += 1
	if index + 1 == keys.size():
		return Vector2(keys[index].y, keys[index].z)
	var mixed: Vector3 = keys[index].lerp(keys[index + 1], smoothstep(keys[index].x, keys[index + 1].x, since))
	return Vector2(mixed.y, mixed.z)


func _add(row: Dictionary, places: Array) -> Round:
	var round: Round = Round.new()
	round.person = str(row["person"])
	round.size = float(row["size"])
	round.pace = float(row["pace"])
	var look: PeopleModels.Look = PeopleModels.Look.new()
	look.top = Color(str(row["top"]))
	look.bottom = Color(str(row["bottom"]))
	look.accent = Color(str(row["accent"]))
	look.hair = Color(str(row["hair"]))
	look.extra = Color(str(row["extra"]))
	look.size = round.size
	look.pace = round.pace
	_lay_out(round, places)
	round.ahead = fposmod(float(row["ahead"]), round.long)
	round.drawing = _people.copy(round.person, place_at(round, 0.0), round.stretches[0].move, 0.0, look)
	round.drawing.visibility_range_end = REACH
	add_child(round.drawing)
	_rounds.append(round)
	return round


## Turns the places of a round into stretches with a time each.
func _lay_out(round: Round, places: Array) -> void:
	for index: int in places.size():
		var here: Dictionary = places[index]
		var next: Dictionary = places[(index + 1) % places.size()]
		var spot: Vector3 = _spot(here)
		var move: String = str(here["move"])
		var stays: float = float(here["for"])
		if move != "-":
			var stay: Stretch = Stretch.new()
			stay.begins = round.long
			stay.from = spot
			stay.to = spot
			stay.facing = deg_to_rad(float(here["heading"]))
			stay.move = move
			stay.once = places.size() > 1 and stays == 0.0
			round.stretches.append(stay)
			round.long += stays if stays > 0.0 else _people.length(move)
		var way: Vector3 = _spot(next) - spot
		if str(here["by"]) != "-" and way.length() > 0.01:
			var walk: Stretch = Stretch.new()
			walk.begins = round.long
			walk.from = spot
			walk.to = spot + way
			walk.facing = atan2(way.x, -way.z)
			walk.move = str(here["by"])
			round.stretches.append(walk)
			round.long += way.length() / (_people.speed(round.person, walk.move) * round.pace * round.size)
	var count: int = round.stretches.size()
	for index: int in count if count > 1 else 0:
		# never longer than half of the shorter neighbour, so that two turns do not meet
		var before: Stretch = round.stretches[posmod(index - 1, count)]
		var stretch: Stretch = round.stretches[index]
		var ends: float = round.stretches[index + 1].begins if index + 1 < count else round.long
		var began: float = stretch.begins if index > 0 else round.long
		stretch.turns = minf(TURNING, 0.5 * minf(ends - stretch.begins, began - before.begins))


func _add_belt(round: Round, low: Vector3, high: Vector3) -> void:
	round.low = low
	round.high = high
	for stretch: Stretch in round.stretches:
		if stretch.move == "take":
			round.takes = stretch.begins + _hands[_people.sex(round.person) + "take"][1].x
		if stretch.move == "put":
			round.gives = stretch.begins + _hands[_people.sex(round.person) + "put"][2].x
	round.gone = round.gives + (low.distance_to(high) + BELT_BEYOND) / BELT_SPEED
	for index: int in ceili((round.gone - round.takes) / round.long) + 1:
		var bag: MeshInstance3D = _kit.copy(BAGS[(_rounds.find(round) + index * 5) % BAGS.size()], Transform3D.IDENTITY, BAG_LOOK, false)
		bag.visible = false
		add_child(bag)
		round.bags.append(bag)


func _spot(row: Dictionary) -> Vector3:
	return Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))


func _read_hands(errors: PackedStringArray) -> void:
	var columns: Array[Tables.Column] = [
		Tables.text("sex"), Tables.text("move"), Tables.number("at", "s", 0.0, 100.0), Tables.number("up", "m", 0.0, 2.5),
		Tables.number("ahead", "m", -1.0, 1.5),
	]
	for row: Dictionary in Tables.load_table(FOLDER + "hands.tsv", columns, errors):
		var key: String = str(row["sex"]) + str(row["move"])
		var keys: PackedVector3Array = _hands.get(key, PackedVector3Array())
		keys.append(Vector3(float(row["at"]), float(row["up"]), float(row["ahead"])))
		_hands[key] = keys


func _read_places(errors: PackedStringArray) -> Dictionary[String, Array]:
	var columns: Array[Tables.Column] = [
		Tables.text("who"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.text("move"),
		Tables.number("for", "s", 0.0, 1000.0), Tables.text("by"),
	]
	var places: Dictionary[String, Array] = {}
	for row: Dictionary in Tables.load_table(FOLDER + "rounds.tsv", columns, errors):
		if not places.has(str(row["who"])):
			places[str(row["who"])] = []
		places[str(row["who"])].append(row)
	return places
