class_name CrewPlan
extends RefCounted
## Where everybody who works at the gates is at any moment, and what they do. tools/people/place_people.py laid it out. Nothing is
## remembered: it all follows from the time and, at gates with flights, from the work around the aircraft there, so pause, replay and slow
## motion need nothing extra. Loaders put bags on a belt that carries them up into the hold, or take them off one that brings them down.

const FOLDER: String = "res://assets/people/"
## Seconds before and after a new stretch in which somebody turns.
const TURNING: float = 0.5
## Metres from the hands to the middle of the bag, half its thickness, and metres a second of the belt.
const BAG_AHEAD: float = 0.20
const BAG_HALF: float = 0.13
const BELT_SPEED: float = 0.40
## Metres that a bag still goes behind the end of the belt, in the dark of the hold, and seconds until it lies on the belt.
const BELT_BEYOND: float = 0.35
const BAG_SETTLES: float = 0.3


## Standing somewhere, or on a straight way to the next place.
class Stretch:
	extends RefCounted
	## Seconds since the part began to which it belongs.
	var begins: float = 0.0
	var takes: float = INF
	var from: Vector3
	var to: Vector3
	var facing: float
	var move: String
	## True for a movement that has a beginning and an end, like taking a bag.
	var once: bool = false


## Stretches that follow each other: a round, or a way to work.
class Part:
	extends RefCounted
	var stretches: Array[Stretch] = []
	var long: float = 0.0
	## Only for the round of a loader, in seconds since it began: when its bag comes into sight, is taken, let go, and is out of sight.
	var shows: float = INF
	var takes: float = INF
	var gives: float = INF
	var gone: float = INF

	func at(since: float) -> int:
		for index: int in range(stretches.size() - 1, 0, -1):
			if since >= stretches[index].begins:
				return index
		return 0


## What somebody does during one job around an aircraft: the way there, a round as often as there is time for it, and the way back.
class Task:
	extends RefCounted
	var job: String
	var parts: Dictionary[String, Part] = {}

	## When the first round begins, and how many there are. None if the time is too short.
	func rounds(work: GateWork) -> Vector2:
		if work == null or not work.jobs.has(job):
			return Vector2.ZERO
		var time: Vector2 = work.jobs[job]
		if not is_finite(time.x):
			return Vector2.ZERO  # after the push nobody knows any more when this began, and it is long over
		var first: float = time.x + parts["in"].long
		return Vector2(first, maxf(floorf((time.y - first) / parts["round"].long), 0.0))


class Person:
	extends RefCounted
	var who: String
	var model: String
	var look: PeopleModels.Look = PeopleModels.Look.new()
	var ahead: float
	## The round of somebody at a gate without flights.
	var round: Part
	## At a gate with flights: where they wait, what they do, and the work around the aircraft that stands there.
	var gate: String
	var rest: Stretch
	var tasks: Array[Task] = []
	var work: GateWork
	## The two ends of a loader's belt.
	var low: Vector3
	var high: Vector3
	var has_belt: bool = false

	func round_at(index: int) -> Part:
		return round if rest == null else tasks[index].parts["round"]


## What somebody does at a moment: the stretch, from when to when, and those before and after it.
class Moment:
	extends RefCounted
	var stretch: Stretch
	var began: float = -INF
	var ends: float = INF
	var before: Stretch
	var after: Stretch


## The bag of a loader: which round it belongs to, when that began, and how far it is.
class Load:
	extends RefCounted
	var round: Part
	var began: float
	var turn: int
	var since: float


var people: Array[Person] = []
var _models: PeopleModels
## Sex and movement to its keys: seconds, metres up, metres ahead.
var _hands: Dictionary[String, PackedVector3Array] = {}


func _init(models: PeopleModels) -> void:
	_models = models
	var errors: PackedStringArray = []
	_read_hands(errors)
	var by_name: Dictionary[String, Person] = _read_people(errors)
	_read_rounds(by_name, errors)
	_read_shifts(by_name, errors)
	_read_belts(by_name, errors)
	for error: String in errors:
		push_error(error)


## What somebody does `now`, in seconds of game time.
func moment_of(person: Person, now: float) -> Moment:
	if person.rest == null:
		var turn: float = floorf((now + person.ahead) / person.round.long)
		var all: Array[Stretch] = person.round.stretches
		return _within(person.round, turn * person.round.long - person.ahead, now, all[-1], all[0])
	var waits: Moment = Moment.new()
	waits.stretch = person.rest
	waits.before = person.rest
	waits.after = person.rest
	for task: Task in person.tasks:
		var rounds: Vector2 = task.rounds(person.work)
		if rounds.y < 1.0:
			continue
		var comes: Part = task.parts["in"]
		var round: Part = task.parts["round"]
		var goes: Part = task.parts["out"]
		var leaves: float = rounds.x + rounds.y * round.long
		if now < rounds.x - comes.long:
			waits.ends = rounds.x - comes.long
			waits.after = comes.stretches[0]
			return waits
		if now < rounds.x:
			return _within(comes, rounds.x - comes.long, now, person.rest, round.stretches[0])
		if now < leaves:
			var turn: float = minf(floorf((now - rounds.x) / round.long), rounds.y - 1.0)
			return _within(round, rounds.x + turn * round.long, now, round.stretches[-1] if turn > 0.0 else comes.stretches[-1],
					round.stretches[0] if turn < rounds.y - 1.0 else goes.stretches[0])
		if now < leaves + goes.long:
			return _within(goes, leaves, now, round.stretches[-1], person.rest)
		waits.began = leaves + goes.long
		waits.before = goes.stretches[-1]
	return waits


## Where somebody stands at such a moment, looking to -z.
static func place_of(moment: Moment, now: float) -> Transform3D:
	var stretch: Stretch = moment.stretch
	var facing: float = stretch.facing
	# never longer than half of the shorter neighbour, so that two turns do not meet
	var turns: float = minf(TURNING, 0.5 * minf(moment.before.takes, stretch.takes))
	if now - moment.began < turns:
		facing = lerp_angle(moment.before.facing, facing, smoothstep(-turns, turns, now - moment.began))
	else:
		turns = minf(TURNING, 0.5 * minf(moment.after.takes, stretch.takes))
		if moment.ends - now < turns:
			facing = lerp_angle(facing, moment.after.facing, smoothstep(-turns, turns, now - moment.ends))
	var share: float = clampf((now - moment.began) / maxf(stretch.takes, 0.001), 0.0, 1.0) if is_finite(stretch.takes) else 0.0
	return Transform3D(Basis(Vector3.UP, -facing), stretch.from.lerp(stretch.to, share))


func place_at(person: Person, now: float) -> Transform3D:
	return place_of(moment_of(person, now), now)


## The bags of a loader that are in sight, the newest first.
func loads_of(person: Person, now: float) -> Array[Load]:
	var out: Array[Load] = []
	if not person.has_belt:
		return out
	var round: Part = person.round
	var first: float = -person.ahead
	var last: float = INF
	if person.rest != null:
		for task: Task in person.tasks:
			var rounds: Vector2 = task.rounds(person.work)
			if rounds.y >= 1.0 and is_finite(task.parts["round"].takes) and now >= rounds.x + task.parts["round"].shows:
				round = task.parts["round"]
				first = rounds.x
				last = rounds.y - 1.0
	if round == null:
		return out
	var turn: int = floori((now - first - round.shows) / round.long)
	while now - first - turn * round.long < round.gone:
		if turn <= last and (turn >= 0 or person.rest == null):
			var load: Load = Load.new()
			load.round = round
			load.turn = turn
			load.began = first + turn * round.long
			load.since = now - load.began
			out.append(load)
		turn -= 1
	return out


## Where a bag is: in the hands of its loader, or on the belt before or after that.
func bag_at(person: Person, load: Load) -> Transform3D:
	var held_at: float = clampf(load.since, load.round.takes, load.round.gives)
	var hands: Vector2 = _hands_at(person, load.round, held_at)
	var place: Transform3D = place_at(person, load.began + held_at)
	var held: Vector3 = place * (Vector3(0.0, hands.x, -hands.y - BAG_AHEAD) * person.look.size)
	var away: float = absf(load.since - held_at)
	if away <= 0.0:
		return Transform3D(place.basis, held)
	var way: Vector3 = (person.high - person.low).normalized()
	var along: float = maxf((held - person.low).dot(way), BAG_AHEAD) + BELT_SPEED * away
	var lying: Transform3D = Transform3D(Basis.looking_at(way), person.low + way * along)
	lying = lying.translated_local(Vector3.UP * BAG_HALF)
	return Transform3D(place.basis, held + way * BELT_SPEED * away).interpolate_with(lying, smoothstep(0.0, BAG_SETTLES, away))


## The most bags of one loader that can be in sight at once.
func most_bags(person: Person) -> int:
	var out: int = 0
	if person.has_belt:
		for index: int in maxi(person.tasks.size(), 1):
			var round: Part = person.round_at(index)
			if is_finite(round.takes):
				out = maxi(out, ceili((round.gone - round.shows) / round.long) + 1)
	return out


static func _within(part: Part, began: float, now: float, before: Stretch, after: Stretch) -> Moment:
	var index: int = part.at(now - began)
	var moment: Moment = Moment.new()
	moment.stretch = part.stretches[index]
	moment.began = began + moment.stretch.begins
	moment.ends = moment.began + moment.stretch.takes
	moment.before = part.stretches[index - 1] if index > 0 else before
	moment.after = part.stretches[index + 1] if index + 1 < part.stretches.size() else after
	return moment


func _hands_at(person: Person, round: Part, since: float) -> Vector2:
	var what: String = "carry"
	var into: float = 0.0
	for stretch: Stretch in round.stretches:
		if stretch.once and since >= stretch.begins and since <= stretch.begins + _models.length(stretch.move):
			what = stretch.move
			into = since - stretch.begins
	var keys: PackedVector3Array = _hands[_models.sex(person.model) + what]
	var index: int = 0
	while index + 1 < keys.size() and keys[index + 1].x <= into:
		index += 1
	if index + 1 == keys.size():
		return Vector2(keys[index].y, keys[index].z)
	var mixed: Vector3 = keys[index].lerp(keys[index + 1], smoothstep(keys[index].x, keys[index + 1].x, into))
	return Vector2(mixed.y, mixed.z)


## Turns places into stretches with a time each. A round leads from its last place back to the first one.
func _part(person: Person, places: Array, closed: bool) -> Part:
	var part: Part = Part.new()
	for index: int in places.size():
		var here: Dictionary = places[index]
		var spot: Vector3 = _spot(here)
		var move: String = str(here["move"])
		if move != "-":
			var stays: float = float(here["for"])
			var once: bool = places.size() > 1 and stays == 0.0
			_add(part, spot, spot, deg_to_rad(float(here["heading"])), move, stays if stays > 0.0 else _models.length(move)).once = once
		if index + 1 < places.size() or closed:
			var way: Vector3 = _spot(places[(index + 1) % places.size()]) - spot
			var by: String = str(here["by"])
			if by != "-" and way.length() > 0.01:
				var speed: float = _models.speed(person.model, by) * person.look.pace * person.look.size
				_add(part, spot, spot + way, atan2(way.x, -way.z), by, way.length() / speed)
	return part


static func _add(part: Part, from: Vector3, to: Vector3, facing: float, move: String, takes: float) -> Stretch:
	var stretch: Stretch = Stretch.new()
	stretch.begins = part.long
	stretch.takes = takes
	stretch.from = from
	stretch.to = to
	stretch.facing = facing
	stretch.move = move
	part.stretches.append(stretch)
	part.long += takes
	return stretch


static func _spot(row: Dictionary) -> Vector3:
	return Vector3(float(row["east"]), float(row["height"]), -float(row["north"]))


## When the bag of a round is taken and let go, and how long the belt has it before or after that.
func _add_bag(person: Person, round: Part) -> void:
	var sex: String = _models.sex(person.model)
	var runs: float = (person.low.distance_to(person.high) + BELT_BEYOND) / BELT_SPEED
	var from_belt: bool = false
	for stretch: Stretch in round.stretches:
		if stretch.move == "take":
			round.takes = stretch.begins + _hands[sex + "take"][1].x
			from_belt = stretch.from.distance_to(person.low) < stretch.from.distance_to(_other_end(round, stretch))
		if stretch.move == "put":
			round.gives = stretch.begins + _hands[sex + "put"][2].x
	if is_finite(round.takes):
		round.shows = round.takes - (runs if from_belt else 0.0)
		round.gone = round.gives + (0.0 if from_belt else runs)


static func _other_end(round: Part, but: Stretch) -> Vector3:
	for stretch: Stretch in round.stretches:
		if stretch.once and stretch != but:
			return stretch.from
	return but.from


func _read_people(errors: PackedStringArray) -> Dictionary[String, Person]:
	var out: Dictionary[String, Person] = {}
	var columns: Array[Tables.Column] = [
		Tables.number("size", "", 0.8, 1.2), Tables.number("pace", "", 0.5, 1.5), Tables.number("ahead", "s", 0.0, 1000.0),
	]
	for text: String in ["who", "person", "top", "bottom", "accent", "hair", "extra"]:
		columns.append(Tables.text(text))
	for row: Dictionary in Tables.load_table(FOLDER + "crew.tsv", columns, errors):
		var person: Person = Person.new()
		person.who = str(row["who"])
		person.model = str(row["person"])
		person.look.top = Color(str(row["top"]))
		person.look.bottom = Color(str(row["bottom"]))
		person.look.accent = Color(str(row["accent"]))
		person.look.hair = Color(str(row["hair"]))
		person.look.extra = Color(str(row["extra"]))
		person.look.size = float(row["size"])
		person.look.pace = float(row["pace"])
		person.ahead = float(row["ahead"])
		people.append(person)
		out[person.who] = person
	return out


static func _columns_of_places() -> Array[Tables.Column]:
	return [
		Tables.text("who"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("height", "m", -100.0, 500.0), Tables.number("heading", "deg", 0.0, 360.0), Tables.text("move"),
		Tables.number("for", "s", 0.0, 1000.0), Tables.text("by"),
	]


func _read_rounds(by_name: Dictionary[String, Person], errors: PackedStringArray) -> void:
	var places: Dictionary[String, Array] = {}
	for row: Dictionary in Tables.load_table(FOLDER + "rounds.tsv", _columns_of_places(), errors):
		if not places.has(str(row["who"])):
			places[str(row["who"])] = []
		places[str(row["who"])].append(row)
	for who: String in places:
		var person: Person = by_name[who]
		person.round = _part(person, places[who], true)
		person.ahead = fposmod(person.ahead, person.round.long)


func _read_shifts(by_name: Dictionary[String, Person], errors: PackedStringArray) -> void:
	var columns: Array[Tables.Column] = _columns_of_places()
	columns.append_array([Tables.text("gate"), Tables.text("job"), Tables.text("part")])
	var places: Array = []
	var rows: Array[Dictionary] = Tables.load_table(FOLDER + "shifts.tsv", columns, errors)
	for index: int in rows.size():
		var row: Dictionary = rows[index]
		places.append(row)
		var key: String = "%s %s %s" % [row["who"], row["job"], row["part"]]
		if index + 1 < rows.size() and key == "%s %s %s" % [rows[index + 1]["who"], rows[index + 1]["job"], rows[index + 1]["part"]]:
			continue
		var person: Person = by_name[str(row["who"])]
		person.gate = str(row["gate"])
		if str(row["part"]) == "rest":
			person.rest = Stretch.new()
			person.rest.from = _spot(row)
			person.rest.to = person.rest.from
			person.rest.facing = deg_to_rad(float(row["heading"]))
			person.rest.move = str(row["move"])
		else:
			if person.tasks.is_empty() or person.tasks[-1].job != str(row["job"]):
				person.tasks.append(Task.new())
				person.tasks[-1].job = str(row["job"])
			person.tasks[-1].parts[str(row["part"])] = _part(person, places, str(row["part"]) == "round")
		places = []


func _read_belts(by_name: Dictionary[String, Person], errors: PackedStringArray) -> void:
	var columns: Array[Tables.Column] = [Tables.text("who")]
	for number: String in ["east", "north", "height", "to east", "to north", "to height"]:
		columns.append(Tables.number(number, "m", -5000.0, 5000.0))
	for row: Dictionary in Tables.load_table(FOLDER + "belts.tsv", columns, errors):
		var person: Person = by_name[str(row["who"])]
		person.low = _spot(row)
		person.high = Vector3(float(row["to east"]), float(row["to height"]), -float(row["to north"]))
		person.has_belt = true
		for index: int in maxi(person.tasks.size(), 1):
			_add_bag(person, person.round_at(index))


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
