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
## A smaller change of that share is not worth telling the graphics chip.
const LIGHT_STEP: float = 0.002
## The ends of the names of the parts of each leg: left main, right main, nose.
const LEG_SIDES: Array[String] = ["_l", "_r", ""]
## The shade below an aircraft: metres from the ground to the middle of the body when it stands, the clearance at which nothing is
## left to see, and the climb that makes the shade twice as wide.
const BODY_HEIGHT: float = 2.9
const SHADE_UP_TO: float = 40.0
const SHADE_WIDENS: float = 12.0
## Kelvin above the air at the nozzle, at idle and for full fan speed on top, and for the APU. Estimates from the exhaust
## temperatures that crews see: 400 to 500 degrees at idle, 850 at takeoff, and less at the nozzle than at the gauge.
const HEAT_IDLE: float = 330.0
const HEAT_MORE: float = 220.0
const HEAT_APU: float = 380.0
## Fan speed below which an engine does not run.
const RUNNING: float = 0.12
## How fast the eddies in the exhaust travel, m/s: slower than the gas in the middle, which would flicker.
const EDDIES_IDLE: float = 9.0
const EDDIES_MORE: float = 40.0
const EDDIES_APU: float = 7.0
## The lamp in the ceiling of an open hold or galley: metres below the upper edge of the door, how far its light reaches and how bright.
const DOOR_LAMP_DROP: float = 0.12
const DOOR_LAMP_REACH: float = 3.2
const DOOR_LAMP: float = 0.38
const DOOR_LAMP_COLOUR: Color = Color(1.0, 0.97, 0.92)
## What stands behind open doors is drawn with this layer too, and those lamps light nothing else.
const INSIDE_LAYER: int = 4
## Room for open doors in the paint's shader.
const MOST_DOORS: int = 4
## Doors that people walk through swing on their front edge, out and forward until they lie against the body before the doorway: how far, in
## degrees, and how far outside the skin their hinge stands, in metres. On their inside hangs the finished model of this name.
const LININGS: Dictionary[String, String] = {"entry_front": "entry_lining"}
const SWINGS: float = 170.0
const HINGE_OUT: float = 0.05
## The skin of such a door is cut from the body with this margin, in metres; the shader finds the exact edge.
const LEAF_MARGIN: float = 0.25
## Two rooms that share the space behind their doors: the first is not shown while the second is, whose doorway shows more of it.
const SAME_ROOM: Dictionary[String, String] = {"entry_front": "galley_front"}
## Far away an aircraft on the ground may be drawn in its simple shape, which has its flaps in and wings that hang still: up to these
## flaps in degrees and this speed in m/s nobody can tell.
const SIMPLE_FLAPS: float = 1.0
const SIMPLE_SPEED: float = 20.0
## Parts whose names begin like this bend with the wing.
const WING_PARTS: Array[String] = ["wing_", "winglet_", "aileron_", "slat_", "krueger_", "flap_", "spoiler_", "track_"]

var lights: AircraftLights
## The colours it wears.
var livery: String = AircraftMaterials.OWN
## Whether it is drawn in its simple shape.
var is_far: bool = false

var _type: AircraftType
var _folder: String
## Everything that is only drawn near, and the simple shape, null for a type without one.
var _near: Node3D
var _simple: MeshInstance3D
var _materials: Dictionary[String, Material] = {}
var _materials_of_wings: Dictionary[String, Material] = {}
var _parts: Dictionary[StringName, Node3D] = {}
var _rest: Dictionary[StringName, Transform3D] = {}
var _joints: Dictionary = {}
## The centre of gravity in the model's own axes.
var _centre: Vector3
var _fan_turns: PackedFloat64Array = [0.0, 0.0]
## How much of the light from the ground reached the belly when it was set last, and whether the aircraft stood on its wheels.
var _below: float = -1.0
var _was_grounded: bool = false
var _painted: Array[ShaderMaterial] = []
var _skin: ShaderMaterial
var _wings: WingShape
var _bending: Array[ShaderMaterial] = []
## Each engine with everything on it hangs on one node at the front of its pylon, by side.
var _mounts: Dictionary[String, Node3D] = {}
var _hazes: Dictionary[String, HeatHaze] = {}
var _shown: AircraftState
## The height of the ground below when it was shown last, and of the wheels above it, both in metres.
var _ground: float = -INF
var _clearance: float = 0.0
var _shade: Decal
var _shade_middle: Vector3
## How far each door is open, and what stands behind those that were open once.
var _doors: Dictionary[String, float] = {}
var _rooms: Dictionary[String, Node3D] = {}
## The doors that swing, each hanging on a node at its hinge.
var _leaves: Dictionary[String, Node3D] = {}
## Their pieces of skin, by the name of the model and the door, so that they are cut out only once.
static var _cut: Dictionary[String, ArrayMesh] = {}


## `folder` holds the model and its pictures, for example "res://assets/aircraft/b738".
static func create(folder: String) -> AircraftView:
	var view: AircraftView = AircraftView.new()
	var type: String = folder.get_file()
	var model: Node3D = (load(folder.path_join(type + ".glb")) as PackedScene).instantiate() as Node3D
	view._near = Node3D.new()
	view._near.name = "near"
	view.add_child(view._near)
	view._near.add_child(model)
	view._joints = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join(type + "_joints.json"))) as Dictionary
	var materials: Dictionary[String, Material] = AircraftMaterials.make(folder, view._joints.get("_well", {}) as Dictionary)
	view._wings = WingShape.new(view._joints.get("_wing", {}) as Dictionary)
	var bending: Dictionary[String, Material] = AircraftMaterials.for_wings(materials, view._wings)
	view._folder = folder
	view._materials = materials
	view._materials_of_wings = bending
	for painted: String in AircraftMaterials.PAINTED:
		view._painted.append(materials[painted] as ShaderMaterial)
		view._painted.append(bending[painted] as ShaderMaterial)
	view._skin = materials["body"] as ShaderMaterial
	for each: String in bending:
		view._bending.append(bending[each] as ShaderMaterial)
	for node: Node in model.find_children("*", "Node3D", true, false):
		view._parts[StringName(node.name)] = node as Node3D
		view._rest[StringName(node.name)] = (node as Node3D).transform
		var part: MeshInstance3D = node as MeshInstance3D
		if part != null:
			var on_wing: bool = WING_PARTS.any(func(start: String) -> bool: return part.name.begins_with(start))
			var own: Dictionary[String, Material] = bending if on_wing else materials
			for surface: int in part.mesh.get_surface_count():
				var known: String = part.mesh.surface_get_material(surface).resource_name
				if own.has(known):
					part.set_surface_override_material(surface, own[known])
	view._hang_engines(model)
	view._add_hazes()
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
	view._shade = GroundShade.common().under(type)
	view._shade_middle = Vector3(view._shade.position.x, 0.0, view._shade.position.z)
	view.add_child(view._shade)
	var simple: String = folder.path_join(type + "_far.res")
	if ResourceLoader.exists(simple):
		view._simple = MeshInstance3D.new()
		view._simple.name = "simple"
		view._simple.mesh = load(simple)
		view._simple.visible = false
		view.add_child(view._simple)
	view.lights = AircraftLights.new(type)
	view.add_child(view.lights)
	view.spin_fans(0.0, 0.0, 0.0)
	return view


## Changes into the colours of an airline: the pictures from AircraftMaterials.coat(), the colours from its table and what
## AircraftMaterials.far() makes of both for the simple shape.
func wear(p_livery: String, coat: Dictionary[String, Texture2D], colours: Dictionary, far: Array[Material]) -> void:
	livery = p_livery
	wear_far(far)
	for own: Dictionary[String, Material] in [_materials, _materials_of_wings]:
		for part: String in coat:
			(own[part] as ShaderMaterial).set_shader_parameter("color_map", coat[part])
		for part: String in colours:
			if own.get(part) is StandardMaterial3D:
				(own[part] as StandardMaterial3D).albedo_color = colours[part]
			elif own.get(part) is ShaderMaterial:
				(own[part] as ShaderMaterial).set_shader_parameter("colour", colours[part])


## The colours of the simple shape alone.
func wear_far(far: Array[Material]) -> void:
	if _simple != null:
		for index: int in far.size():
			_simple.set_surface_override_material(index, far[index])


func type_id() -> String:
	return _type.id


## Whether the simple shape looks like this aircraft in what it is doing.
func can_be_far() -> bool:
	return _simple != null and _shown != null and _clearance <= 0.0 and _shown.flaps <= SIMPLE_FLAPS and _shown.airspeed < SIMPLE_SPEED


## Changes between the simple shape and all the parts. Parts that moved in the meantime catch up.
func be_far(far: bool) -> void:
	if far == is_far:
		return
	is_far = far
	_simple.visible = far
	_near.visible = not far
	if not far:
		var state: AircraftState = _shown
		_shown = null
		show_state(state, 0.0, _ground)


## Puts the aircraft and every part of it where the flight model says. `delta` is the time since the last picture, for what
## the flight model does not follow turn by turn: the fans and the flashing lamps. `ground` is the height of the ground below.
## Parts that have not moved since the last picture are left alone, because most of an aircraft stands still most of the time.
func show_state(state: AircraftState, delta: float, ground: float = -INF) -> void:
	var last: AircraftState = _shown
	_shown = state
	_ground = ground
	transform = _place(state)
	_clearance = maxf(state.height - ground - _type.leg_hang(false), 0.0)
	_shade_ground()
	if last == null or last.lamps != state.lamps:
		lights.show_lamps(state.lamps)
	lights.run(delta)
	if is_far:
		return
	if last == null or last.flaps != state.flaps:
		set_flaps(state.flaps)
	if last == null or last.gear != state.gear:
		set_gear(state.gear)
	for i: int in 3:
		var side: String = LEG_SIDES[i]
		var leg: String = "nose" if i == 2 else "main"
		if last == null or last.leg_strut[i] != state.leg_strut[i]:
			_press_leg(leg, side, state.leg_strut[i])
		var wheel: StringName = StringName("wheel_" + leg + side)
		move(wheel, fposmod(state.wheel_angle[i] / TAU, 1.0))
		if last == null or last.leg_tyre[i] != state.leg_tyre[i]:
			_press_tyre(wheel, state.leg_tyre[i])
	var below: float = 1.0 - (1.0 - LIGHT_BELOW) * exp(-_clearance / LIGHT_HEIGHT)
	if absf(below - _below) > LIGHT_STEP:
		_below = below
		for paint: ShaderMaterial in _painted:
			paint.set_shader_parameter("below", below)
	_turn_by(&"gear_nose_turn", -state.steering)
	var grounded: bool = state.leg_load[0] + state.leg_load[1] > 0.0
	if last == null or last.spoiler_left != state.spoiler_left or last.spoiler_right != state.spoiler_right or _was_grounded != grounded:
		_was_grounded = grounded
		set_spoilers("l", state.spoiler_left, grounded)
		set_spoilers("r", state.spoiler_right, grounded)
	if last == null or last.aileron != state.aileron:
		move(&"aileron_l", -state.aileron)
		move(&"aileron_r", state.aileron)
	if last == null or last.stabilizer != state.stabilizer or last.elevator != state.elevator:
		for side: String in ["l", "r"]:
			_turn_by(StringName("stab_" + side), state.stabilizer)
			_turn_by(StringName("elevator_" + side), state.elevator)
	if last == null or last.rudder != state.rudder:
		_turn_by(&"rudder", state.rudder)
	if last == null or last.reverser_left != state.reverser_left or last.reverser_right != state.reverser_right:
		move(&"sleeve_l", 0.0, state.reverser_left)
		move(&"sleeve_r", 0.0, state.reverser_right)
	spin_fans(state.fan_left * _type.fan_turns, state.fan_right * _type.fan_turns, delta)
	_bend(state)
	_shimmer(state, delta)


## Keeps the shade flat on the ground below. The higher the aircraft, the less sky it hides and the more the edges blur.
func _shade_ground() -> void:
	_shade.visible = _clearance < SHADE_UP_TO
	if not _shade.visible:
		return
	var ahead: Vector3 = Vector3(-transform.basis.z.x, 0.0, -transform.basis.z.z).normalized()
	var level: Basis = Basis.looking_at(ahead, Vector3.UP)
	var wide: float = 1.0 + _clearance / SHADE_WIDENS
	var spot: Vector3 = Vector3(transform.origin.x, _ground, transform.origin.z)
	_shade.transform = transform.affine_inverse() * Transform3D(level.scaled_local(Vector3(wide, 1.0, wide)), spot + level * _shade_middle * wide)
	_shade.modulate.a = BODY_HEIGHT / (BODY_HEIGHT + _clearance) * (1.0 - _clearance / SHADE_UP_TO)


## Opens doors by their names in the joints file. Behind them stand finished models of the same names.
func open_doors(doors: PackedStringArray, models: KitModels) -> void:
	var shares: Dictionary[String, float] = {}
	for door: String in doors:
		shares[door] = 1.0
	show_doors(shares, models)


## How far each door is open, from 0 to 1. A door that is not named is closed. The doors of the holds rise from their lower edge, those of the
## galleys swing forward from their rear edge, and those that people walk through swing out as a whole.
func show_doors(shares: Dictionary[String, float], models: KitModels) -> void:
	if shares == _doors:
		return
	_doors = shares.duplicate()
	var edges: PackedVector4Array = []
	var corners: PackedFloat32Array = []
	var sides: PackedFloat32Array = []
	for door: String in shares:
		if shares[door] <= 0.0:
			continue
		var row: Array = opening(door)
		var edge: Vector4 = Vector4(float(row[0]), float(row[1]), float(row[2]), float(row[3]))
		if not _rooms.has(door):
			_rooms[door] = _add_room(door, edge, models)
			if LININGS.has(door):
				_leaves[door] = _add_leaf(door, edge, float(row[5]), models)
		if LININGS.has(door):
			_leaves[door].rotation.y = deg_to_rad(SWINGS) * shares[door] * float(row[5])
		elif door.begins_with("hold"):
			edge.w = lerpf(edge.y, edge.w, shares[door])
		else:
			edge.x = lerpf(edge.z, edge.x, shares[door])
		edges.append(edge)
		corners.append(float(row[4]))
		sides.append(float(row[5]))
	for door: String in _rooms:
		_rooms[door].visible = shares.get(door, 0.0) > 0.0 and shares.get(SAME_ROOM.get(door, ""), 0.0) <= 0.0
	for door: String in _leaves:
		_leaves[door].visible = shares.get(door, 0.0) > 0.0
	_skin.set_shader_parameter("openings", edges.size())
	edges.resize(MOST_DOORS)
	corners.resize(MOST_DOORS)
	sides.resize(MOST_DOORS)
	_skin.set_shader_parameter("opening", edges)
	_skin.set_shader_parameter("opening_corner", corners)
	_skin.set_shader_parameter("opening_side", sides)


## What is seen behind an open door, with the lamp in its ceiling.
func _add_room(door: String, edge: Vector4, models: KitModels) -> Node3D:
	var room: MeshInstance3D = models.copy(door, Transform3D.IDENTITY, Color(0.80, 0.81, 0.82, 0.35), false)
	room.layers |= INSIDE_LAYER
	_near.add_child(room)
	var lamp: OmniLight3D = OmniLight3D.new()
	lamp.position = Vector3(0.0, edge.w - DOOR_LAMP_DROP, (edge.x + edge.z) / 2.0)
	lamp.omni_range = DOOR_LAMP_REACH
	lamp.light_energy = DOOR_LAMP
	lamp.light_color = DOOR_LAMP_COLOUR
	lamp.light_cull_mask = INSIDE_LAYER
	room.add_child(lamp)
	return room


## A door that swings: its piece of the body's skin outside, in the colours that the aircraft wears, and its lining inside.
func _add_leaf(door: String, edge: Vector4, side: float, models: KitModels) -> Node3D:
	var body: MeshInstance3D = _parts[&"body"] as MeshInstance3D
	var key: String = type_id() + " " + door
	if not _cut.has(key):
		_cut[key] = _cut_leaf(body.mesh, edge, side)
	var skin: ArrayMesh = _cut[key]
	# the hinge stands upright a little outside the outermost skin at the door's front edge
	var out: float = 0.0
	for corner: Vector3 in (skin.surface_get_arrays(0)[Mesh.ARRAY_VERTEX] as PackedVector3Array):
		if absf(corner.z - edge.x) < LEAF_MARGIN / 2.0:
			out = maxf(out, corner.x * side)
	var hinge: Node3D = Node3D.new()
	hinge.position = Vector3((out + HINGE_OUT) * side, 0.0, edge.x)
	_near.add_child(hinge)
	var outside: MeshInstance3D = MeshInstance3D.new()
	outside.mesh = skin
	outside.material_override = _skin
	outside.position = -hinge.position
	outside.set_instance_shader_parameter("leaf", 1.0)
	hinge.add_child(outside)
	hinge.add_child(models.copy(LININGS[door], Transform3D(Basis.IDENTITY, -hinge.position), Color(0.80, 0.81, 0.82, 0.35), false))
	return hinge


## The triangles of the painted skin in and around a doorway.
static func _cut_leaf(body: Mesh, edge: Vector4, side: float) -> ArrayMesh:
	var leaf: ArrayMesh = ArrayMesh.new()
	for surface: int in body.get_surface_count():
		if body.surface_get_material(surface).resource_name != "body":
			continue
		var arrays: Array = body.surface_get_arrays(surface)
		var corners: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var all: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var kept: PackedInt32Array = []
		for start: int in range(0, all.size(), 3):
			var box: AABB = AABB(corners[all[start]], Vector3.ZERO).expand(corners[all[start + 1]]).expand(corners[all[start + 2]])
			if box.get_center().x * side > 0.0 and box.end.z > edge.x - LEAF_MARGIN and box.position.z < edge.z + LEAF_MARGIN \
					and box.end.y > edge.y - LEAF_MARGIN and box.position.y < edge.w + LEAF_MARGIN:
				kept.append_array(all.slice(start, start + 3))
		arrays[Mesh.ARRAY_INDEX] = kept
		var tool: SurfaceTool = SurfaceTool.new()
		tool.create_from_arrays(arrays)
		# leaves out the corners that no triangle needs any more
		tool.deindex()
		tool.index()
		tool.commit(leaf)
	return leaf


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


## Turns a second of the left and the right fan, and the time since the last picture.
func spin_fans(left: float, right: float, delta: float) -> void:
	for index: int in 2:
		var side: String = "l" if index == 0 else "r"
		var speed: float = left if index == 0 else right
		var blurred: bool = speed > BLUR_FROM
		_fan_turns[index] = fposmod(_fan_turns[index] + speed * delta, 1.0)
		_parts[StringName("fan_" + side)].visible = not blurred
		_parts[StringName("blur_" + side)].visible = blurred
		if not blurred:
			move(StringName("fan_" + side), _fan_turns[index])


## Keeps the lamps and the shimmer behind a standing aircraft going. Everything else stays as it was shown last.
func stand(delta: float) -> void:
	if _shown != null:
		if not is_far:
			_shimmer(_shown, delta)
		lights.run(delta)


## Sets the heat behind both engines and the APU.
func _shimmer(state: AircraftState, delta: float) -> void:
	for exhaust: String in _hazes:
		var haze: HeatHaze = _hazes[exhaust]
		# hot gas rises, the slower it moves the more
		if exhaust == "apu":
			haze.burn(HEAT_APU * smoothstep(0.3, 1.0, state.apu), EDDIES_APU, Vector3(0.0, 0.012, 0.0), delta)
			continue
		var fan: float = state.fan_left if exhaust.ends_with("_l") else state.fan_right
		var heat: float = HEAT_IDLE + HEAT_MORE * fan * fan if fan > RUNNING else 0.0
		haze.burn(heat, EDDIES_IDLE + EDDIES_MORE * fan * fan, Vector3(0.0, 0.0008 * (1.0 - minf(fan, 1.0)), 0.0), delta)


func _add_hazes() -> void:
	var rows: Dictionary = _joints.get("_exhausts", {}) as Dictionary
	for exhaust: String in rows:
		var row: Dictionary = rows[exhaust] as Dictionary
		var place: Array = row["place"] as Array
		var way: Array = row["way"] as Array
		var haze: HeatHaze = HeatHaze.new(float(row["radius"]), float(row["reach"]))
		haze.name = "haze_" + exhaust
		haze.position = Vector3(float(place[0]), float(place[1]), float(place[2]))
		haze.basis = Basis.looking_at(-Vector3(float(way[0]), float(way[1]), float(way[2])))
		_near.add_child(haze)
		_hazes[exhaust] = haze


## Bends the wings and lets the engines nod on the bent wings.
func _bend(state: AircraftState) -> void:
	var from_world: Transform3D = (global_transform if is_inside_tree() else transform).affine_inverse()
	# The model is drawn with the wings of a standing aircraft: its tips are 3.72 m above the ground, where Boeing gives 3.66 to 3.91 m.
	var left: float = state.wing_bend_left - _type.wing_bend(0.0)
	var right: float = state.wing_bend_right - _type.wing_bend(0.0)
	for material: ShaderMaterial in _bending:
		material.set_shader_parameter("craft", from_world)
		material.set_shader_parameter("bend", Vector2(left, right))
	for side: String in _mounts:
		var place: Vector3 = _rest[_mounts[side].name].origin
		var nod: float = state.engine_nod_left if side == "l" else state.engine_nod_right
		_mounts[side].transform = Transform3D(Basis(Vector3.RIGHT, nod), place + _wings.shift(place, left, right))
	lights.follow(_wings, left, right)


func _hang_engines(model: Node3D) -> void:
	var rows: Dictionary = _joints.get("_mounts", {}) as Dictionary
	for side: String in rows:
		var row: Dictionary = rows[side] as Dictionary
		var place: Array = row["place"] as Array
		var mount: Node3D = Node3D.new()
		mount.name = "mount_" + side
		mount.position = Vector3(float(place[0]), float(place[1]), float(place[2]))
		model.add_child(mount)
		_mounts[side] = mount
		_rest[mount.name] = mount.transform
		var names: Array = row["parts"] as Array
		for part_name: String in names:
			var hung: Node3D = _parts[StringName(part_name)]
			var above: Node = hung.get_parent()
			if String(above.name) in names:
				continue # it sits on a part that hangs here already
			var from_model: Transform3D = hung.transform
			while above != model:
				from_model = (above as Node3D).transform * from_model
				above = above.get_parent()
			hung.owner = null # the mount is not part of the file that the model came from
			hung.reparent(mount, false)
			hung.transform = mount.transform.affine_inverse() * from_model
			_rest[StringName(part_name)] = hung.transform


func part(part_name: StringName) -> Node3D:
	return _parts.get(part_name)


## A door that opens, from the joints file: its front, lower, rear and upper edge in metres in the model's own axes, the radius of its
## corners, and its side, 1 for the right one and -1 for the left one.
func opening(door: String) -> Array:
	return (_joints["_openings"] as Dictionary)[door] as Array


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
