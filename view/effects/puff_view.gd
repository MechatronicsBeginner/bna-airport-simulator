class_name PuffView
extends MultiMeshInstance3D
## Smoke from tyres that slide at touchdown, and the spray that wheels and reversers raise from a wet runway.
##
## Puffs are recorded once per tick and stay in the list, so any moment of the landing can be drawn again.

const MOST: int = 8192
const NOISE: String = "res://assets/effects/puff_noise.png"
## Joules of sliding friction that make one puff of smoke.
const PUFF_ENERGY: float = 7000.0
## Water flies up from this speed on, m/s, and thickest at the other one.
const SPRAY_FROM: float = 12.0
const SPRAY_FULL: float = 60.0
## The wind close to the ground, as a share of the wind at ten metres.
const LOW_WIND: float = 0.75
const WET: Array[String] = ["wet", "very wet"]

var _types: Dictionary[String, AircraftType]
var _ground: Callable
var _material: ShaderMaterial = ShaderMaterial.new()
var _next: int = 0
var _chance: RandomNumberGenerator = RandomNumberGenerator.new()
## Energy not yet turned into a puff, for each leg of each aircraft.
var _saved: Dictionary[int, PackedFloat64Array] = {}
## The shader counts seconds from here, because its numbers are too short for a whole day.
var _start: float = 0.0
## Time of the last tick, milliseconds, and the seconds since the one before it.
var _last: int = 0
var _tick: float = 0.0


## `ground` gives the height for east and north. Whoever makes this keeps the object behind it alive.
func _init(types: Dictionary[String, AircraftType], ground: Callable) -> void:
	name = "Puffs"
	_types = types
	_ground = ground
	var quad: QuadMesh = QuadMesh.new()
	quad.size = Vector2.ONE
	_material.shader = preload("res://view/effects/puff.gdshader")
	_material.set_shader_parameter("noise", load(NOISE))
	quad.material = _material
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.mesh = quad
	multimesh.instance_count = MOST
	multimesh.visible_instance_count = 0
	custom_aabb = AABB(Vector3(-4000.0, -100.0, -4000.0), Vector3(8000.0, 400.0, 8000.0))
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## Forgets everything. `time` is the present moment in milliseconds.
func clear(time: float) -> void:
	multimesh.visible_instance_count = 0
	_next = 0
	_saved.clear()
	_start = time
	_last = roundi(time)


## Adds what one tick of the simulation raised.
func record(snapshot: Snapshot) -> void:
	_tick = (snapshot.time - _last) / 1000.0
	_last = snapshot.time
	var picture: FlightPicture = snapshot.parts[&"flight"]
	var wet: bool = picture.weather.surface in WET
	for state: AircraftState in picture.aircraft:
		if state.leg_load[0] + state.leg_load[1] + state.leg_load[2] <= 0.0:
			continue
		var type: AircraftType = _types[state.type_id]
		var speed: Vector3 = Vector3(state.velocity_east, state.velocity_up, -state.velocity_north)
		if not _saved.has(state.number):
			_saved[state.number] = PackedFloat64Array([0.0, 0.0, 0.0])
		for leg: int in 3:
			if state.leg_load[leg] <= 0.0:
				continue
			if wet:
				# the water cools the rubber, so there is spray instead of smoke
				_spray(_contact(state, type, leg), speed, snapshot.time)
				continue
			var saved: float = _saved[state.number][leg] + state.skid_power[leg] * _tick
			while saved > PUFF_ENERGY:
				saved -= PUFF_ENERGY
				_smoke(_contact(state, type, leg), speed, snapshot.time)
			_saved[state.number][leg] = saved
		if wet and state.reverser_left > 0.5:
			for side: float in [-1.0, 1.0]:
				_blow(state, type, side, speed, snapshot.time)


## Draws the puffs as they are at this time, in milliseconds.
func show_time(time: float, weather: Weather) -> void:
	_material.set_shader_parameter("now", (time - _start) / 1000.0)
	var blow: float = -weather.wind_speed * LOW_WIND
	_material.set_shader_parameter("wind", Vector3(sin(weather.wind_from) * blow, 0.0, -cos(weather.wind_from) * blow))


func _smoke(place: Vector3, speed: Vector3, time: int) -> void:
	var across: Vector3 = Vector3(-speed.z, 0.0, speed.x).normalized()
	place += across * _chance.randf_range(-0.6, 0.6) - speed * _chance.randf() * _tick
	# the turning wheel and the air behind it drag the smoke along
	var first: Vector3 = speed * _chance.randf_range(0.15, 0.4) + across * _chance.randf_range(-3.0, 3.0) + Vector3.UP * _chance.randf_range(0.0, 2.5)
	_add(place, first, time, _chance.randf_range(3.0, 6.0), 0.35, _chance.randf_range(1.8, 4.0), 0.6)


func _spray(place: Vector3, speed: Vector3, time: int) -> void:
	var share: float = clampf((speed.length() - SPRAY_FROM) / (SPRAY_FULL - SPRAY_FROM), 0.0, 1.0)
	if share <= 0.0:
		return
	var across: Vector3 = Vector3(-speed.z, 0.0, speed.x).normalized()
	place += across * _chance.randf_range(-0.5, 0.5) - speed * _chance.randf() * _tick
	var first: Vector3 = speed * _chance.randf_range(0.3, 0.6) + across * _chance.randf_range(-6.0, 6.0) + Vector3.UP * _chance.randf_range(1.0, 7.0) * share
	_add(place, first, time, _chance.randf_range(0.9, 2.4), 0.7, _chance.randf_range(1.5, 3.5) * (0.4 + 0.6 * share), 0.05 + 0.17 * share, true)


## Reversed air hits the wet ground ahead of the engine and throws a mist up beside the fuselage.
func _blow(state: AircraftState, type: AircraftType, side: float, speed: Vector3, time: int) -> void:
	var share: float = clampf((state.fan_left - 0.3) / 0.4, 0.0, 1.0) * clampf(speed.length() / 40.0, 0.0, 1.0)
	if share <= 0.0:
		return
	var place: Vector3 = _world(state, Vector3(5.0 + _chance.randf_range(-2.0, 2.0), side * type.engine_side + _chance.randf_range(-1.5, 1.5), 0.0))
	place.y = float(_ground.call(place.x, -place.z)) + 0.4
	var across: Vector3 = Vector3(-speed.z, 0.0, speed.x).normalized()
	var first: Vector3 = speed * _chance.randf_range(0.8, 1.2) + across * side * _chance.randf_range(2.0, 10.0) + Vector3.UP * _chance.randf_range(2.0, 9.0)
	_add(place, first, time, _chance.randf_range(1.2, 2.6), 0.9, _chance.randf_range(2.5, 5.0), 0.11 * share, true)


func _add(place: Vector3, first: Vector3, time: int, life: float, radius: float, growth: float, cover: float, spray: bool = false) -> void:
	var born: float = (time - _start) / 1000.0
	var numbers: Basis = Basis(first, Vector3(born, life, radius), Vector3(growth, cover, _chance.randf_range(0.0, 0.999) + (1.0 if spray else 0.0)))
	multimesh.set_instance_transform(_next, Transform3D(numbers, place))
	_next = (_next + 1) % MOST
	multimesh.visible_instance_count = maxi(multimesh.visible_instance_count, _next if _next > 0 else MOST)


## Where this leg's tyres touch the ground.
func _contact(state: AircraftState, type: AircraftType, leg: int) -> Vector3:
	var nose: bool = leg == 2
	var along: float = type.wheelbase - type.main_back() if nose else -type.main_back()
	var across: float = 0.0 if nose else (-0.5 if leg == 0 else 0.5) * type.track
	var place: Vector3 = _world(state, Vector3(along, across, type.leg_hang(nose)))
	place.y = float(_ground.call(place.x, -place.z)) + 0.1
	return place


## A point fixed to the aircraft (forward, right, down from its centre of gravity) in the world.
static func _world(state: AircraftState, point: Vector3) -> Vector3:
	var turned: Vector3 = Quaternion(state.turn_x, state.turn_y, state.turn_z, state.turn_w) * point
	return Vector3(state.east + turned.y, state.height - turned.z, -(state.north + turned.x))
