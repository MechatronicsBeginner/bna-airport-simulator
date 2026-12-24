extends TestCase
## The rounds of the people on the ramp: nobody jumps, and a bag goes from the cart to the hold without a gap.

## Metres a second that nobody and no bag may exceed, and the time between two looks.
const FASTEST: float = 2.4
const STEP: float = 0.05

var _crews: CrewView = CrewView.new(PeopleModels.new(), KitModels.new())


func test_nobody_jumps() -> void:
	check(_crews.rounds().size() > 100, "only %d people on the ramp" % _crews.rounds().size())
	var worst: float = 0.0
	for round: CrewView.Round in _crews.rounds():
		if round.stretches.size() < 2:
			continue
		var before: Vector3 = _crews.place_at(round, -round.ahead).origin
		# a little more than one round, so that the way from its end to its start is in it
		for index: int in range(1, ceili(round.long / STEP) + 10):
			var place: Vector3 = _crews.place_at(round, index * STEP - round.ahead).origin
			worst = maxf(worst, place.distance_to(before) / STEP)
			before = place
	check(worst < FASTEST, "somebody moves at %.1f m/s" % worst)


func test_bags_never_jump() -> void:
	var worst: float = 0.0
	var belts: int = 0
	for round: CrewView.Round in _crews.rounds():
		if round.bags.is_empty():
			continue
		belts += 1
		check(round.gives > round.takes, "a bag is put down before it is taken")
		var at: float = round.takes
		var before: Vector3 = _crews.bag_at(round, at, at - round.ahead).origin
		while at < round.gone:
			at += STEP
			var place: Vector3 = _crews.bag_at(round, at, at - round.ahead).origin
			worst = maxf(worst, place.distance_to(before) / STEP)
			before = place
		var end: float = before.distance_to(round.high)
		check(end < 1.0, "a bag vanishes %.1f m from the hold" % end)
	check(belts > 10, "only %d belts" % belts)
	check(worst < FASTEST + 1.0, "a bag moves at %.1f m/s" % worst)
