extends SceneTree
## Writes down where aircraft go near the gates, so that tools/vehicles/place_vehicles.py keeps vehicles off that ground. To be run after
## save_routes.gd: godot --headless --path . --script res://tools/ops/save_sweeps.gd
##
## Every way that ops can choose to and from the gates of data/ops/airlines.tsv counts, sample by sample.

## Metres between two places of a path that are noted.
const EVERY: float = 2.0
const FILE: String = "res://data/airport/taxi_sweeps.json"
const ABOUT: String = ("Where the nose wheel of an aircraft to or from each gate can be, with its heading: east [m], north [m], heading [deg], "
		+ "one after the other. The lanes are what lies farther than 120 m from the own gate. Made by tools/ops/save_sweeps.gd; do not edit.")
## Metres around the terminal's stands within which it matters.
const WEST: float = 350.0
const EAST: float = 1300.0
const SOUTH: float = -50.0
const NORTH: float = 1400.0
## Metres around its own stand where a place is noted for the gate. Everything farther away goes to the lanes that all use.
const NEAR: float = 120.0
const LANES: String = "lanes"
## Two places that differ by less than this count as the same: metres and degrees.
const SAME: float = 0.75
const SAME_TURN: float = 2.0


func _init() -> void:
	var errors: PackedStringArray = []
	var flights: FlightModule = FlightModule.at_airport(errors)
	var ops: OpsModule = OpsModule.new(flights, errors)
	for error: String in errors:
		print(error)
	var gates: Dictionary[String, Dictionary] = {LANES: {}}
	for airline: Airline in ops.airlines:
		for gate: String in airline.gates:
			gates[gate] = {}
			for end: String in ops.runways:
				for choice: OpsModule.Choice in ops.ways_in(end, gate):
					var from: float = flights.runways[end].heading
					_note(gates, gate, TaxiPath.going(ops.net, ops.rules, [], choice.way, from, ops.net.stands[gate].heading, gate))
				# the way to the first place in a line begins like those to the others
				for choice: OpsModule.Choice in ops.ways_out(gate, end, 0):
					_note(gates, gate, TaxiPath.leaving(ops.net, ops.rules, gate, choice.side, choice.way, ops.net.queues[end].headings[0]))
	var out: Dictionary[String, PackedFloat64Array] = {}
	var count: int = 0
	for gate: String in gates:
		var flat: PackedFloat64Array = []
		for place: Vector3 in gates[gate].values():
			flat.append_array([snappedf(place.x, 0.01), snappedf(place.y, 0.01), snappedf(place.z, 0.1)])
		out[gate] = flat
		count += flat.size() / 3
	var file: FileAccess = FileAccess.open(FILE, FileAccess.WRITE)
	file.store_string(JSON.stringify({"about": ABOUT, "gates": out}))
	file.close()
	print("%d places of %d gates" % [count, out.size() - 1])
	quit()


func _note(gates: Dictionary[String, Dictionary], gate: String, path: TaxiPath) -> void:
	var stand: Vector3 = path.place_at(path.length if path.to_stand == gate else 0.0)
	for step: int in int(path.length / EVERY) + 1:
		var place: Vector3 = path.place_at(step * EVERY)
		var east: float = place.x
		var north: float = place.y
		if east < WEST or east > EAST or north < SOUTH or north > NORTH:
			continue
		var far: float = Vector2(east - stand.x, north - stand.y).length()
		var places: Dictionary = gates[gate if far < NEAR else LANES]
		var turn: float = fposmod(rad_to_deg(place.z), 360.0)
		places[Vector3i(roundi(east / SAME), roundi(north / SAME), roundi(turn / SAME_TURN))] = Vector3(east, north, turn)
