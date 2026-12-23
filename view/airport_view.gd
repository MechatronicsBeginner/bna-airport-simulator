class_name AirportView
extends Node3D
## The airport and the country around it: ground, roads, trees, buildings, lamps and the sky.

## `share` of the building work is done, and `doing` comes next.
signal progressed(share: float, doing: String)

var _ground: Callable
var _terrain: TerrainView
var _grass: GrassView = null
var _daylight: Daylight


## `ground` gives the height of the ground for east and north. Whoever makes this keeps the object behind it alive.
func _init(ground: Callable) -> void:
	name = "Airport"
	_ground = ground


## Builds everything, one part between two pictures, so that the loading screen keeps moving.
func build(with_grass: bool) -> void:
	var steps: Array[Array] = [
		["ground", func() -> void: _terrain = TerrainView.new(); add_child(_terrain)],
		["runways and taxiways", func() -> void: add_child(PavementView.new())],
		["roads", func() -> void: add_child(RoadView.new())],
		["trees", func() -> void: add_child(TreeView.new())],
		["buildings", func() -> void: add_child(BuildingView.new())],
		["lights", func() -> void: add_child(FixtureView.new(_ground)); add_child(ApproachLightView.new())],
	]
	if with_grass:
		steps.append(["grass", func() -> void: _grass = GrassView.new(_terrain.near_heights, _terrain.near_box); add_child(_grass)])
	for index: int in steps.size():
		progressed.emit(float(index) / steps.size(), steps[index][0] as String)
		await get_tree().process_frame
		(steps[index][1] as Callable).call()
	progressed.emit(1.0, "")


## Changes sky and sun, and wets the pavement. The sun's heading is in radians.
func set_daylight(sky: String, sun: float, strength: float, wet: bool) -> void:
	RenderingServer.global_shader_parameter_set(&"ground_wetness", 1.0 if wet else 0.0)
	if _daylight != null:
		_daylight.queue_free()
	_daylight = Daylight.new(sky, sun, strength, true)
	# a wet runway mirrors the aircraft
	_daylight.environment.ssr_enabled = wet
	add_child(_daylight)


## Keeps the fine ground and the grass around the camera. Call it after the camera has moved.
func follow(camera: Camera3D) -> void:
	_terrain.follow(camera)
	if _grass != null:
		_grass.follow(camera, float(_ground.call(camera.position.x, -camera.position.z)))
