class_name CrewView
extends Node3D
## Draws the people who work around the aircraft at the gates, and the bags that loaders put on a belt or take off it. Nothing in the
## simulation knows of them. CrewPlan says where everybody is.

## Metres up to which people are drawn, and up to which they and their bags get their new place in every picture.
const REACH: float = 450.0
const NEAR: float = 320.0
const BAG_NEAR: float = 200.0
const BAGS: PackedStringArray = ["bag_black", "bag_navy", "bag_grey", "bag_wine", "bag_teal", "bag_duffel"]
const BAG_LOOK: Color = Color(1.0, 1.0, 1.0, 0.35)


class Row:
	extends RefCounted
	var person: CrewPlan.Person
	var drawing: MeshInstance3D
	var home: Vector3
	var doing: CrewPlan.Stretch
	## Somebody who stands still needs no new place, and between these two moments not even a look at the plan.
	var still: bool = false
	var quiet_from: float = INF
	var quiet_until: float = -INF
	var bags: Array[MeshInstance3D] = []


var plan: CrewPlan
var _people: PeopleModels
var _rows: Array[Row] = []
var _now: float = -INF


func _init(people: PeopleModels, kit: KitModels) -> void:
	name = "Crews"
	_people = people
	plan = CrewPlan.new(people)
	for person: CrewPlan.Person in plan.people:
		var row: Row = Row.new()
		row.person = person
		var place: Transform3D = plan.place_at(person, 0.0)
		row.home = place.origin
		row.drawing = people.copy(person.model, place, "stand", 0.0, person.look)
		row.drawing.visibility_range_end = REACH
		add_child(row.drawing)
		for index: int in plan.most_bags(person):
			var bag: MeshInstance3D = kit.copy(BAGS[(_rows.size() + index * 5) % BAGS.size()], Transform3D.IDENTITY, BAG_LOOK, false)
			bag.visible = false
			add_child(bag)
			row.bags.append(bag)
		_rows.append(row)


## `works` holds the work at every gate with an aircraft, by the gate's name.
func show_work(works: Dictionary[String, GateWork]) -> void:
	for row: Row in _rows:
		if row.person.rest == null:
			continue
		var work: GateWork = works.get(row.person.gate)
		if work != row.person.work:
			row.person.work = work
			row.quiet_until = -INF


## Everybody as they are `now` seconds after the start. Only those near `eye` get a new place.
func show_at(now: float, eye: Vector3) -> void:
	# after a jump nobody runs from one movement into the next
	var jumped: bool = now < _now or now > _now + 1.0
	_now = now
	_people.set_now(now)
	for row: Row in _rows:
		var away: float = row.home.distance_to(eye)
		if jumped:
			row.doing = null
		if jumped or away < NEAR and (now < row.quiet_from or now >= row.quiet_until):
			_move(row, now)
		if not row.bags.is_empty():
			_move_bags(row, now, away < BAG_NEAR)


func _move(row: Row, now: float) -> void:
	var moment: CrewPlan.Moment = plan.moment_of(row.person, now)
	var stretch: CrewPlan.Stretch = moment.stretch
	var turns: bool = minf(now - moment.began, moment.ends - now) < CrewPlan.TURNING or stretch.from != stretch.to
	row.quiet_from = INF if turns else now
	row.quiet_until = -INF if turns else moment.ends - CrewPlan.TURNING
	if stretch == row.doing and row.still and not turns:
		return
	row.still = not turns
	row.drawing.transform = _people.standing(row.person.model, CrewPlan.place_of(moment, now), row.person.look.size)
	if stretch == row.doing:
		return
	var last: CrewPlan.Stretch = row.doing
	row.doing = stretch
	# nobody sees those who wait inside
	row.drawing.visible = stretch.move != "-"
	if not row.drawing.visible or last != null and last.move == stretch.move and last.from != last.to and stretch.from != stretch.to:
		return
	# what is done once follows the clock exactly, the rest a little faster or slower for everybody
	var ahead: float = -moment.began if is_finite(moment.began) else row.person.ahead
	_people.play(row.drawing, stretch.move, ahead, 1.0 if stretch.once else row.person.look.pace, -INF if last == null else now)


func _move_bags(row: Row, now: float, near: bool) -> void:
	for bag: MeshInstance3D in row.bags:
		bag.visible = false
	if near:
		for load: CrewPlan.Load in plan.loads_of(row.person, now):
			var bag: MeshInstance3D = row.bags[posmod(load.turn, row.bags.size())]
			bag.visible = true
			bag.transform = plan.bag_at(row.person, load)
