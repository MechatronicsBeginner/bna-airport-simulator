extends TestCase
## How an aircraft is drawn: with all its parts near the camera, and in one simple shape far away.

const FOLDER: String = "res://assets/aircraft/b738"
## Metres between the outlines of both. What moves most when parts are simplified is an edge, never the length or the span.
const CLOSE: float = 0.08
## The parts that reach furthest in any direction.
const OUTERMOST: Array[String] = ["body", "wing_l", "wing_r", "winglet_l", "winglet_r", "fin", "rudder", "stab_l", "stab_r", "wheel_main_l"]


func test_the_simple_shape_is_as_large_as_the_aircraft() -> void:
	var type: AircraftType = _type()
	var view: AircraftView = AircraftView.create(FOLDER)
	view.show_state(_standing(type), 0.0, 0.0)
	var simple: Mesh = load(FOLDER + "/b738_far.res")
	equal(simple.get_surface_count(), AircraftMaterials.FAR.size(), "surfaces, run tools/hangar/far.gd again")
	for index: int in AircraftMaterials.FAR.size():
		equal((simple as ArrayMesh).surface_get_name(index), AircraftMaterials.FAR[index], "surface %d" % index)
	var full: AABB = AABB()
	for each: String in OUTERMOST:
		var part: MeshInstance3D = view.part(StringName(each)) as MeshInstance3D
		var place: Transform3D = part.transform
		var above: Node3D = part.get_parent() as Node3D
		while above != view:
			place = above.transform * place
			above = above.get_parent() as Node3D
		full = place * part.get_aabb() if full.size == Vector3.ZERO else full.merge(place * part.get_aabb())
	var box: AABB = simple.get_aabb()
	for axis: int in 3:
		# the box around a wheel that has been turned is larger than the wheel, so the lower edge is not exact
		near(box.position[axis], full.position[axis], CLOSE if axis != 1 else 0.35, "first edge along axis %d" % axis)
		near(box.end[axis], full.end[axis], CLOSE, "last edge along axis %d" % axis)
	view.free()


func test_parts_catch_up_when_an_aircraft_comes_near_again() -> void:
	var type: AircraftType = _type()
	var before: AircraftState = _standing(type)
	var later: AircraftState = _standing(type)
	later.east = 40.0
	later.flaps = 1.0
	later.steering = 0.4
	later.stabilizer = -0.05
	later.rudder = 0.2
	later.leg_strut[0] = before.leg_strut[0] * 0.8
	later.wheel_angle = [2.0, 2.0, 5.0]
	var always_near: AircraftView = AircraftView.create(FOLDER)
	var been_away: AircraftView = AircraftView.create(FOLDER)
	for view: AircraftView in [always_near, been_away]:
		view.show_state(before, 0.0, 0.0)
	check(been_away.can_be_far(), "an aircraft that stands may be drawn in its simple shape")
	been_away.be_far(true)
	for view: AircraftView in [always_near, been_away]:
		view.show_state(later, 0.0, 0.0)
	check(been_away.position.is_equal_approx(always_near.position), "the simple shape moves along")
	been_away.be_far(false)
	for part: StringName in always_near._parts:
		var one: Transform3D = (always_near.part(part) as Node3D).transform
		var other: Transform3D = (been_away.part(part) as Node3D).transform
		check(one.is_equal_approx(other), "%s stands elsewhere after it was far away" % part)
	later.flaps = 15.0
	been_away.show_state(later, 0.0, 0.0)
	check(not been_away.can_be_far(), "with its flaps out an aircraft keeps all its parts")
	always_near.free()
	been_away.free()


func _type() -> AircraftType:
	var errors: PackedStringArray = []
	var type: AircraftType = AircraftType.load_type("b738", errors)
	equal("\n".join(errors), "", "the table of the aircraft")
	return type


func _standing(type: AircraftType) -> AircraftState:
	var state: AircraftState = AircraftState.new()
	state.type_id = "b738"
	state.height = type.cg_height
	state.face(0.0, type.parked_pitch)
	state.gear = 1.0
	state.wing_bend_left = type.wing_bend(0.0)
	state.wing_bend_right = state.wing_bend_left
	for i: int in 3:
		var pressed: PackedFloat64Array = type.parked_leg(i == 2)
		state.leg_strut[i] = pressed[0]
		state.leg_tyre[i] = pressed[1]
	return state
