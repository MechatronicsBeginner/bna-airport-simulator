class_name SaveUpgrades
extends RefCounted
## Turns old saved games into the current format, one version at a time.
##
## When Sim.SAVE_VERSION goes up, add a step here and keep an old save under tests/saves so the
## tests keep opening it.


static func to_current(state: Dictionary, version: int) -> Dictionary:
	assert(version >= 1 and version <= Sim.SAVE_VERSION)
	if version < 2:
		_to_2(state)
	state["version"] = Sim.SAVE_VERSION
	return state


## Version 2 brought the timetable, the log book, skipping and flights by tables. Before, 22 flights an hour came day and night.
static func _to_2(state: Dictionary) -> void:
	var modules: Dictionary = state["modules"]
	if modules.has("flight"):
		(modules["flight"] as Dictionary).merge({"by_tables": false, "on_tables": []})
	if not modules.has("ops"):
		return
	var ops: Dictionary = modules["ops"]
	ops.merge({"steady": 22.0, "turned_away": 0, "problems": [], "pace": "watched", "turn": 0, "quick": {}, "book": {}, "pools": {}})
	for visit: Dictionary in ops["visits"]:
		# nobody had a time to be late for
		visit.merge({"due_in": visit["since"], "due_out": maxi(int(visit["ready_at"]), int(state["now"])), "is_problem": false, "services": {}, "critical": "", "cause": ""})
	for event: Array in state["queue"]["events"]:
		if event[3] == "ops.look":
			event[4] = {"turn": 0}
