class_name FlightTables
extends RefCounted
## How long landings and takeoffs of one aircraft type take, for flights that nobody watches. Measured from the full physics by
## tools/flight/make_tables.gd. Between two rows of the table the numbers are mixed.

const FOLDER: String = "res://data/flight_tables/"


class Landing:
	extends RefCounted
	## Seconds from FAR metres before the threshold to the threshold, from there to the touchdown and to the exit, with the usual spread of
	## the last.
	var approach: float
	var touchdown_after: float
	var roll: float
	var roll_spread: float
	## Metres past the threshold and m/s over the ground at the touchdown, and the speed at the exit.
	var touchdown: float
	var touchdown_speed: float
	var exit_speed: float
	## Share of crews that go around by themselves, 0 to 1.
	var around: float


class Takeoff:
	extends RefCounted
	## Seconds from the clearance until it is in the air, with the usual spread, and from then until it has left the simulation.
	var airborne: float
	var airborne_spread: float
	var gone: float
	## Metres that it has rolled by then, and its speed over the ground.
	var run: float
	var speed: float


## Where the approaches of the table begin and where its runway exit lies, metres before and past the threshold.
const FAR: float = 15000.0
const EXIT: float = 2255.0

var _masses: Dictionary[String, PackedFloat64Array] = {}
var _headwinds: Dictionary[String, PackedFloat64Array] = {}
var _crosswinds: PackedFloat64Array = []
## Rows of numbers by kind, surface and the places of mass, headwind and crosswind in the lists above.
var _rows: Dictionary[String, PackedFloat64Array] = {}


static func columns(kind: String) -> Array[Tables.Column]:
	var out: Array[Tables.Column] = [Tables.number("mass", "kg", 1000.0, 600000.0), Tables.number("headwind", "m/s", -20.0, 40.0)]
	if kind == "landings":
		out.append(Tables.number("crosswind", "m/s", 0.0, 40.0))
	out.append(Tables.text("surface"))
	if kind == "landings":
		out.append_array([Tables.number("approach", "s", 30.0, 1000.0), Tables.number("touchdown_after", "s", 0.5, 30.0),
			Tables.number("touchdown", "m", 100.0, 1500.0), Tables.number("touchdown_speed", "m/s", 30.0, 120.0),
			Tables.number("roll", "s", 10.0, 200.0), Tables.number("roll_spread", "s", 0.0, 30.0), Tables.number("exit_speed", "m/s", 1.0, 60.0), Tables.number("around", "%", 0.0, 100.0)])
	else:
		out.append_array([Tables.number("airborne", "s", 10.0, 200.0), Tables.number("airborne_spread", "s", 0.0, 30.0),
			Tables.number("run", "m", 300.0, 4000.0), Tables.number("speed", "m/s", 30.0, 150.0), Tables.number("gone", "s", 10.0, 500.0)])
	return out


static func headers(kind: String) -> PackedStringArray:
	var out: PackedStringArray = []
	for column: Tables.Column in columns(kind):
		out.append(column.header())
	return out


static func load_tables(type_id: String, errors: PackedStringArray) -> FlightTables:
	var tables: FlightTables = FlightTables.new()
	for kind: String in ["landings", "takeoffs"]:
		var path: String = FOLDER + "%s_%s.tsv" % [type_id, kind]
		var masses: PackedFloat64Array = []
		var headwinds: PackedFloat64Array = []
		var all: Array[Dictionary] = Tables.load_table(path, columns(kind), errors)
		for row: Dictionary in all:
			_note(masses, row["mass"])
			_note(headwinds, row["headwind"])
			if kind == "landings":
				_note(tables._crosswinds, row["crosswind"])
		tables._masses[kind] = masses
		tables._headwinds[kind] = headwinds
		for row: Dictionary in all:
			var numbers: PackedFloat64Array = []
			for column: Tables.Column in columns(kind).slice(4 if kind == "landings" else 3):
				numbers.append(row[column.name])
			tables._rows[_key(kind, row["surface"], masses.find(row["mass"]), headwinds.find(row["headwind"]),
					tables._crosswinds.find(row["crosswind"]) if kind == "landings" else 0)] = numbers
		for surface: String in ["dry", "wet", "very wet"]:
			for mass: int in masses.size():
				for headwind: int in headwinds.size():
					for crosswind: int in tables._crosswinds.size() if kind == "landings" else 1:
						if not tables._rows.has(_key(kind, surface, mass, headwind, crosswind)):
							errors.append("%s: a row is missing for %s, %.0f kg, %.1f m/s" % [path, surface, masses[mass], headwinds[headwind]])
	return tables


func landing(mass: float, headwind: float, crosswind: float, surface: String) -> Landing:
	var row: PackedFloat64Array = _mix("landings", mass, headwind, absf(crosswind), surface)
	var out: Landing = Landing.new()
	out.approach = row[0]
	out.touchdown_after = row[1]
	out.touchdown = row[2]
	out.touchdown_speed = row[3]
	out.roll = row[4]
	out.roll_spread = row[5]
	out.exit_speed = row[6]
	out.around = row[7] / 100.0
	return out


func takeoff(mass: float, headwind: float, surface: String) -> Takeoff:
	var row: PackedFloat64Array = _mix("takeoffs", mass, headwind, 0.0, surface)
	var out: Takeoff = Takeoff.new()
	out.airborne = row[0]
	out.airborne_spread = row[1]
	out.run = row[2]
	out.speed = row[3]
	out.gone = row[4]
	return out


## The mix of the eight rows around these values. Beyond the table its last row counts.
func _mix(kind: String, mass: float, headwind: float, crosswind: float, surface: String) -> PackedFloat64Array:
	var on: String = surface if surface != "grass" else "wet"
	var by_mass: PackedFloat64Array = _place(_masses[kind], mass)
	var by_head: PackedFloat64Array = _place(_headwinds[kind], headwind)
	var by_cross: PackedFloat64Array = _place(_crosswinds, crosswind) if kind == "landings" else PackedFloat64Array([0.0, 0.0])
	var out: PackedFloat64Array = []
	for corner: int in 8:
		var share: float = (by_mass[1] if corner & 1 else 1.0 - by_mass[1]) * (by_head[1] if corner & 2 else 1.0 - by_head[1]) \
				* (by_cross[1] if corner & 4 else 1.0 - by_cross[1])
		if share <= 0.0:
			continue
		var row: PackedFloat64Array = _rows[_key(kind, on, int(by_mass[0]) + (corner & 1), int(by_head[0]) + (corner >> 1 & 1),
				int(by_cross[0]) + (corner >> 2))]
		if out.is_empty():
			out.resize(row.size())
		for index: int in row.size():
			out[index] += share * row[index]
	return out


## Which value of a list comes before this one, and the share of the way to the next.
static func _place(list: PackedFloat64Array, value: float) -> PackedFloat64Array:
	var before: int = clampi(list.bsearch(value, false) - 1, 0, maxi(list.size() - 2, 0))
	return [before, clampf((value - list[before]) / (list[before + 1] - list[before]), 0.0, 1.0)]


static func _note(list: PackedFloat64Array, value: float) -> void:
	if not list.has(value):
		list.insert(list.bsearch(value), value)


static func _key(kind: String, surface: String, mass: int, headwind: int, crosswind: int) -> String:
	return "%s %s %d %d %d" % [kind, surface, mass, headwind, crosswind]
