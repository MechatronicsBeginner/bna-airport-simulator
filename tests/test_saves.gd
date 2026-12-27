extends TestCase
## Saved games: a game that was saved and loaded goes on exactly like one that never stopped, and old saves still open.

const FILE: String = "user://test.bnasave"
const OLD: String = "res://tests/saves/version_%d.bnasave"


## Six days without a break, and three days, saved to disk, loaded into a new game, and three more. Days go by quickly, and around the save the
## real tower and the real flights are at work. The long test milestone_ops_saves.gd does it without skipping.
func test_three_days_and_three_more_are_six() -> void:
	var unbroken: Sim = _airport(31)
	_play(unbroken, 3)
	var state: Dictionary = unbroken.save_state()
	equal(SaveFile.write(FILE, state), OK, "writing the save")
	var in_the_air: int = (unbroken.module(&"flight") as FlightModule).aircraft.size()
	_play(unbroken, 6)
	var loaded: Sim = _airport(1, false)
	loaded.load_state(SaveFile.read(FILE))
	check(var_to_bytes(loaded.save_state()) == var_to_bytes(state), "loading and saving again changes something")
	_play(loaded, 6)
	check(var_to_bytes(loaded.save_state()) == var_to_bytes(unbroken.save_state()), "the days after the save went differently")
	var ops: OpsModule = unbroken.module(&"ops") as OpsModule
	print("        %d in, %d out in six days; %d flew when the game was saved" % [ops.arrived, ops.departed, in_the_air])
	check(in_the_air > 0, "nobody was in the air at the save, so that is not tested")
	check(ops.departed > 1500, "only %d left in six days" % ops.departed)
	DirAccess.remove_absolute(FILE)


## Goes on to noon of a day after so many days: skipping most of it, and with the real flights in the last minutes.
static func _play(sim: Sim, days: int) -> void:
	sim.run_until(sim.now + 4 * SimTime.MINUTE)
	SkipAhead.new(sim, sim.module(&"ops") as OpsModule, SkipAhead.Goal.TIME, days * SimTime.DAY + 12 * SimTime.HOUR - 4 * SimTime.MINUTE).finish()
	sim.run_until(days * SimTime.DAY + 12 * SimTime.HOUR)


func test_old_saves_open() -> void:
	for version: int in range(1, Sim.SAVE_VERSION):
		var state: Dictionary = SaveFile.read(OLD % version)
		check(not state.is_empty(), "version %d does not open" % version)
		if state.is_empty():
			continue
		var sim: Sim = _airport(1, false)
		sim.load_state(state)
		var ops: OpsModule = sim.module(&"ops") as OpsModule
		var began: int = sim.now
		var left: int = ops.departed
		check(not ops.visits.is_empty(), "version %d has no aircraft" % version)
		sim.run_until(began + 6 * SimTime.MINUTE)
		check(ops.departed > left or ops.book.pushes.size() > 0, "nobody leaves in a game of version %d" % version)
		equal(ops.squeezed, 0, "aircraft without a free way")


func test_damaged_and_newer_files_are_refused() -> void:
	equal(SaveFile.read("user://no such file"), {}, "a missing file")
	var file: FileAccess = FileAccess.open(FILE, FileAccess.WRITE)
	file.store_32(SaveFile.MAGIC)
	file.store_32(Sim.SAVE_VERSION + 1)
	file.store_64(100)
	file.store_64(0)
	file.close()
	equal(SaveFile.read(FILE), {}, "a file from a newer game")
	DirAccess.remove_absolute(FILE)


static func _airport(seed_number: int, begins: bool = true) -> Sim:
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(seed_number)
	var flights: FlightModule = FlightModule.at_airport(errors)
	sim.add_module(flights)
	sim.add_module(OpsModule.new(flights, errors))
	if begins:
		sim.run_until(6 * SimTime.HOUR)
		sim.start()
	return sim
