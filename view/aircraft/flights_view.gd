class_name FlightsView
extends Node3D
## Every aircraft on screen: those that come and go, and a few that only stand at their gates.
##
## An aircraft takes most of a tenth of a second to build, so the drawings of those that left are kept for the next ones, which change them
## into their own colours.

## An aircraft came or went. Lists of `nodes` stay valid.
signal changed()

const FOLDER: String = "res://assets/aircraft/"
const STANDS: String = "res://assets/buildings/stands.tsv"
## Gates where aircraft stand as scenery.
const PARKED: String = "res://data/airport/parked.tsv"
## Their doors that stand open.
const DOORS: String = "res://assets/vehicles/doors.tsv"
## From the point on the wall that a stand is named for back to the middle of a parked 737, metres. Its nose is 9.7 m from the wall.
const STAND_DEPTH: float = 28.4
## Aircraft on the ground that are further away than this are drawn in their simple shape: metres, for a lens of 45 degrees. They
## change back when they are this share of it away, so that nobody changes to and fro.
const FAR_FROM: float = 600.0
const LENS: float = 45.0
const BACK: float = 0.92
## The doors that open for the work at a gate, named like the jobs, and the seconds that each of them needs.
const DOORS_TAKE: Dictionary[String, float] = {"hold_front": 9.0, "hold_rear": 9.0, "galley_front": 5.0}
## The door that the jet bridge comes to. It opens and closes as the bridge's own work says.
const ENTRY: String = "entry_front"

## Every aircraft that can be selected: first those that come and go, in the order in which they were given, then the scenery.
var nodes: Array[Node3D] = []

var _taken: Dictionary[int, AircraftView] = {}
## The state each of them was drawn in last.
var _shown: Dictionary[int, AircraftState] = {}
## Drawings without an aircraft, by type.
var _spare: Dictionary[String, Array] = {}
var _scenery: Array[AircraftView] = []
var _ground: Callable
var _kit: KitModels
## By type: the colours of each livery's plain parts, and its pictures.
var _colours: Dictionary[String, Dictionary] = {}
var _coats: Dictionary[String, Dictionary] = {}
var _far_coats: Dictionary[String, Array] = {}
var _bridge: BridgeSteps


## `ground` gives the height of the ground for east and north. Whoever makes this keeps the object behind it alive.
func _init(ground: Callable, kit: KitModels = null) -> void:
	name = "Flights"
	_ground = ground
	_kit = kit if kit != null else KitModels.new()
	var errors: PackedStringArray = []
	_bridge = BridgeSteps.new(errors)
	for error: String in errors:
		push_error(error)


## Draws everybody. `delta` is the game time since the last call. A state that is the very same object as last time is not drawn again.
func show_all(states: Array[AircraftState], delta: float) -> void:
	var here: Dictionary[int, bool] = {}
	var news: bool = false
	for state: AircraftState in states:
		here[state.number] = true
		if not _taken.has(state.number):
			_taken[state.number] = _take(state)
			news = true
		var view: AircraftView = _taken[state.number]
		if _shown.get(state.number) == state:
			view.stand(delta)
		else:
			view.show_state(state, delta, float(_ground.call(state.east, state.north)))
			_shown[state.number] = state
	for number: int in _taken.keys():
		if not here.has(number):
			_give_back(number)
			news = true
	for view: AircraftView in _scenery:
		view.stand(delta)
	if news:
		nodes.clear()
		for state: AircraftState in states:
			nodes.append(_taken[state.number])
		nodes.append_array(_scenery)
		changed.emit()


## Opens and closes the doors of the aircraft at their gates. `now` is in seconds of game time.
func show_work(works: Dictionary[String, GateWork], now: float) -> void:
	for gate: String in works:
		var work: GateWork = works[gate]
		var shares: Dictionary[String, float] = {}
		for door: String in DOORS_TAKE:
			var share: float = work.share(door, now, DOORS_TAKE[door])
			if share > 0.0:
				shares[door] = smoothstep(0.0, 1.0, share)
		var entry: float = _bridge.share(BridgeSteps.DOOR, _bridge.clock(work, now))
		if entry > 0.0:
			shares[ENTRY] = smoothstep(0.0, 1.0, entry)
		if _taken.has(work.number):
			_taken[work.number].show_doors(shares, _kit)


## Chooses between all parts and the simple shape of every aircraft. `eye` and `lens`, its angle upright in degrees, are those of the
## next picture.
func look_from(eye: Vector3, lens: float) -> void:
	var limit: float = FAR_FROM * tan(deg_to_rad(LENS) / 2.0) / tan(deg_to_rad(lens) / 2.0)
	for node: Node3D in nodes:
		var view: AircraftView = node as AircraftView
		view.be_far(view.can_be_far() and view.position.distance_to(eye) > limit * (BACK if view.is_far else 1.0))


func view_of(number: int) -> AircraftView:
	return _taken.get(number)


## What is on screen right now for this aircraft, or null.
func state_of(number: int) -> AircraftState:
	return _shown.get(number)


## The number of the aircraft drawn by this node, 0 for one that only stands there.
func number_of(node: Node3D) -> int:
	for number: int in _taken:
		if _taken[number] == node:
			return number
	return 0


## Builds this many drawings ahead, and loads the pictures of all liveries, so that nothing stops the game later.
func prepare(type_id: String, count: int) -> void:
	for livery: String in _liveries_of(type_id):
		_far_coat(type_id, livery)
	for _i: int in count:
		_put_away(_create(type_id))


## Puts the aircraft of the parking table at their gates.
func park() -> void:
	var errors: PackedStringArray = []
	var parked: Dictionary[String, Dictionary] = {}
	var types: Dictionary[String, AircraftType] = {}
	var parking: Array[Tables.Column] = [Tables.text("gate"), Tables.text("aircraft"), Tables.text("livery"), Tables.number("apu", "", 0.0, 1.0)]
	for row: Dictionary in Tables.load_table(PARKED, parking, errors):
		parked[str(row["gate"])] = row
		var kind: String = str(row["aircraft"])
		if not types.has(kind):
			types[kind] = AircraftType.load_type(kind, errors)
	var doors: Dictionary[String, PackedStringArray] = {}
	for row: Dictionary in Tables.load_table(DOORS, [Tables.text("gate"), Tables.text("door")], errors):
		var at_gate: PackedStringArray = doors.get(str(row["gate"]), PackedStringArray())
		at_gate.append(str(row["door"]))
		doors[str(row["gate"])] = at_gate
	var columns: Array[Tables.Column] = [
		Tables.text("gate"), Tables.number("east", "m", -5000.0, 5000.0), Tables.number("north", "m", -5000.0, 5000.0),
		Tables.number("heading", "deg", 0.0, 360.0),
	]
	for row: Dictionary in Tables.load_table(STANDS, columns, errors):
		if not parked.has(str(row["gate"])):
			continue
		var type_id: String = parked[str(row["gate"])]["aircraft"]
		var type: AircraftType = types[type_id]
		var heading: float = deg_to_rad(float(row["heading"]))
		var state: AircraftState = AircraftState.new()
		state.type_id = type_id
		state.paint = parked[str(row["gate"])]["livery"]
		state.east = float(row["east"]) - sin(heading) * STAND_DEPTH
		state.north = float(row["north"]) - cos(heading) * STAND_DEPTH
		var ground: float = float(_ground.call(state.east, state.north))
		state.height = ground + type.cg_height
		state.face(heading, type.parked_pitch)
		state.gear = 1.0
		state.apu = parked[str(row["gate"])]["apu"]
		state.lamps = 0
		state.wing_bend_left = type.wing_bend(0.0)
		state.wing_bend_right = state.wing_bend_left
		for i: int in 3:
			var pressed: PackedFloat64Array = type.parked_leg(i == 2)
			state.leg_strut[i] = pressed[0]
			state.leg_tyre[i] = pressed[1]
		var view: AircraftView = _take(state)
		view.show_state(state, 0.0, ground)
		# their bridges stay at the door all the time
		var open: PackedStringArray = doors.get(str(row["gate"]), PackedStringArray())
		open.append(ENTRY)
		view.open_doors(open, _kit)
		_scenery.append(view)
		nodes.append(view)
	for error: String in errors:
		push_error(error)
	changed.emit()


## A drawing in the right colours, from those that were put away if there is one.
func _take(state: AircraftState) -> AircraftView:
	var spare: Array = _spare.get(state.type_id, [])
	var view: AircraftView = spare.pop_back() if not spare.is_empty() else _create(state.type_id)
	var livery: String = state.paint if _liveries_of(state.type_id).has(state.paint) else AircraftMaterials.OWN
	if view.livery != livery:
		view.wear(livery, _coat(state.type_id, livery), _liveries_of(state.type_id)[livery], _far_coat(state.type_id, livery))
	view.visible = true
	return view


func _create(type_id: String) -> AircraftView:
	var view: AircraftView = AircraftView.create(FOLDER + type_id)
	view.wear_far(_far_coat(type_id, view.livery))
	add_child(view)
	return view


func _put_away(view: AircraftView) -> void:
	view.visible = false
	view.show_doors({}, _kit)
	_spare.get_or_add(view.type_id(), []).append(view)


func _give_back(number: int) -> void:
	_put_away(_taken[number])
	_taken.erase(number)
	_shown.erase(number)


func _liveries_of(type_id: String) -> Dictionary:
	if not _colours.has(type_id):
		_colours[type_id] = AircraftMaterials.liveries(type_id)
	return _colours[type_id]


func _coat(type_id: String, livery: String) -> Dictionary[String, Texture2D]:
	var key: String = type_id + " " + livery
	if not _coats.has(key):
		_coats[key] = AircraftMaterials.coat(FOLDER + type_id, livery)
	return _coats[key]


func _far_coat(type_id: String, livery: String) -> Array[Material]:
	var key: String = type_id + " " + livery
	if not _far_coats.has(key):
		_far_coats[key] = AircraftMaterials.far(FOLDER + type_id, _coat(type_id, livery), _liveries_of(type_id)[livery])
	return _far_coats[key]
