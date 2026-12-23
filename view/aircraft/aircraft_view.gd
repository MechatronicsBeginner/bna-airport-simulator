class_name AircraftView
extends Node3D
## One aircraft on screen: its model, its paint and the parts that move.

const RIPPLE_TILES: Dictionary[String, Vector2] = {"body": Vector2(18.0, 6.0), "tail": Vector2(9.0, 9.0), "pod": Vector2(4.0, 5.0), "wing": Vector2(12.0, 12.0)}
## Turns a second above which the eye sees a disc instead of fan blades.
const BLUR_FROM: float = 2.5
## The outermost and innermost spoiler panels only rise on the ground, and further than the others.
const GROUND_PANELS: Array[int] = [1, 6]
const ALL_PANELS: int = 6
const GROUND_PANEL_WAY: float = 1.4
## The share of the light from the ground that reaches the belly of a standing aircraft, and the metres of height in which the rest comes.
const LIGHT_BELOW: float = 0.55
const LIGHT_HEIGHT: float = 10.0

var lights: AircraftLights

var _type: AircraftType
var _parts: Dictionary[StringName, Node3D] = {}
var _rest: Dictionary[StringName, Transform3D] = {}
var _joints: Dictionary = {}
## The centre of gravity in the model's own axes.
var _centre: Vector3
var _fan_turns: float = 0.0
var _painted: Array[ShaderMaterial] = []


## `folder` holds the model and its pictures, for example "res://assets/aircraft/b738".
static func create(folder: String) -> AircraftView:
	var view: AircraftView = AircraftView.new()
	var type: String = folder.get_file()
	var model: Node3D = (load(folder.path_join(type + ".glb")) as PackedScene).instantiate() as Node3D
	view.add_child(model)
	view._joints = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join(type + "_joints.json"))) as Dictionary
	var materials: Dictionary[String, Material] = AircraftMaterials.make(folder, view._joints.get("_well", {}) as Dictionary)
	for painted: String in AircraftMaterials.PAINTED:
		view._painted.append(materials[painted] as ShaderMaterial)
	for node: Node in model.find_children("*", "Node3D", true, false):
		view._parts[StringName(node.name)] = node as Node3D
		view._rest[StringName(node.name)] = (node as Node3D).transform
		var part: MeshInstance3D = node as MeshInstance3D
		if part != null:
			for surface: int in part.mesh.get_surface_count():
				var known: String = part.mesh.surface_get_material(surface).resource_name
				if materials.has(known):
					part.set_surface_override_material(surface, materials[known])
	var errors: PackedStringArray = []
	view._type = AircraftType.load_type(type, errors)
	assert(errors.is_empty(), "\n".join(errors))
	var wheels: Dictionary = view._joints["_wheels"] as Dictionary
	var main: Array = wheels["main"] as Array
	view._centre = Vector3(0.0, float(main[1]) + view._type.leg_hang(false), float(main[2]) - view._type.main_back())
	for wheel: String in wheels:
		var size: Dictionary = (view._joints["_tyres"] as Dictionary)[wheel] as Dictionary
		for node_name: String in ["wheel_nose"] if wheel == "nose" else ["wheel_main_l", "wheel_main_r"]:
			for value: String in size:
				(view._parts[StringName(node_name)] as MeshInstance3D).set_instance_shader_parameter(StringName(value), float(size[value]))
	view.lights = AircraftLights.new(type)
	view.add_child(view.lights)
	view.spin_fans(0.0, 0.0)
	return view


## Puts the aircraft and every part of it where the flight model says. `delta` is the time since the last picture, for what
## the flight model does not follow turn by turn: the fans and the flashing lamps. `ground` is the height of the ground below.
func show_state(state: AircraftState, delta: float, ground: float = -INF) -> void:
	transform = _place(state)
	set_flaps(state.flaps)
	set_gear(state.gear)
	for i: int in 2:
		var side: String = "l" if i == 0 else "r"
		_press_leg("main", "_" + side, state.leg_strut[i])
		move(StringName("wheel_main_" + side), fposmod(state.wheel_angle[i] / TAU, 1.0))
		_press_tyre(StringName("wheel_main_" + side), state.leg_tyre[i])
	_press_leg("nose", "", state.leg_strut[2])
	move(&"wheel_nose", fposmod(state.wheel_angle[2] / TAU, 1.0))
	_press_tyre(&"wheel_nose", state.leg_tyre[2])
	var clearance: float = maxf(state.height - ground - _type.leg_hang(false), 0.0)
	for paint: ShaderMaterial in _painted:
		paint.set_shader_parameter("below", 1.0 - (1.0 - LIGHT_BELOW) * exp(-clearance / LIGHT_HEIGHT))
	_turn_by(&"gear_nose_turn", -state.steering)
	var grounded: bool = state.leg_load[0] + state.leg_load[1] > 0.0
	set_spoilers("l", state.spoiler_left, grounded)
	set_spoilers("r", state.spoiler_right, grounded)
	move(&"aileron_l", -state.aileron)
	move(&"aileron_r", state.aileron)
	for side: String in ["l", "r"]:
		_turn_by(StringName("stab_" + side), state.stabilizer)
		_turn_by(StringName("elevator_" + side), state.elevator)
	_turn_by(&"rudder", state.rudder)
	move(&"sleeve_l", 0.0, state.reverser_left)
	move(&"sleeve_r", 0.0, state.reverser_right)
	spin_fans((state.fan_left + state.fan_right) / 2.0 * _type.fan_turns, delta)
	lights.run(delta)


## Moves one part. Slide and turn run from 0 (at rest) to 1 (fully out); some parts also turn the other way below 0.
func move(part: StringName, turn: float, slide: float = -1.0) -> void:
	var joint: Dictionary = _joints.get(String(part), {}) as Dictionary
	if joint.is_empty() or not _parts.has(part):
		return
	var a: Array = joint["axis"] as Array
	var d: Array = joint["slide"] as Array
	var axis: Vector3 = Vector3(float(a[0]), float(a[1]), float(a[2])).normalized()
	var offset: Vector3 = Vector3(float(d[0]), float(d[1]), float(d[2])) * (turn if slide < 0.0 else slide)
	var rest: Transform3D = _rest[part]
	_parts[part].transform = Transform3D(rest.basis * Basis(axis, deg_to_rad(float(joint["turn"]) * turn)), rest.origin + rest.basis * offset)


## Flaps in degrees on the lever, 0 to 40. The panels first travel back, then swing down.
func set_flaps(lever: float) -> void:
	var out: float = clampf(lever / 40.0, 0.0, 1.0)
	var back: float = 1.0 - pow(1.0 - out, 2.4)
	for side: String in ["l", "r"]:
		for name_end: String in ["in", "out"]:
			move(StringName("flap_%s_%s" % [side, name_end]), out, back)
			move(StringName("flap_%s_%s_aft" % [side, name_end]), smoothstep(0.1, 0.75, out), back)
		for number: int in [1, 2, 3]:
			move(StringName("track_%s%d" % [side, number]), out, back)
		var slats: float = clampf(lever / 5.0, 0.0, 1.0) * 0.6 + clampf((lever - 15.0) / 15.0, 0.0, 1.0) * 0.4
		for number: int in [1, 2, 3, 4]:
			move(StringName("slat_%s%d" % [side, number]), slats)
		for number: int in [1, 2]:
			move(StringName("krueger_%s%d" % [side, number]), clampf(lever, 0.0, 1.0))


## 1 with the wheels down, 0 with them up.
func set_gear(down: float) -> void:
	for part: StringName in [&"gear_main_l", &"gear_main_r", &"gear_nose", &"gear_nose_door_l", &"gear_nose_door_r"]:
		move(part, 1.0 - down)


## One wing's spoiler panels, 0 to 1. In the air they help the ailerons, and the two ground panels stay down.
func set_spoilers(side: String, up: float, grounded: bool) -> void:
	for number: int in range(1, ALL_PANELS + 1):
		var way: float = up
		if number in GROUND_PANELS:
			way = up * GROUND_PANEL_WAY if grounded else 0.0
		move(StringName("spoiler_%s%d" % [side, number]), way)


## Turns a second, and the time since the last picture.
func spin_fans(speed: float, delta: float) -> void:
	var blurred: bool = speed > BLUR_FROM
	_fan_turns = fposmod(_fan_turns + speed * delta, 1.0)
	for side: String in ["l", "r"]:
		_parts[StringName("fan_" + side)].visible = not blurred
		_parts[StringName("blur_" + side)].visible = blurred
		if not blurred:
			move(StringName("fan_" + side), _fan_turns)


func part(part_name: StringName) -> Node3D:
	return _parts.get(part_name)


## The model's place for a state of the flight model: from north, east and down to the engine's east, up and south.
func _place(state: AircraftState) -> Transform3D:
	var w: float = state.turn_w
	var x: float = state.turn_x
	var y: float = state.turn_y
	var z: float = state.turn_z
	var ahead: Vector3 = Vector3(2.0 * (x * y + w * z), -2.0 * (x * z - w * y), -(1.0 - 2.0 * (y * y + z * z)))
	var right: Vector3 = Vector3(1.0 - 2.0 * (x * x + z * z), -2.0 * (y * z + w * x), -2.0 * (x * y - w * z))
	var down: Vector3 = Vector3(2.0 * (y * z - w * x), -(1.0 - 2.0 * (x * x + y * y)), -2.0 * (x * z + w * y))
	var turned: Basis = Basis(right, -down, -ahead)
	return Transform3D(turned, Vector3(state.east, state.height, -state.north) - turned * _centre)


## Slides the lower half of a leg up into the upper half, and folds the two links between them.
func _press_leg(leg: String, side: String, pressed: float) -> void:
	move(StringName("slide_" + leg + side), 0.0, pressed)
	var links: Dictionary = (_joints["_links"] as Dictionary)[leg] as Dictionary
	var gap: float = float(links["gap"])
	var arm: float = 2.0 * float(links["arm"])
	var fold: float = rad_to_deg(asin(gap / arm) - asin((gap - pressed) / arm)) * (1.0 if links["ahead"] else -1.0)
	move(StringName("link_" + leg + "_up" + side), -fold)
	move(StringName("link_" + leg + "_low" + side), fold)


## Metres a tyre is pressed in. The model draws it flat there.
func _press_tyre(wheel: StringName, pressed: float) -> void:
	(_parts[wheel] as MeshInstance3D).set_instance_shader_parameter(&"pressed", pressed)


## Turns a part to an angle in radians, whatever its full way is.
func _turn_by(part_name: StringName, angle: float) -> void:
	move(part_name, rad_to_deg(angle) / absf(float((_joints[String(part_name)] as Dictionary)["turn"])))
