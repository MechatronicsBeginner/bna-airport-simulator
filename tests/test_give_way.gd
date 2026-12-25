extends TestCase
## The vehicles on the ramp let aircraft pass: while flights come and go, no bus, cart or truck touches one, and nobody stays late for ever.

const MINUTES: int = 40
const STEP: float = 0.25
## How far into the outline of an aircraft a vehicle may reach before it counts as a touch, in metres: the outline has straight edges.
const SLACK: float = 0.3


func test_no_vehicle_touches_an_aircraft() -> void:
	var errors: PackedStringArray = []
	var sim: Sim = Sim.new(11)
	var flights: PaperFlights = PaperFlights.at_paper_airport(sim, errors)
	var ops: OpsModule = OpsModule.new(flights, errors)
	sim.add_module(flights)
	sim.add_module(ops)
	equal("\n".join(errors), "", "the airport")
	sim.start()
	var pose: GroundPose = GroundPose.new(ops.net, flights.ground, flights.types)
	var stage: Stage = Stage.new(pose, Turnaround.new(pose, errors))
	var view: RampTrafficView = RampTrafficView.new(KitModels.new(), PeopleModels.new())
	var touches: PackedStringArray = []
	var waited: Dictionary[RampTrafficView.Mover, float] = {}
	var latest: float = 0.0
	for step: int in roundi(MINUTES * 60.0 / STEP):
		var now: float = step * STEP
		sim.run_until(int(now * 1000.0))
		var after: Snapshot = sim.snapshot()
		view.let_pass(stage.ways(after), PackedVector3Array())
		view.show_at(now)
		var planes: PackedVector3Array = noses(after, now * 1000.0)
		for mover: RampTrafficView.Mover in view.movers():
			if mover.late > 0.0:
				waited[mover] = maxf(waited.get(mover, 0.0), mover.late)
				latest = maxf(latest, mover.late)
			for part: int in mover.drawings.size():
				for plane: Vector3 in planes:
					if touches_one(mover.drawings[part].transform, mover.lengths[part] / 2.0, plane):
						touches.append("%.0f s: %s at %.0f, %.0f" % [now, mover.drawings[part].mesh.resource_path.get_file(),
								mover.drawings[part].position.x, -mover.drawings[part].position.z])
	print("        %d vehicles waited, the longest was %.0f s late" % [waited.size(), latest])
	check(waited.size() > 3, "nobody ever waited")
	check(touches.is_empty(), "%d touches, the first: %s" % [touches.size(), ", ".join(touches.slice(0, 5))])
	check(latest < 420.0, "somebody is %.0f s late" % latest)


## The nose wheel of everybody who moves over the ground as east, north and the heading of the body.
static func noses(after: Snapshot, moment: float) -> PackedVector3Array:
	var out: PackedVector3Array = []
	for visit: Visit in (after.parts[&"ops"] as OpsPicture).visits:
		if visit.phase in Stage.ON_THE_WAY:
			var path: TaxiPath = visit.trip.path
			var at: PackedFloat64Array = visit.trip.moment(moment)
			var index: int = int(at[0])
			out.append(Vector3(lerpf(path.east[index], path.east[index + 1], at[1]), lerpf(path.north[index], path.north[index + 1], at[1]),
					path.heading[index] + angle_difference(path.heading[index], path.heading[index + 1]) * at[1]))
	return out


static func touches_one(vehicle: Transform3D, half: float, plane: Vector3) -> bool:
	for along: float in [-half, 0.0, half]:
		var spot: Vector3 = vehicle * Vector3(0.0, 0.0, along)
		var east: float = spot.x - plane.x
		var north: float = -spot.z - plane.y
		var ahead: float = east * sin(plane.z) + north * cos(plane.z)
		var aside: float = absf(east * cos(plane.z) - north * sin(plane.z))
		for part: Vector3 in GiveWay.PARTS:
			if ahead > part.x + SLACK and ahead < part.y - SLACK and aside < part.z - SLACK:
				return true
	return false
