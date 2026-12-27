extends TestCase
## Every gate where an aircraft can stand, those with flights and those with one that never leaves: neither the aircraft at its stand nor any way
## out of it with the tug touches a building, a jet bridge or a neighbour, and the vehicles on their rounds pass it with room to spare.

const CONCOURSES: String = "res://data/airport/concourses.tsv"
## Metres between two places on an outline that are looked up on the map of roofs, and what is lower than this does not reach a wing.
const GRID: float = 1.0
const LOW: float = 2.0
## An aircraft on its way out is looked at every so many places of its path, up to so many metres after the push.
const EVERY: int = 4
const ONWARD: float = 60.0
## Metres that a vehicle on its round keeps from a standing aircraft, and between the places of the round that are looked at.
const ROOM: float = 1.0
const ALONG: float = 2.0
const NEAR: float = 45.0
## From the nose wheel to about the middle of an aircraft.
const MIDDLE: float = -15.0

var _errors: PackedStringArray = []
var _ops: OpsModule = OpsModule.new(FlightModule.at_airport(_errors), _errors)
var _stands: Dictionary[String, Vector3] = GroundShapes.stands(_errors)
var _taken: Dictionary[String, String] = GroundShapes.taken(_ops.airlines, _errors)
var _sizes: Dictionary[String, Vector4] = GroundShapes.sizes(_errors)


func test_airlines_are_at_their_concourses() -> void:
	var allowed: Dictionary[String, PackedStringArray] = {}
	var columns: Array[Tables.Column] = [Tables.text("concourse"), Tables.text("gates"), Tables.text("airlines")]
	for row: Dictionary in Tables.load_table(CONCOURSES, columns, _errors):
		for gate: String in str(row["gates"]).split(" "):
			allowed[gate] = str(row["airlines"]).split(" ")
	equal("\n".join(_errors), "", "the tables")
	for airline: Airline in _ops.airlines:
		for gate: String in airline.gates:
			check(allowed.has(gate) and allowed[gate].has(airline.id), "%s does not fly from %s" % [airline.name, gate])
	for gate: String in _taken:
		if _taken[gate] != "":
			check(allowed.has(gate) and allowed[gate].has(_taken[gate]), "nobody painted %s parks at %s" % [_taken[gate], gate])
	for gate: String in _stands:
		check(allowed.has(gate), "%s belongs to no concourse" % gate)


## How many gates take part follows from the network and the tables. Nobody has to count them by hand in a text.
func test_every_gate_with_flights_can_be_left_and_served() -> void:
	var with_flights: PackedStringArray = []
	for airline: Airline in _ops.airlines:
		with_flights.append_array(airline.gates)
	with_flights.sort()
	for gate: String in with_flights:
		equal(with_flights.count(gate), 1, "airlines at gate %s" % gate)
		for end: String in _ops.runways:
			check(not _ops.ways_out(gate, end, 0).is_empty(), "no way out of %s to runway %s" % [gate, end])
			check(not _ops.ways_in(end, gate).is_empty(), "no way from runway %s to %s" % [end, gate])
	var served: PackedStringArray = []
	for row: Dictionary in Tables.load_table(Turnaround.OFFERS, [Tables.text("gate"), Tables.text("vehicles")] as Array[Tables.Column], _errors):
		served.append(str(row["gate"]))
	served.sort()
	equal(served, with_flights, "gates with vehicles and gates with flights")
	equal("\n".join(_errors), "", "the tables")


func test_aircraft_have_room_at_their_stands_and_on_the_way_out() -> void:
	equal("\n".join(_errors), "", "the tables")
	var roofs: RoofMap = RoofMap.new()
	var bridges: Dictionary[String, Array] = _bridges_at_rest()
	var planes: Dictionary[String, Array] = {}
	for gate: String in _taken:
		planes[gate] = GroundShapes.aircraft(gate, _stands[gate])
	var faults: Dictionary[String, String] = {}
	var looked: int = 0
	for gate: String in _taken:
		_look(gate, "at its stand", planes[gate], roofs, bridges, planes, PackedStringArray([gate]), faults)
		if not _ops.net.stands.has(gate):
			continue
		var stand: TaxiNet.Stand = _ops.net.stands[gate]
		for side: int in stand.sides.size():
			var path: TaxiPath = _way_out(gate, side)
			if path == null:
				continue
			var gone: PackedStringArray = stand.sides[side].empty.duplicate()
			gone.append(gate)
			for index: int in range(0, path.at.size(), EVERY):
				if path.at[index] > path.at[path.pushed] + ONWARD:
					break
				looked += 1
				var plane: Array[GroundShapes.Shape] = GroundShapes.aircraft(gate, Vector3(path.east[index], path.north[index], path.heading[index]))
				_look(gate, "%.0f m on its way out" % path.at[index], plane, roofs, bridges, planes, gone, faults)
	print("        %d gates, %d places on the ways out" % [_taken.size(), looked])
	check(_taken.size() > 25 and looked > 1000, "too little was looked at")
	check(faults.is_empty(), "%d faults: %s" % [faults.size(), "; ".join(faults.values().slice(0, 12))])


func test_rounds_pass_standing_aircraft_with_room() -> void:
	var view: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
	var planes: Dictionary[String, Array] = {}
	for gate: String in _taken:
		planes[gate] = GroundShapes.aircraft(gate, _stands[gate])
	var seen: Dictionary[String, bool] = {}
	var faults: Dictionary[String, String] = {}
	for mover: RampTrafficView.Mover in view.movers():
		for part: int in mover.tracks.size():
			var track: RampTrafficView.Track = mover.tracks[part]
			var model: String = mover.drawings[part].mesh.resource_path.get_file().get_basename()
			var key: String = "%d %s" % [track.get_instance_id(), model]
			if seen.has(key):
				continue
			seen[key] = true
			for step: int in int(track.round.long / ALONG):
				var place: Transform3D = track.place_at(step * ALONG)
				var spot: Vector2 = Vector2(place.origin.x, -place.origin.z)
				var vehicle: GroundShapes.Shape = null
				for gate: String in _taken:
					var nose: Vector3 = _stands[gate]
					if spot.distance_squared_to(Vector2(nose.x, nose.y) + Vector2(sin(nose.z), cos(nose.z)) * MIDDLE) > NEAR * NEAR:
						continue
					if vehicle == null:
						vehicle = GroundShapes.box(model, place, _sizes[model], ROOM)
					var words: String = GroundShapes.touch([vehicle] as Array[GroundShapes.Shape], planes[gate] as Array[GroundShapes.Shape])
					if words != "":
						faults[words] = "%s, %.0f, %.0f" % [words, spot.x, spot.y]
	view.free()
	check(seen.size() > 10, "only %d vehicles were looked at" % seen.size())
	check(faults.is_empty(), "%d vehicles pass too close: %s" % [faults.size(), "; ".join(faults.values().slice(0, 8))])


## The way out of a stand by one of its sides, to wherever that leads.
func _way_out(gate: String, side: int) -> TaxiPath:
	for end: String in _ops.runways:
		for choice: OpsModule.Choice in _ops.ways_out(gate, end, 0):
			if choice.side == side:
				return TaxiPath.leaving(_ops.net, _ops.rules, gate, side, choice.way, _ops.net.queues[end].headings[0])
	return null


func _bridges_at_rest() -> Dictionary[String, Array]:
	var view: JetBridgeView = JetBridgeView.new()
	var walkways: Dictionary[String, GroundShapes.Shape] = GroundShapes.walkways(_errors)
	var out: Dictionary[String, Array] = {}
	for gate: String in walkways:
		var shapes: Array[GroundShapes.Shape] = GroundShapes.bridge(gate, view.get_node("Bridge" + gate) as Node3D, _sizes)
		shapes.append(walkways[gate])
		out[gate] = shapes
	view.free()
	return out


## Notes the first thing of each kind that is in the way of an aircraft. `gone`: gates that are empty then, besides its own.
func _look(gate: String, where: String, plane: Array[GroundShapes.Shape], roofs: RoofMap, bridges: Dictionary[String, Array],
		planes: Dictionary[String, Array], gone: PackedStringArray, faults: Dictionary[String, String]) -> void:
	var around: Rect2 = GroundShapes.around(plane)
	for other: String in bridges:
		# a bridge that never moves stands at the door of its own aircraft
		if other == gate and _taken[gate] != "":
			continue
		var words: String = _touch_near(plane, around, bridges[other] as Array[GroundShapes.Shape])
		if words != "":
			faults.get_or_add(gate + " bridge", "%s %s" % [words, where])
	for other: String in planes:
		if not gone.has(other):
			var words: String = _touch_near(plane, around, planes[other] as Array[GroundShapes.Shape])
			if words != "":
				faults.get_or_add(gate + " aircraft", "%s %s" % [words, where])
	for shape: GroundShapes.Shape in plane:
		for column: int in int(shape.around.size.x / GRID) + 1:
			for row: int in int(shape.around.size.y / GRID) + 1:
				var spot: Vector2 = shape.around.position + Vector2(column, row) * GRID
				if roofs.height_at(spot.x, spot.y) > LOW and Geometry2D.is_point_in_polygon(spot, shape.points):
					faults.get_or_add(gate + " building", "%s is in a building at %.0f, %.0f %s" % [shape.name, spot.x, spot.y, where])
					return


static func _touch_near(plane: Array[GroundShapes.Shape], around: Rect2, others: Array[GroundShapes.Shape]) -> String:
	for other: GroundShapes.Shape in others:
		if around.intersects(other.around):
			for shape: GroundShapes.Shape in plane:
				if shape.touches(other):
					return "%s and %s" % [shape.name, other.name]
	return ""
