extends TestCase
## The cameras and the trackpad, without graphics.

const PICTURE: Vector2 = Vector2(1600.0, 1000.0)
## Between Concourses C and D, with walls on three sides at less than the length of a 737.
const TIGHT_GATES: Array[String] = ["C1", "D1"]
## The rates the game may run at.
const RATES: Array[int] = [30, 60, 165]


## A rig, the gestures and the bar, wired as the game wires them.
class Desk:
	var rig: CameraRig
	var gestures: Gestures = Gestures.new()
	var bar: CameraBar = CameraBar.new()
	var aircraft: Node3D = Node3D.new()

	func _init(ground: Callable, roof: Callable, screen: Callable = roof) -> void:
		rig = CameraRig.new(ground, roof, screen)
		bar.size = PICTURE
		gestures.picture = PICTURE
		bar.chosen.connect(rig.choose)
		gestures.camera_asked.connect(rig.choose)
		# heading 30 degrees, 60 m up
		aircraft.transform = Transform3D(Basis(Vector3.UP, -deg_to_rad(30.0)), Vector3(100.0, 60.0, -200.0))
		rig.follow(aircraft, 39.5)
		rig.set_touchdown(Vector3(0.0, 0.0, 0.0), deg_to_rad(30.0), 2000.0)
		rig.set_tower(Vector3(400.0, 66.0, -300.0))

	func send(event: InputEvent) -> void:
		if not bar.feed(event):
			gestures.feed(event)

	func run(seconds: float, rate: int = 60) -> void:
		for frame: int in ceili(seconds * rate):
			rig.advance(1.0 / rate, gestures.step(1.0 / rate))

	func free_nodes() -> void:
		rig.free()
		bar.free()
		aircraft.free()


static func _flat(_east: float, _north: float) -> float:
	return 0.0


static func _wheel(button: MouseButton, factor: float, ctrl: bool = false, at: Vector2 = Vector2(900.0, 560.0)) -> InputEventMouseButton:
	var event: InputEventMouseButton = InputEventMouseButton.new()
	event.button_index = button
	event.pressed = true
	event.factor = factor
	event.ctrl_pressed = ctrl
	event.position = at
	return event


static func _left(pressed: bool, at: Vector2) -> InputEventMouseButton:
	var event: InputEventMouseButton = InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.pressed = pressed
	event.position = at
	return event


static func _motion(at: Vector2, by: Vector2) -> InputEventMouseMotion:
	var event: InputEventMouseMotion = InputEventMouseMotion.new()
	event.position = at
	event.relative = by
	event.button_mask = MOUSE_BUTTON_MASK_LEFT
	return event


## Trackpad events with the time in seconds at which each arrives: a two-finger scroll or a pinch or a drag.
static func _scroll(start: float, button: MouseButton, count: int, factor: float) -> Array[Array]:
	var events: Array[Array] = []
	for index: int in count:
		events.append([start + index / 165.0, _wheel(button, factor)])
	return events


static func _pinch(start: float, button: MouseButton, count: int) -> Array[Array]:
	var events: Array[Array] = []
	for index: int in count:
		events.append([start + index * 0.035, _wheel(button, 1.0, true)])
	return events


static func _drag(start: float, by: Vector2) -> Array[Array]:
	var from: Vector2 = Vector2(800.0, 500.0)
	var events: Array[Array] = [[start, _left(true, from)]]
	for index: int in range(1, 31):
		events.append([start + index / 125.0, _motion(from + by * index / 30.0, by / 30.0)])
	events.append([start + 0.25, _left(false, from + by)])
	return events


func _click_bar(desk: Desk, view: StringName) -> void:
	var at: Vector2 = desk.bar.button_rect(CameraRig.VIEWS.find(view)).get_center()
	desk.send(_left(true, at))
	desk.send(_left(false, at))
	desk.run(1.0)
	equal(desk.rig.view, view, "camera after clicking its button")


func _play(desk: Desk, events: Array[Array]) -> void:
	for timed: Array in events:
		desk.send(timed[1] as InputEvent)
		desk.run(1.0 / 165.0, 165)
	desk.run(0.6)


static func _facing(rig: CameraRig) -> Vector3:
	return -rig.transform.basis.z


func test_trackpad_events_alone_reach_and_work_every_camera() -> void:
	var desk: Desk = Desk.new(_flat, _flat)
	desk.run(0.1)
	for view: StringName in CameraRig.VIEWS:
		_click_bar(desk, view)
		var rig: CameraRig = desk.rig
		var wheel: Vector3 = desk.aircraft.transform * GearCamera.WHEEL
		var subject: Vector3 = wheel if view == &"gear" else desk.aircraft.position
		for zooming: Array in [_scroll(0.0, Gestures.FINGERS_UP, 20, 0.2), _pinch(0.0, MOUSE_BUTTON_WHEEL_UP, 3)]:
			var away: float = rig.position.distance_to(subject)
			var lens: float = rig.fov
			var high: float = rig.position.y
			_play(desk, zooming)
			if view in [&"chase", &"orbit", &"gear"]:
				check(rig.position.distance_to(subject) < away * 0.85, "%s did not come closer" % view)
			elif view == &"free":
				check(rig.position.y < high * 0.85, "free did not come down")
			else:
				check(rig.fov < lens * 0.85, "%s did not zoom in" % view)
		var before: Transform3D = rig.transform
		_play(desk, _scroll(0.0, Gestures.FINGERS_LEFT, 20, 0.5))
		var turned: float = angle_difference(CameraView.azimuth_of(-before.basis.z), CameraView.azimuth_of(_facing(rig)))
		if view == &"runway":
			check((rig.position - before.origin).dot(CameraView.direction(deg_to_rad(30.0), 0.0)) > 20.0, "runway did not walk on")
		elif view == &"tower":
			check(turned > 0.05, "tower did not turn right: %f" % turned)
		else:
			check(turned < -0.2, "%s did not turn as a map would: %f" % [view, turned])
		before = rig.transform
		_play(desk, _drag(0.0, Vector2(120.0, 0.0)))
		turned = angle_difference(CameraView.azimuth_of(-before.basis.z), CameraView.azimuth_of(_facing(rig)))
		if view == &"runway":
			check((rig.position - before.origin).dot(CameraView.direction(deg_to_rad(30.0), 0.0)) < -5.0, "runway ignored the drag")
		elif view == &"tower":
			check(turned < -0.01, "the tower's picture did not follow the finger: %f" % turned)
		elif view == &"free":
			check((rig.position - before.origin).dot(before.basis.x) < -5.0, "the ground did not follow the finger")
		else:
			check(turned > 0.2, "%s did not follow the finger: %f" % [view, turned])
	desk.free_nodes()


func test_every_camera_rests_within_0_3_s_and_alike_at_every_frame_rate() -> void:
	for view: StringName in CameraRig.VIEWS:
		var gestures: Array[Array] = [
			_scroll(0.0, Gestures.FINGERS_UP, 25, 0.4), _scroll(0.0, Gestures.FINGERS_LEFT, 25, 0.3),
			_scroll(0.0, Gestures.FINGERS_RIGHT, 1, 1.0), _pinch(0.0, MOUSE_BUTTON_WHEEL_UP, 6), _drag(0.0, Vector2(90.0, 40.0)),
		]
		var ends: Array[Array] = []
		for rate: int in RATES:
			var desk: Desk = Desk.new(_flat, _flat)
			desk.rig.choose(view)
			desk.run(1.0, rate)
			var states: Array[Array] = []
			for events: Array in gestures:
				var start: Array = _state(desk.rig)
				var next: int = 0
				var time: float = 0.0
				var rest: float = float(events[-1][0]) + 0.3
				while time < rest:
					time += 1.0 / rate
					while next < events.size() and float(events[next][0]) <= time:
						desk.send(events[next][1] as InputEvent)
						next += 1
					desk.rig.advance(1.0 / rate, desk.gestures.step(1.0 / rate))
				var soon: Array = _state(desk.rig)
				desk.run(1.0, rate)
				var end: Array = _state(desk.rig)
				_alike(soon, end, start, end, "%s at %d fps, gesture %d, after 0.3 s" % [view, rate, states.size()])
				states.append([start, end])
			ends.append(states)
			desk.free_nodes()
		for index: int in gestures.size():
			for other: int in [0, 1]:
				_alike(ends[other][index][1], ends[2][index][1], ends[2][index][0], ends[2][index][1],
						"%s gesture %d, %d fps against 165" % [view, index, RATES[other]])


static func _state(rig: CameraRig) -> Array:
	return [rig.position, _facing(rig), rig.fov]


## Each of place, direction and lens may miss by 2 percent of how far it travelled, or by a hair.
func _alike(got: Array, wanted: Array, start: Array, end: Array, what: String) -> void:
	var hair: Array[float] = [0.01, 0.0005, 0.02]
	for part: int in 2:
		var travel: float = (end[part] as Vector3).distance_to(start[part] as Vector3)
		var miss: float = (got[part] as Vector3).distance_to(wanted[part] as Vector3)
		check(miss <= 0.02 * travel + hair[part], "%s: %s off by %.4f of %.4f" % [what, ["place", "direction"][part], miss, travel])
	var span: float = absf(float(end[2]) - float(start[2]))
	check(absf(float(got[2]) - float(wanted[2])) <= 0.02 * span + hair[2], "%s: lens %f, not %f" % [what, got[2], wanted[2]])


static func _hills(east: float, north: float) -> float:
	return 6.0 * sin(east / 170.0) + 4.0 * cos(north / 130.0)


## Blocks of 40 m with streets between, 8 to 32 m high.
static func _town(east: float, north: float) -> float:
	if fposmod(east, 70.0) > 40.0 or fposmod(north, 70.0) > 40.0:
		return 0.0
	return 8.0 + fposmod(floorf(east / 70.0) * 7.0 + floorf(north / 70.0) * 13.0, 25.0)


func test_no_camera_gets_into_the_ground_a_building_or_the_aircraft() -> void:
	var chance: RandomNumberGenerator = RandomNumberGenerator.new()
	chance.seed = 5
	var desk: Desk = Desk.new(_hills, _town)
	var neighbour: Node3D = Node3D.new()
	desk.rig.others = [desk.aircraft, neighbour]
	var lowest: Dictionary[StringName, float] = {&"chase": 1.5, &"orbit": 1.5, &"gear": 0.3, &"runway": 2.5, &"tower": 0.0, &"free": 2.0}
	var worst: int = 0
	for index: int in 2000:
		if index % 25 == 0:
			desk.rig.choose(CameraRig.VIEWS[chance.randi() % CameraRig.VIEWS.size()])
		if index % 100 == 0:
			var east: float = chance.randf_range(-800.0, 800.0)
			var north: float = chance.randf_range(-800.0, 800.0)
			var up: float = _hills(east, north) + (3.07 if chance.randf() < 0.5 else chance.randf_range(40.0, 300.0))
			desk.aircraft.transform = Transform3D(Basis(Vector3.UP, chance.randf_range(-PI, PI)), Vector3(east, up, -north))
			neighbour.transform = desk.aircraft.transform.translated_local(Vector3(38.0, 0.0, 0.0))
		var wishes: CameraWishes = CameraWishes.new()
		wishes.zoom = chance.randf_range(-1.0, 1.0)
		wishes.turn = chance.randf_range(-1.0, 1.0)
		wishes.look = Vector2(chance.randf_range(-0.5, 0.5), chance.randf_range(-0.5, 0.5))
		wishes.move = Vector2(chance.randf_range(-1.0, 1.0), chance.randf_range(-1.0, 1.0))
		wishes.pointer = Vector2(chance.randf_range(-0.8, 0.8), chance.randf_range(-0.5, 0.5))
		desk.rig.advance(chance.randf_range(0.005, 0.05), wishes)
		var view: StringName = desk.rig.view
		if view == &"tower":
			continue
		var place: Vector3 = desk.rig.position
		var over: float = place.y - _hills(place.x, -place.z)
		var roof: float = _town(place.x, -place.z)
		var own: Vector3 = desk.aircraft.transform.affine_inverse() * place
		var inside: float = AircraftShape.outside(own, 39.5).distance_to(own)
		var beside: Vector3 = neighbour.transform.affine_inverse() * place
		inside = maxf(inside, AircraftShape.outside(beside, 39.5).distance_to(beside))
		if over < lowest[view] - 0.01 or (roof > 0.0 and over < roof + CameraRig.ROOF_ROOM - 0.01) or inside > 0.05:
			worst += 1
			check(worst > 3, "%s at wish %d: %.2f m over the ground, roof %.1f m, %.2f m inside the aircraft" % [view, index, over, roof, inside])
	equal(worst, 0, "wishes that ended in something")
	desk.free_nodes()
	neighbour.free()


## The real runways have humps that hid the wheels of a far aircraft in version 1.
func test_the_runway_camera_sees_the_wheels_on_every_runway() -> void:
	var errors: PackedStringArray = []
	var ends: Array[AirportMap.RunwayEnd] = AirportMap.load_runway_ends(errors)
	var ground: GroundMap = GroundMap.at_airport(ends, errors)
	for end: AirportMap.RunwayEnd in ends:
		var runway: RunwayFrame = RunwayFrame.from_end(end, ground)
		var desk: Desk = Desk.new(ground.height_at, _flat)
		var aim: Vector3 = Vector3(runway.east_at(420.0, 0.0), 0.0, -runway.north_at(420.0, 0.0))
		aim.y = ground.height_at(aim.x, -aim.z)
		desk.rig.set_touchdown(aim, runway.heading, runway.length - 420.0)
		desk.rig.choose(&"runway")
		var hidden: float = 0.0
		var farthest: float = 0.0
		# rolling at 35 m/s, slowly enough for the eyes to rise in time
		for metre: int in range(420, int(runway.length) - 40, 3):
			var wheels: Vector3 = Vector3(runway.east_at(metre, 0.0), 0.0, -runway.north_at(metre, 0.0))
			wheels.y = ground.height_at(wheels.x, -wheels.z)
			desk.aircraft.transform = Transform3D(Basis(Vector3.UP, -runway.heading), wheels + Vector3.UP * 3.08)
			desk.rig.advance(3.0 / 35.0, CameraWishes.new())
			farthest = maxf(farthest, desk.rig.position.distance_to(wheels))
			for step: int in range(1, 40):
				var over: Vector3 = desk.rig.position.lerp(wheels, step / 40.0)
				hidden = maxf(hidden, (ground.height_at(over.x, -over.z) - over.y) / (step / 40.0))
		check(hidden < 0.2, "%s hides %.2f m of the wheels" % [end.name, hidden])
		check(farthest < 700.0, "%s is seen from %.0f m away" % [end.name, farthest])
		desk.free_nodes()
	check(errors.is_empty(), "\n".join(errors))


## From the runway's edge an aircraft at its gate is behind buildings, and the picture showed a hill in front of them.
func test_the_runway_camera_waits_while_the_aircraft_is_at_its_gate() -> void:
	var desk: Desk = Desk.new(_flat, _flat)
	var ahead: Vector3 = CameraView.direction(deg_to_rad(30.0), 0.0)
	var right: Vector3 = CameraView.direction(deg_to_rad(120.0), 0.0)
	desk.rig.choose(&"runway")
	for metres: float in [330.0, 120.0]:
		desk.aircraft.position = ahead * 500.0 + right * metres + Vector3.UP * 3.07
		desk.run(1.0)
		var seen: Vector2 = _seen(desk.rig, desk.aircraft.position)
		var in_picture: bool = absf(seen.x) < PICTURE.x / 2.0 and (desk.aircraft.position - desk.rig.position).dot(_facing(desk.rig)) > 0.0
		equal(in_picture, metres < 200.0, "an aircraft %.0f m beside the runway in the picture" % metres)
		if metres > 200.0:
			check(_facing(desk.rig).dot(-ahead) > 0.95, "nobody watches for the next landing")
			near(desk.rig.fov, RunwayCamera.WAIT_LENS, 0.1, "lens")
	desk.free_nodes()


func test_roofs_are_where_the_buildings_are() -> void:
	var roofs: RoofMap = RoofMap.new()
	within(roofs.height_at(953.0, 772.0), 58.0, 64.0, "the hotel at the terminal")
	equal(roofs.height_at(680.0, 1160.0), 0.0, "where Concourse A stood")
	equal(roofs.height_at(-200.0, 960.0), 0.0, "open ground beside runway 20R")
	for row: Dictionary in _rows("res://assets/buildings/bridges.tsv", ["hub_east", "hub_north"]):
		check(roofs.screen_at(float(row["hub_east"]), float(row["hub_north"])) > 4.0, "no bridge at %s" % row["gate"])


static func _rows(path: String, numbers: Array[String]) -> Array[Dictionary]:
	var columns: Array[Tables.Column] = [Tables.text("gate")]
	for name: String in numbers:
		columns.append(Tables.number(name, "deg" if name == "heading" else "m", -5000.0, 5000.0))
	return Tables.load_table(path, columns, PackedStringArray())


## The camera of version 4.0 stood over a jet bridge beside gate D8 and saw nothing but its roof.
func test_orbit_and_chase_see_the_aircraft_at_every_gate() -> void:
	var errors: PackedStringArray = []
	var ground: GroundMap = GroundMap.at_airport(AirportMap.load_runway_ends(errors), errors)
	var roofs: RoofMap = RoofMap.new()
	check(errors.is_empty(), "\n".join(errors))
	var turn: CameraWishes = CameraWishes.new()
	turn.turn = TAU / 12.0
	for row: Dictionary in _rows("res://assets/buildings/stands.tsv", ["east", "north", "heading"]):
		if str(row["gate"]) in TIGHT_GATES:
			continue
		var heading: float = deg_to_rad(float(row["heading"]))
		var middle: Vector3 = Vector3(float(row["east"]), 0.0, -float(row["north"])) - CameraView.direction(heading, 0.0) * 29.5
		middle.y = ground.height_at(middle.x, -middle.z) + 3.07
		var desk: Desk = Desk.new(ground.height_at, roofs.height_at, roofs.screen_at)
		desk.aircraft.transform = Transform3D(Basis(Vector3.UP, -heading), middle)
		for view: StringName in [&"orbit", &"chase"]:
			desk.rig.choose(view)
			desk.run(1.0, 10)
			var up: float = -CameraView.pitch_of(_facing(desk.rig))
			check(up < 0.36, "%s at %s looks down by %.0f degrees at first" % [view, row["gate"], rad_to_deg(up)])
			for way: int in 12:
				desk.rig.advance(0.05, turn)
				desk.run(2.0, 5)
				for share: float in [0.45, 0.0, -0.45]:
					var spot: Vector3 = middle + CameraView.direction(heading, 0.0) * 39.5 * share
					var hidden: float = _hidden(desk.rig.position, spot, ground, roofs)
					check(hidden < 0.5, "%s at %s, side %d: a roof hides %.1f m of the aircraft at %.2f" % [view, row["gate"], way, hidden, share])
		desk.free_nodes()


## How far roofs stick up into the line from an eye to a point, in metres. The map's roofs are 2 m wider than the real ones,
## so one that only a single step finds is not in the way.
static func _hidden(eye: Vector3, spot: Vector3, ground: GroundMap, roofs: RoofMap) -> float:
	var worst: float = 0.0
	var before: float = 0.0
	for step: int in 40:
		var on_line: Vector3 = spot.lerp(eye, step / 40.0)
		var roof: float = roofs.height_at(on_line.x, -on_line.z)
		var over: float = ground.height_at(on_line.x, -on_line.z) + roof - on_line.y if roof > 0.0 else 0.0
		worst = maxf(worst, minf(over, before))
		before = over
	return worst


func test_a_pinch_zooms_evenly() -> void:
	for rate: int in [60, 165]:
		var gestures: Gestures = Gestures.new()
		var sent: int = 0
		var time: float = 0.0
		var last: float = -1.0
		var worst: float = 0.0
		while time < 1.5:
			time += 1.0 / rate
			while sent * 0.035 <= time:
				gestures.feed(_wheel(MOUSE_BUTTON_WHEEL_UP, 1.0, true))
				sent += 1
			var zoom: float = gestures.step(1.0 / rate).zoom
			if time > 0.3:
				if last > 0.0:
					worst = maxf(worst, absf(zoom - last) / last)
				last = zoom
		check(last > 0.0, "the pinch did nothing")
		check(worst < 0.15, "at %d fps the zoom speed changes by %.0f percent in one frame" % [rate, worst * 100.0])


func test_a_fast_aircraft_stays_still_in_chase_and_gear() -> void:
	for view: StringName in [&"chase", &"gear"]:
		for up: float in [3.07, 120.0]:
			var desk: Desk = Desk.new(_flat, _flat)
			var way: Vector3 = CameraView.direction(deg_to_rad(197.65), 0.0)
			var basis: Basis = Basis(Vector3.UP, -deg_to_rad(197.65))
			desk.aircraft.transform = Transform3D(basis, Vector3(-35.0, up, -1480.0))
			desk.rig.choose(view)
			var last: Vector2 = Vector2.INF
			var worst: float = 0.0
			for frame: int in 400:
				var delta: float = 1.0 / 60.0 if frame % 3 == 0 else 1.0 / 165.0
				desk.aircraft.position += way * 80.0 * delta
				desk.rig.advance(delta, desk.gestures.step(delta))
				var seen: Vector2 = _seen(desk.rig, desk.aircraft.position)
				if frame > 0:
					worst = maxf(worst, seen.distance_to(last))
				last = seen
			check(worst < 0.5, "%s at %.0f m: the aircraft jumps %.2f pixels" % [view, up, worst])
			desk.free_nodes()


## Where a point appears in the picture, in pixels from its middle.
static func _seen(camera: Camera3D, point: Vector3) -> Vector2:
	var own: Vector3 = camera.transform.affine_inverse() * point
	return Vector2(own.x, -own.y) / -own.z * PICTURE.y / 2.0 / tan(deg_to_rad(camera.fov) / 2.0)


func test_buttons_are_large_and_on_screen_on_every_display() -> void:
	var bar: CameraBar = CameraBar.new()
	for size: Vector2 in [Vector2(1280.0, 800.0), Vector2(1920.0, 1200.0), Vector2(2560.0, 1600.0)]:
		for scale: float in [1.0, 1.25, 1.5, 2.0]:
			bar.size = size
			bar.ui_scale = scale
			for index: int in CameraRig.VIEWS.size():
				var area: Rect2 = bar.button_rect(index)
				check(area.size.x >= 64.0 and area.size.y >= 44.0, "button %d is %s" % [index, area.size])
				check(Rect2(Vector2.ZERO, size).encloses(area), "button %d leaves a %s screen at %s" % [index, size, scale])
	bar.free()


func test_a_click_picks_an_aircraft_and_a_drag_does_not() -> void:
	var desk: Desk = Desk.new(_flat, _flat)
	desk.run(0.5)
	var list: Array[Node3D] = [desk.aircraft]
	var seen: Vector2 = PICTURE / 2.0 + _seen(desk.rig, desk.aircraft.position)
	equal(Picking.pick(desk.rig, PICTURE, seen + Vector2(21.0, 0.0), 1.0, list, 39.5), 0, "click on the aircraft")
	equal(Picking.pick(desk.rig, PICTURE, Vector2(5.0, 5.0), 1.0, list, 39.5), -1, "click on the sky")
	var taps: Array[Vector2] = []
	desk.gestures.tapped.connect(func(at: Vector2) -> void: taps.append(at))
	_play(desk, _drag(0.0, Vector2(100.0, 0.0)))
	equal(taps.size(), 0, "clicks from a drag")
	desk.send(_left(true, seen))
	desk.send(_motion(seen + Vector2(2.0, 1.0), Vector2(2.0, 1.0)))
	desk.send(_left(false, seen + Vector2(2.0, 1.0)))
	equal(taps.size(), 1, "clicks from a shaky tap")
	desk.free_nodes()
