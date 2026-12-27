extends SceneTree
## Measures the door that a jet bridge comes to, on an aircraft as it stands at its gate: tools/ground/build_buildings.py puts the bridges there,
## tools/workshop/models/jet_bridge.py shapes their hoods, and the game drives them to it. Run it after every change of the body or its doors.
## usage: godot --headless --path . --script res://tools/hangar/measure_doors.gd -- b738

const DOOR: String = "entry_front"
## The open door stands against the body in front of its doorway. So the middle of a hood, which goes around both, lies this far ahead of the
## doorway's middle, metres.
const HOOD_AHEAD: float = 0.38
## The skin's direction is taken over this many metres on either side of the hood's middle.
const NEAR: float = 0.2


func _init() -> void:
	var type_id: String = OS.get_cmdline_user_args()[0]
	var errors: PackedStringArray = []
	var type: AircraftType = AircraftType.load_type(type_id, errors)
	var view: AircraftView = AircraftView.create("res://assets/aircraft/" + type_id)
	var state: AircraftState = AircraftState.new()
	state.type_id = type_id
	state.height = type.cg_height
	state.face(0.0, type.parked_pitch)
	state.gear = 1.0
	for leg: int in 3:
		var pressed: PackedFloat64Array = type.parked_leg(leg == 2)
		state.leg_strut[leg] = pressed[0]
		state.leg_tyre[leg] = pressed[1]
	view.show_state(state, 0.0)
	# everything counts from the ground below the nose wheel: x to the right, y up, z back
	var wheel: float = _place(view.part(&"wheel_nose"), view).origin.z
	var pose: Transform3D = view.transform
	pose.origin.z -= wheel
	var body: MeshInstance3D = view.part(&"body") as MeshInstance3D
	var skin: PackedVector3Array = _skin(body, _place(body, view), wheel)
	var edges: Array = view.opening(DOOR)
	var front: Vector3 = pose * Vector3(0.0, float(edges[1]), float(edges[0]))
	var rear: Vector3 = pose * Vector3(0.0, float(edges[1]), float(edges[2]))
	var side: float = float(edges[5])
	var sill: float = (front.y + rear.y) / 2.0
	var middle: float = (front.z + rear.z) / 2.0
	var hood: float = middle - HOOD_AHEAD
	var turn: float = atan((_out(skin, side, sill, hood + NEAR) - _out(skin, side, sill, hood - NEAR)) / (2.0 * NEAR))
	var row: PackedStringArray = [DOOR]
	for number: float in [middle, sill, hood, _out(skin, side, sill, hood), rad_to_deg(turn), rad_to_deg(type.parked_pitch), pose.origin.y, pose.origin.z]:
		row.append("%.3f" % number)
	var lines: PackedStringArray = [
		"# The door of the parked aircraft that a jet bridge comes to. Everything counts from the ground below the middle of the nose wheel: how",
		"# far back the doorway's middle lies and how high its sill, how far back the middle of the bridge's hood touches the skin, how far from the",
		"# aircraft's middle line that is, and how far the skin there turns in towards the nose. Then how the model of the aircraft stands: its pitch, and",
		"# its zero point's height and way back. Made by tools/hangar/measure_doors.gd; do not edit.",
		"door\tback [m]\tsill [m]\thood_back [m]\thood_aside [m]\tturn [deg]\tpitch [deg]\tzero_up [m]\tzero_back [m]",
		"\t".join(row),
	]
	var file: FileAccess = FileAccess.open("res://data/aircraft_doors/%s.tsv" % type_id, FileAccess.WRITE)
	file.store_string("\n".join(lines) + "\n")
	file.close()
	print("\t".join(row))
	view.free()
	quit()


func _place(part: Node3D, view: Node3D) -> Transform3D:
	var place: Transform3D = part.transform
	var above: Node3D = part.get_parent() as Node3D
	while above != view:
		place = above.transform * place
		above = above.get_parent() as Node3D
	return view.transform * place


## The corners of the skin's triangles.
func _skin(body: MeshInstance3D, place: Transform3D, wheel: float) -> PackedVector3Array:
	var out: PackedVector3Array = []
	for surface: int in body.mesh.get_surface_count():
		if body.mesh.surface_get_material(surface).resource_name != "body":
			continue
		var arrays: Array = body.mesh.surface_get_arrays(surface)
		var points: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		for corner: int in (arrays[Mesh.ARRAY_INDEX] as PackedInt32Array):
			out.append(place * points[corner] - Vector3(0.0, 0.0, wheel))
	return out


## How far the skin stands out on one side, 1 right and -1 left, at this height and so far behind the nose wheel.
func _out(skin: PackedVector3Array, side: float, height: float, back: float) -> float:
	var from: Vector3 = Vector3(side * 10.0, height, back)
	var found: float = 0.0
	for index: int in range(0, skin.size(), 3):
		var hit: Variant = Geometry3D.segment_intersects_triangle(from, Vector3(0.0, height, back), skin[index], skin[index + 1], skin[index + 2])
		if hit is Vector3:
			found = maxf(found, absf((hit as Vector3).x))
	return found
