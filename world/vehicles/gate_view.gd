class_name GateView
extends Node3D
## The vehicles that come to each aircraft at its gate and leave again, the tug that pushes it back, and what people put down around it.
## GateService says where everything is.

const UNITS: String = "res://data/airport/ramp_units.tsv"
const REACH: float = 2000.0
const SMALL_REACH: float = 500.0
const NEAR: float = 400.0
const BAR: String = "towbar"
const LIFTING: String = "catering_truck"
const DRIVERS: PackedStringArray = ["ramp_a", "ramp_b", "ramp_c", "ramp_d"]
## Seconds before a vehicle sets off and after it is back at its place in which somebody sits at its wheel.
const SITS: float = 25.0
## The push tug or its bar as metres ahead of its middle from and to, and half the width. Seconds between two places of its way home.
const TUG_OUTLINE: Vector3 = Vector3(-2.8, 2.8, 1.3)
const HOME_STEP: float = 0.5


## One way of a gate with the drawings of its vehicles.
class Row:
	extends RefCounted
	var way: GateService.Way
	var drawings: Array[MeshInstance3D] = []
	var driver: MeshInstance3D
	var rolls: bool = false


## Everything at one gate, with the work that it showed last and the time in which nothing changes there.
class Place:
	extends RefCounted
	var gate: GateService.Gate
	var rows: Array[Row] = []
	## What lies or stands around an aircraft during a job.
	var things: Array[MeshInstance3D] = []
	var work: GateWork
	var quiet_from: float = INF
	var quiet_until: float = -INF
	## The way home of the push tug, after which work.
	var home: GiveWay.Way
	var home_after: GateWork


var service: GateService = GateService.new()
var _kit: KitModels
var _people: PeopleModels
## Metres between the axles, and where the driver sits.
var _wheelbase: Dictionary[String, float] = {}
var _seats: Dictionary[String, Vector3] = {}
var _places: Array[Place] = []


func _init(kit: KitModels, people: PeopleModels) -> void:
	name = "GateVehicles"
	_kit = kit
	_people = people
	_read_units()
	for key: String in service.gates:
		var place: Place = Place.new()
		place.gate = service.gates[key]
		for way: GateService.Way in place.gate.ways:
			place.rows.append(_row(way, _places.size() + place.rows.size()))
		for about: Array in place.gate.things:
			var drawing: MeshInstance3D = _kit.copy(str(about[1]), about[2], Color(VehicleModels.PAINTS[0], 0.6))
			drawing.visibility_range_end = SMALL_REACH
			add_child(drawing)
			place.things.append(drawing)
		_places.append(place)
	show_work({}, 0.0)


## `works` holds the work at every gate with an aircraft, by the gate's name. `now` is in seconds of game time.
func show_work(works: Dictionary[String, GateWork], now: float) -> void:
	for place: Place in _places:
		var work: GateWork = works.get(place.gate.name)
		if work != place.work or now < place.quiet_from or now >= place.quiet_until:
			_show(place, work, now)


func places() -> Array[Place]:
	return _places


## Where the push tugs are that push an aircraft or drive home from it.
func tugs_on_their_way() -> PackedVector3Array:
	var out: PackedVector3Array = []
	for place: Place in _places:
		if place.work != null and is_finite(place.work.pushed):
			for row: Row in place.rows:
				if row.way.job == GateService.TUG and row.rolls:
					out.append(row.drawings[0].position)
	return out


## The ways of these tugs from where they let go of an aircraft to their places, for those who have to keep them free. As long as nothing
## changes it is the same object.
func ways_home() -> Array[GiveWay.Way]:
	var out: Array[GiveWay.Way] = []
	for index: int in _places.size():
		var place: Place = _places[index]
		if place.work == null or not is_finite(place.work.pushed) or place.gate.homes.is_empty():
			place.home = null
			continue
		if place.home == null or place.home_after != place.work:
			place.home_after = place.work
			# the numbers of the aircraft are above zero
			place.home = _way_home(place, -1 - index)
		out.append(place.home)
	return out


func _way_home(place: Place, number: int) -> GiveWay.Way:
	var way: GiveWay.Way = GiveWay.Way.new()
	way.number = number
	way.parts = [TUG_OUTLINE]
	way.middle = 0.0
	for row: Row in place.rows:
		if row.way.job != GateService.TUG:
			continue
		var spot: GateService.Spot = null
		var now: float = place.work.let_go
		while spot == null or spot.is_on_way:
			spot = service.spot_of(place.gate, row.way, place.work, now)
			for unit: int in row.way.units.size():
				var here: Transform3D = GateService.going_home(place.work, spot.way, unit, spot.metres)
				way.east.append(here.origin.x)
				way.north.append(-here.origin.z)
				way.heading.append(atan2(-here.basis.z.x, here.basis.z.z))
				way.comes.append(now)
				way.goes.append(now)
			now += HOME_STEP
	return way


func _show(place: Place, work: GateWork, now: float) -> void:
	place.work = work
	place.quiet_from = now
	place.quiet_until = INF
	for row: Row in place.rows:
		var spot: GateService.Spot = service.spot_of(place.gate, row.way, work, now)
		if spot.moves != row.rolls:
			row.rolls = spot.moves
			for part: int in row.drawings.size():
				if row.way.units[part].model != LIFTING:
					_kit.roll(row.drawings[part], row.way.units[part].model, spot.moves)
		_put(row, spot, work)
		if row.way.job == GateService.CATERING:
			var up: float = GateService.lifted(row.way, work, now)
			row.drawings[0].set_instance_shader_parameter("lifted", up)
			if up > 0.0 and up < 1.0:
				place.quiet_until = -INF
		row.driver.visible = false
		if spot.is_on_way:
			place.quiet_until = -INF
		if work != null and work.jobs.has(row.way.job):
			var time: Vector2 = work.jobs[row.way.job]
			var last: float = time.y + GateService.takes(row.way.goes)
			if row.way.job == GateService.TUG:
				last = work.let_go + (GateService.takes(place.gate.homes[0].goes) if not place.gate.homes.is_empty() else 0.0)
				place.quiet_until = _next(place.quiet_until, now, [work.pushed, work.let_go])
			elif row.way.job == GateService.CATERING:
				place.quiet_until = _next(place.quiet_until, now, [time.x + GateService.takes(row.way.comes) + GateService.WAITS,
						time.y - GateService.WAITS - GateService.LIFTS])
			row.driver.visible = now >= time.x - SITS and now < last + SITS
			place.quiet_until = _next(place.quiet_until, now, [time.x - SITS, time.x, time.y, last + SITS])
	for index: int in place.things.size():
		var job: String = place.gate.things[index][0]
		place.things[index].visible = work != null and work.is_on(job, now)
		if work != null and work.jobs.has(job):
			place.quiet_until = _next(place.quiet_until, now, [work.jobs[job].x, work.jobs[job].y])


## The first of these moments that is still to come, if it comes before `until`.
static func _next(until: float, now: float, moments: Array[float]) -> float:
	for moment: float in moments:
		if moment > now:
			until = minf(until, moment)
	return until


func _put(row: Row, spot: GateService.Spot, work: GateWork) -> void:
	for part: int in row.drawings.size():
		var model: String = row.way.units[part].model
		var place: Transform3D
		var rolled: float = 0.0
		var steers: float = 0.0
		if spot.way == null:
			place = GateService.hooked(work, GateService.TUG_AHEAD if part == 0 else GateService.BAR_AHEAD)
			# it drives towards the aircraft, and so many metres have rolled below it since it began
			rolled = Vector2(work.nose.x - work.nose_at_start.x, work.nose.y - work.nose_at_start.y).length()
		else:
			var home: bool = spot.way != row.way
			place = GateService.going_home(work, spot.way, part, spot.metres) if home else spot.way.place(part, spot.metres)
			rolled = spot.way.rolled(spot.metres)
			if part == 0 and spot.moves:
				steers = atan(spot.way.bend(part, spot.metres) * _wheelbase[model])
		row.drawings[part].transform = place
		if spot.moves:
			row.drawings[part].set_instance_shader_parameter("rolling", Vector2(rolled, steers))


func _row(way: GateService.Way, number: int) -> Row:
	var row: Row = Row.new()
	row.way = way
	for part: int in way.units.size():
		var unit: GateService.Unit = way.units[part]
		var look: Color = Color(VehicleModels.PAINTS[unit.colour], unit.age)
		var drawing: MeshInstance3D
		if unit.model == LIFTING:
			drawing = _kit.lifting(unit.model, way.place(part, 0.0), look)
			drawing.set_instance_shader_parameter("lifted", 0.0)
		else:
			drawing = _kit.copy(unit.model, way.place(part, 0.0), look)
		drawing.visibility_range_end = REACH if unit.model != BAR else SMALL_REACH
		add_child(drawing)
		row.drawings.append(drawing)
	var seat: Transform3D = Transform3D(Basis.IDENTITY, _seats[way.units[0].model])
	row.driver = _people.copy(DRIVERS[number % DRIVERS.size()], seat, "drive", number * 1.7, PeopleModels.Look.new())
	row.driver.visibility_range_end = NEAR
	row.drawings[0].add_child(row.driver)
	return row


func _read_units() -> void:
	var errors: PackedStringArray = []
	var columns: Array[Tables.Column] = [
		Tables.text("unit"), Tables.number("front axle", "m", -10.0, 10.0), Tables.number("rear axle", "m", -10.0, 10.0),
		Tables.text("driver right [m]"), Tables.text("driver ahead [m]"), Tables.text("driver up [m]"),
	]
	for row: Dictionary in Tables.load_table(UNITS, columns, errors):
		var unit: String = str(row["unit"])
		_wheelbase[unit] = float(row["front axle"]) - float(row["rear axle"])
		_seats[unit] = Vector3(float(row["driver right [m]"]), float(row["driver up [m]"]), -float(row["driver ahead [m]"]))
	for error: String in errors:
		push_error(error)
