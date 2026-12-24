class_name TrafficView
extends Node3D
## Cars and trucks that drive along I-40, Murfreesboro Pike and Donelson Pike. Scenery only: nothing in the simulation knows of them.
## Every lane holds vehicles at a fixed speed, and only those near the camera are moved and drawn.

const TABLE: String = "res://assets/vehicles/lanes.tsv"
const SEED: int = 40
## Metres between the points of a lane, and between vehicles.
const STEP: float = 4.0
const GAP_LEAST: float = 40.0
const GAP_MOST: float = 150.0
const MOST: int = 400
const DETAIL: float = 220.0
const REACH: float = 3000.0
const KINDS: PackedStringArray = ["saloon", "suv", "pickup", "van", "boxtruck", "semi", "shuttle"]
## Finished models that are ready before the first one comes near, of each kind.
const READY: int = 16
const AGE: float = 0.12
## How often each kind is met, on the pikes and on the motorway.
const SHARES: PackedFloat32Array = [0.33, 0.36, 0.17, 0.07, 0.04, 0.02, 0.01]
const MOTORWAY_SHARES: PackedFloat32Array = [0.29, 0.31, 0.14, 0.05, 0.07, 0.14, 0.0]
const MOTORWAY_SPEED: float = 27.0
const WINTER: PackedInt32Array = [0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 4, 5, 6]
## Vehicles checked for nearness in one frame.
const CHECKS: int = 40

var _points: Array[PackedVector3Array] = []
## For each lane: the way ahead at each of its points.
var _ahead: Array[PackedVector3Array] = []
var _speed: PackedFloat32Array = PackedFloat32Array()
var _lane: PackedInt32Array = PackedInt32Array()
var _start: PackedFloat32Array = PackedFloat32Array()
var _kind: PackedInt32Array = PackedInt32Array()
var _paint: PackedColorArray = PackedColorArray()
var _near: PackedByteArray = PackedByteArray()
var _drawn: PackedInt32Array = PackedInt32Array()
var _buffers: Array[PackedFloat32Array] = []
var _many: Array[MultiMesh] = []
var _kit: KitModels
## For each kind: the finished models, whose wheels turn. None for a kind that has only a plain one.
var _pools: Array[Array] = []
var _used: PackedInt32Array = PackedInt32Array()
var _time: float = 0.0
var _reach: float = REACH
var _checked: int = 0
var _seen_from: Vector3 = Vector3(INF, INF, INF)


func _init(kit: KitModels = null) -> void:
	name = "Traffic"
	_kit = kit if kit != null else KitModels.new()
	_read()
	_fill()
	var models: VehicleModels = VehicleModels.new()
	for kind: String in KINDS:
		for far: bool in [false, true]:
			var many: MultiMesh = MultiMesh.new()
			many.transform_format = MultiMesh.TRANSFORM_3D
			many.use_custom_data = true
			many.mesh = models.mesh(kind, far)
			many.instance_count = MOST
			many.visible_instance_count = 0
			many.custom_aabb = AABB(Vector3(-8000.0, -100.0, -8000.0), Vector3(16000.0, 600.0, 16000.0))
			var drawing: MultiMeshInstance3D = MultiMeshInstance3D.new()
			drawing.multimesh = many
			drawing.material_override = models.material
			add_child(drawing)
			_many.append(many)
			var buffer: PackedFloat32Array = PackedFloat32Array()
			buffer.resize(MOST * 16)
			_buffers.append(buffer)
		var pool: Array[MeshInstance3D] = []
		_pools.append(pool)
		if KitModels.has(kind):
			for index: int in READY:
				_add_to(_pools.size() - 1)
	_drawn.resize(_many.size())
	_used.resize(KINDS.size())


func _process(delta: float) -> void:
	var camera: Camera3D = get_viewport().get_camera_3d()
	if camera != null:
		show_at(_time + delta, camera.global_position)


func _add_to(kind: int) -> void:
	var drawing: MeshInstance3D = _kit.driving(KINDS[kind], Transform3D.IDENTITY, Color.WHITE)
	drawing.visible = false
	add_child(drawing)
	_pools[kind].append(drawing)


## Puts the next finished model of a kind onto the road.
func _show_finished(kind: int, place: Transform3D, paint: Color, rolled: float) -> void:
	if _used[kind] == _pools[kind].size():
		_add_to(kind)
	var drawing: MeshInstance3D = _pools[kind][_used[kind]]
	_used[kind] += 1
	drawing.visible = true
	drawing.transform = place
	drawing.set_instance_shader_parameter("look", Color(paint, AGE))
	drawing.set_instance_shader_parameter("rolling", Vector2(rolled, 0.0))


## Draws the traffic as it is `time` seconds after the start, for a camera at `eye`.
func show_at(time: float, eye: Vector3) -> void:
	_time = time
	_look(eye)
	_drawn.fill(0)
	_used.fill(0)
	var total: int = 0
	for index: int in _lane.size():
		if _near[index] == 0 or total >= MOST:
			continue
		var lane: int = _lane[index]
		var points: PackedVector3Array = _points[lane]
		var along: float = fposmod(_start[index] + _speed[lane] * time, (points.size() - 1) * STEP) / STEP
		var first: int = int(along)
		var spot: Vector3 = points[first].lerp(points[first + 1], along - first)
		# from point to point the direction turns too, or cars would jerk round every bend
		var ahead: Vector3 = _ahead[lane][first].lerp(_ahead[lane][first + 1], along - first).normalized()
		var away: float = spot.distance_squared_to(eye)
		var slot: int = _kind[index] * 2 + (0 if away < DETAIL * DETAIL else 1)
		# right, up and back of the vehicle, whose nose points along -z
		var right: Vector3 = Vector3(-ahead.z, 0.0, ahead.x).normalized()
		var up: Vector3 = ahead.cross(-right)
		var at: int = _drawn[slot] * 16
		var paint: Color = _paint[index]
		total += 1
		if away < DETAIL * DETAIL and not _pools[_kind[index]].is_empty():
			_show_finished(_kind[index], Transform3D(right, up, -ahead, spot), paint, along * STEP)
			continue
		_drawn[slot] += 1
		_buffers[slot][at] = right.x
		_buffers[slot][at + 1] = up.x
		_buffers[slot][at + 2] = -ahead.x
		_buffers[slot][at + 3] = spot.x
		_buffers[slot][at + 4] = right.y
		_buffers[slot][at + 5] = up.y
		_buffers[slot][at + 6] = -ahead.y
		_buffers[slot][at + 7] = spot.y
		_buffers[slot][at + 8] = right.z
		_buffers[slot][at + 9] = up.z
		_buffers[slot][at + 10] = -ahead.z
		_buffers[slot][at + 11] = spot.z
		_buffers[slot][at + 12] = paint.r
		_buffers[slot][at + 13] = paint.g
		_buffers[slot][at + 14] = paint.b
		_buffers[slot][at + 15] = 1.0
	for slot: int in _many.size():
		_many[slot].visible_instance_count = _drawn[slot]
		if _drawn[slot] > 0:
			_many[slot].buffer = _buffers[slot]
	for kind: int in _pools.size():
		for index: int in range(_used[kind], _pools[kind].size()):
			(_pools[kind][index] as MeshInstance3D).visible = false


## Keeps the list of vehicles near the camera: a few each frame, or all of them after a jump.
func _look(eye: Vector3) -> void:
	var jumped: bool = eye.distance_to(_seen_from) > 100.0
	if jumped:
		_seen_from = eye
		_reach = REACH
	var count: int = _lane.size() if jumped else mini(CHECKS, _lane.size())
	for step: int in count:
		var index: int = (_checked + step) % _lane.size()
		_near[index] = 1 if _where(index).distance_to(eye) < _reach else 0
	_checked = (_checked + count) % maxi(_lane.size(), 1)
	# with too many in reach, draw the reach in until the nearest ones fit
	while jumped and _near.count(1) > MOST:
		_reach *= 0.9
		for index: int in _lane.size():
			_near[index] = 1 if _where(index).distance_to(eye) < _reach else 0
	if not jumped:
		var near: int = _near.count(1)
		_reach = clampf(_reach * (0.99 if near > MOST else 1.01 if near < MOST - 40 else 1.0), 300.0, REACH)


func _where(index: int) -> Vector3:
	var lane: int = _lane[index]
	var points: PackedVector3Array = _points[lane]
	var along: float = fposmod(_start[index] + _speed[lane] * _time, (points.size() - 1) * STEP)
	return points[int(along / STEP)]


func _read() -> void:
	var columns: Array[Tables.Column] = [
		Tables.number("lane", "", 0.0, 1000.0), Tables.number("speed", "m/s", 1.0, 40.0), Tables.number("east", "m", -5000.0, 5000.0),
		Tables.number("north", "m", -5000.0, 5000.0), Tables.number("height", "m", -100.0, 500.0),
	]
	var errors: PackedStringArray = PackedStringArray()
	for row: Dictionary in Tables.load_table(TABLE, columns, errors):
		var lane: int = int(row["lane"])
		if lane == _points.size():
			_points.append(PackedVector3Array())
			_speed.append(float(row["speed"]))
		_points[lane].append(Vector3(float(row["east"]), float(row["height"]), -float(row["north"])))
	for error: String in errors:
		push_error(error)
	for points: PackedVector3Array in _points:
		var ahead: PackedVector3Array = PackedVector3Array()
		ahead.resize(points.size())
		for index: int in points.size():
			ahead[index] = (points[mini(index + 1, points.size() - 1)] - points[maxi(index - 1, 0)]).normalized()
		_ahead.append(ahead)


## Sets vehicles 40 to 150 m apart along every lane. Those at the end of a lane come back at its start.
func _fill() -> void:
	var random: RandomNumberGenerator = RandomNumberGenerator.new()
	random.seed = SEED
	for lane: int in _points.size():
		var length: float = (_points[lane].size() - 1) * STEP
		var shares: PackedFloat32Array = MOTORWAY_SHARES if _speed[lane] > MOTORWAY_SPEED else SHARES
		var along: float = random.randf_range(0.0, GAP_LEAST)
		while along < length - GAP_LEAST:
			_lane.append(lane)
			_start.append(along)
			_kind.append(random.rand_weighted(shares))
			_paint.append(VehicleModels.PAINTS[WINTER[random.randi_range(0, WINTER.size() - 1)]])
			along += random.randf_range(GAP_LEAST, GAP_MOST)
	_near.resize(_lane.size())
