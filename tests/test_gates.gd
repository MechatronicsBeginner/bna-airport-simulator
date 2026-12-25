extends TestCase
## Whole turnarounds with the real timetable and the real ways: every job is done in time, and no vehicle touches another one, a jet bridge or an
## aircraft, while flights come and go at all gates.

const GiveWayTest: GDScript = preload("res://tests/test_give_way.gd")
const MINUTES: int = 80
const STEP: float = 1.0
## Metres that two outlines may share before it counts as a touch: they are boxes around things with round corners.
const SLACK: float = 0.06
## What stands on the ground below an aircraft while it is served, as front, rear and half width counted from the nose wheel, and its middle to the
## side: both engines and the legs of the main wheels.
const BELOW: Array[Vector4] = [
	Vector4(-10.2, -17.4, 1.15, 5.15), Vector4(-10.2, -17.4, 1.15, -5.15), Vector4(-15.0, -16.2, 0.75, 2.85), Vector4(-15.0, -16.2, 0.75, -2.85),
]
const BAR: String = "towbar"


## The outline of one thing on the ground.
class Box:
	extends RefCounted
	var name: String
	## What belongs together may touch: the carts of a train, the tug and its bar.
	var group: String
	var middle: Vector2
	var way: Vector2
	var long: float
	var wide: float
	var moves: bool
	## The body of an aircraft is so high above the ground that the bar of the tug fits below it, and the tug itself does not.
	var is_body: bool = false
	var is_bar: bool = false

	func _init(p_name: String, p_group: String, place: Transform3D, size: Vector3) -> void:
		name = p_name
		group = p_group
		way = Vector2(-place.basis.z.x, place.basis.z.z).normalized()
		middle = Vector2(place.origin.x, -place.origin.z) + way * (size.x - size.y) / 2.0
		long = (size.x + size.y) / 2.0
		wide = size.z

	## How many metres it would have to move aside.
	func shares(other: Box) -> float:
		var off: Vector2 = other.middle - middle
		if off.length_squared() > (long + wide + other.long + other.wide) ** 2:
			return 0.0
		var least: float = INF
		for axis: Vector2 in [way, way.orthogonal(), other.way, other.way.orthogonal()]:
			var reach: float = long * absf(way.dot(axis)) + wide * absf(way.orthogonal().dot(axis)) + other.long * absf(other.way.dot(axis)) \
					+ other.wide * absf(other.way.orthogonal().dot(axis))
			least = minf(least, reach - absf(off.dot(axis)))
		return maxf(least, 0.0)


var _sizes: Dictionary[String, Vector3] = {}


func test_turnarounds() -> void:
	var errors: PackedStringArray = []
	_read_sizes(errors)
	var sim: Sim = Sim.new(5)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, errors)
	var ops: OpsModule = OpsModule.new(flights, errors)
	sim.add_module(flights)
	sim.add_module(ops)
	equal("\n".join(errors), "", "the airport")
	sim.start()
	var pose: GroundPose = GroundPose.new(ops.net, flights.ground, flights.types)
	var stage: Stage = Stage.new(pose, Turnaround.new(pose, errors))
	var service: GateService = GateService.new()
	var bridges: JetBridgeView = JetBridgeView.new()
	var touches: Dictionary[String, String] = {}
	var late: Dictionary[String, String] = {}
	var served: Dictionary[String, bool] = {}
	for step: int in roundi(MINUTES * 60.0 / STEP):
		var now: float = step * STEP
		sim.run_until(int(now * 1000.0))
		var after: Snapshot = sim.snapshot()
		var works: Dictionary[String, GateWork] = stage.works(after, now * 1000.0)
		for visit: Visit in (after.parts[&"ops"] as OpsPicture).visits:
			if visit.phase == Visit.Phase.PARKED and not late.has(visit.gate) and works.has(visit.gate):
				served[visit.gate] = true
				_check_times(service.gates[visit.gate], works[visit.gate], visit.ready_at / 1000.0, late)
		bridges.show_work(works, now)
		_look_at(service, bridges, works, _planes(after, now * 1000.0, works), now, touches)
	bridges.free()
	print("        %d gates served, %d kinds of touches" % [served.size(), touches.size()])
	check(served.size() >= 20, "only %d gates were served" % served.size())
	check(late.is_empty(), "too little time: " + "; ".join(late.values().slice(0, 8)))
	check(touches.is_empty(), "%d touches: %s" % [touches.size(), "; ".join(touches.values().slice(0, 12))])


## Everybody has to be there before the work ends, and at home again before the push.
func _check_times(gate: GateService.Gate, work: GateWork, ready: float, late: Dictionary[String, String]) -> void:
	for way: GateService.Way in gate.ways:
		if not work.jobs.has(way.job):
			continue
		var time: Vector2 = work.jobs[way.job]
		var comes: float = time.x + GateService.takes(way.comes)
		if way.job == GateService.TUG:
			if comes > ready:
				late[gate.name + way.job] = "%s: the tug is hooked on %.0f s after the aircraft is ready" % [gate.name, comes - ready]
			continue
		if comes > time.y:
			late[gate.name + way.job + " comes"] = "%s: %s arrives %.0f s after its work" % [gate.name, way.job, comes - time.y]
		var home: float = time.y + GateService.takes(way.goes)
		if home > ready:
			late[gate.name + way.job + " goes"] = "%s: %s is home %.0f s after the aircraft is ready" % [gate.name, way.job, home - ready]
	if work.jobs.has("bridge") and work.jobs["bridge"].y + JetBridgeView.TAKES > ready:
		late[gate.name + "bridge"] = "%s: the bridge is still there" % gate.name


## The outlines of all aircraft that stand at a gate or move: whole ones while they move, only what stands on the ground while they are served.
func _planes(after: Snapshot, moment: float, works: Dictionary[String, GateWork]) -> Array[Box]:
	var out: Array[Box] = []
	for visit: Visit in (after.parts[&"ops"] as OpsPicture).visits:
		if visit.phase == Visit.Phase.PARKED and works.has(visit.gate):
			var nose: Vector3 = works[visit.gate].nose
			for part: Vector4 in BELOW:
				out.append(_plane_part(visit, nose, part, false))
	for nose: Vector3 in GiveWayTest.noses(after, moment):
		for index: int in GiveWay.PARTS.size():
			var part: Vector3 = GiveWay.PARTS[index]
			var box: Box = _plane_part(null, nose, Vector4(part.y, part.x, part.z, 0.0), true)
			box.is_body = index == 0
			out.append(box)
	return out


func _plane_part(visit: Visit, nose: Vector3, part: Vector4, moves: bool) -> Box:
	var ahead: Vector3 = Vector3(sin(nose.z), 0.0, -cos(nose.z))
	var right: Vector3 = Vector3(cos(nose.z), 0.0, sin(nose.z))
	var middle: Vector3 = Vector3(nose.x, 0.0, -nose.y) + ahead * (part.x + part.y) / 2.0 + right * part.w
	var half: float = (part.x - part.y) / 2.0
	var box: Box = Box.new("aircraft" if visit == null else "aircraft at " + visit.gate, "aircraft", Transform3D(Basis.looking_at(ahead), middle),
			Vector3(half, half, part.z))
	box.moves = moves
	return box


func _look_at(service: GateService, bridges: JetBridgeView, works: Dictionary[String, GateWork], planes: Array[Box], now: float,
		touches: Dictionary[String, String]) -> void:
	var all: Array[Box] = planes
	for key: String in service.gates:
		var gate: GateService.Gate = service.gates[key]
		var work: GateWork = works.get(key)
		for way: GateService.Way in gate.ways:
			var spot: GateService.Spot = service.spot_of(gate, way, work, now)
			var group: String = key + " " + way.job
			for unit: int in way.units.size():
				var place: Transform3D
				if spot.way == null:
					place = GateService.hooked(work, GateService.TUG_AHEAD if unit == 0 else GateService.BAR_AHEAD)
				elif way.job == GateService.TUG and gate.homes.has(spot.way):
					place = GateService.going_home(work, spot.way, unit, spot.metres)
				else:
					place = spot.way.place(unit, spot.metres)
				var model: String = way.units[unit].model
				var box: Box = Box.new(key + " " + model, group, place, _sizes[model])
				box.moves = spot.moves
				box.is_bar = model == BAR
				all.append(box)
		if bridges._bridges.has(key):
			var bridge: JetBridgeView.Bridge = bridges._bridges[key]
			var hub: Vector3 = (bridge.cab.drawing.get_parent() as Node3D).position
			for part: JetBridgeView.Part in [bridge.carriage, bridge.stairs]:
				var place: Transform3D = part.drawing.transform.translated(hub)
				var box: Box = Box.new(key + " " + part.drawing.name, key + " bridge", place, _sizes[String(part.drawing.name)])
				box.moves = bridge.share > 0.0 and bridge.share < 1.0
				all.append(box)
	for box: Box in all:
		if not box.moves:
			continue
		for other: Box in all:
			if box.group == other.group or touches.has(box.name + other.name) or touches.has(other.name + box.name):
				continue
			if (box.is_bar and other.is_body) or (box.is_body and other.is_bar):
				continue
			var shared: float = box.shares(other)
			if shared > SLACK:
				touches[box.name + other.name] = "%s and %s at %.0f s by %.2f m (%.0f, %.0f)" % [box.name, other.name, now, shared, box.middle.x, box.middle.y]


## How far each model reaches ahead, back and to the side.
func _read_sizes(errors: PackedStringArray) -> void:
	var columns: Array[Tables.Column] = [Tables.text("model")]
	for reach: String in ["front", "back", "left", "right", "up"]:
		columns.append(Tables.number(reach, "m", -20.0, 50.0))
	for row: Dictionary in Tables.load_table("res://assets/kit/sizes.tsv", columns, errors):
		_sizes[str(row["model"])] = Vector3(float(row["front"]), float(row["back"]), maxf(float(row["left"]), float(row["right"])))
