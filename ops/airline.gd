class_name Airline
extends RefCounted
## One airline at this airport: its gates, its share of the flights and the paint of its aircraft.

const FILE: String = "res://data/ops/airlines.tsv"

var id: String
var name: String
var share: float
## The colour that people know it by, for lists.
var colour: Color
var gates: PackedStringArray = []
var number_low: int
var number_high: int
## Paints and their share of the fleet.
var liveries: Dictionary[String, float] = {}
## How many aircraft wear a paint, for the few of which there are not enough.
var painted: Dictionary[String, int] = {}


static func load_all(net: TaxiNet, errors: PackedStringArray) -> Array[Airline]:
	var all: Array[Airline] = []
	var columns: Array[Tables.Column] = [Tables.text("airline"), Tables.text("name"), Tables.number("share", "%", 0.0, 100.0), Tables.text("liveries"),
		Tables.whole("number_low", "", 1, 9999), Tables.whole("number_high", "", 1, 9999), Tables.text("colour"), Tables.text("gates")]
	for row: Dictionary in Tables.load_table(FILE, columns, errors):
		var one: Airline = Airline.new()
		one.id = row["airline"]
		one.name = row["name"]
		one.share = row["share"]
		one.colour = Color(str(row["colour"]))
		one.gates = str(row["gates"]).split(" ")
		one.number_low = row["number_low"]
		one.number_high = row["number_high"]
		for livery: String in str(row["liveries"]).split(" "):
			one.liveries[livery.get_slice(":", 0)] = float(livery.get_slice(":", 1))
			if livery.get_slice_count(":") > 2:
				one.painted[livery.get_slice(":", 0)] = int(livery.get_slice(":", 2))
		for gate: String in one.gates:
			if not net.stands.has(gate) or net.stands[gate].sides.is_empty():
				errors.append("%s: no aircraft can taxi to gate %s of %s" % [FILE, gate, one.name])
		all.append(one)
	return all


## `here` are the paints of everybody at the airport: an aircraft that is the only one in its colours cannot come twice.
func pick_paint(chance: RandomNumberGenerator, here: PackedStringArray) -> String:
	var left: float = chance.randf_range(0.0, 100.0)
	for paint: String in liveries:
		left -= liveries[paint]
		if left <= 0.0 and here.count(paint) < painted.get(paint, here.size() + 1):
			return paint
	return liveries.keys()[0]


func pick_callsign(chance: RandomNumberGenerator) -> String:
	return "%s %d" % [name, chance.randi_range(number_low, number_high)]
