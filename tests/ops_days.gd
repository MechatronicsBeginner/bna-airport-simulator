extends SceneTree
## Runs the airport for many random days on paper and looks for aircraft that touch or never get away. The wind turns every two hours, so the
## airport is turned around several times a day. Not part of the quick tests.
## usage: godot --headless --path . --script res://tests/ops_days.gd -- days=20 seed=1 hours=24 step=2 wind=1

func _init() -> void:
	var options: Dictionary[String, String] = {"days": "1", "seed": "1", "hours": "24", "step": "2", "wind": "1"}
	for argument: String in OS.get_cmdline_user_args():
		options[argument.get_slice("=", 0)] = argument.get_slice("=", 1)
	var step: int = int(float(options["step"]) * 1000.0)
	var bad: int = 0
	for day: int in int(options["days"]):
		var errors: PackedStringArray = []
		var sim: Sim = Sim.new(int(options["seed"]) + day)
		var flights: PaperFlights = PaperFlights.at_paper_airport(sim, errors)
		var ops: OpsModule = OpsModule.new(flights, errors)
		for error: String in errors:
			print(error)
		sim.add_module(flights)
		sim.add_module(ops)
		sim.start()
		var watch: OpsWatch = OpsWatch.new()
		var began: int = Time.get_ticks_msec()
		var end: int = int(float(options["hours"]) * 3600000.0)
		var worst_look: int = 0
		while sim.now < end:
			if options["wind"] == "1" and sim.now % 7200000 == 0:
				flights.weather.wind_from = sim.random.stream(&"test").randf_range(0.0, TAU)
				flights.weather.wind_speed = sim.random.stream(&"test").randf_range(0.0, 9.0)
			var before: int = Time.get_ticks_usec()
			sim.run_until(sim.now + step)
			worst_look = maxi(worst_look, Time.get_ticks_usec() - before)
			watch.look(ops, sim.snapshot().parts[&"ops"] as OpsPicture, sim.now, step / 1000.0)
		var lines: PackedStringArray = ["day %d: %d in, %d out, %d went around, %d turns, %d squeezed, %d touches, %d jumps" % [int(options["seed"]) + day, ops.arrived,
				ops.departed, ops.gone_around, ops.turned_around, ops.squeezed, watch.touches.size(), watch.jumps.size()],
				"longest way in %.0f s, out %.0f s; most on the ground %d, in one line %d; %.0f s of work, slowest step %.1f ms" % [watch.longest_in, watch.longest_out,
				watch.most_on_ground, watch.most_in_line, (Time.get_ticks_msec() - began) / 1000.0, worst_look / 1000.0]]
		print("; ".join(lines))
		for each: String in watch.touches.slice(0, 6) + watch.jumps.slice(0, 4):
			print("   ", each)
		if ops.squeezed > 0 or not watch.touches.is_empty() or not watch.jumps.is_empty():
			bad += 1
	print("%d of %s days bad" % [bad, options["days"]])
	quit()
