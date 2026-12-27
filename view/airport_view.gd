class_name AirportView
extends Node3D
## The airport and the country around it: ground, roads, trees, buildings, lamps and the sky.

## `share` of the building work is done, and `doing` comes next.
signal progressed(share: float, doing: String)

## Whether the sun's shadows reach further when the camera is high up. A slow machine does without.
var far_shadows: bool = true

var _ground: Callable
var _terrain: TerrainView
var _grass: GrassView = null
var _daylight: Daylight
var _cones: WindConeView
var _traffic: TrafficView
var _crews: CrewView
var _ramp: RampTrafficView
var _riders: RidersView
var _stations: BusStationView
var _buildings: BuildingView
var _bridges: JetBridgeView
var _gates: GateView
var _hoses: HoseView
## Finished models and people are loaded once and shared by everything that shows them.
var _kit: KitModels = KitModels.new()
var _people: PeopleModels = PeopleModels.new()


## `ground` gives the height of the ground for east and north. Whoever makes this keeps the object behind it alive.
func _init(ground: Callable) -> void:
	name = "Airport"
	_ground = ground


## Builds everything, one part between two pictures, so that the loading screen keeps moving.
func build(with_grass: bool) -> void:
	var steps: Array[Array] = [
		["ground", func() -> void: _terrain = TerrainView.new(); add_child(_terrain)],
		["runways and taxiways", func() -> void: add_child(PavementView.new()); add_child(StandWearView.new(_ground))],
		["roads", func() -> void: add_child(RoadView.new())],
		["trees", func() -> void: add_child(TreeView.new())],
		["buildings", func() -> void: _add_buildings()],
		["jet bridges", func() -> void: _bridges = JetBridgeView.new(_kit); add_child(_bridges)],
		["the city around", func() -> void: add_child(CityView.new())],
		["lights and signs", func() -> void: _add_airfield()],
		["cars and trucks", func() -> void: _add_vehicles()],
		["people", func() -> void: _crews = CrewView.new(_people, _kit); add_child(_crews)],
		["ramp traffic", func() -> void: _add_ramp_traffic()],
		["bus passengers", func() -> void: _riders = RidersView.new(_people, _ramp); add_child(_riders)],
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


## Turns the wind cones. `from` is the heading the wind comes from in radians, `speed` in metres a second.
func set_wind(from: float, speed: float) -> void:
	_cones.set_wind(from, speed)


## Keeps the fine ground and the grass around the camera and moves traffic and people. Call it after the camera has moved.
## `moment` is the game time in seconds, so that they stop, crawl and hurry with the aircraft.
func follow(camera: Camera3D, moment: float) -> void:
	var ground: float = float(_ground.call(camera.position.x, -camera.position.z))
	_terrain.follow(camera)
	if _daylight != null:
		_daylight.follow(camera.position.y - ground if far_shadows else 0.0)
	_traffic.show_at(moment, camera.global_position)
	_kit.set_now(moment)
	_buildings.set_now(moment)
	_crews.show_at(moment, camera.global_position)
	_ramp.show_at(moment)
	_riders.show_at(moment, camera.global_position)
	_stations.show_open(_ramp.open_stops(moment))
	if _grass != null:
		_grass.follow(camera, ground)


## Shows the work at the gates: bridges and vehicles that drive to the aircraft and away again. `now` in seconds of game time.
func show_work(works: Dictionary[String, GateWork], now: float) -> void:
	_bridges.show_work(works, now)
	_gates.show_work(works, now)
	_hoses.show_work(works, now)
	_crews.show_work(works)


## Where a jet bridge drives and rings its bell.
func ringing() -> PackedVector3Array:
	return _bridges.ringing()


## Forgets what was before, after skipping time or loading a game.
func begin_again() -> void:
	_ramp.begin_again()


## Lets the vehicles on the ramp wait for aircraft that go these ways, and for the push tugs on their way home.
func let_pass(ways: Array[GiveWay.Way]) -> void:
	_ramp.let_pass(ways + _gates.ways_home(), _gates.tugs_on_their_way())


func _add_airfield() -> void:
	add_child(FixtureView.new(_ground))
	add_child(ApproachLightView.new())
	add_child(SignView.new(_ground))
	add_child(PapiView.new(_ground))
	add_child(AidView.new(_ground))
	_cones = WindConeView.new(_ground)
	add_child(_cones)


func _add_buildings() -> void:
	_buildings = BuildingView.new()
	add_child(_buildings)
	add_child(WallView.new(_kit))
	_add_stations()


func _add_stations() -> void:
	_stations = BusStationView.new(_kit)
	add_child(_stations)


func _add_ramp_traffic() -> void:
	_ramp = RampTrafficView.new(_kit, _people)
	add_child(_ramp)
	_gates = GateView.new(_kit, _people)
	add_child(_gates)


func _add_vehicles() -> void:
	add_child(CarParkView.new())
	add_child(VehicleView.new(_kit))
	_hoses = HoseView.new(_kit)
	add_child(_hoses)
	_traffic = TrafficView.new(_kit)
	_traffic.set_process(false)
	add_child(_traffic)
