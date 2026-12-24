class_name FlightsView
extends Node3D
## Every aircraft on screen: those that fly, and those that stand at their gates.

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
const PARKED_LIGHTS_OFF: Array[String] = ["landing", "taxi", "position", "strobe", "beacon"]

## Every aircraft that can be selected, flying ones first.
var nodes: Array[Node3D] = []

var _flying: Dictionary[int, AircraftView] = {}
## The state each flying aircraft was drawn in last.
var _shown: Dictionary[int, AircraftState] = {}
var _ground: Callable
var _kit: KitModels
## Aircraft at their gates that run their APU.
var _powered: Array[AircraftView] = []


## `ground` gives the height of the ground for east and north. Whoever makes this keeps the object behind it alive.
func _init(ground: Callable, kit: KitModels = null) -> void:
	name = "Flights"
	_ground = ground
	_kit = kit if kit != null else KitModels.new()


## Draws the moment between two pictures of the simulation. `delta` is the game time since the last call.
func show_moment(earlier: FlightPicture, later: FlightPicture, share: float, delta: float) -> void:
	var news: bool = false
	for state: AircraftState in later.aircraft:
		var view: AircraftView = _flying.get(state.number)
		if view == null:
			view = AircraftView.create(FOLDER + state.type_id)
			add_child(view)
			_flying[state.number] = view
			nodes.insert(0, view)
			news = true
		var last: AircraftState = earlier.find(state.number)
		var now: AircraftState = state if last == null else AircraftState.between(last, state, share)
		view.show_state(now, delta, float(_ground.call(now.east, now.north)))
		_shown[state.number] = now
	for number: int in _flying.keys():
		if later.find(number) == null:
			nodes.erase(_flying[number])
			_flying[number].queue_free()
			_flying.erase(number)
			_shown.erase(number)
			news = true
	for view: AircraftView in _powered:
		view.stand(delta)
	if news:
		changed.emit()


func view_of(number: int) -> AircraftView:
	return _flying.get(number)


## What is on screen right now for this aircraft, or null.
func state_of(number: int) -> AircraftState:
	return _shown.get(number)


## The number of the aircraft drawn by this node, 0 for a parked one.
func number_of(node: Node3D) -> int:
	for number: int in _flying:
		if _flying[number] == node:
			return number
	return 0


## Puts the aircraft of the parking table at their gates.
func park() -> void:
	var errors: PackedStringArray = []
	var parked: Dictionary[String, String] = {}
	var powered: Dictionary[String, float] = {}
	var types: Dictionary[String, AircraftType] = {}
	var parking: Array[Tables.Column] = [Tables.text("gate"), Tables.text("aircraft"), Tables.text("livery"), Tables.number("apu", "", 0.0, 1.0)]
	for row: Dictionary in Tables.load_table(PARKED, parking, errors):
		var kind: String = str(row["aircraft"])
		parked[str(row["gate"])] = kind
		powered[str(row["gate"])] = float(row["apu"])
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
		var type_id: String = parked[str(row["gate"])]
		var type: AircraftType = types[type_id]
		var heading: float = deg_to_rad(float(row["heading"]))
		var state: AircraftState = AircraftState.new()
		state.type_id = type_id
		state.east = float(row["east"]) - sin(heading) * STAND_DEPTH
		state.north = float(row["north"]) - cos(heading) * STAND_DEPTH
		var ground: float = float(_ground.call(state.east, state.north))
		state.height = ground + type.cg_height
		state.face(heading, type.parked_pitch)
		state.gear = 1.0
		state.apu = powered[str(row["gate"])]
		state.wing_bend_left = type.wing_bend(0.0)
		state.wing_bend_right = state.wing_bend_left
		for i: int in 3:
			var pressed: PackedFloat64Array = type.parked_leg(i == 2)
			state.leg_strut[i] = pressed[0]
			state.leg_tyre[i] = pressed[1]
		var view: AircraftView = AircraftView.create(FOLDER + type_id)
		add_child(view)
		view.show_state(state, 0.0, ground)
		if doors.has(str(row["gate"])):
			view.open_doors(doors[str(row["gate"])], _kit)
		for circuit: String in PARKED_LIGHTS_OFF:
			view.lights.switch(circuit, false)
		nodes.append(view)
		if state.apu > 0.0:
			_powered.append(view)
	for error: String in errors:
		push_error(error)
	changed.emit()
