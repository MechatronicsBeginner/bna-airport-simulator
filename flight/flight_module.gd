class_name FlightModule
extends SimModule
## Every aircraft that flies by the full physics: on approach, landing, stopped on a runway or taking off.
##
## One event every 16 ms moves all of them. While nobody flies, there are no events. Who runs the airport brings aircraft in and takes them
## over again with events, and hears what happens to them if `news_to` names the kind of event for that.
##
## While time is skipped, flights follow the tables that the same physics has filled. Whoever is in the air when somebody looks again goes over
## to the physics, except those that are too close to the ground for that: they end as they began.

const STEP: StringName = &"flight.step"
const STEP_PRIORITY: int = 4
const LAND: StringName = &"flight.land"
const TAKE_OFF: StringName = &"flight.take_off"
const GO_AROUND: StringName = &"flight.go_around"
const REMOVE: StringName = &"flight.remove"
const WEATHER: StringName = &"flight.weather"
## With "on": from now on nobody watches, or somebody does again. With "clear": somebody else decides what becomes of all flights.
const BY_TABLES: StringName = &"flight.by_tables"
## The next moment in the plan of somebody who follows the tables.
const TABLE: StringName = &"flight.table"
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
## Those who follow the tables.
var on_tables: Array[TableFlight] = []
var by_tables: bool = false
var tables: Dictionary[String, FlightTables] = {}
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
		tables[type_id] = FlightTables.load_tables(type_id, errors)


func id() -> StringName:
	return &"flight"


func event_kinds() -> Array[StringName]:
	return [STEP, LAND, TAKE_OFF, GO_AROUND, REMOVE, BY_TABLES, TABLE]


func command_types() -> Array[StringName]:
	return [LAND, TAKE_OFF, GO_AROUND, REMOVE, WEATHER, BY_TABLES]


func find(number: int) -> Aircraft:
	for each: Aircraft in aircraft:
		if each.number == number:
			return each
	return null


func find_on_tables(number: int) -> TableFlight:
	for each: TableFlight in on_tables:
		if each.number == number:
			return each
	return null


## Seconds until this aircraft crosses the threshold, 0 once it has, INF for one that is not on approach. `now` is in milliseconds.
func seconds_to_threshold(number: int, now: int) -> float:
	var one: Aircraft = find(number)
	if one == null:
		var other: TableFlight = find_on_tables(number)
		return INF if other == null or other.leaves or now >= other.touches else maxf((other.over - now) / 1000.0, 0.0)
	if one.pilot.phase not in [Pilot.Phase.APPROACH, Pilot.Phase.FLARE]:
		return INF
	return maxf(-one.pilot.wheels_along() / maxf(one.pilot.ground_speed(), 1.0), 0.0)


func handle(sim: Sim, event: SimEvent) -> void:
	if event.kind == TABLE:
		_go_on(sim, event.data)
		return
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
		elif each.pilot.phase in [Pilot.Phase.CLIMB, Pilot.Phase.GO_AROUND] and has_left(each):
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
		BY_TABLES:
			if data.get("clear", false):
				aircraft.clear()
				on_tables.clear()
			_change_to(sim, bool(data["on"]))
			return ""
	var one: Aircraft = find(data.get("number", 0) as int)
	if one == null:
		return _carry_out_on_tables(sim, what, data.get("number", 0) as int)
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
	_say(sim, one.number, what, more)


func save_state() -> Dictionary:
	var flights: Array[Dictionary] = []
	for each: Aircraft in aircraft:
		flights.append(each.to_dictionary())
	var followers: Array[Dictionary] = []
	for each: TableFlight in on_tables:
		followers.append(each.to_dictionary())
	return {"next_number": _next_number, "stepping": _stepping, "weather": weather.to_dictionary(), "aircraft": flights,
		"by_tables": by_tables, "on_tables": followers}


func load_state(state: Dictionary) -> void:
	_next_number = state["next_number"]
	_stepping = state["stepping"]
	weather.change(state["weather"] as Dictionary)
	by_tables = state["by_tables"]
	on_tables.clear()
	for values: Dictionary in state["on_tables"]:
		on_tables.append(TableFlight.from_dictionary(values))
	aircraft.clear()
	for values: Dictionary in state["aircraft"]:
		var type: AircraftType = types[values["type"]]
		var runway: RunwayFrame = runways[values["runway"]]
		var one := Aircraft.new(values["number"] as int, type, type.mass_landing, runway, weather, surfaces[weather.surface], 0)
		one.restore(values)
		aircraft.append(one)


func publish(sim: Sim, snapshot: Snapshot) -> void:
	var picture := FlightPicture.new()
	picture.weather = Weather.from_dictionary(weather.to_dictionary())
	for each: Aircraft in aircraft:
		picture.aircraft.append(each.state())
		if each.report.touched:
			picture.landings[each.number] = SaveFields.read(each.report, LandingReport.STATE)
	for each: TableFlight in on_tables:
		picture.aircraft.append(each.state_at(sim.now, types[each.type_id], runways[each.runway], ground))
	snapshot.parts[id()] = picture


func _land(sim: Sim, data: Dictionary) -> String:
	var distance: float = data.get("distance", 7400.0)
	if distance < NEAREST_START or distance > FARTHEST_START:
		return "An approach starts 0.5 to 13 nautical miles before the runway."
	var refusal: String = _check_flight(data)
	if refusal != "":
		return refusal
	if by_tables:
		_plan_landing(sim, _add_to_tables(sim, data, true), distance)
		return ""
	var one: Aircraft = _add(sim, data, true)
	if data.has("exits"):
		one.pilot.leave_at(data["exits"] as Array)
	one.pilot.begin_approach(one.air, distance)
	return ""


func _take_off(sim: Sim, data: Dictionary) -> String:
	var refusal: String = _check_flight(data)
	if refusal != "":
		return refusal
	var place: float = data.get("place", FIRST_PLACE - runways[data["runway"]].displaced)
	if by_tables:
		_plan_takeoff(sim, _add_to_tables(sim, data, false), place)
		return ""
	var one: Aircraft = _add(sim, data, false)
	one.pilot.begin_takeoff(one.air, place, ground)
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
	var mass: float = _draw_mass(type, chance, landing)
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


static func _draw_mass(type: AircraftType, chance: RandomNumberGenerator, landing: bool) -> float:
	var middle: float = type.mass_landing if landing else type.mass_takeoff
	var spread: float = type.mass_landing_spread if landing else type.mass_takeoff_spread
	var heaviest: float = type.mass_max_landing if landing else type.mass_max_takeoff
	return clampf(chance.randfn(middle, spread), type.mass_empty, heaviest)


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


static func has_left(one: Aircraft) -> bool:
	var runway: RunwayFrame = one.pilot.runway
	return one.airframe.above_ground > GONE_HEIGHT and runway.along(one.airframe.east, one.airframe.north) > GONE_DISTANCE


# Flights that follow the tables

func _add_to_tables(sim: Sim, data: Dictionary, landing: bool) -> TableFlight:
	var one: TableFlight = TableFlight.new()
	one.number = data.get("number", _next_number)
	_next_number = maxi(_next_number, one.number + 1)
	one.type_id = data["type"]
	one.runway = data["runway"]
	one.callsign = data.get("callsign", "")
	one.paint = data.get("paint", "")
	one.mass = data.get("mass", _draw_mass(types[one.type_id], sim.random.stream(&"flight"), landing))
	one.exits = data.get("exits", [])
	on_tables.append(one)
	return one


func _landing_of(one: TableFlight) -> FlightTables.Landing:
	var heading: float = runways[one.runway].heading
	return tables[one.type_id].landing(one.mass, weather.headwind(heading), weather.crosswind(heading), weather.surface)


func _plan_landing(sim: Sim, one: TableFlight, metres: float) -> void:
	var table: FlightTables.Landing = _landing_of(one)
	one.distance = metres
	one.begins = sim.now
	one.over = sim.now + SimTime.from_seconds(TableFlight.approach_time(table, metres))
	one.speed = table.touchdown_speed
	one.along = table.touchdown
	one.touches = one.over + SimTime.from_seconds(table.touchdown_after)
	var chance: RandomNumberGenerator = sim.random.stream(&"flight")
	if chance.randf() < table.around:
		_then(sim, one, WENT_AROUND, one.over)
		return
	_plan_roll(one, table, chance.randfn(0.0, table.roll_spread))
	_then(sim, one, TOUCHED_DOWN, one.touches)


## From the touchdown to the exit. The table knows one exit. To another one the aircraft rolls on with the speed that it has there, or it is
## there that much sooner.
func _plan_roll(one: TableFlight, table: FlightTables.Landing, more: float) -> void:
	var first: float = FlightTables.EXIT
	one.end_speed = table.exit_speed
	if not one.exits.is_empty():
		first = float(one.exits[0][0])
		one.end_speed = float(one.exits[0][1])
	one.place = first - types[one.type_id].wheelbase
	var takes: float = table.roll + (first - FlightTables.EXIT) / table.exit_speed + clampf(more, -2.0 * table.roll_spread, 2.0 * table.roll_spread)
	one.ends = one.over + SimTime.from_seconds(maxf(takes, table.touchdown_after + 1.0))


func _plan_takeoff(sim: Sim, one: TableFlight, middle: float) -> void:
	var table: FlightTables.Takeoff = tables[one.type_id].takeoff(one.mass, weather.headwind(runways[one.runway].heading), weather.surface)
	var spread: float = table.airborne_spread
	var takes: float = table.airborne + clampf(sim.random.stream(&"flight").randfn(0.0, spread), -2.0 * spread, 2.0 * spread)
	one.leaves = true
	one.begins = sim.now
	one.along = middle - types[one.type_id].main_back()
	one.place = one.along + table.run
	one.speed = table.speed
	one.touches = sim.now + SimTime.from_seconds(takes)
	one.ends = one.touches + SimTime.from_seconds(table.gone)
	_then(sim, one, AIRBORNE, one.touches)


## It climbs away from where it is now.
func _plan_climb(sim: Sim, one: TableFlight, metres: float, height: float, speed: float) -> void:
	one.leaves = true
	one.place = metres
	one.height = height
	one.speed = speed
	one.touches = sim.now
	var farther: float = GONE_DISTANCE - metres
	one.ends = sim.now + SimTime.from_seconds(maxf(farther / maxf(speed, 1.0), (GONE_HEIGHT - height) / TableFlight.CLIMB_RATE))
	_then(sim, one, GONE, one.ends)


func _then(sim: Sim, one: TableFlight, what: StringName, when: int) -> void:
	one.round += 1
	sim.schedule(maxi(when, sim.now), TABLE, {"number": one.number, "what": String(what), "round": one.round})


func _go_on(sim: Sim, data: Dictionary) -> void:
	var one: TableFlight = find_on_tables(data["number"] as int)
	if one == null or one.round != int(data["round"]):
		return
	match StringName(str(data["what"])):
		WENT_AROUND:
			_break_off(sim, one)
		TOUCHED_DOWN:
			_say(sim, one.number, TOUCHED_DOWN, {"exit": one.exit_index, "seconds": (one.ends - sim.now) / 1000.0})
			_then(sim, one, AT_EXIT, one.ends)
		AT_EXIT:
			on_tables.erase(one)
			if not one.exits.is_empty():
				_say(sim, one.number, AT_EXIT, {"exit": one.exit_index, "state": _handover(one)})
		AIRBORNE:
			_say(sim, one.number, AIRBORNE, {})
			_then(sim, one, GONE, one.ends)
		GONE:
			on_tables.erase(one)
			_say(sim, one.number, GONE, {})


## As Aircraft.handover() says it.
func _handover(one: TableFlight) -> Dictionary:
	var type: AircraftType = types[one.type_id]
	var frame: RunwayFrame = runways[one.runway]
	var middle: float = one.place + type.main_back()
	return {"east": frame.east_at(middle, 0.0), "north": frame.north_at(middle, 0.0), "heading": frame.heading, "speed": one.end_speed,
		"mass": one.mass, "flaps": TableFlight.LANDING_FLAPS, "spoiler": 1.0, "fan": type.fan_idle_ground, "apu": 0.0, "wheels": 0.0}


func _break_off(sim: Sim, one: TableFlight) -> void:
	var metres: float = one.on_approach(sim.now)[0]
	one.goes_around = true
	_say(sim, one.number, WENT_AROUND, {})
	_plan_climb(sim, one, -metres, Pilot.CROSSING_HEIGHT + metres * tan(TableFlight.GLIDE), one.speed + TableFlight.FASTER)


func _carry_out_on_tables(sim: Sim, what: StringName, number: int) -> String:
	var one: TableFlight = find_on_tables(number)
	if one == null:
		return "There is no such aircraft."
	if what == GO_AROUND:
		if one.leaves or sim.now >= one.touches:
			return "This aircraft is not on approach."
		_break_off(sim, one)
		return ""
	on_tables.erase(one)
	return ""


func _change_to(sim: Sim, on: bool) -> void:
	if on == by_tables:
		return
	by_tables = on
	if on:
		for each: Aircraft in aircraft:
			if not each.parked():
				_follow_tables(sim, each)
		aircraft = aircraft.filter(func(each: Aircraft) -> bool: return each.parked())
		return
	for each: TableFlight in on_tables.duplicate():
		if each.leaves or each.over - sim.now < NEAREST_START / (each.speed + TableFlight.FASTER) * 1000.0:
			continue
		on_tables.erase(each)
		var metres: float = each.on_approach(sim.now)[0]
		_land(sim, {"number": each.number, "type": each.type_id, "runway": each.runway, "callsign": each.callsign, "paint": each.paint,
			"mass": each.mass, "distance": clampf(metres, NEAREST_START, FARTHEST_START)}.merged({"exits": each.exits} if not each.exits.is_empty() else {}))


## Keeps what an aircraft has done so far and lets it finish by the tables.
func _follow_tables(sim: Sim, from: Aircraft) -> void:
	var pilot: Pilot = from.pilot
	var one: TableFlight = _add_to_tables(sim, {"number": from.number, "type": from.airframe.type.id, "runway": pilot.runway.name,
		"callsign": from.callsign, "paint": from.paint, "mass": from.airframe.mass}, true)
	for index: int in pilot.exits.size():
		one.exits.append([pilot.exits[index] + from.airframe.type.wheelbase, pilot.exit_speeds[index]])
	var along: float = pilot.wheels_along()
	var speed: float = pilot.ground_speed()
	match pilot.phase:
		Pilot.Phase.APPROACH:
			_plan_landing(sim, one, maxf(-along, 0.0))
		Pilot.Phase.FLARE:
			_plan_landing(sim, one, maxf(-along, 0.0))
			one.touches = sim.now + SimTime.SECOND
			_then(sim, one, TOUCHED_DOWN, one.touches)
		Pilot.Phase.ROLLOUT, Pilot.Phase.STOPPED:
			one.begins = sim.now
			one.over = sim.now
			one.touches = sim.now
			one.along = along
			one.speed = speed
			one.place = pilot.exit_place
			one.end_speed = pilot.exit_speed
			one.ends = sim.now + SimTime.from_seconds(pilot.seconds_to_exit())
			_then(sim, one, AT_EXIT, one.ends)
		Pilot.Phase.LINED_UP, Pilot.Phase.TAKEOFF_ROLL:
			_plan_takeoff(sim, one, along + from.airframe.type.main_back())
			# the share of the table's run that it has behind it shows in its speed
			var left: float = clampf(1.0 - speed / one.speed, 0.0, 1.0)
			one.touches = sim.now + int((one.touches - sim.now) * left)
			one.place = along + (one.place - along) * left
			one.ends = one.touches + SimTime.from_seconds(tables[one.type_id].takeoff(one.mass, 0.0, weather.surface).gone)
			_then(sim, one, AIRBORNE, one.touches)
		_:
			one.goes_around = pilot.phase == Pilot.Phase.GO_AROUND
			_plan_climb(sim, one, along, maxf(from.airframe.main_wheel_height(), 0.0), speed)


func _say(sim: Sim, number: int, what: StringName, more: Dictionary) -> void:
	if news_to != &"":
		more["number"] = number
		more["what"] = String(what)
		sim.schedule(sim.now, news_to, more)
