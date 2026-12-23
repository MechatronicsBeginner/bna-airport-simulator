extends TestCase
## The map tables must match what is published about BNA, not only load.

const FOOT: float = 0.3048
const ACRE: float = 4046.8564224
## Published lengths in feet and true headings in degrees (FAA data through AirNav, December 2026).
const RUNWAYS: Dictionary[String, Array] = {"13": [11030, 133.0], "2C": [8001, 18.0], "2R": [8001, 18.0], "2L": [7704, 18.0]}
const ROAD_KINDS: PackedStringArray = ["motorway", "trunk", "primary", "secondary", "tertiary", "residential", "unclassified", "service", "other", "rail"]


func _layer(name: String) -> Array[AirportMap.Shape]:
	var errors: PackedStringArray = []
	var shapes: Array[AirportMap.Shape] = AirportMap.load_layer(name, errors)
	for error: String in errors:
		check(false, error)
	return shapes


func _length(points: PackedVector2Array) -> float:
	var total: float = 0.0
	for i: int in range(1, points.size()):
		total += points[i - 1].distance_to(points[i])
	return total


func _center(points: PackedVector2Array) -> Vector2:
	var box := Rect2(points[0], Vector2.ZERO)
	for point: Vector2 in points:
		box = box.expand(point)
	return box.get_center()


func test_runways_match_the_published_figures() -> void:
	var errors: PackedStringArray = []
	var ends: Dictionary[String, AirportMap.RunwayEnd] = {}
	for end: AirportMap.RunwayEnd in AirportMap.load_runway_ends(errors):
		ends[end.name] = end
	equal(errors, PackedStringArray(), "errors")
	equal(ends.size(), 8, "runway ends")
	if ends.size() != 8:
		return
	for name: String in RUNWAYS:
		var a: AirportMap.RunwayEnd = ends[name]
		var b: AirportMap.RunwayEnd = ends[a.opposite]
		equal(b.opposite, name, "the other end of " + a.opposite)
		var length: float = sqrt((b.east - a.east) ** 2 + (b.north - a.north) ** 2)
		near(length / FOOT, RUNWAYS[name][0], 4.0, "length of %s in feet" % name)
		near(rad_to_deg(a.heading), RUNWAYS[name][1], 0.5, "true heading of %s" % name)
		near(rad_to_deg(b.heading - a.heading), 180.0, 0.01, "heading of the opposite of %s" % name)
		for end: AirportMap.RunwayEnd in [a, b]:
			near(end.width, 150.0 * FOOT, 0.01, "width of " + end.name)
			check(end.landing_distance <= length - end.displaced + 0.6, "%s lands on more runway than there is" % end.name)
			check(end.takeoff_run <= length + 0.6, "%s takes off on more runway than there is" % end.name)
	near(ends["2L"].elevation / FOOT, 598.7, 0.05, "elevation of 2L in feet")
	near(ends["13"].displaced / FOOT, 801.0, 0.05, "displaced threshold of 13 in feet")
	near(ends["31"].landing_distance / FOOT, 9487.0, 0.05, "landing distance of 31 in feet")


func test_shapes_are_clean() -> void:
	for layer: String in AirportMap.LAYERS:
		var is_line: bool = layer in ["taxiways", "roads"]
		var ids: Dictionary[String, bool] = {}
		for shape: AirportMap.Shape in _layer(layer):
			var label: String = "%s %s" % [layer, shape.id]
			check(shape.id != "" and not ids.has(shape.id), label + ": the id is empty or used twice")
			ids[shape.id] = true
			check(shape.points.size() >= (2 if is_line else 3), label + ": too few points")
			var rings: Array[PackedVector2Array] = [shape.points]
			rings.append_array(shape.holes)
			for ring: PackedVector2Array in rings:
				for i: int in ring.size():
					check(absf(ring[i].x) <= 4500.0 and absf(ring[i].y) <= 4500.0, label + ": outside the map")
					if i > 0 or not is_line:
						check(ring[i].distance_to(ring[i - 1]) > 0.005, label + ": repeats a point")
			if not is_line:
				check(AirportMap.signed_area(shape.points) > 0.5, label + ": the outline is clockwise or has no area")
				for hole: PackedVector2Array in shape.holes:
					check(AirportMap.signed_area(hole) < 0.0, label + ": a hole is counter-clockwise")


func test_pavement_is_complete() -> void:
	var total: float = 0.0
	var names: Dictionary[String, bool] = {}
	var bridges: int = 0
	for taxiway: AirportMap.Shape in _layer("taxiways"):
		total += _length(taxiway.points)
		names[taxiway.name] = true
		bridges += 1 if taxiway.level > 0 else 0
		within(taxiway.width, 15.0, 25.0, "width of taxiway " + taxiway.id)
	near(total / 1000.0, 47.2, 0.2, "kilometres of taxiway")
	equal(names.size(), 66, "taxiway names, with one for the unnamed")
	equal(bridges, 3, "taxiway bridges")
	var area: float = 0.0
	for apron: AirportMap.Shape in _layer("aprons"):
		area += AirportMap.signed_area(apron.points)
	near(area, 767170.0, 2000.0, "square metres of apron")
	var boundary: Array[AirportMap.Shape] = _layer("boundary")
	equal(boundary.size(), 1, "airport boundaries")
	if boundary.size() == 1:
		near(AirportMap.signed_area(boundary[0].points) / ACRE, 2325.0, 5.0, "acres inside the boundary")


func test_gates_stand_where_aircraft_park() -> void:
	var errors: PackedStringArray = []
	var gates: Array[AirportMap.Gate] = AirportMap.load_gates(errors)
	equal(errors, PackedStringArray(), "errors")
	equal(gates.size(), 51, "gates")
	var names: Dictionary[String, bool] = {}
	for gate: AirportMap.Gate in gates:
		check(not names.has(gate.name), "gate %s appears twice" % gate.name)
		names[gate.name] = true
		check(gate.name.begins_with(gate.concourse) and gate.concourse in ["A", "B", "C", "D"], "concourse of " + gate.name)
		check(Rect2(450, 60, 650, 1200).has_point(Vector2(gate.east, gate.north)), "gate %s is far from the terminal" % gate.name)


func test_buildings_have_believable_heights() -> void:
	var measured: int = 0
	var tallest: float = 0.0
	var terminal: AirportMap.Shape = null
	var buildings: Array[AirportMap.Shape] = _layer("buildings")
	within(buildings.size(), 6300, 6384, "buildings")
	for building: AirportMap.Shape in buildings:
		within(building.height, 2.0, 70.0, "height of " + building.id)
		measured += 1 if building.height_known else 0
		tallest = maxf(tallest, building.height)
		if building.name == "Nashville International Airport Terminal":
			terminal = building
	within(measured, 5900, 6085, "buildings with a measured height")
	near(tallest, 64.6, 0.05, "the airport hotel, the tallest building")
	check(terminal != null, "the terminal is missing")
	if terminal != null:
		near(AirportMap.signed_area(terminal.points), 50757.0, 300.0, "square metres of terminal")
		near(terminal.height, 14.9, 0.05, "terminal height")
		check(_center(terminal.points).distance_to(Vector2(782, 716)) < 150.0, "the terminal is in the wrong place")


func test_roads_and_water() -> void:
	var length: Dictionary[String, float] = {}
	for road: AirportMap.Shape in _layer("roads"):
		check(road.kind in ROAD_KINDS, "road %s has the unknown kind %s" % [road.id, road.kind])
		within(road.width, 2.5, 20.0, "width of road " + road.id)
		length[road.kind] = length.get(road.kind, 0.0) + _length(road.points)
	check(length.get("motorway", 0.0) > 10000.0, "Interstate 40 is missing")
	check(length.get("service", 0.0) > 50000.0, "the airport's service roads are missing")
	var water: Array[AirportMap.Shape] = _layer("water")
	check(water.size() >= 5, "only %d lakes and rivers" % water.size())
