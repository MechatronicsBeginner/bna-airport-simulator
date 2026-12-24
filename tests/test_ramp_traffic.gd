extends TestCase
## The vehicles that drive on the ramp: they never meet, never jump, and buses open their doors only while they stand.

const LONG: float = 5400.0  # after this many seconds all rounds begin together again
const FASTEST: float = 7.5


func test_nobody_meets() -> void:
	var view: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
	# free metres between the sides of two vehicles
	var closest: float = INF
	var fastest: float = 0.0
	for second: int in range(0, int(LONG), 7):
		var spots: Array[PackedVector3Array] = []
		for mover: RampTrafficView.Mover in view.movers():
			var metres: float = mover.round.come_at(second + mover.start)
			var later: float = mover.round.come_at(second + mover.start + 0.1)
			fastest = maxf(fastest, fposmod(later - metres, mover.round.long) / 0.1)
			var row: PackedVector3Array = []
			for track: RampTrafficView.Track in mover.tracks:
				row.append(track.place_at(metres).origin)
			spots.append(row)
		for a: int in spots.size():
			for b: int in range(a + 1, spots.size()):
				if spots[a][0].distance_squared_to(spots[b][0]) > 2500.0:
					continue
				for one: int in spots[a].size():
					for other: int in spots[b].size():
						var sides: float = _half(view.movers()[a], one) + _half(view.movers()[b], other)
						closest = minf(closest, spots[a][one].distance_to(spots[b][other]) - sides)
	check(closest > 0.5, "two vehicles come within %.1f m of each other" % closest)
	check(fastest < FASTEST, "somebody drives %.1f m/s" % fastest)
	view.free()


## Half the width of a vehicle without its mirrors.
func _half(mover: RampTrafficView.Mover, part: int) -> float:
	return minf(mover.drawings[part].mesh.get_aabb().size.x / 2.0, 1.35)


func test_nothing_jumps() -> void:
	var view: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
	var seen: Dictionary[RampTrafficView.Track, bool] = {}
	var worst: float = 0.0
	var turned: float = 0.0
	for mover: RampTrafficView.Mover in view.movers():
		for track: RampTrafficView.Track in mover.tracks:
			if seen.has(track):
				continue
			seen[track] = true
			var before: Transform3D = track.place_at(-0.5)
			for half: int in int(track.round.long * 2.0) + 2:
				var place: Transform3D = track.place_at(half * 0.5)
				worst = maxf(worst, place.origin.distance_to(before.origin))
				turned = maxf(turned, place.basis.z.angle_to(before.basis.z))
				before = place
	check(worst < 0.75, "a vehicle moves %.2f m on half a metre of its round" % worst)
	check(turned < deg_to_rad(18.0), "a vehicle turns %.0f degrees on half a metre" % rad_to_deg(turned))
	view.free()


func test_everybody_moves_in_every_picture() -> void:
	var view: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
	var late: int = 0
	for picture: int in 6:
		var now: float = 100.0 + picture / 55.0
		view.show_at(now)
		for mover: RampTrafficView.Mover in view.movers():
			var place: Transform3D = mover.tracks[-1].place_at(mover.round.come_at(now + mover.start))
			late += int(mover.drawings[-1].position.distance_to(place.origin) > 0.001)
	equal(late, 0, "vehicles that stay behind")
	view.free()


func test_buses_stand_while_doors_are_open() -> void:
	var view: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
	var buses: int = 0
	for mover: RampTrafficView.Mover in view.movers():
		if mover.leaves.is_empty():
			continue
		buses += 1
		equal(mover.round.halts.size(), 4, "halts of a bus on its round")
		var open: int = 0
		for second: int in int(mover.round.time):
			var share: float = view.open_at(mover, second)
			if share > 0.0:
				open += 1
				check(absf(mover.round.come_at(second + mover.start + 0.5) - mover.round.come_at(second + mover.start)) < 0.02, "a bus rolls with open doors")
		check(open > 300, "doors are open for %d s of a round" % open)
	equal(buses, 5, "buses on the way")
	view.free()
