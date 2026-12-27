extends SceneTree
## Works out all ways between runways, gates and waiting places, and keeps them in data/airport/taxi_routes.json. To be run after
## tools/ops/build_taxi.py: godot --headless --path . --script res://tools/ops/save_routes.gd

func _init() -> void:
	var errors: PackedStringArray = []
	var ops: OpsModule = OpsModule.new(FlightModule.at_airport(errors), errors)
	for error: String in errors:
		print(error)
	var began: int = Time.get_ticks_msec()
	ops.find_all_ways()
	ops.net.save_routes()
	print("found after %.0f s" % ((Time.get_ticks_msec() - began) / 1000.0))
	quit()
