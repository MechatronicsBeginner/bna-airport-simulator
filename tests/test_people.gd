extends TestCase
## The people on the ramp: nobody jumps, a bag goes from the cart to the hold or back without a gap, and the crews of the gates with flights
## are at their work during a turnaround and out of the way before and after it.

## Metres a second that nobody and no bag may exceed, and the time between two looks.
const FASTEST: float = 2.4
const STEP: float = 0.05
## When the aircraft of the test has stopped at its gate, and when it is ready to leave, in seconds: as short as it can be.
const DOCKED: float = 1000.0
const READY: float = DOCKED + 38.0 * 60.0
const JOBS: String = "res://data/ops/gate_jobs.tsv"

var _plan: CrewPlan = CrewPlan.new(PeopleModels.new())


func test_nobody_jumps() -> void:
	var worst: float = 0.0
	var count: int = 0
	for person: CrewPlan.Person in _plan.people:
		if person.rest != null or person.round.stretches.size() < 2:
			continue
		count += 1
		# a little more than one round, so that the way from its end to its start is in it
		worst = maxf(worst, _fastest(person, -person.ahead, person.round.long + 0.5))
	check(count > 50, "only %d people walk a round" % count)
	check(worst < FASTEST, "somebody moves at %.1f m/s" % worst)


func test_a_turnaround() -> void:
	var work: GateWork = _work()
	var worst: float = 0.0
	var crews: Dictionary[String, int] = {}
	for person: CrewPlan.Person in _plan.people:
		if person.rest == null:
			continue
		crews[person.gate] = crews.get(person.gate, 0) + 1
		person.work = null
		var waits: Vector3 = _plan.place_at(person, DOCKED).origin
		person.work = work
		for moment: float in [DOCKED, READY + 90.0]:
			near(_plan.place_at(person, moment).origin.distance_to(waits), 0.0, 0.01, "%s is in the way" % person.who)
		worst = maxf(worst, _fastest(person, DOCKED - 10.0, READY - DOCKED + 120.0))
		for task: CrewPlan.Task in person.tasks:
			check(task.rounds(work).y >= 1.0, "no time for %s to do %s" % [person.who, task.job])
			if task.job.ends_with("_on") or task.job.ends_with("_off"):
				check(task.rounds(work).y >= 5.0, "%s is hardly there for %s" % [person.who, task.job])
	check(crews.size() >= 24, "crews at only %d gates" % crews.size())
	check(worst < FASTEST, "somebody moves at %.1f m/s" % worst)


func test_bags_never_jump() -> void:
	var worst: float = 0.0
	var ups: int = 0
	var downs: int = 0
	for person: CrewPlan.Person in _plan.people:
		if not person.has_belt:
			continue
		person.work = _work() if person.rest != null else null
		for index: int in maxi(person.tasks.size(), 1):
			var round: CrewPlan.Part = person.round_at(index)
			if not is_finite(round.takes):
				continue
			check(round.gives > round.takes, "%s puts a bag down before taking it" % person.who)
			var load: CrewPlan.Load = CrewPlan.Load.new()
			load.round = round
			load.began = -person.ahead if person.rest == null else person.tasks[index].rounds(person.work).x + 2.0 * round.long
			load.since = round.shows
			var first: Vector3 = _plan.bag_at(person, load).origin
			var before: Vector3 = first
			while load.since < round.gone:
				load.since = minf(load.since + STEP, round.gone)
				var place: Vector3 = _plan.bag_at(person, load).origin
				worst = maxf(worst, place.distance_to(before) / STEP)
				before = place
			var down: bool = round.shows < round.takes
			downs += int(down)
			ups += int(not down)
			var end: float = (first if down else before).distance_to(person.high)
			check(end < 1.0, "%s: a bag vanishes %.1f m from the hold" % [person.who, end])
	check(ups > 40 and downs > 40, "%d belts up, %d down" % [ups, downs])
	check(worst < FASTEST + 1.0, "a bag moves at %.1f m/s" % worst)


## The highest speed of somebody between two moments, in metres a second.
func _fastest(person: CrewPlan.Person, from: float, long: float) -> float:
	var worst: float = 0.0
	var step: float = STEP if long < 200.0 else 1.0
	var before: Vector3 = _plan.place_at(person, from).origin
	for index: int in range(1, ceili(long / step)):
		var place: Vector3 = _plan.place_at(person, from + index * step).origin
		worst = maxf(worst, place.distance_to(before) / step)
		before = place
	return worst


static func _work() -> GateWork:
	var errors: PackedStringArray = []
	var work: GateWork = GateWork.new()
	var columns: Array[Tables.Column] = [Tables.text("job"), Tables.number("begins", "s", -3600.0, 3600.0), Tables.number("ends", "s", -3600.0, 3600.0)]
	for row: Dictionary in Tables.load_table(JOBS, columns, errors):
		var begins: float = float(row["begins"])
		var ends: float = float(row["ends"])
		work.jobs[str(row["job"])] = Vector2((DOCKED if begins >= 0.0 else READY) + begins, (DOCKED if ends > 0.0 else READY) + ends)
	return work
