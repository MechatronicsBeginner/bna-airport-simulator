class_name PaperFlights
extends FlightModule
## Flights on paper, for tests of the airport: when somebody lands and takes off, without the physics in between.

const NEXT: StringName = &"paper.next"
## Times as tools/ops/measure_flights.gd finds them: seconds for each metre of the approach, and for that and each m/s of headwind, then from
## the threshold to the touchdown and on to the exit, and from the clearance until airborne.
const APPROACH: float = 180.0 / 15000.0
const APPROACH_WIND: float = 3.2 / 15000.0
const FLOAT_TIME: float = 6.0
const ROLL_LEAST: float = 48.0
const ROLL_MOST: float = 61.0
const CLIMB_LEAST: float = 39.0
const CLIMB_MOST: float = 52.0
const LEAVES: float = 95.0
## How well the crew knows at touchdown when it will be at the exit, in seconds.
const GUESS: float = 4.0

## Number of the aircraft: what comes next and the data it was sent with.
var _papers: Dictionary[int, Dictionary] = {}
var _sim: WeakRef


static func at_paper_airport(sim: Sim, errors: PackedStringArray) -> PaperFlights:
	var flights: PaperFlights = PaperFlights.new()
	flights.load_airport(errors)
	flights._sim = weakref(sim)
	return flights


func event_kinds() -> Array[StringName]:
	return [LAND, TAKE_OFF, GO_AROUND, REMOVE, NEXT]


func seconds_to_threshold(number: int) -> float:
	var paper: Dictionary = _papers.get(number, {})
	if paper.get("next", &"") != TOUCHED_DOWN:
		return INF
	return maxf((int(paper["lands"]) - (_sim.get_ref() as Sim).now) / 1000.0, 0.0)


func save_state() -> Dictionary:
	return {"papers": _papers, "flights": super.save_state()}


func load_state(state: Dictionary) -> void:
	_papers.assign(state["papers"] as Dictionary)
	super.load_state(state["flights"] as Dictionary)


func handle(sim: Sim, event: SimEvent) -> void:
	var number: int = event.data["number"]
	var chance: RandomNumberGenerator = sim.random.stream(&"paper")
	var paper: Dictionary = _papers.get(number, {})
	match event.kind:
		LAND:
			paper = event.data.duplicate()
			var wind: float = weather.headwind(runways[paper["runway"]].heading)
			var flies: float = float(paper["distance"]) * (APPROACH + APPROACH_WIND * wind) * chance.randf_range(0.95, 1.05)
			paper["lands"] = sim.now + int(flies * 1000.0)
			_papers[number] = paper
			_then(sim, number, TOUCHED_DOWN, flies + FLOAT_TIME)
		TAKE_OFF:
			_papers[number] = event.data.duplicate()
			_then(sim, number, AIRBORNE, chance.randf_range(CLIMB_LEAST, CLIMB_MOST))
		GO_AROUND:
			paper["round"] = int(paper.get("round", 0)) + 1
			_say(sim, number, WENT_AROUND, {})
			_then(sim, number, GONE, LEAVES)
		NEXT:
			if int(event.data["round"]) != int(paper.get("round", 0)):
				return
			match StringName(str(event.data["what"])):
				TOUCHED_DOWN:
					var rolls: float = chance.randf_range(ROLL_LEAST, ROLL_MOST)
					_say(sim, number, TOUCHED_DOWN, {"exit": 0, "seconds": rolls + chance.randf_range(-GUESS, GUESS)})
					_then(sim, number, AT_EXIT, rolls)
				AT_EXIT:
					var runway: RunwayFrame = runways[paper["runway"]]
					var exit: Array = paper["exits"][0]
					var place: float = float(exit[0]) - types["b738"].wheelbase
					_say(sim, number, AT_EXIT, {"exit": 0, "state": {"east": runway.east_at(place, 0.0), "north": runway.north_at(place, 0.0),
						"heading": runway.heading, "speed": float(exit[1]) + chance.randf_range(-0.5, 0.5), "flaps": 30.0, "spoiler": 1.0, "fan": 0.21,
						"apu": 0.0, "mass": 60000.0, "wheels": 0.0}})
					_papers.erase(number)
				AIRBORNE:
					_say(sim, number, AIRBORNE, {})
					_then(sim, number, GONE, LEAVES)
				GONE:
					_papers.erase(number)
					_say(sim, number, GONE, {})


func _then(sim: Sim, number: int, what: StringName, seconds: float) -> void:
	_papers[number]["next"] = what
	sim.schedule(sim.now + int(seconds * 1000.0), NEXT, {"number": number, "what": String(what), "round": int(_papers[number].get("round", 0))})


func _say(sim: Sim, number: int, what: StringName, more: Dictionary) -> void:
	more["number"] = number
	more["what"] = String(what)
	sim.schedule(sim.now, news_to, more)
