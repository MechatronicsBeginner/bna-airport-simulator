class_name FlightModule
extends SimModule
## Every aircraft that flies by the full physics: on approach, landing, stopped on a runway or taking off.
##
## One event every 16 ms moves all of them. While nobody flies, there are no events. Who runs the airport brings aircraft in and takes them
## over again with events, and hears what happens to them if `news_to` names the kind of event for that.

const STEP: StringName = &"flight.step"
const STEP_PRIORITY: int = 4
const LAND: StringName = &"flight.land"
const TAKE_OFF: StringName = &"flight.take_off"
const GO_AROUND: StringName = &"flight.go_around"
const REMOVE: StringName = &"flight.remove"
const WEATHER: StringName = &"flight.weather"
## An approach may begin this far before the threshold, metres.
const NEAREST_START: float = 800.0
const FARTHEST_START: float = 25000.0
## A departing aircraft leaves the simulation this far out and this high.
const GONE_DISTANCE: float = 9000.0
const GONE_HEIGHT: float = 600.0
## Who takes off without having taxied stands with its middle so many metres after the beginning of the runway.
const FIRST_PLACE: float = 60.0
## What the news can say. Each comes with the number of the aircraft.
const TOUCHED_DOWN: StringName = &"touched down"
const AT_EXIT: StringName = &"at exit"
const AIRBORNE: StringName = &"airborne"
const WENT_AROUND: StringName = &"went around"
const GONE: StringName = &"gone"

var ground: GroundMap
var runways: Dictionary[String, RunwayFrame] = {}
var types: Dictionary[String, AircraftType] = {}
var surfaces: Dictionary[String, Surface] = {}
## Shared by all aircraft, so a change reaches those already in the air.
var weather := Weather.new()
var aircraft: Array[Aircraft] = []
var news_to: StringName = &""

var _next_number: int = 1
var _stepping: bool = false


## The real airport and every aircraft type that has a table.
static func at_airport(errors: PackedStringArray) -> FlightModule:
	var module := FlightModule.new()
	module.load_airport(errors)
	return module


func load_airport(errors: PackedStringArray) -> void:
	var ends: Array[AirportMap.RunwayEnd] = AirportMap.load_runway_ends(errors)
	var taxiways: Array[AirportMap.Shape] = AirportMap.load_layer("taxiways", errors)
	ground = GroundMap.at_airport(ends, errors)
	for end: AirportMap.RunwayEnd in ends:
		runways[end.name] = RunwayFrame.from_end(end, ground, taxiways)
	surfaces = Surface.load_all(errors)
	for type_id: String in AircraftType.all_ids():
		types[type_id] = AircraftType.load_type(type_id, errors)


func id() -> StringName:
	return &"flight"


func event_kinds() -> Array[StringName]:
	return [STEP, LAND, TAKE_OFF, GO_AROUND, REMOVE]


func command_types() -> Array[StringName]:
	return [LAND, TAKE_OFF, GO_AROUND, REMOVE, WEATHER]


func find(number: int) -> Aircraft:
	for each: Aircraft in aircraft:
		if each.number == number:
			return each
	return null


## Seconds until this aircraft crosses the threshold, 0 once it has, INF for one that is not on approach.
func seconds_to_threshold(number: int) -> float:
	var one: Aircraft = find(number)
	if one == null or one.pilot.phase not in [Pilot.Phase.APPROACH, Pilot.Phase.FLARE]:
		return INF
	return maxf(-one.pilot.wheels_along() / maxf(one.pilot.ground_speed(), 1.0), 0.0)


func handle(sim: Sim, event: SimEvent) -> void:
	if event.kind != STEP:
		var refusal: String = _carry_out(sim, event.kind, event.data)
		if refusal != "":
			push_error("%s for number %d: %s" % [event.kind, event.data.get("number", 0), refusal])
		return
	var gone: Array[Aircraft] = []
	for each: Aircraft in aircraft:
		if each.parked():
			continue
		var phase: int = each.pilot.phase
		each.tick(ground)
		if each.pilot.phase != phase:
			_tell_phase(sim, each)
		if each.pilot.phase == Pilot.Phase.ROLLOUT and each.pilot.leaves_at_exit and each.pilot.wheels_along() >= each.pilot.exit_place:
			_tell(sim, each, AT_EXIT, {"exit": each.pilot.exit_index, "state": each.handover()})
			gone.append(each)
		elif each.pilot.phase in [Pilot.Phase.CLIMB, Pilot.Phase.GO_AROUND] and _has_left(each):
			_tell(sim, each, GONE, {})
			gone.append(each)
	for each: Aircraft in gone:
		aircraft.erase(each)
	_stepping = false
	_keep_stepping(sim)


func apply(sim: Sim, command: Command) -> String:
	return _carry_out(sim, command.type, command.data)


func _carry_out(sim: Sim, what: StringName, data: Dictionary) -> String:
	match what:
		LAND:
			return _land(sim, data)
		TAKE_OFF:
			return _take_off(sim, data)
		WEATHER:
			return _change_weather(data)
	var one: Aircraft = find(data.get("number", 0) as int)
	if one == null:
		return "There is no such aircraft."
	if what == GO_AROUND:
		var refusal: String = one.pilot.go_around()
		if refusal == "":
			_tell_phase(sim, one)
		return refusal
	aircraft.erase(one)
	return ""


func _tell_phase(sim: Sim, one: Aircraft) -> void:
	match one.pilot.phase:
		Pilot.Phase.ROLLOUT:
			_tell(sim, one, TOUCHED_DOWN, {"exit": one.pilot.exit_index, "seconds": one.pilot.seconds_to_exit()})
		Pilot.Phase.CLIMB:
			_tell(sim, one, AIRBORNE, {})
		Pilot.Phase.GO_AROUND:
			_tell(sim, one, WENT_AROUND, {})


func _tell(sim: Sim, one: Aircraft, what: StringName, more: Dictionary) -> void:
	if news_to != &"":
		more["number"] = one.number
		more["what"] = String(what)
		sim.schedule(sim.now, news_to, more)


func save_state() -> Dictionary:
	var flights: Array[Dictionary] = []
	for each: Aircraft in aircraft:
		flights.append(each.to_dictionary())
	return {"next_number": _next_number, "stepping": _stepping, "weather": weather.to_dictionary(), "aircraft": flights}


func load_state(state: Dictionary) -> void:
	_next_number = state["next_number"]
	_stepping = state["stepping"]
	weather.change(state["weather"] as Dictionary)
	aircraft.clear()
	for values: Dictionary in state["aircraft"]:
		var type: AircraftType = types[values["type"]]
		var runway: RunwayFrame = runways[values["runway"]]
		var one := Aircraft.new(values["number"] as int, type, type.mass_landing, runway, weather, surfaces[weather.surface], 0)
		one.restore(values)
		aircraft.append(one)


func publish(_sim: Sim, snapshot: Snapshot) -> void:
	var picture := FlightPicture.new()
	picture.weather = Weather.from_dictionary(weather.to_dictionary())
	for each: Aircraft in aircraft:
		picture.aircraft.append(each.state())
		if each.report.touched:
			picture.landings[each.number] = SaveFields.read(each.report, LandingReport.STATE)
	snapshot.parts[id()] = picture


func _land(sim: Sim, data: Dictionary) -> String:
	var distance: float = data.get("distance", 7400.0)
	if distance < NEAREST_START or distance > FARTHEST_START:
		return "An approach starts 0.5 to 13 nautical miles before the runway."
	var refusal: String = _check_flight(data)
	if refusal != "":
		return refusal
	var one: Aircraft = _add(sim, data, true)
	if data.has("exits"):
		one.pilot.leave_at(data["exits"] as Array)
	one.pilot.begin_approach(one.air, distance)
	return ""


func _take_off(sim: Sim, data: Dictionary) -> String:
	var refusal: String = _check_flight(data)
	if refusal != "":
		return refusal
	var one: Aircraft = _add(sim, data, false)
	one.pilot.begin_takeoff(one.air, data.get("place", FIRST_PLACE - one.pilot.runway.displaced) as float, ground)
	return ""


func _check_flight(data: Dictionary) -> String:
	if not types.has(data.get("type", "")):
		return "Unknown aircraft type: %s." % data.get("type", "")
	if not runways.has(data.get("runway", "")):
		return "Unknown runway: %s." % data.get("runway", "")
	var type: AircraftType = types[data["type"]]
	var mass: float = data.get("mass", type.mass_landing)
	if mass < type.mass_empty or mass > type.mass_max_takeoff:
		return "This aircraft weighs between %.0f and %.0f kg." % [type.mass_empty, type.mass_max_takeoff]
	# a tower keeps the runway clear by itself, and lets an approach begin while others still use it
	if news_to != &"":
		return ""
	var runway: RunwayFrame = runways[data["runway"]]
	for each: Aircraft in aircraft:
		var place: float = runway.along(each.airframe.east, each.airframe.north)
		var on_it: bool = absf(runway.across(each.airframe.east, each.airframe.north)) < runway.width
		if each.airframe.on_ground and on_it and place > -runway.displaced - 100.0 and place < runway.length + 100.0:
			return "Runway %s is not clear." % runway.name
	return ""


## Mass, gusts and habits are drawn here, so the same save gives the same flight.
func _add(sim: Sim, data: Dictionary, landing: bool) -> Aircraft:
	var type: AircraftType = types[data["type"]]
	var chance: RandomNumberGenerator = sim.random.stream(&"flight")
	var middle: float = type.mass_landing if landing else type.mass_takeoff
	var spread: float = type.mass_landing_spread if landing else type.mass_takeoff_spread
	var heaviest: float = type.mass_max_landing if landing else type.mass_max_takeoff
	var mass: float = clampf(chance.randfn(middle, spread), type.mass_empty, heaviest)
	var number: int = data.get("number", _next_number)
	var one := Aircraft.new(number, type, data.get("mass", mass) as float, runways[data["runway"]], weather,
			surfaces[weather.surface], chance.randi())
	_next_number = maxi(_next_number, number + 1)
	one.callsign = data.get("callsign", "")
	one.paint = data.get("paint", "")
	one.pilot.draw_habits()
	aircraft.append(one)
	_keep_stepping(sim)
	return one


func _change_weather(data: Dictionary) -> String:
	var name: String = data.get("surface", weather.surface)
	if not surfaces.has(name):
		return "Unknown runway condition: %s." % name
	weather.change(data)
	for each: Aircraft in aircraft:
		each.airframe.surface = surfaces[name]
	return ""


func _keep_stepping(sim: Sim) -> void:
	if not _stepping and not aircraft.is_empty():
		_stepping = true
		sim.schedule(sim.now + Aircraft.TICK_MS, STEP, {}, STEP_PRIORITY)


func _has_left(one: Aircraft) -> bool:
	var runway: RunwayFrame = one.pilot.runway
	return one.airframe.above_ground > GONE_HEIGHT and runway.along(one.airframe.east, one.airframe.north) > GONE_DISTANCE
