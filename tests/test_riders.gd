extends TestCase
## The passengers of the bus: nobody jumps, nobody rides without a bus, and nobody goes through a closed door.

## Metres a second that nobody may exceed on foot or on the escalator, and the time between two looks.
const FASTEST: float = 2.2
const STEP: float = 0.25

var _traffic: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
var _view: RidersView = RidersView.new(PeopleModels.new(), _traffic)


func test_nobody_jumps() -> void:
	check(_view.riders().size() > 80, "only %d passengers" % _view.riders().size())
	var worst: float = 0.0
	var who: String = ""
	for rider: RidersView.Rider in _view.riders():
		var before: Vector3 = Vector3.INF
		var at: float = rider.places[0].begins
		while at < rider.places[-1].begins:
			# in the axes of the bus it does not matter how fast it drives
			var bus: Transform3D = _bus_at(rider, at)
			var place: Vector3 = _view.place_at(rider, at, bus).origin
			if _aboard(rider, at):
				place = bus.affine_inverse() * place
			elif before != Vector3.INF and _aboard(rider, at - STEP):
				before = bus * before
			if before != Vector3.INF and _aboard(rider, at) == _aboard(rider, at - STEP) and before.distance_to(place) / STEP > worst:
				worst = before.distance_to(place) / STEP
				who = "%s at %.0f s" % [rider.person, at]
			before = place
			at += STEP
	check(worst < FASTEST, "%s moves at %.1f m/s" % [who, worst])


func test_they_get_in_and_out_at_a_stop() -> void:
	for rider: RidersView.Rider in _view.riders():
		for index: int in range(1, rider.places.size()):
			var place: RidersView.Place = rider.places[index]
			if place.aboard == rider.places[index - 1].aboard:
				continue
			var mover: RampTrafficView.Mover = _mover(rider)
			var now: float = place.begins - mover.start
			near(_traffic.open_at(mover, now), 1.0, 0.01, "the bus's door is not open for %s at %.0f s" % [rider.person, place.begins])
			near(_traffic.open_at(mover, now - 1.0), 1.0, 0.01, "the station's door is not open for %s at %.0f s" % [rider.person, place.begins])
			# from the curb into the door it is one step
			var bus: Transform3D = _bus_at(rider, place.begins)
			var here: Vector3 = _view.place_at(rider, place.begins, bus).origin
			var earlier: Vector3 = _view.place_at(rider, place.begins - 0.02, bus).origin
			check(here.distance_to(earlier) < 0.12, "%s jumps %.2f m at the door" % [rider.person, here.distance_to(earlier)])


func test_everybody_leaves_the_bus() -> void:
	for rider: RidersView.Rider in _view.riders():
		check(not rider.places[0].aboard and not rider.places[-1].aboard, "%s begins or ends in the bus" % rider.person)
		var long: float = rider.places[-1].begins - rider.places[0].begins
		check(long < _mover(rider).round.time, "%s needs %.0f s, longer than the bus's round" % [rider.person, long])


func _mover(rider: RidersView.Rider) -> RampTrafficView.Mover:
	var buses: Array[RampTrafficView.Mover] = _traffic.movers().filter(
		func(mover: RampTrafficView.Mover) -> bool: return not mover.leaves.is_empty())
	return buses[rider.bus]


func _bus_at(rider: RidersView.Rider, at: float) -> Transform3D:
	return _view.bus_at(rider, at - _mover(rider).start)


func _aboard(rider: RidersView.Rider, at: float) -> bool:
	var found: bool = false
	for place: RidersView.Place in rider.places:
		if place.begins > at:
			break
		found = place.aboard
	return found
