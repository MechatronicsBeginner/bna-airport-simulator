extends TestCase
## Flights as the rest of the game sees them: commands in, pictures out, and saves that repeat exactly.

## Variables that are worked out again before they are used, so a save may leave them out.
const WORKED_OUT_AGAIN: Dictionary[String, Array] = {
	"Airframe": ["type", "surface", "legs", "scrapes", "near_ground", "inertia_roll", "inertia_pitch", "inertia_yaw",
		"r11", "r12", "r13", "r21", "r22", "r23", "r31", "r32", "r33",
		"_lift_zero", "_lift_max", "_drag_zero", "_static_left", "_static_right",
		"lift", "thrust_left", "thrust_right", "rolling_air", "roll_gain"],
	"Flex": ["_airframe"],
	"LandingLeg": ["x", "y", "z", "stroke", "air_length", "breakaway", "damping", "damping_in", "damping_out", "tyre_stiffness",
		"tyre_radius", "wheel_inertia", "air_exponent", "metering", "cornering", "force_along", "force_across"],
	"Air": ["weather", "gusts", "gust_strength", "density", "pressure_ratio", "speed_of_sound",
		"wind_north", "wind_east", "wind_down", "wind_roll"],
	"Pilot": ["airframe", "hands", "runway", "chance"],
	"Hands": ["airframe", "push", "_rate"],
	"LandingReport": [],
}


func _airport(master_seed: int = 3) -> Sim:
	var errors: PackedStringArray = []
	var sim := Sim.new(master_seed)
	sim.add_module(FlightModule.at_airport(errors))
	check(errors.is_empty(), "\n".join(errors))
	sim.start()
	return sim


func _picture(sim: Sim) -> FlightPicture:
	return sim.snapshot().parts[&"flight"]


func test_saves_list_every_variable() -> void:
	var lists: Dictionary[Script, PackedStringArray] = {
		Airframe: Airframe.STATE, LandingLeg: LandingLeg.STATE, Air: Air.STATE, Pilot: Pilot.STATE + Pilot.HABITS,
		Hands: Hands.STATE, LandingReport: LandingReport.STATE, Flex: Flex.STATE,
	}
	for script: Script in lists:
		var name: String = script.get_global_name()
		var known: Array = WORKED_OUT_AGAIN[name]
		var saved: PackedStringArray = lists[script]
		var real: PackedStringArray = []
		for property: Dictionary in script.get_script_property_list():
			if property["usage"] & PROPERTY_USAGE_SCRIPT_VARIABLE == 0:
				continue
			real.append(property["name"])
			check(property["name"] in saved or property["name"] in known, "%s.%s is neither saved nor listed here" % [name, property["name"]])
		for each: String in saved:
			check(each in real, "%s saves %s, which does not exist" % [name, each])


func test_a_landing_on_2l() -> void:
	var sim: Sim = _airport()
	equal(sim.submit(&"flight.weather", {"wind_from": 0.4, "wind_speed": 4.0}), "", "weather")
	equal(sim.submit(&"flight.land", {"type": "b738", "runway": "2L", "distance": 3000.0, "callsign": "BNA1"}), "", "landing")
	var first: AircraftState = _picture(sim).aircraft[0]
	equal(first.callsign, "BNA1", "callsign")
	equal(first.phase, "approach", "phase")
	sim.run_until(150 * SimTime.SECOND)
	var picture: FlightPicture = _picture(sim)
	equal(picture.aircraft.size(), 1, "the aircraft stays")
	equal(picture.aircraft[0].phase, "stopped", "phase at the end")
	var notes: Dictionary = picture.landings[1]
	within(notes["place"] as float, 150.0, 800.0, "touchdown point")
	within(notes["sink"] as float, 0.1, 2.5, "sink rate")
	equal(sim.submit(&"flight.land", {"type": "b738", "runway": "2L"}), "Runway 2L is not clear.", "second landing")
	equal(sim.submit(&"flight.remove", {"number": 1}), "", "removing it")
	equal(sim.submit(&"flight.land", {"type": "b738", "runway": "2L"}), "", "the next landing")


## 20L lies 18 m below the airport's zero height, where a leg must not feel ground that it read long ago.
func test_a_landing_on_low_ground() -> void:
	var sim: Sim = _airport(51)
	sim.submit(&"flight.land", {"type": "b738", "runway": "20L", "distance": 1500.0})
	sim.run_until(60 * SimTime.SECOND)
	var notes: Dictionary = _picture(sim).landings[1]
	within(notes["place"] as float, 150.0, 915.0, "touchdown place, m")
	within(notes["sink"] as float, 0.0, 3.05, "sink rate, m/s")
	check(not notes["tail_strike"] and not notes["pod_strike"], "only wheels touch the runway")


func test_wrong_commands_are_refused() -> void:
	var sim: Sim = _airport()
	for data: Dictionary in [
		{"type": "b999", "runway": "2L"}, {"type": "b738", "runway": "9"}, {"type": "b738", "runway": "2L", "distance": 10.0},
		{"type": "b738", "runway": "2L", "mass": 1000.0}, {},
	]:
		check(sim.submit(&"flight.land", data) != "", "accepted %s" % data)
	check(sim.submit(&"flight.go_around", {"number": 4}) != "", "accepted a go-around without an aircraft")
	check(sim.submit(&"flight.weather", {"surface": "lava"}) != "", "accepted a runway of lava")
	equal(sim.command_log.size(), 0, "refused commands are not kept")
	equal(sim.next_event_time(), -1, "nothing flies, so nothing waits")


func test_a_loaded_game_goes_on_exactly() -> void:
	# Late approach, flare, rollout and stop of one aircraft while another one takes off from a second runway.
	var original: Sim = _airport()
	original.submit(&"flight.weather", {"wind_from": 1.2, "wind_speed": 6.0, "wind_gust": 9.0})
	original.submit(&"flight.land", {"type": "b738", "runway": "2L", "distance": 1500.0})
	original.submit(&"flight.take_off", {"type": "b738", "runway": "2C"})
	var saves: Dictionary[int, PackedByteArray] = {}
	for second: int in [6, 17, 20, 21, 23, 40, 70]:
		original.run_until(second * SimTime.SECOND)
		saves[second] = var_to_bytes(original.save_state())
	original.run_until(90 * SimTime.SECOND)
	var expected: PackedByteArray = var_to_bytes(original.save_state())
	for second: int in saves:
		var loaded: Sim = _airport(99)
		loaded.load_state(bytes_to_var(saves[second]) as Dictionary)
		equal(var_to_bytes(loaded.save_state()) == saves[second], true, "loading at %d s and saving again" % second)
		loaded.run_until(90 * SimTime.SECOND)
		equal(var_to_bytes(loaded.save_state()) == expected, true, "loaded at %d s, 90 s later" % second)


func test_the_player_can_order_a_go_around() -> void:
	var sim: Sim = _airport()
	sim.submit(&"flight.land", {"type": "b738", "runway": "2L", "distance": 2000.0})
	sim.run_until(8 * SimTime.SECOND)
	equal(sim.submit(&"flight.go_around", {"number": 1}), "", "going around")
	sim.run_until(20 * SimTime.SECOND)
	equal(_picture(sim).aircraft[0].phase, "go-around", "phase")
	check(sim.submit(&"flight.go_around", {"number": 1}) != "", "it cannot go around twice")
	sim.run_until(240 * SimTime.SECOND)
	equal(_picture(sim).aircraft.size(), 0, "it has left")
	equal(sim.next_event_time(), -1, "and the steps have stopped")


func test_every_runway_end_can_be_used() -> void:
	var errors: PackedStringArray = []
	var module := FlightModule.at_airport(errors)
	equal(module.runways.size(), 8, "runway ends")
	for name: String in module.runways:
		var runway: RunwayFrame = module.runways[name]
		check(runway.exits.size() >= 2, "%s has %d exits" % [name, runway.exits.size()])
		check(runway.length > 2000.0, "%s is %.0f m long" % [name, runway.length])
		for i: int in runway.exits.size():
			within(runway.exits[i], 0.0, runway.length, "exit %d of %s" % [i, name])
