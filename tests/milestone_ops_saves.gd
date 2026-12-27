extends TestCase
## Six days with the real tower, unbroken and with a save in the middle. Flights follow their tables, except around the save.

const SaveTest: GDScript = preload("res://tests/test_saves.gd")
const WATCHED: int = 10 * SimTime.MINUTE


func test_three_whole_days_and_three_more_are_six() -> void:
	var unbroken: Sim = SaveTest._airport(41)
	_play(unbroken, 3)
	var state: PackedByteArray = var_to_bytes(unbroken.save_state())
	_play(unbroken, 6)
	var loaded: Sim = SaveTest._airport(1, false)
	loaded.load_state(bytes_to_var(state) as Dictionary)
	_play(loaded, 6)
	check(var_to_bytes(loaded.save_state()) == var_to_bytes(unbroken.save_state()), "the days after the save went differently")
	var ops: OpsModule = unbroken.module(&"ops") as OpsModule
	print("        %d in, %d out in six days" % [ops.arrived, ops.departed])
	equal(ops.squeezed, 0, "aircraft without a free way")


static func _play(sim: Sim, days: int) -> void:
	sim.run_until(sim.now + WATCHED)
	sim.submit(OpsModule.PACE, {"pace": OpsModule.BY_TABLES})
	sim.run_until(days * SimTime.DAY + 12 * SimTime.HOUR - WATCHED)
	sim.submit(OpsModule.PACE, {"pace": OpsModule.WATCHED})
	sim.run_until(days * SimTime.DAY + 12 * SimTime.HOUR)
