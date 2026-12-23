extends TestCase
## The simulation core: order of events, repeatability, saving and loading.


## A stand-in module: planes that arrive at random and leave again. It uses events, random
## numbers and commands, so it exercises everything a real module will.
class Toy extends SimModule:
	var log: Array[Array] = []
	var parked: Dictionary[int, int] = {}
	var arrivals: int = 0
	var mean_gap: float = 600.0

	func id() -> StringName:
		return &"toy"

	func event_kinds() -> Array[StringName]:
		return [&"toy_arrive", &"toy_leave"]

	func command_types() -> Array[StringName]:
		return [&"toy_gap"]

	func start(sim: Sim) -> void:
		sim.schedule(0, &"toy_arrive")

	func handle(sim: Sim, event: SimEvent) -> void:
		var chance: RandomNumberGenerator = sim.random.stream(&"toy")
		if event.kind == &"toy_arrive":
			arrivals += 1
			var leave: int = sim.now + SimTime.from_seconds(chance.randf_range(1800.0, 5400.0))
			parked[arrivals] = sim.schedule(leave, &"toy_leave", {"plane": arrivals})
			sim.schedule(sim.now + SimTime.from_seconds(chance.randf_range(0.2, 1.8) * mean_gap), &"toy_arrive")
		else:
			parked.erase(event.data["plane"])
		log.append([sim.now, String(event.kind), arrivals, parked.size()])

	func apply(_sim: Sim, command: Command) -> String:
		if command.data["seconds"] <= 0.0:
			return "The gap must be positive"
		mean_gap = command.data["seconds"]
		return ""

	func save_state() -> Dictionary:
		return {"log": log.duplicate(true), "parked": Dictionary(parked), "arrivals": arrivals, "gap": mean_gap}

	func load_state(state: Dictionary) -> void:
		log.assign(state["log"])
		parked.assign(state["parked"])
		arrivals = state["arrivals"]
		mean_gap = state["gap"]


func _new_game(master_seed: int) -> Sim:
	var sim := Sim.new(master_seed)
	sim.add_module(Toy.new())
	return sim


func test_an_empty_day_runs() -> void:
	var sim := Sim.new()
	sim.start()
	equal(sim.run_until(SimTime.at(2)), 0, "events in an empty day")
	equal(sim.now, SimTime.DAY, "clock after a day")


func test_events_run_in_order_of_time_then_priority_then_id() -> void:
	var queue := EventQueue.new()
	queue.add(500, &"d")
	queue.add(100, &"b")
	queue.add(100, &"c")
	queue.add(100, &"a", {}, 0)
	var dropped: int = queue.add(200, &"never")
	queue.cancel(dropped)
	var order: String = ""
	while queue.size() > 0:
		order += String(queue.pop().kind)
	equal(order, "abcd", "order")
	equal(queue.next_time(), -1, "time of the next event in an empty queue")


func test_the_same_seed_repeats_and_another_differs() -> void:
	var logs: Array[Array] = []
	for master_seed: int in [7, 7, 8]:
		var sim: Sim = _new_game(master_seed)
		sim.start()
		sim.run_until(SimTime.at(3))
		logs.append((sim.module(&"toy") as Toy).log)
	check(logs[0].size() > 300, "two days should hold hundreds of events, got %d" % logs[0].size())
	check(logs[0] == logs[1], "the same seed gave two different games")
	check(logs[0] != logs[2], "two seeds gave the same game")


func test_streams_do_not_disturb_each_other() -> void:
	var alone := RandomStreams.new(42)
	var together := RandomStreams.new(42)
	var first: Array[float] = []
	var second: Array[float] = []
	for i: int in 20:
		first.append(alone.stream(&"wind").randf())
		together.stream(&"bags").randf()
		second.append(together.stream(&"wind").randf())
	check(first == second, "using one stream changed another")


## Three days, save, load, three more days must equal six days without a break, exactly.
func test_a_saved_game_continues_exactly() -> void:
	var unbroken: Sim = _new_game(11)
	unbroken.start()
	unbroken.run_until(SimTime.at(2, 9))
	unbroken.submit(&"toy_gap", {"seconds": 240.0})
	unbroken.run_until(SimTime.at(7))

	var first: Sim = _new_game(11)
	first.start()
	first.run_until(SimTime.at(2, 9))
	first.submit(&"toy_gap", {"seconds": 240.0})
	first.run_until(SimTime.at(4))
	var path: String = OS.get_cache_dir().path_join("bna_test_%d.bnasave" % OS.get_process_id())
	equal(SaveFile.write(path, first.save_state()), OK, "writing the save")
	var state: Dictionary = SaveFile.read(path)
	DirAccess.remove_absolute(path)
	var second: Sim = _new_game(999)
	second.load_state(state)
	second.run_until(SimTime.at(7))

	equal(var_to_bytes(second.save_state()), var_to_bytes(unbroken.save_state()), "state after six days")


func test_a_damaged_save_is_refused() -> void:
	var path: String = OS.get_cache_dir().path_join("bna_damaged_%d.bnasave" % OS.get_process_id())
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string("this is not a saved game at all")
	file.close()
	equal(SaveFile.read(path), {}, "a damaged file")
	equal(SaveFile.read(path + "missing"), {}, "a missing file")
	DirAccess.remove_absolute(path)


func test_a_refused_command_changes_nothing() -> void:
	var sim: Sim = _new_game(1)
	check(sim.submit(&"toy_gap", {"seconds": -5.0}) != "", "a bad command was accepted")
	check(sim.submit(&"nonsense") != "", "an unknown command was accepted")
	equal(sim.command_log.size(), 0, "commands in the log")


func test_time_reads_as_a_clock() -> void:
	equal(SimTime.text(SimTime.at(3, 14, 5, 9)), "Day 3, 14:05:09", "clock text")
	equal(SimTime.season_of(SimTime.at(92)), 2, "season of day 92")
