extends TestCase
## Every jet bridge as it is drawn: its hood lies on the aircraft's skin, nothing of it ever touches another bridge or an aircraft, its wheels
## roll the way they look, it warns everybody before it moves, and the aircraft's door only opens under the hood.

const TYPE: String = "b738"
## Moments of a drive that are looked at.
const MOMENTS: int = 9
## Metres. The pads of the hood are soft, so they may be pressed in, but daylight must not show.
const GAP_MOST: float = 0.05
const PRESSED_MOST: float = 0.25
## Where the hood meets the skin: metres above its floor, and how high and deep the piece of its padded edge is that counts there.
const HEIGHTS: Array[float] = [0.3, 0.8, 1.3, 1.7, 1.98]
const BAND: float = 0.10
const PAD: float = 0.16
## The body is narrower at the height of the door than below it, so its own aircraft counts as this much slimmer on each side for a cab.
const SLIM: float = 0.45

var _errors: PackedStringArray = []
var _steps: BridgeSteps = BridgeSteps.new(_errors)
var _sizes: Dictionary[String, Vector4] = GroundShapes.sizes(_errors)
var _stands: Dictionary[String, Vector3] = GroundShapes.stands(_errors)


func test_no_bridge_touches_another_one_or_an_aircraft() -> void:
	var view: JetBridgeView = JetBridgeView.new()
	var walkways: Dictionary[String, GroundShapes.Shape] = GroundShapes.walkways(_errors)
	var taken: Dictionary[String, String] = GroundShapes.taken(OpsModule.new(FlightModule.at_airport(_errors), _errors).airlines, _errors)
	equal("\n".join(_errors), "", "the tables")
	# every bridge at some moments of its drive, and the ground that it needs in all of them
	var drives: Dictionary[String, Array] = {}
	var reaches: Dictionary[String, Rect2] = {}
	for gate: String in walkways:
		var moments: Array = []
		for shapes: Array[GroundShapes.Shape] in _moments_of(view, gate):
			shapes.append(walkways[gate])
			moments.append(shapes)
			reaches[gate] = reaches.get(gate, shapes[0].around).merge(GroundShapes.around(shapes))
		drives[gate] = moments
	var touches: PackedStringArray = []
	var gates: Array[String] = drives.keys()
	var pairs: int = 0
	for index: int in gates.size():
		for other: String in gates.slice(index + 1):
			if reaches[gates[index]].intersects(reaches[other]):
				pairs += 1
				var words: String = _first_touch(drives[gates[index]], drives[other])
				if words != "":
					touches.append(words)
	for gate: String in taken:
		var plane: Array[GroundShapes.Shape] = GroundShapes.aircraft(gate, _stands[gate])
		var slim: Array[GroundShapes.Shape] = GroundShapes.aircraft(gate, _stands[gate], SLIM)
		for other: String in gates:
			if reaches[other].intersects(GroundShapes.around(plane)):
				var words: String = _first_touch(_without_hood(drives[other]), [slim]) if other == gate else _first_touch(drives[other], [plane])
				if words != "":
					touches.append(words)
	print("        %d bridges, %d pairs side by side, %d gates with aircraft" % [gates.size(), pairs, taken.size()])
	check(gates.size() == 50, "only %d bridges were looked at" % gates.size())
	check(touches.is_empty(), "%d touches: %s" % [touches.size(), "; ".join(touches.slice(0, 10))])
	view.free()


func test_hoods_lie_on_the_skin() -> void:
	var type: AircraftType = AircraftType.load_type(TYPE, _errors)
	var ground: GroundMap = GroundMap.at_airport(AirportMap.load_runway_ends(_errors), _errors)
	equal("\n".join(_errors), "", "the tables")
	var plane: AircraftView = AircraftView.create("res://assets/aircraft/" + TYPE)
	var state: AircraftState = AircraftState.new()
	state.type_id = TYPE
	state.gear = 1.0
	var view: JetBridgeView = JetBridgeView.new()
	var pads: Array[PackedVector3Array] = _pads_of_hood()
	# the point of each pad that comes first to the skin, found at the first gate
	var edge: PackedVector3Array = []
	var skin: PackedVector3Array = []
	var worst: float = -INF
	var deepest: float = INF
	var aslant: float = 0.0
	var faults: PackedStringArray = []
	for gate: String in _stands:
		type.stand(state, _stands[gate].x, _stands[gate].y, _stands[gate].z, ground.height_at)
		plane.show_state(state, 0.0)
		if skin.is_empty():
			skin = _skin_near_the_door(plane)
		if view._bridges.has(gate):
			view._arrange(view._bridges[gate], _steps.takes)
		var bridge: Node3D = view.get_node("Bridge" + gate) as Node3D
		var cab: Node3D = bridge.get_node("bridge_cab") as Node3D
		var hood: Transform3D = plane.transform.affine_inverse() * bridge.transform * cab.transform * (cab.get_node("bridge_hood") as Node3D).transform
		aslant = maxf(aslant, rad_to_deg((hood.basis.y).angle_to(Vector3.UP)))
		var way: Vector3 = -hood.basis.z.normalized()
		if edge.is_empty():
			for pad: PackedVector3Array in pads:
				var first: Vector3 = pad[0]
				for spot: Vector3 in pad:
					if _to_skin(hood * spot, way, skin) < _to_skin(hood * first, way, skin):
						first = spot
				edge.append(first)
		for spot: Vector3 in edge:
			var from: Vector3 = hood * spot
			var gap: float = _to_skin(from, way, skin)
			worst = maxf(worst, gap)
			deepest = minf(deepest, gap)
			if (gap > GAP_MOST or gap < -PRESSED_MOST) and faults.size() < 6:
				faults.append("%s: %.2f m at %.1f m above the floor" % [gate, gap, spot.y])
	print("        the hoods' pads are pressed in by %.0f to %.0f mm" % [-worst * 1000.0, -deepest * 1000.0])
	check(edge.size() == HEIGHTS.size() * 2, "the hood has no edge at some height")
	check(aslant < 3.0, "a hood leans %.1f degrees against the aircraft" % aslant)
	check(faults.is_empty(), "; ".join(faults))
	view.free()
	plane.free()


func test_wheels_roll_the_way_they_look() -> void:
	var view: JetBridgeView = JetBridgeView.new()
	var faults: PackedStringArray = []
	var farthest: float = 0.0
	for gate: String in view._bridges:
		var bridge: JetBridgeView.Bridge = view._bridges[gate]
		var before: Transform3D
		var spokes: Array[float] = [0.0, 0.0]
		var hubs: Array[Vector3] = [Vector3.ZERO, Vector3.ZERO]
		var gone: float = 0.0
		for quarter: int in int(_steps.takes * 4.0) + 1:
			view._arrange(bridge, quarter / 4.0)
			var axle: Transform3D = bridge.bogie.drawing.transform
			var moved: Vector3 = (axle.origin - before.origin) * Vector3(1.0, 0.0, 1.0)
			for side: int in 2:
				var wheel: Transform3D = bridge.wheels[side].drawing.transform
				# where the rubber that was on top is now, seen from the right
				var top: Vector3 = axle.basis.inverse() * wheel.basis * Vector3.UP
				var spoke: float = atan2(-top.z, top.y)
				if quarter > 0:
					var rolled: float = angle_difference(spokes[side], spoke) * JetBridgeView.WHEEL
					var way: Vector3 = wheel.origin - hubs[side]
					var along: float = way.dot(-before.basis.z.lerp(axle.basis.z, 0.5).normalized())
					if absf(rolled - along) > 0.02:
						faults.append("%s: a wheel rolls %.3f m and moves %.3f m" % [gate, rolled, along])
				spokes[side] = spoke
				hubs[side] = wheel.origin
			if quarter > 0 and moved.length() > 0.03:
				gone += moved.length()
				var aside: float = rad_to_deg(moved.angle_to(-axle.basis.z))
				if aside > 6.0:
					faults.append("%s: the axle looks %.0f degrees past its way" % [gate, aside])
			before = axle
		farthest = maxf(farthest, gone)
	check(farthest > 5.0, "no bridge drives")
	check(faults.is_empty(), "%d faults: %s" % [faults.size(), "; ".join(faults.slice(0, 6))])
	view.free()


func test_it_warns_before_it_moves_and_the_door_waits() -> void:
	var view: JetBridgeView = JetBridgeView.new()
	var gate: String = "C14"
	var work: GateWork = GateWork.new()
	work.gate = gate
	work.jobs = {"bridge": Vector2(20.0, 200.0)}
	var bridge: JetBridgeView.Bridge = view._bridges[gate]
	view.show_work({gate: work}, 0.0)
	var place: Vector3 = bridge.cab.drawing.position
	var warned: float = 0.0
	for tenth: int in 3000:
		var now: float = tenth / 10.0
		view.show_work({gate: work}, now)
		var moves: bool = bridge.cab.drawing.position.distance_to(place) > 0.0005
		place = bridge.cab.drawing.position
		var rings: bool = not view.ringing().is_empty()
		var beam: Variant = (bridge.cab.drawing as GeometryInstance3D).get_instance_shader_parameter("beacon")
		var lit: bool = beam != null and float(beam) >= 0.0 and bridge.glows[0].visible
		if rings != lit:
			failures.append("lamps and bell differ at %.1f s" % now)
			break
		if moves and (not rings or warned < 2.9):
			failures.append("it moves at %.1f s after a warning of %.1f s" % [now, warned])
			break
		warned = warned + 0.1 if rings else 0.0
		var clock: float = _steps.clock(work, now)
		if _steps.share(BridgeSteps.DOOR, clock) > 0.0 and _steps.share(BridgeSteps.HOOD, clock) < 1.0:
			failures.append("the door is open without the hood at %.1f s" % now)
			break
	check(bridge.clock == 0.0, "the bridge has not come back")
	view.free()


## The outlines of one bridge at some moments of its drive.
func _moments_of(view: JetBridgeView, gate: String) -> Array[Array]:
	var out: Array[Array] = []
	var drawing: Node3D = view.get_node("Bridge" + gate) as Node3D
	if not view._bridges.has(gate):
		return [GroundShapes.bridge(gate, drawing, _sizes)]
	for moment: int in MOMENTS:
		view._arrange(view._bridges[gate], _steps.takes if moment == MOMENTS - 1 else _drive_at(float(moment) / (MOMENTS - 2)))
		out.append(GroundShapes.bridge(gate, drawing, _sizes))
	return out


## The seconds of its work at which so much of its drive is done.
func _drive_at(share: float) -> float:
	var low: float = 0.0
	var high: float = _steps.takes
	for _i: int in 20:
		var middle: float = (low + high) / 2.0
		if _steps.share(BridgeSteps.DRIVE, middle) < share:
			low = middle
		else:
			high = middle
	return high


static func _without_hood(moments: Array) -> Array:
	return moments.map(func(shapes: Array[GroundShapes.Shape]) -> Array[GroundShapes.Shape]:
		return shapes.filter(func(shape: GroundShapes.Shape) -> bool: return not shape.name.begins_with("bridge_hood")))


static func _first_touch(some: Array, others: Array) -> String:
	for one: Array[GroundShapes.Shape] in some:
		for other: Array[GroundShapes.Shape] in others:
			var words: String = GroundShapes.touch(one, other)
			if words != "":
				return words
	return ""


## The corners of the hood's padded edge on both sides at some heights, from its own zero point.
func _pads_of_hood() -> Array[PackedVector3Array]:
	var points: PackedVector3Array = []
	var mesh: Mesh = KitModels.new().mesh("bridge_hood")
	for surface: int in mesh.get_surface_count():
		points.append_array(mesh.surface_get_arrays(surface)[Mesh.ARRAY_VERTEX] as PackedVector3Array)
	var middle: float = mesh.get_aabb().get_center().x
	var out: Array[PackedVector3Array] = []
	for height: float in HEIGHTS:
		for side: float in [-1.0, 1.0]:
			var here: PackedVector3Array = []
			var front: float = INF
			for point: Vector3 in points:
				if absf(point.y - height) < BAND and (point.x - middle) * side > 0.0:
					here.append(point)
					front = minf(front, point.z)
			var pad: PackedVector3Array = []
			for point: Vector3 in here:
				if point.z < front + PAD:
					pad.append(point)
			if not pad.is_empty():
				out.append(pad)
	return out


## The triangles of the body around its front left door, in the aircraft's own axes.
func _skin_near_the_door(plane: AircraftView) -> PackedVector3Array:
	var out: PackedVector3Array = []
	var body: MeshInstance3D = plane.part(&"body") as MeshInstance3D
	var place: Transform3D = body.transform
	var above: Node3D = body.get_parent() as Node3D
	while above != plane:
		place = above.transform * place
		above = above.get_parent() as Node3D
	var edges: Array = plane.opening("entry_front")
	var middle: Vector3 = place * Vector3(0.0, float(edges[1]) + 1.0, (float(edges[0]) + float(edges[2])) / 2.0)
	for surface: int in body.mesh.get_surface_count():
		if body.mesh.surface_get_material(surface).resource_name != "body":
			continue
		var arrays: Array = body.mesh.surface_get_arrays(surface)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var corners: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		for index: int in range(0, corners.size(), 3):
			var one: Vector3 = place * points[corners[index]]
			if one.x < 0.3 and absf(one.z - middle.z) < 1.9 and absf(one.y - middle.y) < 1.7:
				out.append_array([one, place * points[corners[index + 1]], place * points[corners[index + 2]]])
	return out


## Metres from a point to the skin straight ahead, less than 0 if the point is behind it.
static func _to_skin(from: Vector3, way: Vector3, skin: PackedVector3Array) -> float:
	var nearest: float = INF
	var start: Vector3 = from - way * 1.0
	var end: Vector3 = from + way * 1.0
	for index: int in range(0, skin.size(), 3):
		var hit: Variant = Geometry3D.segment_intersects_triangle(start, end, skin[index], skin[index + 1], skin[index + 2])
		if hit is Vector3:
			nearest = minf(nearest, (hit as Vector3).distance_to(start) - 1.0)
	return nearest
